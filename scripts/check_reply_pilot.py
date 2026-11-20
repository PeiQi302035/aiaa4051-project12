#!/usr/bin/env python3
"""Check comparable reply-pilot inputs and prepare fixed dev-only QA cohorts."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import random
import statistics
import sys

from transformers import AutoTokenizer

from group_memory.common import ROOT, UPSTREAM, write_json, sha256
from run_qa import make_agent_prompt
from run_soft_qa import pair_key
from summarize_soft_results import records, write_csv

BASE = ROOT / "results/dev128_20261116"
SOFT = ROOT / "results/soft_rerank_20261118"


def sample_cohort(rows, size, seed):
    strata = defaultdict(list)
    for uid, row in sorted(rows.items()):
        strata[row["domain"], row["question_type"]].append(uid)
    rng = random.Random(seed)
    sizes = dict.fromkeys(strata, 1)
    for _ in range(size - len(strata)):
        largest = max((s for s in strata if sizes[s] < len(strata[s])),
                      key=lambda s: (len(strata[s]) / (sizes[s] + 1), s))
        sizes[largest] += 1
    return [uid for key in sorted(strata) for uid in rng.sample(strata[key], sizes[key])], {
        "/".join(s): {"eligible": len(strata[s]), "sampled": sizes[s]} for s in sorted(strata)
    }


def stage_qa(run, stage, methods, ids, split, protocol):
    output = run / stage
    output.mkdir()
    assert set(ids) <= set(split["splits"]["dev"])
    write_json(output / "split_ids.json", {**split, "splits": {**split["splits"], "dev": sorted(ids)},
                                          "counts": {"dev": len(ids), "eval": len(split["splits"]["eval"])},
                                          "parent_split_sha256": sha256(ROOT / "data/splits/split_ids.json")})
    write_json(output / "baseline_config.json", protocol)
    write_json(output / "run_manifest.json", {"split": "dev_subset", "baseline_reference": str(BASE),
                                             "question_count": len(ids), "held_out_questions_run": 0})
    commands = []
    for method, by_uid in methods.items():
        dest = output / f"retrieval_{method}"
        dest.mkdir()
        for domain in protocol["domains"]:
            with (dest / f"{domain}.jsonl").open("w") as out:
                for uid in ids:
                    r = by_uid[uid]
                    if r["domain"] == domain:
                        out.write(json.dumps(r, ensure_ascii=False) + "\n")
        rel = output.relative_to(ROOT)
        commands.append(
            f".venv-mlx/bin/python scripts/measure_command.py --output {rel}/{method}_qa_resources.json "
            f"--log {rel}/{method}_qa.log -- .venv/bin/python scripts/run_soft_qa.py --run-dir {rel} --variant {method}"
        )
    (output / "commands.txt").write_text("\n".join(commands) + "\n")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", required=True, type=Path)
    args = parser.parse_args()
    run = args.run_dir.resolve()
    config = json.loads((run / "method_config.json").read_text())
    protocol = json.loads((run / "baseline_config.json").read_text())
    split = json.loads((ROOT / "data/splits/split_ids.json").read_text())
    assert len(split["splits"]["dev"]) == 128
    dev = set(split["splits"]["dev"])
    assert not dev.intersection(split["splits"]["eval"])
    methods = {m: records(run / f"retrieval_{m}") for m in config["conditions"]}
    old = records(BASE / "qa_dense")
    system = (UPSTREAM / "prompts/hipporag_agent_system.txt").read_text().strip()
    judge = (UPSTREAM / "prompts/hipporag_judge_system.txt").read_text().strip()
    server = json.loads((ROOT / "configs/local_mlx_server.json").read_text())
    tok = AutoTokenizer.from_pretrained(ROOT / server["model_path"], local_files_only=True)

    def tokens(row):
        messages = [{"role": "system", "content": system}, {"role": "user", "content": make_agent_prompt(row)}]
        encoded = tok.apply_chat_template(messages, tokenize=True, add_generation_prompt=True,
                                          enable_thinking=protocol["qa"]["enable_thinking"])
        input_ids = encoded["input_ids"] if hasattr(encoded, "get") else encoded
        if len(input_ids) and isinstance(input_ids[0], list):
            input_ids = input_ids[0]
        assert len(input_ids) > 0 and isinstance(input_ids[0], int)
        return len(input_ids)

    support_path = BASE / "analysis/field_probe_inputs.json"
    support = json.loads(support_path.read_text())["verified_support_ids_for_scoring_only"]
    assert len(support) == 36 and set(support) <= dev and all(support.values())
    pilot_ids, strata = sample_cohort(methods["dense"], config["planned_qa_sample_size"], config["seed"])
    smoke_ids = json.loads((ROOT / "data/splits/smoke10_ids.json").read_text())["ids"]
    max_context = server["max_context_tokens"]
    rates, diagnostics, token_rows = {}, [], []
    known_keys = {pair_key(r, r["gold_answer"], protocol["qa"], system, judge)
                  for m in ("dense", "bm25") for r in records(BASE / f"qa_{m}").values()}
    known_keys.update(json.loads(line)["key"] for line in (SOFT / "qa_pair_cache.jsonl").read_text().splitlines())
    pilot_exact_cache = []
    for method, rows in methods.items():
        assert set(rows) == dev
        lengths = []
        counter = Counter()
        for uid, row in sorted(rows.items()):
            assert "gold_answer" not in row and "answer" not in row
            baseline = methods["dense"][uid]
            base_context = make_agent_prompt(baseline)
            match = make_agent_prompt(row) == base_context
            if method == "dense":
                assert base_context == make_agent_prompt(old[uid]), uid
            if method == "same_pool_content":
                assert row["candidate_fingerprint"] == methods["reply"][uid]["candidate_fingerprint"]
                assert match, uid
            n = tokens(row)
            if match:
                assert n == old[uid]["agent_cost"]["input_tokens"], uid
            assert n + protocol["qa"]["agent_max_tokens"] <= max_context, (method, uid, n)
            lengths.append(n)
            token_rows.append({"uid": uid, "method": method, "agent_input_tokens": n,
                               "changed_vs_e5": not match, "pilot32": uid in pilot_ids, "smoke10": uid in smoke_ids})
            counter["changed"] += not match
            counter["changed_pilot32"] += not match and uid in pilot_ids
            counter["changed_smoke10"] += not match and uid in smoke_ids
            if uid in pilot_ids:
                key = pair_key(row, old[uid]["gold_answer"], protocol["qa"], system, judge)
                counter["pilot_pairs_needing_new_calls_after_prior_methods"] += key not in known_keys
                known_keys.add(key)
                pilot_exact_cache.append({"uid": uid, "method": method, "key": key})
            if uid not in support:
                continue
            verified = set(support[uid])
            picked = [h["msg_node"] for h in row["retrieved"]]
            base_picked = {h["msg_node"] for h in baseline["retrieved"]}
            pool = {c["msg_node"] for c in row["candidate_pool"]}
            before, after = verified & base_picked, verified & set(picked)
            counter["candidate_hit_questions"] += bool(verified & pool)
            counter["selected_hit_questions"] += bool(after)
            counter["any_hit_gains"] += bool(after) and not before
            counter["any_hit_losses"] += bool(before) and not after
            counter["individual_ids_added"] += len(after - before)
            counter["individual_ids_removed"] += len(before - after)
            diagnostics.append({"uid": uid, "method": method, "known_support_ids": sorted(verified),
                                "selected_before": sorted(before), "selected_after": sorted(after),
                                "candidate_hits": sorted(verified & pool), "replacements": row["replacements"]})
        ordered = sorted(lengths)
        rates[method] = {**dict(counter), "agent_input_tokens": {"min": ordered[0], "median": statistics.median(ordered),
                                                               "p95": ordered[121], "max": ordered[-1]}}
    write_csv(run / "token_preflight.csv", token_rows)
    write_json(run / "preflight_summary.json", {"tokenizer_validated": "all 128 E5 counts agree with archived API counts",
                                               "rates": rates, "max_context": max_context, "agent_output_reserve": 512,
                                               "new_chat_calls": 0, "held_out_questions_run": 0,
                                               "support_diagnostic_denominator": len(support),
                                               "support_diagnostic_note": "Purposeful previously reviewed assistant subset, incomplete supports. Not Recall, evidence sufficiency, or a QA result."})
    write_json(run / "known_support_diagnostic.json", {"support_file_sha256": sha256(support_path), "rows": diagnostics})
    write_json(run / "pilot32_sample.json", {"uid": pilot_ids, "seed": config["seed"], "strata": strata,
                                          "input_keys": pilot_exact_cache, "status": "planned_waiting_for_evidence_review"})
    stage_qa(run, "smoke10_replay", {"dense": methods["dense"], "same_pool_content": methods["same_pool_content"]},
             smoke_ids, split, protocol)
    stage_qa(run, "qa_pilot32", methods, pilot_ids, split, protocol)
    print(json.dumps(rates, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
