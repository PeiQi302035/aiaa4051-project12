#!/usr/bin/env python3
"""Preflight, freeze, and run the E5 raw/annotation pair on all pinned Healthcare questions."""
import argparse
from collections import Counter
from datetime import datetime
import fcntl
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

import httpx
import numpy as np
from openai import OpenAI

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from group_memory.common import (
    QUESTION_TYPES, ROOT, conversation_path, now, official_modules, questions_for,
    search_query, sha256, upstream_commit, write_json,
)
from group_memory.date_verification import BOOTSTRAP_SEED, BOOTSTRAP_DRAWS
from group_memory.retrieval import DenseRetriever, E5Encoder
from prepare_final_eval299 import retrieval_row, with_annotations
from rejudge_qa32_outer_brackets import drop_outer_brackets
from run_final_eval299 import call_or_replay, chat_request, open_progress, request_hash
from run_qa import make_agent_prompt
from verify_date_answers import CONDITIONS, FINAL, read_index, read_json

DOMAIN = "Healthcare"
MODEL_CONFIG = ROOT / "configs/local_mlx_server.json"
MINIMUM_FREE_BYTES = 128 * 1024**2


def health(config):
    url = config["qa"]["base_url"].removesuffix("/v1") + "/health"
    with httpx.Client(trust_env=False, timeout=15) as client:
        response = client.get(url)
        response.raise_for_status()
        current = response.json()
    locked = read_json(FINAL / "server_health.json")
    qa = config["qa"]
    if (not current["ready"] or current["model"] != qa["agent_model"] or
            current["model"] != qa["judge_model"] or current["revision"] != qa["model_revision"] or
            any(current["load_metrics"][k] != locked["load_metrics"][k] for k in ("config", "packages"))):
        raise ValueError("The local model, serving configuration or package versions differ from the original run.")
    return current


def sources():
    manifest = read_json(FINAL / "run_manifest.json")
    # Check the actual original binary weights, prompts and production implementation.
    locked_names = ("scripts/prepare_date_annotation_qa.py", "src/group_memory/phase_action_dates.py",
                    "scripts/prepare_final_eval299.py", "scripts/run_final_eval299.py", "scripts/run_qa.py",
                    "scripts/run_soft_qa.py", "scripts/rejudge_qa32_outer_brackets.py", "scripts/serve_mlx.py",
                    "src/group_memory/common.py", "src/group_memory/retrieval.py", "configs/local_mlx_server.json",
                    "vendor/GroupMemBench/baselines/rag_common/eval_lib.py",
                    "vendor/GroupMemBench/prompts/hipporag_agent_system.txt",
                    "vendor/GroupMemBench/prompts/hipporag_judge_system.txt")
    paths = {name: digest for name, digest in manifest["inputs_sha256"].items()
             if name.startswith("models/") or name in locked_names}
    if not set(locked_names) <= paths.keys():
        raise ValueError("Original artifact is missing a locked source hash.")
    mismatches = [name for name, expected in paths.items()
                  if not (ROOT / name).is_file() or sha256(ROOT / name) != expected]
    if mismatches:
        raise ValueError(f"Missing or mismatched frozen dependencies: {mismatches}")
    return paths


def exposure_evidence():
    tracked = subprocess.check_output(["git", "ls-files", "results"], cwd=ROOT, text=True).splitlines()
    names = {"run_manifest.json", "freeze.json", "sample_manifest.json", "selection_uids.json",
             "split_ids.json", "config.json", "baseline_config.json"}
    candidates = {ROOT / name for name in tracked if Path(name).name in names}
    for name in names:
        candidates.update((ROOT / "results").glob(f"*/{name}"))
    paths = sorted(p for p in candidates if "healthcare_date_validation" not in str(p).lower())
    expression = '"Healthcare/'
    matches = [str(p.relative_to(ROOT)) for p in paths if expression in p.read_text()]
    split = read_json(ROOT / "data/splits/split_ids.json")["splits"]
    if any(q.startswith("Healthcare/") for subset in split.values() for q in subset):
        matches.append("data/splits/split_ids.json")
    return {"scan": "Explicit Healthcare question UID in existing versioned and top-level experiment manifests",
            "manifests_checked": len(paths), "matching_paths": sorted(set(matches)),
            "listed_as_optional_domain_in_original_docs": True}


