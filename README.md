# AIAA4051 Project 12 · Evidence Selection and Date Grounding

We studied how language models retrieve and use evidence from long multi-party conversations. Our final method retrieves ten messages with E5 and adds absolute dates next to relative date expressions using each message's timestamp. It uses the same local 4-bit Qwen3-4B answer model and judge as the raw-context baseline.

## Course deliverables

| Material | Open |
| --- | --- |
| Final English report | [Report PDF](submission/COURSE_REPORT_FINAL.pdf) |
| Final English poster | [56 × 86 cm portrait poster PDF](submission/POSTER_FINAL.pdf) · [Printable PDF](submission/print/poster.pdf) |
| Offline defense | [Download the standalone HTML](defense/demo/index.html) · [Backup PDF](defense/demo/DEFENSE_BACKUP.pdf) |
| Rehearsal | [10-minute three-speaker English script and Q&A](defense/POSTER_SPEAKER_NOTES.md) · [Offline demo script](defense/OFFLINE_DEFENSE_SCRIPT.md) · [Offline demo speaker order](defense/DEFENSE_ROUTE.md) |
| Reproduction | [Results and reproduction guide](docs/REPRODUCTION.md) · [Experiment archive index](results/README.md) |

On GitHub, use **Download raw file** on the rehearsal script or HTML file to save a local copy. The HTML presentation works offline. The [submission index](submission/README.md) groups the final deliverables. The [defense index](defense/README.md) groups the onsite materials.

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
| [submission/](submission/README.md) | Final report, poster and their sources |
| [defense/](defense/README.md) | Offline presentation, backup and rehearsal materials |
| [reports/](reports/README.md) | Paired evidence reviews and saved-result verifier |
| [results/](results/README.md) | Frozen run manifests, saved answers, original grades and diagnostics |
| [src/group_memory/](src/group_memory/) | Retrieval, metadata reranking, backfill and date-answer verification |
| [scripts/](scripts/) · [configs/](configs/) | Experiment entry points and configurations |
| [data/splits/](data/splits/) · [vendor/](vendor/) | Frozen question lists and upstream provenance |
| [tests/](tests/) · [docs/](docs/) | Regression tests, environment setup and literature sources |

## Verify saved results

For the report and poster, the bundled records can be checked with Python 3.10+ and NumPy, without a model server or upstream download:

```bash
python submission/verify_evidence.py .
python submission/check_calendar.py . --check
```

These checks cover the formal scores, paired intervals, resource costs, source-answer links and calendar subset definitions. The [submission guide](submission/README.md) documents the strict Healthcare denominator of 51 and the 52-question sensitivity analysis; the [revision notes](submission/IMPROVEMENT_NOTES.md) describe the final report and poster updates.

For the original full verification suite, set up the pinned GroupMemBench checkout and project environment from the repository root. These checks do not load model weights or run inference.

```bash
bash scripts/fetch_upstream.sh
bash scripts/setup_environment.sh /path/to/python3.12
.venv/bin/python -m unittest discover -s tests -q
.venv/bin/python reports/submission_20261120/verify_saved_results.py
audit_dir=$(mktemp -d)
.venv/bin/python scripts/verify_date_answers.py --output-dir "$audit_dir/formal"
```

See the [reproduction guide](docs/REPRODUCTION.md) for model setup, retrieval and QA commands, and exact input records. Upstream benchmark code is MIT-licensed and its conversation data is CC BY 4.0. The split uses seed 42 and searches 30,000 historical messages per main domain. Model weights, the benchmark corpus and rebuildable indexes are set up locally. [Environment details](docs/MODELS_AND_ENVIRONMENT.md)
