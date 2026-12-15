"""Recompute saved-answer calendar checks without model calls or upstream data.

Usage from submission/: python check_calendar.py .. [--check]
--check compares the full result with CALENDAR_VERIFICATION.json.
This reuses the archived parser and dispute flags; it is not human adjudication.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

SEED = 299211
DRAWS = 50_000
AUDITS = {
    "formal": "results/date_verification_20261121/date_audit.jsonl",
    "healthcare": "results/healthcare_date_validation_20261121/date_verification/date_audit.jsonl",
}


def paired_stats(rows):
    """Unparseable answers are no explicit match, never inferred dates."""
    cells = Counter(
        (row["raw"]["parsed_value"] == row["reference_date"],
         row["annotation"]["parsed_value"] == row["reference_date"])
        for row in rows
    )
    n = len(rows)
    if not n or any(row["reference_date"] is None for row in rows):
        raise ValueError("The comparison needs nonempty, single-date references")
    gains, losses = cells[False, True], cells[True, False]
    # For paired binary outcomes, multinomial resampling of score differences
    # is equivalent in distribution to sampling question IDs with replacement.
    draws = np.random.default_rng(SEED).multinomial(
        n, [losses / n, gains / n, (n - gains - losses) / n], size=DRAWS
    )
    interval = np.quantile((draws[:, 1] - draws[:, 0]) * 100 / n, [.025, .975])
    return {
        "n": n,
        "raw": cells[True, True] + losses,
        "annotation": cells[True, True] + gains,
        "both_correct": cells[True, True],
        "gains": gains, "losses": losses,
        "both_wrong": cells[False, False],
        "delta_pp": (gains - losses) * 100 / n,
        "paired_95_ci_pp": interval.tolist(),
        "uids": sorted(row["uid"] for row in rows),
    }


def build(root):
    root = Path(root).resolve()
    sys.path.insert(0, str(root / "src"))
    from group_memory.date_verification import parse_single_date, reference_eligibility

    hashes = {}
    files = {}

    def read_lines(relative):
        source = (root / relative).resolve()
        if not source.is_relative_to(root):
            raise ValueError("A source path escaped the project")
        if relative not in files:
            content = source.read_bytes()
            hashes[relative] = hashlib.sha256(content).hexdigest()
            files[relative] = [
                json.loads(line) if line.strip() else None
                for line in content.decode("utf-8").splitlines()
            ]
        return files[relative]

    def require(condition, message):
        if not condition:
            raise ValueError(message)

    result = {
        "scope": "Post-hoc explicit single-date matches; saved answers only; no model or human review",
        "primary_rule": "Archived eligibility == eligible; unparseable answers count as no explicit match",
        "joint_rule": "Primary subset restricted to both answers parseable; answer-dependent diagnostic",
        "sensitivity_rule": "Any parseable reference with no archived dispute; includes compound questions",
        "bootstrap": {
            "unit": "question", "seed_reset_per_subset": SEED, "draws": DRAWS,
            "method": "paired percentile via multinomial [-1, +1, 0], NumPy default_rng (PCG64)",
            "limits": "Conditional on saved outputs, parser and dispute flags; no model reruns; shared conversations may induce dependence",
        },
        "datasets": {},
    }
    for name, relative in AUDITS.items():
        rows = [r for r in read_lines(relative) if r is not None]
        require(len({r["uid"] for r in rows}) == len(rows), f"{name}: duplicate UID")
        for row in rows:
            uid = row["uid"]
            date, eligibility = reference_eligibility(
                row["question"], row["reference"], row["known_dispute"]
            )
            require((date, eligibility) == (row["reference_date"], row["eligibility"]),
                    f"{uid}: archived reference classification differs")
            paired_sources = []
            for side in ("raw", "annotation"):
                item = row[side]
                parsed, reason = parse_single_date(item["answer"])
                require((parsed, reason) == (item["parsed_value"], item["parse_reason"]),
                        f"{uid}/{side}: parser result differs")
                expected_correct = parsed == date if eligibility == "eligible" and parsed is not None else None
                require(item["calendar_correct"] is expected_correct,
                        f"{uid}/{side}: archived calendar label differs")
                source = item["qa_source"]
                records = read_lines(source["path"])
                require(1 <= source["line"] <= len(records), f"{uid}: invalid source line")
                saved = records[source["line"] - 1]
                require(saved is not None and saved["uid"] == uid, f"{uid}: source UID differs")
                require(saved["judge_input_answer"] == item["answer"]
                        and saved["gold_answer"] == row["reference"]
                        and saved["question"] == row["question"]
                        and saved["correct"] == item["original_judge"],
                        f"{uid}/{side}: source answer, reference or judge differs")
                paired_sources.append(saved)
            require(paired_sources[0]["retrieved_ids"] == paired_sources[1]["retrieved_ids"],
                    f"{uid}: ordered retrieval differs")
        eligible = [r for r in rows if r["eligibility"] == "eligible"]
        joint = [r for r in eligible if all(r[s]["parsed_value"] is not None for s in ("raw", "annotation"))]
        expanded = [r for r in rows if r["reference_date"] is not None and r["known_dispute"] is None]
        primary, conditional, sensitivity = map(paired_stats, (eligible, joint, expanded))
        primary_ids = set(primary["uids"])
        additions = [{
            "uid": r["uid"], "archived_exclusion": r["eligibility"],
            "question": r["question"], "reference_date": r["reference_date"],
            "raw_parsed": r["raw"]["parsed_value"],
            "annotation_parsed": r["annotation"]["parsed_value"],
        } for r in expanded if r["uid"] not in primary_ids]
        result["datasets"][name] = {
            "audit_records": len(rows),
            "eligibility_counts": dict(sorted(Counter(r["eligibility"] for r in rows).items())),
            "primary": primary, "both_answers_parse": conditional,
            "expanded_reference_sensitivity": sensitivity,
            "sensitivity_additions": additions,
            "net_gain_decomposition": {
                "all_eligible": primary["annotation"] - primary["raw"],
                "both_answers_parse": conditional["annotation"] - conditional["raw"],
                "other_parseability_patterns": primary["annotation"] - primary["raw"]
                    - conditional["annotation"] + conditional["raw"],
            },
            "source_answer_pairs_checked": len(rows),
        }
    for relative in ("src/group_memory/date_verification.py", "submission/check_calendar.py"):
        hashes[relative] = hashlib.sha256((root / relative).read_bytes()).hexdigest()
    result["source_sha256"] = dict(sorted(hashes.items()))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = build(args.root)
    if args.check:
        snapshot = args.root / "submission/CALENDAR_VERIFICATION.json"
        expected = json.loads(snapshot.read_text(encoding="utf-8"))
        if result != expected:
            raise SystemExit("Calendar verification differs from the bundled snapshot")
        print("PASS: calendar parsing, eligibility, source answers, ordered retrieval, counts, CIs and hashes")
    else:
        print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

