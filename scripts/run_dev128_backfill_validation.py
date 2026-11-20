#!/usr/bin/env python3
"""Validate the frozen single replacement on all 128 development questions."""
import argparse
from collections import Counter
from dataclasses import asdict
import fcntl
import json
from pathlib import Path
import shlex
import sys
import time

import httpx
from openai import OpenAI

from group_memory.common import ROOT, conversation_path, now, official_modules, sha256, upstream_commit, write_json
from group_memory.conditional_backfill import Message, choose
from group_memory.soft_rerank import SoftReranker
from prepare_date_annotation_qa import annotate_passage, read_json
from rejudge_qa32_outer_brackets import drop_outer_brackets
from run_conditional_backfill import AUDIT, DOMAINS, PILOT, RANKS, RESULTS, SPLIT, checked_dev, rows, write_rows
from run_dev_date_binding import (BASE, INLINE, REJUDGE, TRANSFORM, answer_request, judge_request,
                                  frozen_sources, load_inputs, output_from, safe_call, verify_hashes)
from run_final_eval299 import open_progress, request_hash
from run_qa import make_agent_prompt


PILOT29 = RESULTS / "dev_conditional_backfill_20261120_151947"


def command():
    return shlex.join([sys.executable, *sys.argv])


def prior_exposure():
    sources = {
        "offline_29": PILOT29 / "selection_uids.json",
        "QA_8": PILOT29 / "qa/plan.json",
        "candidate_support_rank_cases": AUDIT / "candidate_support_ranks.jsonl",
        "AI_review_used_for_rule_design": AUDIT / "all_40_audit.jsonl",
    }
    by_source = {
        "offline_29": set(read_json(sources["offline_29"])),
        "QA_8": {x["uid"] for x in read_json(sources["QA_8"])["plan"]},
        "candidate_support_rank_cases": set(rows(sources["candidate_support_rank_cases"])),
        "AI_review_used_for_rule_design": set(rows(sources["AI_review_used_for_rule_design"])),
    }
    assert len(by_source["offline_29"]) == 29 and len(by_source["QA_8"]) == 8
    assert by_source["QA_8"] <= by_source["offline_29"] == set(rows(PILOT29 / "decisions.jsonl"))
    assert len(by_source["AI_review_used_for_rule_design"]) == 40
    return sources, by_source


