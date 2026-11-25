#!/usr/bin/env python3
"""Prepare and evaluate a frozen, development-only event/version retrieval contrast."""
from __future__ import annotations

import argparse
from collections import Counter
from copy import deepcopy
import hashlib
import importlib.metadata
import json
from pathlib import Path
import random
import shlex
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from group_memory.common import ROOT, conversation_path, now, official_modules, questions_for, search_query, sha256, upstream_commit, write_json
from group_memory.event_memory import EventMemory
from group_memory.retrieval import BM25Retriever

CONDITIONS = ("dense_inline", "event_pool", "event_version")
POOL_ARCHIVE = ROOT / "results/reply_pilot_20261119_153758/retrieval_dense"
BASELINE_ARCHIVE = ROOT / "results/dev128_conditional_backfill_20261120_153145/qa_A.jsonl"


def read_json(path):
    return json.loads(Path(path).read_text())


def read_rows(path):
    rows = [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]
    result = {row["uid"]: row for row in rows}
    if len(result) != len(rows):
        raise ValueError(f"Duplicate question ID in {path}")
    return result


def write_rows(path, rows):
    Path(path).write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows))


def select_dev(questions, splits, config, full=False):
    dev, held_out = set(splits["dev"]), set(splits["eval"])
    if dev & held_out:
        raise ValueError("Overlapping development and original held-out splits")
    available = {q["uid"]: q for q in questions if q["uid"] in dev}
    if set(available) != dev:
        raise ValueError("Missing development questions")
    if full:
        return sorted(dev)
    rng = random.Random(config["selection_seed"])
    selected = []
    for kind in sorted({q["question_type"] for q in available.values()}):
        pool = sorted(q["uid"] for q in available.values() if q["question_type"] == kind)
        rng.shuffle(pool)
        count = len(pool) if kind == "knowledge_update" and config["pilot_include_all_dev_knowledge_update"] else config["pilot_other_questions_per_type"]
        selected.extend(pool[:count])
    return sorted(selected)


def prepare(run, config_path, full=False):
    from prepare_date_annotation_qa import annotate_passage
    config = read_json(config_path)
    if tuple(config["conditions"]) != CONDITIONS:
        raise ValueError("Unexpected condition definitions")
    if run.exists():
        raise ValueError("Use a fresh run directory; existing experiments are immutable")
    split_path = ROOT / "data/splits/split_ids.json"
    splits = read_json(split_path)
    if upstream_commit() != splits["upstream_commit"]:
        raise ValueError("Upstream version differs from the archived experiment")
    questions = [q for domain in ("Finance", "Technology") for q in questions_for(domain)]
    selection = select_dev(questions, splits["splits"], config, full)
    selected = set(selection)
    question_map = {q["uid"]: q for q in questions if q["uid"] in selected}
    if not selected or not selected <= set(splits["splits"]["dev"]):
        raise ValueError("This runner permits development questions only")
    run.mkdir(parents=True)
    baseline = read_json(ROOT / "configs/baseline.json")
    sources = [Path(__file__).resolve(), config_path, split_path, ROOT / "scripts/event_memory_qa.py", ROOT / "src/group_memory/event_memory.py",
               ROOT / "src/group_memory/soft_rerank.py", ROOT / "scripts/prepare_date_annotation_qa.py",
               ROOT / "scripts/run_qa.py", ROOT / "scripts/run_final_eval299.py"]
    sources += [POOL_ARCHIVE / f"{domain}.jsonl" for domain in baseline["domains"]]
    manifest = {"status": "preparing", "started_at": now(), "stage": "development_pilot",
                "selection_note": "All 21 development knowledge-update questions plus three per other type; targeted, not representative",
                "question_count": len(selection), "question_uids": selection,
                "held_out_questions_run": 0, "conditions": list(CONDITIONS), "temperature": 0.2,
                "upstream_commit": upstream_commit(), "command": shlex.join([sys.executable, *sys.argv]),
                "sources_sha256": {str(path.relative_to(ROOT)): sha256(path) for path in sources},
                "version_semantics": "Question-conditioned lexical cues; neither truth labels nor an authoritative supersession graph",
                "comparison": "A original E5; B shared expanded pool plus content RRF; C same pool plus version scoring; all use identical date annotation"}
    if full:
        manifest["stage"] = "development_full"
        manifest["selection_note"] = "All 128 development questions; no original held-out queries"
    write_json(run / "manifest.json", manifest)
    write_json(run / "method_config.json", config)
    write_json(run / "baseline_config.json", baseline)
    write_json(run / "selection_uids.json", selection)
    write_json(run / "reference_answers.json", {uid: question_map[uid]["answer"] for uid in selection})
    for role in ("agent", "judge"):
        (run / f"{role}_system.txt").write_text((ROOT / f"vendor/GroupMemBench/prompts/hipporag_{role}_system.txt").read_text().strip() + "\n")
    official, _ = official_modules()
    contexts = {mode: [] for mode in CONDITIONS}
    traces = []
    timings = {}
    started = time.perf_counter()
    for domain in baseline["domains"]:
        source = conversation_path(domain)
        manifest["sources_sha256"][str(source.relative_to(ROOT))] = sha256(source)
        domain_start = time.perf_counter()
        messages = official.load_conversation_messages(str(source))
        event = EventMemory(messages, config)
        lexical = BM25Retriever(messages)
        archive = read_rows(POOL_ARCHIVE / f"{domain}.jsonl")
        for uid in selection:
            q = question_map[uid]
            if q["domain"] != domain:
                continue
            archived = archive[uid]
            dense = [event.ids[item["msg_node"]] for item in archived["candidate_pool"]]
            if [messages[i]["msg_node"] for i in dense[:10]] != [h["msg_node"] for h in archived["retrieved"]]:
                raise ValueError(f"Archived E5 prefix changed: {uid}")
            query = event.query(q["question"], q.get("asking_user_id"), dense[:config["protected_prefix"]])
            scores = lexical.index.get_scores(lexical.tokenize(search_query(q)))
            # Stable content ranking, matching the original lexical baseline tie policy.
            import numpy as np
            bm25 = [(int(i), float(scores[i])) for i in np.argsort(-scores, kind="stable")[:100]]
            pool, content, candidate_trace = event.candidates(query, dense, bm25, scores)
            choices = {"dense_inline": (dense[:10], []),
                       "event_pool": event.select(query, dense, pool, content, use_versions=False),
                       "event_version": event.select(query, dense, pool, content, use_versions=True)}
            for mode, (chosen, decisions) in choices.items():
                hits = []
                for rank, index in enumerate(chosen, 1):
                    message = messages[index]
                    original = official.format_retrieved_message(message)
                    annotated, marks = annotate_passage(original)
                    hits.append({"rank": rank, "msg_node": message["msg_node"],
                                 "formatted_passage": annotated})
                # Category is evaluation metadata, excluded by make_agent_prompt.
                row = {key: q.get(key) for key in ("uid", "domain", "question_type", "question", "asking_user_id")}
                row["retrieved"] = hits
                contexts[mode].append(row)
                if mode != "dense_inline":
                    traces.append({"uid": uid, "condition": mode, "candidate_trace": candidate_trace,
                                   "selected_ids": [messages[i]["msg_node"] for i in chosen],
                                   "baseline_ids": [messages[i]["msg_node"] for i in dense[:10]],
                                   "selection_trace": decisions})
        timings[domain] = {"messages": len(messages), "preparation_seconds": time.perf_counter() - domain_start}
    for mode in CONDITIONS:
        write_rows(run / f"retrieval_{mode}.jsonl", sorted(contexts[mode], key=lambda row: row["uid"]))
    write_rows(run / "selection_traces.jsonl", traces)
    prepared = ["method_config.json", "baseline_config.json", "selection_uids.json", "reference_answers.json",
                "agent_system.txt", "judge_system.txt", "selection_traces.jsonl"] + [f"retrieval_{mode}.jsonl" for mode in CONDITIONS]
    manifest.update(status="prepared", prepared_at=now(), retrieval_seconds=time.perf_counter() - started,
                    prepared_sha256={name: sha256(run / name) for name in prepared}, resources=timings)
    write_json(run / "manifest.json", manifest)
    verify(run)
    print(json.dumps({"prepared": str(run), "questions": len(selection), "seconds": manifest["retrieval_seconds"]}, indent=2))


