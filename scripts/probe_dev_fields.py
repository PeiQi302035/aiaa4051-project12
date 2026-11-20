#!/usr/bin/env python3
"""Retrieval-only development diagnostic; gold evidence is used ONLY by the scorer.

This is not an improved QA evaluation and does not modify either frozen baseline.
"""
import json
import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from group_memory.common import ROOT, conversation_path, now, official_modules, select_questions, sha256, write_json
from group_memory.retrieval import BM25Retriever


def rank_fields(question, messages, retriever, phases, k=10, aliases=False, asking_user_id=None):
    # Reference answers and synthesis annotations are unavailable to this function.
    text = re.sub(r"\(?YYYY-MM-DD\)?", " ", question, flags=re.I)
    matching = sorted([p for p in phases if p.casefold() in text.casefold()], key=lambda p: (-len(p), p))
    phase = matching[0] if matching else None
    body_query = re.sub(re.escape(phase), " ", text, flags=re.I) if phase else text
    if aliases:
        for source, target in {
            "financial operations": "Finance Ops", "operational finance": "Finance Ops",
            "finance workflows": "Finance Ops", "backup behavior": "fallback behavior",
            "transaction history": "audit trail",
        }.items():
            body_query = re.sub(re.escape(source), target, body_query, flags=re.I)
        if re.search(r"\b(responsibilit\w*|role|owns|owner)\b", body_query, re.I):
            body_query += " own owns owner"
    body_query = f"{asking_user_id or ''} {body_query}".strip()
    scores = np.asarray(retriever.index.get_scores(retriever.tokenize(body_query)), dtype=float)
    scores /= max(float(scores.max()), 1e-12)
    if phase:
        scores += 0.35*np.array([m.get("phase_name") == phase for m in messages])
    order = np.argsort(-scores, kind="stable")[:k]
    return [int(i) for i in order]


def main():
    run = ROOT / "results/dev128_20261116"
    audit = json.loads((run / "analysis/reviewed_cases.json").read_text())
    verified = {r["uid"]: set(r["verified_support_ids"]) for r in audit["cases"]
                if r["verified_support_ids"] and any(v["confidence"] == "high" for v in r["methods"].values())}
    write_json(run / "analysis/field_probe_inputs.json", {
        "created_at": now(), "verified_support_ids_for_scoring_only": {uid: sorted(ids) for uid, ids in verified.items()},
        "script_sha256": sha256(Path(__file__)), "review_file_sha256_at_start": sha256(run / "analysis/reviewed_cases.json"),
        "note": "Snapshot before retrieval; subsequent audit additions do not change this probe sample.",
    })
    official, _ = official_modules()
    results = []
    for domain in ["Finance", "Technology"]:
        messages = official.load_conversation_messages(str(conversation_path(domain)))
        retriever = BM25Retriever(messages)
        phases = {m.get("phase_name", "") for m in messages} - {""}
        original = {r["uid"]: r for r in map(json.loads, (run / f"retrieval_bm25/{domain}.jsonl").read_text().splitlines())}
        for q in select_questions(domain, "dev", 0):
            clean = re.sub(r"\(?YYYY-MM-DD\)?", " ", q["question"], flags=re.I)
            clean_query = f"{q.get('asking_user_id') or ''} {clean}".strip()
            variants = {
                "original": [h["msg_node"] for h in original[q["uid"]]["retrieved"]],
                "format_removed": [messages[i]["msg_node"] for i, _ in retriever.retrieve(clean_query, 10)],
                "fielded_phase_probe": [messages[i]["msg_node"] for i in rank_fields(q["question"], messages, retriever, phases, asking_user_id=q.get("asking_user_id"))],
                "fielded_alias_probe": [messages[i]["msg_node"] for i in rank_fields(q["question"], messages, retriever, phases, aliases=True, asking_user_id=q.get("asking_user_id"))],
            }
            assert all(len(v) == len(set(v)) == 10 for v in variants.values())
            evidence = verified.get(q["uid"])
            results.append({
                "uid": q["uid"], "question": q["question"], "variants": variants,
                "verified_support_ids_for_scoring_only": sorted(evidence) if evidence else None,
                "any_verified_support_hit": {m: bool(set(ids) & evidence) for m, ids in variants.items()} if evidence else None,
            })
    subset = [r for r in results if r["any_verified_support_hit"] is not None]
    summary = {
        "created_at": now(), "scope": "development_retrieval_diagnostic_no_new_QA",
        "all_questions": len(results), "reviewed_support_question_count": len(subset),
        "any_verified_support_hits": {m: sum(r["any_verified_support_hit"][m] for r in subset) for m in ["original", "format_removed", "fielded_phase_probe", "fielded_alias_probe"]},
        "phase_bonus": 0.35, "top_k": 10,
        "scored_question_ids": sorted(verified),
        "limitations": ["Purposefully selected reviewed examples, not an unbiased recall estimate.",
                        "At least one verified support hit is weaker than complete evidence coverage.",
                        "No answer accuracy gain is measured; main QA baselines are unchanged.",
                        "Probe changes phase treatment and removes date-format literal; remove-format control is separate.",
                        "Aliases are developer rules derived from development-case inspection; require ablation and untouched final evaluation.",
                        "The query function receives question text only, never gold answers or question categories."],
    }
    write_json(run / "analysis/field_probe_summary.json", summary)
    with (run / "analysis/field_probe.jsonl").open("w") as f:
        for r in results:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
