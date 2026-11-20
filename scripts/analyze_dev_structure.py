#!/usr/bin/env python3
"""Describe visible metadata alignment; these signals alone are not causal error labels."""
import argparse
import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from group_memory.common import ROOT, conversation_path, now, official_modules, write_json


def normalize(value):
    return " ".join(re.findall(r"\w+", value.casefold()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, default=ROOT / "results/dev128_20261116")
    args = parser.parse_args()
    run = args.run_dir
    official, _ = official_modules()
    rows = []
    for domain in ["Finance", "Technology"]:
        messages = official.load_conversation_messages(str(conversation_path(domain)))
        by_id = {m["msg_node"]: m for m in messages}
        phases = {m.get("phase_name", "") for m in messages} - {""}
        roles = {m.get("role", "").split("/")[0] for m in messages} - {""}
        for method in ["bm25", "dense"]:
            for r in map(json.loads, (run / f"retrieval_{method}/{domain}.jsonl").read_text().splitlines()):
                question = normalize(r["question"])
                matches = sorted([p for p in phases if normalize(p) in question], key=lambda p: (-len(p), p))
                target = matches[0] if matches else None
                target_roles = [role for role in sorted(roles) if normalize(role) in question]
                hits = [by_id[h["msg_node"]] for h in r["retrieved"]]
                ids = {m["msg_node"] for m in hits}
                edges = [m for m in hits if m.get("reply_to")]
                row = {
                    "method": method, "uid": r["uid"], "question_type": r["question_type"],
                    "explicit_longest_phase": target or "", "explicit_roles": "|".join(target_roles),
                    "matching_phase_hits": sum(m.get("phase_name") == target for m in hits) if target else None,
                    "matching_role_hits": sum(m.get("role", "").split("/")[0] in target_roles for m in hits) if target_roles else None,
                    "retrieved_channels": len({m["_channel"] for m in hits}),
                    "retrieved_phases": len({m.get("phase_name") for m in hits}),
                    "reply_messages": len(edges),
                    "reply_parent_also_retrieved": sum(m["reply_to"] in ids for m in edges),
                    "query_contains_date_format": "yyyy-mm-dd" in r["question"].lower(),
                    "retrieved_messages_containing_date_format": sum("yyyy-mm-dd" in m["content"].lower() for m in hits),
                }
                rows.append(row)
    summaries = {}
    for method in ["bm25", "dense"]:
        selected = [r for r in rows if r["method"] == method]
        phase = [r for r in selected if r["explicit_longest_phase"]]
        role = [r for r in selected if r["explicit_roles"]]
        date = [r for r in selected if r["query_contains_date_format"]]
        summaries[method] = {
            "questions": len(selected), "questions_with_explicit_phase": len(phase),
            "explicit_phase_questions_with_zero_matching_hits": sum(r["matching_phase_hits"] == 0 for r in phase),
            "mean_matching_phase_hits_out_of_10": sum(r["matching_phase_hits"] for r in phase)/len(phase),
            "questions_with_explicit_role": len(role),
            "explicit_role_questions_with_zero_matching_hits": sum(r["matching_role_hits"] == 0 for r in role),
            "retrieved_reply_messages": sum(r["reply_messages"] for r in selected),
            "reply_parents_also_retrieved": sum(r["reply_parent_also_retrieved"] for r in selected),
            "questions_with_date_format_in_query": len(date),
            "mean_format_literal_hits_for_date_queries": sum(r["retrieved_messages_containing_date_format"] for r in date)/len(date),
            "mean_distinct_channels": sum(r["retrieved_channels"] for r in selected)/len(selected),
        }
    out = run / "analysis"
    with (out / "retrieval_structure.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    write_json(out / "retrieval_structure_summary.json", {
        "created_at": now(), "methods": summaries,
        "notes": ["Longest explicit phase name is a diagnostic scope cue, not official gold evidence.",
                  "An absent phase or parent does not by itself prove a failure.",
                  "Counts are over question-message occurrences, not unique messages.",
                  "No reference answers or synthesis decision/noise labels are used in these signals."],
    })
    print(json.dumps(summaries, indent=2))


if __name__ == "__main__":
    main()
