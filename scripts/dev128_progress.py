#!/usr/bin/env python3
"""Read-only progress for the complete development run."""
import json
from collections import Counter
from pathlib import Path

root = Path(__file__).resolve().parents[1]
run = root / "results/dev128_20261116"
manifest = json.loads((run / "run_manifest.json").read_text())
out = {"status": manifest["status"], "started_at": manifest["started_at"], "methods": {}}
for method in ["bm25", "dense"]:
    rows = [json.loads(l) for p in sorted((run / f"qa_{method}").glob("*.jsonl")) for l in p.read_text().splitlines() if l]
    out["methods"][method] = {
        "completed": len(rows), "correct": sum(r["correct"] for r in rows),
        "api_failures": sum("error_type" in r for r in rows),
        "agent_finish_reasons": dict(Counter(r.get("agent_cost", {}).get("finish_reason") for r in rows)),
        "judge_finish_reasons": dict(Counter(r.get("judge_cost", {}).get("finish_reason") for r in rows)),
        "mean_qa_judge_seconds": sum(r["total_seconds"] for r in rows)/len(rows) if rows else None,
    }
print(json.dumps(out, indent=2))