def preflight(run):
    if (run / "run_manifest.json").exists() or (run / "preflight.json").exists():
        raise ValueError("Choose a fresh run directory for a single frozen comparison.")
    run.mkdir(parents=True, exist_ok=True)
    result = {"domain": DOMAIN, "checked_at": now(), "decision": "blocked", "reason": None, "checks": {}}
    checks = result["checks"]
    try:
        original = read_json(FINAL / "run_manifest.json")
        config = read_json(FINAL / "baseline_config.json")
        checks["upstream_commit"] = upstream_commit()
        if checks["upstream_commit"] != original["upstream_commit"]:
            raise ValueError("The local GroupMemBench snapshot differs from the original run.")
        checks["design_exposure"] = exposure_evidence()
        if checks["design_exposure"]["matching_paths"]:
            raise ValueError("Healthcare UIDs were found in an earlier design or experiment manifest.")
        questions = questions_for(DOMAIN)
        ids = [row["uid"] for row in questions]
        bad_questions = [q["uid"] for q in questions if not all(
            isinstance(q.get(k), str) and q[k].strip() for k in ("id", "question", "answer"))]
        checks["questions"] = {"count": len(ids), "unique": len(set(ids)), "missing_fields": bad_questions,
                               "types": dict(sorted(Counter(q["question_type"] for q in questions).items()))}
        if not ids or len(ids) != len(set(ids)) or bad_questions:
            raise ValueError("Questions or references are missing or duplicate.")
        official, _ = official_modules()
        corpus = conversation_path(DOMAIN)
        messages = official.load_conversation_messages(str(corpus))
        bad_timestamps = []
        for m in messages:
            try:
                datetime.fromisoformat(m["timestamp"])
            except (KeyError, ValueError, TypeError):
                bad_timestamps.append(m["msg_node"])
        checks["corpus"] = {"path": str(corpus.relative_to(ROOT)), "messages": len(messages),
                            "unique_messages": len({m["msg_node"] for m in messages}),
                            "invalid_timestamps": bad_timestamps}
        if len(messages) < config["top_k"] or checks["corpus"]["unique_messages"] != len(messages) or bad_timestamps:
            raise ValueError("The complete corpus does not have unique message IDs and valid timestamps.")
        checks["free_bytes"] = shutil.disk_usage(run).free
        if checks["free_bytes"] < MINIMUM_FREE_BYTES:
            raise ValueError(f"At least {MINIMUM_FREE_BYTES} free bytes are needed for the index and saved QA records.")
        locked = sources()
        current_health = health(config)
        checks["model"] = {k: current_health[k] for k in ("ready", "model", "revision")}
        checks["original_source_and_weight_hashes_checked"] = len(locked)
        other = [corpus, *(ROOT / "data/raw/questions" / DOMAIN / f"{kind}.jsonl" for kind in QUESTION_TYPES)]
        other += [FINAL / "run_manifest.json", FINAL / "baseline_config.json", Path(__file__)]
        locks = locked | {str(p.relative_to(ROOT)): sha256(p) for p in other}
        selection = {
            "domain": DOMAIN, "policy": "all questions in the pinned domain, in official category/file order",
            "uids": ids, "type_counts": checks["questions"]["types"],
        }
        write_json(run / "selection_uids.json", selection)
        write_json(run / "baseline_config.json", config)
        write_json(run / "server_health.json", current_health)
        for role in ("agent", "judge"):
            target = f"{role}_system.txt"
            upstream = ROOT / "vendor/GroupMemBench/prompts" / f"hipporag_{target}"
            if (FINAL / target).read_bytes() != upstream.read_bytes():
                raise ValueError(f"Saved {role} prompt differs from its frozen upstream copy.")
            (run / target).write_bytes((FINAL / target).read_bytes())
        prepped = ("selection_uids.json", "baseline_config.json", "server_health.json",
                   "agent_system.txt", "judge_system.txt")
        manifest = {
            "status": "frozen", "frozen_at": now(), "domain": DOMAIN, "question_count": len(ids),
            "condition_order": list(CONDITIONS), "temperature": original["temperature"],
            "judge_answer_transform": original["judge_answer_transform"],
            "scope": "new Healthcare generalization comparison; original Finance/Technology grades unchanged",
            "method_selection": "none; apply the original E5 and date annotation configurations",
            "bootstrap": {"seed": BOOTSTRAP_SEED, "draws": BOOTSTRAP_DRAWS, "minimum_type_n_for_ci": 10},
            "inputs_sha256": locks, "prepared_sha256": {name: sha256(run / name) for name in prepped},
        }
        write_json(run / "run_manifest.json", manifest)
        result.update(decision="proceed", reason="Full pinned Healthcare set available, without evidence of "
                      "prior rule-design use. The original local model and weights passed the checks.")
    except (OSError, ValueError, KeyError, subprocess.SubprocessError, httpx.HTTPError) as error:
        result["reason"] = str(error)
        raise
    finally:
        write_json(run / "preflight.json", result)
    print(json.dumps(result, ensure_ascii=False), flush=True)


