#!/usr/bin/env python3
"""Inventory the untouched official release and create proposed development/evaluation IDs."""
import argparse
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from group_memory.common import (
    DOMAINS, QUESTION_TYPES, ROOT, UPSTREAM, conversation_path, now,
    questions_for, sha256, upstream_commit, write_json,
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--dev-fraction", type=float, default=0.3)
    args = parser.parse_args()
    if not 0 < args.dev_fraction < 1:
        parser.error("--dev-fraction must be between zero and one")
    (ROOT / "data/raw").mkdir(parents=True, exist_ok=True)
    for name, target in {
        "conversations": "../../vendor/GroupMemBench/data/final",
        "questions": "../../vendor/GroupMemBench/questions",
    }.items():
        link = ROOT / "data/raw" / name
        if not link.exists() and not link.is_symlink():
            link.symlink_to(target, target_is_directory=True)
    inventory = {"upstream_commit": upstream_commit(), "generated_at": now(), "domains": {}}
    dev_ids, eval_ids = [], []
    for domain in DOMAINS:
        path = conversation_path(domain)
        conversations = json.loads(path.read_text())
        messages = [m for values in conversations.values() for m in values]
        questions = questions_for(domain)
        ids = [q["uid"] for q in questions]
        if len(ids) != len(set(ids)):
            raise ValueError(f"Duplicate question IDs in {domain}")
        message_keys = [(channel, m["msg_node"]) for channel, values in conversations.items() for m in values]
        if len(set(message_keys)) != len(message_keys):
            raise ValueError(f"Duplicate message IDs within channels in {domain}")
        counts = {t: sum(q["question_type"] == t for q in questions) for t in QUESTION_TYPES}
        inventory["domains"][domain] = {
            "channels": len(conversations), "messages": len(messages), "questions": len(questions),
            "question_types": counts,
        }
        if domain in ("Finance", "Technology"):
            for question_type in QUESTION_TYPES:
                group = sorted(q["uid"] for q in questions if q["question_type"] == question_type)
                random.Random(f"{args.seed}:{domain}:{question_type}").shuffle(group)
                count = max(1, min(len(group) - 1, round(len(group) * args.dev_fraction)))
                dev_ids.extend(group[:count])
                eval_ids.extend(group[count:])
    if set(dev_ids) & set(eval_ids):
        raise ValueError("Development/evaluation overlap")
    source_paths = sorted((UPSTREAM / "data/final").glob("*/*.json"))
    source_paths += sorted((UPSTREAM / "questions").glob("*/*.jsonl"))
    inventory["source_files"] = [
        {"path": str(p.relative_to(ROOT)), "bytes": p.stat().st_size, "sha256": sha256(p)}
        for p in source_paths
    ]
    write_json(ROOT / "data/manifest.json", inventory)
    manifest = {
        "status": "proposed_course_split_not_official",
        "upstream_commit": upstream_commit(), "seed": args.seed, "dev_fraction": args.dev_fraction,
        "stratification": ["domain", "question_type"],
        "procedure": "Sort composite IDs; shuffle each stratum with Random(f'{seed}:{domain}:{type}'); round n*fraction with bounds [1,n-1].",
        "domains": ["Finance", "Technology"],
        "counts": {"dev": len(dev_ids), "eval": len(eval_ids)},
        "splits": {"dev": sorted(dev_ids), "eval": sorted(eval_ids)},
    }
    write_json(ROOT / "data/splits/split_ids.json", manifest)
    write_json(ROOT / "vendor/provenance.json", {
        "url": "https://github.com/UCSB-NLP-Chang/GroupMemBench.git",
        "commit": upstream_commit(), "recorded_at": now(),
        "code_license": "MIT", "data_license": "CC BY 4.0 (per upstream README)",
    })
    print(json.dumps({"inventory": inventory["domains"], "proposed_splits": manifest["counts"]}, indent=2))


if __name__ == "__main__":
    main()
