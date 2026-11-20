#!/usr/bin/env python3
"""Check candidate-budget coverage on the frozen support subset after baseline QA."""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from group_memory.common import ROOT, conversation_path, now, official_modules, search_query, select_questions, write_json
from group_memory.retrieval import BM25Retriever, E5Encoder
from probe_dev_fields import rank_fields


def pool_with_fill(lists, quotas, maximum=100):
    result = list(dict.fromkeys(i for source, quota in zip(lists, quotas) for i in source[:quota]))
    cursors = list(quotas)
    while len(result) < maximum:
        changed = False
        for n, source in enumerate(lists):
            if cursors[n] >= len(source):
                continue
            i = source[cursors[n]]
            cursors[n] += 1
            changed = True
            if i not in result:
                result.append(i)
            if len(result) == maximum:
                break
        if not changed:
            break
    assert len(result) == len(set(result)) == maximum
    return result


def main():
    run = ROOT / "results/dev128_20261116"
    assert json.loads((run / "run_manifest.json").read_text())["status"] == "complete"
    subset = json.loads((run / "analysis/field_probe_inputs.json").read_text())["verified_support_ids_for_scoring_only"]
    config = json.loads((run / "baseline_config.json").read_text())["embedding"]
    encoder = E5Encoder(config, ROOT / config["local_dir"])
    official, _ = official_modules()
    rows = []
    for domain in ["Finance", "Technology"]:
        messages = official.load_conversation_messages(str(conversation_path(domain)))
        retriever = BM25Retriever(messages)
        phases = {m.get("phase_name", "") for m in messages} - {""}
        vectors = np.load(ROOT / f"stores/e5-small-v2/{domain}/embeddings.npy", allow_pickle=False)
        for q in select_questions(domain, "dev", 0):
            if q["uid"] not in subset:
                continue
            query = search_query(q)
            b = [i for i, _ in retriever.retrieve(query, 200)]
            v = encoder.encode([query], query=True)[0]
            e = [int(i) for i in np.argsort(-(vectors @ v), kind="stable")[:200]]
            f = rank_fields(q["question"], messages, retriever, phases, k=200, aliases=True, asking_user_id=q.get("asking_user_id"))
            a_pool = pool_with_fill([b, e], [50, 50])
            s_pool = pool_with_fill([b, e, f], [40, 40, 20])
            support = set(subset[q["uid"]])
            a_ids, s_ids = {messages[i]["msg_node"] for i in a_pool}, {messages[i]["msg_node"] for i in s_pool}
            rows.append({"uid": q["uid"], "content_pool_hits": sorted(support & a_ids), "structural_pool_hits": sorted(support & s_ids),
                         "content_pool_n": len(a_pool), "structural_pool_n": len(s_pool)})
    result = {
        "created_at": now(), "questions": len(rows), "exact_candidate_budget": 100,
        "content_pool_any_support_hits": sum(bool(r["content_pool_hits"]) for r in rows),
        "structural_pool_any_support_hits": sum(bool(r["structural_pool_hits"]) for r in rows),
        "records": rows,
        "limitations": ["Purposeful partial-support development sample; not an unbiased overall retrieval recall.",
                        "Candidate coverage only, not final top10 or improved QA accuracy.",
                        "Structural source reuses the exploratory field/alias rules; validate separately."],
    }
    write_json(run / "analysis/candidate_pool_probe.json", result)
    print(json.dumps({k:v for k,v in result.items() if k != "records"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