def check_hashes(run, manifest):
    for base, hashes in ((ROOT, manifest["inputs_sha256"]), (run, manifest["prepared_sha256"])):
        for name, digest in hashes.items():
            if sha256(base / name) != digest:
                raise ValueError(f"Frozen file changed: {name}")


def write_rows(path, rows):
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    tmp.replace(path)


def prepare(run):
    from transformers import AutoTokenizer

    manifest = read_json(run / "run_manifest.json")
    if manifest["status"] != "frozen":
        raise ValueError("Only a newly frozen comparison can be prepared.")
    check_hashes(run, manifest)
    config = read_json(run / "baseline_config.json")
    current = health(config)
    selection = read_json(run / "selection_uids.json")
    questions = questions_for(DOMAIN)
    if [q["uid"] for q in questions] != selection["uids"]:
        raise ValueError("The question list differs from the frozen selection.")
    official, _ = official_modules()
    corpus = conversation_path(DOMAIN)
    messages = official.load_conversation_messages(str(corpus))
    started = time.perf_counter()
    print(f"Building/reading E5 index for {len(messages)} messages", flush=True)
    encoder = E5Encoder(config["embedding"], ROOT / config["embedding"]["local_dir"])
    dense = DenseRetriever(messages, encoder, corpus, ROOT / "stores/e5-small-v2" / DOMAIN)
    index_time = time.perf_counter() - started
    qa = config["qa"]
    server = current["load_metrics"]["config"]
    tokenizer = AutoTokenizer.from_pretrained(ROOT / server["model_path"], local_files_only=True)
    prompts = {role: (run / f"{role}_system.txt").read_text().strip() for role in ("agent", "judge")}
    rows = {mode: [] for mode in CONDITIONS}
    gold, trace = {}, []
    max_agent_tokens = max_judge_prefix_tokens = 0

    def count_tokens(role, prompt):
        return len(tokenizer.apply_chat_template(
            [{"role": "system", "content": prompts[role]}, {"role": "user", "content": prompt}],
            tokenize=True, return_dict=False, add_generation_prompt=True, enable_thinking=qa["enable_thinking"]))

    for q in questions:
        scores = dense.vectors @ encoder.encode([search_query(q)], query=True)[0]
        chosen = np.argsort(-scores, kind="stable")[:config["top_k"]].tolist()
        raw = retrieval_row(q, chosen, scores, messages, official.format_retrieved_message)
        annotated = with_annotations(raw, trace, CONDITIONS[1])
        # References are materialized separately after both retrieval paths.
        gold[q["uid"]] = q["answer"]
        for mode, row in zip(CONDITIONS, (raw, annotated), strict=True):
            rows[mode].append(row)
            max_agent_tokens = max(max_agent_tokens, count_tokens("agent", make_agent_prompt(row)))
        prefix = f"Question:\n{q['question']}\n\nGold Answer:\n{gold[q['uid']]}\n\nAgent Answer:\n"
        max_judge_prefix_tokens = max(max_judge_prefix_tokens, count_tokens("judge", prefix))
    if max_agent_tokens + qa["agent_max_tokens"] > server["max_context_tokens"] or (
        max_judge_prefix_tokens + qa["agent_max_tokens"] + qa["judge_max_tokens"] >= server["max_context_tokens"]
    ):
        raise ValueError("Some examples exceed the original context budget.")
    for mode, records in rows.items():
        write_rows(run / f"retrieval_{mode}.jsonl", records)
    write_json(run / "reference_answers.json", gold)
    write_json(run / "annotation_trace.json", trace)
    report = {"index_build_seconds": index_time, "embedding_cache_hit": dense.cache_hit,
              "device": encoder.device, "preparation_seconds": time.perf_counter() - started,
              "questions": len(gold), "questions_annotated": len({row["uid"] for row in trace}),
              "max_agent_prompt_tokens": max_agent_tokens, "max_judge_prefix_tokens": max_judge_prefix_tokens}
    write_json(run / "retrieval_summary.json", report)
    names = [*(f"retrieval_{mode}.jsonl" for mode in CONDITIONS), "reference_answers.json",
             "annotation_trace.json", "retrieval_summary.json"]
    manifest["prepared_sha256"].update({name: sha256(run / name) for name in names})
    manifest.update(status="prepared", prepared_at=now())
    write_json(run / "run_manifest.json", manifest)
    print(json.dumps(report), flush=True)


