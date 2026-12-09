#!/usr/bin/env python3
"""Evaluate the frozen full metadata reranker against both content baselines."""
import argparse
from collections import Counter
from dataclasses import asdict
import fcntl
import hashlib
import json
from pathlib import Path
import resource
import shlex
import sqlite3
import subprocess
import sys
import time

import httpx
from openai import OpenAI

from group_memory.common import (
    QUESTION_TYPES, ROOT, conversation_path, now, official_modules, questions_for,
    search_query, sha256, upstream_commit, write_json,
)
from group_memory.date_verification import BOOTSTRAP_DRAWS, BOOTSTRAP_SEED, paired_counts, paired_interval
from group_memory.retrieval import BM25Retriever, DenseRetriever, E5Encoder
from group_memory.soft_rerank import SoftReranker, build_candidates
from rejudge_qa32_outer_brackets import drop_outer_brackets
from run_final_eval299 import call_or_replay, chat_request, open_progress, read_json, request_hash
from run_healthcare_date_validation import check_hashes, health, write_rows
from run_qa import make_agent_prompt
from summarize_final_eval299 import summarize_resources

FINAL = ROOT / "results/final_eval299_20261119_210500"
DEV = ROOT / "results/soft_rerank_20261118"
METHOD = ROOT / "configs/soft_rerank_v1.json"
CONDITIONS = ("bm25", "dense", "full")
FROZEN_FILES = ("split_ids.json", "baseline_config.json", "reference_answers.json",
                "agent_system.txt", "judge_system.txt", "retrieval_dense.jsonl")
KEYS = ("uid", "domain", "question_type", "question")


def index_rows(path):
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    by_uid = {row["uid"]: row for row in rows}
    assert len(by_uid) == len(rows), path
    return by_uid


def freeze(run):
    assert not run.exists(), "Choose a new run directory"
    original = read_json(FINAL / "run_manifest.json")
    config = read_json(FINAL / "baseline_config.json")
    split = read_json(FINAL / "split_ids.json")["splits"]
    assert original["status"] == "complete" and original["upstream_commit"] == upstream_commit()
    assert len(split["eval"]) == 299 and set(split["eval"]).isdisjoint(split["dev"])
    assert config == read_json(DEV / "baseline_config.json")
    assert (FINAL / "split_ids.json").read_bytes() == (DEV / "split_ids.json").read_bytes()
    assert original["judge_answer_transform"] == "one_outer_angle_bracket_pair"
    assert config["top_k"] == 10
    current = health(config)
    for name in FROZEN_FILES:
        assert sha256(FINAL / name) == original["prepared_sha256"][name], name
    # Verify the frozen production dependencies, model files, and dataset bytes.
    locks = original["inputs_sha256"]
    for name, digest in locks.items():
        assert sha256(ROOT / name) == digest, name
    evidence = read_json(ROOT / "submission/VERIFIED_EVIDENCE.json")
    for name, digest in evidence["qa_sha256"].items():
        assert sha256(FINAL / f"qa_{name}.jsonl") == digest, name
    # The method file continues to describe its provenance as dev-only. The new
    # manifest authorizes evaluation of the unchanged scorer on the held-out split.
    assert read_json(METHOD)["split"] == "dev"
    dev_cases = read_json(DEV / "analysis/review_cases.json")["cases"]
    assert {row["uid"] for row in dev_cases} <= set(split["dev"])
    sources = [
        Path(__file__).resolve(), METHOD, DEV / "baseline_config.json", DEV / "split_ids.json",
        DEV / "analysis/review_cases.json", ROOT / "scripts/run_healthcare_date_validation.py",
        ROOT / "scripts/summarize_final_eval299.py", ROOT / "src/group_memory/date_verification.py",
        ROOT / "submission/VERIFIED_EVIDENCE.json", FINAL / "run_manifest.json",
        *(FINAL / name for name in FROZEN_FILES),
        *(FINAL / f"qa_{name}.jsonl" for name in evidence["qa_sha256"]),
    ]
    locks.update({str(path.relative_to(ROOT)): sha256(path) for path in sources})
    run.mkdir(parents=True)
    for name in FROZEN_FILES:
        (run / name).write_bytes((FINAL / name).read_bytes())
    (run / "method_config.json").write_bytes(METHOD.read_bytes())
    write_json(run / "server_health.json", current)
    commands = [
        ".venv-mlx/bin/python scripts/manage_mlx_server.py start",
        *(f".venv/bin/python -B scripts/run_part3_eval299.py {stage} --run-dir {shlex.quote(str(run.relative_to(ROOT)))}"
          for stage in ("freeze", "prepare", "qa", "summarize")),
    ]
    (run / "commands.txt").write_text("\n".join(commands) + "\n")
    manifest = {
        "status": "frozen", "frozen_at": now(), "question_count": 299, "split": "eval",
        "condition_order": CONDITIONS, "temperature": original["temperature"],
        "judge_answer_transform": original["judge_answer_transform"], "upstream_commit": upstream_commit(),
        "git_head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "method": "Frozen full soft rerank v1; no tuning, date annotation, reply backfill, or external data.",
        "prior_exposure": "UIDs are outside original rule development; these questions were already scored for RQ2.",
        "primary_comparisons": ["full_vs_dense", "full_vs_bm25"],
        "bootstrap": {"seed": BOOTSTRAP_SEED, "draws": BOOTSTRAP_DRAWS, "unit": "question"},
        "audit_scope": "All full/BM25/E5 discordant verdicts with explicit speaker or group targets; "
                       "inspect implicit-user disagreements and substantive context changes for evidence-use errors.",
        "inputs_sha256": locks,
        "prepared_sha256": {name: sha256(run / name) for name in
                            (*FROZEN_FILES, "method_config.json", "server_health.json", "commands.txt")},
    }
    write_json(run / "run_manifest.json", manifest)
    print(f"Froze {len(split['eval'])} evaluation UIDs and {len(locks)} source hashes.", flush=True)


