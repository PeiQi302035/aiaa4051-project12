#!/usr/bin/env python3
"""Verify the frozen held-out predictions and export matched metrics and review inputs."""
import argparse
from collections import Counter
from datetime import datetime
import json
from math import comb
from pathlib import Path
import re
import sqlite3

from prepare_date_annotation_qa import annotate_passage
from rejudge_qa32_outer_brackets import drop_outer_brackets
from run_qa import make_agent_prompt
from run_final_eval299 import chat_request, read_json, request_hash
from group_memory.common import ROOT, now, official_modules, sha256, write_json


PAIRS = {
    "annotation_on_e5":("dense","dense_inline"),
    "annotation_on_reply_date":("reply_phase_action_date","reply_phase_action_date_inline"),
    "retrieval_on_original":("dense","reply_phase_action_date"),
    "retrieval_on_annotated":("dense_inline","reply_phase_action_date_inline"),
    "combined_vs_e5_original":("dense","reply_phase_action_date_inline"),
}


def read_retrieval(run, conditions):
    return {
        c:{r["uid"]:r for r in map(json.loads,(run/f"retrieval_{c}.jsonl").read_text().splitlines())}
        for c in conditions
    }


def load_completed(run, conditions):
    rows = {c:{} for c in conditions}
    with sqlite3.connect(f"file:{run / 'qa.sqlite3'}?mode=ro", uri=True) as db:
        for condition, uid, result in db.execute("SELECT condition,uid,result FROM predictions ORDER BY rowid"):
            rows[condition][uid] = json.loads(result)
        records = [(key,role,uid,condition,json.loads(result)) for key,role,uid,condition,result in db.execute(
            "SELECT key,role,uid,origin_condition,result FROM responses")]
    return rows, records


def review_inputs(run, conditions, rows, retrieval):
    """Emit only complete four-way disagreements, including source ranks and judge output."""
    complete = set.intersection(*(set(rows[c]) for c in conditions))
    review = {}
    for uid in sorted(complete):
        outcomes = {c:rows[c][uid]["correct"] for c in conditions}
        if len(set(outcomes.values())) == 1:
            continue
        first = rows[conditions[0]][uid]
        by_condition = {}
        for c in conditions:
            pred = rows[c][uid]
            all_hits = retrieval[c][uid]["retrieved"]
            cited = set(int(rank) for rank in re.findall(r"\[(10|[1-9])\]", pred["agent_reasoning"]))
            by_condition[c] = {
                "correct":pred["correct"], "agent_answer":pred["agent_answer"],
                "judge_input_answer":pred["judge_input_answer"], "judge_answer":pred["judge_answer"],
                "judge_reasoning":pred["judge_reasoning"], "agent_reasoning":pred["agent_reasoning"],
                "agent_finish_reason":pred["agent_cost"]["finish_reason"],
                "judge_finish_reason":pred["judge_cost"]["finish_reason"],
                "cited_hits":[h["msg_node"] for h in all_hits if h["rank"] in cited],
                "retrieved_ids":pred["retrieved_ids"], "agent_key":pred["agent_key"], "judge_key":pred["judge_key"],
            }
        review[uid] = {"uid":uid,"question":first["question"],"gold_answer":first["gold_answer"],
                       "conditions":by_condition}
    dest = run/"verdict_disagreements.json"
    write_json(dest,review)
    return review


def summarize_resources(records):
    details = [r["cost"] for r in records]
    return {
        "requests":len(details), "request_seconds":sum(r["seconds"] for r in details),
        "input_tokens":sum(r["input_tokens"] for r in details),
        "output_tokens":sum(r["output_tokens"] for r in details),
        "peak_mlx_allocated_bytes":max((r["server"].get("mlx_peak_allocated_bytes",0) for r in details),default=0),
        "peak_model_process_rss_bytes":max((r["server"].get("sampled_peak_process_rss_bytes",0)
                                           for r in details),default=0),
    }


