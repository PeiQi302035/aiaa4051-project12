# AIAA4051 Project 12 · Evidence Selection and Date Grounding

We studied how language models retrieve and use evidence from long multi-party conversations. Our final method retrieves ten messages with E5 and adds absolute dates next to relative date expressions using each message's timestamp. It uses the same local 4-bit Qwen3-4B answer model and judge as the raw-context baseline.

## Course deliverables

| Material | Open |
| --- | --- |
| Final English report | [Report PDF](reports/submission_20261120/COURSE_REPORT_FINAL.pdf) |
| Final English poster | [A1 landscape poster PDF](reports/submission_20261120/POSTER_FINAL.pdf) |
| Offline defense | [Download the standalone HTML](reports/defense_20261120/demo/index.html) · [Backup PDF](reports/defense_20261120/demo/DEFENSE_BACKUP.pdf) |
| Rehearsal | [English defense script](reports/defense_20261120/OFFLINE_DEFENSE_SCRIPT.md) · [Speaker order](reports/defense_20261120/DEFENSE_ROUTE.md) · [Poster speaker notes](reports/submission_20261120/DEFENSE_SCRIPT.md) |
| Reproduction | [Results and reproduction guide](reports/submission_20261120/RESULTS_AND_REPRODUCTION.md) · [Experiment archive index](results/README.md) |

On GitHub, use **Download raw file** on the HTML file and open it locally. The presentation works offline. The [materials index](reports/README.md) lists the submission checklist, audit materials and earlier report versions.

## Main findings

| Comparison | Original automated results |
| --- | --- |
| **Formal held-out** · Finance and Technology, 299 questions | E5 raw **84/299** → E5 with dates **111/299**, **+9.03 percentage points** (paired 95% CI **[+4.01, +14.05]**) |
| Development · 128 questions | BM25 **41/128**, E5 **44/128**, matched content fusion **41/128**, full metadata reranker **41/128**. Reranking had four gains and four losses against matched fusion. |
| Development backfill · 88 questions outside rule development | A **34/88** → C **35/88** (paired 95% CI **[-3.41, +5.68]** percentage points). Backfill remains a development diagnostic. |
| Separate Healthcare transfer check · 130 questions | E5 raw **40/130** → E5 with dates **50/130** (paired 95% CI **[-0.77, +16.15]** percentage points). |

We reproduced BM25 and E5, tested speaker and group cues against matched content fusion, and isolated date annotation by holding the ten ordered messages fixed. Codex reviewed all 61 formal score flips and eight sampled agreements. The [AI review](reports/defense_20261120/reliability/CONCLUSION.md) and [deterministic date check](results/date_verification_20261121/REPORT.md) are reported separately from the original automated scores.

## Repository map

| Path | Contents |
| --- | --- |
| [reports/](reports/README.md) | Final submission, offline defense and earlier reports |
| [results/](results/README.md) | Frozen run manifests, saved answers, original grades and diagnostics |
| [src/group_memory/](src/group_memory/) | Retrieval, metadata reranking, backfill and date-answer verification |
| [scripts/](scripts/) · [configs/](configs/) | Experiment entry points and configurations |
| [data/splits/](data/splits/) · [vendor/](vendor/) | Frozen question lists and upstream provenance |
| [tests/](tests/) · [docs/](docs/) | Regression tests, environment setup and literature sources |

## Verify saved results

From the repository root, set up the pinned GroupMemBench checkout and project environment. These checks do not load model weights or run inference.

```bash
bash scripts/fetch_upstream.sh
bash scripts/setup_environment.sh /path/to/python3.12
.venv/bin/python -m unittest discover -s tests -q
.venv/bin/python reports/submission_20261120/verify_saved_results.py
audit_dir=$(mktemp -d)
.venv/bin/python scripts/verify_date_answers.py --output-dir "$audit_dir/formal"
```

See the [reproduction guide](reports/submission_20261120/RESULTS_AND_REPRODUCTION.md) for model setup, retrieval and QA commands, and exact input records. Upstream benchmark code is MIT-licensed and its conversation data is CC BY 4.0. The split uses seed 42 and searches 30,000 historical messages per main domain. Model weights, the benchmark corpus and rebuildable indexes are set up locally. [Environment details](docs/MODELS_AND_ENVIRONMENT.md)
