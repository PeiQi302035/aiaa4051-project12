#!/usr/bin/env python3
"""Join complete raw errors with explicit assistant evidence reviews, retaining uncertainty."""
import csv
import json
import random
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from group_memory.common import ROOT, conversation_path, now, official_modules, write_json


def save_csv(path, rows):
    if not rows:
        return
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main():
    run = ROOT / "results/dev128_20261116"
    out = run / "analysis"
    report = json.loads((out / "baseline_summary.json").read_text())
    cases = json.loads((out / "reviewed_cases.json").read_text())
    reviews = {r["uid"]: r for r in cases["cases"]}
    assert len(reviews) == len(cases["cases"])
    maps = {m: {r["uid"]: r for p in (run / f"qa_{m}").glob("*.jsonl") for r in map(json.loads, p.read_text().splitlines())} for m in ["bm25", "dense"]}
    patterns = {(r["method"], r["uid"]): r for r in map(json.loads, (out / "error_patterns.jsonl").read_text().splitlines())}
    ledger, reviewed_rows = [], []
    for (method, uid), pattern in sorted(patterns.items()):
        review = reviews.get(uid, {})
        annotation = review.get("methods", {}).get(method)
        r = maps[method][uid]
        supports = set(review.get("verified_support_ids", []))
        hits = supports & {h["msg_node"] for h in r["retrieved"]}
        row = {
            "method": method, "uid": uid, "domain": r["domain"], "question_type": r["question_type"],
            "automatic_judge": r["judge_answer"], "surface_label": pattern["surface_label"],
            "root_review_status": "assistant_evidence_review" if annotation else "not_evidence_reviewed",
            "reviewed_primary": annotation["primary"] if annotation else "unverified",
            "confidence": annotation["confidence"] if annotation else "not_assessed",
            "secondary_tags": "|".join(annotation["tags"]) if annotation else "",
            "verified_support_ids": "|".join(sorted(supports)), "verified_support_ids_in_top10": "|".join(sorted(hits)),
            "review_note": annotation["note"] if annotation else "可观察输出已归类；未将题型或关键词命中当作根因证明。",
            "question": r["question"], "gold_answer": r["gold_answer"], "agent_answer": r["agent_answer"],
            "judge_reasoning": r.get("judge_reasoning", ""),
        }
        ledger.append(row)
        if annotation:
            reviewed_rows.append(row)
    save_csv(out / "error_ledger.csv", ledger)
    save_csv(out / "reviewed_errors.csv", reviewed_rows)
    summary = {
        "created_at": now(), "reviewer": cases["reviewer"], "reviewed_unique_questions": len({r["uid"] for r in reviewed_rows}),
        "reviewed_method_errors": len(reviewed_rows), "total_automatic_method_errors": len(ledger),
        "all_errors_have_observable_pattern_label": True,
        "by_method": {m: {
            "reviewed_errors": sum(r["method"] == m for r in reviewed_rows),
            "unreviewed_root_causes": sum(r["method"] == m and r["root_review_status"] == "not_evidence_reviewed" for r in ledger),
            "primary_counts_within_reviewed_sample": dict(Counter(r["reviewed_primary"] for r in reviewed_rows if r["method"] == m)),
        } for m in maps},
        "limitations": ["Purposeful cases selected to inspect mechanisms; root-cause proportions cannot be extrapolated to all errors.",
                        "Assistant review is not independent human annotation; medium-confidence cases require teammate adjudication.",
                        "Verified support lists are partial, not exhaustive official supporting-message labels.",
                        "Raw automated verdicts are retained, including disputed ones."],
    }
    write_json(out / "review_summary.json", summary)
    official, _ = official_modules()
    corpora = {d: {m["msg_node"]: m for m in official.load_conversation_messages(str(conversation_path(d)))} for d in ["Finance", "Technology"]}
    text = ["# 开发集证据核查案例", "", "由 Codex 助手核查，尚不是独立人工标注。支持消息列表非穷尽；原始自动分数不改写。", ""]
    for uid, c in reviews.items():
        r = maps["bm25"][uid]
        text += [f"## {uid}", "", f"问题（提问者 {r['asking_user_id']}）：{r['question']}", "", f"参考答案：{r['gold_answer']}", ""]
        for method in maps:
            rr = maps[method][uid]
            text += [f"**{method}**：{rr['judge_answer']}；回答：{rr['agent_answer']}", ""]
            if method in c["methods"]:
                a = c["methods"][method]
                text += [f"核查：{a['primary']}（{a['confidence']}）——{a['note']}", ""]
        text += [f"证据说明：{c['support_note']}", ""]
        ids = list(dict.fromkeys(c.get("verified_support_ids", []) + c.get("related_context_ids", [])))
        for mid in ids:
            m = corpora[r["domain"]][mid]
            ranks = {method: next((h["rank"] for h in maps[method][uid]["retrieved"] if h["msg_node"] == mid), None) for method in maps}
            text += [f"- `{mid}`：{m['author']} / {m['role']} / {m['_channel']} / {m['phase_name']} / {m['timestamp']}；排名 {ranks}", "", "> " + m["content"].replace("\n", "\n> "), ""]
    (out / "reviewed_casebook.md").write_text("\n".join(text))
    # Fixed stratified verdict audit: five raw Correct and five raw Incorrect per method.
    sample = []
    rng = random.Random(42)
    for method in ["bm25", "dense"]:
        for correct in [True, False]:
            pool = sorted([r for r in maps[method].values() if r["correct"] == correct], key=lambda r: r["uid"])
            rng.shuffle(pool)
            for r in pool[:5]:
                sample.append({"method": method, **{k: r[k] for k in ["uid", "question", "gold_answer", "agent_answer", "judge_answer"]}, "review": "pending", "note": ""})
    if not (out / "judge_audit20.json").exists():
        write_json(out / "judge_audit20.json", {"selection": "seed42, 5 Correct+5 Incorrect per method", "records": sample})
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
