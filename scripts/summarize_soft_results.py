#!/usr/bin/env python3
"""Validate complete matched conditions and summarize accuracy, cost, memory and ablations."""
import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from group_memory.common import ROOT, UPSTREAM, now, official_modules, sha256, upstream_commit, write_json
from group_memory.soft_rerank import VARIANTS
from run_soft_qa import pair_key, request_seed


def records(folder):
    rows=[r for p in sorted(folder.glob("*.jsonl")) for r in map(json.loads,p.read_text().splitlines())]
    assert len(rows)==len({r["uid"] for r in rows})
    return {r["uid"]:r for r in rows}


def write_csv(path,rows):
    with path.open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--run-dir",type=Path,default=ROOT/"results/soft_rerank_20261118")
    args=p.parse_args();run=args.run_dir;manifest=json.loads((run/"run_manifest.json").read_text())
    assert manifest["status"]=="complete","All conditions must finish before publishing summary"
    for name,digest in manifest["inputs_sha256"].items():assert sha256(run/name)==digest,name
    for field in ["retrieval_code_sha256","qa_code_sha256","source_sha256"]:
        for name,digest in manifest.get(field,{}).items():assert sha256(ROOT/name)==digest,name
    ref=Path(manifest["baseline_reference"]);config=json.loads((run/"baseline_config.json").read_text());weights=json.loads((run/"method_config.json").read_text())["weights"]
    baseline_validation=json.loads((ref/"analysis/validation.json").read_text())
    baseline_manifest=json.loads((ref/"run_manifest.json").read_text())
    for name,digest in baseline_manifest["input_sha256"].items():assert sha256(ref/name)==digest,name
    data_manifest=json.loads((ref/"data_manifest.json").read_text())
    for source in data_manifest["source_files"]:assert sha256(ROOT/source["path"])==source["sha256"],source["path"]
    for name,digest in baseline_validation["baseline_code_sha256"].items():assert sha256(ROOT/name)==digest,name
    assert upstream_commit()==manifest["upstream_commit"]
    assert config==json.loads((ref/"baseline_config.json").read_text())
    assert sha256(run/"split_ids.json")==sha256(ref/"split_ids.json")
    server=json.loads((run/"server_health_at_qa_start.json").read_text())
    assert server["ready"] and server["revision"]==config["qa"]["model_revision"]
    assert {server["model"]}=={config["qa"]["agent_model"],config["qa"]["judge_model"]}
    split=json.loads((run/"split_ids.json").read_text())["splits"];expected=set(split["dev"])
    assert len(expected)==128 and not expected&set(split["eval"])
    official,_=official_modules();agent=(UPSTREAM/"prompts/hipporag_agent_system.txt").read_text().strip();judge=(UPSTREAM/"prompts/hipporag_judge_system.txt").read_text().strip()
    maps={m:records(ref/f"qa_{m}") for m in ["bm25","dense"]}
    maps.update({m:records(run/f"qa_{m}") for m in VARIANTS})
    retrieval={m:records(run/f"retrieval_{m}") for m in VARIANTS}
    methods={};input_outputs={};all_rows=[]
    for method,rows in maps.items():
        assert set(rows)==expected
        by_type=defaultdict(lambda:[0,0]);by_domain=defaultdict(lambda:[0,0])
        for uid,r in rows.items():
            assert "error_type" not in r
            assert r["question"]==maps["full"][uid]["question"] and r["gold_answer"]==maps["full"][uid]["gold_answer"]
            assert official.parse_judgment(r["judge_answer"])==r["correct"]
            for role in ["agent","judge"]:assert r[f"{role}_cost"]["seed"]==request_seed(config["qa"]["seed"],uid,role)
            by_type[r["question_type"]][0]+=int(r["correct"]);by_type[r["question_type"]][1]+=1
            by_domain[r["domain"]][0]+=int(r["correct"]);by_domain[r["domain"]][1]+=1
            if method in VARIANTS:
                assert r["candidate_fingerprint"]==maps["full"][uid]["candidate_fingerprint"]
                assert r["retrieved"]==retrieval[method][uid]["retrieved"]
                assert len(r["retrieved"])==len({h["msg_node"] for h in r["retrieved"]})==10
                key=pair_key(r,r["gold_answer"],config["qa"],agent,judge);assert key==r["cache_info"]["key"]
                value=(r["agent_answer"],r["judge_answer"],r["correct"])
                assert key not in input_outputs or input_outputs[key]==value,"Identical seeded inputs must use one replay outcome"
                input_outputs[key]=value
                for h in r["retrieved"]:
                    trace=h["rerank_trace"];f=trace["features"];flags=VARIANTS[method]
                    score=trace["content_score"]+(weights["group"]*f["group"] if flags["group"] else 0)+(weights["phase"]*f["phase"] if flags["phase"] else 0)
                    if flags["person"]:score+=weights["speaker"]*f["speaker"]+weights["relation"]*f["relation"]
                    assert abs(score-trace["score_before_diversity"])<1e-9
                    assert abs(score-trace["redundancy_penalty"]-h["score"])<1e-9
            all_rows.append({"method":method,"uid":uid,"domain":r["domain"],"question_type":r["question_type"],"correct":r["correct"],
                             "cache_reused":r.get("cache_info",{}).get("reused",False),"question":r["question"],"gold_answer":r["gold_answer"],
                             "agent_answer":r["agent_answer"],"judge_reasoning":r.get("judge_reasoning","")})
        costs=[r[f"{role}_cost"] for r in rows.values() for role in ["agent","judge"]]
        is_new=method in VARIANTS
        folder=run if is_new else ref
        rr=json.loads((folder/f"{method}_retrieval_resources.json").read_text());qr=json.loads((folder/f"{method}_qa_resources.json").read_text())
        assert rr["return_code"]==qr["return_code"]==0
        qa=json.loads((folder/f"qa_{method}/summary.json").read_text())
        reused=sum(r["cache_info"]["reused"] for r in rows.values()) if is_new else 0
        correct=sum(r["correct"] for r in rows.values());assert correct==qa["correct"]
        methods[method]={"correct":correct,"total":128,"accuracy":correct/128,"by_type":dict(by_type),"by_domain":dict(by_domain),
            "measurement_source":"current_cached_suite" if is_new else "frozen_20261116_baseline",
            "retrieval_wall_seconds":rr["wall_seconds"],"retrieval_kernel_peak_rss_bytes":rr["kernel_max_child_rss_bytes"],
            "qa_wall_seconds_observed":qr["wall_seconds"],"qa_wall_is_incremental_with_replay":is_new,
            "qa_request_seconds_equivalent_observed":sum(c["seconds"] for c in costs),
            "logical_peak_mlx_bytes_including_replay_sources":max(c["server"]["mlx_peak_allocated_bytes"] for c in costs),
            "qa_client_peak_rss_bytes":qr["sampled_peak_process_tree_rss_bytes"],"reused_pairs":reused,
            "actual_new_api_calls":qa["actual_new_api_calls"] if is_new else 0,
            "original_baseline_api_calls":0 if is_new else 256,
            "input_tokens_logical":sum(c["input_tokens"] for c in costs),"output_tokens_logical":sum(c["output_tokens"] for c in costs),
            "agent_truncated":sum(r["agent_cost"]["finish_reason"]=="length" for r in rows.values()),
            "judge_truncated":sum(r["judge_cost"]["finish_reason"]=="length" for r in rows.values()),"api_failures":qa["api_failures"],
            "executed_peak_mlx_bytes":None}
        if is_new:
            assert qa["total"]==128 and qa["reused_pairs"]==reused and qa["actual_new_api_calls"]==2*(128-reused)
            methods[method]["executed_peak_mlx_bytes"]=qa["executed_peak_mlx_bytes"] or None
    comparisons={};paired_rows=[]
    for method in ["bm25","dense","fusion","no_person","no_group","no_scope"]:
        counts=Counter();changed=sets_changed=0
        for uid in sorted(expected):
            full=maps["full"][uid];other=maps[method][uid]
            outcome="both_correct" if full["correct"] and other["correct"] else "full_only" if full["correct"] else "other_only" if other["correct"] else "both_wrong"
            counts[outcome]+=1
            a=[h["msg_node"] for h in full["retrieved"]];b=[h["msg_node"] for h in other["retrieved"]]
            changed+=int(a!=b);sets_changed+=int(set(a)!=set(b))
            paired_rows.append({"comparison":f"full_vs_{method}","uid":uid,"question_type":full["question_type"],"full_correct":full["correct"],
                "other_correct":other["correct"],"outcome":outcome,"context_changed":a!=b,"message_set_changed":set(a)!=set(b),
                "full_answer":full["agent_answer"],"other_answer":other["agent_answer"]})
        comparisons[method]={**dict(counts),"accuracy_difference_points":100*(methods["full"]["accuracy"]-methods[method]["accuracy"]),
                             "ordered_contexts_changed":changed,"message_sets_changed":sets_changed}
    out=run/"analysis";out.mkdir(exist_ok=True)
    write_csv(out/"all_predictions.csv",all_rows);write_csv(out/"paired_comparisons.csv",paired_rows)
    write_csv(out/"resource_accuracy_table.csv",[{k:v for k,v in row.items() if k not in ["by_type","by_domain"]}|{"method":method} for method,row in methods.items()])
    phase_counts=Counter();phase_changed=0
    for uid in sorted(expected):
        with_phase=maps["no_group"][uid];without_phase=maps["no_scope"][uid]
        phase_counts["both_correct" if with_phase["correct"] and without_phase["correct"] else "with_phase_only" if with_phase["correct"] else "without_phase_only" if without_phase["correct"] else "both_wrong"]+=1
        phase_changed+=int([h["msg_node"] for h in with_phase["retrieved"]]!=[h["msg_node"] for h in without_phase["retrieved"]])
    phase_comparison={**dict(phase_counts),"accuracy_difference_points":100*(methods["no_group"]["accuracy"]-methods["no_scope"]["accuracy"]),
                      "ordered_contexts_changed":phase_changed,"interpretation":"Conditional phase effect with group scoring disabled and person scoring enabled; not a full factorial interaction analysis."}
    retrieval_summary=json.loads((run/"retrieval_full/summary.json").read_text())
    triggers={feature:sum(domain['feature_trigger_question_counts'][feature] for domain in retrieval_summary['domains'].values()) for feature in ['group','phase','speaker','relation']}
    report={"created_at":now(),"questions":128,"final_eval_questions_run":0,"methods":methods,"full_vs":comparisons,"phase_without_group":phase_comparison,
            "feature_trigger_questions_in_candidate_pool":triggers,
            "new_unique_pair_evaluations":sum(row["actual_new_api_calls"] for row in methods.values())//2,
            "new_chat_api_calls":sum(row["actual_new_api_calls"] for row in methods.values()),
            "new_unique_answer_truncations":sum(r["agent_cost"]["finish_reason"]=="length" and not r["cache_info"]["reused"] for m in VARIANTS for r in maps[m].values()),
            "notes":["Same-input cached replay uses the same model prompts, revision, limits, role seeds and judge reference.",
                     "Equivalent request seconds and MLX peaks include observed replay-source metrics; they are not fresh uncached per-condition measurements.",
                     "Actual per-condition QA wall time measures incremental work, not a speed ranking of methods.",
                     "Baseline resource measurements were obtained on 2026-11-16; new conditions are from the current run.",
                     "All feature values are computed before ablation weights are disabled; these are functional, not optimized-compute ablations.",
                     "Same quantized Qwen3-4B supplies answers and judge; retain raw verdicts and separately audit disagreements."]}
    write_json(out/"summary.json",report)
    write_json(out/"validation.json",{
        "created_at":now(),"status":"passed","questions_per_method":128,"method_count":len(maps),
        "total_predictions":len(all_rows),"development_only":True,"final_eval_questions_run":0,
        "checks":["Frozen data/config/code hashes and upstream commit match",
                  "Original baseline configuration and source hashes unchanged",
                  "128 unique matching development IDs per condition; no final-evaluation IDs",
                  "Same question, reference and per-question role seeds across conditions",
                  "Same 100-candidate fingerprint across all five new conditions",
                  "QA contexts equal saved retrieval output; exactly 10 unique messages",
                  "Ablation score arithmetic and diversity penalty match frozen weights",
                  "Official judge parser reproduces saved automatic scores",
                  "Exact-input replay keys and answers/verdicts agree",
                  "All measured stages exit 0; successful new-call counts match cache records"],
        "summary_sha256":sha256(out/"summary.json"),
        "source_sha256":{name:sha256(ROOT/name) for name in ["scripts/summarize_soft_results.py","scripts/run_soft_qa.py","src/group_memory/soft_rerank.py"]}})
    print(json.dumps({"accuracy":{m:f"{v['correct']}/128" for m,v in methods.items()},"new_calls":report["new_chat_api_calls"],"full_vs":comparisons},ensure_ascii=False,indent=2))


if __name__=="__main__":main()
