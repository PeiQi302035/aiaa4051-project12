#!/usr/bin/env python3
"""Freeze the selected 2×2 protocol and build its held-out retrieval inputs."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import time

import httpx
import numpy as np
from transformers import AutoTokenizer

from prepare_date_annotation_qa import annotate_passage, read_json, read_rows
from run_qa import make_agent_prompt
from group_memory.common import (
    ROOT, UPSTREAM, QUESTION_TYPES, conversation_path, now, official_modules,
    questions_for, search_query, sha256, upstream_commit, write_json,
)
from group_memory.phase_action_dates import prioritize_dates
from group_memory.reply_selection import ReplyIndex, select_context
from group_memory.retrieval import DenseRetriever, E5Encoder


CONDITIONS = ("dense", "reply_phase_action_date", "dense_inline", "reply_phase_action_date_inline")


def base_and_reply(question, scores, index, messages, config):
    base = np.argsort(-scores, kind="stable")[:config["candidate_budget"]].tolist()
    top = base[:config["top_k"]]
    targets = index.scope.targets(question["question"], question.get("asking_user_id"))
    links, _ = index.dependent_tail_links(top, targets, question["question"], config["anchor_count"])
    pool, reply, _ = select_context(base, links, scores, config, expand=True, bonus=None, keep_reply_pair=True)
    selected, date_trace = prioritize_dates(question["question"], targets, pool, messages, top, reply, links, config)
    assert len(pool) == len(set(pool)) == config["candidate_budget"]
    assert len(selected) == len(set(selected)) == config["top_k"]
    assert selected[:config["anchor_count"]] == top[:config["anchor_count"]]
    assert set(selected) <= set(pool) and len(set(selected) - set(top)) <= config["max_replacements"]
    return top, selected, date_trace


def retrieval_row(question, chosen, scores, messages, formatter):
    row = {k:question.get(k) for k in ("uid", "domain", "question_type", "question", "asking_user_id")}
    row.update(search_query=search_query(question), original_id=question["id"])
    row["retrieved"] = [
        {"rank":rank, "message_index":i, "score":float(scores[i]), "msg_node":messages[i]["msg_node"],
         "channel":messages[i]["_channel"], "author":messages[i].get("author"),
         "formatted_passage":formatter(messages[i])}
        for rank, i in enumerate(chosen, 1)
    ]
    return row


def with_annotations(row, trace, condition):
    annotated = deepcopy(row)
    for hit in annotated["retrieved"]:
        text, dates = annotate_passage(hit["formatted_passage"])
        if dates:
            hit["formatted_passage"] = text
            trace.append({"condition":condition, "uid":row["uid"], "msg_node":hit["msg_node"],
                          "rank":hit["rank"], "annotations":dates})
    return annotated


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--development", type=Path, required=True)
    parser.add_argument("--bracket-review", type=Path, required=True)
    args = parser.parse_args()
    run, dev, review = (path.resolve() for path in (args.run_dir, args.development, args.bracket_review))
    dev_manifest = read_json(dev / "run_manifest.json")
    review_manifest = read_json(review / "run_manifest.json")
    assert dev_manifest["status"] == review_manifest["status"] == "complete"
    assert review_manifest["source"] == str(dev.relative_to(ROOT))
    assert dev_manifest["condition_order"] == list(CONDITIONS)
    dev_retrieval = ROOT / read_json(ROOT / dev_manifest["four_case_archive"] / "run_manifest.json")["source_archive"]
    retrieval_manifest = read_json(dev_retrieval / "manifest.json")
    assert all(sha256(ROOT / name) == digest for name,digest in retrieval_manifest["inputs_sha256"].items())
    assert all(sha256(ROOT / name) == digest for name,digest in dev_manifest["sources_sha256"].items())
    assert all(sha256(ROOT / name) == digest for name,digest in review_manifest["sources_sha256"].items())
    split_path = ROOT / "data/splits/split_ids.json"
    split = read_json(split_path)
    uids = set(split["splits"]["eval"])
    assert len(uids) == len(split["splits"]["eval"]) == 299 and not uids.intersection(split["splits"]["dev"])
    assert split["upstream_commit"] == upstream_commit()
    protocol = read_json(dev / "baseline_config.json")
    method = read_json(dev_retrieval / "method_config.json")
    assert protocol == read_json(dev_retrieval / "baseline_config.json")
    assert method == read_json(ROOT / "configs/reply_phase_action_date.json")
    assert protocol["top_k"] == method["top_k"] == 10
    qa = protocol["qa"]
    agent_path = UPSTREAM / "prompts/hipporag_agent_system.txt"
    judge_path = UPSTREAM / "prompts/hipporag_judge_system.txt"
    agent, judge = (path.read_text().strip() for path in (agent_path, judge_path))

    with httpx.Client(trust_env=False) as client:
        response = client.get(qa["base_url"].removesuffix("/v1") + "/health")
        response.raise_for_status()
    health = response.json()
    assert health["ready"] and health["model"] == qa["agent_model"] == qa["judge_model"]
    assert health["revision"] == qa["model_revision"]
    model = health["load_metrics"]["config"]
    assert model == read_json(ROOT / "configs/local_mlx_server.json")

    files = [split_path, agent_path, judge_path, dev/"run_manifest.json", review/"run_manifest.json",
             dev_retrieval/"manifest.json", ROOT/"configs/reply_phase_action_date.json",
             ROOT/"configs/local_mlx_server.json", ROOT/"scripts/serve_mlx.py",
             ROOT/"scripts/run_qa.py", ROOT/"scripts/run_soft_qa.py",
             ROOT/"scripts/prepare_date_annotation_qa.py", ROOT/"scripts/rejudge_qa32_outer_brackets.py",
             ROOT/"scripts/run_final_eval299.py", Path(__file__),
             UPSTREAM/"baselines/rag_common/eval_lib.py"]
    files.extend(ROOT / name for name in ("src/group_memory/common.py","src/group_memory/retrieval.py",
                 "src/group_memory/reply_selection.py","src/group_memory/phase_action_dates.py",
                 "src/group_memory/soft_rerank.py"))
    for domain in protocol["domains"]:
        files.append(conversation_path(domain))
        files.extend(ROOT/"data/raw/questions"/domain/f"{kind}.jsonl" for kind in QUESTION_TYPES)
        files.extend(ROOT/"stores/e5-small-v2"/domain/name for name in ("manifest.json","embeddings.npy"))
    for local in (ROOT/model["model_path"], ROOT/protocol["embedding"]["local_dir"]):
        files.extend(path for path in sorted(local.iterdir()) if path.is_file() and
                     (path.suffix in {".json", ".safetensors"} or path.name in {"merges.txt","vocab.txt"}))
    hashes = {str(path.relative_to(ROOT)):sha256(path) for path in files}
    run.mkdir(parents=True, exist_ok=True)
    manifest_path = run/"run_manifest.json"
    assert not manifest_path.exists(), "Choose a fresh directory for preparation."
    manifest = {"status":"frozen", "frozen_at":now(), "split":"eval", "question_count":299,
                "condition_order":CONDITIONS, "development":str(dev.relative_to(ROOT)),
                "development_bracket_review":str(review.relative_to(ROOT)),
                "inputs_sha256":hashes, "upstream_commit":upstream_commit(),
                "judge_answer_transform":"one_outer_angle_bracket_pair", "temperature":0.2}
    write_json(manifest_path, manifest)
    write_json(run/"baseline_config.json", protocol)
    write_json(run/"retrieval_config.json", method)
    write_json(run/"split_ids.json", split)
    write_json(run/"server_health.json", health)
    for name,path in (("agent",agent_path),("judge",judge_path)):
        (run/f"{name}_system.txt").write_bytes(path.read_bytes())

    official, _ = official_modules()
    encoder = E5Encoder(protocol["embedding"], ROOT/protocol["embedding"]["local_dir"])
    tokenizer = AutoTokenizer.from_pretrained(ROOT/model["model_path"], local_files_only=True)
    results = {c:[] for c in CONDITIONS}
    gold, trace, stats = {}, [], {}
    max_agent_tokens = max_judge_prefix = 0
    for domain in protocol["domains"]:
        start = time.perf_counter()
        corpus = conversation_path(domain)
        messages = official.load_conversation_messages(str(corpus))
        assert len(messages) == 30000
        dense = DenseRetriever(messages, encoder, corpus, ROOT/f"stores/e5-small-v2/{domain}")
        assert dense.cache_hit
        index = ReplyIndex(messages)
        setup = time.perf_counter()-start
        dev_rows = {c:read_rows(dev/f"retrieval_{c}"/f"{domain}.jsonl") for c in CONDITIONS}
        counts = {"eval_questions":0, "date_rule_reorders":0, "dev_prompts_reproduced":0,
                  "corpus_messages":len(messages), "cache_hit":dense.cache_hit, "setup_seconds":setup,
                  "shared_e5_seconds":0, "reply_and_date_seconds":0, "annotation_seconds":0}
        for q in questions_for(domain):
            uid = q["uid"]
            if uid not in uids and uid not in dev_rows["dense"]:
                continue
            tick = time.perf_counter()
            scores = dense.vectors @ encoder.encode([search_query(q)], query=True)[0]
            embedding_sec = time.perf_counter()-tick
            tick = time.perf_counter()
            top, selected, date_trace = base_and_reply(q, scores, index, messages, method)
            selection_sec = time.perf_counter()-tick
            base = retrieval_row(q, top, scores, messages, official.format_retrieved_message)
            reply = retrieval_row(q, selected, scores, messages, official.format_retrieved_message)
            tick = time.perf_counter()
            target_trace = trace if uid in uids else []
            rows = (base, reply, with_annotations(base,target_trace,CONDITIONS[2]),
                    with_annotations(reply,target_trace,CONDITIONS[3]))
            annotation_sec = time.perf_counter()-tick
            if uid not in uids:
                for c, row in zip(CONDITIONS,rows,strict=True):
                    assert make_agent_prompt(row) == make_agent_prompt(dev_rows[c][uid]), (c,uid)
                    assert [h["msg_node"] for h in row["retrieved"]] == [h["msg_node"] for h in dev_rows[c][uid]["retrieved"]]
                counts["dev_prompts_reproduced"] += 4
                continue
            counts["eval_questions"] += 1
            counts["shared_e5_seconds"] += embedding_sec
            counts["reply_and_date_seconds"] += selection_sec
            counts["annotation_seconds"] += annotation_sec
            counts["date_rule_reorders"] += bool(date_trace["swaps"])
            assert uid not in gold
            gold[uid] = q["answer"]
            prefix = f"Question:\n{q['question']}\n\nGold Answer:\n{q['answer']}\n\nAgent Answer:\n"
            max_judge_prefix = max(max_judge_prefix, len(tokenizer.apply_chat_template(
                [{"role":"system","content":judge},{"role":"user","content":prefix}], tokenize=True,
                return_dict=False, add_generation_prompt=True, enable_thinking=qa["enable_thinking"])))
            for c, row in zip(CONDITIONS, rows, strict=True):
                token_count = len(tokenizer.apply_chat_template(
                    [{"role":"system","content":agent},{"role":"user","content":make_agent_prompt(row)}],
                    tokenize=True, return_dict=False, add_generation_prompt=True, enable_thinking=qa["enable_thinking"]))
                assert token_count + qa["agent_max_tokens"] <= model["max_context_tokens"]
                max_agent_tokens = max(max_agent_tokens, token_count)
                results[c].append(row)
        stats[domain] = counts
        print(json.dumps({domain:counts}), flush=True)
    assert set(gold) == uids and all(len(r) == 299 for r in results.values())
    assert sum(s["dev_prompts_reproduced"] for s in stats.values()) == 128
    assert max_judge_prefix + qa["agent_max_tokens"] + qa["judge_max_tokens"] < model["max_context_tokens"]
    prepared = []
    for c, rows in results.items():
        target = run/f"retrieval_{c}.jsonl"
        with target.open("w") as output:
            for row in rows:
                output.write(json.dumps(row,ensure_ascii=False)+"\n")
        prepared.append(target)
    write_json(run/"reference_answers.json",gold)
    write_json(run/"annotation_trace.json",trace)
    write_json(run/"retrieval_summary.json",{"domains":stats,"peak_agent_input_tokens":max_agent_tokens,
                                           "max_judge_prefix_tokens":max_judge_prefix})
    prepared.extend(run/name for name in ("reference_answers.json","annotation_trace.json",
                    "retrieval_summary.json","baseline_config.json","retrieval_config.json",
                    "split_ids.json","server_health.json","agent_system.txt","judge_system.txt"))
    manifest.update(status="prepared", prepared_at=now(),
                    prepared_sha256={path.name:sha256(path) for path in prepared})
    write_json(manifest_path,manifest)


if __name__ == "__main__":
    main()