def prepare(run, manifest):
    from transformers import AutoTokenizer

    assert manifest["status"] == "frozen"
    config = read_json(run / "baseline_config.json")
    method = read_json(run / "method_config.json")
    split = read_json(run / "split_ids.json")["splits"]
    eval_ids, dev_ids = set(split["eval"]), set(split["dev"])
    gold = read_json(run / "reference_answers.json")
    old_e5 = index_rows(run / "retrieval_dense.jsonl")
    dev_cases = {row["uid"]: row["full_ids"] for row in
                 read_json(DEV / "analysis/review_cases.json")["cases"]}
    dev_bm = {}
    for domain in config["domains"]:
        dev_bm.update(index_rows(ROOT / f"results/dev128_20261116/qa_bm25/{domain}.jsonl"))
    assert dev_bm.keys() == dev_ids and old_e5.keys() == gold.keys() == eval_ids
    official, _ = official_modules()
    qa = config["qa"]
    server = read_json(run / "server_health.json")["load_metrics"]["config"]
    tokenizer = AutoTokenizer.from_pretrained(ROOT / server["model_path"], local_files_only=True)
    agent = (run / "agent_system.txt").read_text().strip()
    encoder = E5Encoder(config["embedding"], ROOT / config["embedding"]["local_dir"])
    results = {"bm25": {}, "full": {}}
    stats = {}
    maximum = 0
    start = time.perf_counter()
    for domain in config["domains"]:
        source = conversation_path(domain)
        messages = official.load_conversation_messages(str(source))
        assert len(messages) == 30000
        bm25 = BM25Retriever(messages)
        dense = DenseRetriever(messages, encoder, source, ROOT / f"stores/e5-small-v2/{domain}")
        assert dense.cache_hit
        reranker = SoftReranker(messages, method["weights"])
        counts = Counter()
        timings = Counter()
        for original in questions_for(domain):
            uid = original["uid"]
            if uid not in eval_ids and uid not in dev_ids:
                continue
            # These are the only per-question inputs allowed to enter retrieval.
            q = {key: original.get(key) for key in ("question", "asking_user_id")}
            query = search_query(q)
            tick = time.perf_counter()
            bm_hits = bm25.retrieve(query, method["source_depth"])
            bm_ids = [messages[i]["msg_node"] for i, _ in bm_hits[:config["top_k"]]]
            timings["bm25_seconds"] += time.perf_counter() - tick
            if uid in dev_ids:
                assert bm_ids == [h["msg_node"] for h in dev_bm[uid]["retrieved"]], uid
                counts["reproduced_dev_bm25"] += 1
                if uid not in dev_cases:
                    continue

            tick = time.perf_counter()
            dense_hits = dense.retrieve(query, method["source_depth"])
            dense_ids = [messages[i]["msg_node"] for i, _ in dense_hits[:config["top_k"]]]
            candidates = build_candidates(bm_hits, dense_hits, method["candidate_count"], method["rrf_constant"])
            assert len(candidates) == method["candidate_count"]
            targets = reranker.targets(q["question"], q["asking_user_id"])
            features = [reranker.features(row, targets) for row in candidates]
            chosen = reranker.select(candidates, targets, "full", config["top_k"], features)
            timings["dense_and_full_seconds"] += time.perf_counter() - tick
            if uid in dev_ids:
                assert [messages[h["message_index"]]["msg_node"] for h in chosen] == dev_cases[uid], uid
                counts["reproduced_dev_full"] += 1
                continue

            prior = old_e5[uid]
            assert dense_ids == [hit["msg_node"] for hit in prior["retrieved"]], uid
            assert prior["question"] == q["question"] and prior.get("asking_user_id") == q["asking_user_id"]
            assert gold[uid] == original["answer"]
            packed_targets = asdict(targets)
            packed_targets["objects"] = sorted(packed_targets["objects"])
            ordered_pool = [(messages[c["message_index"]]["msg_node"], c["bm25_rank"], c["dense_rank"])
                            for c in candidates]
            counts["questions"] += 1
            counts["group_feature_available"] += any(item["group"] > 0 for item in features)
            counts["speaker_feature_available"] += any(item["speaker"] > 0 for item in features)
            for mode, ranked in (
                ("bm25", [(i, s, None) for i, s in bm_hits[:config["top_k"]]]),
                ("full", [(r["message_index"], r["final_score"], r) for r in chosen]),
            ):
                row = {k: prior[k] for k in (*KEYS, "original_id", "search_query", "asking_user_id")}
                row["retrieved"] = []
                if mode == "full":
                    row["targets"] = packed_targets
                    row["candidate_ids_and_ranks"] = ordered_pool
                for rank, (idx, score, trace) in enumerate(ranked, 1):
                    message = messages[idx]
                    hit = {"rank": rank, "message_index": idx, "msg_node": message["msg_node"],
                           "channel": message["_channel"], "author": message.get("author"), "score": score,
                           "formatted_passage": official.format_retrieved_message(message)}
                    if trace is not None:
                        hit["rerank_trace"] = trace
                    row["retrieved"].append(hit)
                assert len({hit["msg_node"] for hit in row["retrieved"]}) == config["top_k"]
                messages_for_prompt = [{"role": "system", "content": agent},
                                       {"role": "user", "content": make_agent_prompt(row)}]
                tokens = len(tokenizer.apply_chat_template(
                    messages_for_prompt, tokenize=True, return_dict=False, add_generation_prompt=True,
                    enable_thinking=qa["enable_thinking"]))
                maximum = max(maximum, tokens)
                assert tokens + qa["agent_max_tokens"] <= server["max_context_tokens"], uid
                results[mode][uid] = row
        stats[domain] = {"counts": dict(counts), "timings_including_dev_reproduction": dict(timings)}
        print(json.dumps({domain: stats[domain]}), flush=True)
    assert sum(d["counts"]["reproduced_dev_bm25"] for d in stats.values()) == len(dev_ids)
    assert sum(d["counts"]["reproduced_dev_full"] for d in stats.values()) == len(dev_cases)
    for mode, rows in results.items():
        assert rows.keys() == eval_ids
        write_rows(run / f"retrieval_{mode}.jsonl", (rows[uid] for uid in old_e5))
    write_json(run / "retrieval_summary.json", {
        "domains": stats, "wall_seconds": time.perf_counter() - start,
        "process_peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "maximum_new_answer_prompt_tokens": maximum,
    })
    names = ("retrieval_bm25.jsonl", "retrieval_full.jsonl", "retrieval_summary.json")
    manifest["prepared_sha256"].update({name: sha256(run / name) for name in names})
    manifest.update(status="prepared", prepared_at=now())
    write_json(run / "run_manifest.json", manifest)


