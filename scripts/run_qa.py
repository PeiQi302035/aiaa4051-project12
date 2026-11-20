#!/usr/bin/env python3
"""Consume saved retrieval outputs with a local QA model and judge; preserves upstream prompts."""
import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from group_memory.common import ROOT, UPSTREAM, now, official_modules, questions_for, upstream_commit, write_json


def make_agent_prompt(record: dict) -> str:
    asker = record.get("asking_user_id") or ""
    asker_line = f"Asking user: {asker}\n\n" if asker else ""
    passages = "\n\n".join(f"[{i}] {hit['formatted_passage']}" for i, hit in enumerate(record["retrieved"], 1))
    return f"{asker_line}Question:\n{record['question']}\n\nRetrieved passages:\n{passages}\n\nAnswer the question using the retrieved passages."


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--retrieval-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--check-only", action="store_true", help="Only list served models; do not generate answers")
    parser.add_argument("--config", type=Path, default=ROOT / "configs/baseline.json")
    args = parser.parse_args()
    from openai import OpenAI
    import httpx

    official, _ = official_modules()
    config = json.loads(args.config.read_text())["qa"]
    local = urlparse(config["base_url"]).hostname in {"localhost", "127.0.0.1", "::1"}
    client = OpenAI(
        base_url=config["base_url"], api_key=os.getenv("PROJECT12_LOCAL_API_KEY", "local-not-a-secret"),
        timeout=120, max_retries=0, http_client=httpx.Client(trust_env=not local),
    )
    try:
        served = [m.id for m in client.models.list().data]
    except Exception as error:
        raise SystemExit(f"Local model service unavailable ({type(error).__name__}). Start the configured server at {config['base_url']} first.")
    missing = {config["agent_model"], config["judge_model"]} - set(served)
    if missing:
        raise SystemExit(f"Configured models are not served: {sorted(missing)}; available IDs: {served}")
    if args.check_only:
        print(json.dumps({"endpoint": config["base_url"], "served_models": served}, indent=2))
        return
    retrieval_summary = json.loads((args.retrieval_dir / "summary.json").read_text())
    if retrieval_summary["upstream_commit"] != upstream_commit():
        raise SystemExit("Retrieval outputs and current official repository have different versions.")
    output_dir = args.output_dir or ROOT / "results" / f"qa_{args.retrieval_dir.name}"
    output_dir.mkdir(parents=True, exist_ok=True)
    agent_system = (UPSTREAM / "prompts/hipporag_agent_system.txt").read_text().strip()
    judge_system = (UPSTREAM / "prompts/hipporag_judge_system.txt").read_text().strip()
    summary = {
        "stage": "qa_and_judge", "generated_at": now(), "upstream_commit": upstream_commit(),
        "retrieval_summary": retrieval_summary, "qa_config": config, "categories": {},
        "correct": 0, "total": 0, "api_failures": 0, "input_tokens": 0, "output_tokens": 0,
        "judge_unclear": 0, "agent_truncated": 0, "judge_truncated": 0,
        "sampled_peak_server_rss_bytes": 0, "peak_server_mlx_allocated_bytes": 0,
    }
    run_started = time.perf_counter()

    def complete(model, system, prompt, max_tokens, seed):
        started = time.perf_counter()
        response = client.chat.completions.create(
            model=model, messages=[{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            max_tokens=max_tokens, temperature=0.2,
            seed=seed,
            extra_body={"chat_template_kwargs": {"enable_thinking": config["enable_thinking"]}},
        )
        usage = response.usage
        cost = {
            "input_tokens": usage.prompt_tokens if usage else 0,
            "output_tokens": usage.completion_tokens if usage else 0,
            "seconds": time.perf_counter() - started,
            "finish_reason": response.choices[0].finish_reason,
            "seed": seed,
            "server": response.model_dump().get("x_metrics", {}),
        }
        summary["input_tokens"] += cost["input_tokens"]
        summary["output_tokens"] += cost["output_tokens"]
        summary["sampled_peak_server_rss_bytes"] = max(summary["sampled_peak_server_rss_bytes"], cost["server"].get("sampled_peak_process_rss_bytes", 0))
        summary["peak_server_mlx_allocated_bytes"] = max(summary["peak_server_mlx_allocated_bytes"], cost["server"].get("mlx_peak_allocated_bytes", 0))
        return response.choices[0].message.content or "", cost

    for domain in retrieval_summary["domains"]:
        question_map = {q["uid"]: q for q in questions_for(domain)}
        with (output_dir / f"{domain}.jsonl").open("w") as output:
            for line in (args.retrieval_dir / f"{domain}.jsonl").read_text().splitlines():
                record = json.loads(line)
                question = question_map[record["uid"]]
                if question["question"] != record["question"]:
                    raise ValueError("Retrieved question text does not match the pinned source.")
                result = {**record, "gold_answer": question["answer"], "agent_answer": "", "judge_answer": "", "correct": False}
                started = time.perf_counter()
                def request_seed(role):
                    value = f"{config.get('seed', 42)}:{record['uid']}:{role}"
                    return int.from_bytes(hashlib.sha256(value.encode()).digest()[:4], "big") % (2**31)
                try:
                    # Gold answers and question categories are excluded from this prompt.
                    raw_agent, result["agent_cost"] = complete(config["agent_model"], agent_system, make_agent_prompt(record), config["agent_max_tokens"], request_seed("agent"))
                    result["agent_reasoning"], result["agent_answer"] = official.split_reasoning_and_final(raw_agent)
                    judge_prompt = f"Question:\n{question['question']}\n\nGold Answer:\n{question['answer']}\n\nAgent Answer:\n{result['agent_answer']}\n"
                    raw_judge, result["judge_cost"] = complete(config["judge_model"], judge_system, judge_prompt, config["judge_max_tokens"], request_seed("judge"))
                    result["judge_reasoning"], result["judge_answer"] = official.split_reasoning_and_final(raw_judge)
                    judgment = official.parse_judgment(result["judge_answer"])
                    result["correct"] = judgment is True
                    summary["judge_unclear"] += int(judgment is None)
                    summary["agent_truncated"] += int(result["agent_cost"]["finish_reason"] == "length")
                    summary["judge_truncated"] += int(result["judge_cost"]["finish_reason"] == "length")
                except Exception as error:
                    result["error_type"] = type(error).__name__
                    summary["api_failures"] += 1
                result["total_seconds"] = time.perf_counter() - started
                summary["total"] += 1
                summary["correct"] += int(result["correct"])
                category = summary["categories"].setdefault(f"{domain}/{record['question_type']}", {"correct": 0, "total": 0})
                category["total"] += 1
                category["correct"] += int(result["correct"])
                output.write(json.dumps(result, ensure_ascii=False) + "\n")
                output.flush()
                print(json.dumps({"uid": record["uid"], "correct": result["correct"], "seconds": result["total_seconds"], "error": result.get("error_type")}), flush=True)
    summary["accuracy"] = summary["correct"] / summary["total"] if summary["total"] else None
    summary["qa_judge_wall_seconds"] = time.perf_counter() - run_started
    write_json(output_dir / "summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if summary["api_failures"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
