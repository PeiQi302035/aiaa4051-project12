#!/usr/bin/env python3
"""Summarize completed A/B outputs and export blind reviews."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import random
import sqlite3

from run_dev_date_binding import check_ids, read_json, read_rows, verify_hashes, write_rows
from group_memory.common import ROOT, sha256, write_json


def paired(uids, a, b):
    counts = Counter((a[uid]["correct"], b[uid]["correct"]) for uid in uids)
    both, a_only, b_only = counts[True, True], counts[True, False], counts[False, True]
    return {"total": len(uids), "A": both + a_only, "B": both + b_only,
            "both_correct": both, "both_wrong": counts[False, False],
            "A_only": a_only, "B_only": b_only, "net": b_only - a_only}


def costs(rows):
    metrics = {}
    for role in ("agent", "judge"):
        inputs = [r[role]["cost"] for r in rows]
        metrics[role] = {
            "logical_input_tokens": sum(c["input_tokens"] for c in inputs),
            "logical_output_tokens": sum(c["output_tokens"] for c in inputs),
            "logical_seconds": sum(c["seconds"] for c in inputs),
            "truncated": sum(c["finish_reason"] == "length" for c in inputs),
            "historical_replay": sum(r[f"{role}_origin"] not in {"A", "B"} for r in rows),
            "raw_unavailable": sum(r[role]["raw_output"] is None for r in rows),
        }
    return {**metrics, "judge_unclear": sum(r["judge_parse_unclear"] for r in rows)}


def blank_csv(path, fields, rows):
    if path.exists():
        return  # Preserve labels when re-exporting the deterministic packet.
    with path.open("w", newline="") as output:
        writer = csv.DictWriter(output, fields)
        writer.writeheader()
        writer.writerows(rows)


def export_blind(run, records, a, b, cases):
    root = run / "human_review"
    private = root / "coordinator_private"
    private.mkdir(parents=True, exist_ok=True)
    randomizer = random.Random(657194)
    changed = {uid for uid in cases if a[uid]["correct"] != b[uid]["correct"]
               or a[uid]["judge_input_answer"] != b[uid]["judge_input_answer"]}
    controls = randomizer.sample(sorted(set(cases) - changed), min(6, len(cases) - len(changed)))
    uids = sorted(cases)
    randomizer.shuffle(uids)
    packets = [[], []]
    mapping = []
    for uid in uids:
        options = [a[uid], b[uid]]
        randomizer.shuffle(options)
        for sequence, row in enumerate(options, 1):
            response_id = f"{randomizer.getrandbits(80):020x}"
            packets[sequence - 1].append({"uid": uid, "response_id": response_id,
                                          "answer": row["agent"]["answer"]})
            mapping.append({"uid": uid, "response_id": response_id, "round": sequence,
                            "condition": row["condition"], "original_automatic_correct": row["correct"],
                            "stratum": cases[uid]["stratum"], "protected": cases[uid]["protected"],
                            "priority_for_gate": uid in changed or uid in controls or cases[uid]["protected"]})
    for packet in packets:
        randomizer.shuffle(packet)
    fields = ("reviewer", "uid", "response_id", "prior_exposure", "target_event", "target_date_type",
              "applicable_version", "support_ids", "evidence_sufficiency", "event_correct", "date_type_correct",
              "date_value_correct", "refusal_appropriate", "human_correctness", "meets_reference",
              "reference_issue", "reason")
    for who in ("reviewer_1", "reviewer_2"):
        target = root / "reviewers" / who
        target.mkdir(parents=True, exist_ok=True)
        write_rows(target / "01_evidence.jsonl",
                   ({"uid": uid, "question": records[uid]["question"],
                     "asking_user_id": records[uid]["asking_user_id"],
                     "top10": [{"rank": hit["rank"], "msg_node": hit["msg_node"],
                                "passage": hit["formatted_passage"]} for hit in records[uid]["retrieved"]]}
                    for uid in uids))
        for i, packet in enumerate(packets, 1):
            write_rows(target / f"0{i+1}_answers_round_{i}.jsonl", packet)
        write_rows(target / "04_reference_after_review.jsonl",
                   ({"uid": uid, "reference_answer": records[uid]["gold_answer"]} for uid in uids))
        blank_csv(target / "labels.csv", fields,
                  ({"reviewer": who, "uid": row["uid"], "response_id": row["response_id"]}
                   for packet in packets for row in packet))
    write_json(private / "decode.json", mapping)
    blank_csv(private / "adjudication.csv",
              ("uid", "response_id", "reviewer_1_label", "reviewer_2_label", "adjudicated_correctness",
               "evidence_sufficiency", "reason", "judge_dispute"),
              ({"uid": row["uid"], "response_id": row["response_id"]} for row in mapping))
    (root / "REVIEW_INSTRUCTIONS.md").write_text(
        "# 匿名审查说明\n\n"
        "两位审查者分别接收自己的 reviewer 目录与本说明。分开提交，再由第三位裁决。"
        "协调者保存解盲映射，不发给审查者。\n\n"
        "1. 先读 01_evidence.jsonl，记录目标动作、日期类型（发帖／请求、截止、发生、生效或不适用）、"
        "适用版本、支持消息 ID 和充分性（sufficient / partial / missing / uncertain）。\n"
        "2. 按两轮文件分别读匿名答案。在 labels.csv 记录动作、日期类型、日期值和拒答是否合理，"
        "给出 correct / incorrect / ambiguous 及依据。不适用填 n/a。prior_exposure 填 yes / no / unsure。\n"
        "3. 完成独立证据判断后再打开 04_reference_after_review.jsonl，单列是否满足参考、参考是否存在冲突。\n"
        "4. 两份标签都提交后，协调者按 response_id 合并，第三位裁决分歧，"
        "保留原始两份标签。解盲后核对裁判过严、过宽或同义分歧。\n\n"
        "扩展门槛要求证据充分且可裁决的时间／更新题净修复至少 3 道，保护样本、拒答和非时间对照中"
        "经确认的新增错误合计至多 1 道（每个 UID 只计一次）。待审、未裁决和歧义需单列。\n")
    return {"questions": len(cases), "rows_per_reviewer": len(mapping), "independent_reviewers": 2,
            "answer_or_verdict_changed": len(changed), "same_answer_control_sample": len(controls),
            "human_adjudications_at_export": 0}


def summarize(run):
    manifest = read_json(run / "run_manifest.json")
    assert manifest["status"] == "complete"
    sources = dict(manifest["source_sha256"])
    archived_runner = run / "run_dev_date_binding.frozen.py"
    if archived_runner.is_file():
        assert sha256(archived_runner) == sources.pop("scripts/run_dev_date_binding.py")
    verify_hashes(ROOT, sources)
    verify_hashes(run, manifest["prepared_sha256"])
    cases = {row["uid"]: row for row in manifest["cases"]}
    check_ids(list(cases))
    records = read_rows(run / "shared_inputs.jsonl")
    a, b = (read_rows(run / f"qa_{c}.jsonl") for c in ("A", "B"))
    assert set(a) == set(b) == set(records) == set(cases)
    for uid, case in cases.items():
        assert a[uid]["retrieved_ids"] == b[uid]["retrieved_ids"]
        assert a[uid]["context_sha256"] == b[uid]["context_sha256"] == case["context_sha256"]
        assert a[uid]["agent_key"] == case["a_request_key"] and b[uid]["agent_key"] == case["b_request_key"]
    strata = dict.fromkeys(case["stratum"] for case in cases.values())
    domains = sorted({row["domain"] for row in records.values()})
    with sqlite3.connect(run / "qa.sqlite3") as db:
        executions = list(db.execute("SELECT role,result FROM responses WHERE origin_condition IN ('A','B')"))
    new = [json.loads(result)["cost"] for _, result in executions]
    actual = {"calls_by_role": dict(Counter(role for role, _ in executions)), "calls": len(new),
              "logical_replays": len(cases) * 4 - len(new),
              "input_tokens": sum(c["input_tokens"] for c in new), "output_tokens": sum(c["output_tokens"] for c in new)}
    for field in ("mlx_peak_allocated_bytes", "sampled_peak_process_rss_bytes"):
        actual[field] = max((c["server"].get(field, 0) for c in new), default=0)
    protected = [uid for uid, case in cases.items() if case["protected"]]
    protection_union = [uid for uid, case in cases.items()
                        if case["protected"] or case["stratum"] in {"abstention", "non_time"}]
    combined_time = [uid for uid, case in cases.items() if case["stratum"] in {"temporal", "knowledge_update"}]
    write_rows(run / "paired_results.jsonl", (
        {"uid": uid, "stratum": cases[uid]["stratum"], "protected": cases[uid]["protected"],
         "context_sha256": cases[uid]["context_sha256"],
         "A": {"answer": a[uid]["agent"]["answer"], "normalized_answer": a[uid]["judge_input_answer"],
               "correct": a[uid]["correct"], "judge_reasoning": a[uid]["judge"]["reasoning"]},
         "B": {"answer": b[uid]["agent"]["answer"], "normalized_answer": b[uid]["judge_input_answer"],
               "correct": b[uid]["correct"], "judge_reasoning": b[uid]["judge"]["reasoning"]}}
        for uid in cases))
    review = export_blind(run, records, a, b, cases) if manifest["stage"] == "pilot" else None
    result = {"stage": manifest["stage"], "questions": len(cases), "held_out_questions_run": 0,
              "overall": paired(list(cases), a, b),
              "by_stratum": {k: paired([u for u in cases if cases[u]["stratum"] == k], a, b) for k in strata},
              "by_domain": {k: paired([u for u in cases if records[u]["domain"] == k], a, b) for k in domains},
              "automatic_gate_diagnostics": {"time_and_update": paired(combined_time, a, b),
                                             "protection_union": paired(protection_union, a, b),
                                             "preselected_protected": paired(protected, a, b)},
              "A_only_ids": [u for u in cases if a[u]["correct"] and not b[u]["correct"]],
              "B_only_ids": [u for u in cases if b[u]["correct"] and not a[u]["correct"]],
              "logical_by_condition": {"A": costs(list(a.values())), "B": costs(list(b.values()))},
              "actual": actual, "human_review": review, "resources": read_json(run / "resources.json"),
              "gate": "awaiting_human_adjudication" if review else "smoke_only"}
    write_json(run / "comparison.json", result)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    summarize(parser.parse_args().run_dir.resolve())
