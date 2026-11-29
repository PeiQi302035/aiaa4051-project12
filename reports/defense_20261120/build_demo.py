"""Embed all demo inputs so index.html works directly through file://."""
from pathlib import Path
import json
import re
from prepare import FINAL, ROOT, HERE, AUDIT, load_jsonl, load_pairs

DEV = ROOT / "results/dev128_conditional_backfill_20261120_153145"
DATE_AUDIT = ROOT / "results/date_verification_20261121"
HEALTHCARE = ROOT / "results/healthcare_date_validation_20261121"
EVENT_REPLAY = ROOT / "results/event_memory_closeout_20261125/reconciliation_20261126"
DEMO = ROOT / "defense/demo/index.html"
DATE_UID = "Finance/temporal/temporal_8"
DISPUTED_DATE_UID = "Technology/term_ambiguity/term_ambiguity_2"
DATE_MESSAGE = "Msg_17526"
CASE_CONFIG = [
    ("Finance/multi_hop/multi_hop_1", "Evidence recovered", "Primary set", "Retrieval recovered the deadline for Reporting to validate against the same standard.",
     ("Msg_13857","Msg_25711","Msg_13355"), ("Msg_3651","Msg_25711"),
     ("Msg_3651","Reporting can validate fit against the same standard before July 18")),
    ("Technology/multi_hop/multi_hop_13", "Evidence displaced", "Primary set", "The swap removed the only explicit ordering instruction. C described conflict handling but omitted the order.",
     ("Msg_1926","Msg_2324"), ("Msg_4094","Msg_2324"),
     ("Msg_1926","After that, reordered replay")),
    ("Finance/multi_hop/multi_hop_17", "Evidence overlooked", "Used in backfill development", "The feedback schema entered the context, yet the model selected the pilot-flow suggestion.",
     ("Msg_9071","Msg_485"), ("Msg_19653","Msg_9071"),
     ("Msg_19653","harden the feedback schema in the spec thread first")),
]


def message(row, id):
    entry = next(m for m in row["retrieved"] if m["msg_node"]==id)
    meta, passage = entry["formatted_passage"].split("\n",1)
    timestamp = re.search(r"timestamp=([^ /\]]+)",meta).group(1)
    return dict(id=id, rank=entry["rank"], original_rank=entry.get("original_e5_rank",entry["rank"]),
                meta=meta, text=passage, timestamp=timestamp)


def event_replay():
    archive = json.loads((EVENT_REPLAY / "comparison.json").read_text())
    scores = archive["by_condition"]
    modes = ("dense_inline", "event_pool", "event_version")
    names = ("E5 + dates", "Expanded pool + content fusion", "Same pool + version cues")
    example = next(row for row in archive["affected_scores"]
                   if row["uid"] == "Technology/knowledge_update/knowledge_update_5"
                   and row["condition"] == "event_version")
    contrast = "event_pool__event_version"
    assert archive["original_paired_results"][contrast]["delta_pp"] == 0
    return {
        "n": archive["questions"],
        "scores": [{"name": name, "original": scores[mode]["original"]["overall"],
                    "replay": scores[mode]["replay"]["overall"]} for mode, name in zip(modes, names, strict=True)],
        "answer_request_pairs": archive["answer_request_pairs"],
        "changed_answers": sum(row["changed_agent_answer_rows"] for row in scores.values()),
        "changed_grades": len(archive["affected_scores"]),
        "identical_judge_requests": sum(row["identical_judge_request_rows"] for row in scores.values()),
        "changed_grades_for_identical_judge_requests": sum(
            row["same_judge_request_changed_grade_rows"] for row in scores.values()),
        "version_vs_pool_ci": archive["replay_paired_results"][contrast]["descriptive_paired_95_pp"],
        "example": {key: example[key] for key in ("uid", "original", "replay", "reference")},
        "source": str((EVENT_REPLAY / "RECONCILIATION.md").relative_to(ROOT)),
    }


