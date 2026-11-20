#!/usr/bin/env python3
"""Unbudgeted graph-neighborhood diagnostic; no claim about top10 answer quality."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from group_memory.common import ROOT, conversation_path, now, official_modules, write_json


def main():
    run = ROOT / "results/dev128_20261116"
    snapshot = json.loads((run / "analysis/field_probe_inputs.json").read_text())["verified_support_ids_for_scoring_only"]
    official, _ = official_modules()
    rows = []
    for domain in ["Finance", "Technology"]:
        messages = official.load_conversation_messages(str(conversation_path(domain)))
        by_id = {m["msg_node"]: m for m in messages}
        children = {}
        for m in messages:
            if m.get("reply_to"):
                children.setdefault(m["reply_to"], set()).add(m["msg_node"])
        for method in ["bm25", "dense"]:
            for r in map(json.loads, (run / f"retrieval_{method}/{domain}.jsonl").read_text().splitlines()):
                if r["uid"] not in snapshot:
                    continue
                supports = set(snapshot[r["uid"]])
                pool = {h["msg_node"] for h in r["retrieved"]}
                hit_counts, sizes = [], []
                for hop in range(3):
                    hit_counts.append(bool(pool & supports))
                    sizes.append(len(pool))
                    neighbors = set()
                    for mid in pool:
                        parent = by_id[mid].get("reply_to")
                        if parent in by_id:
                            neighbors.add(parent)
                        neighbors.update(children.get(mid, []))
                    pool |= neighbors
                rows.append({"method": method, "uid": r["uid"], "any_verified_hit_by_hops": hit_counts, "candidate_counts_by_hops": sizes})
    summary = {}
    for method in ["bm25", "dense"]:
        selected = [r for r in rows if r["method"] == method]
        summary[method] = {
            "questions": len(selected),
            "any_verified_support_hits_by_hops_0_1_2": [sum(r["any_verified_hit_by_hops"][h] for r in selected) for h in range(3)],
            "mean_candidate_counts_by_hops_0_1_2": [sum(r["candidate_counts_by_hops"][h] for r in selected)/len(selected) for h in range(3)],
            "max_candidate_counts_by_hops_0_1_2": [max(r["candidate_counts_by_hops"][h] for r in selected) for h in range(3)],
        }
    write_json(run / "analysis/reply_candidate_probe.json", {
        "created_at": now(), "methods": summary, "records": rows,
        "limitations": ["Same purposeful support subset as field probe, not an unbiased retrieval recall sample.",
                        "Parents and children are added without final top10 or token-budget selection.",
                        "An extra candidate hit is potential coverage only, not a deployable-method or QA gain."],
    })
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
