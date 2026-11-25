"""Exact-request replay, resumable paired QA, and summaries for event memory."""
from collections import Counter
import fcntl
import importlib.metadata
import json
from pathlib import Path
import time

import httpx
import numpy as np
from openai import OpenAI

from group_memory.common import ROOT, now, official_modules, sha256, write_json
from run_final_eval299 import call_or_replay, chat_request, open_progress, request_hash
from run_qa import make_agent_prompt
from rejudge_qa32_outer_brackets import drop_outer_brackets
from run_event_memory import BASELINE_ARCHIVE, CONDITIONS, read_json, read_rows, verify, write_rows


def seed_archive(db, run, inputs, config, agent, judge, temperature):
    """Import only archived observations with reconstructed, identical request hashes."""
    old = read_rows(BASELINE_ARCHIVE)
    references = read_json(run / "reference_answers.json")
    count = 0
    for uid, row in inputs["dense_inline"].items():
        previous = old[uid]
        if previous["reference_answer"] != references[uid]:
            raise ValueError("Baseline archive reference differs")
        request = chat_request(config, temperature, "agent", agent, make_agent_prompt(row), uid)
        key = request_hash(request, config["model_revision"])
        if key != previous["agent_key"]:
            raise ValueError(f"Baseline answer request differs from archive: {uid}")
        answer = drop_outer_brackets(previous["agent"]["answer"])
        prompt = f"Question:\n{row['question']}\n\nGold Answer:\n{references[uid]}\n\nAgent Answer:\n{answer}\n"
        request = chat_request(config, temperature, "judge", judge, prompt, uid)
        judge_key = request_hash(request, config["model_revision"])
        if judge_key != previous["judge_key"] or answer != previous["judge_input_answer"]:
            raise ValueError(f"Baseline judge request differs from archive: {uid}")
        with db:
            for role, fingerprint in (("agent", key), ("judge", judge_key)):
                db.execute("INSERT OR IGNORE INTO responses VALUES (?, ?, ?, ?, ?)",
                           (fingerprint, role, uid, "verified_archive", json.dumps(previous[role], ensure_ascii=False)))
        count += 1
    return count


