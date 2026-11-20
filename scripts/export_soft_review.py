#!/usr/bin/env python3
"""Export matched changes for evidence review; never changes automatic scores."""
import argparse
import csv
import json
import re
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from group_memory.common import ROOT, now, write_json
from summarize_soft_results import records


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run-dir",type=Path,default=ROOT/"results/soft_rerank_20261118")
    args=p.parse_args();run=args.run_dir
    manifest=json.loads((run/"run_manifest.json").read_text())
    assert manifest["status"]=="complete"
    ref=Path(manifest["baseline_reference"])
    maps={m:records((ref if m in ["bm25","dense"] else run)/f"qa_{m}") for m in ["full","fusion","no_person","no_group","no_scope","bm25","dense"]}
    cases=[];queue=[]
    for method in ["fusion","no_person","no_group","no_scope","bm25","dense"]:
        for uid,full in sorted(maps["full"].items()):
            other=maps[method][uid]
            full_ids=[h["msg_node"] for h in full["retrieved"]];other_ids=[h["msg_node"] for h in other["retrieved"]]
            if full_ids==other_ids:continue
            outcome="both_correct" if full["correct"] and other["correct"] else "full_only" if full["correct"] else "other_only" if other["correct"] else "both_wrong"
            # Include every verdict disagreement and every group-only context change.
            if full["correct"]==other["correct"] and method!="no_group":continue
            case={"comparison":f"full_vs_{method}","uid":uid,"outcome":outcome,
                  "question_type":full["question_type"],"question":full["question"],"gold_answer":full["gold_answer"],"targets":full["targets"],
                  "full_correct":full["correct"],"other_correct":other["correct"],
                  "full_answer":full["agent_answer"],"other_answer":other["agent_answer"],
                  "normalized_answer_equal_review_flag":re.findall(r"\w+",full["agent_answer"].casefold())==re.findall(r"\w+",other["agent_answer"].casefold()),
                  "full_judge_reasoning":full["judge_reasoning"],"other_judge_reasoning":other["judge_reasoning"],
                  "full_ids":full_ids,"other_ids":other_ids,
                  "added_by_full":[h for h in full["retrieved"] if h["msg_node"] not in other_ids],
                  "removed_by_full":[h for h in other["retrieved"] if h["msg_node"] not in full_ids],
                  "full_context":full["retrieved"],"other_context":other["retrieved"]}
            cases.append(case)
            queue.append({k:case[k] for k in ["comparison","uid","question_type","outcome","full_correct","other_correct","normalized_answer_equal_review_flag","question"]}|{
                "reviewer":"","root_cause":"","support_ids":"","judge_dispute":"","review_note":""})
    out=run/"analysis";out.mkdir(exist_ok=True)
    write_json(out/"review_cases.json",{"created_at":now(),"selection":"All full-vs-control automatic verdict disagreements, plus all full-vs-no_group context changes; purposeful, not a representative error-rate sample.","cases":cases})
    with (out/"human_review_queue.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(queue[0]));w.writeheader();w.writerows(queue)
    print(json.dumps({"comparison_cases":len(cases),"unique_questions":len({r['uid'] for r in cases}),"human_reviews_completed_by_this_script":0}))


if __name__=="__main__":main()