def inputs(run, manifest):
    contexts = {c: index_rows(run / f"retrieval_{c}.jsonl") for c in CONDITIONS}
    gold = read_json(run / "reference_answers.json")
    assert all(rows.keys() == gold.keys() for rows in contexts.values())
    qa = read_json(run / "baseline_config.json")["qa"]
    prompts = {role: (run / f"{role}_system.txt").read_text().strip() for role in ("agent", "judge")}
    def agent_request(row):
        return chat_request(qa, manifest["temperature"], "agent", prompts["agent"], make_agent_prompt(row), row["uid"])
    def judge_request(row, answer):
        prompt = f"Question:\n{row['question']}\n\nGold Answer:\n{gold[row['uid']]}\n\nAgent Answer:\n{answer}\n"
        return chat_request(qa, manifest["temperature"], "judge", prompts["judge"], prompt, row["uid"])
    return contexts, gold, qa, agent_request, judge_request


def verify_prediction(row, context, gold, revision, agent_request, judge_request, official):
    assert all(row[k] == context[k] for k in KEYS)
    assert row["gold_answer"] == gold
    assert row["retrieved_ids"] == [hit["msg_node"] for hit in context["retrieved"]]
    assert row["agent_key"] == request_hash(agent_request(context), revision)
    normalized = drop_outer_brackets(row["agent_answer"])
    assert normalized == row["judge_input_answer"]
    assert row["judge_key"] == request_hash(judge_request(context, normalized), revision)
    verdict = official.parse_judgment(row["judge_answer"])
    assert row["correct"] == (verdict is True) and row["judge_parse_unclear"] == (verdict is None)