def qa_run(run):
    manifest = read_json(run / "run_manifest.json")
    if manifest["status"] not in {"prepared", "qa_running"}:
        raise ValueError("Only the prepared Healthcare comparison can run. A completed run is immutable.")
    check_hashes(run, manifest)
    config = read_json(run / "baseline_config.json")
    qa = config["qa"]
    health(config)
    selection = read_json(run / "selection_uids.json")["uids"]
    inputs = {mode: read_index(run / f"retrieval_{mode}.jsonl")[0] for mode in CONDITIONS}
    gold = read_json(run / "reference_answers.json")
    if not all(set(selection) == records.keys() for records in (*inputs.values(), gold)):
        raise ValueError("Prepared inputs disagree with the frozen question list.")
    agent, judge = ((run / f"{role}_system.txt").read_text().strip() for role in ("agent", "judge"))
    official, _ = official_modules()
    temperature = manifest["temperature"]
    revision = qa["model_revision"]
    manifest.update(status="qa_running", qa_started_at=manifest.get("qa_started_at", now()))
    write_json(run / "run_manifest.json", manifest)

    started = time.perf_counter()
    with httpx.Client(trust_env=False) as http, open_progress(run / "qa.sqlite3") as db:
        client = OpenAI(base_url=qa["base_url"], api_key="local-not-a-secret", timeout=120,
                        max_retries=0, http_client=http)
        done = set(db.execute("SELECT condition,uid FROM predictions"))
        if not done <= {(mode, uid) for mode in CONDITIONS for uid in selection}:
            raise ValueError("Existing checkpoint contains predictions outside the frozen comparison.")
        for position, uid in enumerate(selection, 1):
            for mode in CONDITIONS:
                if (mode, uid) in done:
                    continue
                row = inputs[mode][uid]
                req = chat_request(qa, temperature, "agent", agent, make_agent_prompt(row), uid)
                agent_key, response, _ = call_or_replay(db, client, req, revision, "agent", uid, mode, official)
                answer = response["answer"]
                normalized = drop_outer_brackets(answer)
                judge_prompt = (f"Question:\n{row['question']}\n\nGold Answer:\n{gold[uid]}"
                                f"\n\nAgent Answer:\n{normalized}\n")
                req = chat_request(qa, temperature, "judge", judge, judge_prompt, uid)
                judge_key, score, _ = call_or_replay(db, client, req, revision, "judge", uid, mode, official)
                parsed = official.parse_judgment(score["answer"])
                result = {
                    **{k: row[k] for k in ("uid", "domain", "question_type", "question")},
                    "condition": mode, "gold_answer": gold[uid],
                    "retrieved_ids": [hit["msg_node"] for hit in row["retrieved"]],
                    "agent_answer": answer, "agent_reasoning": response["reasoning"],
                    "agent_raw_output": response["raw_output"], "agent_cost": response["cost"],
                    "judge_input_answer": normalized, "judge_answer": score["answer"],
                    "judge_reasoning": score["reasoning"], "judge_raw_output": score["raw_output"],
                    "judge_cost": score["cost"], "correct": parsed is True,
                    "judge_parse_unclear": parsed is None, "agent_key": agent_key, "judge_key": judge_key,
                }
                with db:
                    db.execute("INSERT INTO predictions VALUES (?,?,?,?,?)",
                               (mode, uid, agent_key, judge_key, json.dumps(result, ensure_ascii=False)))
            if position % 5 == 0 or position == len(selection):
                print(f"QA checkpoint {position}/{len(selection)}", flush=True)
        outputs = {}
        predictions = []
        for mode in CONDITIONS:
            records = dict(db.execute("SELECT uid,result FROM predictions WHERE condition=?", (mode,)))
            if records.keys() != set(selection):
                raise ValueError(f"Missing saved predictions for {mode}.")
            mode_rows = [json.loads(records[uid]) for uid in selection]
            predictions.extend(mode_rows)
            name = f"qa_{mode}.jsonl"
            write_rows(run / name, mode_rows)
            outputs[name] = sha256(run / name)
        counts = dict(db.execute("SELECT role,count(*) FROM responses GROUP BY role"))
        cached_answers = {request_hash(chat_request(qa, temperature, "agent", agent, make_agent_prompt(row), uid),
                                       revision) for cases in inputs.values() for uid, row in cases.items()}
        if counts.get("agent") != len(cached_answers):
            raise ValueError("Saved answer calls differ from the exact prompt plan.")
        db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    write_json(run / "qa_resources.json", {
        "last_invocation_wall_seconds": time.perf_counter() - started,
        "prediction_count": len(predictions), "actual_unique_requests": counts,
        "reused_requests": {role: len(predictions) - count for role, count in counts.items()},
        "truncated": {role: sum(row[f"{role}_cost"]["finish_reason"] == "length" for row in predictions)
                      for role in ("agent", "judge")},
        "judge_parse_unclear": sum(row["judge_parse_unclear"] for row in predictions),
        "peak_model_mlx_bytes": max(row[f"{role}_cost"]["server"].get("mlx_peak_allocated_bytes", 0)
                                    for row in predictions for role in ("agent", "judge")),
    })
    manifest.update(status="complete", qa_completed_at=now(), output_sha256=outputs)
    write_json(run / "run_manifest.json", manifest)
    print(f"Complete: {len(predictions)} paired-condition predictions", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("preflight", "prepare", "qa"))
    parser.add_argument("--run-dir", type=Path, required=True)
    args = parser.parse_args()
    run = args.run_dir.resolve()
    if run == FINAL or run.is_relative_to(FINAL):
        parser.error("Choose a new run directory outside the frozen 299-question archive.")
    if args.stage == "preflight":
        preflight(run)
        return
    with (run / "qa.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        {"prepare": prepare, "qa": qa_run}[args.stage](run)


if __name__ == "__main__":
    main()
