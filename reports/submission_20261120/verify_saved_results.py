#!/usr/bin/env python3
"""Recount the submitted tables from saved predictions. No model or network calls."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "results"
DEV = RESULTS / "dev128_conditional_backfill_20261120_153145"
FINAL = RESULTS / "final_eval299_20261119_210500"
SHORT = RESULTS / "dev_date_binding_20261120_140848" / "pilot"
SHORT_REVIEW = RESULTS / "dev_date_binding_ai_audit_20261120_145849"
TYPES = ("abstention", "knowledge_update", "multi_hop", "temporal",
         "term_ambiguity", "user_implicit")


def data(path):
    return json.loads(path.read_text())


def indexed(path):
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    result = {row["uid"]: row for row in rows}
    assert len(result) == len(rows), path
    return result


def hash_check(directory, names):
    for name, digest in names.items():
        assert sha256((directory / name).read_bytes()).hexdigest() == digest, name


def table_uids(path):
    return re.findall(r"^\|\s((?:Finance|Technology)/[^| ]+)\s\|",path.read_text(),re.M)


def audit_dev(split):
    a, c = (indexed(DEV / f"qa_{letter}.jsonl") for letter in "AC")
    paired = indexed(DEV / "paired_per_question.jsonl")
    decisions = indexed(DEV / "decisions.jsonl")
    sample = data(DEV / "sample_manifest.json")
    summary = data(DEV / "paired_summary.json")
    freeze = data(DEV / "freeze.json")
    hash_check(DEV, data(DEV / "qa_run.json")["output_sha256"])
    hash_check(DEV, data(DEV / "retrieval_run.json")["output_sha256"])
    hash_check(DEV, freeze["prepared_sha256"])
    hash_check(DEV, summary["audit_sha256"])
    hash_check(ROOT, freeze["retrieval_sources_sha256"])
    hash_check(ROOT, freeze["qa_sources_sha256"])
    all_uids, main_uids, exposed_uids = (
        set(sample[key]) for key in ("all_uids", "main_uids", "development_exposed_uids"))
    assert all_uids == set(split["dev"]) == set(a) == set(c) == set(paired) == set(decisions)
    assert main_uids | exposed_uids == all_uids and not main_uids & exposed_uids
    assert (len(main_uids),len(exposed_uids)) == (88,40)
    assert set.union(*(set(ids) for ids in sample["exposure_by_source"].values())) == exposed_uids
    assert len(table_uids(DEV / "per_question.md")) == 128
    assert set(table_uids(DEV / "per_question.md")) == all_uids
    changed = set()
    for uid, pair in paired.items():
        for label, log in (("A", a[uid]), ("C", c[uid])):
            assert pair[label]["answer"] == log["agent"]["answer"]
            assert pair[label]["correct"] is log["correct"]
            assert pair["contexts"][label] == log["retrieved_ids"]
            assert len(set(log["retrieved_ids"]))==10
        assert pair["contexts"]["A"][:5] == pair["contexts"]["C"][:5]
        n_diff = sum(x!=y for x,y in zip(a[uid]["retrieved_ids"],c[uid]["retrieved_ids"],strict=True))
        assert n_diff == int(decisions[uid]["triggered"]) == int(pair["context_changed"])
        if n_diff:
            changed.add(uid)
            assert pair["AI_review"]["reviewer"] == "AI"
        else:
            assert pair["AI_review"] is None
            assert (a[uid]["agent_key"],a[uid]["judge_key"]) == (c[uid]["agent_key"],c[uid]["judge_key"])
    assert len(changed) == 26 and set(table_uids(DEV / "ai_changed_case_review.md")) == changed

    groups = {"main": main_uids, "full": all_uids, "exposed": exposed_uids, "changed": changed,
              "main_changed": main_uids & changed, "exposed_changed": exposed_uids & changed}
    random = np.random.default_rng(freeze["bootstrap"]["seed"])
    lines = []
    for sample_name, group in groups.items():
        for kind in ("all", *TYPES):
            subset = group if kind == "all" else {u for u in group if paired[u]["question_type"] == kind}
            result = summary["automatic"][sample_name][kind]
            assert len(subset) == result["n"]
            if not subset:
                continue
            transitions = Counter((a[u]["correct"],c[u]["correct"]) for u in subset)
            wins, losses = transitions[False,True], transitions[True,False]
            assert (losses,wins) == (result["A_only"],result["C_only"])
            assert (transitions[True,True],transitions[False,False]) == (result["both_correct"],result["both_wrong"])
            assert (sum(a[u]["correct"] for u in subset),sum(c[u]["correct"] for u in subset)) == (
                result["A_correct"],result["C_correct"])
            assert len(subset & changed) == result["triggered"] == result["changed"]
            n = len(subset)
            samples = random.multinomial(n,[losses/n,wins/n,(n-wins-losses)/n],size=freeze["bootstrap"]["replicates"])
            interval = np.quantile((samples[:,1]-samples[:,0])*100/n,[0.025,0.975])
            assert np.allclose(interval,result["paired_bootstrap_95_pp"],atol=1e-10)
        if sample_name in ("main","full","exposed"):
            lines.append({key:summary["automatic"][sample_name]["all"][key] for key in
                          ("n","A_correct","C_correct","A_only","C_only","delta_pp","paired_bootstrap_95_pp","changed")})

    changes = []
    for u in sorted(main_uids & changed):
        row = paired[u]
        original = (row["A"]["correct"],row["C"]["correct"])
        annotated = (row["AI_review"]["A_verdict"],row["AI_review"]["C_verdict"])
        if original[0]!=original[1] or annotated[0]!=annotated[1]:
            changes.append({"uid":u,"automatic":original,"AI":annotated})
    assert len(changes)==5
    assert sum(x["AI"]==("W","C") for x in changes)==3
    assert sum(x["AI"]==("C","W") for x in changes)==1
    assert [x["uid"] for x in changes if x["automatic"]==(True,False) and x["AI"]==("W","W")]==[
        "Finance/multi_hop/multi_hop_39"]
    required = (
        ("Finance/multi_hop/multi_hop_1","Msg_3651","inserted_id","2025-07-18"),
        ("Technology/multi_hop/multi_hop_13","Msg_1926","removed_id","conflict resolution"),
        ("Finance/multi_hop/multi_hop_17","Msg_19653","inserted_id","pilot flow"),
    )
    for uid, msg_id, field, answer_text in required:
        assert paired[uid][field]==msg_id and answer_text in paired[uid]["C"]["answer"]
    return lines,changes


def audit_final(split):
    expected = {"dense":84,"dense_inline":111,"reply_phase_action_date":81,
                "reply_phase_action_date_inline":107}
    final_uids = set(split["eval"])
    assert len(final_uids)==299
    rows = {condition:indexed(FINAL/f"qa_{condition}.jsonl") for condition in expected}
    for condition,count in expected.items():
        assert set(rows[condition])==final_uids
        assert sum(r["correct"] for r in rows[condition].values())==count
    control, mark = rows["dense"], rows["dense_inline"]
    counts = Counter((control[uid]["correct"],mark[uid]["correct"]) for uid in final_uids)
    assert (counts[False,True],counts[True,False]) == (44,17)
    assert tuple(sum(r["correct"] for r in cohort.values() if r["question_type"]=="temporal")
                 for cohort in (control,mark)) == (12,24)
    return expected


def main():
    split=data(ROOT/"data/splits/split_ids.json")["splits"]
    dev,moves=audit_dev(split)
    final=audit_final(split)
    short={label:sum(r["correct"] for r in indexed(SHORT/f"qa_{label}.jsonl").values()) for label in "AB"}
    assert short=={"A":14,"B":16}
    audit=data(SHORT_REVIEW/"audit_summary.json")["ai_audit"]["all"]
    assert (audit["n"],audit["A_correct"],audit["B_correct"],audit["pair_unresolved"]) == (40,13,13,2)
    print(json.dumps({"dev_main_full_exposed":dev,"main_changed_verdicts":moves,
                      "final299":final,"short_prompt_40":short,
                      "short_prompt_AI_confirmed":[13,13]},indent=2,ensure_ascii=False))


if __name__ == "__main__":
    main()
