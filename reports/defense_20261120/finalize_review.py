"""Verify the locked blind review and total the independent evidence labels."""
import csv
from collections import Counter
from hashlib import sha256
import json

from prepare import AUDIT, HERE, CELLS, cell, write_json, write_jsonl

LABELS = {"C":"支持且答全", "W":"错误或无充分支持", "F":"语义可解，日期格式不足",
          "P":"部分支持", "U":"未决"}
FORMAT_ONLY = {"J002":2, "J006":1, "J024":2, "J048":1, "J053":2, "J059":1}


def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def ai_pair(a, b):
    if "U" in (a,b):
        return "unresolved"
    if "F" in (a,b):
        return "format"
    if "P" in (a,b):
        return "partial"
    return cell(a=="C",b=="C")


def assessment(verdict, auto):
    if verdict == "U":
        return "待核证据或参考"
    if verdict == "F":
        return "相对日语义可解，绝对日期格式有差异"
    if verdict == "P":
        return "语义覆盖或附加主张待确认"
    if auto != (verdict == "C"):
        return "原裁判过宽" if auto else "原裁判过严"
    return "与复核一致"


def review():
    hashes = json.loads((AUDIT/"blind_freeze_sha256.json").read_text())
    for name, expected in hashes.items():
        assert sha256((AUDIT/name).read_bytes()).hexdigest() == expected, name
    notes = {row["case"]:row for row in csv.DictReader((AUDIT/"ai_blind_notes.tsv").open(),delimiter="\t")}
    blind = {row["case"]:row for row in rows(AUDIT/"blind/cases.jsonl")}
    join = {row["case"]:row for row in rows(AUDIT/"unblind_key.jsonl")}
    design = json.loads((AUDIT/"sample_lock.json").read_text())
    strata = {row["case"]:row["stratum"] for row in design["sample"]}
    assert set(notes) == set(blind) == set(join) == set(strata) and len(notes) == 69

    changes = {
        "J060":{
            "v2":"C",
            "ref":"clear",
            "citations":"Msg_7772|Last time we skipped dependency checks, formatting drift showed up fast;Msg_7772|please validate edge-case shapes by Friday;Msg_20007|I need eyes from @analytics and @ops on two things;Msg_20007|reply with blockers or sign-off by EOD tomorrow",
            "answer2_review":"复看 Msg_20007 完整末句，7/17 的 tomorrow 给两队 7/18 回报截止；Msg_7772 的 Friday 也支持同一项目的 7/18。",
            "second_pass":"初审摘句遗漏 Msg_20007 的末句，解匿名后据全文将答案 2 由未决改为支持。",
        },
        "J020":{"citations":"Msg_24658|tightening a few edge cases around incident-response scenarios;Msg_24658|making sure security and ops are aligned;Msg_29433|incident-escalation edge cases are still unresolved",
                "second_pass":"以 Msg_29433 核对升级边界仍未决。答案 1 的冻结表述维持部分支持。"},
        "J043":{"citations":"Msg_5891|I’d set a 4pm local cutoff;Msg_12757|please post the live field gap, named owner, and same-day SLA;Msg_20455|@Ops posts owner, same-day SLA",
                "second_pass":"旧复核倾向认定拒答较严谨。复看全文，两个不同规范均能对应泛指的 spec。4pm 明确是提议，维持两答未决。"},
        "J050":{"citations":"Msg_24256|Treasury should post the owner split and live-trail/archive-read-only path;Msg_24256|by Friday;Msg_21595|Treasury should post the owner split and audit-trail location today",
                "second_pass":"7/17 23:59:57 的 today 和一秒后的 Friday 来自不同发帖人及回复链，没有明确覆盖关系。"},
    }
    totals = {k:Counter() for k in CELLS}
    per_answer = Counter()
    output, pair_results = [], []
    for key, original in notes.items():
        note = original | changes.get(key, {})
        packet = blind[key]
        assert join[key]["uid"] == packet["uid"]
        passages = {m["id"]:m["passage"] for m in packet["sources"]}
        cited = [item.split("|",1) for item in note["citations"].split(";")]
        assert all(phrase in passages[id] for id,phrase in cited), (key,cited)
        decoded = {}
        review_row = {"case":key,"uid":packet["uid"],"question":packet["question"],
                      "reference":packet["reference"],"reference_status":note["ref"],
                      "evidence":[{"id":id,"quote":phrase} for id,phrase in cited],
                      "second_pass":note.get("second_pass"),"reviewer":"Codex AI"}
        for j in (1,2):
            old = join[key]["answers"][str(j)]
            verdict = note[f"v{j}"]
            if FORMAT_ONLY.get(key) == j:
                assert verdict == "P"
                verdict = "F"
            flag = assessment(verdict,old["original_correct"])
            per_answer[flag] += 1
            decoded[old["condition"]] = verdict
            output.append(review_row | {
                "anonymous_answer":j,"condition":old["condition"],
                "answer":packet["answers"][str(j)],"original_answer":old["original_answer"],
                "original_correct":old["original_correct"],"original_judge_verdict":old["judge_verdict"],
                "verdict":verdict,"evidence_support":LABELS[verdict],"judge_discrepancy":flag,
                "answer_review":note[f"answer{j}_review"],
            })
        a,b = (decoded[k] for k in ("dense","dense_inline"))
        result = ai_pair(a,b)
        totals[strata[key]][result] += 1
        pair_results.append(review_row | {"auto_stratum":strata[key],"AI_raw":a,"AI_annotation":b,
                                         "AI_pair":result})
    write_jsonl(AUDIT/"ai_answer_review.jsonl",output)
    write_jsonl(AUDIT/"ai_pair_review.jsonl",pair_results)
    summary = {
        "reviewer":"Codex AI", "reviewed_pairs":len(pair_results), "reviewed_answers":len(output),
        "reviewed_cells":{k:dict(sorted(v.items())) for k,v in totals.items()},
        "answer_flags":dict(sorted(per_answer.items())),
        "reference_flags":dict(sorted(Counter(x["reference_status"] for x in pair_results).items())),
    }
    write_json(AUDIT/"review_summary.json",summary)
    with (AUDIT/"AI_REVIEW_TABLE.md").open("w") as out:
        out.write("# 299 主结果｜AI 逐份证据复核\n\nC 支持且答全，W 错误或无充分支持，F 语义可解但日期格式不足，P 部分支持，U 未决。只读存档。所有自动分在右侧复核记录中保留。证据来自每题共用的原 E5 Top 10。\n\n")
        for p in pair_results:
            out.write(f'## {p["case"]} · {p["uid"]}\n\n{p["question"]}\n\n**参考**　{p["reference"]} · 证据对照 {p["reference_status"]}\n\n')
            for x in (x for x in output if x["case"] == p["case"]):
                method = "E5 原文" if x["condition"]=="dense" else "E5＋日期标注"
                auto = "对" if x["original_correct"] else "错"
                out.write(f'**{method}（匿名 {x["anonymous_answer"]}）**　原自动 {auto} · AI {x["evidence_support"]} · {x["judge_discrepancy"]}\n\n{x["answer"]}\n\n{x["answer_review"]}\n\n')
            for cite in p["evidence"]:
                out.write(f'- `{cite["id"]}` 「{cite["quote"]}」\n')
            if p["second_pass"]:
                out.write(f'\n**再核对**　{p["second_pass"]}\n')
            out.write("\n")
    print(json.dumps(summary,ensure_ascii=False,indent=2))


if __name__ == "__main__":
    review()