def run_qa(run, manifest):
    assert manifest["status"] in {"prepared", "qa_running"}
    contexts, gold, qa, agent_request, judge_request = inputs(run, manifest)
    health(read_json(run / "baseline_config.json"))
    old = index_rows(FINAL / "qa_dense.jsonl")
    assert old.keys() == gold.keys()
    revision = qa["model_revision"]
    official, _ = official_modules()
    start = time.perf_counter()
    with httpx.Client(trust_env=False) as http, open_progress(run / "qa.sqlite3") as db:
        client = OpenAI(base_url=qa["base_url"], api_key="local-not-a-secret", timeout=120,
                        max_retries=0, http_client=http)
        with db:
            for uid, row in old.items():
                verify_prediction(row, contexts["dense"][uid], gold[uid], revision, agent_request, judge_request, official)
                for role in ("agent", "judge"):
                    request = agent_request(contexts["dense"][uid]) if role == "agent" else judge_request(
                        contexts["dense"][uid], row["judge_input_answer"])
                    assert row[f"{role}_cost"]["seed"] == request["seed"]
                    cached = {"raw_output": row[f"{role}_raw_output"], "reasoning": row[f"{role}_reasoning"],
                              "answer": row[f"{role}_answer"], "cost": row[f"{role}_cost"]}
                    db.execute("INSERT OR IGNORE INTO responses VALUES (?,?,?,?,?)",
                               (row[f"{role}_key"], role, uid, "dense_archive", json.dumps(cached, ensure_ascii=False)))
                db.execute("INSERT OR IGNORE INTO predictions VALUES (?,?,?,?,?)",
                           ("dense", uid, row["agent_key"], row["judge_key"], json.dumps(row, ensure_ascii=False)))
        manifest.update(status="qa_running", qa_started_at=manifest.get("qa_started_at", now()))
        write_json(run / "run_manifest.json", manifest)
        done = set(db.execute("SELECT condition,uid FROM predictions"))
        print(f"E5 verified and reused: {len(old)} answer/judge pairs. New-arm checkpoint: {len(done) - len(old)}.", flush=True)
        for pos, uid in enumerate(contexts["dense"], 1):
            for mode in ("bm25", "full"):
                if (mode, uid) in done:
                    continue
                row = contexts[mode][uid]
                agent_key, answer, _ = call_or_replay(
                    db, client, agent_request(row), revision, "agent", uid, mode, official)
                normalized = drop_outer_brackets(answer["answer"])
                judge_key, judged, _ = call_or_replay(
                    db, client, judge_request(row, normalized), revision, "judge", uid, mode, official)
                parsed = official.parse_judgment(judged["answer"])
                result = {k: row[k] for k in KEYS}
                result.update(condition=mode, gold_answer=gold[uid],
                              retrieved_ids=[hit["msg_node"] for hit in row["retrieved"]],
                              judge_input_answer=normalized, correct=parsed is True,
                              judge_parse_unclear=parsed is None, agent_key=agent_key, judge_key=judge_key)
                for role, data in (("agent", answer), ("judge", judged)):
                    for key in ("raw_output", "reasoning", "answer", "cost"):
                        result[f"{role}_{key}"] = data[key]
                with db:
                    db.execute("INSERT INTO predictions VALUES (?,?,?,?,?)",
                               (mode, uid, agent_key, judge_key, json.dumps(result, ensure_ascii=False)))
            if pos % 5 == 0 or pos == len(gold):
                print(f"Checkpoint {pos}/{len(gold)} on both new arms ({time.perf_counter()-start:.0f}s this invocation).",
                      flush=True)
        assert db.execute("SELECT count(*) FROM predictions").fetchone()[0] == len(gold)*len(CONDITIONS)
        for mode in CONDITIONS:
            rows = dict(db.execute("SELECT uid,result FROM predictions WHERE condition=?", (mode,)))
            assert rows.keys() == gold.keys()
            write_rows(run / f"qa_{mode}.jsonl", (json.loads(rows[uid]) for uid in contexts["dense"]))
        records = [(role, origin, json.loads(result)) for role, origin, result in db.execute(
            "SELECT role,origin_condition,result FROM responses")]
        db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    resources = {
        "wall_seconds_last_invocation": time.perf_counter() - start,
        "process_peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "execution": {mode: {role: summarize_resources([rec for r, origin, rec in records
                                                        if origin == mode and role == r])
                             for role in ("agent", "judge")}
                      for mode in ("bm25", "full", "dense_archive")},
    }
    write_json(run / "qa_resources.json", resources)
    manifest.update(status="qa_complete", qa_completed_at=now(),
                    output_sha256={path.name: sha256(path) for path in
                                   [*(run / f"qa_{c}.jsonl" for c in CONDITIONS), run / "qa_resources.json"]})
    write_json(run / "run_manifest.json", manifest)


