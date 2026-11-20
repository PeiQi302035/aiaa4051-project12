#!/usr/bin/env python3
"""Combine frozen retrieval outputs and independent post-run AI evidence labels."""
import argparse
from collections import Counter
import csv
from pathlib import Path
import shlex
import sys

from prepare_date_annotation_qa import read_json
from run_conditional_backfill import rows, write_rows
from group_memory.common import now, sha256, write_json


def main(run):
    frozen = read_json(run / "freeze.json")
    original = read_json(run / "retrieval_run.json")
    labels = read_json(run / "evaluation_labels.json")
    assert sha256(run / "evaluation_labels.json") == frozen["run_inputs_sha256"]["evaluation_labels.json"]
    assert all(sha256(run / name) == digest for name, digest in original["output_sha256"].items())
    decisions = rows(run / "decisions.jsonl")
    contexts = {c: rows(run / f"context_{c}.jsonl") for c in "ABC"}
    with (run / "ai_evidence_review.tsv").open() as file:
        ai = {r[0]: r[1:] for r in csv.reader(file, delimiter="\t")}
    assert set(ai) == {uid for uid, row in decisions.items() if row["triggered"]}
    reasons = {
        "higher_question_match_replaces_weak_or_repeated_tail": "补入匹配更高的句段，替换弱或重复尾位",
        "existing_context_matches_as_well": "候选未明显超过原上下文",
        "no_clear_candidate": "无通过动作、对象、时间或范围约束的候选",
        "no_weak_or_repeated_tail_slot": "无可安全替换的弱尾位",
        "competing_candidate_scopes_or_dates": "候选日期或范围冲突",
    }
    sufficiency_names = {"sufficient": "充分", "partial": "部分", "missing": "不足", "uncertain": "未决"}
    cohorts = {"in_pool": "池内", "out_of_pool": "池外", "control": "控制"}
    metrics = {name: {c: Counter() for c in "ABC"} for name in cohorts}
    triggers = Counter()
    table = []
    for uid, decision in sorted(decisions.items(), key=lambda item: (tuple(cohorts).index(labels[item[0]]["cohort"]), item[0])):
        label = labels[uid]
        cohort = label["cohort"]
        slot = decision["slot"]
        baseline = label["A_sufficiency"]
        sufficiency = dict.fromkeys("ABC", baseline)
        recovered, extra = set(), set()
        if slot:
            after_b, after_c, recovered_text, extras, compare = ai[uid]
            sufficiency.update(B=after_b, C=after_c)
            recovered = {c for c in recovered_text.split(",") if c != "-"}
            extra = {mid for mid in extras.split(",") if mid != "-"}
            assert recovered <= {"B", "C"}
            triggers[cohort] += 1
        else:
            compare = "上下文相同，沿用上轮 AI 对实际 Top 10 的证据判断。"
        supports = set(label["supports"]) | extra
        hits = {c: sorted(set(ids) & supports) for c, ids in decision["contexts"].items()}
        for c in "ABC":
            metrics[cohort][c].update(
                n=1, verified_hit_gained=bool(set(hits[c]) - set(hits["A"])),
                verified_hit_lost=bool(set(hits["A"]) - set(hits[c])),
                has_verified_hit=bool(hits[c]), necessary_recovered=c in recovered,
                sufficient=sufficiency[c] == "sufficient",
                newly_sufficient=baseline != "sufficient" and sufficiency[c] == "sufficient",
                deteriorated=baseline == "sufficient" and sufficiency[c] in {"partial", "missing"},
                unresolved=sufficiency[c] == "uncertain",
            )
            assert [r["msg_node"] for r in contexts[c][uid]["retrieved"]] == decision["contexts"][c]
        assert all(c not in recovered or sufficiency[c] != "uncertain" for c in recovered)
        table.append({
            "uid": uid, "cohort": cohort, "triggered": bool(slot), "slot": slot,
            "removed": decision["removed_id"], "removed_e5_rank": slot,
            "B_added": decision["B_added_id"], "B_e5_rank": decision["B_added_e5_rank"],
            "C_added": decision["C_added_id"], "C_e5_rank": decision["C_added_e5_rank"],
            "rule_reason": reasons[decision["feature_trace"]["reason"]],
            "sufficiency": sufficiency, "known_support_hits": hits,
            "verified_supports_lost": {c: sorted(set(hits["A"]) - set(hits[c])) for c in "BC"},
            "verified_supports_added": {c: sorted(set(hits[c]) - set(hits["A"])) for c in "BC"},
            "necessary_recovered": sorted(recovered), "ai_note": compare,
        })

    b = metrics["in_pool"]["B"]["necessary_recovered"]
    c = metrics["in_pool"]["C"]["necessary_recovered"]
    regress = metrics["control"]["C"]["deteriorated"]
    gate = frozen["gate"]
    passed = (c >= gate["C_in_pool_recovered_min"] and c-b >= gate["C_minus_B_in_pool_recovered_min"]
              and regress <= gate["C_control_sufficient_to_insufficient_max"])
    result = {"evaluated_at": now(), "reviewer": "AI", "gate_met": passed,
              "triggered_by_cohort": triggers, "cohort_metrics": metrics,
              "in_pool_C_minus_B_necessary_recovered": c-b,
              "preselected_QA_controls": frozen["qa_control_uids"],
              "C_success": sorted(row["uid"] for row in table if "C" in row["necessary_recovered"]),
              "triggered_control": sorted(row["uid"] for row in table if row["cohort"] == "control" and row["triggered"]),
              "command": shlex.join([sys.executable, *sys.argv]),
              "review_sha256": sha256(run / "ai_evidence_review.tsv")}
    write_json(run / "offline_summary.json", result)
    write_rows(run / "paired_retrieval_review.jsonl", table)
    def md(fields):
        return "| " + " | ".join(str(x).replace("|", "／") for x in fields) + " |\n"

    headings = ["样本", "UID", "触发与理由", "移出", "B 补入", "C 补入",
                "支持命中 A／B／C", "证据充分性 A／B／C", "补回必要证据", "AI 证据比较"]
    report = ("# 逐题补进、挤出与证据充分性\n\n"
              "括号是原 E5 名次。B 和 C 使用同一题、同一尾位。命中为已核实支持，"
              "充分性由 AI 阅读实际上下文后评估。程序只有在离线选样和事后评分时查看支持标签。\n\n")
    report += md(headings) + md(["---"] * len(headings))
    for row in table:
        def moved(name, rank):
            return f"{row[name]}（#{row[rank]}）" if row[name] else "—"
        report += md([
            cohorts[row["cohort"]], row["uid"], ("是，" if row["triggered"] else "否，") + row["rule_reason"],
            moved("removed", "removed_e5_rank"), moved("B_added", "B_e5_rank"), moved("C_added", "C_e5_rank"),
            " ／ ".join(", ".join(row["known_support_hits"][c]) or "—" for c in "ABC"),
            " ／ ".join(sufficiency_names[row["sufficiency"][c]] for c in "ABC"),
            ", ".join(row["necessary_recovered"]) or "—", row["ai_note"],
        ])
    (run / "paired_retrieval_review.md").write_text(report)
    print("gate_met", passed, "C/B recoveries", c, b, "C control regressions", regress)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    main(parser.parse_args().run_dir.resolve())