def freeze(run):
    historical_freeze = read_json(PILOT29 / "freeze.json")
    verify_hashes(ROOT, historical_freeze["retrieval_inputs_sha256"])
    verify_hashes(PILOT29, historical_freeze["run_inputs_sha256"])
    verify_hashes(PILOT29, read_json(PILOT29 / "retrieval_run.json")["output_sha256"])
    assert read_json(PILOT29/"offline_summary.json")["gate_met"]
    config = read_json(PILOT29 / "config.json")
    split = read_json(SPLIT)
    assert split["upstream_commit"] == upstream_commit()
    uids = split["splits"]["dev"]
    checked_dev(uids)
    assert len(uids) == 128
    exposure_sources, by_source = prior_exposure()
    seen = set.union(*by_source.values())
    assert seen <= set(uids)
    protocol = read_json(PILOT / "baseline_config.json")
    prior_manifest = read_json(PILOT / "run_manifest.json")
    assert prior_manifest["judge_answer_transform"] == TRANSFORM
    for p in ("baseline_config.json", "agent_system.txt", "judge_system.txt"):
        assert sha256(PILOT/p) == prior_manifest["prepared_sha256"][p]
    qa_support_files, temperature = frozen_sources()
    assert temperature == prior_manifest["temperature"] == 0.2
    assert protocol == read_json(BASE / "baseline_config.json")
    labels = read_json(PILOT29 / "evaluation_labels.json")
    run.mkdir(parents=True)
    write_json(run/"sample_manifest.json", {
        "frozen_at": now(), "split": "dev", "all_uids": uids,
        "main_uids": [u for u in uids if u not in seen], "development_exposed_uids": [u for u in uids if u in seen],
        "exposure_by_source": {k: sorted(values) for k, values in by_source.items()},
        "exposure_reason_by_uid": {u: [k for k, values in by_source.items() if u in values] for u in uids if u in seen},
        "previously_sufficient_controls": [u for u, label in labels.items() if label["cohort"] == "control"],
        "notes": "Exclude all 40 prior AI-audited design inputs conservatively, as well as exact offline/QA and support-case IDs. "
                 "Historical baseline inference alone is not design exposure.",
    })
    for name, value in (("selection_uids.json",uids),("config.json",config),("baseline_config.json",protocol)):
        write_json(run/name,value)
    for role in ("agent","judge"):
        (run/f"{role}_system.txt").write_bytes((PILOT/f"{role}_system.txt").read_bytes())
    freeze_files = [Path(__file__).resolve(), PILOT29/"freeze.json", PILOT29/"config.json", PILOT29/"commands.txt",
                    PILOT29/"decision.md", PILOT29/"paired_retrieval_review.jsonl", PILOT29/"qa/paired_qa_review.jsonl",
                    PILOT29/"decisions.jsonl", PILOT29/"context_A.jsonl", PILOT29/"context_C.jsonl",
                    *[ROOT/x for x in historical_freeze["retrieval_inputs_sha256"]],
                    *exposure_sources.values(), PILOT29/"evaluation_labels.json"]
    qa_files = [*qa_support_files, PILOT/"baseline_config.json", PILOT/"server_health.json",
                PILOT/"run_manifest.json", PILOT/"agent_system.txt", PILOT/"judge_system.txt",
                PILOT/"qa_A.jsonl", PILOT.parent/"smoke/qa_A.jsonl", PILOT29/"qa/qa_A.jsonl",
                PILOT29/"qa/qa_C.jsonl", PILOT29/"qa/plan.json", BASE/"run_manifest.json",
                BASE/"baseline_config.json", BASE/"analysis/validation.json",
                INLINE/"run_manifest.json", REJUDGE/"run_manifest.json", REJUDGE/"judge_cache.jsonl",
                REJUDGE/"paired_results.json", ROOT/"scripts/run_dev_date_binding.py",
                ROOT/"scripts/run_final_eval299.py", ROOT/"scripts/rejudge_qa32_outer_brackets.py"]
    for domain in DOMAINS:
        for base, branch in ((BASE,"qa_dense"),(BASE,"retrieval_dense"),
                             (INLINE,"retrieval_dense_inline"),(INLINE,"qa_dense_inline")):
            qa_files.append(base/branch/f"{domain}.jsonl")
    hashes = lambda files: {str(p.relative_to(ROOT)):sha256(p) for p in files}
    prepared = ("sample_manifest.json","selection_uids.json","config.json","baseline_config.json","agent_system.txt","judge_system.txt")
    write_json(run/"freeze.json", {"frozen_at":now(), "command":command(), "upstream_commit":upstream_commit(),
               "temperature":temperature, "date_binding_prompt":False, "judge_answer_transform":TRANSFORM,
               "bootstrap":{"replicates":20000,"seed":42128,"level":0.95,"resampling":"paired UIDs within each reported row"},
               "decision_protocol":"Require positive reviewed main net with directly attributable evidence benefit "
                                   "and no material decline in abstention or previously sufficient context.",
               "retrieval_sources_sha256":hashes(freeze_files), "qa_sources_sha256":hashes(qa_files),
               "prepared_sha256":{name:sha256(run/name) for name in prepared}})
    print(f"Frozen {len(uids)} dev; main {len(uids)-len(seen)}, exposed {len(seen)}.",flush=True)


