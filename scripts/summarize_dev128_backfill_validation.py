#!/usr/bin/env python3
"""Tabulate paired dev128 outcomes while retaining the original automatic verdicts."""
import argparse
from collections import Counter
import csv
from pathlib import Path
import shlex
import sys

import numpy as np

from group_memory.common import QUESTION_TYPES, sha256, write_json
from prepare_date_annotation_qa import read_json
from run_conditional_backfill import rows, write_rows
from run_dev_date_binding import verify_hashes


KIND = {"abstention":"拒答","knowledge_update":"知识更新","multi_hop":"多跳",
        "temporal":"时间推理","term_ambiguity":"术语歧义","user_implicit":"隐含用户指代"}
REASON = {"no_clear_candidate":"无通过条件的候选",
          "existing_context_matches_as_well":"候选未明显强于原上下文",
          "no_weak_or_repeated_tail_slot":"无可替换的弱尾位",
          "competing_candidate_scopes_or_dates":"候选日期或范围冲突",
          "higher_question_match_replaces_weak_or_repeated_tail":"较高匹配候选替换弱或重复尾位"}
GROUPS = {"main":"主分析","full":"完整 dev128","exposed":"已参与开发","changed":"仅变化（诊断）",
          "main_changed":"主分析仅变化（诊断）","exposed_changed":"已参与开发仅变化（诊断）"}
SUFF = {"sufficient":"充分","partial":"部分","missing":"不足","uncertain":"未决"}


def markdown(fields):
    return "| " + " | ".join(str(field).replace("|","／").replace("\n"," ").replace("<","&lt;").replace(">","&gt;")
                             for field in fields) + " |\n"


def table_header(fields):
    return markdown(fields) + markdown(["---"]*len(fields))


def tab_file(path,width):
    with path.open() as handle:
        values=list(csv.reader(handle,delimiter="\t"))
    assert all(len(row)==width for row in values), path
    lookup={row[0]:row[1:] for row in values}
    assert len(lookup)==len(values), path
    return lookup


def paired(values, rng, replicates):
    n=len(values)
    if not n:
        return {"n":0}
    cross=Counter((r["A"]["correct"],r["C"]["correct"]) for r in values)
    a_only,c_only=cross[True,False],cross[False,True]
    draws=rng.multinomial(n,[a_only/n,c_only/n,(n-a_only-c_only)/n],size=replicates)
    ci=np.quantile((draws[:,1]-draws[:,0])*100/n,[0.025,0.975]).tolist()
    a,c=cross[True,True]+a_only,cross[True,True]+c_only
    return {"n":n,"A_correct":a,"C_correct":c,"A_accuracy":a/n,"C_accuracy":c/n,
            "A_only":a_only,"C_only":c_only,"both_correct":cross[True,True],"both_wrong":cross[False,False],
            "delta_pp":(c-a)*100/n,"paired_bootstrap_95_pp":ci,
            "triggered":sum(r["triggered"] for r in values),
            "changed":sum(r["context_changed"] for r in values)}


