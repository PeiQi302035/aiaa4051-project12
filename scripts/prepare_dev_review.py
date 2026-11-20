#!/usr/bin/env python3
"""Recount frozen dev outputs and export blinded human-review assignments."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import random
import secrets
import shlex
import sys

from group_memory.common import ROOT, UPSTREAM, now, official_modules, sha256, upstream_commit, write_json
from run_qa import make_agent_prompt
from run_soft_qa import OUTPUT_FIELDS, pair_key, request_seed
from summarize_soft_results import records, write_csv

BASE = ROOT / "results/dev128_20261116"
SOFT = ROOT / "results/soft_rerank_20261118"
METHODS = ("bm25", "dense", "fusion", "full", "no_person", "no_group", "no_scope")
REVIEWERS = ("A", "B", "C")


def recount():
    split_path = ROOT / "data/splits/split_ids.json"
    split = json.loads(split_path.read_text())["splits"]
    dev = set(split["dev"])
    assert len(dev) == 128 and len(set(split["eval"])) == 299 and not dev.intersection(split["eval"])
    assert all(sha256(p / "split_ids.json") == sha256(split_path) for p in (BASE, SOFT))
    assert sha256(BASE / "baseline_config.json") == sha256(SOFT / "baseline_config.json")
    protocol = json.loads((BASE / "baseline_config.json").read_text())["qa"]
    official, _ = official_modules()
    agent = (UPSTREAM / "prompts/hipporag_agent_system.txt").read_text().strip()
    judge = (UPSTREAM / "prompts/hipporag_judge_system.txt").read_text().strip()
    maps = {method: records((BASE if method in METHODS[:2] else SOFT) / f"qa_{method}") for method in METHODS}
    saved_summary = json.loads((SOFT / "analysis/summary.json").read_text())
    summary = {}
    for method, rows in maps.items():
        assert set(rows) == dev
        folder = BASE if method in METHODS[:2] else SOFT
        by_type, by_domain = defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0])
        counts = Counter()
        costs = []
        retrieval = records(folder / f"retrieval_{method}")
        assert set(retrieval) == dev
        for uid, r in rows.items():
            assert (r["question"], r["gold_answer"]) == (maps["dense"][uid]["question"], maps["dense"][uid]["gold_answer"])
            assert make_agent_prompt(r) == make_agent_prompt(retrieval[uid])
            assert len(r["retrieved"]) == len({h["msg_node"] for h in r["retrieved"]}) == 10
            bad = "error_type" in r
            counts["api_errors"] += bad
            assert not bad, uid
            verdict = official.parse_judgment(r["judge_answer"])
            assert (verdict is True) == r["correct"]
            counts["judge_unclear"] += verdict is None
            counts["correct"] += r["correct"]
            for group, key in ((by_type, "question_type"), (by_domain, "domain")):
                tally = group[r[key]]
                tally[0] += r["correct"]
                tally[1] += 1
            for role in ("agent", "judge"):
                cost = r[f"{role}_cost"]
                assert cost["seed"] == request_seed(protocol["seed"], uid, role)
                costs.append(cost)
                counts[f"{role}_truncated"] += cost["finish_reason"] == "length"
            if method in METHODS[2:]:
                origin = r["cache_info"]["source"]
                key = pair_key(r, r["gold_answer"], protocol, agent, judge)
                assert key == r["cache_info"]["key"]
                assert origin["uid"] == uid
                source = maps[origin["method"]][uid]
                for field in OUTPUT_FIELDS:
                    assert r[field] == source[field], (method, uid, field)
                assert key == pair_key(source, source["gold_answer"], protocol, agent, judge)
                counts["replayed_pairs"] += r["cache_info"]["reused"]
                counts["new_answer_truncations_at_source"] += (
                    not r["cache_info"]["reused"] and r["agent_cost"]["finish_reason"] == "length"
                )
        ret = json.loads((folder / f"{method}_retrieval_resources.json").read_text())
        qa = json.loads((folder / f"{method}_qa_resources.json").read_text())
        assert ret["return_code"] == qa["return_code"] == 0
        summary[method] = {
            **dict(counts), "total": len(rows), "accuracy": counts["correct"] / len(rows),
            "by_type": dict(by_type), "by_domain": dict(by_domain),
            "original_calls": 2 * len(rows) if method in METHODS[:2] else 0,
            "new_calls_in_v1": 2 * (len(rows) - counts["replayed_pairs"]) if method in METHODS[2:] else 0,
            "retrieval_wall_seconds": ret["wall_seconds"], "retrieval_peak_rss_bytes": ret["kernel_max_child_rss_bytes"],
            "qa_wall_seconds": qa["wall_seconds"],
            "request_seconds_including_sources": sum(c["seconds"] for c in costs),
            "mlx_peak_bytes_including_sources": max(c["server"]["mlx_peak_allocated_bytes"] for c in costs),
            "input_tokens": sum(c["input_tokens"] for c in costs), "output_tokens": sum(c["output_tokens"] for c in costs),
        }
        for key in ("correct", "accuracy", "by_type", "by_domain"):
            assert summary[method][key] == saved_summary["methods"][method][key]
        assert counts["replayed_pairs"] == saved_summary["methods"][method]["reused_pairs"]
        assert summary[method]["new_calls_in_v1"] == saved_summary["methods"][method]["actual_new_api_calls"]
    contrasts = {}
    for left, right in [("bm25", "dense"), *(("full", m) for m in METHODS if m != "full")]:
        pairs = Counter()
        for uid in sorted(dev):
            a, b = maps[left][uid], maps[right][uid]
            labels = {(True, True): "both_correct", (False, False): "both_wrong",
                      (True, False): "left_only", (False, True): "right_only"}
            pairs[labels[a["correct"], b["correct"]]] += 1
            pairs["ordered_context_changed"] += make_agent_prompt(a) != make_agent_prompt(b)
        contrasts[f"{left}_vs_{right}"] = dict(pairs)
        if left == "full":
            expected = saved_summary["full_vs"][right]
            for new, old in (("left_only", "full_only"), ("right_only", "other_only"),
                             ("ordered_context_changed", "ordered_contexts_changed")):
                assert pairs[new] == expected.get(old, 0)
    errors = {(m, uid) for m in METHODS[:2] for uid, r in maps[m].items() if not r["correct"]}
    with (BASE / "analysis/error_ledger.csv").open(newline="") as stream:
        ledger = list(csv.DictReader(stream))
    assert len(ledger) == len(errors) and {(r["method"], r["uid"]) for r in ledger} == errors
    assert len(errors) == 171 and len({uid for _, uid in errors}) == 99
    return maps, errors, summary, contrasts


def allocate_audit(maps, rng):
    """Sample 15 correct records per baseline, reserving one per nonempty type."""
    allocations = []
    chosen = []
    for method in METHODS[:2]:
        strata = defaultdict(list)
        for uid, r in sorted(maps[method].items()):
            if r["correct"]:
                strata[r["question_type"]].append(uid)
        sizes = {name: 1 for name in strata}
        for _ in range(15 - len(strata)):
            name = max((n for n in strata if sizes[n] < len(strata[n])),
                       key=lambda n: (len(strata[n]) / (sizes[n] + 1), n))
            sizes[name] += 1
        for name, uids in sorted(strata.items()):
            sample = rng.sample(uids, sizes[name])
            allocations.append({"method": method, "question_type": name, "eligible": len(uids),
                                "sampled": len(sample), "sample_uid": sample})
            chosen.extend((method, uid) for uid in sample)
    return chosen, allocations


def write_jsonl(path, rows):
    with path.open("w") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")


def export(run, maps, errors, seed):
    rng = random.Random(seed)
    uids = sorted({uid for _, uid in errors})
    rng.shuffle(uids)
    primary = {uid: REVIEWERS[i % len(REVIEWERS)] for i, uid in enumerate(uids)}
    calibration = sorted(uid for uid, r in maps["full"].items() if r["correct"] != maps["fusion"][uid]["correct"])
    assert len(calibration) == 8
    dual = {}
    for i, reviewer in enumerate(REVIEWERS):
        eligible = sorted(uid for uid, owner in primary.items() if owner == reviewer and uid not in calibration)
        for uid in rng.sample(eligible, 8):
            dual[uid] = (reviewer, REVIEWERS[(i + 1) % 3], REVIEWERS[(i + 2) % 3])
    assert not set(calibration).intersection(dual)
    audit, strata = allocate_audit(maps, rng)
    assert len(audit) == 30
    assignments = defaultdict(set)
    for uid, reviewer in primary.items():
        for method in METHODS[:2]:
            assignments[reviewer, method, uid].add("baseline_primary")
            if uid in dual:
                assignments[dual[uid][1], method, uid].add("baseline_second")
    for uid in calibration:
        for reviewer in REVIEWERS:
            for method in ("full", "fusion"):
                assignments[reviewer, method, uid].add("calibration")
    for i, (method, uid) in enumerate(audit):
        assignments[primary.get(uid, REVIEWERS[i % 3]), method, uid].add("correct_audit")

    base_prior = {
        (method, case["uid"])
        for case in json.loads((BASE / "analysis/reviewed_cases.json").read_text())["cases"]
        for method in case["methods"]
    }
    base_prior.update((r["method"], r["uid"]) for r in json.loads((BASE / "analysis/judge_audit20.json").read_text())["records"])
    soft_prior = set()
    for case in json.loads((SOFT / "analysis/assistant_delta_audit.json").read_text())["cases"]:
        soft_prior.add(("full", case["uid"]))
        soft_prior.add((case["comparison"].removeprefix("full_vs_"), case["uid"]))
    private = run / "coordinator_private"
    private.mkdir()
    mapping = []
    index = {}
    for reviewer, method, uid in assignments:
        index.setdefault((method, uid), "R-" + secrets.token_hex(10))
        r = maps[method][uid]
        mapping.append({"reviewer_id": reviewer, "response_id": index[method, uid], "uid": uid,
                        "method": method, "automatic_correct": r["correct"], "judge_answer": r["judge_answer"],
                        "judge_reasoning": r["judge_reasoning"], "queues": sorted(assignments[reviewer, method, uid]),
                        "prior_ai_review_exists": (method, uid) in (base_prior | soft_prior)})
    assert len(set(index.values())) == len(index)
    assert Counter(primary.values()) == Counter(dict.fromkeys(REVIEWERS, 33))
    write_json(private / "mapping.json", mapping)
    write_json(private / "assignments.json", {
        "primary_uid": primary, "dual_uid": {uid: dict(zip(("primary", "second", "adjudicator"), roles)) for uid, roles in dual.items()},
        "calibration_uids": calibration, "correct_audit_strata": strata, "correct_audit_seed": seed,
        "sample_frame": "Only original auto-correct BM25 and E5 records, stratified by method and question type.",
        "empty_strata": [{"method": m, "question_type": name} for m in METHODS[:2]
                         for name in sorted({r["question_type"] for r in maps[m].values()})
                         if not any(s["method"] == m and s["question_type"] == name for s in strata)],
    })
    sizes = {}
    for reviewer in REVIEWERS:
        folder = run / f"reviewer_{reviewer}"
        folder.mkdir()
        entries = [m for m in mapping if m["reviewer_id"] == reviewer]
        # Randomize each question independently. Put any counterpart in the second pass.
        buckets = defaultdict(list)
        for item in entries:
            phase = "calibration" if "calibration" in item["queues"] else "independent"
            buckets[phase, item["uid"]].append(item)
        passes = defaultdict(list)
        for (phase, _), items in buckets.items():
            rng.shuffle(items)
            for k, item in enumerate(items, 1):
                passes[phase, k].append(item)
        labels = []
        evidence = defaultdict(list)
        for (phase, k), items in sorted(passes.items()):
            rng.shuffle(items)
            answers = []
            for item in items:
                r = maps[item["method"]][item["uid"]]
                public = {"reviewer_id": reviewer, "response_id": item["response_id"], "uid": r["uid"],
                          "domain": r["domain"], "question_type": r["question_type"], "review_phase": phase,
                          "review_round": k}
                answers.append({**public, "question": r["question"], "reference_answer": r["gold_answer"],
                                "answer": r["agent_answer"]})
                labels.append({**public, **dict.fromkeys(
                    ("prior_exposure", "human_correctness", "adjudicated_correctness", "support_ids", "supporting_quotes",
                     "evidence_sufficiency", "candidate_ranks", "delivered_ranks", "root_cause", "mechanism_tags",
                     "judge_dispute", "reference_issue", "reason"), "")})
                evidence[phase].append({**public, "delivered": [
                    {key: h[key] for key in ("rank", "msg_node", "formatted_passage")} for h in r["retrieved"]],
                    "candidate_ranks_outside_top10_available": False})
            write_jsonl(folder / f"{phase}_answers_round_{k}.jsonl", answers)
        for phase, rows in evidence.items():
            write_jsonl(folder / f"{phase}_evidence_after_answer_review.jsonl", rows)
        write_csv(folder / "labels.csv", labels)
        published = [row for path in folder.glob("*_answers_round_*.jsonl")
                     for row in map(json.loads, path.read_text().splitlines())]
        assert {row["response_id"] for row in published} == {row["response_id"] for row in labels}
        assert all(len({item["uid"] for item in items}) == len(items) for items in passes.values())
        assert not any({"method", "automatic_correct", "judge_reasoning", "queues"}.intersection(row)
                       for row in published + [item for rows in evidence.values() for item in rows])
        sizes[reviewer] = {"primary_uids": 33, "second_review_uids": 8, "response_assignments": len(labels)}
    return {"baseline_error_uids": len(uids), "baseline_error_records": len(errors), "calibration_uids": len(calibration),
            "double_review_uids": len(dual), "correct_audit_records": len(audit), "reviewers": sizes,
            "human_labels_submitted": 0, "seed": seed}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--seed", default=42, type=int)
    args = parser.parse_args()
    run = args.run_dir.resolve()
    run.mkdir(parents=True)
    maps, errors, summary, contrasts = recount()
    stats = export(run, maps, errors, args.seed)
    write_json(run / "recount.json", {"methods": summary, "contrasts": contrasts, "review_design": stats})
    rows = []
    for method, result in summary.items():
        for group, tallies in (("overall", {"all": [result["correct"], result["total"]]}),
                               ("domain", result["by_domain"]), ("type", result["by_type"])):
            for label, (correct, total) in tallies.items():
                rows.append({"method": method, "group": group, "label": label, "correct": correct, "total": total,
                             "accuracy": correct / total})
    write_csv(run / "accuracy.csv", rows)
    inputs = [ROOT / "data/splits/split_ids.json", BASE / "baseline_config.json", SOFT / "baseline_config.json",
              BASE / "analysis/error_ledger.csv", SOFT / "analysis/summary.json", Path(__file__).resolve()]
    for method in METHODS:
        folder = BASE if method in METHODS[:2] else SOFT
        inputs.extend(sorted((folder / f"qa_{method}").glob("*.jsonl")))
        inputs.extend(sorted((folder / f"retrieval_{method}").glob("*.jsonl")))
        inputs.extend(folder / f"{method}_{stage}_resources.json" for stage in ("retrieval", "qa"))
    write_json(run / "manifest.json", {"completed_at": now(), "command": shlex.join([sys.executable, *sys.argv]),
                                       "upstream_commit": upstream_commit(), "split": "dev", "new_chat_calls": 0,
                                       "final_eval_questions_run": 0,
                                       "inputs_sha256": {str(p.relative_to(ROOT)): sha256(p) for p in inputs}})
    (run / "status.md").write_text("已独立复算逐题预测和资源记录，已导出匿名审查包。等待 A/B/C 交回标签。\n")
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
