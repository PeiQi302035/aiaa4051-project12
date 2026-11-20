#!/usr/bin/env python3
"""Check the frozen 2×2 QA inputs and summarize matched scores and resources."""
import argparse
from collections import Counter
from datetime import date, timedelta
from functools import cache
import json
from pathlib import Path

from prepare_date_annotation_qa import read_json, read_rows
from prepare_date_annotation_qa32 import RETRIEVERS
from run_soft_qa import OUTPUT_FIELDS, pair_key, request_seed
from group_memory.common import ROOT, UPSTREAM, now, sha256, write_json
from group_memory.phase_action_dates import WEEKDAYS


def normalized_answer(text):
    return " ".join(text.strip().removeprefix("<").removesuffix(">").split()).casefold()


def ordered_text_with_insertions(passage, annotations):
    text = passage
    for item in reversed(annotations):
        offset = item["original_insert_offset"]
        expression = item["expression"].casefold()
        assert text[:offset].endswith(item["expression"])
        assert "timestamp=" + item["timestamp"] in text.splitlines()[0]
        anchor = date.fromisoformat(item["timestamp"][:10])
        if expression in ("today", "tomorrow"):
            delta = int(expression == "tomorrow")
        else:
            assert expression.split()[0] == "by"
            delta = (WEEKDAYS.index(expression.split()[-1]) - anchor.weekday()) % 7
        expected = (anchor + timedelta(days=delta)).isoformat()
        assert item["date"] == expected and item["inserted_text"] == f" ({expected})"
        text = text[:offset] + item["inserted_text"] + text[offset:]
    return text


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    args = parser.parse_args()
    run = args.run_dir.resolve()
    manifest_path = run / "run_manifest.json"
    manifest = read_json(manifest_path)
    assert all(sha256(ROOT / path) == digest for path, digest in manifest["sources_sha256"].items())
    assert sha256(ROOT / "scripts/prepare_date_annotation_qa32.py") == manifest["prep_script_sha256"]
    pilot = ROOT / manifest["pilot"]
    config = read_json(run / "baseline_config.json")
    assert config == read_json(pilot / "baseline_config.json")
    assert config == read_json(Path(manifest["baseline_reference"]) / "baseline_config.json")
    qa = config["qa"]
    split = read_json(run / "split_ids.json")["splits"]
    assert split == read_json(pilot / "split_ids.json")["splits"]
    uids = set(split["dev"])
    assert len(uids) == 32 and len(split["eval"]) == 299 and not uids.intersection(split["eval"])
    agent = (UPSTREAM / "prompts/hipporag_agent_system.txt").read_text().strip()
    judge = (UPSTREAM / "prompts/hipporag_judge_system.txt").read_text().strip()

    trace_rows = read_json(run / "annotation_trace.json")
    trace = {(r["method"], r["uid"], r["msg_node"]): r for r in trace_rows}
    assert len(trace) == len(trace_rows)
    cache_rows = [json.loads(line) for line in (run / "qa_pair_cache.jsonl").read_text().splitlines()]
    run_cache = {row["key"]:row["value"] for row in cache_rows}
    assert len(run_cache) == len(cache_rows)
    expected_cache_size = manifest["seeded_unique_pairs"] + sum(manifest["expected_new_pairs"].values())
    assert len(run_cache) == expected_cache_size
    seen_cache_keys, used_trace, rows, by_condition = set(), set(), {}, {}

    @cache
    def domain_rows(path):
        return read_rows(path)

    for condition in manifest["condition_order"]:
        retriever = condition.removesuffix("_inline")
        current = rows[condition] = {}
        for domain in config["domains"]:
            fn = f"{domain}.jsonl"
            expected_uids = {uid for uid in uids if uid.startswith(domain + "/")}
            baseline = domain_rows(pilot / f"retrieval_{retriever}" / fn)
            staged = domain_rows(run / f"retrieval_{condition}" / fn)
            outputs = domain_rows(run / f"qa_{condition}" / fn)
            assert set(baseline) == set(staged) == set(outputs) == expected_uids
            for uid, before in baseline.items():
                after = staged[uid]
                row = outputs[uid]
                plan = manifest["planned"][condition][uid]
                assert len(before["retrieved"]) == len(after["retrieved"]) == config["top_k"]
                assert all(row[k] == value for k, value in after.items())
                assert all(after[k] == value for k, value in before.items() if k != "retrieved")
                inserted = 0
                for old, new in zip(before["retrieved"], after["retrieved"], strict=True):
                    assert all(new[k] == value for k, value in old.items() if k != "formatted_passage")
                    tr = (condition, uid, old["msg_node"])
                    notes = []
                    if tr in trace:
                        used_trace.add(tr)
                        assert trace[tr]["rank"] == old["rank"]
                        notes = trace[tr]["annotations"]
                        inserted += len(notes)
                    assert ordered_text_with_insertions(old["formatted_passage"], notes) == new["formatted_passage"]
                assert inserted == plan["annotations"]
                assert "error_type" not in row
                for role in ("agent", "judge"):
                    assert row[f"{role}_cost"]["seed"] == request_seed(qa["seed"], uid, role)
                key = pair_key(row, row["gold_answer"], qa, agent, judge)
                assert key == row["cache_info"]["key"] == plan["key"]
                seen_cache_keys.add(key)
                assert row["cache_info"]["reused"] is not plan["needs_new_pair"]
                origin = row["cache_info"]["source"]
                assert origin["uid"] == uid and origin == run_cache[key]["origin"]
                source_file = ROOT / origin["run"] / f"qa_{origin['method']}" / fn
                source = domain_rows(source_file)[uid]
                assert source["cache_info"]["key"] == key
                assert all(row[k] == source[k] == run_cache[key]["outputs"][k] for k in OUTPUT_FIELDS)
                if not condition.endswith("_inline"):
                    old = domain_rows(pilot / f"qa_{retriever}" / fn)[uid]
                    assert all(row[k] == old[k] for k in OUTPUT_FIELDS)
                current[uid] = row
        assert set(current) == uids
        summary = read_json(run / f"qa_{condition}/summary.json")
        resource = read_json(run / f"{condition}_qa_resources.json")
        assert resource["return_code"] == summary["api_failures"] == 0
        assert summary["total"] == 32 and summary["correct"] == sum(r["correct"] for r in current.values())
        assert summary["new_pairs"] == manifest["expected_new_pairs"][condition]
        assert summary["new_pairs"] + summary["reused_pairs"] == 32
        assert summary["actual_new_api_calls"] == 2 * summary["new_pairs"]
        categories = {}
        for category in sorted({row["question_type"] for row in current.values()}):
            group = [row for row in current.values() if row["question_type"] == category]
            categories[category] = {"total":len(group), "correct":sum(row["correct"] for row in group)}
        by_condition[condition] = {
            **summary, "process_wall_seconds":resource["wall_seconds"],
            "process_peak_rss_bytes":resource["kernel_max_child_rss_bytes"],
            "annotated_questions":sum(p["annotations"] > 0 for p in manifest["planned"][condition].values()),
            "annotations":sum(p["annotations"] for p in manifest["planned"][condition].values()),
            "by_question_type":categories,
        }
    assert used_trace == set(trace) and seen_cache_keys == set(run_cache)

    dense, reply = RETRIEVERS
    comparisons = {
        "annotation_on_e5":(dense, dense + "_inline"),
        "annotation_on_reply_date":(reply, reply + "_inline"),
        "retrieval_on_original":(dense, reply),
        "retrieval_on_annotated":(dense + "_inline", reply + "_inline"),
    }
    contrasts = {}
    for name, (baseline, treatment) in comparisons.items():
        counts = Counter()
        differences = {}
        for uid in sorted(uids):
            before, after = rows[baseline][uid], rows[treatment][uid]
            counts[(before["correct"], after["correct"])] += 1
            answer_changed = normalized_answer(before["agent_answer"]) != normalized_answer(after["agent_answer"])
            if answer_changed or before["correct"] != after["correct"]:
                differences[uid] = {"before_answer":before["agent_answer"], "after_answer":after["agent_answer"],
                                    "before_judgment":before["judge_answer"], "after_judgment":after["judge_answer"],
                                    "raw_score_delta":int(after["correct"])-int(before["correct"]),
                                    "normalized_answer_changed":answer_changed}
        contrasts[name] = {"baseline":baseline, "treatment":treatment, "gained":counts[False, True],
                           "lost":counts[True, False], "both_correct":counts[True, True],
                           "both_incorrect":counts[False, False], "changed_answers_or_verdicts":differences}

    result = {"cohort_size":32, "held_out_questions_run":0, "conditions":by_condition, "contrasts":contrasts,
              "new_api_calls":sum(c["actual_new_api_calls"] for c in by_condition.values()),
              "new_pairs":sum(c["new_pairs"] for c in by_condition.values()),
              "reused_pairs":sum(c["reused_pairs"] for c in by_condition.values())}
    write_json(run / "comparison.json", result)
    manifest.update(status="verified", verified_at=now(), checked_message_instances=1280,
                    checked_inline_annotations=sum(len(r["annotations"]) for r in trace_rows),
                    comparison="comparison.json",
                    new_api_calls=result["new_api_calls"], reused_pairs=result["reused_pairs"])
    write_json(manifest_path, manifest)
    print(json.dumps({name:{"correct":v["correct"], "gained_pairs":v["new_pairs"], "reused_pairs":v["reused_pairs"]}
                      for name, v in by_condition.items()}))


if __name__ == "__main__":
    main()
