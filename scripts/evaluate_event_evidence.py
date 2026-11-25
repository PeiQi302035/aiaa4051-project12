#!/usr/bin/env python3
"""Evaluate separately supplied development evidence annotations after retrieval."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from group_memory.common import conversation_path, official_modules, sha256, write_json
from group_memory.evidence_audit import known_support_coverage
from run_event_memory import CONDITIONS, POOL_ARCHIVE, read_json, read_rows, verify


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", required=True, type=Path)
    parser.add_argument("--labels", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    run = args.run_dir.resolve()
    manifest, contexts = verify(run)
    labels = read_json(args.labels)
    cases = labels["cases"]
    if not cases or len({x["uid"] for x in cases}) != len(cases):
        raise ValueError("Evidence annotations must have unique, nonempty question IDs")
    if labels.get("reviewer_type") not in {"AI", "human"}:
        raise ValueError("Declare the actual evidence reviewer type")
    traces = {(r["uid"], r["condition"]): r for r in map(json.loads, (run / "selection_traces.jsonl").read_text().splitlines())}
    domains = {case["uid"].split("/")[0] for case in cases}
    official, _ = official_modules()
    messages = {domain: {m["msg_node"] for m in official.load_conversation_messages(str(conversation_path(domain)))} for domain in domains}
    original_pools = {domain: read_rows(POOL_ARCHIVE / f"{domain}.jsonl") for domain in domains}
    results = []
    for case in cases:
        uid = case["uid"]
        if uid not in manifest["question_uids"]:
            raise ValueError("Annotation is outside this development run")
        domain = uid.split("/")[0]
        annotated_ids = {identifier for group in case["support_groups"] for identifier in group}
        if not annotated_ids <= messages[domain]:
            raise ValueError(f"Unknown source message in annotation: {uid}")
        item = {"uid": uid, "conditions": {}}
        for mode in CONDITIONS:
            pool = original_pools[domain][uid]["candidate_pool"] if mode == "dense_inline" else traces[uid, mode]["candidate_trace"]["pool"]
            item["conditions"][mode] = {
                "candidate": known_support_coverage(case["support_groups"], [x["msg_node"] for x in pool]),
                "context": known_support_coverage(case["support_groups"], [x["msg_node"] for x in contexts[mode][uid]["retrieved"]])}
        results.append(item)
    output = {"reviewer_type": labels["reviewer_type"], "labels_sha256": sha256(args.labels),
              "sampling": labels.get("sampling", "unspecified"), "annotated_questions": len(cases),
              "limitation": "Coverage of listed supporting IDs only. Non-exhaustive, purposive labels do not estimate population recall or prove absence of other support.",
              "cases": results}
    write_json(args.output or run / "evidence_metrics.json", output)
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