def build():
    a,b,raw,inline = load_pairs()[DATE_UID]
    before, after = message(raw,DATE_MESSAGE),message(inline,DATE_MESSAGE)
    trace = json.loads((FINAL/"annotation_trace.json").read_text())
    mark = next(x["annotations"][0] for x in trace if x["uid"]==DATE_UID and
                x["msg_node"]==DATE_MESSAGE and x["condition"]=="dense_inline")
    assert (before["timestamp"],mark["expression"],mark["date"]) == (mark["timestamp"],"by Tuesday","2025-07-29")
    assert before["rank"] == after["rank"] and a["agent_answer"] == "2025-07-27" and b["agent_answer"] == "2025-07-29"
    saved_date = dict(uid=DATE_UID, question=a["question"], raw=before, annotated=after, annotation=mark,
                      answer_raw=a["agent_answer"], answer_annotated=b["agent_answer"],
                      sources=[str((FINAL/f).relative_to(ROOT)) for f in (
                          "retrieval_dense.jsonl","retrieval_dense_inline.jsonl","qa_dense.jsonl","qa_dense_inline.jsonl","annotation_trace.json")])
    paired = load_jsonl(DEV/"paired_per_question.jsonl")
    decisions = load_jsonl(DEV/"decisions.jsonl")
    ctx = {k:load_jsonl(DEV/f"context_{k}.jsonl") for k in ("A","C")}
    cases = []
    for uid,title,group,explanation,ids_a,ids_c,focal in CASE_CONFIG:
        row = paired[uid]
        assert row["context_changed"]
        cut = decisions[uid]
        assert cut["slot"]==row["slot"] and cut["removed_id"]==row["removed_id"] and cut["inserted_id"]==row["inserted_id"]
        data = dict(uid=uid,title=title,group=group,explanation=explanation,question=row["question"],
                    reference=row["reference_answer"], slot=cut["slot"], drop=cut["removed_id"], add=cut["inserted_id"],
                    drop_rank=cut["removed_rank"],add_rank=cut["inserted_rank"], quote=focal[1])
        for key, ids in [("A",ids_a),("C",ids_c)]:
            data[key]=dict(answer=row[key]["answer"],auto=row[key]["correct"],ai=row["AI_review"][f"{key}_verdict"],
                           evidence=[message(ctx[key][uid],id) for id in ids])
        assert any(focal[1] in m["text"] for k in ("A","C") for m in data[k]["evidence"] if m["id"]==focal[0])
        assert message(ctx["A"][uid],data["drop"])["original_rank"]==data["drop_rank"]
        assert message(ctx["C"][uid],data["add"])["original_rank"]==data["add_rank"]
        cases.append(data)
    previous_counts = json.loads((HERE.parent/"submission_20261120/verified_counts.json").read_text())
    development = previous_counts["dev_main_full_exposed"][0]
    assert development["A_correct"]==34 and development["C_correct"]==35 and development["n"]==88
    stats = json.loads((AUDIT/"paired_stats.json").read_text())
    review = json.loads((AUDIT/"review_summary.json").read_text())
    review["answer_flags"] = {
        "too_strict": review["answer_flags"]["原裁判过严"],
        "too_lenient": review["answer_flags"]["原裁判过宽"],
    }
    date_stats = json.loads((DATE_AUDIT / "summary.json").read_text())
    date_rows = load_jsonl(DATE_AUDIT / "date_audit.jsonl")
    case_fields = ("uid", "reference_date", "eligibility", "raw", "annotation")
    verification = {
        "official_n": date_stats["official_automated_judge"]["n"],
        "eligible": date_stats["eligible"], "paired": date_stats["date_paired"],
        "normal": {field: date_rows[DATE_UID][field] for field in case_fields},
        "disputed": {field: date_rows[DISPUTED_DATE_UID][field] for field in case_fields},
        "disputed_evidence": date_rows[DISPUTED_DATE_UID]["ai_review"]["evidence"],
        "source": str((DATE_AUDIT / "REPORT.md").relative_to(ROOT)),
    }
    cross_path = HEALTHCARE / "date_verification/summary.json"
    cross = json.loads(cross_path.read_text()) if cross_path.is_file() else None
    if cross:
        manifest = json.loads((HEALTHCARE / "run_manifest.json").read_text())
        assert manifest["status"] == "complete"
        assert cross["official_automated_judge"]["n"] == manifest["question_count"]
        cross["source"] = str(cross_path.with_name("REPORT.md").relative_to(ROOT))
    payload = dict(date=saved_date,cases=cases,stats=stats,review=review,development=development,
                   verification=verification, healthcare=cross, event_replay=event_replay(),
                   dev_source=str(DEV.relative_to(ROOT)), paired_source=str(FINAL.relative_to(ROOT)),
                   review_source=str((AUDIT/"CONCLUSION.md").relative_to(ROOT)))
    # Escape HTML syntax inside script data. No remote resources or fetch are needed.
    blob = json.dumps(payload,ensure_ascii=False,separators=(",",":")).replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
    template = (HERE/"demo_source.html").read_text()
    assert template.count("{{FROZEN_DATA}}")==1
    DEMO.write_text(template.replace("{{FROZEN_DATA}}",blob))


if __name__ == "__main__":
    build()
