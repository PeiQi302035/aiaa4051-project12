#!/usr/bin/env python3
"""Verify replay and token budgets without generating model answers."""
import argparse
import importlib.metadata
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from transformers import AutoTokenizer
from group_memory.common import ROOT, sha256, write_json
from event_memory_qa import seed_archive
from run_event_memory import CONDITIONS, read_json, verify
from run_final_eval299 import chat_request, open_progress, request_hash
from run_qa import make_agent_prompt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    run = parser.parse_args().run_dir.resolve()
    manifest, inputs = verify(run)
    config = read_json(run / "baseline_config.json")["qa"]
    server = read_json(ROOT / "configs/local_mlx_server.json")
    model_dir = ROOT / server["model_path"]
    if not (model_dir / "tokenizer.json").exists():
        raise SystemExit("Pinned tokenizer missing; retrieval works, token preflight needs the tokenizer")
    tokenizer = AutoTokenizer.from_pretrained(model_dir, local_files_only=True)
    agent = (run / "agent_system.txt").read_text().strip()
    judge = (run / "judge_system.txt").read_text().strip()
    db = open_progress(":memory:")
    verified = seed_archive(db, run, inputs, config, agent, judge, manifest["temperature"])
    known = {x[0] for x in db.execute("SELECT key FROM responses WHERE role='agent'")}
    new = set()
    modes = {}
    for mode in CONDITIONS:
        lengths, replay = [], 0
        for uid, row in inputs[mode].items():
            request = chat_request(config, manifest["temperature"], "agent", agent, make_agent_prompt(row), uid)
            fingerprint = request_hash(request, config["model_revision"])
            replay += fingerprint in known
            if fingerprint not in known:
                new.add(fingerprint)
            lengths.append(len(tokenizer.apply_chat_template(request["messages"], tokenize=True,
                           add_generation_prompt=True, enable_thinking=False)))
        if max(lengths) + config["agent_max_tokens"] > server["max_context_tokens"]:
            raise ValueError(f"Input budget exceeded in {mode}")
        modes[mode] = {"answer_observations_reusable_from_archive": replay,
                       "max_input_tokens": max(lengths), "mean_input_tokens": sum(lengths) / len(lengths)}
    db.close()
    plan = {"generation_executed": False, "baseline_requests_verified": verified,
            "unique_new_answer_requests": len(new), "new_judge_calls_upper_bound": len(new),
            "conditions": modes, "model_revision": config["model_revision"],
            "context_limit": server["max_context_tokens"], "planner_sha256": sha256(Path(__file__).resolve()),
            "client_packages": {name: importlib.metadata.version(name) for name in ("numpy", "openai", "transformers", "Jinja2")},
            "note": "Preflight only; does not verify weight completeness or measure accuracy"}
    write_json(run / "request_plan.json", plan)
    print(json.dumps(plan, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
