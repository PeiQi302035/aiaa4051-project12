#!/usr/bin/env python3
"""Run a dev-only retrieval pilot and persist matched candidate and context traces."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import shlex
import sys
import time

import numpy as np

from group_memory.common import (
    ROOT, conversation_path, now, official_modules, search_query, select_questions,
    sha256, upstream_commit, write_json,
)
from group_memory.phase_action_dates import prioritize_dates
from group_memory.reply_selection import ReplyIndex, select_context
from group_memory.retrieval import DenseRetriever, E5Encoder
from summarize_soft_results import records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--config", type=Path, default=ROOT / "configs/reply_pilot_v2.json")
    args = parser.parse_args()
    run = args.run_dir.resolve()
    run.mkdir(parents=True)
    baseline = ROOT / "results/dev128_20261116"
    paths = {
        "baseline": baseline / "baseline_config.json",
        "method": args.config.resolve(),
        "split": ROOT / "data/splits/split_ids.json",
        "source": ROOT / "src/group_memory/reply_selection.py",
        "runner": Path(__file__).resolve(),
    }
    protocol = json.loads(paths["baseline"].read_text())
    config = json.loads(paths["method"].read_text())
    date_variant = "reply_phase_action_date"
    if date_variant in config["conditions"]:
        paths["date_source"] = ROOT / "src/group_memory/phase_action_dates.py"
    split = json.loads(paths["split"].read_text())
    dev = set(split["splits"]["dev"])
    assert len(dev) == 128 and len(split["splits"]["eval"]) == 299
    assert not dev.intersection(split["splits"]["eval"])
    assert 0 < config["max_replacements"] <= config["top_k"] - config["anchor_count"]
    assert config["candidate_budget"] >= config["top_k"] + config["anchor_count"]
    for key in ("baseline", "method"):
        write_json(run / f"{key}_config.json", json.loads(paths[key].read_text()))
    manifest = {
        "status": "running", "started_at": now(), "split": "dev", "question_count": len(dev),
        "command": shlex.join([sys.executable, *sys.argv]), "upstream_commit": upstream_commit(),
        "inputs_sha256": {str(p.relative_to(ROOT)): sha256(p) for p in paths.values()},
        "final_eval_questions_run": 0, "new_chat_calls": 0,
    }
    write_json(run / "manifest.json", manifest)
    (run / "status.md").write_text("检索实验运行中。\n")
    assert manifest["upstream_commit"] == split["upstream_commit"]
    old_dense = records(baseline / "qa_dense")
    assert set(old_dense) == dev
    official, _ = official_modules()
    encoder = E5Encoder(protocol["embedding"], ROOT / protocol["embedding"]["local_dir"])
    variants = config["conditions"]
    for variant in variants:
        (run / f"retrieval_{variant}").mkdir()
    domains = {}
    seen = set()
    for domain in protocol["domains"]:
        start = time.perf_counter()
        source = conversation_path(domain)
        messages = official.load_conversation_messages(str(source))
        manifest["inputs_sha256"][str(source.relative_to(ROOT))] = sha256(source)
        assert len(messages) == 30000
        dense = DenseRetriever(messages, encoder, source, ROOT / f"stores/e5-small-v2/{domain}")
        assert dense.cache_hit, f"{domain}: pilot expects the existing frozen E5 index"
        index = ReplyIndex(messages)
        setup = time.perf_counter() - start
        stats = {variant: Counter() for variant in variants}
        times = []
        outputs = {variant: (run / f"retrieval_{variant}/{domain}.jsonl").open("w") for variant in variants}
        try:
            for q in select_questions(domain, "dev", 0):
                uid = q["uid"]
                assert uid in dev and uid not in seen
                seen.add(uid)
                start = time.perf_counter()
                query = search_query(q)
                scores = dense.vectors @ encoder.encode([query], query=True)[0]
                base = np.argsort(-scores, kind="stable")[:config["candidate_budget"]].tolist()
                top = base[:config["top_k"]]
                mids = lambda ids: [messages[i]["msg_node"] for i in ids]
                assert mids(top) == [h["msg_node"] for h in old_dense[uid]["retrieved"]], uid
                targets = index.scope.targets(q["question"], q.get("asking_user_id"))
                anchors = top[:config["anchor_count"]]
                reply, reply_trace = index.eligible(anchors, targets, q["question"], "reply")
                definitions = {
                    "dense": ({}, [], False, 0),
                    "reply": (reply, reply_trace, True, None),
                    "same_pool_content": (reply, reply_trace, True, 0),
                    "reply_no_expansion": (reply, reply_trace, False, None),
                }
                if "time_neighbor" in variants:
                    temporal, time_trace = index.eligible(anchors, targets, q["question"], "time")
                    definitions["time_neighbor"] = (temporal, time_trace, True, None)
                if "reply_dependent_tail" in variants or date_variant in variants:
                    extended, extended_trace = index.dependent_tail_links(
                        top, targets, q["question"], config["anchor_count"]
                    )
                    definitions["reply_dependent_tail"] = (extended, extended_trace, True, None)
                    definitions[date_variant] = definitions["reply_dependent_tail"]
                base_rank = {i: r for r, i in enumerate(base, 1)}
                base_set = set(base)
                pools = {}
                for variant in variants:
                    links, trace, expand, bonus = definitions[variant]
                    keep_pair = variant in {"reply_dependent_tail", date_variant}
                    pool, selected, edits = select_context(
                        base, links, scores, config, expand=expand, bonus=bonus, keep_reply_pair=keep_pair
                    )
                    pools[variant] = pool
                    assert len(pool) == len(set(pool)) == config["candidate_budget"]
                    assert len(selected) == len(set(selected)) == config["top_k"]
                    assert set(selected) <= set(pool)
                    assert selected[:config["anchor_count"]] == anchors
                    assert len(edits) <= config["max_replacements"]
                    if keep_pair:
                        assert all(set(links[new]).intersection(selected) for _, _, new, _ in edits)
                    date_trace = None
                    reply_before_dates = selected
                    if variant == date_variant:
                        selected, date_trace = prioritize_dates(
                            q["question"], targets, pool, messages, top, selected, links, config
                        )
                        assert len(selected) == len(set(selected)) == config["top_k"]
                        assert set(selected) <= set(pool)
                        assert selected[:config["anchor_count"]] == anchors
                        assert len(set(selected) - set(top)) <= config["max_replacements"]
                        stats[variant].update(date_gate_evaluated=date_trace["gate"] == "evaluated",
                                              date_matches=bool(date_trace["matches"]),
                                              date_changed=selected != reply_before_dates)
                    stats[variant].update(questions=1, eligible_questions=bool(links),
                                          changed_contexts=selected != top, swaps=len(set(selected) - set(top)),
                                          added_candidates=len(set(pool) - base_set))
                    hits = []
                    for rank, i in enumerate(selected, 1):
                        msg = messages[i]
                        hits.append({"rank": rank, "message_index": i, "msg_node": msg["msg_node"],
                                     "channel": msg["_channel"], "author": msg["author"],
                                     "score": float(scores[i]),
                                     "formatted_passage": official.format_retrieved_message(msg)})
                    row = {k: q.get(k) for k in ("uid", "domain", "question_type", "question", "asking_user_id")}
                    pool_ids = mids(pool)
                    row.update(
                        original_id=q["id"], search_query=query, retrieved=hits,
                        anchor_ids=mids(anchors + [c for c, _, status in trace if status == "eligible_dependent_tail"]),
                        candidate_fingerprint=hashlib.sha256(json.dumps(pool_ids).encode()).hexdigest(),
                        candidate_pool=[{"msg_node": messages[i]["msg_node"], "e5_score": float(scores[i]),
                                         "e5_rank_in_base_pool": base_rank.get(i),
                                         "source": "e5" if i in base_set else variant} for i in pool],
                        explicit_scope={"groups": targets.groups, "authors": targets.authors,
                                        "roles": targets.roles, "responsibility_query": targets.owner_question},
                        links=[{"anchor": messages[c]["msg_node"], "candidate": messages[p]["msg_node"] if p is not None else None,
                                "status": status, "anchor_e5_rank": top.index(c) + 1,
                                "candidate_e5_score": float(scores[p]) if p is not None else None}
                               for c, p, status in trace],
                        replacements=[{"rank": rank, "removed": messages[old]["msg_node"],
                                       "added": messages[new]["msg_node"], "removed_score": float(scores[old]),
                                       "added_content_score": float(scores[new]), "added_adjusted_score": adjusted,
                                       "anchors": mids(links[new]), "reason": "adjusted_score_exceeds_tail_score"}
                                      for rank, old, new, adjusted in edits],
                    )
                    if date_trace is not None:
                        reply_edits = {edit["added"]: edit for edit in row["replacements"]}
                        date_edits = {d["added_index"]: d for d in date_trace["swaps"]}
                        row["date_priority"] = {
                            "gate": date_trace["gate"],
                            "explicit_phases": targets.phases,
                            "reply_context_before_date_priority": mids(reply_before_dates),
                            "matches": [{**match, "msg_node": messages[match["index"]]["msg_node"],
                                         "timestamp": messages[match["index"]].get("timestamp")}
                                        for match in date_trace["matches"]],
                            "swaps": [{**swap, "added": messages[swap["added_index"]]["msg_node"],
                                       "removed": messages[swap["removed_index"]]["msg_node"]}
                                      for swap in date_trace["swaps"]],
                        }
                        row["replacements"] = []
                        for rank, (old, chosen) in enumerate(zip(top, selected, strict=True), 1):
                            if old == chosen:
                                continue
                            chosen_id = messages[chosen]["msg_node"]
                            if chosen in date_edits:
                                row["replacements"].append({
                                    "rank": rank, "removed": messages[old]["msg_node"], "added": chosen_id,
                                    "reason": "same_phase_action_with_date",
                                    "resolved_date": date_edits[chosen]["resolved_date"],
                                })
                            else:
                                row["replacements"].append(reply_edits[chosen_id])
                    outputs[variant].write(json.dumps(row, ensure_ascii=False) + "\n")
                if "same_pool_content" in pools:
                    assert pools["reply"] == pools["same_pool_content"]
                if "time_neighbor" in pools:
                    stats["time_neighbor"].update(expansion_count_mismatch=len(set(pools["reply"]) - base_set)
                                                   != len(set(pools["time_neighbor"]) - base_set))
                times.append(time.perf_counter() - start)
        finally:
            for output in outputs.values():
                output.close()
        domains[domain] = {
            "corpus_messages": len(messages), "edge_counts": dict(index.edge_counts), "embedding_cache_hit": dense.cache_hit,
            "setup_seconds": setup, "all_conditions_retrieval_p50_ms": float(np.percentile(times, 50) * 1000),
            "all_conditions_retrieval_p95_ms": float(np.percentile(times, 95) * 1000),
            "conditions": {k: dict(v) for k, v in stats.items()},
        }
    assert seen == dev
    write_json(run / "retrieval_summary.json", {"domains": domains, "top_k": config["top_k"],
                                               "candidate_budget": config["candidate_budget"]})
    manifest.update(status="retrieval_complete", completed_at=now())
    write_json(run / "manifest.json", manifest)
    (run / "status.md").write_text("检索轨迹已保存，等待 token 预检和离线证据核对。\n")


if __name__ == "__main__":
    main()
