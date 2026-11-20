#!/usr/bin/env python3
"""Run a small gated A/C check with frozen requests and exact historic A replay."""
import argparse
import fcntl
import json
from pathlib import Path
import shlex
import sys
import time

import httpx
from openai import OpenAI

from group_memory.common import ROOT, now, official_modules, sha256, write_json
from prepare_date_annotation_qa import read_json
from rejudge_qa32_outer_brackets import drop_outer_brackets
from run_conditional_backfill import PILOT, checked_dev, rows, write_rows
from run_dev_date_binding import answer_request, judge_request, safe_call
from run_final_eval299 import open_progress, request_hash


def command():
    return shlex.join([sys.executable, *sys.argv])


def prepare(run):
    offline = read_json(run / "offline_summary.json")
    if not offline["gate_met"]:
        raise ValueError("Offline gate did not pass.")
    frozen = read_json(run / "freeze.json")
    assert sha256(run / "ai_evidence_review.tsv") == offline["review_sha256"]
    evidence = read_json(run / "retrieval_run.json")
    assert all(sha256(run / f) == d for f, d in evidence["output_sha256"].items())
    assert offline["preselected_QA_controls"] == frozen["qa_control_uids"]
    selected = list(dict.fromkeys(offline["C_success"] + frozen["qa_control_uids"] + offline["triggered_control"]))
    checked_dev(selected)
    source_paths = [Path(__file__).resolve(), run/"offline_summary.json", run/"retrieval_run.json",
                    run/"verification.json", run/"freeze.json", run/"context_A.jsonl", run/"context_C.jsonl",
                    PILOT/"qa_A.jsonl", PILOT/"baseline_config.json", PILOT/"agent_system.txt",
                    PILOT/"judge_system.txt", PILOT/"server_health.json", PILOT/"run_manifest.json",
                    ROOT/"scripts/run_dev_date_binding.py", ROOT/"scripts/run_final_eval299.py"]
    conf = read_json(PILOT / "baseline_config.json")["qa"]
    prior = read_json(PILOT / "run_manifest.json")
    assert prior["judge_answer_transform"] == "one_outer_angle_bracket_pair"
    for filename in ("baseline_config.json", "agent_system.txt", "judge_system.txt"):
        assert sha256(PILOT / filename) == prior["prepared_sha256"][filename]
    temperature = prior["temperature"]
    agent, judge = ((PILOT / f"{role}_system.txt").read_text().strip() for role in ("agent", "judge"))
    a, c = (rows(run / f"context_{label}.jsonl") for label in ("A", "C"))
    historical = rows(PILOT / "qa_A.jsonl")
    official, _ = official_modules()
    revision = conf["model_revision"]
    plan = []
    for uid in selected:
        old = historical[uid]
        a_request = answer_request(conf, temperature, agent, a[uid])
        c_request = answer_request(conf, temperature, agent, c[uid])
        j_request = judge_request(conf, temperature, judge, a[uid], old["gold_answer"], old["judge_input_answer"])
        assert a_request["messages"][0]["content"] == c_request["messages"][0]["content"] == agent
        assert request_hash(a_request, revision) == old["agent_key"]
        assert request_hash(j_request, revision) == old["judge_key"]
        assert drop_outer_brackets(old["agent"]["answer"]) == old["judge_input_answer"]
        assert official.parse_judgment(old["judge"]["answer"]) is old["correct"]
        plan.append({"uid": uid, "A_key": old["agent_key"], "A_judge_key": old["judge_key"],
                     "C_key": request_hash(c_request, revision),
                     "stratum": "C_recovered" if uid in offline["C_success"] else "control",
                     "context_changed": a_request != c_request})
    dest = run / "qa"
    dest.mkdir()
    write_json(dest/"plan.json", {"frozen_at": now(), "command": command(), "temperature": temperature,
               "plan": plan, "source_sha256": {str(path.relative_to(ROOT)): sha256(path) for path in source_paths}})
    print(f"Frozen {len(plan)} dev questions, {sum(x['context_changed'] for x in plan)} changed inputs.", flush=True)