def retrieve(run):
    frozen=read_json(run/"freeze.json")
    verify_hashes(ROOT,frozen["retrieval_sources_sha256"])
    for name in ("selection_uids.json","config.json"):
        assert sha256(run/name)==frozen["prepared_sha256"][name]
    config=read_json(run/"config.json")
    uids=read_json(run/"selection_uids.json")
    checked_dev(uids)
    assert len(uids)==128
    official,_=official_modules()
    archived29=rows(PILOT29/"decisions.jsonl")
    prior={c:rows(PILOT29/f"context_{c}.jsonl") for c in "AC"}
    decisions={}
    contexts={c:{} for c in "AC"}
    start=time.perf_counter()
    for domain in DOMAINS:
        source=official.load_conversation_messages(str(conversation_path(domain)))
        scope=SoftReranker(source)
        lookup={m["msg_node"]:m for m in source}
        archive=rows(RANKS/f"{domain}.jsonl")
        assert set(archive)=={u for u in uids if u.startswith(domain+"/")}
        for uid, row in archive.items():
            candidates=sorted(row["candidate_pool"],key=lambda hit:hit["e5_rank_in_base_pool"])
            assert [hit["e5_rank_in_base_pool"] for hit in candidates]==list(range(1,101))
            raw=[lookup[hit["msg_node"]] for hit in candidates]
            ranked=[Message(m["msg_node"], m["content"], m["_channel"], m["phase_name"],
                            m.get("author") or "", m.get("role") or "", m["timestamp"]) for m in raw]
            assert len({m.msg_node for m in ranked})==100
            a=list(range(10))
            c,trace=choose(row["question"],row.get("asking_user_id"),ranked,scope,config)
            changed=[i for i,(x,y) in enumerate(zip(a,c,strict=True),1) if x!=y]
            assert len(c)==len(set(c))==10 and c[:5]==a[:5]
            assert changed==([trace["slot"]] if "slot" in trace else [])
            if changed: assert 6<=changed[0]<=10 and 11<=trace["incoming_rank"]<=100
            for condition,indices in zip("AC",(a,c),strict=True):
                hits=[{"rank":pos,"original_e5_rank":index+1,"msg_node":ranked[index].msg_node,
                       "formatted_passage":annotate_passage(official.format_retrieved_message(raw[index]))[0]}
                      for pos,index in enumerate(indices,1)]
                contexts[condition][uid]={"uid":uid,"domain":domain,"question":row["question"],
                                          "asking_user_id":row.get("asking_user_id"),"retrieved":hits}
            ids={k:[hit["msg_node"] for hit in contexts[k][uid]["retrieved"]] for k in "AC"}
            assert ids["A"]==[hit["msg_node"] for hit in row["retrieved"]]
            decisions[uid]={"uid":uid,"triggered":bool(changed),"context_changed":ids["A"]!=ids["C"],
                            "slot":trace.get("slot"),"removed_id":trace.get("outgoing"),"removed_rank":trace.get("slot"),
                            "inserted_id":trace.get("incoming"),"inserted_rank":trace.get("incoming_rank"),
                            "reason":trace["reason"],"feature_trace":trace,"contexts":ids,
                            "candidate_fingerprint":row["candidate_fingerprint"]}
            if uid in archived29:
                old=archived29[uid]
                assert trace==old["feature_trace"] and old["triggered"]==bool(changed)
                assert all(ids[k]==old["contexts"][k] and
                           contexts[k][uid]==prior[k][uid] for k in "AC")
    assert len(archived29)==29 and set(archived29)<=set(decisions)==set(uids)
    for k in "AC":
        write_rows(run/f"context_{k}.jsonl",(contexts[k][u] for u in uids))
    write_rows(run/"decisions.jsonl",(decisions[u] for u in uids))
    write_json(run/"retrieval_run.json", {"command":command(),"completed_at":now(),"question_count":len(decisions),
               "triggered":sum(d["triggered"] for d in decisions.values()),
               "prior_reproduction_cases":29, "prior_reproduction_changed":sum(d["triggered"] for d in archived29.values()),
               "wall_seconds":time.perf_counter()-start,
               "output_sha256":{p:sha256(run/p) for p in ("context_A.jsonl","context_C.jsonl","decisions.jsonl")}})
    print("All 29 prior decisions and rendered contexts reproduced.",flush=True)


