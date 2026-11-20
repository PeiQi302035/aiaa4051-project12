#!/usr/bin/env python3
"""Freeze ten development questions before generation, using an outcome-independent rule."""
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from group_memory.common import ROOT, now, write_json


def main():
    selected = []
    # Use the previously fixed, type-round-robin retrieval order. Both domains get five questions.
    # Offset Technology by one to include user_implicit and cover all six types in ten questions.
    for domain, positions in [("Finance", range(5)), ("Technology", range(1, 6))]:
        records = [json.loads(line) for line in (ROOT / f"results/retrieval_bm25_dev/{domain}.jsonl").read_text().splitlines()]
        selected.extend(records[i] for i in positions)
    dev_ids = set(json.loads((ROOT / "data/splits/split_ids.json").read_text())["splits"]["dev"])
    ids = [record["uid"] for record in selected]
    assert len(ids) == len(set(ids)) == 10 and set(ids) <= dev_ids
    payload = {
        "selected_at": now(), "status": "development_smoke_only", "seed": 42,
        "selection_rule": "Finance positions 0..4 and Technology positions 1..5 in the pre-existing type-round-robin dev retrieval order; selected before any QA outcomes.",
        "ids": ids, "domains": dict(Counter(r["domain"] for r in selected)),
        "question_types": dict(Counter(r["question_type"] for r in selected)),
    }
    path = ROOT / "data/splits/smoke10_ids.json"
    if path.exists() and json.loads(path.read_text())["ids"] != ids:
        raise ValueError("An existing smoke split differs; do not silently replace it")
    if not path.exists():
        write_json(path, payload)
    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
