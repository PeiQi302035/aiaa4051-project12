#!/usr/bin/env python3
"""OFFLINE DEVELOPMENT AUDIT ONLY: gold-assisted evidence candidates, never a retriever input.

Candidates are search aids, not verified gold supporting messages. Only development questions are selected.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from group_memory.common import ROOT, conversation_path, now, official_modules, select_questions, write_json
from group_memory.retrieval import BM25Retriever


def safe_message(m):
    return {k: m.get(k) for k in ["msg_node", "author", "role", "_channel", "timestamp", "reply_to", "phase_name", "topic", "content"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, default=ROOT / "results/dev128_20261116")
    args = parser.parse_args()
    out = args.run_dir / "analysis"
    out.mkdir(exist_ok=True)
    official, _ = official_modules()
    count = 0
    with (out / "evidence_candidates.jsonl").open("w") as f:
        for domain in ["Finance", "Technology"]:
            messages = official.load_conversation_messages(str(conversation_path(domain)))
            by_id = {m["msg_node"]: m for m in messages}
            retriever = BM25Retriever(messages)
            structured = BM25Retriever([{**m, "content": " ".join([m.get("phase_name", ""), m.get("_channel", ""), m.get("content", "")])} for m in messages])
            phases = {m.get("phase_name", "") for m in messages} - {""}
            for q in select_questions(domain, "dev", 0):
                candidates = []
                # A gold-aware lexical search is ONLY for inspecting evidence after baseline retrieval.
                query = q["question"] + " " + q["answer"]
                hits = [(i, s, "content_question_plus_gold") for i, s in retriever.retrieve(query, 3)]
                hits += [(i, s, "metadata_question_plus_gold") for i, s in structured.retrieve(query, 5)]
                matched_phases = sorted([p for p in phases if p.lower() in q["question"].lower()], key=lambda p: (-len(p), p))
                # Longest explicit phase wins in this *diagnostic* view; no runtime filter is changed.
                if matched_phases:
                    scores = structured.index.get_scores(structured.tokenize(query))
                    within = [i for i, m in enumerate(messages) if m.get("phase_name") == matched_phases[0]]
                    hits += [(i, float(scores[i]), "explicit_phase_question_plus_gold") for i in sorted(within, key=lambda i: -scores[i])[:3]]
                seen = set()
                for i, score, source in hits:
                    if i in seen:
                        continue
                    seen.add(i)
                    message = messages[i]
                    candidate = {"search_score": score, "search_source": source, "message": safe_message(message)}
                    parent = by_id.get(message.get("reply_to"))
                    if parent:
                        candidate["parent"] = safe_message(parent)
                    candidates.append(candidate)
                f.write(json.dumps({
                    "uid": q["uid"], "question": q["question"], "gold_answer": q["answer"],
                    "asking_user_id": q.get("asking_user_id"), "candidates": candidates,
                    "explicit_phase_candidates": matched_phases,
                    "status": "unverified_search_candidates_not_gold_labels",
                }, ensure_ascii=False) + "\n")
                count += 1
    write_json(out / "evidence_search_manifest.json", {
        "created_at": now(), "scope": "dev_only_posthoc_analysis", "questions": count,
        "uses_reference_answers": True, "used_for_baseline_or_optimization_retrieval": False,
        "method": "Union of content BM25 top3, metadata BM25 top5, explicit-phase diagnostic top3; query=question+reference_answer; include reply parents",
        "limitation": "Not official supporting-message annotations; every candidate needs researcher verification.",
    })
    print(json.dumps({"questions": count, "output": str(out)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