def main(run):
    frozen=read_json(run/"freeze.json")
    verify_hashes(run,frozen["prepared_sha256"])
    verify_hashes(run,read_json(run/"retrieval_run.json")["output_sha256"])
    verify_hashes(run,read_json(run/"qa_run.json")["output_sha256"])
    sample=read_json(run/"sample_manifest.json")
    a,c,decisions=(rows(run/name) for name in ("qa_A.jsonl","qa_C.jsonl","decisions.jsonl"))
    uids=sample["all_uids"]
    main_ids=set(sample["main_uids"])
    exposed=set(sample["development_exposed_uids"])
    changed={uid for uid in uids if decisions[uid]["context_changed"]}
    assert set(uids)==set(a)==set(c)==set(decisions)==main_ids|exposed
    assert len(uids)==128 and not main_ids&exposed
    evidence=tab_file(run/"ai_context_review.tsv",6)
    answers=tab_file(run/"ai_answer_review.tsv",6)
    assert set(evidence)==set(answers)==changed
    full=[]
    for uid in uids:
        d=decisions[uid]
        assert a[uid]["retrieved_ids"]==d["contexts"]["A"] and c[uid]["retrieved_ids"]==d["contexts"]["C"]
        assert a[uid]["question_type"]==c[uid]["question_type"]
        if uid not in changed:
            assert a[uid]["agent_key"]==c[uid]["agent_key"] and a[uid]["judge_key"]==c[uid]["judge_key"]
            assert a[uid]["judge_input_answer"]==c[uid]["judge_input_answer"] and a[uid]["correct"]==c[uid]["correct"]
        review=None
        if uid in changed:
            sa,sc,event,ids,context_note=evidence[uid]
            va,vc,primary,dispute,answer_note=answers[uid]
            assert sa in SUFF and sc in SUFF and va in "CWU" and vc in "CWU"
            review={"reviewer":"AI","A_sufficiency":sa,"C_sufficiency":sc,"evidence_change":event,
                    "message_ids":ids.split(","),"context_note":context_note,
                    "A_verdict":va,"C_verdict":vc,"primary_outcome":primary,
                    "judge_or_reference_dispute":dispute,"answer_note":answer_note}
        full.append({
            "uid":uid,"sample":"main" if uid in main_ids else "exposed","question_type":a[uid]["question_type"],
            "question":a[uid]["question"],"reference_answer":a[uid]["reference_answer"],
            **{key:d[key] for key in ("triggered","context_changed","slot","removed_id","removed_rank",
                                   "inserted_id","inserted_rank","reason","contexts")},
            **{l:{"correct":v["correct"],"answer":v["agent"]["answer"],"judge_input":v["judge_input_answer"],
                  "judge_reasoning":v["judge"]["reasoning"],"origins":v["origins"]} for l,v in (("A",a[uid]),("C",c[uid]))},
            "AI_review":review,
        })
    rng=np.random.default_rng(frozen["bootstrap"]["seed"])
    rep=frozen["bootstrap"]["replicates"]
    groups={"main":[r for r in full if r["sample"]=="main"],"full":full,
            "exposed":[r for r in full if r["sample"]=="exposed"],
            "changed":[r for r in full if r["context_changed"]],
            "main_changed":[r for r in full if r["sample"]=="main" and r["context_changed"]],
            "exposed_changed":[r for r in full if r["sample"]=="exposed" and r["context_changed"]]}
    summary={}
    for name, values in groups.items():
        summary[name]={"all":paired(values,rng,rep)}
        summary[name].update({k:paired([r for r in values if r["question_type"]==k],rng,rep)
                              for k in QUESTION_TYPES})
    reviewed={}
    for name,items in groups.items():
        own=[r for r in items if r["AI_review"]]
        statuses=Counter((r["AI_review"]["A_verdict"],r["AI_review"]["C_verdict"]) for r in own)
        reviewed[name]={
            "reviewed_changed":len(own),"C_only":statuses["W","C"],"A_only":statuses["C","W"],
            "net_confirmed":statuses["W","C"]-statuses["C","W"],
            "unresolved":sum(count for pair,count in statuses.items() if "U" in pair),
            "original_sufficient_changed":sum(r["AI_review"]["A_sufficiency"]=="sufficient" for r in own),
            "sufficient_to_partial_or_missing":sum(r["AI_review"]["A_sufficiency"]=="sufficient" and
                                                     r["AI_review"]["C_sufficiency"] in {"partial","missing"} for r in own),
            "abstention_regressions":sum(r["question_type"]=="abstention" and r["AI_review"]["A_verdict"]=="C" and
                                         r["AI_review"]["C_verdict"]=="W" for r in own),
            "review_outcomes":dict(Counter(r["AI_review"]["primary_outcome"] for r in own)),
        }

    write_rows(run/"paired_per_question.jsonl",full)
    write_json(run/"paired_summary.json",{"command":shlex.join([sys.executable,*sys.argv]),"automatic":summary,
               "AI_review_changed_only":reviewed,"bootstrap":frozen["bootstrap"],
               "answer_truncations":{k:sum(r["agent"]["cost"]["finish_reason"]=="length" for r in v.values()) for k,v in (("A",a),("C",c))},
               "judge_truncations":{k:sum(r["judge"]["cost"]["finish_reason"]=="length" for r in v.values()) for k,v in (("A",a),("C",c))},
               "unclear_judges":{k:sum(r["judge_parse_unclear"] for r in v.values()) for k,v in (("A",a),("C",c))},
               "audit_sha256":{p:sha256(run/p) for p in ("ai_context_review.tsv","ai_answer_review.tsv")}})
    text=("# A/C 配对汇总｜原自动判分\n\n"
          "每行在同一批 UID 上计算 C−A。95% 区间用题级配对百分位 bootstrap，各行按同题差值重采样 20,000 次。"
          "没有观测到翻转时经验区间可能退化为 [0,0]，不能外推为零效应。"
          "仅变化组按检索触发选择，用于机制诊断。百分点作 pp。\n\n")
    head=["样本","题型","题数","A 对（准确率）","C 对（准确率）","C−A (pp)","仅 A 对","仅 C 对","95% 区间 (pp)","触发率","实际变化"]
    text+=table_header(head)
    for group,items in summary.items():
        lines=items.items() if group in {"main","full","exposed","changed"} else [("all",items["all"])]
        for category,value in lines:
            label=KIND.get(category,"总体")
            if not (n:=value["n"]):
                text+=markdown([GROUPS[group],label,0]+["—"]*8)
                continue
            low,high=value["paired_bootstrap_95_pp"]
            text+=markdown([GROUPS[group],label,n,f"{value['A_correct']}（{value['A_accuracy']:.2%}）",
                            f"{value['C_correct']}（{value['C_accuracy']:.2%}）",f"{value['delta_pp']:+.2f}",
                            value["A_only"],value["C_only"],f"[{low:+.2f}, {high:+.2f}]",
                            f"{value['triggered']}/{n}（{value['triggered']/n:.2%}）",value["changed"]])
    text+="\n## 已核对的语义变化\n\n"+table_header(["样本","复核题","仅 A 对","仅 C 对","净变化","未决","原证据充分","至部分／不足","拒答退步"])
    for name in ("main","full","exposed"):
        r=reviewed[name]
        text+=markdown([GROUPS[name],r["reviewed_changed"],r["A_only"],r["C_only"],r["net_confirmed"],r["unresolved"],
                        r["original_sufficient_changed"],r["sufficient_to_partial_or_missing"],r["abstention_regressions"]])
    text+="\nAI 复核只覆盖实际上下文变化的题。原自动分保留，复核结果不用作未复核问题的全量正确率。\n"
    (run/"paired_summary.md").write_text(text)
    verdict={"C":"对","W":"错","U":"未决"}
    audit=("# 实际补位的逐题证据与问答复核\n\n"
           "涵盖全部实际上下文变化题，包括自动分相同但证据或答案变化的题。"
           "根据实际提供的消息、提问范围和参考答案核查，标签为 AI 判断。\n\n")
    audit+=table_header(["UID","样本","移出→补入（原排名）","证据 A／C","消息 ID 与引用","原自动 A／C","AI A／C","主要结论","裁判／参考","回答核对"])
    for r in full:
        if not (v:=r["AI_review"]):
            continue
        audit+=markdown([r["uid"],GROUPS[r["sample"]],
                         f"{r['removed_id']} #{r['removed_rank']} → {r['inserted_id']} #{r['inserted_rank']}",
                         f"{SUFF[v['A_sufficiency']]}／{SUFF[v['C_sufficiency']]}",
                         ", ".join(v["message_ids"])+"。"+v["context_note"],
                         "／".join("对" if r[l]["correct"] else "错" for l in "AC"),
                         "／".join(verdict[v[f"{l}_verdict"]] for l in "AC"),
                         v["primary_outcome"],v["judge_or_reference_dispute"],v["answer_note"]])
    (run/"ai_changed_case_review.md").write_text(audit)
    tabs="# dev128 逐题检索与问答索引\n\n完整回答、裁判和复用来源见逐题 JSONL。表中长回答仅显示前段。\n\n"
    tabs+=table_header(["UID","样本","触发","移出","补入","规则理由","原自动 A／C","A 答案","C 答案"])
    for r in full:
        short=lambda t: t if len(t)<=175 else t[:175]+"…"
        tabs+=markdown([r["uid"],GROUPS[r["sample"]],"是" if r["triggered"] else "否",
                        f"{r['removed_id']} #{r['removed_rank']}" if r["triggered"] else "—",
                        f"{r['inserted_id']} #{r['inserted_rank']}" if r["triggered"] else "—",
                        REASON[r["reason"]],"／".join("对" if r[l]["correct"] else "错" for l in "AC"),
                        short(r["A"]["answer"]),short(r["C"]["answer"])])
    (run/"per_question.md").write_text(tabs)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run-dir",type=Path,required=True)
    main(p.parse_args().run_dir.resolve())