def run_qa(run):
    dest = run / "qa"
    planfile = read_json(dest / "plan.json")
    for path, digest in planfile["source_sha256"].items():
        assert sha256(ROOT/path) == digest, path
    plan = planfile["plan"]
    temperature = planfile["temperature"]
    checked_dev([x["uid"] for x in plan])
    conf = read_json(PILOT / "baseline_config.json")["qa"]
    assert conf["base_url"] == "http://127.0.0.1:8012/v1"
    revision = conf["model_revision"]
    agent, judge = ((PILOT / f"{role}_system.txt").read_text().strip() for role in ("agent", "judge"))
    official, _ = official_modules()
    historical = rows(PILOT / "qa_A.jsonl")
    contexts = {c: rows(run / f"context_{c}.jsonl") for c in ("A", "C")}
    begin = time.perf_counter()
    with (dest/"qa.lock").open("w") as lock, httpx.Client(trust_env=False) as http, open_progress(dest/"qa.sqlite3") as db:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        health = http.get(conf["base_url"].removesuffix("/v1") + "/health")
        health.raise_for_status()
        health = health.json()
        frozen = read_json(PILOT / "server_health.json")
        assert health["ready"] and health["model"] == conf["agent_model"] == conf["judge_model"]
        assert health["revision"] == revision
        assert all(health["load_metrics"][k] == frozen["load_metrics"][k] for k in ("config", "packages"))
        write_json(dest/"server_health.json",health)
        with db:
            for x in plan:
                old = historical[x["uid"]]
                for role in ("agent", "judge"):
                    db.execute("INSERT OR IGNORE INTO responses VALUES (?, ?, ?, ?, ?)",
                               (old[f"{role}_key"], role, old["uid"], "prior_A",
                                json.dumps(old[role], ensure_ascii=False)))
        client = OpenAI(base_url=conf["base_url"], api_key="local-not-a-secret", timeout=120,
                        max_retries=0, http_client=http)
        done = set(db.execute("SELECT condition,uid FROM predictions"))
        for i, x in enumerate(plan, 1):
            uid = x["uid"]
            gold = historical[uid]["gold_answer"]
            for condition in ("A", "C"):
                if (condition, uid) in done:
                    continue
                row = contexts[condition][uid]
                request = answer_request(conf, temperature, agent, row)
                assert request_hash(request, revision) == x[f"{condition}_key"]
                key, response, _ = safe_call(db, client, request, revision, "agent", uid, condition, official, dest)
                normalized = drop_outer_brackets(response["answer"])
                request = judge_request(conf, temperature, judge, row, gold, normalized)
                jkey, score, _ = safe_call(db, client, request, revision, "judge", uid, condition, official, dest)
                verdict = official.parse_judgment(score["answer"])
                origins = [db.execute("SELECT origin_condition FROM responses WHERE key=?", (k,)).fetchone()[0]
                           for k in (key,jkey)]
                output = {"uid": uid, "condition": condition, "question": row["question"],
                          "reference_answer": gold, "context_changed": x["context_changed"],
                          "retrieved_ids": [m["msg_node"] for m in row["retrieved"]],
                          "agent": response, "judge": score, "judge_input_answer": normalized,
                          "correct": verdict is True, "judge_parse_unclear": verdict is None,
                          "agent_key": key, "judge_key": jkey,
                          "agent_origin": origins[0], "judge_origin": origins[1]}
                if condition == "A" or not x["context_changed"]:
                    assert jkey == x["A_judge_key"] and output["correct"] == historical[uid]["correct"]
                    assert origins == ["prior_A", "prior_A"]
                with db:
                    db.execute("INSERT INTO predictions VALUES (?,?,?,?,?)",
                               (condition, uid, key, jkey, json.dumps(output,ensure_ascii=False)))
            print(f"{i}/{len(plan)} {uid}", flush=True)
        assert db.execute("SELECT count(*) FROM predictions").fetchone()[0] == 2 * len(plan)
        for label in ("A","C"):
            result = dict(db.execute("SELECT uid,result FROM predictions WHERE condition=?", (label,)))
            write_rows(dest/f"qa_{label}.jsonl",(json.loads(result[x["uid"]]) for x in plan))
        fresh = [(role, json.loads(result)["cost"]) for role, result in db.execute(
            "SELECT role,result FROM responses WHERE origin_condition != 'prior_A'")]
        db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    write_json(dest/"resources_summary.json", {
        "complete_at": now(), "command": command(), "wall_seconds": time.perf_counter()-begin,
        "questions": len(plan), "new_answers": sum(t=="agent" for t,cost in fresh),
        "new_judges": sum(t=="judge" for t,cost in fresh),
        "logical_requests_replayed": 4*len(plan)-len(fresh),
        "actual_input_tokens": sum(cost["input_tokens"] for _,cost in fresh),
        "actual_output_tokens": sum(cost["output_tokens"] for _,cost in fresh),
        "model_mlx_peak_bytes": max((cost["server"].get("mlx_peak_allocated_bytes",0) for _,cost in fresh),default=0),
        "held_out_questions_run": 0,
    })


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("prepare", "run"))
    parser.add_argument("--run-dir", type=Path, required=True)
    args = parser.parse_args()
    {"prepare":prepare,"run":run_qa}[args.stage](args.run_dir.resolve())
