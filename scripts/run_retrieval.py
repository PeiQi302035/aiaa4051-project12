#!/usr/bin/env python3
"""Run real retrieval over complete official domain corpora, without QA or paid APIs."""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from group_memory.common import ROOT, conversation_path, now, official_modules, search_query, select_questions, upstream_commit, write_json
from group_memory.retrieval import BM25Retriever, DenseRetriever, E5Encoder


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--method", choices=["bm25", "dense"], required=True)
    parser.add_argument("--domains", nargs="+", choices=["Finance", "Technology"], default=["Finance", "Technology"])
    parser.add_argument("--split", choices=["dev", "eval"], default="dev")
    parser.add_argument("--limit", type=int, default=10, help="Questions per domain; 0 selects all questions in the split")
    parser.add_argument("--top-k", type=int)
    parser.add_argument("--device", choices=["auto", "cpu", "mps", "cuda"])
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--ids-file", type=Path, help="Optional frozen subset of the selected split")
    args = parser.parse_args()
    config = json.loads((ROOT / "configs/baseline.json").read_text())
    top_k = config["top_k"] if args.top_k is None else args.top_k
    if top_k < 1 or args.limit < 0:
        parser.error("top-k must be positive and limit must be nonnegative")
    if args.device:
        config["embedding"]["device"] = args.device
    official, _ = official_modules()
    subset_ids = set(json.loads(args.ids_file.read_text())["ids"]) if args.ids_file else None
    if subset_ids is not None:
        split_ids = set(json.loads((ROOT / "data/splits/split_ids.json").read_text())["splits"][args.split])
        if not subset_ids <= split_ids:
            raise ValueError("The requested subset contains questions outside the selected split")
    output_dir = args.output_dir or ROOT / "results" / f"retrieval_{args.method}_{args.split}"
    output_dir.mkdir(parents=True, exist_ok=True)
    encoder = E5Encoder(config["embedding"], ROOT / config["embedding"]["local_dir"]) if args.method == "dense" else None
    summary = {
        "stage": "retrieval_only_not_QA_accuracy", "generated_at": now(),
        "upstream_commit": upstream_commit(), "method": args.method, "split": args.split,
        "top_k": top_k, "indexed_field": "content_only", "corpus_scope": "complete_domain",
        "embedding": config["embedding"] if encoder else None,
        "device": encoder.device if encoder else "cpu", "domains": {},
        "question_subset_file": str(args.ids_file) if args.ids_file else None,
    }
    for domain in args.domains:
        questions = select_questions(domain, args.split, 0 if subset_ids is not None else args.limit)
        if subset_ids is not None:
            questions = [q for q in questions if q["uid"] in subset_ids]
            if args.limit:
                questions = questions[:args.limit]
        if not questions:
            raise ValueError(f"No selected questions for {domain}")
        source = conversation_path(domain)
        messages = official.load_conversation_messages(str(source))
        started = time.perf_counter()
        if encoder:
            retriever = DenseRetriever(messages, encoder, source, ROOT / "stores" / "e5-small-v2" / domain)
        else:
            retriever = BM25Retriever(messages)
        index_seconds = time.perf_counter() - started
        latencies = []
        with (output_dir / f"{domain}.jsonl").open("w") as output:
            for question in questions:
                query = search_query(question)
                started = time.perf_counter()
                hits = retriever.retrieve(query, top_k)
                latencies.append(time.perf_counter() - started)
                if len(hits) != min(top_k, len(messages)) or len({i for i, _ in hits}) != len(hits):
                    raise ValueError("Invalid retrieval result cardinality or duplicate indices")
                retrieved = [{
                    "rank": rank, "message_index": index, "score": score,
                    "msg_node": messages[index]["msg_node"], "channel": messages[index]["_channel"],
                    "author": messages[index].get("author"),
                    "formatted_passage": official.format_retrieved_message(messages[index]),
                } for rank, (index, score) in enumerate(hits, 1)]
                record = {
                    "uid": question["uid"], "original_id": question["id"], "domain": domain,
                    "question_type": question["question_type"], "question": question["question"],
                    "asking_user_id": question.get("asking_user_id"), "search_query": query,
                    "retrieved": retrieved, "retrieval_seconds": latencies[-1],
                }
                output.write(json.dumps(record, ensure_ascii=False) + "\n")
        summary["domains"][domain] = {
            "corpus_messages": len(messages), "questions": len(questions),
            "index_build_or_load_seconds": index_seconds,
            "embedding_cache_hit": getattr(retriever, "cache_hit", None),
            "mean_retrieval_seconds": sum(latencies) / len(latencies),
            "total_retrieval_seconds": sum(latencies),
        }
        print(json.dumps({domain: summary["domains"][domain]}, ensure_ascii=False), flush=True)
    write_json(output_dir / "summary.json", summary)


if __name__ == "__main__":
    main()
