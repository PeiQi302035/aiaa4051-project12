#!/usr/bin/env python3
"""Stage and run a development-only A/B for date binding with exact replay."""
import argparse
from collections import Counter
import fcntl
import json
from pathlib import Path
import random
import re
import sys
import time

import httpx
from openai import APIConnectionError, APIStatusError, OpenAI

from prepare_date_annotation_qa import annotate_passage, read_json
from rejudge_qa32_outer_brackets import drop_outer_brackets
from run_final_eval299 import call_or_replay, chat_request, open_progress, request_hash
from run_qa import make_agent_prompt
from run_soft_qa import pair_key
from group_memory.common import ROOT, now, official_modules, sha256, upstream_commit, write_json


RESULTS = ROOT / "results"
FINAL = RESULTS / "final_eval299_20261119_210500"
BASE = RESULTS / "dev128_20261116"
INLINE = RESULTS / "phase_date_inline_qa32_20261119_201750"
REJUDGE = RESULTS / "qa32_outer_bracket_judge_20261119_205145"
SPLIT = ROOT / "data/splits/split_ids.json"

DATE_BINDING = (
    "For date or time questions, identify the event and the type of date the question asks for: "
    "when it was posted or requested, when it was due, when it happened, or when it took effect. "
    "Use the date supported for that event and type. Treat a later instruction as a replacement "
    "only when the messages support that relation. If the evidence cannot identify the requested "
    "date, follow the existing insufficient-information instruction."
)
SMOKE = {
    "Finance/temporal/temporal_13": "posting versus deadline and competing instructions",
    "Finance/term_ambiguity/term_ambiguity_30": "absolute deadline in a single message",
    "Technology/multi_hop/multi_hop_17": "competing dates without a clear replacement",
    "Technology/knowledge_update/knowledge_update_26": "explicit policy update",
    "Finance/abstention/abstention_33": "insufficient evidence",
    "Technology/multi_hop/multi_hop_4": "non-date control",
}
PROMPT_CASES = {"Technology/temporal/temporal_2", *SMOKE}
QUOTAS_PER_DOMAIN = {"temporal": 8, "knowledge_update": 4, "abstention": 4, "non_time": 4}
SAMPLE_SEED = 42
TIME_REQUEST = re.compile(r"\b(?:when|date|deadline|what time|what day|eta)\b", re.I)
TRANSFORM = "one_outer_angle_bracket_pair"


def answer_request(qa, temperature, system, record, *, date_binding=False):
    system = system + "\n\n" + DATE_BINDING if date_binding else system
    return chat_request(qa, temperature, "agent", system, make_agent_prompt(record), record["uid"])


def judge_request(qa, temperature, system, record, gold, answer):
    prompt = (f"Question:\n{record['question']}\n\nGold Answer:\n{gold}"
              f"\n\nAgent Answer:\n{answer}\n")
    return chat_request(qa, temperature, "judge", system, prompt, record["uid"])


def verify_hashes(root, hashes):
    for name, frozen in hashes.items():
        if sha256(root / name) != frozen:
            raise ValueError(f"Input changed: {name}")


def development_ids():
    split = read_json(SPLIT)
    dev = split["splits"]["dev"]
    if len(dev) != 128 or len(set(dev)) != 128 or set(dev) & set(split["splits"]["eval"]):
        raise ValueError("Expected a disjoint 128-question development split.")
    return dev


def check_ids(rows):
    if not rows or len(set(rows)) != len(rows) or set(rows) - set(development_ids()):
        raise ValueError("Every selected UID must be unique and belong to dev128.")


def read_rows(path, field="uid"):
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    indexed = {row[field]: row for row in rows}
    if len(indexed) != len(rows):
        raise ValueError(f"Duplicate {field} in {path}.")
    return indexed


def write_rows(path, rows):
    with path.open("w") as output:
        for row in rows:
            output.write(json.dumps(row, ensure_ascii=False) + "\n")