def verify(run):
    manifest = read_json(run / "manifest.json")
    for name, digest in manifest["prepared_sha256"].items():
        if sha256(run / name) != digest:
            raise ValueError(f"Frozen input changed: {name}")
    for name, digest in manifest["sources_sha256"].items():
        if sha256(ROOT / name) != digest:
            raise ValueError(f"Frozen source changed: {name}; use a new run")
    dev = set(read_json(ROOT / "data/splits/split_ids.json")["splits"]["dev"])
    selection = set(read_json(run / "selection_uids.json"))
    if not selection or not selection <= dev:
        raise ValueError("Original held-out or unknown question requested")
    inputs = {mode: read_rows(run / f"retrieval_{mode}.jsonl") for mode in CONDITIONS}
    config = read_json(run / "method_config.json")
    for uid in selection:
        base = inputs["dense_inline"][uid]
        for mode in CONDITIONS:
            if set(inputs[mode]) != selection:
                raise ValueError("Different question sets across conditions")
            row = inputs[mode][uid]
            if {"answer", "gold_answer", "reference_answer"} & row.keys():
                raise ValueError("Reference found in retrieval record")
            ids = [hit["msg_node"] for hit in row["retrieved"]]
            if len(ids) != config["context_budget"] or len(set(ids)) != len(ids):
                raise ValueError("Invalid message budget")
            protect = config["protected_prefix"]
            if ids[:protect] != [hit["msg_node"] for hit in base["retrieved"][:protect]]:
                raise ValueError("Protected original E5 evidence displaced")
    traces = {(r["uid"], r["condition"]): r for r in map(json.loads, (run / "selection_traces.jsonl").read_text().splitlines())}
    for uid in selection:
        if traces[uid, "event_pool"]["candidate_trace"] != traces[uid, "event_version"]["candidate_trace"]:
            raise ValueError("Candidate pools or content scores differ between B and C")
    return manifest, inputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "verify", "qa", "summarize"))
    parser.add_argument("--run-dir", required=True, type=Path)
    parser.add_argument("--config", type=Path, default=ROOT / "configs/event_memory_v1.json")
    parser.add_argument("--full-dev", action="store_true")
    parser.add_argument("--base-url", help="Explicit compatible model endpoint; default is the frozen local URL")
    parser.add_argument("--model", help="Explicit model override; recorded as a different protocol")
    args = parser.parse_args()
    run = args.run_dir.resolve()
    if args.action == "prepare":
        prepare(run, args.config.resolve(), args.full_dev)
    elif args.action == "verify":
        manifest, _ = verify(run)
        print(json.dumps({"verified": True, "questions": manifest["question_count"]}))
    else:
        from event_memory_qa import evaluate, summarize
        if args.action == "qa":
            evaluate(run, base_url=args.base_url, model=args.model)
        else:
            summarize(run)


if __name__ == "__main__":
    main()
