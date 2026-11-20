#!/usr/bin/env python3
"""Prepare a ten-case GOLD-ASSISTED diagnostic; never a proposed retrieval method."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from group_memory.common import ROOT, conversation_path, now, official_modules, upstream_commit, write_json


def main():
    run = ROOT / "results/dev128_20261116"
    selected = {
        "Finance/term_ambiguity/term_ambiguity_3": ["Msg_3714", "Msg_3481"],
        "Finance/term_ambiguity/term_ambiguity_5": ["Msg_14751", "Msg_14727"],
        "Finance/knowledge_update/knowledge_update_11": ["Msg_3435", "Msg_3530"],
        "Finance/temporal/temporal_13": ["Msg_19803"],
        "Finance/knowledge_update/knowledge_update_4": ["Msg_4525", "Msg_4571"],
        "Finance/temporal/temporal_15": ["Msg_8110"],
        "Technology/user_implicit/user_implicit_3": ["Msg_13231"],
        "Technology/multi_hop/multi_hop_13": ["Msg_1283", "Msg_1586"],
        "Technology/knowledge_update/knowledge_update_8": ["Msg_3237", "Msg_3345"],
        "Technology/term_ambiguity/term_ambiguity_10": ["Msg_710", "Msg_1597"],
    }
    allowed = set(json.loads((run / "split_ids.json").read_text())["splits"]["dev"])
    assert set(selected) <= allowed
    official, _ = official_modules()
    out = run / "oracle_retrieval"
    out.mkdir(exist_ok=False)
    domains = {}
    for domain in ["Finance", "Technology"]:
        by_id = {m["msg_node"]: m for m in official.load_conversation_messages(str(conversation_path(domain)))}
        source = {r["uid"]: r for r in map(json.loads, (run / f"retrieval_bm25/{domain}.jsonl").read_text().splitlines())}
        rows = []
        for uid, ids in selected.items():
            if not uid.startswith(domain + "/"):
                continue
            r = dict(source[uid])
            r["retrieved"] = [{
                "rank": rank, "msg_node": mid, "channel": by_id[mid]["_channel"],
                "author": by_id[mid]["author"], "score": None,
                "formatted_passage": official.format_retrieved_message(by_id[mid]),
            } for rank, mid in enumerate(ids, 1)]
            r["retrieval_seconds"] = None
            r["diagnostic_only"] = "reference-assisted researcher-selected evidence; not a deployable retrieval method"
            rows.append(r)
        with (out / f"{domain}.jsonl").open("w") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        domains[domain] = {"questions": len(rows)}
    write_json(out / "summary.json", {
        "generated_at": now(), "upstream_commit": upstream_commit(), "domains": domains,
        "method": "gold_assisted_diagnostic_oracle", "split": "dev", "selected_ids": selected,
        "selection": "Purposeful ten-case failure sample fixed before oracle outcomes; no abstention cases.",
        "limitations": "1-2 verified messages per question vs baseline top10. Tests evidence selection plus distractor removal, not a fair improved-method comparison.",
    })
    print(out)


if __name__ == "__main__":
    main()