def frozen_sources():
    finals = read_json(FINAL / "run_manifest.json")
    assert finals["status"] == "complete" and finals["judge_answer_transform"] == TRANSFORM
    assert finals["upstream_commit"] == upstream_commit()
    verify_hashes(ROOT, {
        name: digest for name, digest in finals["inputs_sha256"].items()
        if name in {"scripts/run_qa.py", "scripts/run_soft_qa.py", "scripts/run_final_eval299.py",
                    "scripts/prepare_date_annotation_qa.py", "scripts/serve_mlx.py",
                    "scripts/rejudge_qa32_outer_brackets.py", "src/group_memory/common.py",
                    "src/group_memory/phase_action_dates.py", "configs/local_mlx_server.json",
                    "vendor/GroupMemBench/baselines/rag_common/eval_lib.py"}
    })
    names = ("baseline_config.json", "agent_system.txt", "judge_system.txt", "server_health.json")
    verify_hashes(FINAL, {name: finals["prepared_sha256"][name] for name in names})
    qa32 = read_json(INLINE / "run_manifest.json")
    bracket = read_json(REJUDGE / "run_manifest.json")
    assert qa32["status"] == "complete" and bracket["status"] == "complete"
    assert bracket["source"] == str(INLINE.relative_to(ROOT))
    verify_hashes(ROOT, bracket["sources_sha256"])
    for archive in (INLINE, BASE):
        assert read_json(archive / "baseline_config.json") == read_json(FINAL / "baseline_config.json")
    return [FINAL / name for name in ("run_manifest.json", *names)], finals["temperature"]


def load_inputs(protocol, agent, judge):
    qa = protocol["qa"]
    bracket = read_json(REJUDGE / "paired_results.json")["dense_inline"]
    normalized = read_rows(REJUDGE / "judge_cache.jsonl", field="key")
    known, inputs, historical = {}, {}, {}
    for domain in protocol["domains"]:
        name = f"{domain}.jsonl"
        archived = read_rows(INLINE / "qa_dense_inline" / name)
        inline = read_rows(INLINE / "retrieval_dense_inline" / name)
        original = read_rows(BASE / "qa_dense" / name)
        assert set(inline) == set(archived) <= set(original)
        for uid, record in read_rows(BASE / "retrieval_dense" / name).items():
            old = original[uid]
            assert record["retrieved"] == old["retrieved"]
            assert record["question"] == old["question"]
            context = [dict(hit, formatted_passage=annotate_passage(hit["formatted_passage"])[0])
                       for hit in record["retrieved"]]
            assert len(context) == protocol["top_k"] == 10
            assert len({hit["msg_node"] for hit in context}) == 10
            target = {**record, "retrieved": context}
            inputs[uid] = {"uid": uid, "domain": domain, "question_type": record["question_type"],
                           "question": record["question"], "asking_user_id": record["asking_user_id"],
                           "retrieved": context, "gold_answer": old["gold_answer"]}
            if uid in archived:
                saved = archived[uid]
                assert make_agent_prompt(inline[uid]) == make_agent_prompt(saved) == make_agent_prompt(target)
                assert old["gold_answer"] == saved["gold_answer"]
                assert pair_key(target, saved["gold_answer"], qa, agent, judge) == saved["cache_info"]["key"]
                assert saved["agent_answer"] == bracket[uid]["original_answer"]
                special = normalized.get(bracket[uid]["judge_request_key"])
                historical[uid] = saved, special, INLINE / "qa_dense_inline" / name
                known[uid] = bracket[uid]["new_correct"]
            elif make_agent_prompt(old) == make_agent_prompt(target):
                historical[uid] = old, None, BASE / "qa_dense" / name
    assert set(inputs) == set(development_ids())
    assert len(known) == 32
    return inputs, known, historical


def select_cases(stage, inputs, known):
    if stage == "smoke":
        return [{"uid": uid, "stratum": label, "protected": False} for uid, label in SMOKE.items()]
    randomizer = random.Random(SAMPLE_SEED)
    cases = []
    for domain in sorted({row["domain"] for row in inputs.values()}):
        for stratum, quota in QUOTAS_PER_DOMAIN.items():
            def eligible(row):
                if row["domain"] != domain or row["uid"] in PROMPT_CASES:
                    return False
                kind = row["question_type"]
                if stratum == "non_time":
                    return kind in {"multi_hop", "term_ambiguity", "user_implicit"} and not TIME_REQUEST.search(row["question"])
                return kind == stratum

            available = sorted(r["uid"] for r in inputs.values() if eligible(r))
            protected_pool = [uid for uid in available if known.get(uid) is True]
            protected = randomizer.sample(protected_pool, 1) if protected_pool and stratum in {
                "temporal", "knowledge_update"} else []
            sampled = randomizer.sample([uid for uid in available if uid not in protected], quota - len(protected))
            cases.extend({"uid": uid, "stratum": stratum, "protected": uid in protected}
                         for uid in protected + sampled)
    randomizer.shuffle(cases)
    assert len(cases) == 40
    return cases


