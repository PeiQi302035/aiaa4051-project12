#!/usr/bin/env python3
"""Run the frozen held-out QA matrix with durable, exact-request replay."""
import argparse
import fcntl
import hashlib
import json
from pathlib import Path
import sqlite3
import time

import httpx
from openai import OpenAI

from rejudge_qa32_outer_brackets import drop_outer_brackets
from run_qa import make_agent_prompt
from run_soft_qa import request_seed
from group_memory.common import ROOT, now, official_modules, sha256, write_json


def read_json(path):
    return json.loads(path.read_text())


def request_hash(request, revision):
    signature = {"request":request, "revision":revision}
    return hashlib.sha256(json.dumps(signature, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def chat_request(config, temperature, role, system, prompt, uid):
    return {
        "model":config[f"{role}_model"], "messages":[{"role":"system","content":system},
        {"role":"user","content":prompt}], "max_tokens":config[f"{role}_max_tokens"],
        "temperature":temperature, "seed":request_seed(config["seed"],uid,role),
        "extra_body":{"chat_template_kwargs":{"enable_thinking":config["enable_thinking"]}},
    }


def open_progress(path):
    db = sqlite3.connect(path)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA synchronous=FULL")
    db.executescript("""
        CREATE TABLE IF NOT EXISTS responses (
            key TEXT PRIMARY KEY, role TEXT NOT NULL, uid TEXT NOT NULL,
            origin_condition TEXT NOT NULL, result TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS predictions (
            condition TEXT NOT NULL, uid TEXT NOT NULL, agent_key TEXT NOT NULL, judge_key TEXT NOT NULL,
            result TEXT NOT NULL, PRIMARY KEY (condition, uid),
            FOREIGN KEY (agent_key) REFERENCES responses(key), FOREIGN KEY (judge_key) REFERENCES responses(key)
        );
    """)
    db.execute("PRAGMA foreign_keys=ON")
    return db


def call_or_replay(db, client, request, revision, role, uid, condition, official):
    key = request_hash(request, revision)
    saved = db.execute("SELECT role,uid,result FROM responses WHERE key=?", (key,)).fetchone()
    if saved:
        assert saved[0] == role and saved[1] == uid
        return key, json.loads(saved[2]), False
    started = time.perf_counter()
    reply = client.chat.completions.create(**request)
    choice = reply.choices[0]
    text = choice.message.content or ""
    reasoning, answer = official.split_reasoning_and_final(text)
    usage = reply.usage
    cost = {"seconds":time.perf_counter()-started, "input_tokens":usage.prompt_tokens if usage else 0,
            "output_tokens":usage.completion_tokens if usage else 0, "finish_reason":choice.finish_reason,
            "seed":request["seed"], "server":reply.model_dump().get("x_metrics", {})}
    result = {"raw_output":text,"reasoning":reasoning,"answer":answer,"cost":cost}
    with db:
        db.execute("INSERT INTO responses VALUES (?, ?, ?, ?, ?)",
                   (key,role,uid,condition,json.dumps(result,ensure_ascii=False)))
    return key, result, True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    args = parser.parse_args()
    run = args.run_dir.resolve()
    with (run/"qa.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run_qa(run)


def run_qa(run):
    manifest_path = run/"run_manifest.json"
    manifest = read_json(manifest_path)
    assert manifest["status"] in {"prepared","qa_running"}
    assert all(sha256(ROOT/path) == digest for path,digest in manifest["inputs_sha256"].items())
    assert all(sha256(run/path) == digest for path,digest in manifest["prepared_sha256"].items())
    split = read_json(run/"split_ids.json")["splits"]
    uids = set(split["eval"])
    assert len(uids) == 299 and not uids.intersection(split["dev"])
    gold = read_json(run/"reference_answers.json")
    assert set(gold) == uids
    conditions = manifest["condition_order"]
    qa = read_json(run/"baseline_config.json")["qa"]
    revision = qa["model_revision"]
    agent, judge = ((run/f"{role}_system.txt").read_text().strip() for role in ("agent","judge"))
    temperature = manifest["temperature"]
    official, _ = official_modules()
    inputs = {}
    for c in conditions:
        rows = [json.loads(line) for line in (run/f"retrieval_{c}.jsonl").read_text().splitlines()]
        inputs[c] = {row["uid"]:row for row in rows}
        assert len(rows) == len(inputs[c]) == 299 and set(inputs[c]) == uids
    order = list(inputs[conditions[0]])
    planned_answers = {request_hash(chat_request(qa,temperature,"agent",agent,make_agent_prompt(row),uid),
                                    revision) for cases in inputs.values() for uid,row in cases.items()}
    manifest.update(status="qa_running", qa_started_at=manifest.get("qa_started_at",now()),
                    logical_predictions=1196, planned_unique_answer_requests=len(planned_answers))
    write_json(manifest_path,manifest)
    print(json.dumps({"stage":"qa_running","questions":len(order),"logical_predictions":1196,
                      "unique_answers":len(planned_answers)}),flush=True)
    wall = time.perf_counter()
    with httpx.Client(trust_env=False) as http, open_progress(run/"qa.sqlite3") as db:
        health_response = http.get(qa["base_url"].removesuffix("/v1") + "/health")
        health_response.raise_for_status()
        health = health_response.json()
        assert health["ready"] and health["model"] == qa["agent_model"] == qa["judge_model"]
        assert health["revision"] == revision
        frozen_health = read_json(run/"server_health.json")
        assert all(health["load_metrics"][k] == frozen_health["load_metrics"][k] for k in ("config","packages"))
        client = OpenAI(base_url=qa["base_url"], api_key="local-not-a-secret", timeout=120,
                        max_retries=0, http_client=http)
        done = set(db.execute("SELECT condition,uid FROM predictions"))
        assert all(c in conditions and uid in uids for c,uid in done)
        for position, uid in enumerate(order,1):
            new_in_question = 0
            for c in conditions:
                if (c,uid) in done:
                    continue
                record = inputs[c][uid]
                request = chat_request(qa,temperature,"agent",agent,make_agent_prompt(record),uid)
                agent_key, response, agent_new = call_or_replay(
                    db,client,request,revision,"agent",uid,c,official)
                original = response["answer"]
                normalized = drop_outer_brackets(original)
                prompt = (f"Question:\n{record['question']}\n\nGold Answer:\n{gold[uid]}"
                          f"\n\nAgent Answer:\n{normalized}\n")
                request = chat_request(qa,temperature,"judge",judge,prompt,uid)
                judge_key, score, judge_new = call_or_replay(db,client,request,revision,"judge",uid,c,official)
                parsed = official.parse_judgment(score["answer"])
                output = {"uid":uid,"condition":c,"domain":record["domain"],
                          "question_type":record["question_type"],"question":record["question"],
                          "gold_answer":gold[uid],"retrieved_ids":[h["msg_node"] for h in record["retrieved"]],
                          "agent_answer":original,"agent_reasoning":response["reasoning"],
                          "agent_raw_output":response["raw_output"],"agent_cost":response["cost"],
                          "judge_input_answer":normalized,"judge_answer":score["answer"],
                          "judge_reasoning":score["reasoning"],"judge_raw_output":score["raw_output"],
                          "judge_cost":score["cost"],"correct":parsed is True,"judge_parse_unclear":parsed is None,
                          "agent_key":agent_key,"judge_key":judge_key}
                with db:
                    db.execute("INSERT INTO predictions VALUES (?,?,?,?,?)",
                               (c,uid,agent_key,judge_key,json.dumps(output,ensure_ascii=False)))
                new_in_question += int(agent_new)+int(judge_new)
            if new_in_question or position == len(order):
                print(json.dumps({"question":position,"total":len(order),"uid":uid,
                                  "new_requests":new_in_question}),flush=True)
        assert db.execute("SELECT count(*) FROM predictions").fetchone()[0] == 1196
        assert db.execute("SELECT count(*) FROM responses WHERE role='agent'").fetchone()[0] == len(planned_answers)
        db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    manifest.update(status="qa_complete", qa_completed_at=now(),
                    last_qa_invocation_wall_seconds=time.perf_counter()-wall)
    write_json(manifest_path,manifest)


if __name__ == "__main__":
    main()
