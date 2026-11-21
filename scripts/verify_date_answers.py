#!/usr/bin/env python3
"""Read a frozen E5 comparison and export a calendar-only answer audit."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from group_memory.common import ROOT, sha256, write_json
from group_memory.date_verification import (
    BOOTSTRAP_DRAWS, BOOTSTRAP_SEED, paired_counts, paired_interval, parse_single_date,
    reference_eligibility,
)

from run_final_eval299 import chat_request, request_hash
from run_qa import make_agent_prompt

FINAL = ROOT / "results/final_eval299_20261119_210500"
REVIEW = ROOT / "reports/defense_20261120/reliability"
VERIFIER = ROOT / "reports/submission_20261120/verify_saved_results.py"
REPORT = ROOT / "reports/submission_20261120/COURSE_REPORT_FINAL.md"
CONDITIONS = ("dense", "dense_inline")
KNOWN_DISPUTES = {"同动作的日期冲突", "参考日期缺直接动作支持", "跨午夜与责任人不同", "提议时刻误当正式 SLA"}


def read_json(path):
    return json.loads(path.read_text())


def read_index(path):
    rows, lines = {}, {}
    with path.open() as stream:
        for number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            row = json.loads(line)
            uid = row["uid"]
            if uid in rows:
                raise ValueError(f"Duplicate UID {uid} in {path}")
            rows[uid] = row
            lines[uid] = number
    return rows, lines


def file_ref(path, line):
    return {"path": os.path.relpath(path, ROOT), "line": line}


def load_records(run):
    manifest = read_json(run / "run_manifest.json")
    references = read_json(run / "reference_answers.json")
    qa = {mode: read_index(run / f"qa_{mode}.jsonl") for mode in CONDITIONS}
    contexts = {mode: read_index(run / f"retrieval_{mode}.jsonl") for mode in CONDITIONS}
    required = set(references)
    if len(required) != manifest["question_count"] or any(rows.keys() != required for rows, _ in
                                                         (*qa.values(), *contexts.values())):
        raise ValueError(f"Different question sets across the frozen files in {run}")
    names = ("reference_answers.json", "retrieval_dense.jsonl", "retrieval_dense_inline.jsonl",
             "annotation_trace.json", "baseline_config.json", "agent_system.txt")
    for name in names:
        if sha256(run / name) != manifest["prepared_sha256"][name]:
            raise ValueError(f"Frozen input hash changed: {name}")
    locked_outputs = manifest.get("output_sha256", {})
    if run.resolve() == FINAL:
        locked_outputs = read_json(REVIEW / "paired_stats.json")["qa_hashes"]
    for mode in CONDITIONS:
        name = f"qa_{mode}.jsonl"
        if sha256(run / name) != locked_outputs[name]:
            raise ValueError(f"Frozen output hash changed: {name}")
    return references, qa, contexts, manifest["temperature"]


def check_contexts(run, uid, contexts, qa, insertions):
    raw, annotated = (contexts[key][0][uid] for key in CONDITIONS)
    raw_meta, annotated_meta = ({k: v for k, v in row.items() if k != "retrieved"}
                               for row in (raw, annotated))
    # The new domain writes identical outer records. The old archive does too.
    if raw_meta != annotated_meta or {"answer", "gold_answer", "reference_answer"} & raw.keys():
        raise ValueError(f"Context metadata changed or contained a reference: {uid}")
    raw_passages, annotated_passages = raw["retrieved"], annotated["retrieved"]
    ids = [item["msg_node"] for item in raw_passages]
    if len(ids) != 10 or len(set(ids)) != 10 or any(qa[key][0][uid]["retrieved_ids"] != ids for key in CONDITIONS):
        raise ValueError(f"Archived QA does not use the same ordered Top 10: {uid}")
    for item, changed in zip(raw_passages, annotated_passages, strict=True):
        if {k: v for k, v in item.items() if k != "formatted_passage"} != {
            k: v for k, v in changed.items() if k != "formatted_passage"
        }:
            raise ValueError(f"Annotation changed retrieval membership or order: {uid}")
        text = item["formatted_passage"]
        marks = insertions.pop((uid, item["msg_node"]), ())
        for mark in sorted(marks, key=lambda x: x["original_insert_offset"], reverse=True):
            offset = mark["original_insert_offset"]
            if not 0 <= offset <= len(item["formatted_passage"]) or mark["inserted_text"] != f" ({mark['date']})":
                raise ValueError(f"Annotation trace has an invalid insertion: {uid}")
            text = text[:offset] + mark["inserted_text"] + text[offset:]
        if text != changed["formatted_passage"]:
            raise ValueError(f"Original passage was not preserved: {run.name}/{uid}")


def analyze(run, review_dir=None):
    refs, qa, contexts, temperature = load_records(run)
    config = read_json(run / "baseline_config.json")["qa"]
    system = (run / "agent_system.txt").read_text().strip()
    audit, audit_lines = read_index(review_dir / "ai_pair_review.jsonl") if review_dir else ({}, {})
    reviews = {mode: {} for mode in CONDITIONS}
    if review_dir:
        with (review_dir / "ai_answer_review.jsonl").open() as stream:
            for review in map(json.loads, stream):
                mode, uid = review["condition"], review["uid"]
                if uid in reviews[mode]:
                    raise ValueError(f"Duplicate AI answer review: {mode}/{uid}")
                reviews[mode][uid] = review
        if any(group.keys() != audit.keys() for group in reviews.values()):
            raise ValueError("AI pair and answer review scopes differ.")
    older, _ = read_index(run / "evidence_notes.jsonl") if (run / "evidence_notes.jsonl").exists() else ({}, {})
    trace = [row for row in read_json(run / "annotation_trace.json") if row["condition"] == "dense_inline"]
    insertions = {(row["uid"], row["msg_node"]): row["annotations"] for row in trace}
    if len(insertions) != len(trace):
        raise ValueError("Duplicate annotation trace entry")
    if not audit.keys() <= refs.keys() or not {row["uid"] for row in trace} <= refs.keys():
        raise ValueError("Review or annotation trace includes an unknown question")
    rows = []
    for uid, reference in sorted(refs.items()):
        raw = qa["dense"][0][uid]
        annotation = qa["dense_inline"][0][uid]
        question = raw["question"]
        for mode, row in zip(CONDITIONS, (raw, annotation), strict=True):
            context = contexts[mode][0][uid]
            if row["condition"] != mode or type(row["correct"]) is not bool or row["gold_answer"] != reference:
                raise ValueError(f"Incompatible saved prediction at {mode}/{uid}")
            request = chat_request(config, temperature, "agent", system, make_agent_prompt(context), uid)
            if request_hash(request, config["model_revision"]) != row["agent_key"]:
                raise ValueError(f"The saved answer request fingerprint does not match the context: {mode}/{uid}")
            for field in ("question", "domain", "question_type"):
                if raw[field] != row[field] or row[field] != context[field]:
                    raise ValueError(f"Paired prediction metadata differs: {uid}/{field}")
        check_contexts(run, uid, contexts, qa, insertions)
        ai = audit.get(uid)
        if ai and ai["reference"] != reference:
            raise ValueError(f"Archived AI review uses a different reference: {uid}")
        if ai:
            for mode in CONDITIONS:
                review, answer = reviews[mode][uid], qa[mode][0][uid]
                if (review["case"] != ai["case"] or review["answer"] != answer["judge_input_answer"]
                        or review["original_correct"] != answer["correct"]):
                    raise ValueError(f"Archived AI review uses a different saved answer or grade: {mode}/{uid}")
        dispute = None
        if ai and (ai["reference_status"] != "clear" or ai["AI_pair"] == "unresolved"):
            dispute = f"Codex AI evidence review {ai['case']}: {ai['reference_status']}"
        elif older.get(uid, {}).get("category") in KNOWN_DISPUTES:
            dispute = older[uid]["category"]
        date, eligibility = reference_eligibility(question, reference, dispute)
        result = {
            "uid": uid, "question": question, "question_type": raw["question_type"], "reference": reference,
            "reference_date": date, "eligibility": eligibility, "known_dispute": dispute,
            "human_review": "not_performed_in_this_audit",
            "ai_review": None if ai is None else {
                "case": ai["case"], "reviewer": ai["reviewer"], "reference_status": ai["reference_status"],
                "pair": ai["AI_pair"], "raw": ai["AI_raw"], "annotation": ai["AI_annotation"],
                "evidence": ai["evidence"],
                "source": file_ref(review_dir / "ai_pair_review.jsonl", audit_lines[uid]),
            },
        }
        if ai:
            result["ai_review"]["answer_notes"] = {
                label: reviews[mode][uid]["answer_review"]
                for label, mode in zip(("raw", "annotation"), CONDITIONS, strict=True)
            }
        for label, mode in zip(("raw", "annotation"), CONDITIONS, strict=True):
            item = qa[mode][0][uid]
            answer = item["judge_input_answer"]
            parsed, reason = parse_single_date(answer)
            calendar_correct = (parsed == date) if eligibility == "eligible" and parsed is not None else None
            result[label] = {
                "answer": answer, "parsed_value": parsed, "parse_reason": reason,
                "calendar_correct": calendar_correct, "original_judge": item["correct"],
                "judge_disagreement": calendar_correct is not None and calendar_correct != item["correct"],
                "qa_source": file_ref(run / f"qa_{mode}.jsonl", qa[mode][1][uid]),
                "context_source": file_ref(run / f"retrieval_{mode}.jsonl", contexts[mode][1][uid]),
            }
        rows.append(result)
    if insertions:
        raise ValueError(f"Unused annotation traces: {len(insertions)}")
    return rows, trace


def summarize(rows, trace):
    grades = [(row["raw"]["original_judge"], row["annotation"]["original_judge"]) for row in rows]
    eligible = [row for row in rows if row["eligibility"] == "eligible"]
    scored = {side: [row[side] for row in eligible if row[side]["calendar_correct"] is not None]
              for side in ("raw", "annotation")}
    both = [(row["raw"]["calendar_correct"], row["annotation"]["calendar_correct"])
            for row in eligible if all(row[side]["calendar_correct"] is not None for side in scored)]
    flip_rows = [row for row in rows if row["raw"]["original_judge"] != row["annotation"]["original_judge"]]
    flip_coverage = Counter()
    for row in flip_rows:
        if row["eligibility"] != "eligible":
            flip_coverage["reference_or_question_outside_rule"] += 1
        elif row["raw"]["calendar_correct"] is None or row["annotation"]["calendar_correct"] is None:
            flip_coverage["one_or_both_answers_unverified"] += 1
        else:
            flip_coverage["both_calendar_values_verified"] += 1
    by_type = {}
    for kind in sorted({row["question_type"] for row in rows}):
        group = [(row["raw"]["original_judge"], row["annotation"]["original_judge"]) for row in rows
                 if row["question_type"] == kind]
        by_type[kind] = paired_counts(group)
        # Keep small strata visible but avoid presenting intervals with little support.
        by_type[kind]["paired_95_ci_pp"] = paired_interval(group) if len(group) >= 10 else None
    return {
        "official_automated_judge": paired_counts(grades), "paired_95_ci_pp": paired_interval(grades),
        "pipeline_integrity": {"verified_question_pairs": len(rows), "messages_per_condition": 10,
                               "ordered_ids": "identical", "original_text": "preserved by trace replay",
                               "verified_answer_request_hashes": len(rows) * 2},
        "bootstrap": {"seed": BOOTSTRAP_SEED, "draws": BOOTSTRAP_DRAWS, "unit": "question"},
        "automated_by_type": by_type,
        "annotation": {"questions_with_insertions": len({row["uid"] for row in trace}),
                       "messages_with_insertions": len(trace),
                       "total_insertions": sum(len(row["annotations"]) for row in trace)},
        "date_eligibility": dict(sorted(Counter(row["eligibility"] for row in rows).items())),
        "eligible": len(eligible),
        "date_scored": {side: {"parsed": len(items), "correct": sum(x["calendar_correct"] for x in items),
                               "judge_disagreements": sum(x["judge_disagreement"] for x in items),
                               "unparsed_reasons": dict(sorted(Counter(row[side]["parse_reason"] for row in eligible
                                                     if row[side]["calendar_correct"] is None).items()))}
                        for side, items in scored.items()},
        "date_paired": paired_counts(both),
        "automated_flip_verification_coverage": dict(sorted(flip_coverage.items())),
        "ai_reviewed_questions": sum(bool(row["ai_review"]) for row in rows),
        "ai_unresolved": [row["ai_review"]["case"] for row in rows
                          if row["ai_review"] and row["ai_review"]["pair"] == "unresolved"],
        "human_review": "not_performed_in_this_audit",
    }


def link(ref, folder, label):
    target = os.path.relpath(ROOT / ref["path"], folder)
    return f"[{label}]({target}#L{ref['line']})"


def write_report(path, rows, summary):
    stats = summary["official_automated_judge"]
    date = summary["date_paired"]
    lo, hi = summary["paired_95_ci_pp"]
    annotation = summary["annotation"]
    text = [
        "# Paired E5 date verification", "",
        f"The frozen automated judge scored **{stats['raw']}/{stats['n']}** for E5 raw and "
        f"**{stats['annotation']}/{stats['n']}** for E5 annotated. The paired difference was "
        f"**{stats['delta_pp']:+.2f} percentage points** (95% CI [{lo:+.2f}, {hi:+.2f}]). "
        f"{stats['annotation_only']} switched to correct and {stats['raw_only']} switched to incorrect.",
        "",
        f"Date annotation inserted {annotation['total_insertions']} dates across "
        f"{annotation['messages_with_insertions']} message occurrences in "
        f"{annotation['questions_with_insertions']}/{stats['n']} questions.", "",
        "| Question type | Raw | Annotated | Difference, pp | Paired 95% CI |",
        "| --- | ---: | ---: | ---: | --- |",
    ]
    for kind, item in summary["automated_by_type"].items():
        interval = item["paired_95_ci_pp"]
        interval_text = f"[{interval[0]:+.2f}, {interval[1]:+.2f}]" if interval else "Descriptive (n < 10)"
        text.append(f"| {kind} | {item['raw']}/{item['n']} | {item['annotation']}/{item['n']} | "
                    f"{item['delta_pp']:+.2f} | {interval_text} |")
    text += [
        "", "## Deterministic calendar-value check", "",
        f"**{summary['eligible']}/{stats['n']}** questions met the shared reference and question rule. "
        "Only a standalone, unambiguous calendar date with a four-digit year is scored. "
        "The check does not judge action selection, conditions, time-of-day or the validity of an unknown reference.",
        "", "| Condition | Parsed / eligible | Calendar matches / parsed | Disagrees with original judge |",
        "| --- | ---: | ---: | ---: |",
    ]
    for label, values in summary["date_scored"].items():
        text.append(f"| {label} | {values['parsed']}/{summary['eligible']} | "
                    f"{values['correct']}/{values['parsed']} | {values['judge_disagreements']} |")
    text += [
        "", f"**Same paired denominator:** {date['n']}/{summary['eligible']} eligible questions parsed in both conditions. "
        f"Raw {date['raw']}/{date['n']}, annotated {date['annotation']}/{date['n']}. "
        f"Calendar gains {date['annotation_only']}, calendar losses {date['raw_only']}. "
        "Excluded or unparsed answers are unverified. The original automated scores remain the reported grades.", "",
        "## Disagreements with the automated judge", "",
    ]
    coverage = summary["automated_flip_verification_coverage"]
    if coverage:
        text += [
            "Among the automated flips, "
            f"{coverage.get('both_calendar_values_verified', 0)} had two verifiable calendar values, "
            f"{coverage.get('one_or_both_answers_unverified', 0)} had at least one unverified answer despite "
            f"an eligible reference, and {coverage.get('reference_or_question_outside_rule', 0)} "
            "were outside the reference/question rule. Existing AI notes are linked in the per-question records.", "",
        ]
    if sum(val["judge_disagreements"] for val in summary["date_scored"].values()) == 0:
        text += ["No deterministic disagreement was found among the answers this rule could score.", ""]
    else:
        text += [
            "| UID | Condition | Reference | Parsed | Calendar / judge | Reason | Source | Prior evidence review |",
            "| --- | --- | --- | --- | --- | --- | --- | --- |",
        ]
    for row in rows:
        for side in ("raw", "annotation"):
            v = row[side]
            if not v["judge_disagreement"]:
                continue
            reason = "Equivalent calendar value" if v["calendar_correct"] else "Different calendar value"
            ai = row["ai_review"]
            source = link(v["qa_source"], path.parent, "answer and judge") + " · " + link(
                v["context_source"], path.parent, "context")
            prior = f"{ai['case']} ({ai[side]}) · " + link(ai["source"], path.parent, "evidence review") if ai else "Not reviewed"
            text.append(f"| {row['uid']} | {side} | {row['reference_date']} | {v['parsed_value']} | "
                        f"{v['calendar_correct']} / {v['original_judge']} | {reason} | {source} | {prior} |")
    unresolved = [row for row in rows if row["ai_review"] and row["ai_review"]["pair"] == "unresolved"]
    if unresolved:
        text += ["", "## Prior AI evidence-review cases still unresolved", "",
                 "| Case | UID | Reference calendar | Raw parsed | Annotated parsed | Why it remains unresolved |",
                 "| --- | --- | --- | --- | --- | --- |"]
        for row in unresolved:
            audit = row["ai_review"]
            case = link(audit["source"], path.parent, audit["case"])
            text.append(f"| {case} | {row['uid']} | {row['reference_date'] or 'None'} | "
                        f"{row['raw']['parsed_value'] or 'None'} | {row['annotation']['parsed_value'] or 'None'} | "
                        f"{row['known_dispute']} |")
        text += ["", "Even where a parsed value equals a disputed reference (for example J066), "
                 "the deterministic check leaves the original dispute unresolved."]
    text += ["", "The file [date_audit.jsonl](date_audit.jsonl) contains the eligibility and parse reasons for every "
             "question, original output pointers and any archived Codex evidence review. No human verdict was "
             "collected in this run.", ""]
    path.write_text("\n".join(text))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, default=FINAL)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    run = args.run_dir.resolve()
    output = args.output_dir.resolve()
    if output == run or (run == FINAL and output.is_relative_to(FINAL)):
        parser.error("Choose a new output directory outside the frozen run (or a subdirectory of a new extension run).")
    if output.exists() and any(output.iterdir()):
        parser.error("The output directory must be new or empty.")
    output.mkdir(parents=True, exist_ok=True)
    rows, trace = analyze(run, REVIEW if run == FINAL else None)
    summary = summarize(rows, trace)
    if run == FINAL:
        original = summary["official_automated_judge"]
        compare = read_json(REVIEW / "paired_stats.json")
        if original != compare["breakdown"]["overall"]["overall"] or summary["paired_95_ci_pp"] != compare["confidence_interval_pp"]:
            raise ValueError("The reconstructed primary comparison differs from the frozen paired statistics.")
        scores = subprocess.check_output([sys.executable, "-B", str(VERIFIER)], text=True)
        saved = read_json(VERIFIER.with_name("verified_counts.json"))
        if json.loads(scores) != saved or re.search(r"84/299.*111/299.*9\.03", REPORT.read_text()) is None:
            raise ValueError("The frozen verifier, archived counts, or report does not match the primary result.")
        (output / "verified_frozen_scores.json").write_text(scores)
    inputs = [run / name for name in ("run_manifest.json", "reference_answers.json", "annotation_trace.json",
                                                      "baseline_config.json", "agent_system.txt")]
    inputs += [run / f"{prefix}_{mode}.jsonl" for prefix in ("qa", "retrieval") for mode in CONDITIONS]
    if run == FINAL:
        inputs += [REVIEW / "ai_pair_review.jsonl", REVIEW / "ai_answer_review.jsonl",
                   REVIEW / "paired_stats.json", run / "evidence_notes.jsonl", REPORT]
    inputs += [ROOT / "src/group_memory/date_verification.py", Path(__file__).resolve()]
    summary["inputs_sha256"] = {os.path.relpath(p, ROOT): sha256(p) for p in inputs}
    write_json(output / "summary.json", summary)
    with (output / "date_audit.jsonl").open("w") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    write_report(output / "REPORT.md", rows, summary)
    print(json.dumps({k: summary[k] for k in ("official_automated_judge", "paired_95_ci_pp", "eligible",
                                              "date_scored", "date_paired")}, indent=2))


if __name__ == "__main__":
    main()
