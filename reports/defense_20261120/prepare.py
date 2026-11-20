"""Export the frozen final299 pair counts and anonymized review materials."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import random

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FINAL = ROOT / "results/final_eval299_20261119_210500"
AUDIT = HERE / "reliability"
DESIGN_SEED = 299203
ORDER_SEED = 299207
BOOTSTRAP_SEED = 299211
BOOTSTRAP_DRAWS = 50000
CELLS = ("both_correct", "annotation_only", "raw_only", "both_wrong")


def load_jsonl(path):
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    index = {row["uid"]: row for row in rows}
    assert len(index) == len(rows), path
    return index


def write_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


def write_jsonl(path, rows):
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows))


def load_pairs():
    qa = [load_jsonl(FINAL / f"qa_{mode}.jsonl") for mode in ("dense", "dense_inline")]
    contexts = [load_jsonl(FINAL / f"retrieval_{mode}.jsonl") for mode in ("dense", "dense_inline")]
    refs = json.loads((FINAL / "reference_answers.json").read_text())
    manifest = json.loads((FINAL / "run_manifest.json").read_text())
    for name in ("retrieval_dense.jsonl", "retrieval_dense_inline.jsonl", "annotation_trace.json", "reference_answers.json"):
        assert sha256((FINAL / name).read_bytes()).hexdigest() == manifest["prepared_sha256"][name], name
    assert len(refs) == 299 and all(rows.keys() == refs.keys() for rows in [*qa, *contexts])
    trace = json.loads((FINAL / "annotation_trace.json").read_text())
    insertions = {(row["uid"], row["msg_node"]): row["annotations"] for row in trace if row["condition"] == "dense_inline"}
    pairs = {}
    for uid in sorted(refs):
        a, b = (rows[uid] for rows in qa)
        x, y = (rows[uid] for rows in contexts)
        assert a["question"] == b["question"] == x["question"] == y["question"]
        assert a["gold_answer"] == b["gold_answer"] == refs[uid]
        assert all(a[k] == b[k] == x[k] == y[k] for k in ("domain", "question_type"))
        assert len(a["retrieved_ids"]) == 10
        assert a["retrieved_ids"] == b["retrieved_ids"] == [m["msg_node"] for m in x["retrieved"]] == [m["msg_node"] for m in y["retrieved"]]
        assert all({k:v for k,v in m.items() if k != "formatted_passage"} ==
                   {k:v for k,v in n.items() if k != "formatted_passage"} for m,n in zip(x["retrieved"], y["retrieved"]))
        for raw_message, inline_message in zip(x["retrieved"], y["retrieved"]):
            rebuilt = raw_message["formatted_passage"]
            for insertion in sorted(insertions.pop((uid, raw_message["msg_node"]), []),
                                    key=lambda item:item["original_insert_offset"], reverse=True):
                offset = insertion["original_insert_offset"]
                rebuilt = rebuilt[:offset] + insertion["inserted_text"] + rebuilt[offset:]
            assert rebuilt == inline_message["formatted_passage"], (uid, raw_message["msg_node"])
        assert type(a["correct"]) is bool and type(b["correct"]) is bool
        pairs[uid] = (a, b, x, y)
    assert not insertions
    return pairs


def cell(a, b):
    return CELLS[(0 if b else 2) + (0 if a else 1)]


def stats(pairs):
    n = len(pairs)
    counts = Counter(cell(a["correct"], b["correct"]) for a,b,*_ in pairs)
    cells = {k:counts[k] for k in CELLS}
    a = counts["both_correct"] + counts["raw_only"]
    b = counts["both_correct"] + counts["annotation_only"]
    return dict(n=n, raw=a, annotation=b, delta_pp=(b-a)*100/n, **cells)


def paired_ci(pairs):
    # Each draw resamples 299 paired outcomes, equivalent to resampling question UIDs.
    outcomes = [int(b["correct"])-int(a["correct"]) for a,b,*_ in pairs]
    n = len(outcomes)
    rng = random.Random(BOOTSTRAP_SEED)
    sums = sorted(sum(rng.choices(outcomes, k=n)) for _ in range(BOOTSTRAP_DRAWS))
    def quantile(p):
        position = (len(sums)-1)*p
        left = int(position)
        return (sums[left] + (position-left)*(sums[left+1]-sums[left])) * 100/n
    return [quantile(.025), quantile(.975)]


def build():
    pairs = load_pairs()
    all_pairs = list(pairs.values())
    overall = stats(all_pairs)
    assert [overall[k] for k in ("n","raw","annotation","both_correct","annotation_only","raw_only","both_wrong")] == [299,84,111,67,44,17,171]
    breakdown = {"overall": {"overall": overall}}
    for key in ("domain", "question_type"):
        breakdown[key] = {
            category: stats([pair for pair in all_pairs if pair[0][key] == category])
            for category in sorted({pair[0][key] for pair in all_pairs})
        }
    write_json(AUDIT / "paired_stats.json", {
        "breakdown": breakdown, "confidence_interval_pp": paired_ci(all_pairs),
        "method": "nonparametric question-level paired bootstrap, percentile, linear quantiles",
        "bootstrap_seed": BOOTSTRAP_SEED, "bootstrap_draws": BOOTSTRAP_DRAWS,
        "qa_hashes": {f: sha256((FINAL / f).read_bytes()).hexdigest()
                      for f in ("qa_dense.jsonl", "qa_dense_inline.jsonl")},
    })
    by_cell = {k:[uid for uid,(a,b,*_) in pairs.items() if cell(a["correct"], b["correct"]) == k] for k in CELLS}
    selected = by_cell["annotation_only"] + by_cell["raw_only"]
    rng = random.Random(DESIGN_SEED)
    for key in ("both_correct", "both_wrong"):
        available = by_cell[key].copy()
        for question_type in ("temporal", "abstention"):
            uid = rng.choice([uid for uid in available if pairs[uid][0]["question_type"] == question_type])
            available.remove(uid)
            selected.append(uid)
        selected.extend(rng.sample(available, 2))
    order = random.Random(ORDER_SEED)
    order.shuffle(selected)
    packet, mapping, per_uid, sample_rows, template = [], [], [], [], []
    for i, uid in enumerate(selected, 1):
        a,b,raw,_ = pairs[uid]
        case = f"J{i:03}"
        swap = bool(order.randrange(2))
        ordered = (b,a) if swap else (a,b)
        packet.append(dict(case=case, uid=uid, question=a["question"], asking_user_id=raw["asking_user_id"],
                           reference=a["gold_answer"], answers={str(j):row["judge_input_answer"] for j,row in enumerate(ordered,1)},
                           sources=[dict(rank=m["rank"], id=m["msg_node"], passage=m["formatted_passage"]) for m in raw["retrieved"]]))
        mapping.append(dict(case=case, uid=uid, answers={
            str(j): {"condition":row["condition"],"original_correct":row["correct"],"original_answer":row["agent_answer"],
                     "judge_verdict":row["judge_answer"],"judge_reasoning":row["judge_reasoning"]}
            for j,row in enumerate(ordered,1)}))
        sample_rows.append(dict(uid=uid,case=case,stratum=cell(a["correct"],b["correct"])))
        template.extend(dict(case=case, uid=uid, answer=j, evidence_support=None, verdict=None, omitted_condition_or_time=None,
                             abstention=None, reference_ambiguity=None, citations=[], rationale=None,
                             reviewer=None, saw_ai_opinion_before_review=None) for j in (1,2))
    for uid,(a,b,*_) in pairs.items():
        per_uid.append(dict(uid=uid,domain=a["domain"],question_type=a["question_type"],
                            raw_correct=a["correct"],annotation_correct=b["correct"],pair=cell(a["correct"],b["correct"])))
    write_jsonl(AUDIT / "pairs_299.jsonl", per_uid)
    write_json(AUDIT / "sample_lock.json", dict(
        disagreement="census", same_verdict_rule="Within each agreement cell, one temporal then one abstention by seed, then two sampled from all remaining members of that cell.",
        draw_seed=DESIGN_SEED, order_seed=ORDER_SEED, denominators=overall,
        population_by_type={k:dict(sorted(Counter(pairs[uid][0]["question_type"] for uid in v).items())) for k,v in by_cell.items()},
        selected_by_type={k:dict(sorted(Counter(pairs[row["uid"]][0]["question_type"] for row in sample_rows if row["stratum"]==k).items())) for k in CELLS},
        sample=sample_rows))
    write_jsonl(AUDIT / "blind/cases.jsonl", packet)
    write_jsonl(AUDIT / "blind/reviewer_template.jsonl", template)
    write_jsonl(AUDIT / "unblind_key.jsonl", mapping)
    with (AUDIT / "blind/cases.md").open("w") as out:
        out.write("# 299 题盲审包\n\n按匿名答案 1／2 独立判断。两份答案共享下列实际 E5 原始消息。先确定所问对象、动作和日期类型，再检查必要条件及拒答。在复核表记录支持／部分支持／未支持／证据冲突、对／错／未决、消息 ID 和原句短引。原参考答案供核对，可标争议。答复使用实际送入裁判的版本，统一沿用原实验的外层尖括号处理。盲审时只分享此子目录。\n")
        for row in packet:
            out.write(f'\n## {row["case"]} · {row["uid"]}\n\n**问题**　{row["question"]}\n\n**提问者**　{row["asking_user_id"]}\n\n**参考答案**　{row["reference"]}\n\n')
            for j,v in row["answers"].items():
                out.write(f"**匿名答案 {j}**\n\n{v}\n\n")
            for m in row["sources"]:
                out.write(f'### {m["rank"]} · {m["id"]}\n\n```text\n{m["passage"]}\n```\n\n')
    print(overall, len(selected))


if __name__ == "__main__":
    build()
