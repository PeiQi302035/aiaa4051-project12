#!/usr/bin/env python3
"""Validate the paired development run and produce reproducible comparison tables."""
import argparse
import csv
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from group_memory.common import ROOT, now, official_modules, sha256, write_json


def wilson(hits, n):
    z = 1.959963984540054
    p = hits / n
    den = 1 + z*z/n
    mid = (p + z*z/(2*n)) / den
    half = z*math.sqrt(p*(1-p)/n + z*z/(4*n*n))/den
    return [mid-half, mid+half]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, default=ROOT / "results/dev128_20261116")
    args = parser.parse_args()
    run = args.run_dir
    manifest = json.loads((run / "run_manifest.json").read_text())
    assert manifest["status"] == "complete", "Run still incomplete"
    for name, digest in manifest["input_sha256"].items():
        assert sha256(run / name) == digest, f"Frozen input changed: {name}"
    expected = set(json.loads((run / "split_ids.json").read_text())["splits"]["dev"])
    official, _ = official_modules()
    methods, maps = {}, {}
    for method in ["bm25", "dense"]:
        rows = [json.loads(l) for p in sorted((run / f"qa_{method}").glob("*.jsonl")) for l in p.read_text().splitlines() if l]
        assert len(rows) == len(expected) == 128 and {r["uid"] for r in rows} == expected
        maps[method] = {r["uid"]: r for r in rows}
        summary = json.loads((run / f"qa_{method}/summary.json").read_text())
        assert summary["total"] == 128 and summary["correct"] == sum(r["correct"] for r in rows)
        domains, categories = defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0])
        for r in rows:
            assert len(r["retrieved"]) == len({h["msg_node"] for h in r["retrieved"]}) == 10
            if not r.get("error_type"):
                assert official.parse_judgment(r["judge_answer"]) == r["correct"]
            for table, key in [(domains, r["domain"]), (categories, r["question_type"])]:
                table[key][0] += int(r["correct"])
                table[key][1] += 1
        retrieval = json.loads((run / f"{method}_retrieval_resources.json").read_text())
        qa = json.loads((run / f"{method}_qa_resources.json").read_text())
        methods[method] = {
            "correct": summary["correct"], "total": 128, "accuracy": summary["accuracy"],
            "wilson_95_interval_descriptive": wilson(summary["correct"], 128),
            "by_domain": dict(domains), "by_question_type": dict(categories),
            "by_domain_and_type": summary["categories"],
            "api_failures": summary["api_failures"], "judge_unclear": summary["judge_unclear"],
            "agent_truncated": summary["agent_truncated"], "judge_truncated": summary["judge_truncated"],
            "retrieval_wall_seconds": retrieval["wall_seconds"], "qa_judge_wall_seconds": qa["wall_seconds"],
            "end_to_end_seconds": retrieval["wall_seconds"] + qa["wall_seconds"],
            "mlx_peak_bytes": summary["peak_server_mlx_allocated_bytes"],
            "retrieval_kernel_max_rss_bytes": retrieval["kernel_max_child_rss_bytes"],
            "qa_client_sampled_max_rss_bytes": qa["sampled_peak_process_tree_rss_bytes"],
            "input_tokens": summary["input_tokens"], "output_tokens": summary["output_tokens"],
            "api_calls_completed": sum("agent_cost" in r for r in rows) + sum("judge_cost" in r for r in rows),
        }
    paired = Counter()
    comparisons, errors = [], []
    for uid in sorted(expected):
        a, b = maps["bm25"][uid], maps["dense"][uid]
        for key in ["question", "asking_user_id", "gold_answer", "question_type", "domain"]:
            assert a[key] == b[key]
        for role in ["agent_cost", "judge_cost"]:
            if role in a and role in b:
                assert a[role]["seed"] == b[role]["seed"]
        outcome = "both_correct" if a["correct"] and b["correct"] else "bm25_only" if a["correct"] else "dense_only" if b["correct"] else "both_wrong"
        paired[outcome] += 1
        ids_a, ids_b = {h["msg_node"] for h in a["retrieved"]}, {h["msg_node"] for h in b["retrieved"]}
        comparisons.append({
            **{k: a[k] for k in ["uid", "domain", "question_type", "question", "asking_user_id", "gold_answer"]},
            "bm25_correct": a["correct"], "dense_correct": b["correct"], "paired_outcome": outcome,
            "bm25_answer": a["agent_answer"], "dense_answer": b["agent_answer"],
            "top10_overlap_count": len(ids_a & ids_b),
        })
        for method, r in [("bm25", a), ("dense", b)]:
            if r["correct"]:
                continue
            refusal = bool(re.search(r"cannot.{0,40}answer|can't.{0,40}answer|not.{0,35}(?:provided|available|answered|enough|mentioned|specified|supported|stated)|no (?:information|evidence|specific)|unable to", r["agent_answer"], re.I))
            if r.get("error_type"):
                label = "api_failure"
            elif r.get("agent_cost", {}).get("finish_reason") == "length":
                label = "answer_truncated"
            elif r["question_type"] == "abstention":
                label = "unanswerable_question_judged_wrong"
            elif refusal:
                label = "apparent_false_abstention"
            elif re.fullmatch(r"\d{4}-\d{2}-\d{2}", r["gold_answer"].strip()):
                label = "date_answer_mismatch"
            else:
                label = "other_answer_mismatch"
            errors.append({
                "method": method, "uid": uid, "question_type": r["question_type"], "surface_label": label,
                "label_status": "automatic_observable_output_pattern_NOT_verified_root_cause",
                "question": r["question"], "gold_answer": r["gold_answer"], "agent_answer": r["agent_answer"],
                "judge_reasoning": r.get("judge_reasoning", ""),
            })
    n = paired["bm25_only"] + paired["dense_only"]
    p_exact = min(1.0, 2*sum(math.comb(n, i) for i in range(min(paired["bm25_only"], paired["dense_only"])+1))/2**n) if n else 1.0
    report = {
        "created_at": now(), "split": "dev", "question_count": 128, "methods": methods,
        "paired_outcomes": dict(paired), "mcnemar_exact_two_sided_p_descriptive": p_exact,
        "mean_top10_overlap_count": sum(r["top10_overlap_count"] for r in comparisons)/128,
        "surface_error_counts": {m: dict(Counter(r["surface_label"] for r in errors if r["method"] == m)) for m in methods},
        "limitations": ["Development only; correlated synthetic questions and a single model run.",
                        "Same quantized Qwen3-4B supplies answers and automated verdicts; no adjudicated accuracy claim.",
                        "Output-pattern categories are not causal failure labels; consult reviewed audit evidence.",
                        "MLX allocator memory and OS RSS overlap on unified memory and must not be summed."],
    }
    out = run / "analysis"
    out.mkdir(exist_ok=True)
    write_json(out / "baseline_summary.json", report)
    with (out / "paired_comparison.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(comparisons[0]))
        writer.writeheader()
        writer.writerows(comparisons)
    with (out / "error_patterns.jsonl").open("w") as f:
        for row in errors:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
