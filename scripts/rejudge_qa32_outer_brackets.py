#!/usr/bin/env python3
"""Rejudge saved QA32 answers after removing one enclosing angle-bracket pair."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import time

import httpx
from openai import OpenAI

from run_soft_qa import request_seed
from group_memory.common import ROOT, UPSTREAM, now, official_modules, sha256, write_json


def read_json(path):
    return json.loads(path.read_text())


def drop_outer_brackets(answer):
    if len(answer) > 2 and answer.startswith("<") and answer.endswith(">"):
        return answer[1:-1]
    return answer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--run-dir", type=Path, required=True)
    args = parser.parse_args()
    source, run = args.source.resolve(), args.run_dir.resolve()
    frozen = read_json(source / "run_manifest.json")
    assert frozen["status"] == "complete" and frozen["question_count"] == 32
    assert frozen["held_out_questions_run"] == 0
    assert all(sha256(ROOT / path) == digest for path, digest in frozen["sources_sha256"].items())
    config = read_json(source / "baseline_config.json")
    qa = config["qa"]
    split = read_json(source / "split_ids.json")["splits"]
    uids = set(split["dev"])
    assert len(uids) == 32 and len(split["eval"]) == 299 and not uids.intersection(split["eval"])
    base_results = read_json(source / frozen["comparison"])
    official, _ = official_modules()
    judge_file = UPSTREAM / "prompts/hipporag_judge_system.txt"
    judge = judge_file.read_text().strip()
    assert sha256(judge_file) == frozen["sources_sha256"][str(judge_file.relative_to(ROOT))]
    method_order = frozen["condition_order"]
    input_files = [source / name for name in ("run_manifest.json", "baseline_config.json", "split_ids.json",
                                              frozen["comparison"])]
    input_files.extend(source / f"qa_{method}" / f"{domain}.jsonl"
                       for method in method_order for domain in config["domains"])
    input_files.append(judge_file)
    hashes = {str(path.relative_to(ROOT)):sha256(path) for path in input_files}
    requests, inputs = {}, {}
    for method in method_order:
        rows = inputs[method] = {}
        for domain in config["domains"]:
            path = source / f"qa_{method}" / f"{domain}.jsonl"
            for row in map(json.loads, path.read_text().splitlines()):
                uid = row["uid"]
                assert uid in uids and uid not in rows and uid.startswith(domain + "/")
                assert "error_type" not in row and row["agent_cost"]["finish_reason"] == "stop"
                assert row["judge_cost"]["finish_reason"] == "stop"
                assert official.parse_judgment(row["judge_answer"]) is row["correct"]
                original = row["agent_answer"]
                assert original == original.strip()
                normalized = drop_outer_brackets(original)
                seed = request_seed(qa["seed"], uid, "judge")
                assert seed == row["judge_cost"]["seed"]
                key = None
                if normalized != original:
                    assert original == f"<{normalized}>"
                    prompt = (f"Question:\n{row['question']}\n\nGold Answer:\n{row['gold_answer']}"
                              f"\n\nAgent Answer:\n{normalized}\n")
                    request = {
                        "model":qa["judge_model"], "messages":[{"role":"system", "content":judge},
                        {"role":"user", "content":prompt}], "max_tokens":qa["judge_max_tokens"],
                        "temperature":0.2, "seed":seed,
                        "extra_body":{"chat_template_kwargs":{"enable_thinking":qa["enable_thinking"]}},
                    }
                    signature = {"request":request, "revision":qa["model_revision"]}
                    key = hashlib.sha256(json.dumps(signature, ensure_ascii=False,
                                                    sort_keys=True).encode()).hexdigest()
                    requests.setdefault(key, (uid, request))
                rows[uid] = {"source":str(path.relative_to(ROOT)), "original_answer":original,
                             "normalized_answer":normalized, "original_correct":row["correct"],
                             "original_judge_answer":row["judge_answer"],
                             "original_judge_reasoning":row["judge_reasoning"],
                             "original_judge_cost":row["judge_cost"], "gold_answer":row["gold_answer"],
                             "judge_request_key":key}
        assert set(rows) == uids
        assert sum(r["original_correct"] for r in rows.values()) == base_results["conditions"][method]["correct"]

    run.mkdir(parents=True, exist_ok=True)
    manifest_file = run / "run_manifest.json"
    affected = sum(bool(r["judge_request_key"]) for rows in inputs.values() for r in rows.values())
    provenance = {"source":str(source.relative_to(ROOT)), "sources_sha256":hashes,
                  "question_count":len(uids), "condition_count":len(method_order),
                  "held_out_questions_run":0, "answer_model_calls":0,
                  "affected_rows":affected, "unique_judge_requests":len(requests),
                  "script_sha256":sha256(Path(__file__))}
    if manifest_file.exists():
        previous = read_json(manifest_file)
        assert previous["status"] == "running" and all(previous[k] == v for k, v in provenance.items())
    write_json(manifest_file, {**provenance, "status":"running", "prepared_at":now()})
    print(json.dumps({"affected_rows":affected, "unique_judge_requests":len(requests)}), flush=True)

    with httpx.Client(trust_env=False) as http:
        response = http.get(qa["base_url"].removesuffix("/v1") + "/health")
        response.raise_for_status()
        health = response.json()
        assert health["ready"] and health["model"] == qa["judge_model"]
        assert health["revision"] == qa["model_revision"]
        write_json(run / "server_health.json", health)
        client = OpenAI(base_url=qa["base_url"], api_key="local-not-a-secret", timeout=120,
                        max_retries=0, http_client=http)
        cache_path = run / "judge_cache.jsonl"
        cached = {}
        if cache_path.exists():
            for saved in map(json.loads, cache_path.read_text().splitlines()):
                key = saved["key"]
                assert key in requests and key not in cached
                assert saved["uid"] == requests[key][0] and saved["cost"]["seed"] == requests[key][1]["seed"]
                cached[key] = saved

        started = time.perf_counter()
        with cache_path.open("a") as cache_file:
            for key, (uid, request) in requests.items():
                if key in cached:
                    continue
                tick = time.perf_counter()
                result = client.chat.completions.create(**request)
                choice = result.choices[0]
                text = choice.message.content or ""
                reasoning, answer = official.split_reasoning_and_final(text)
                usage = result.usage
                cost = {"seconds":time.perf_counter() - tick, "seed":request["seed"],
                        "input_tokens":usage.prompt_tokens if usage else 0,
                        "output_tokens":usage.completion_tokens if usage else 0,
                        "finish_reason":choice.finish_reason,
                        "server":result.model_dump().get("x_metrics", {})}
                saved = {"key":key, "uid":uid, "raw_judge_output":text, "judge_answer":answer,
                         "judge_reasoning":reasoning, "parsed_correct":official.parse_judgment(answer),
                         "cost":cost}
                cache_file.write(json.dumps(saved, ensure_ascii=False) + "\n")
                cache_file.flush()
                cached[key] = saved
                print(json.dumps({"done":len(cached), "total":len(requests), "uid":uid,
                                  "parsed_correct":saved["parsed_correct"]}), flush=True)
        wall = time.perf_counter() - started

    assert set(cached) == set(requests)
    summary = {}
    for method, rows in inputs.items():
        transitions = Counter()
        shifts = {}
        for uid, row in rows.items():
            key = row["judge_request_key"]
            result = cached.get(key)
            old = row["original_correct"]
            new = old if result is None else result["parsed_correct"] is True
            row["new_correct"] = new
            row["new_judge_answer"] = row["original_judge_answer"] if result is None else result["judge_answer"]
            transitions[old, new] += 1
            if old != new:
                shifts[uid] = {"before":old, "after":new, "answer":row["normalized_answer"]}
        summary[method] = {"original_correct":sum(r["original_correct"] for r in rows.values()),
                           "normalized_correct":sum(r["new_correct"] for r in rows.values()),
                           "affected":sum(bool(r["judge_request_key"]) for r in rows.values()),
                           "gained":transitions[False, True], "lost":transitions[True, False],
                           "flips":shifts}

    assert all(sha256(ROOT / path) == digest for path, digest in hashes.items())
    stats = {"conditions":summary, "new_judge_calls":len(cached), "answer_model_calls":0, "held_out_questions_run":0,
             "affected_rows":affected, "duplicate_judge_inputs":affected-len(cached),
             "judge_unclear":sum(r["parsed_correct"] is None for r in cached.values()),
             "judge_truncated":sum(r["cost"]["finish_reason"] == "length" for r in cached.values()),
             "judge_model_seconds":sum(r["cost"]["seconds"] for r in cached.values()),
             "last_invocation_judge_wall_seconds":wall,
             "executed_peak_mlx_bytes":max((r["cost"]["server"].get("mlx_peak_allocated_bytes", 0)
                                            for r in cached.values()), default=0)}
    write_json(run / "comparison.json", stats)
    write_json(run / "paired_results.json", inputs)
    write_json(manifest_file, {**provenance, "status":"verified", "finished_at":now()})


if __name__ == "__main__":
    main()