def output_from(row, role):
    return {"raw_output": row.get(f"{role}_raw_output"), "reasoning": row[f"{role}_reasoning"],
            "answer": row[f"{role}_answer"], "cost": row[f"{role}_cost"]}


def prepare(run, stage):
    sources, temperature = frozen_sources()
    assert temperature == 0.2
    protocol = read_json(FINAL / "baseline_config.json")
    qa = protocol["qa"]
    agent, judge = ((FINAL / f"{role}_system.txt").read_text().strip() for role in ("agent", "judge"))
    inputs, known, historical = load_inputs(protocol, agent, judge)
    selected = select_cases(stage, inputs, known)
    check_ids([case["uid"] for case in selected])
    if stage == "pilot":
        assert not any(case["uid"] in PROMPT_CASES for case in selected)
        assert {case["stratum"] for case in selected if case["protected"]} == {"temporal", "knowledge_update"}
    run.mkdir(parents=True, exist_ok=False)
    (run / "agent_system.txt").write_text(agent + "\n")
    (run / "judge_system.txt").write_text(judge + "\n")
    (run / "date_binding.txt").write_text(DATE_BINDING + "\n")
    write_json(run / "baseline_config.json", protocol)
    records = [inputs[case["uid"]] for case in selected]
    write_rows(run / "shared_inputs.jsonl", records)
    seeds = []
    official, _ = official_modules()
    for case, record in zip(selected, records, strict=True):
        uid = record["uid"]
        control = answer_request(qa, temperature, agent, record)
        treatment = answer_request(qa, temperature, agent, record, date_binding=True)
        assert control["messages"][0]["content"] == agent
        assert treatment["messages"][0]["content"] == agent + "\n\n" + DATE_BINDING
        assert control["messages"][1:] == treatment["messages"][1:]
        assert {k: v for k, v in control.items() if k != "messages"} == {
            k: v for k, v in treatment.items() if k != "messages"}
        case.update(context_sha256=request_hash(record["retrieved"], ""),
                    a_request_key=request_hash(control, qa["model_revision"]),
                    b_request_key=request_hash(treatment, qa["model_revision"]),
                    history="matching_answer" if uid in historical else "no_matching_answer")
        assert case["a_request_key"] != case["b_request_key"]
        if uid not in historical:
            continue
        row, special, source = historical[uid]
        if row["agent_cost"]["finish_reason"] != "stop":
            case["history"] = "historical_answer_was_truncated"
            continue
        assert row["agent_cost"]["seed"] == control["seed"]
        seeds.append({"key": case["a_request_key"], "uid": uid, "role": "agent",
                      "origin": str(source.relative_to(ROOT)), "result": output_from(row, "agent")})
        case["historical_original_correct"] = row["correct"]
        answer = drop_outer_brackets(row["agent_answer"])
        request = judge_request(qa, temperature, judge, record, record["gold_answer"], answer)
        key = request_hash(request, qa["model_revision"])
        if special is not None:
            assert special["key"] == key and special["uid"] == uid
            result = {"raw_output": special["raw_judge_output"], "reasoning": special["judge_reasoning"],
                      "answer": special["judge_answer"], "cost": special["cost"]}
            origin = REJUDGE / "judge_cache.jsonl"
        elif answer == row["agent_answer"]:
            result = output_from(row, "judge")
            origin = source
        else:
            case["history"] = "matching_answer_judge_needs_normalized_input"
            continue
        assert request["seed"] == result["cost"]["seed"]
        case["historical_frozen_judge_correct"] = official.parse_judgment(result["answer"]) is True
        if result["cost"]["finish_reason"] == "stop":
            seeds.append({"key": key, "uid": uid, "role": "judge",
                          "origin": str(origin.relative_to(ROOT)), "result": result})
    write_rows(run / "replay_seeds.jsonl", seeds)
    files = [Path(__file__), SPLIT, *sources, BASE / "baseline_config.json",
             BASE / "run_manifest.json", INLINE / "run_manifest.json", REJUDGE / "run_manifest.json",
             REJUDGE / "paired_results.json", REJUDGE / "judge_cache.jsonl"]
    for domain in protocol["domains"]:
        for parent, kind in ((BASE, "retrieval_dense"), (BASE, "qa_dense"), (INLINE, "retrieval_dense_inline"),
                             (INLINE, "qa_dense_inline")):
            files.append(parent / kind / f"{domain}.jsonl")
    prepared = ("agent_system.txt", "judge_system.txt", "date_binding.txt", "baseline_config.json",
                "shared_inputs.jsonl", "replay_seeds.jsonl")
    write_json(run / "run_manifest.json", {
        "stage": stage, "status": "prepared", "prepared_at": now(), "prepare_command": sys.argv,
        "split": "dev", "held_out_questions_run": 0, "temperature": temperature,
        "judge_answer_transform": TRANSFORM, "seed": SAMPLE_SEED, "cases": selected,
        "prompt_development_exclusions": sorted(PROMPT_CASES) if stage == "pilot" else [],
        "sampling": "2 domains, disjoint strata; one known historical A correct per domain/time or "
                    "domain/update when available; "
                    "seeded random remainder; prior fixed32 overlap permitted and documented.",
        "prior_dev32_overlap": sorted(set(known) & {c["uid"] for c in selected}),
        "thresholds": {"min_confirmed_net_temporal_update_repairs_with_sufficient_evidence": 3,
                       "max_confirmed_regressions_protected_abstention_or_control": 1,
                       "require_blind_adjudication": True},
        "replay_seed_counts": dict(Counter(item["role"] for item in seeds)),
        "historical_raw_output_note": "Some archives have only parsed answer and reasoning. "
                                      "Their original raw response is unavailable and recorded as null.",
        "source_sha256": {str(f.relative_to(ROOT)): sha256(f) for f in files},
        "prepared_sha256": {name: sha256(run / name) for name in prepared},
    })
    print(json.dumps({"stage": stage, "questions": len(records),
                      "replay_seed_counts": dict(Counter(item["role"] for item in seeds))}), flush=True)


