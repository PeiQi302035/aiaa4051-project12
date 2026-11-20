#!/usr/bin/env python3
"""Run the frozen complete development split, retaining inputs and stage resources."""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from group_memory.common import ROOT, now, sha256, upstream_commit, write_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, default=ROOT / "results/dev128_20261116")
    args = parser.parse_args()
    run = args.run_dir.resolve()
    run.mkdir(parents=True, exist_ok=False)
    split = json.loads((ROOT / "data/splits/split_ids.json").read_text())
    assert len(split["splits"]["dev"]) == len(set(split["splits"]["dev"])) == 128
    assert not set(split["splits"]["dev"]) & set(split["splits"]["eval"])
    for name, source in {
        "baseline_config.json": ROOT / "configs/baseline.json",
        "split_ids.json": ROOT / "data/splits/split_ids.json",
        "data_manifest.json": ROOT / "data/manifest.json",
        "model_config.json": ROOT / "configs/local_mlx_server.json",
    }.items():
        shutil.copyfile(source, run / name)
    manifest = {
        "started_at": now(), "upstream_commit": upstream_commit(), "split": "dev",
        "questions_per_method": 128, "methods": ["bm25", "dense"],
        "input_sha256": {p.name: sha256(p) for p in run.glob("*.json")},
        "status": "running", "stages": [],
        "notes": ["No evaluation-split questions are run.",
                  "Both methods use identical model, prompts, budgets and per-question seeds.",
                  "Retrieval uses complete 30000-message corpora and content only.",
                  "Quantized local answer model also acts as judge; automated verdicts require audit."],
    }
    write_json(run / "run_manifest.json", manifest)
    for stage, method in [(s, m) for s in ["retrieval", "qa"] for m in ["bm25", "dense"]]:
        if sha256(ROOT / "configs/baseline.json") != manifest["input_sha256"]["baseline_config.json"]:
            raise RuntimeError("Baseline settings changed during the run")
        if stage == "retrieval":
            command = [str(ROOT / ".venv/bin/python"), "scripts/run_retrieval.py", "--method", method,
                       "--split", "dev", "--limit", "0", "--output-dir", str(run / f"retrieval_{method}")]
        else:
            command = [str(ROOT / ".venv/bin/python"), "scripts/run_qa.py", "--retrieval-dir",
                       str(run / f"retrieval_{method}"), "--output-dir", str(run / f"qa_{method}"),
                       "--config", str(run / "baseline_config.json")]
        item = {"stage": stage, "method": method, "started_at": now(), "command": command}
        manifest["stages"].append(item)
        write_json(run / "run_manifest.json", manifest)
        print(json.dumps(item), flush=True)
        result = subprocess.run([
            str(ROOT / ".venv-mlx/bin/python"), "scripts/measure_command.py",
            "--output", str(run / f"{method}_{stage}_resources.json"),
            "--log", str(run / f"{method}_{stage}.log"), "--", *command,
        ], cwd=ROOT)
        item.update(finished_at=now(), return_code=result.returncode)
        if result.returncode:
            manifest["status"] = "failed"
            write_json(run / "run_manifest.json", manifest)
            raise SystemExit(result.returncode)
        write_json(run / "run_manifest.json", manifest)
    manifest.update(status="complete", finished_at=now())
    write_json(run / "run_manifest.json", manifest)


if __name__ == "__main__":
    main()
