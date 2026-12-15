# AIAA4051 Project 12 · Evidence Selection and Date Grounding

We studied how language models retrieve evidence from multi-party conversations in GroupMemBench. Our final system retrieves ten messages with E5 and annotates relative dates using each message's timestamp. The raw and annotated contexts use the same ordered messages, local 4-bit Qwen3-4B answer model, and judge.

**Course materials** · [Final report (PDF)](submission/COURSE_REPORT_FINAL.pdf) · [Final poster (56 × 86 cm, PDF)](submission/POSTER_FINAL.pdf)

## Main results

| Held-out comparison | Original automated scores |
| --- | --- |
| Date annotation on fixed E5 contexts | **84/299 → 111/299**, +9.03 percentage points, paired 95% CI [+4.01, +14.05] |
| Raw retrieval with the same answer and judge settings | BM25 **103/299**, E5 **84/299**, full metadata reranking **97/299** |

The full reranker's paired intervals against both raw baselines include zero. On the matched development comparison, metadata reranking and content fusion each scored 41/128, with four gains and four losses. The report describes the six question types, evidence cases, and the limits of the automated judge.

## Offline code review

From the repository root, use Python 3.12. The first three commands use only the standard library. No weights, network, server or new model calls are required. Windows users can substitute `py -3.12` for `python3`.

```sh
python3 -B submission/review.py
python3 -B submission/review.py --uid Finance/temporal/temporal_8 --message Msg_17526
python3 -B submission/review.py --uid Finance/abstention/abstention_37 --message Msg_23136
```

The [read-only walkthrough](submission/review.py) checks saved file hashes, question IDs and ordered retrieval, then recounts four systems overall and by type. The examples show the Procurement deadline and a missed abstention. The printed answers and verdicts are archived. The walkthrough is the only extra Python file relative to the course ZIP. The model, retrieval, evaluation and test code are identical.

For the two checks also included in the course ZIP, install NumPy (tested with 2.3.5) or use the environment below. Run from the project root without Python's optimization flag.

```sh
python3 -B submission/verify_evidence.py .
python3 -B submission/check_calendar.py . --check
```

## Code review map

| What to review | Start here |
| --- | --- |
| Content-only BM25 and E5 | [Retrievers](src/group_memory/retrieval.py) · [Retrieval entry point](scripts/run_retrieval.py) |
| Speaker, group, phase, and responsibility cues | [Metadata scorer](src/group_memory/soft_rerank.py) · [Frozen weights](configs/soft_rerank_v1.json) · [299-question comparison](scripts/run_part3_eval299.py) |
| Timestamp-based annotation and unchanged Top 10 | [Date annotation](scripts/prepare_date_annotation_qa.py) · [Paired context builder](scripts/prepare_final_eval299.py) · [Pipeline tests](tests/test_date_annotation_pipeline.py) |
| QA, judge and verification | [Baseline prompt construction](scripts/run_qa.py) · [Paired QA runner](scripts/run_final_eval299.py) · [Independent date parser](src/group_memory/date_verification.py) |
| Frozen inputs | [Baseline settings](configs/baseline.json) · [Question splits](data/splits/split_ids.json) · [Upstream provenance](vendor/provenance.json) |

## Run the tests

These commands require a network connection for initial setup. Use a macOS or Linux shell with Git and Python 3.12. The [dataset guide](DATASET.md) identifies the exact upstream version. The setup script creates the local data links and regenerates inventory timestamps. On an existing configured machine, start with the test command.

```sh
bash scripts/fetch_upstream.sh
bash scripts/setup_environment.sh python3.12
PYTHONPATH=src .venv/bin/python -B -m unittest discover -s tests -q
.venv/bin/python -B submission/review.py --replay
```

The 49 tests check the protocol, ranking, date rules and other components. The replay re-applies the submitted date function to 299 raw E5 contexts and checks 1,196 saved answer/judge request pairs and verdicts with the official parser. Both work without model weights. To run retrieval on a development question after setup:

```sh
.venv/bin/python -B scripts/run_retrieval.py --method bm25 --domains Finance --split dev --limit 1
```

For dense retrieval run `.venv/bin/python scripts/download_embedding.py` first and change `--method bm25` to `--method dense`. The first run builds a local domain index. Full metadata retrieval uses both lists in [prepare](scripts/run_part3_eval299.py#L114). Date insertion uses [with_annotations](scripts/prepare_final_eval299.py#L53) after ranking.

The original live QA environment requires the configured local model and a separate Apple Silicon MLX environment. This optional setup uses several GB. It is unnecessary for the offline walkthrough or replay.

```sh
mkdir -p logs reports
.venv/bin/python scripts/download_quantized.py
python3.12 -m venv .venv-mlx
.venv-mlx/bin/python -m pip install -r requirements.mlx.lock.txt
.venv-mlx/bin/python scripts/manage_mlx_server.py start
.venv-mlx/bin/python scripts/manage_mlx_server.py status
# After the service reports ready
.venv/bin/python scripts/run_qa.py --check-only --retrieval-dir results/retrieval_bm25_dev
```

The last command checks availability only. Fresh generation is separate from evidence verification. Frozen experiment drivers require the historical environment, hash-matched indexes, a Git checkout for Part 3 provenance and, for some pilots, intermediate development records outside this snapshot. Run any new jobs in fresh output directories. Keep the archived result directories unchanged.

 GroupMemBench publishes its benchmark code under MIT and its synthetic conversation data under CC BY 4.0. [Pinned upstream source and data](https://github.com/UCSB-NLP-Chang/GroupMemBench/tree/461f00c3e8a1a4a3a2ed5814b729014502c4702f)

## Experiment records

The [results index](results/README.md) links the frozen configurations, six-type metrics, original answers and grades, and evidence reviews.

The report links to immutable Git commits for the archived Finance/Technology scores, representative cases, and date audits. Use the [archived reproduction guide](https://github.com/PeiQi302035/aiaa4051-project12/blob/8d1a37f7c59c1df512421845adc465727308bd79/docs/REPRODUCTION.md) in a separate checkout of that revision to replay those summaries. The frozen Part 3 runner is available above for review. Its preparation and exact request reuse require the original run inputs, local weights and caches. The [Part 3 results](results/part3_eval299_20261208/REPORT.md) link to the saved run and its evidence review.