def evaluate(run, base_url=None, model=None):
    if model is not None:
        raise ValueError("This comparison pins the original model. Use a separate configuration/run to change the backbone")
    manifest, inputs = verify(run)
    config = read_json(run / "baseline_config.json")["qa"]
    endpoint = base_url or config["base_url"]
    if not endpoint.startswith(("http://127.0.0.1:", "http://localhost:")):
        raise ValueError("This runner only sends benchmark data to a local loopback endpoint")
    agent = (run / "agent_system.txt").read_text().strip()
    judge = (run / "judge_system.txt").read_text().strip()
    references = read_json(run / "reference_answers.json")
    temperature = manifest["temperature"]
    official, _ = official_modules()
    with (run / "qa.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with httpx.Client(trust_env=False, timeout=15) as http:
            response = http.get(endpoint.removesuffix("/v1") + "/health")
            response.raise_for_status()
            health = response.json()
        if not health.get("ready") or health.get("model") != config["agent_model"] or health.get("revision") != config["model_revision"]:
            raise ValueError("Local server identity does not match the frozen model")
        from transformers import AutoTokenizer
        tokenizer = AutoTokenizer.from_pretrained(ROOT / health["load_metrics"]["config"]["model_path"], local_files_only=True)
        limit = health["load_metrics"]["config"]["max_context_tokens"]
        preflight = {}
        for mode in CONDITIONS:
            lengths = [len(tokenizer.apply_chat_template(
                [{"role": "system", "content": agent}, {"role": "user", "content": make_agent_prompt(row)}],
                tokenize=True, add_generation_prompt=True, enable_thinking=False)) for row in inputs[mode].values()]
            if max(lengths) + config["agent_max_tokens"] > limit:
                raise ValueError(f"Context limit exceeded in {mode}; no silent truncation")
            preflight[mode] = {"min_agent_input_tokens": min(lengths), "max_agent_input_tokens": max(lengths),
                               "mean_agent_input_tokens": sum(lengths) / len(lengths), "context_limit": limit}
        write_json(run / "token_preflight.json", preflight)
        health_path = run / "server_health.json"
        if not health_path.exists():
            write_json(health_path, health)
        client = OpenAI(base_url=endpoint, api_key="local-not-a-secret", timeout=180,
                        max_retries=0, http_client=httpx.Client(trust_env=False))
        db = open_progress(run / "qa.sqlite3")
        started = time.perf_counter()
        calls = Counter()
        try:
            seed_archive(db, run, inputs, config, agent, judge, temperature)
            manifest.update(status="qa_running", qa_started_at=manifest.get("qa_started_at", now()),
                            endpoint=endpoint, archive_sha256=sha256(BASELINE_ARCHIVE),
                            qa_policy="Exact request and model revision replay; same UID role seeds, 0.2 temperature, 512/256 token budgets")
            write_json(run / "manifest.json", manifest)
            for uid in manifest["question_uids"]:
                for mode in CONDITIONS:
                    existing = db.execute("SELECT result FROM predictions WHERE condition=? AND uid=?", (mode, uid)).fetchone()
                    if existing:
                        continue
                    row = inputs[mode][uid]
                    request = chat_request(config, temperature, "agent", agent, make_agent_prompt(row), uid)
                    agent_key, answer, new_answer = call_or_replay(db, client, request, config["model_revision"], "agent", uid, mode, official)
                    candidate = drop_outer_brackets(answer["answer"])
                    prompt = f"Question:\n{row['question']}\n\nGold Answer:\n{references[uid]}\n\nAgent Answer:\n{candidate}\n"
                    request = chat_request(config, temperature, "judge", judge, prompt, uid)
                    judge_key, judgment, new_judge = call_or_replay(db, client, request, config["model_revision"], "judge", uid, mode, official)
                    parsed = official.parse_judgment(judgment["answer"])
                    result = {"uid": uid, "condition": mode, "domain": row["domain"],
                              "question_type": row["question_type"], "question": row["question"],
                              "reference_answer": references[uid], "retrieved_ids": [h["msg_node"] for h in row["retrieved"]],
                              "agent": answer, "judge": judgment, "judge_input_answer": candidate,
                              "correct": parsed is True, "judge_parse_unclear": parsed is None,
                              "agent_key": agent_key, "judge_key": judge_key,
                              "new_answer": new_answer, "new_judge": new_judge}
                    with db:
                        db.execute("INSERT INTO predictions VALUES (?, ?, ?, ?, ?)",
                                   (mode, uid, agent_key, judge_key, json.dumps(result, ensure_ascii=False)))
                    calls.update(agent=int(new_answer), judge=int(new_judge))
                    print(json.dumps({"uid": uid, "condition": mode, "correct": result["correct"],
                                      "new_calls": int(new_answer) + int(new_judge)}, ensure_ascii=False), flush=True)
            for mode in CONDITIONS:
                rows = [json.loads(x[0]) for x in db.execute("SELECT result FROM predictions WHERE condition=? ORDER BY uid", (mode,))]
                write_rows(run / f"qa_{mode}.jsonl", rows)
            manifest.update(status="complete", completed_at=now(),
                            output_sha256={f"qa_{mode}.jsonl": sha256(run / f"qa_{mode}.jsonl") for mode in CONDITIONS})
            write_json(run / "manifest.json", manifest)
        except Exception as error:
            manifest.update(status="qa_interrupted", error_type=type(error).__name__)
            write_json(run / "manifest.json", manifest)
            raise
        finally:
            history = manifest.setdefault("qa_sessions", [])
            history.append({"wall_seconds": time.perf_counter() - started, "new_calls_after_completed_pairs": dict(calls),
                            "status": manifest["status"]})
            write_json(run / "manifest.json", manifest)
            db.close()
            client.close()
    summarize(run)


def paired(rows, other):
    uids = sorted(rows)
    a = np.array([int(rows[u]["correct"]) for u in uids])
    b = np.array([int(other[u]["correct"]) for u in uids])
    delta = b - a
    rng = np.random.default_rng(20261123)
    samples = rng.multinomial(len(uids), [np.mean(delta == -1), np.mean(delta == 1), np.mean(delta == 0)], size=20000)
    return {"n": len(uids), "A_correct": int(a.sum()), "B_correct": int(b.sum()),
            "gains": int(np.sum(delta == 1)), "losses": int(np.sum(delta == -1)),
            "delta_pp": float(delta.mean() * 100),
            "descriptive_paired_95_pp": np.quantile((samples[:, 1] - samples[:, 0]) * 100 / len(uids), [.025, .975]).tolist()}


def summarize(run):
    manifest, inputs = verify(run)
    traces = [json.loads(x) for x in (run / "selection_traces.jsonl").read_text().splitlines()]
    summary = {"stage": manifest["stage"], "selection_note": manifest["selection_note"],
               "questions": manifest["question_count"], "held_out_questions_run": 0,
               "limitation": ("Development/design data; automated judge; targeted pilot total is not representative accuracy"
                              if manifest["stage"] == "development_pilot" else
                              "All development questions; method was developed using this split; not an untouched test estimate"),
               "retrieval": {}, "automatic_scores": {}, "paired": {}}
    for mode in CONDITIONS[1:]:
        rows = [x for x in traces if x["condition"] == mode]
        summary["retrieval"][mode] = {
            "gated": sum(x["candidate_trace"]["gate"] == "update_query" for x in rows),
            "changed_contexts": sum(x["selected_ids"] != x["baseline_ids"] for x in rows),
            "mean_new_messages": sum(len(set(x["selected_ids"]) - set(x["baseline_ids"])) for x in rows) / len(rows),
            "mean_expanded_candidates": sum(len(x["candidate_trace"]["expanded_ids"]) for x in rows) / len(rows)}
    if manifest["status"] == "complete":
        import sqlite3
        with sqlite3.connect(run / "qa.sqlite3") as db:
            responses = [(role, origin, json.loads(value)) for role, origin, value in db.execute("SELECT role, origin_condition, result FROM responses")]
        executed = [(role, value) for role, origin, value in responses if origin != "verified_archive"]
        summary["resources"] = {
            "actual_new_answer_calls": sum(role == "agent" for role, _ in executed),
            "actual_new_judge_calls": sum(role == "judge" for role, _ in executed),
            "actual_request_seconds": sum(value["cost"]["seconds"] for _, value in executed),
            "actual_input_tokens": sum(value["cost"]["input_tokens"] for _, value in executed),
            "actual_peak_mlx_bytes": max((value["cost"].get("server", {}).get("mlx_peak_allocated_bytes", 0) for _, value in executed), default=0),
            "note": "Actual new work above; logical per-condition costs below include exact-input replay observations"}
        qa = {mode: read_rows(run / f"qa_{mode}.jsonl") for mode in CONDITIONS}
        for mode in CONDITIONS:
            if set(qa[mode]) != set(manifest["question_uids"]):
                raise ValueError("Incomplete QA export")
            if sha256(run / f"qa_{mode}.jsonl") != manifest["output_sha256"][f"qa_{mode}.jsonl"]:
                raise ValueError("Completed prediction file changed")
            rows = list(qa[mode].values())
            groups = sorted({x["question_type"] for x in rows})
            summary["automatic_scores"][mode] = {
                "correct": sum(x["correct"] for x in rows), "total": len(rows),
                "by_type": {kind: {"n": sum(x["question_type"] == kind for x in rows),
                                   "correct": sum(x["correct"] for x in rows if x["question_type"] == kind)} for kind in groups},
                "truncated_answers": sum(x["agent"]["cost"]["finish_reason"] == "length" for x in rows),
                "logical_input_tokens": sum(x[role]["cost"]["input_tokens"] for x in rows for role in ("agent", "judge")),
                "logical_request_seconds": sum(x[role]["cost"]["seconds"] for x in rows for role in ("agent", "judge"))}
        for a, b in (("dense_inline", "event_pool"), ("dense_inline", "event_version"), ("event_pool", "event_version")):
            summary["paired"][a + "__" + b] = paired(qa[a], qa[b])
        review_path = run / "paired_review.jsonl"
        prior_review = read_rows(review_path) if review_path.exists() else {}
        review = []
        for uid in manifest["question_uids"]:
            review.append({"uid": uid, "question": qa["dense_inline"][uid]["question"],
                           "reference": qa["dense_inline"][uid]["reference_answer"],
                           "conditions": {mode: {"answer": qa[mode][uid]["agent"]["answer"],
                                                "automatic_correct": qa[mode][uid]["correct"],
                                                "retrieved_ids": qa[mode][uid]["retrieved_ids"]} for mode in CONDITIONS},
                           "human_review": prior_review.get(uid, {}).get("human_review")})
        write_rows(review_path, review)
    write_json(run / "summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
