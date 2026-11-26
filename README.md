# AIAA4051 Project 12: Evidence Selection and Date Grounding

We investigated how language models find and use evidence in long multi-party conversations. Our experiments use the Finance and Technology domains of GroupMemBench, with 128 development questions and 299 disjoint held-out questions. All QA conditions use the same local 4-bit Qwen3-4B backbone, judge and ten-message budget.

## What we did

1. **Reproduced content retrieval.** We evaluated BM25 and dense E5 on the same development questions across all six question types. We labeled observable errors and reviewed a subset against the retrieved messages to separate evidence gaps, wrong speaker or scope, update errors, date errors and judging disputes.
2. **Tested speaker- and group-aware retrieval.** We implemented soft reranking with speaker, responsibility, channel and phase signals, with matched content-fusion and feature ablations. We also tested selective reply parents and phase/action date evidence. Structure recovered useful evidence in some cases and displaced direct evidence in others. The full reranker tied BM25 and trailed E5 on the development split.
3. **Tested date annotation with retrieval held fixed.** A deterministic rule uses each message's timestamp to annotate relative expressions such as “tomorrow” and “by Friday.” We compared E5 and reply-aware retrieval, each with and without annotation, on the same 299 held-out questions. E5 with annotation performed best.
4. **Audited results and diagnosed single-message backfill.** AI evidence review covered all 61 grading disagreements between the two E5 conditions and eight sampled agreements. Separately, we tested a frozen rule that could replace one lower-ranked message on the development split. Backfill remains a development diagnostic because the paired interval includes zero and one swap displaced essential evidence.

| Comparison | Original automated results |
| --- | --- |
| Development baselines, 128 questions | BM25 **41/128**, E5 **44/128**, full metadata reranker **41/128** |
| Held-out E5 comparison, 299 questions | Raw **84/299**, date annotation **111/299**. Difference **+9.03 percentage points**, paired 95% CI **[+4.01, +14.05]** |
| Development backfill, 88 questions outside backfill development | A **34/88**, C **35/88**. Paired 95% CI **[-3.41, +5.68]** percentage points |

## Course deliverables

- [Final report (PDF)](reports/submission_20261120/COURSE_REPORT_FINAL.pdf) · [Report source](reports/submission_20261120/COURSE_REPORT_FINAL.md) · [Poster (PDF)](reports/submission_20261120/POSTER_FINAL.pdf)
- [Offline presentation](reports/defense_20261120/demo/index.html) · [English defense script](reports/defense_20261120/OFFLINE_DEFENSE_SCRIPT.md) · [Backup PDF](reports/defense_20261120/demo/DEFENSE_BACKUP.pdf) · [Presentation running order](reports/defense_20261120/DEFENSE_ROUTE.md) · [Poster speaker notes](reports/submission_20261120/DEFENSE_SCRIPT.md). Use **Download raw file** on GitHub to save the HTML or the script. Open the downloaded HTML in a browser.
- [Results and reproduction guide](reports/submission_20261120/RESULTS_AND_REPRODUCTION.md) · [Per-question AI audit notes (Chinese)](reports/defense_20261120/reliability/AI_REVIEW_TABLE.md) · [Paired statistics](reports/defense_20261120/reliability/paired_stats.json)

## Set up the project

The [upstream fetch script](scripts/fetch_upstream.sh) checks out GroupMemBench commit `461f00c3e8a1a4a3a2ed5814b729014502c4702f`. GroupMemBench releases its code under MIT and its conversation data under CC BY 4.0. The two benchmark splits use Finance and Technology, with 30,000 historical messages per domain. The question split is stratified by domain and type with seed 42. [Question IDs](data/splits/split_ids.json)

```bash
bash scripts/fetch_upstream.sh
bash scripts/setup_environment.sh /path/to/python3.12
.venv/bin/python scripts/prepare_data.py
.venv/bin/python -m unittest discover -s tests -v
```

## Verify the saved results

After setup, run the following from the project root. It checks the original result files, frozen configurations and paired counts using archived outputs.

```bash
.venv/bin/python reports/submission_20261120/verify_saved_results.py
```

[Held-out run manifest](results/final_eval299_20261119_210500/run_manifest.json) · [Original score and resource tables](results/final_eval299_20261119_210500/report.md) · [Backfill logs and case trajectories](results/dev128_conditional_backfill_20261120_153145/paired_per_question.jsonl)

To rebuild the paired interval and independent calendar-value audit from the saved outputs:

```bash
.venv/bin/python scripts/verify_date_answers.py --output-dir results/date_verification_replay
```

The [date audit](results/date_verification_20261121/REPORT.md) only checks single-date responses with an unambiguous date-only reference. The [Healthcare archive](results/healthcare_date_validation_20261121/) documents the separate, frozen generalization comparison. Both retain the original automated grades and distinguish them from date checks and AI evidence review.

## Run the methods

Download the fixed E5-small-v2 weights and retrieve contexts. The commands below use the first ten questions per selected domain and search the full message collection.

```bash
.venv/bin/python scripts/download_embedding.py
.venv/bin/python scripts/run_retrieval.py --method bm25 --limit 10
.venv/bin/python scripts/run_retrieval.py --method dense --limit 10
```

The local QA configuration uses MLX Qwen3-4B at `http://127.0.0.1:8012/v1`. Model revisions, temperature, budgets and seeds are pinned in the configurations. The corpus, model weights, indexes and rebuildable runtime caches are fetched or produced locally. [Model setup](docs/MODELS_AND_ENVIRONMENT.md) · [Baseline configuration](configs/baseline.json) · [Core retrieval](src/group_memory/retrieval.py)

To trace a reported result, start from the [reproduction guide](reports/submission_20261120/RESULTS_AND_REPRODUCTION.md). Key entry points include [speaker/group reranking](src/group_memory/soft_rerank.py), [date annotation](scripts/prepare_date_annotation_qa.py), [held-out evaluation](scripts/run_final_eval299.py) and [backfill selection](src/group_memory/conditional_backfill.py).