def prepare_qa(run):
    frozen=read_json(run/"freeze.json")
    verify_hashes(ROOT,frozen["qa_sources_sha256"])
    verify_hashes(run,frozen["prepared_sha256"])
    verify_hashes(run,read_json(run/"retrieval_run.json")["output_sha256"])
    protocol=read_json(run/"baseline_config.json")
    qa=protocol["qa"]
    revision=qa["model_revision"]
    agent,judge=((run/f"{role}_system.txt").read_text().strip() for role in ("agent","judge"))
    temperature=frozen["temperature"]
    official,_=official_modules()
    inputs,_,past=load_inputs(protocol,agent,judge)
    a,c=(rows(run/f"context_{k}.jsonl") for k in "AC")
    order=read_json(run/"selection_uids.json")
    assert set(a)==set(c)==set(inputs)==set(order)
    plan={}
    for uid in order:
        assert make_agent_prompt(a[uid])==make_agent_prompt(inputs[uid])
        ar=answer_request(qa,temperature,agent,a[uid])
        cr=answer_request(qa,temperature,agent,c[uid])
        plan[uid]={"uid":uid,"A_key":request_hash(ar,revision),"C_key":request_hash(cr,revision),
                   "context_changed":ar!=cr,"question_type":inputs[uid]["question_type"],
                   "reference_answer":inputs[uid]["gold_answer"]}
    seeds={}
    collisions=[]
    def put(key,uid,role,result,origin):
        old=seeds.get(key)
        if old is None:
            seeds[key]={"key":key,"uid":uid,"role":role,"result":result,"origin":origin}
        else:
            assert (uid,role)==(old["uid"],old["role"])
            if old["result"]["answer"]!=result["answer"]:
                collisions.append({"key":key,"uid":uid,"role":role,"retained":old["origin"],"other":origin})

    for folder, condition in ((PILOT,"A"),(PILOT.parent/"smoke","A"),(PILOT29/"qa","A"),(PILOT29/"qa","C")):
        path=folder/f"qa_{condition}.jsonl"
        for uid,row in rows(path).items():
            match=plan[uid]
            if row["agent_key"]!=match[f"{condition}_key"]:
                continue
            gold=row.get("gold_answer",row.get("reference_answer"))
            assert gold==match["reference_answer"]
            request=judge_request(qa,temperature,judge,a[uid],gold,drop_outer_brackets(row["agent"]["answer"]))
            assert request_hash(request,revision)==row["judge_key"]
            assert official.parse_judgment(row["judge"]["answer"]) is row["correct"]
            for role in ("agent","judge"):
                put(row[f"{role}_key"],uid,role,row[role],str(path.relative_to(ROOT)))

    for uid,(old,special,path) in past.items():
        if "error_type" in old:
            continue
        subject=a[uid]
        ar=answer_request(qa,temperature,agent,subject)
        assert old["agent_cost"]["seed"]==ar["seed"]
        put(plan[uid]["A_key"],uid,"agent",output_from(old,"agent"),str(path.relative_to(ROOT)))
        normalized=drop_outer_brackets(old["agent_answer"])
        request=judge_request(qa,temperature,judge,subject,plan[uid]["reference_answer"],normalized)
        jkey=request_hash(request,revision)
        if special is not None:
            assert special["key"]==jkey and special["cost"]["seed"]==request["seed"]
            score={"raw_output":special["raw_judge_output"],"reasoning":special["judge_reasoning"],
                   "answer":special["judge_answer"],"cost":special["cost"]}
            put(jkey,uid,"judge",score,str((REJUDGE/"judge_cache.jsonl").relative_to(ROOT)))
        elif normalized==old["agent_answer"]:
            assert old["judge_cost"]["seed"]==request["seed"]
            put(jkey,uid,"judge",output_from(old,"judge"),str(path.relative_to(ROOT)))
    keys={r[f"{c}_key"] for r in plan.values() for c in "AC"}
    write_rows(run/"qa_plan.jsonl",(plan[uid] for uid in order))
    write_rows(run/"replay_seeds.jsonl",seeds.values())
    write_json(run/"qa_prepare.json",{"command":command(),"completed_at":now(),"seed_counts":dict(Counter(x["role"] for x in seeds.values())),
               "source_disagreements":collisions,"unique_answer_requests":len(keys),"new_answers_expected":len(keys-set(seeds)),
               "output_sha256":{p:sha256(run/p) for p in ("qa_plan.jsonl","replay_seeds.jsonl")}})
    print(f"{len(keys)} unique answers, {len(keys-set(seeds))} new; source conflicts {len(collisions)}",flush=True)


