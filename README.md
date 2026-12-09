# AIAA4051 Project 12 · Evidence Selection and Date Grounding

We studied how language models retrieve evidence from multi-party conversations in GroupMemBench. Our final system retrieves ten messages with E5 and annotates relative dates using each message's timestamp. The raw and annotated contexts use the same ordered messages, local 4-bit Qwen3-4B answer model, and judge.

**Course materials** · [Final report (PDF)](submission/COURSE_REPORT_FINAL.pdf) · [Final poster (56 × 86 cm, PDF)](submission/POSTER_FINAL.pdf)

## Main results

| Held-out comparison | Original automated scores |
| --- | --- |
| Date annotation on fixed E5 contexts | **84/299 → 111/299**, +9.03 percentage points, paired 95% CI [+4.01, +14.05] |
| Raw retrieval with the same answer and judge settings | BM25 **103/299**, E5 **84/299**, full metadata reranking **97/299** |

The full reranker's paired intervals against both raw baselines include zero. On the matched development comparison, metadata reranking and content fusion each scored 41/128, with four gains and four losses. The report describes the six question types, evidence cases, and the limits of the automated judge.

## Code review map

| What to review | Start here |
| --- | --- |
| Content-only BM25 and E5 | [Retrievers](src/group_memory/retrieval.py) · [Retrieval entry point](scripts/run_retrieval.py) |
| Speaker, group, phase, and responsibility cues | [Metadata scorer](src/group_memory/soft_rerank.py) · [Frozen weights](configs/soft_rerank_v1.json) · [299-question comparison](scripts/run_part3_eval299.py) |
| Timestamp-based annotation and unchanged Top 10 | [Date annotation](scripts/prepare_date_annotation_qa.py) · [Paired context builder](scripts/prepare_final_eval299.py) · [Pipeline tests](tests/test_date_annotation_pipeline.py) |
| QA, judge and verification | [Baseline prompt construction](scripts/run_qa.py) · [Paired QA runner](scripts/run_final_eval299.py) · [Independent date parser](src/group_memory/date_verification.py) |
| Frozen inputs | [Baseline settings](configs/baseline.json) · [Question splits](data/splits/split_ids.json) · [Upstream provenance](vendor/provenance.json) |

## Run the tests

From the repository root, with Python 3.12 available:

```sh
bash scripts/fetch_upstream.sh
bash scripts/setup_environment.sh python3.12
PYTHONPATH=src .venv/bin/python -B -m unittest discover -s tests -q
```

The tests use the pinned GroupMemBench source and dataset and make no model calls. To try BM25 retrieval alone after setup:

```sh
.venv/bin/python -B scripts/run_retrieval.py --method bm25 --domains Finance --split dev --limit 2
```

Dense retrieval uses local E5 weights fetched by [download_embedding.py](scripts/download_embedding.py). The QA runners require the model settings in [baseline.json](configs/baseline.json). GroupMemBench publishes its benchmark code under MIT and its synthetic conversation data under CC BY 4.0. [Pinned upstream source and data](https://github.com/UCSB-NLP-Chang/GroupMemBench/tree/461f00c3e8a1a4a3a2ed5814b729014502c4702f)

## Experiment records

The [results index](results/README.md) links the frozen configurations, six-type metrics, original answers and grades, and evidence reviews.

The report links to immutable Git commits for the archived Finance/Technology scores, representative cases, and date audits. Use the [archived reproduction guide](https://github.com/PeiQi302035/aiaa4051-project12/blob/8d1a37f7c59c1df512421845adc465727308bd79/docs/REPRODUCTION.md) in a separate checkout of that revision to replay those summaries. The frozen Part 3 runner is available above for review. Its preparation and exact request reuse require the original run inputs, local weights and caches. The [Part 3 results](results/part3_eval299_20261208/REPORT.md) link to the saved run and its evidence review.
