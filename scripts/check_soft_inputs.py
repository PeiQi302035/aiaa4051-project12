#!/usr/bin/env python3
"""Check dev-only cohorts, matched candidates, and actual tokenizer input lengths."""
import argparse
import json
from pathlib import Path

from transformers import AutoTokenizer
from run_qa import make_agent_prompt


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir",type=Path,required=True)
    args=parser.parse_args();run=args.run_dir
    root=Path(__file__).resolve().parents[1]
    config=json.loads((run/"baseline_config.json").read_text())
    method=json.loads((run/"method_config.json").read_text())
    manifest=json.loads((run/"run_manifest.json").read_text())
    server=json.loads((root/"configs/local_mlx_server.json").read_text())
    split=json.loads((run/"split_ids.json").read_text())["splits"]
    expected=set(split["dev"]);assert len(expected)==128 and not expected&set(split["eval"])
    system=(root/"vendor/GroupMemBench/prompts/hipporag_agent_system.txt").read_text().strip()
    tok=AutoTokenizer.from_pretrained(root/"models/qwen3-4b-4bit-mlx",local_files_only=True)
    def count(record):
        encoded=tok.apply_chat_template([{"role":"system","content":system},{"role":"user","content":make_agent_prompt(record)}],
                    tokenize=True,add_generation_prompt=True,enable_thinking=False)
        ids=encoded.get("input_ids") if hasattr(encoded,"get") else encoded
        if ids and isinstance(ids[0],list):ids=ids[0]
        assert all(isinstance(i,int) for i in ids)
        return len(ids)
    reference=Path(manifest["baseline_reference"])
    first=json.loads((reference/"qa_bm25/Finance.jsonl").read_text().splitlines()[0])
    assert count(first)==first["agent_cost"]["input_tokens"],"Tokenizer disagrees with original server token count"
    maps={v:{r["uid"]:r for p in (run/f"retrieval_{v}").glob("*.jsonl") for r in map(json.loads,p.read_text().splitlines())} for v in method["variants"]}
    stats={}
    for variant,rows in maps.items():
        assert set(rows)==expected
        lengths=[]
        changed=sets_changed=0
        for uid,r in rows.items():
            full=maps["full"][uid]
            assert r["candidate_fingerprint"]==full["candidate_fingerprint"]
            assert "gold_answer" not in r
            assert len(r["retrieved"])==len({h["msg_node"] for h in r["retrieved"]})==10
            n=count(r);assert n+config["qa"]["agent_max_tokens"]<=server["max_context_tokens"]
            lengths.append(n)
            ids=[h["msg_node"] for h in r["retrieved"]];ids_full=[h["msg_node"] for h in full["retrieved"]]
            changed+=int(ids!=ids_full);sets_changed+=int(set(ids)!=set(ids_full))
        stats[variant]={"questions":128,"same_candidate_pool":True,"max_agent_input_tokens":max(lengths),"overflow":0,
                        "ordered_contexts_changed_vs_full":changed,"message_sets_changed_vs_full":sets_changed}
    result={"token_count_method":"actual input_ids, checked against saved server prompt_tokens","variants":stats}
    (run/"preflight.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))


if __name__=="__main__":main()