def run_qa(run):
    frozen=read_json(run/"freeze.json")
    verify_hashes(run,frozen["prepared_sha256"])
    verify_hashes(run,read_json(run/"qa_prepare.json")["output_sha256"])
    verify_hashes(run,read_json(run/"retrieval_run.json")["output_sha256"])
    qa=read_json(run/"baseline_config.json")["qa"]
    assert qa["base_url"]=="http://127.0.0.1:8012/v1"
    revision=qa["model_revision"]
    temp=frozen["temperature"]
    agent,judge=((run/f"{role}_system.txt").read_text().strip() for role in ("agent","judge"))
    official,_=official_modules()
    plan=rows(run/"qa_plan.jsonl")
    checked_dev(list(plan))
    assert len(plan)==128
    contexts={c:rows(run/f"context_{c}.jsonl") for c in "AC"}
    start=time.perf_counter()
    with (run/"qa.lock").open("w") as lock, httpx.Client(trust_env=False) as http, open_progress(run/"qa.sqlite3") as db:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        response=http.get(qa["base_url"].removesuffix("/v1")+"/health")
        response.raise_for_status()
        health=response.json()
        old=read_json(PILOT/"server_health.json")
        assert health["ready"] and health["model"]==qa["agent_model"]==qa["judge_model"]
        assert health["revision"]==revision
        assert all(health["load_metrics"][k]==old["load_metrics"][k] for k in ("config","packages"))
        write_json(run/"server_health.json",health)
        with db:
            for row in map(json.loads,(run/"replay_seeds.jsonl").read_text().splitlines()):
                db.execute("INSERT OR IGNORE INTO responses VALUES (?, ?, ?, ?, ?)",
                           (row["key"],row["role"],row["uid"],row["origin"],json.dumps(row["result"],ensure_ascii=False)))
        client=OpenAI(base_url=qa["base_url"],api_key="local-not-a-secret",timeout=120,max_retries=0,http_client=http)
        done=set(db.execute("SELECT condition,uid FROM predictions"))
        assert all(c in "AC" and uid in plan for c,uid in done)
        for step,(uid,case) in enumerate(plan.items(),1):
            for cond in "AC":
                if (cond,uid) in done:
                    continue
                record=contexts[cond][uid]
                request=answer_request(qa,temp,agent,record)
                assert request_hash(request,revision)==case[f"{cond}_key"]
                key,answer,_=safe_call(db,client,request,revision,"agent",uid,cond,official,run)
                normalized=drop_outer_brackets(answer["answer"])
                request=judge_request(qa,temp,judge,record,case["reference_answer"],normalized)
                jkey,score,_=safe_call(db,client,request,revision,"judge",uid,cond,official,run)
                parsed=official.parse_judgment(score["answer"])
                origin={role:db.execute("SELECT origin_condition FROM responses WHERE key=?",(k,)).fetchone()[0]
                        for role,k in (("agent",key),("judge",jkey))}
                output={"uid":uid,"condition":cond,"domain":record["domain"],"question_type":case["question_type"],
                        "question":record["question"],"reference_answer":case["reference_answer"],
                        "retrieved_ids":[m["msg_node"] for m in record["retrieved"]],
                        "agent":answer,"judge":score,"judge_input_answer":normalized,
                        "correct":parsed is True,"judge_parse_unclear":parsed is None,
                        "agent_key":key,"judge_key":jkey,"origins":origin}
                with db:
                    db.execute("INSERT INTO predictions VALUES (?, ?, ?, ?, ?)",
                               (cond,uid,key,jkey,json.dumps(output,ensure_ascii=False)))
            print(f"{step}/128 {uid}",flush=True)
        assert db.execute("SELECT count(*) FROM predictions").fetchone()[0]==256
        for cond in "AC":
            table=dict(db.execute("SELECT uid,result FROM predictions WHERE condition=?",(cond,)))
            write_rows(run/f"qa_{cond}.jsonl",(json.loads(table[u]) for u in plan))
        actual=[(role,json.loads(value)["cost"]) for role,value in db.execute(
            "SELECT role,result FROM responses WHERE origin_condition IN ('A','C')")]
        db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    write_json(run/"qa_run.json",{"command":command(),"completed_at":now(),"predictions":256,
               "new_calls":dict(Counter(role for role,_ in actual)),"logical_requests_replayed":512-len(actual),
               "input_tokens":sum(cost["input_tokens"] for _,cost in actual),
               "output_tokens":sum(cost["output_tokens"] for _,cost in actual),
               "model_mlx_peak_bytes":max((cost["server"].get("mlx_peak_allocated_bytes",0) for _,cost in actual),default=0),
               "last_invocation_wall_seconds":time.perf_counter()-start,"held_out_questions_run":0,
               "output_sha256":{p:sha256(run/p) for p in ("qa_A.jsonl","qa_C.jsonl")}})


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",choices=("freeze","retrieve","prepare-qa","run"))
    parser.add_argument("--run-dir",type=Path,required=True)
    args=parser.parse_args()
    {"freeze":freeze,"retrieve":retrieve,"prepare-qa":prepare_qa,"run":run_qa}[args.stage](args.run_dir.resolve())
