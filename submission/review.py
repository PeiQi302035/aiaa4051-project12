"""Read-only defense walkthrough. Default mode needs only Python's standard library."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "results/part3_eval299_20261208"
DATE = ROOT / "results/final_eval299_20261119_210500"
ARMS = {"bm25": RAW, "dense": RAW, "full": RAW, "dense_inline": DATE}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def index(path, expected, digest):
    content = path.read_bytes()
    check(hashlib.sha256(content).hexdigest() == digest, f"Hash mismatch: {path}")
    rows = [json.loads(line) for line in content.splitlines() if line.strip()]
    by_uid = {r["uid"]: r for r in rows}
    check(len(rows) == len(expected) and by_uid.keys() == expected, f"UID mismatch: {path}")
    return by_uid


def load():
    split = read(ROOT / "data/splits/split_ids.json")["splits"]
    ids = set(split["eval"])
    check(len(ids) == len(split["eval"]) == 299 and ids.isdisjoint(split["dev"]), "Split changed")
    raw = read(RAW / "run_manifest.json")
    date = read(DATE / "run_manifest.json")
    locks = read(ROOT / "submission/VERIFIED_EVIDENCE.json")["qa_sha256"]
    qa, hits = {}, {}
    for key, folder in ARMS.items():
        manifest = raw if folder == RAW else date
        name = f"qa_{key}.jsonl"
        digest = raw["output_sha256"][name] if folder == RAW else locks[key]
        qa[key] = index(folder / name, ids, digest)
        name = f"retrieval_{key}.jsonl"
        hits[key] = index(folder / name, ids, manifest["prepared_sha256"][name])
        for uid, row in qa[key].items():
            context = hits[key][uid]
            order = [m["msg_node"] for m in context["retrieved"]]
            check(len(order) == len(set(order)) == 10 and order == row["retrieved_ids"]
                  and context["question"] == row["question"] == qa["bm25"][uid]["question"]
                  and type(row["correct"]) is bool, f"Invalid pair: {uid} / {key}")
    check(qa["dense"] == index(DATE / "qa_dense.jsonl", ids, locks["dense"]), "E5 QA differs")
    name = "retrieval_dense.jsonl"
    check(hits["dense"] == index(DATE / name, ids, date["prepared_sha256"][name]), "E5 differs")
    for uid in ids:
        check(qa["dense"][uid]["retrieved_ids"] == qa["dense_inline"][uid]["retrieved_ids"],
              f"Date annotation changed retrieval: {uid}")
    return qa, hits


def scores(qa):
    a, b = qa["dense"], qa["dense_inline"]
    print("Frozen automatic grades | Finance + Technology | same 299 UIDs")
    print(f"{'Question type':<20} {'BM25':>9} {'E5':>9} {'Full':>9} {'E5+date':>9}")
    for group in ["Overall", *sorted({r["question_type"] for r in a.values()})]:
        ids = [u for u in a if group == "Overall" or a[u]["question_type"] == group]
        cells = [f"{sum(rows[u]['correct'] for u in ids)}/{len(ids)}" for rows in qa.values()]
        print(f"{group:<20}", " ".join(c.rjust(9) for c in cells))
    gains = sum(not a[u]["correct"] and b[u]["correct"] for u in a)
    losses = sum(a[u]["correct"] and not b[u]["correct"] for u in a)
    print(f"E5 + dates: {gains} gains, {losses} losses, {(gains-losses)*100/len(a):+.2f} pp")
    print(f"Verified identical ordered E5 Top 10 for {len(a)} pairs. No new grades.")


def example(uid, qa, hits, message):
    check(uid in qa["dense"], f"Unknown evaluation UID: {uid}")
    print(f"\n{uid}\n{qa['dense'][uid]['question']}")
    for key, rows in qa.items():
        print(f"{key:>12}  {'PASS' if rows[uid]['correct'] else 'FAIL'}  {rows[uid]['agent_answer']}")
    before = hits["dense"][uid]["retrieved"]
    after = hits["dense_inline"][uid]["retrieved"]
    changed = [(x, y) for x, y in zip(before, after)
               if x != y and (not message or x["msg_node"] == message)]
    if message:
        check(changed, f"No date insertion for {message} on {uid}")
    print("E5 order:", " ".join(m["msg_node"] for m in before))
    for x, y in changed:
        for line, new in zip(x["formatted_passage"].splitlines(), y["formatted_passage"].splitlines()):
            if line != new:
                print(f"\n#{x['rank']} {x['msg_node']}  {x['formatted_passage'].splitlines()[0]}")
                print("  raw:", line)
                print("  +date:", new)


def replay(qa, hits):
    """Use the submitted functions with the upstream formatter and judge parser."""
    check(__debug__, "Replay requires assertions. Run without -O.")
    sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
    from group_memory.common import official_modules, upstream_commit
    from prepare_final_eval299 import with_annotations
    from run_part3_eval299 import inputs, verify_prediction

    manifest = read(RAW / "run_manifest.json")
    check(upstream_commit() == manifest["upstream_commit"], "Wrong GroupMemBench revision")
    official, _ = official_modules()
    _, gold, config, agent, judge = inputs(RAW, manifest)
    trace = []
    for uid, context in hits["dense"].items():
        updated = with_annotations(context, trace, "dense_inline")
        check(updated == hits["dense_inline"][uid], f"Annotation differs: {uid}")
        for key in qa:
            verify_prediction(qa[key][uid], hits[key][uid], gold[uid],
                              config["model_revision"], agent, judge, official)
    print(f"Rebuilt {len(gold)} annotated contexts ({len({t['uid'] for t in trace})} edited).")
    print(f"Verified {len(gold) * len(qa)} saved agent/judge request pairs and verdicts.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--uid", help="Show saved answers and changed message lines for one UID")
    parser.add_argument("--message", help="Restrict changed lines to one message in --uid")
    parser.add_argument("--replay", action="store_true", help="Requires setup and pinned GroupMemBench")
    args = parser.parse_args()
    if args.message and not args.uid:
        parser.error("--message requires --uid")
    answers, contexts = load()
    scores(answers)
    if args.uid:
        example(args.uid, answers, contexts, args.message)
    if args.replay:
        replay(answers, contexts)
