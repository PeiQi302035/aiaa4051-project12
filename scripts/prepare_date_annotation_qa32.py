#!/usr/bin/env python3
"""Stage a 2×2 date-annotation evaluation on the frozen 32 development questions."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import shutil

import httpx
from transformers import AutoTokenizer

from check_reply_pilot import BASE, stage_qa
from prepare_date_annotation_qa import annotate_passage, read_json, read_rows
from run_soft_qa import OUTPUT_FIELDS, make_agent_prompt, pair_key, request_seed
from group_memory.common import ROOT, UPSTREAM, now, sha256, write_json


RETRIEVERS = ("dense", "reply_phase_action_date")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pilot", required=True, type=Path)
    parser.add_argument("--inline", required=True, type=Path)
    parser.add_argument("--run-dir", required=True, type=Path)
    args = parser.parse_args()
    pilot, inline, dest = (p.resolve() for p in (args.pilot, args.inline, args.run_dir))
    sources = {}

    def freeze(path):
        sources[str(path.relative_to(ROOT))] = sha256(path)
        return path

    pilot_manifest = read_json(freeze(pilot / "run_manifest.json"))
    inline_manifest = read_json(freeze(inline / "run_manifest.json"))
    assert pilot_manifest["status"] == inline_manifest["status"] == "complete"
    assert pilot_manifest["cohort_kind"] == "original_fixed32"
    assert inline_manifest["protocol_change"] == "inline_date_annotations_only"
    assert inline_manifest["source_archive"] == str(pilot.parent.relative_to(ROOT))
    cohort_source = freeze(ROOT / pilot_manifest["cohort_source"])
    assert sha256(cohort_source) == pilot_manifest["cohort_source_sha256"]
    split = read_json(freeze(pilot / "split_ids.json"))
    parent_split = read_json(freeze(ROOT / "data/splits/split_ids.json"))
    uids = split["splits"]["dev"]
    assert len(uids) == len(set(uids)) == 32 and set(uids) <= set(parent_split["splits"]["dev"])
    assert split["splits"]["eval"] == parent_split["splits"]["eval"] and len(split["splits"]["eval"]) == 299
    assert not set(uids).intersection(split["splits"]["eval"])
    assert split["parent_split_sha256"] == sources["data/splits/split_ids.json"]
    protocol = read_json(freeze(pilot / "baseline_config.json"))
    assert protocol == read_json(freeze(inline / "baseline_config.json"))
    assert protocol == read_json(freeze(BASE / "baseline_config.json"))
    qa = protocol["qa"]
    runner_hash = sha256(freeze(ROOT / "scripts/run_soft_qa.py"))
    assert runner_hash == pilot_manifest["frozen_runner_sha256"] == inline_manifest["baseline_runner_sha256"]
    assert sha256(freeze(ROOT / "scripts/prepare_date_annotation_qa.py")) == inline_manifest["prep_script_sha256"]
    assert sha256(freeze(ROOT / "src/group_memory/phase_action_dates.py")) == inline_manifest["date_resolver_sha256"]
    agent = freeze(UPSTREAM / "prompts/hipporag_agent_system.txt").read_text().strip()
    judge = freeze(UPSTREAM / "prompts/hipporag_judge_system.txt").read_text().strip()
    assert all(sources.get(path) == digest for path, digest in inline_manifest["sources_sha256"].items()
               if path in sources)

    with httpx.Client(trust_env=False) as client:
        response = client.get(qa["base_url"].removesuffix("/v1") + "/health")
        response.raise_for_status()
    health = response.json()
    assert health["ready"] and health["model"] == qa["agent_model"] == qa["judge_model"]
    assert health["revision"] == qa["model_revision"]
    server = health["load_metrics"]["config"]
    tokenizer = AutoTokenizer.from_pretrained(ROOT / server["model_path"], local_files_only=True)

    seed_cache, methods, trace, planned = {}, {}, [], {}

    def seed(expected, archived, origin, method):
        uid = expected["uid"]
        assert "error_type" not in archived and archived["retrieved"] == expected["retrieved"]
        assert make_agent_prompt(expected) == make_agent_prompt(archived)
        assert all(archived[f"{role}_cost"]["seed"] == request_seed(qa["seed"], uid, role)
                   for role in ("agent", "judge"))
        key = pair_key(expected, archived["gold_answer"], qa, agent, judge)
        assert key == archived["cache_info"]["key"]
        value = {"outputs": {k: archived[k] for k in OUTPUT_FIELDS},
                 "origin": {"run": str(origin.relative_to(ROOT)), "method": method, "uid": uid}}
        existing = seed_cache.setdefault(key, value)
        assert value["outputs"] == existing["outputs"], f"Conflicting cached outputs for {uid}"
        return key

    for method in RETRIEVERS:
        treatment = f"{method}_inline"
        methods[method], methods[treatment] = {}, {}
        planned[method], planned[treatment] = {}, {}
        for domain in protocol["domains"]:
            fn = f"{domain}.jsonl"
            control = read_rows(freeze(pilot / f"retrieval_{method}" / fn))
            original = read_rows(freeze(pilot / f"qa_{method}" / fn))
            inline_archive = read_rows(freeze(inline / f"qa_{method}" / fn))
            assert set(control) == set(original) == {uid for uid in uids if uid.startswith(domain + "/")}
            for uid, raw in control.items():
                assert len(raw["retrieved"]) == protocol["top_k"] == 10
                original_key = seed(raw, original[uid], pilot, method)
                methods[method][uid] = raw
                planned[method][uid] = {"key": original_key, "annotations": 0}
                annotated = deepcopy(raw)
                num_added = 0
                for hit in annotated["retrieved"]:
                    text, notes = annotate_passage(hit["formatted_passage"])
                    if notes:
                        hit["formatted_passage"] = text
                        num_added += len(notes)
                        trace.append({"method": treatment, "uid": uid, "msg_node": hit["msg_node"],
                                      "rank": hit["rank"], "annotations": notes})
                key = pair_key(annotated, original[uid]["gold_answer"], qa, agent, judge)
                assert (key == original_key) == (num_added == 0)
                if uid in inline_archive:
                    assert key == seed(annotated, inline_archive[uid], inline, method)
                chat = [{"role": "system", "content": agent},
                        {"role": "user", "content": make_agent_prompt(annotated)}]
                tokens = tokenizer.apply_chat_template(chat, tokenize=True, return_dict=False,
                                                       add_generation_prompt=True,
                                                       enable_thinking=qa["enable_thinking"])
                assert len(tokens) + qa["agent_max_tokens"] <= server["max_context_tokens"]
                methods[treatment][uid] = annotated
                planned[treatment][uid] = {"key": key, "annotations": num_added, "input_tokens": len(tokens)}
    assert all(set(rows) == set(uids) for rows in methods.values())

    order = (RETRIEVERS[0], RETRIEVERS[1], f"{RETRIEVERS[0]}_inline", f"{RETRIEVERS[1]}_inline")
    seen = set(seed_cache)
    for method in order:
        for uid in uids:
            case = planned[method][uid]
            case["needs_new_pair"] = case["key"] not in seen
            seen.add(case["key"])
    new_pairs = {method: sum(case["needs_new_pair"] for case in planned[method].values()) for method in order}
    assert all(new_pairs[method] == 0 for method in RETRIEVERS)
    stage_qa(dest.parent, dest.name, {method: methods[method] for method in order}, uids, parent_split, protocol)
    metadata = dest / "baseline_metadata"
    for rel in ("baseline_config.json", "analysis/validation.json"):
        target = metadata / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(freeze(BASE / rel), target)
    with (dest / "qa_pair_cache.jsonl").open("w") as cache:
        for key, value in seed_cache.items():
            cache.write(json.dumps({"key":key, "value":value}, ensure_ascii=False) + "\n")
    write_json(dest / "annotation_trace.json", trace)
    write_json(dest / "server_health.json", health)
    manifest_path = dest / "run_manifest.json"
    manifest = read_json(manifest_path)
    manifest.update(status="prepared", prepared_at=now(), protocol_change="inline_date_annotations_only",
                    baseline_reference=str(metadata), pilot=str(pilot.relative_to(ROOT)),
                    four_case_archive=str(inline.relative_to(ROOT)), sources_sha256=sources,
                    prep_script_sha256=sha256(Path(__file__)), condition_order=order, planned=planned,
                    seeded_unique_pairs=len(seed_cache), expected_new_pairs=new_pairs)
    write_json(manifest_path, manifest)
    print(json.dumps({"cohort":len(uids), "seeded_pairs":len(seed_cache), "needed_pairs":new_pairs}), flush=True)


if __name__ == "__main__":
    main()
