#!/usr/bin/env python3
"""Read-only progress for the current soft-reranking experiment."""
import json
from pathlib import Path

run=Path(__file__).resolve().parents[1]/"results/soft_rerank_20261118"
m=json.loads((run/"run_manifest.json").read_text())
result={"status":m["status"],"methods":{}}
for variant in ["full","fusion","no_person","no_group","no_scope"]:
    rows=[json.loads(line) for p in (run/f"qa_{variant}").glob("*.jsonl") for line in p.read_text().splitlines() if line]
    result["methods"][variant]={"completed":len(rows),"correct":sum(r["correct"] for r in rows),
        "reused_pairs":sum(r["cache_info"]["reused"] for r in rows),"api_errors":sum("error_type" in r for r in rows),
        "answer_truncated":sum(r.get("agent_cost",{}).get("finish_reason")=="length" for r in rows)}
print(json.dumps(result,indent=2))