def safe_call(db, client, request, revision, role, uid, condition, official, run):
    for attempt in (1, 2, 3):
        try:
            return call_or_replay(db, client, request, revision, role, uid, condition, official)
        except (APIConnectionError, APIStatusError) as error:
            status = getattr(error, "status_code", None)
            with (run / "retries.jsonl").open("a") as log:
                log.write(json.dumps({"uid": uid, "condition": condition, "role": role,
                                      "attempt": attempt, "status": status, "error": type(error).__name__}) + "\n")
            if attempt == 3 or (status is not None and status not in {408, 429} and status < 500):
                raise
            time.sleep(attempt)


def execute(run):
    from transformers import AutoTokenizer

    manifest_file = run / "run_manifest.json"
    manifest = read_json(manifest_file)
    verify_hashes(ROOT, manifest["source_sha256"])
    verify_hashes(run, manifest["prepared_sha256"])
    cases = manifest["cases"]
    check_ids([case["uid"] for case in cases])
    qa = read_json(run / "baseline_config.json")["qa"]
    assert qa["base_url"] == "http://127.0.0.1:8012/v1"
    agent, judge = ((run / f"{role}_system.txt").read_text().strip() for role in ("agent", "judge"))
    temperature = manifest["temperature"]
    revision = qa["model_revision"]
    records = read_rows(run / "shared_inputs.jsonl")
    assert set(records) == {case["uid"] for case in cases}
    official, _ = official_modules()
    wall = time.perf_counter()
    with httpx.Client(trust_env=False) as http, open_progress(run / "qa.sqlite3") as db:
        response = http.get(qa["base_url"].removesuffix("/v1") + "/health")
        response.raise_for_status()
        health = response.json()
        frozen = read_json(FINAL / "server_health.json")
        assert health["ready"] and health["model"] == qa["agent_model"] == qa["judge_model"]
        assert health["revision"] == revision
        assert all(health["load_metrics"][k] == frozen["load_metrics"][k] for k in ("config", "packages"))
        write_json(run / "server_health.json", health)
        model_config = health["load_metrics"]["config"]
        tokenizer = AutoTokenizer.from_pretrained(ROOT / model_config["model_path"], local_files_only=True)
        prepared = {}
        for case in cases:
            uid = case["uid"]
            record = records[uid]
            assert request_hash(record["retrieved"], "") == case["context_sha256"]
            for condition in ("A", "B"):
                req = answer_request(qa, temperature, agent, record, date_binding=condition == "B")
                assert request_hash(req, revision) == case[f"{condition.lower()}_request_key"]
                tokens = len(tokenizer.apply_chat_template(
                    req["messages"], tokenize=True, return_dict=False, add_generation_prompt=True,
                    enable_thinking=qa["enable_thinking"]))
                assert tokens + req["max_tokens"] <= model_config["max_context_tokens"]
                prepared[uid, condition] = req, tokens
        write_json(run / "request_preflight.json", [
            {"uid": case["uid"], "context_sha256": case["context_sha256"],
             "conditions": {c: {"request_key": request_hash(prepared[case["uid"], c][0], revision),
                                "expected_input_tokens": prepared[case["uid"], c][1]} for c in ("A", "B")}}
            for case in cases])
        with db:
            for row in read_rows(run / "replay_seeds.jsonl", field="key").values():
                assert row["uid"] in records
                db.execute("INSERT OR IGNORE INTO responses VALUES (?, ?, ?, ?, ?)",
                           (row["key"], row["role"], row["uid"], row["origin"],
                            json.dumps(row["result"], ensure_ascii=False)))
        manifest.update(status="running", executed_at=manifest.get("executed_at", now()),
                        execution_command=sys.argv)
        write_json(manifest_file, manifest)
        client = OpenAI(base_url=qa["base_url"], api_key="local-not-a-secret", timeout=120,
                        max_retries=0, http_client=http)
        done = set(db.execute("SELECT condition,uid FROM predictions"))
        assert all(c in {"A", "B"} and uid in records for c, uid in done)
        for position, case in enumerate(cases, 1):
            uid = case["uid"]
            record = records[uid]
            for condition in ("A", "B"):
                if (condition, uid) in done:
                    continue
                req, expected_tokens = prepared[uid, condition]
                key, answer, _ = safe_call(db, client, req, revision, "agent", uid, condition, official, run)
                assert answer["cost"]["input_tokens"] == expected_tokens
                sent = drop_outer_brackets(answer["answer"])
                judge_req = judge_request(qa, temperature, judge, record, record["gold_answer"], sent)
                jkey, score, _ = safe_call(db, client, judge_req, revision, "judge", uid, condition, official, run)
                verdict = official.parse_judgment(score["answer"])
                origins = [db.execute("SELECT origin_condition FROM responses WHERE key=?", (k,)).fetchone()[0]
                           for k in (key, jkey)]
                output = {
                    "uid": uid, "condition": condition, "domain": record["domain"],
                    "stratum": case["stratum"], "question_type": record["question_type"],
                    "context_sha256": case["context_sha256"], "retrieved_ids": [
                        hit["msg_node"] for hit in record["retrieved"]],
                    "question": record["question"], "gold_answer": record["gold_answer"],
                    "agent": answer, "judge_input_answer": sent, "judge": score,
                    "correct": verdict is True, "judge_parse_unclear": verdict is None,
                    "agent_key": key, "judge_key": jkey,
                    "agent_origin": origins[0], "judge_origin": origins[1],
                }
                with db:
                    db.execute("INSERT INTO predictions VALUES (?, ?, ?, ?, ?)",
                               (condition, uid, key, jkey, json.dumps(output, ensure_ascii=False)))
            print(json.dumps({"completed": position, "total": len(cases), "uid": uid}), flush=True)
        assert db.execute("SELECT count(*) FROM predictions").fetchone()[0] == 2 * len(cases)
        for condition in ("A", "B"):
            table = dict(db.execute("SELECT uid,result FROM predictions WHERE condition=?", (condition,)))
            write_rows(run / f"qa_{condition}.jsonl", (json.loads(table[c["uid"]]) for c in cases))
        db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    manifest.update(status="complete", completed_at=now(), last_execute_wall_seconds=time.perf_counter() - wall)
    write_json(manifest_file, manifest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "run"))
    parser.add_argument("--stage", choices=("smoke", "pilot"), default="smoke")
    parser.add_argument("--run-dir", required=True, type=Path)
    args = parser.parse_args()
    run = args.run_dir.resolve()
    if args.action == "prepare":
        prepare(run, args.stage)
    else:
        with (run / "qa.lock").open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            execute(run)


if __name__ == "__main__":
    main()
