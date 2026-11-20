#!/usr/bin/env python3
"""Freeze the diagnostic cohort, then run response-free paired E5 retrieval."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import random
import shlex
import sys
import time

from group_memory.common import ROOT, conversation_path, now, official_modules, sha256, write_json
from group_memory.conditional_backfill import Message, choose
from group_memory.soft_rerank import SoftReranker
from prepare_date_annotation_qa import annotate_passage, read_json
from run_qa import make_agent_prompt


RESULTS = ROOT / "results"
AUDIT = RESULTS / "dev_date_binding_ai_audit_20261120_145849"
PILOT = RESULTS / "dev_date_binding_20261120_140848" / "pilot"
RANKS = RESULTS / "reply_pilot_20261119_153758" / "retrieval_dense"
CFG = ROOT / "configs/conditional_backfill_v1.json"
SPLIT = ROOT / "data/splits/split_ids.json"
DOMAINS = ("Finance", "Technology")
CONTROLS = {
    "Finance/knowledge_update/knowledge_update_10": ["Msg_3764"],
    "Finance/multi_hop/multi_hop_7": ["Msg_11737"],
    "Finance/temporal/temporal_20": ["Msg_2150"],
    "Finance/temporal/temporal_32": ["Msg_22075"],
    "Finance/user_implicit/user_implicit_1": ["Msg_20416"],
    "Finance/user_implicit/user_implicit_15": ["Msg_5769", "Msg_29199"],
    "Technology/knowledge_update/knowledge_update_3": ["Msg_4055"],
    "Technology/knowledge_update/knowledge_update_12": ["Msg_3740"],
    "Technology/knowledge_update/knowledge_update_35": ["Msg_3731"],
    "Technology/multi_hop/multi_hop_36": ["Msg_26353"],
    "Technology/temporal/temporal_5": ["Msg_19383"],
    "Technology/temporal/temporal_34": ["Msg_7860", "Msg_7852"],
    "Technology/temporal/temporal_35": ["Msg_14759"],
    "Technology/term_ambiguity/term_ambiguity_30": ["Msg_1010"],
}
QA_CONTROLS = [
    "Finance/temporal/temporal_20", "Finance/knowledge_update/knowledge_update_10",
    "Technology/temporal/temporal_5", "Technology/multi_hop/multi_hop_36",
]


def rows(path):
    data = [json.loads(line) for line in path.read_text().splitlines()]
    lookup = {r["uid"]: r for r in data}
    assert len(lookup) == len(data)
    return lookup


def checked_dev(uids):
    split = read_json(SPLIT)["splits"]
    if len(uids) != len(set(uids)) or set(uids) - set(split["dev"]) or set(uids) & set(split["eval"]):
        raise ValueError("The cohort must contain only unique development UIDs.")


def write_rows(path, data):
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in data))


def inputs_to_lock():
    return [
        Path(__file__).resolve(), CFG, SPLIT, ROOT / "src/group_memory/conditional_backfill.py",
        ROOT / "src/group_memory/phase_action_dates.py", ROOT / "src/group_memory/soft_rerank.py",
        ROOT / "scripts/prepare_date_annotation_qa.py", ROOT / "scripts/run_qa.py",
        ROOT / "vendor/GroupMemBench/baselines/rag_common/eval_lib.py",
        *(RANKS / f"{name}.jsonl" for name in DOMAINS),
        *(conversation_path(name) for name in DOMAINS),
    ]


def freeze(run):
    followups = rows(AUDIT / "candidate_support_ranks.jsonl")
    audit = rows(AUDIT / "all_40_audit.jsonl")
    labels = {}
    for uid, row in followups.items():
        if row["kind"] != "缺证据":
            continue
        candidates = row["checks"]
        cohort = "in_pool" if any(item["e5_rank_if_in_100"] for item in candidates) else "out_of_pool"
        labels[uid] = {"cohort": cohort, "supports": [item["msg_node"] for item in candidates],
                       "A_sufficiency": audit[uid]["top10_evidence_sufficiency"],
                       "support_description": row["quote"]}
        assert labels[uid]["A_sufficiency"] in {"missing", "partial"}
    assert set(CONTROLS) == {uid for uid, row in audit.items()
                             if row["top10_evidence_sufficiency"] == "sufficient"}
    for uid, supports in CONTROLS.items():
        assert uid not in labels and set(supports) <= set(audit[uid]["top10_in_order"])
        labels[uid] = {"cohort": "control", "supports": supports, "A_sufficiency": "sufficient",
                       "support_description": audit[uid]["top10_quotes"]}
    assert [sum(x["cohort"] == c for x in labels.values())
            for c in ("in_pool", "out_of_pool", "control")] == [7, 8, 14]
    uids = sorted(labels)
    random.Random(42).shuffle(uids)
    checked_dev(uids)
    run.mkdir(parents=True)
    write_json(run / "selection_uids.json", uids)
    write_json(run / "evaluation_labels.json", labels)
    write_json(run / "config.json", read_json(CFG))
    write_json(run / "freeze.json", {
        "frozen_at": now(), "split": "dev", "question_count": len(uids), "ordering_seed": 42,
        "condition_B": "On the same trigger and slot as C, replace only with original rank 11.",
        "condition_C": "Compare E5 ranks 11–100. Require a clear question-aligned clause match and "
                       "replace one unprotected weak or redundant rank 6–10; abstain if ambiguous.",
        "gate": {"C_in_pool_recovered_min": 3, "C_minus_B_in_pool_recovered_min": 1,
                 "C_control_sufficient_to_insufficient_max": 1},
        "minimum_evidence_definition": "AI confirms previously missing required fact or relation is recovered "
                                       "in context. Sufficient-to-answer is assessed separately. Uncertain is not a pass.",
        "qa_control_uids": QA_CONTROLS,
        "freeze_command": shlex.join([sys.executable, *sys.argv]),
        "retrieval_inputs_sha256": {str(p.relative_to(ROOT)): sha256(p) for p in inputs_to_lock()},
        "label_sources_sha256": {str(p.relative_to(ROOT)): sha256(p) for p in
                                 (AUDIT/"all_40_audit.jsonl", AUDIT/"candidate_support_ranks.jsonl")},
        "run_inputs_sha256": {name: sha256(run / name) for name in
                              ("selection_uids.json", "config.json", "evaluation_labels.json")},
    })


def apply(run):
    start = time.perf_counter()
    manifest = read_json(run / "freeze.json")
    for path, digest in manifest["retrieval_inputs_sha256"].items():
        assert sha256(ROOT / path) == digest, path
    # Labels and support IDs are not loaded or passed to this process's selector.
    for name in ("selection_uids.json", "config.json"):
        assert sha256(run / name) == manifest["run_inputs_sha256"][name]
    config = read_json(run / "config.json")
    uids = read_json(run / "selection_uids.json")
    checked_dev(uids)
    assert len(uids) == manifest["question_count"] == 29
    official, _ = official_modules()
    by_uid = {}
    records = {condition: {} for condition in ("A", "B", "C")}
    for domain in DOMAINS:
        source = official.load_conversation_messages(str(conversation_path(domain)))
        scope = SoftReranker(source)
        corpus = {m["msg_node"]: m for m in source}
        archive = rows(RANKS / f"{domain}.jsonl")
        for uid in uids:
            if not uid.startswith(domain + "/"):
                continue
            row = archive[uid]
            ordered = sorted(row["candidate_pool"], key=lambda x: x["e5_rank_in_base_pool"])
            assert [x["e5_rank_in_base_pool"] for x in ordered] == list(range(1, 101))
            messages = [corpus[x["msg_node"]] for x in ordered]
            ranked = [Message(m["msg_node"], m["content"], m["_channel"], m["phase_name"],
                              m.get("author") or "", m.get("role") or "", m["timestamp"]) for m in messages]
            assert len({x.msg_node for x in ranked}) == 100
            c, trace = choose(row["question"], row.get("asking_user_id"), ranked, scope, config)
            a = list(range(config["context_budget"]))
            b = list(a)
            slot = trace.get("slot")
            if slot:
                assert [i for i in a if a[i] != c[i]] == [slot - 1]
                b[slot - 1] = 10
            else:
                assert a == c
            for condition, order in zip(("A", "B", "C"), (a, b, c), strict=True):
                assert len(order) == len(set(order)) == 10 and order[:5] == a[:5]
                context = []
                for rank, i in enumerate(order, 1):
                    original = official.format_retrieved_message(messages[i])
                    passage, _ = annotate_passage(original)
                    context.append({"rank": rank, "original_e5_rank": i + 1,
                                    "msg_node": ranked[i].msg_node, "formatted_passage": passage})
                records[condition][uid] = {"uid": uid, "domain": domain, "question": row["question"],
                                           "asking_user_id": row.get("asking_user_id"), "retrieved": context}
            expected = [h["msg_node"] for h in row["retrieved"]]
            assert expected == [h["msg_node"] for h in records["A"][uid]["retrieved"]]
            decision = {"uid": uid, "question": row["question"], "triggered": bool(slot),
                        "candidate_fingerprint": row["candidate_fingerprint"], "feature_trace": trace,
                        "slot": slot, "removed_id": ranked[slot-1].msg_node if slot else None,
                        "removed_e5_rank": slot, "B_added_id": ranked[10].msg_node if slot else None,
                        "B_added_e5_rank": 11 if slot else None, "C_added_id": trace.get("incoming"),
                        "C_added_e5_rank": trace.get("incoming_rank"),
                        "contexts": {name: [ranked[i].msg_node for i in order]
                                     for name, order in zip(("A", "B", "C"), (a, b, c), strict=True)}}
            by_uid[uid] = decision
    for condition, cases in records.items():
        assert set(cases) == set(uids)
        write_rows(run / f"context_{condition}.jsonl", (cases[uid] for uid in uids))
    write_rows(run / "decisions.jsonl", (by_uid[uid] for uid in uids))
    write_json(run / "retrieval_run.json", {
        "finished_at": now(), "command": shlex.join([sys.executable, *sys.argv]),
        "question_count": len(uids), "triggered": sum(d["triggered"] for d in by_uid.values()),
        "wall_seconds": time.perf_counter() - start, "new_model_calls": 0, "held_out_evaluations": 0,
        "output_sha256": {name: sha256(run / name) for name in
                          ("context_A.jsonl", "context_B.jsonl", "context_C.jsonl", "decisions.jsonl")},
    })


def verify(run):
    """Compare the offline A inputs against the actual saved pilot prompts."""
    output = read_json(run / "retrieval_run.json")
    for name, digest in output["output_sha256"].items():
        assert sha256(run / name) == digest
    original = rows(PILOT / "shared_inputs.jsonl")
    a = rows(run / "context_A.jsonl")
    assert all(make_agent_prompt(row) == make_agent_prompt(original[uid]) for uid, row in a.items())
    write_json(run / "verification.json", {"matched_original_A": len(a),
               "ordered_context_text_same": True, "original_A_sha256": sha256(PILOT / "shared_inputs.jsonl"),
               "command": shlex.join([sys.executable, *sys.argv])})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("freeze", "apply", "verify"))
    parser.add_argument("--run-dir", type=Path, required=True)
    args = parser.parse_args()
    {"freeze": freeze, "apply": apply, "verify": verify}[args.stage](args.run_dir.resolve())