def summarize_matched(rows):
    matched = {}
    for name,(a,b) in PAIRS.items():
        transitions = Counter()
        flips = {"gained":[],"lost":[]}
        for uid in rows[a]:
            pair = (rows[a][uid]["correct"],rows[b][uid]["correct"])
            transitions[pair] += 1
            if pair == (False,True):
                flips["gained"].append(uid)
            if pair == (True,False):
                flips["lost"].append(uid)
        gain, loss = len(flips["gained"]),len(flips["lost"])
        total = len(rows[a])
        n_diff = gain+loss
        exact_p = min(1.0,2*sum(comb(n_diff,k) for k in range(min(gain,loss)+1))/2**n_diff)
        matched[name] = {"before":a,"after":b,"gained":gain,"lost":loss,
                         "both_correct":transitions[True,True],"both_incorrect":transitions[False,False],
                         "net_gain":gain-loss,"percentage_point_change":100*(gain-loss)/total,
                         "exact_paired_two_sided_p":exact_p,"uids":flips}
    return matched


def summarize(run):
    manifest_path = run/"run_manifest.json"
    manifest = read_json(manifest_path)
    assert manifest["status"] == "qa_complete"
    conditions = manifest["condition_order"]
    assert all(sha256(ROOT/path)==digest for path,digest in manifest["inputs_sha256"].items())
    assert all(sha256(run/path)==digest for path,digest in manifest["prepared_sha256"].items())
    split = read_json(run/"split_ids.json")["splits"]
    uids = set(split["eval"])
    assert len(uids) == 299 and not uids.intersection(split["dev"])
    gold = read_json(run/"reference_answers.json")
    assert set(gold) == uids
    retrieval = read_retrieval(run,conditions)
    rows, responses = load_completed(run,conditions)
    cache = {key:(role,uid,origin,pred) for key,role,uid,origin,pred in responses}
    assert len(cache) == len(responses)
    qa = read_json(run/"baseline_config.json")["qa"]
    system = {role:(run/f"{role}_system.txt").read_text().strip() for role in ("agent","judge")}
    official, _ = official_modules()
    for retriever in ("dense","reply_phase_action_date"):
        assert set(retrieval[retriever]) == set(retrieval[retriever+"_inline"]) == uids
        for uid, record in retrieval[retriever].items():
            inline = retrieval[retriever+"_inline"][uid]
            assert all(inline[k] == v for k,v in record.items() if k != "retrieved")
            for before,after in zip(record["retrieved"],inline["retrieved"],strict=True):
                assert all(after[k] == v for k,v in before.items() if k != "formatted_passage")
                assert annotate_passage(before["formatted_passage"])[0] == after["formatted_passage"]

    referenced = set()
    aggregates = {}
    for c, predictions in rows.items():
        assert set(predictions) == set(retrieval[c]) == uids
        for uid,r in predictions.items():
            row = retrieval[c][uid]
            assert len(row["retrieved"]) == 10 and len(set(r["retrieved_ids"])) == 10
            assert r["retrieved_ids"] == [h["msg_node"] for h in row["retrieved"]]
            assert r["question"] == row["question"] and r["gold_answer"] == gold[uid]
            normalized = drop_outer_brackets(r["agent_answer"])
            assert r["judge_input_answer"] == normalized
            prompts = {"agent":make_agent_prompt(row),
                       "judge":f"Question:\n{r['question']}\n\nGold Answer:\n{gold[uid]}\n\nAgent Answer:\n{normalized}\n"}
            for role,prompt in prompts.items():
                request = chat_request(qa,manifest["temperature"],role,system[role],prompt,uid)
                key = request_hash(request,qa["model_revision"])
                assert key == r[f"{role}_key"]
                referenced.add(key)
                cached_role,cached_uid,_,pred = cache[key]
                assert (cached_role,cached_uid) == (role,uid)
                assert r[f"{role}_cost"] == pred["cost"] and pred["cost"]["seed"] == request["seed"]
                assert all(r[f"{role}_{field}"] == pred[field] for field in ("raw_output","reasoning","answer"))
            parsed = official.parse_judgment(r["judge_answer"])
            assert r["correct"] is (parsed is True) and r["judge_parse_unclear"] is (parsed is None)
        by_role = {}
        for role in ("agent","judge"):
            logical = [cache[r[f"{role}_key"]][3] for r in predictions.values()]
            actual = [r for _,k,_,origin,r in responses if k==role and origin==c]
            by_role[role] = {"logical":summarize_resources(logical), "new":summarize_resources(actual),
                             "replayed_requests":len(logical)-len(actual)}
        breakdown = {}
        for field in ("domain","question_type"):
            breakdown[field] = {}
            for val in sorted({r[field] for r in predictions.values()}):
                group = [r for r in predictions.values() if r[field]==val]
                score = sum(r["correct"] for r in group)
                breakdown[field][val] = {"correct":score,"total":len(group),"accuracy":score/len(group)}
        count = sum(r["correct"] for r in predictions.values())
        aggregates[c] = {"correct":count, "total":len(predictions), "accuracy":count/len(predictions),
                         "bracket_pairs_removed":sum(r["agent_answer"]!=r["judge_input_answer"] for r in predictions.values()),
                         "agent_truncated":sum(r["agent_cost"]["finish_reason"]=="length" for r in predictions.values()),
                         "judge_truncated":sum(r["judge_cost"]["finish_reason"]=="length" for r in predictions.values()),
                         "judge_unclear":sum(r["judge_parse_unclear"] for r in predictions.values()),
                         "breakdown":breakdown,"resources":by_role}
        with (run/f"qa_{c}.jsonl").open("w") as out:
            for r in predictions.values():
                out.write(json.dumps(r,ensure_ascii=False)+"\n")
    assert referenced == set(cache)
    assert sum(role=="agent" for _,role,_,_,_ in responses) == manifest["planned_unique_answer_requests"]
    resources = read_json(run/"qa_resources.json")
    retrieval_resources = read_json(run/"retrieval_resources.json")
    assert resources["return_code"] == retrieval_resources["return_code"] == 0
    review = review_inputs(run,conditions,rows,retrieval)
    qa_wall_span = (datetime.fromisoformat(manifest["qa_completed_at"])-
                    datetime.fromisoformat(manifest["qa_started_at"])).total_seconds()
    stats = {"final_questions":299,"logical_predictions":1196,"verdict_disagreement_questions":len(review),
             "conditions":aggregates,"matched":summarize_matched(rows),
             "qa_elapsed_seconds_including_any_restarts":qa_wall_span,
             "qa_process_wall_seconds_last_invocation":resources["wall_seconds"],
             "qa_process_peak_rss_bytes_last_invocation":resources["kernel_max_child_rss_bytes"],
             "retrieval_wall_seconds":retrieval_resources["wall_seconds"],
             "retrieval_peak_rss_bytes":retrieval_resources["kernel_max_child_rss_bytes"],
             "all_executed":{"agent":summarize_resources([r for _,role,_,_,r in responses if role=="agent"]),
                             "judge":summarize_resources([r for _,role,_,_,r in responses if role=="judge"])}}
    write_json(run/"comparison.json",stats)
    manifest.update(status="qa_verified",verified_at=now(),final_questions_completed=299,
                    comparison="comparison.json",verdict_disagreements="verdict_disagreements.json")
    write_json(manifest_path,manifest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--snapshot-review", action="store_true")
    args = parser.parse_args()
    run = args.run_dir.resolve()
    if args.snapshot_review:
        conditions = read_json(run/"run_manifest.json")["condition_order"]
        rows,_ = load_completed(run,conditions)
        cases = review_inputs(run,conditions,rows,read_retrieval(run,conditions))
        print(f"{len(cases)} completed matched questions with verdict differences.",flush=True)
        return
    summarize(run)


if __name__ == "__main__":
    main()