def summarize(run, manifest):
    assert manifest["status"] in {"qa_complete", "verified"}
    assert all(sha256(run / name) == digest for name, digest in manifest["output_sha256"].items())
    contexts, gold, qa, agent_request, judge_request = inputs(run, manifest)
    official, _ = official_modules()
    rows = {mode: index_rows(run / f"qa_{mode}.jsonl") for mode in CONDITIONS}
    for mode, cases in rows.items():
        assert cases.keys() == gold.keys()
        for uid, row in cases.items():
            verify_prediction(row, contexts[mode][uid], gold[uid], qa["model_revision"],
                              agent_request, judge_request, official)
    assert rows["dense"] == index_rows(FINAL / "qa_dense.jsonl")
    assert sum(row["correct"] for row in rows["dense"].values()) == 84
    assert sum(row["correct"] for row in index_rows(FINAL / "qa_dense_inline.jsonl").values()) == 111
    groups = {"overall": list(gold)}
    groups.update({kind: [uid for uid in gold if rows["dense"][uid]["question_type"] == kind]
                   for kind in QUESTION_TYPES})
    summary = {}
    for group, uids in groups.items():
        result = {"n": len(uids), "correct": {c: sum(rows[c][u]["correct"] for u in uids)
                                             for c in CONDITIONS}}
        for before in ("dense", "bm25"):
            pairs = [(rows[before][u]["correct"], rows["full"][u]["correct"]) for u in uids]
            result[f"full_vs_{before}"] = {**paired_counts(pairs), "paired_95_ci_pp": paired_interval(pairs)}
        summary[group] = result
    audit = []
    for uid in gold:
        full = contexts["full"][uid]
        outcomes = {mode: rows[mode][uid]["correct"] for mode in CONDITIONS}
        flags = {"group_target": bool(full["targets"]["groups"]),
                 "speaker_target": bool(full["targets"]["authors"]) or full["question_type"] == "user_implicit"}
        ids = {mode: rows[mode][uid]["retrieved_ids"] for mode in CONDITIONS}
        changed = any(set(ids["full"]) != set(ids[mode]) for mode in ("dense", "bm25"))
        if any(flags.values()) and (len(set(outcomes.values())) > 1 or (changed and not outcomes["full"])):
            audit.append({"uid": uid, **flags, "outcomes": outcomes, "context_sets_changed": changed,
                          "targets": full["targets"]})
    report = {"scoring": "Original automated judge protocol; E5 raw exact archived response reuse.",
              "groups": summary, "scope_audit_candidates": len(audit),
              "full_changed_message_sets": {c: sum(set(rows["full"][u]["retrieved_ids"]) !=
                                                   set(rows[c][u]["retrieved_ids"]) for u in gold)
                                            for c in ("dense", "bm25")}}
    write_json(run / "summary.json", report)
    write_rows(run / "scope_audit_candidates.jsonl", audit)
    manifest.update(status="verified", verified_at=now(),
                    verification_sha256={name: sha256(run / name) for name in
                                         ("summary.json", "scope_audit_candidates.jsonl")})
    write_json(run / "run_manifest.json", manifest)
    print(json.dumps(report, indent=2), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("freeze", "prepare", "qa", "summarize"))
    parser.add_argument("--run-dir", required=True, type=Path)
    args = parser.parse_args()
    run = args.run_dir.resolve()
    assert run.parent == ROOT / "results" and run.name.startswith("part3_eval299_")
    if args.stage == "freeze":
        freeze(run)
        return
    with (run / "qa.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        manifest = read_json(run / "run_manifest.json")
        check_hashes(run, manifest)
        {"prepare": prepare, "qa": run_qa, "summarize": summarize}[args.stage](run, manifest)


if __name__ == "__main__":
    main()
