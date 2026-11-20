#!/usr/bin/env python3
"""Run one frozen soft-reranking condition on development questions only."""
import argparse
import dataclasses
import hashlib
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from group_memory.common import ROOT, conversation_path, now, official_modules, search_query, select_questions, upstream_commit, write_json
from group_memory.retrieval import BM25Retriever, DenseRetriever, E5Encoder
from group_memory.soft_rerank import VARIANTS, SoftReranker, build_candidates


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant", choices=list(VARIANTS), required=True)
    parser.add_argument("--run-dir", type=Path, required=True)
    args = parser.parse_args()
    run = args.run_dir
    config = json.loads((run / "baseline_config.json").read_text())
    method = json.loads((run / "method_config.json").read_text())
    assert method["split"] == "dev"
    frozen = json.loads((run / "split_ids.json").read_text())["splits"]
    assert len(frozen["dev"]) == 128 and not set(frozen["dev"]) & set(frozen["eval"])
    output = run / f"retrieval_{args.variant}"
    output.mkdir(exist_ok=False)
    official, _ = official_modules()
    encoder = E5Encoder(config["embedding"], ROOT / config["embedding"]["local_dir"])
    summary = {"stage":"development_retrieval", "generated_at":now(), "upstream_commit":upstream_commit(),
               "method":args.variant, "split":"dev", "top_k":10, "candidate_count":100,
               "flags":VARIANTS[args.variant], "method_config":method, "domains":{},
               "query_rewriting":False, "extra_llm_calls":0}
    seen = set()
    for domain in config["domains"]:
        source = conversation_path(domain)
        started = time.perf_counter()
        messages = official.load_conversation_messages(str(source))
        bm25 = BM25Retriever(messages)
        dense = DenseRetriever(messages, encoder, source, ROOT / f"stores/e5-small-v2/{domain}")
        reranker = SoftReranker(messages, method["weights"])
        index_seconds = time.perf_counter()-started
        times, triggers = [], {"group":0,"phase":0,"speaker":0,"relation":0}
        questions = select_questions(domain,"dev",0)
        with (output/f"{domain}.jsonl").open("w") as f:
            for q in questions:
                assert q["uid"] in frozen["dev"] and q["uid"] not in seen
                seen.add(q["uid"])
                started = time.perf_counter()
                query = search_query(q)
                candidates = build_candidates(bm25.retrieve(query, method["source_depth"]), dense.retrieve(query, method["source_depth"]), method["candidate_count"],method["rrf_constant"])
                assert len(candidates) == 100
                targets = reranker.targets(q["question"],q.get("asking_user_id"))
                feature_rows = [reranker.features(c, targets) for c in candidates]
                chosen = reranker.select(candidates,targets,args.variant,config["top_k"],feature_rows)
                elapsed = time.perf_counter()-started
                times.append(elapsed)
                for key in triggers:
                    triggers[key] += int(any(c[key]>0 for c in feature_rows))
                fingerprint = hashlib.sha256(json.dumps([(messages[c["message_index"]]["msg_node"],c["bm25_rank"],c["dense_rank"]) for c in candidates],separators=(",",":")).encode()).hexdigest()
                hits=[]
                for rank,c in enumerate(chosen,1):
                    m=messages[c["message_index"]]
                    hits.append({"rank":rank,"message_index":c["message_index"],"msg_node":m["msg_node"],"channel":m["_channel"],
                                 "author":m["author"],"score":c["final_score"],"rerank_trace":c,
                                 "formatted_passage":official.format_retrieved_message(m)})
                t=dataclasses.asdict(targets);t["objects"]=sorted(t["objects"])
                row={"uid":q["uid"],"original_id":q["id"],"domain":domain,"question_type":q["question_type"],
                     "question":q["question"],"asking_user_id":q.get("asking_user_id"),"search_query":query,
                     "candidate_fingerprint":fingerprint,"targets":t,"retrieved":hits,"retrieval_seconds":elapsed}
                f.write(json.dumps(row,ensure_ascii=False)+"\n")
        summary["domains"][domain]={"questions":len(questions),"corpus_messages":len(messages),"embedding_cache_hit":dense.cache_hit,
                                    "index_build_or_load_seconds":index_seconds,"total_retrieval_seconds":sum(times),
                                    "mean_retrieval_seconds":sum(times)/len(times),"feature_trigger_question_counts":triggers}
        print(json.dumps({domain:summary["domains"][domain]}),flush=True)
    assert seen==set(frozen["dev"])
    write_json(output/"summary.json",summary)


if __name__ == "__main__":
    main()
