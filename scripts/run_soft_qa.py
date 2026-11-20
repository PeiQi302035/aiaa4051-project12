#!/usr/bin/env python3
"""Evaluate one condition, replaying only byte-equivalent seeded model inputs.

Actual incremental cost and replay-equivalent historical cost are kept separate.
Reference answers are used here for judge evaluation, never by the retriever.
"""
import argparse
import copy
import hashlib
import json
import sys
import time
from pathlib import Path

import httpx
from openai import OpenAI

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from group_memory.common import ROOT, UPSTREAM, now, official_modules, questions_for, sha256, write_json
from run_qa import make_agent_prompt


def request_seed(base, uid, role):
    return int.from_bytes(hashlib.sha256(f"{base}:{uid}:{role}".encode()).digest()[:4], "big") % (2**31)


def pair_key(record, gold, config, agent_system, judge_system):
    protocol = {k:config[k] for k in ["agent_model","judge_model","enable_thinking","agent_max_tokens","judge_max_tokens","model_revision","seed"]}
    payload = {"protocol":protocol,"temperature":0.2,"agent_system":agent_system,"agent_prompt":make_agent_prompt(record),
               "judge_system":judge_system,"gold_for_judge_only":gold,
               "agent_seed":request_seed(config["seed"],record["uid"],"agent"),"judge_seed":request_seed(config["seed"],record["uid"],"judge")}
    return hashlib.sha256(json.dumps(payload,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()


OUTPUT_FIELDS = ["agent_reasoning","agent_answer","judge_reasoning","judge_answer","correct","agent_cost","judge_cost"]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir",type=Path,required=True)
    parser.add_argument("--variant",required=True)
    args=parser.parse_args()
    run=args.run_dir
    manifest=json.loads((run/"run_manifest.json").read_text())
    ref=Path(manifest["baseline_reference"])
    frozen=json.loads((run/"baseline_config.json").read_text())
    config=frozen["qa"]
    assert frozen==json.loads((ref/"baseline_config.json").read_text())
    official,_=official_modules()
    agent_system=(UPSTREAM/"prompts/hipporag_agent_system.txt").read_text().strip()
    judge_system=(UPSTREAM/"prompts/hipporag_judge_system.txt").read_text().strip()
    client=OpenAI(base_url=config["base_url"],api_key="local-not-a-secret",timeout=120,max_retries=0,http_client=httpx.Client(trust_env=False))
    served=[m.id for m in client.models.list().data]
    assert config["agent_model"] in served and config["judge_model"] in served
    cache={}
    validation=json.loads((ref/"analysis/validation.json").read_text())
    for path,digest in validation["baseline_code_sha256"].items():
        assert sha256(ROOT/path)==digest,f"Baseline compatibility changed: {path}"
    for method in ["bm25","dense"]:
        for path in sorted((ref/f"qa_{method}").glob("*.jsonl")):
            for record in map(json.loads,path.read_text().splitlines()):
                if "error_type" in record:
                    continue
                assert all(record[f"{role}_cost"]["seed"]==request_seed(config["seed"],record["uid"],role) for role in ["agent","judge"])
                key=pair_key(record,record["gold_answer"],config,agent_system,judge_system)
                cache.setdefault(key,{"outputs":{k:record[k] for k in OUTPUT_FIELDS},
                                      "origin":{"run":str(ref),"method":method,"uid":record["uid"]}})
    cache_path=run/"qa_pair_cache.jsonl"
    if cache_path.exists():
        for row in map(json.loads,cache_path.read_text().splitlines()):
            cache.setdefault(row["key"],row["value"])
    output=run/f"qa_{args.variant}"
    output.mkdir(exist_ok=True)
    summary={"stage":"development_qa_cached_counterfactuals","created_at":now(),"method":args.variant,"total":0,"correct":0,
             "categories":{},"api_failures":0,"judge_unclear":0,"agent_truncated":0,"judge_truncated":0,
             "reused_pairs":0,"new_pairs":0,"actual_new_api_calls":0,"logical_api_calls":0,
             "logical_model_seconds_from_observed_calls":0.0,"actual_new_model_seconds":0.0,
             "logical_input_tokens":0,"logical_output_tokens":0,"actual_new_input_tokens":0,"actual_new_output_tokens":0,
             "logical_peak_mlx_bytes_including_replay_sources":0,"executed_peak_mlx_bytes":0,
             "timing_note":"Replay-equivalent seconds/memory use source request measurements, not a fresh uncached benchmark; actual wall time is separately measured."}
    dev=set(json.loads((run/"split_ids.json").read_text())["splits"]["dev"])
    seen=set()
    started=time.perf_counter()

    def complete(model,system,prompt,limit,seed):
        t=time.perf_counter()
        response=client.chat.completions.create(model=model,messages=[{"role":"system","content":system},{"role":"user","content":prompt}],
                    max_tokens=limit,temperature=0.2,seed=seed,extra_body={"chat_template_kwargs":{"enable_thinking":config["enable_thinking"]}})
        usage=response.usage
        cost={"seconds":time.perf_counter()-t,"input_tokens":usage.prompt_tokens if usage else 0,
              "output_tokens":usage.completion_tokens if usage else 0,"finish_reason":response.choices[0].finish_reason,
              "seed":seed,"server":response.model_dump().get("x_metrics",{})}
        summary["actual_new_api_calls"]+=1
        return response.choices[0].message.content or "",cost

    for domain in frozen["domains"]:
        questions={q["uid"]:q for q in questions_for(domain)}
        with (output/f"{domain}.jsonl").open("w") as out,cache_path.open("a") as cache_file:
            for record in map(json.loads,(run/f"retrieval_{args.variant}/{domain}.jsonl").read_text().splitlines()):
                assert record["uid"] in dev and record["uid"] not in seen
                seen.add(record["uid"])
                q=questions[record["uid"]]
                assert record["question"]==q["question"]
                row={**record,"gold_answer":q["answer"],"agent_answer":"","judge_answer":"","correct":False}
                t=time.perf_counter()
                key=pair_key(record,q["answer"],config,agent_system,judge_system)
                reused=key in cache
                if reused:
                    row.update(copy.deepcopy(cache[key]["outputs"]))
                    origin=cache[key]["origin"]
                    summary["reused_pairs"]+=1
                else:
                    origin={"run":str(run),"method":args.variant,"uid":record["uid"]}
                    summary["new_pairs"]+=1
                    try:
                        text,row["agent_cost"]=complete(config["agent_model"],agent_system,make_agent_prompt(record),config["agent_max_tokens"],request_seed(config["seed"],record["uid"],"agent"))
                        row["agent_reasoning"],row["agent_answer"]=official.split_reasoning_and_final(text)
                        prompt=f"Question:\n{q['question']}\n\nGold Answer:\n{q['answer']}\n\nAgent Answer:\n{row['agent_answer']}\n"
                        text,row["judge_cost"]=complete(config["judge_model"],judge_system,prompt,config["judge_max_tokens"],request_seed(config["seed"],record["uid"],"judge"))
                        row["judge_reasoning"],row["judge_answer"]=official.split_reasoning_and_final(text)
                        row["correct"]=official.parse_judgment(row["judge_answer"]) is True
                        value={"outputs":{k:row[k] for k in OUTPUT_FIELDS},"origin":origin}
                        cache[key]=value
                        cache_file.write(json.dumps({"key":key,"value":value},ensure_ascii=False)+"\n");cache_file.flush()
                    except Exception as error:
                        row["error_type"]=type(error).__name__
                        summary["api_failures"]+=1
                row["cache_info"]={"reused":reused,"key":key,"source":origin}
                row["actual_processing_seconds"]=time.perf_counter()-t
                summary["total"]+=1;summary["correct"]+=int(row["correct"])
                if "error_type" not in row:
                    summary["judge_unclear"]+=int(official.parse_judgment(row["judge_answer"]) is None)
                    summary["agent_truncated"]+=int(row["agent_cost"]["finish_reason"]=="length")
                    summary["judge_truncated"]+=int(row["judge_cost"]["finish_reason"]=="length")
                for role in ["agent","judge"]:
                    cost=row.get(f"{role}_cost",{})
                    if not cost:continue
                    summary["logical_api_calls"]+=1
                    summary["logical_model_seconds_from_observed_calls"]+=cost["seconds"]
                    peak=cost.get("server",{}).get("mlx_peak_allocated_bytes",0)
                    summary["logical_peak_mlx_bytes_including_replay_sources"]=max(summary["logical_peak_mlx_bytes_including_replay_sources"],peak)
                    summary["logical_input_tokens"]+=cost["input_tokens"];summary["logical_output_tokens"]+=cost["output_tokens"]
                    if not reused:
                        summary["actual_new_model_seconds"]+=cost["seconds"]
                        summary["actual_new_input_tokens"]+=cost["input_tokens"];summary["actual_new_output_tokens"]+=cost["output_tokens"]
                        summary["executed_peak_mlx_bytes"]=max(summary["executed_peak_mlx_bytes"],peak)
                cat=summary["categories"].setdefault(f"{domain}/{record['question_type']}",{"correct":0,"total":0})
                cat["total"]+=1;cat["correct"]+=int(row["correct"])
                out.write(json.dumps(row,ensure_ascii=False)+"\n");out.flush()
                print(json.dumps({"variant":args.variant,"done":summary["total"],"uid":record["uid"],"correct":row["correct"],"reused":reused,"error":row.get("error_type")}),flush=True)
    assert seen==dev
    summary.update(accuracy=summary["correct"]/summary["total"],actual_qa_wall_seconds=time.perf_counter()-started)
    write_json(output/"summary.json",summary)
    print(json.dumps(summary,ensure_ascii=False,indent=2))
    if summary["api_failures"]:raise SystemExit(1)


if __name__ == "__main__":
    main()
