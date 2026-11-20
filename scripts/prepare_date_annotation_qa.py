#!/usr/bin/env python3
"""Stage the four changed development cases with inline calendar annotations."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re

import httpx
from transformers import AutoTokenizer

from check_reply_pilot import BASE, stage_qa
from run_soft_qa import OUTPUT_FIELDS, make_agent_prompt, pair_key, request_seed
from group_memory.common import ROOT, UPSTREAM, now, sha256, write_json
from group_memory.phase_action_dates import WEEKDAYS, deadline_day


TIMESTAMP = re.compile(r" / timestamp=([^ /\]]+)")
RELATIVE_TIME = re.compile(
    r"https?://\S+|\b(?P<day>today|tomorrow)\b"
    r"|\bby[ \t]+(?P<weekday>" + "|".join(WEEKDAYS) + r")\b(?!['’])",
    re.I,
)


def annotate_passage(passage):
    header, separator, body = passage.partition("\n")
    stamp = TIMESTAMP.search(header)
    assert separator and stamp, "Expected the official message header and its timestamp."
    annotations = []

    def insert_date(match):
        relative = match.group("day") or match.group("weekday")
        if relative is None:
            return match.group()
        resolved = deadline_day(relative, stamp[1])
        suffix = f" ({resolved})"
        annotations.append({"expression": match.group(), "timestamp": stamp[1], "date": resolved,
                            "original_insert_offset": len(header) + len(separator) + match.end(),
                            "inserted_text": suffix})
        return match.group() + suffix

    return header + separator + RELATIVE_TIME.sub(insert_date, body), annotations


def read_json(path):
    return json.loads(path.read_text())


def read_rows(path):
    return {row["uid"]: row for row in map(json.loads, path.read_text().splitlines())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--control", required=True, type=Path, help="Completed four-case answer-prompt experiment")
    parser.add_argument("--run-dir", required=True, type=Path)
    args = parser.parse_args()
    control = args.control.resolve()
    dest = args.run_dir.resolve()
    prior = read_json(control / "run_manifest.json")
    assert prior["status"] == "complete" and prior["protocol_change"] == "answer_system_prompt_only"
    originals = read_json(control / "original_predictions.json")
    uids = prior["uids"]
    split_path = ROOT / "data/splits/split_ids.json"
    split = read_json(split_path)
    assert len(set(uids)) == 4 and set(uids) <= set(split["splits"]["dev"])
    assert len(split["splits"]["eval"]) == 299 and not set(uids).intersection(split["splits"]["eval"])
    assert sha256(control / "original_predictions.json") == prior["original_scores_file_sha256"]
    config_path = control / "baseline_config.json"
    protocol = read_json(config_path)
    assert protocol == read_json(BASE / "baseline_config.json")
    config = protocol["qa"]
    agent_path = UPSTREAM / "prompts/hipporag_agent_system.txt"
    judge_path = UPSTREAM / "prompts/hipporag_judge_system.txt"
    assert sha256(agent_path) == prior["original_answer_prompt_sha256"]
    assert sha256(judge_path) == prior["judge_prompt_sha256"]
    agent = agent_path.read_text().strip()
    judge = judge_path.read_text().strip()

    with httpx.Client(trust_env=False) as client:
        response = client.get(config["base_url"].removesuffix("/v1") + "/health")
        response.raise_for_status()
    health = response.json()
    assert health["ready"] and health["model"] == config["agent_model"] == config["judge_model"]
    assert health["revision"] == config["model_revision"]
    server = health["load_metrics"]["config"]
    tokenizer = AutoTokenizer.from_pretrained(ROOT / server["model_path"], local_files_only=True)
    source_hashes = dict(prior["sources_sha256"])
    for path in (control / "run_manifest.json", control / "original_predictions.json", config_path,
                 BASE / "analysis/validation.json", agent_path, judge_path, split_path):
        source_hashes[str(path.relative_to(ROOT))] = sha256(path)
    assert all(sha256(ROOT / path) == digest for path, digest in source_hashes.items())

    methods, planned, trace = {}, {}, []
    seen = set()
    archived_rows = {}
    for method, original in originals.items():
        published_dir = ROOT / prior["source_archive"] / f"retrieval_{method}"
        methods[method], planned[method] = {}, {}
        for domain in protocol["domains"]:
            control_file = control / f"retrieval_{method}" / f"{domain}.jsonl"
            original_retrieval = read_rows(published_dir / control_file.name)
            source_hashes[str(control_file.relative_to(ROOT))] = sha256(control_file)
            for uid, raw in read_rows(control_file).items():
                assert uid in uids and raw == original_retrieval[uid] and len(raw["retrieved"]) == protocol["top_k"]
                prediction = original[uid]
                origin = ROOT / prediction["origin"]
                if origin not in archived_rows:
                    archived_rows[origin] = read_rows(origin)
                old_row = archived_rows[origin][uid]
                assert old_row["retrieved"] == raw["retrieved"]
                assert make_agent_prompt(old_row) == make_agent_prompt(raw)
                assert all(old_row[k] == prediction[k] for k in (*OUTPUT_FIELDS, "gold_answer"))
                assert all(old_row[f"{role}_cost"]["seed"] == request_seed(config["seed"], uid, role)
                           for role in ("agent", "judge"))
                old_key = pair_key(raw, prediction["gold_answer"], config, agent, judge)
                assert old_key == prediction["pair_key"] == old_row["cache_info"]["key"]
                annotated = deepcopy(raw)
                num_added = 0
                for passage in annotated["retrieved"]:
                    original_text = passage["formatted_passage"]
                    text, notes = annotate_passage(original_text)
                    if notes:
                        num_added += len(notes)
                        passage["formatted_passage"] = text
                        trace.append({"method": method, "uid": uid, "msg_node": passage["msg_node"],
                                      "rank": passage["rank"], "annotations": notes})
                assert num_added > 0
                key = pair_key(annotated, prediction["gold_answer"], config, agent, judge)
                assert key != old_key
                chat = [{"role": "system", "content": agent},
                        {"role": "user", "content": make_agent_prompt(annotated)}]
                tokens = tokenizer.apply_chat_template(chat, tokenize=True, return_dict=False,
                                                       add_generation_prompt=True,
                                                       enable_thinking=config["enable_thinking"])
                assert len(tokens) + config["agent_max_tokens"] <= server["max_context_tokens"]
                methods[method][uid] = annotated
                planned[method][uid] = {"comparison_key": old_key, "new_key": key,
                                        "needs_new_pair": key not in seen, "input_tokens": len(tokens),
                                        "annotations": num_added}
                seen.add(key)
        assert set(methods[method]) == set(uids)

    stage_qa(dest.parent, dest.name, methods, uids, split, protocol)
    write_json(dest / "original_predictions.json", originals)
    write_json(dest / "annotation_trace.json", trace)
    write_json(dest / "server_health.json", health)
    manifest_path = dest / "run_manifest.json"
    manifest = read_json(manifest_path)
    manifest.update(status="prepared", prepared_at=now(), protocol_change="inline_date_annotations_only",
                    control=str(control.relative_to(ROOT)), source_archive=prior["source_archive"],
                    uids=uids, sources_sha256=source_hashes, planned=planned,
                    expected_new_pairs=len(seen),
                    prep_script_sha256=sha256(Path(__file__)),
                    baseline_runner_sha256=sha256(ROOT / "scripts/run_soft_qa.py"),
                    date_resolver_sha256=sha256(ROOT / "src/group_memory/phase_action_dates.py"))
    write_json(manifest_path, manifest)
    print(f"{dest.relative_to(ROOT)}: {len(seen)} unique annotated inputs, four development questions.")


if __name__ == "__main__":
    main()
