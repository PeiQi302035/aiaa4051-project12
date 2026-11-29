# Project 12 Results and Reproduction Guide

After fetching the pinned GroupMemBench snapshot and installing the Python dependencies, run `.venv/bin/python reports/submission_20261120/verify_saved_results.py` from the repository root. This reads saved files and checks the frozen inputs, original scores, matched backfill cases and paired intervals. [Verified counts](verified_counts.json) · [Setup](../../README.md#set-up-the-project)

## Rebuild the saved results and deterministic date check

From the project root with the pinned upstream and Python dependencies present:

```bash
PYTHONPATH=src .venv/bin/python -B -m unittest discover -s tests -q
.venv/bin/python -B scripts/verify_date_answers.py --output-dir results/date_verification_replay
```

The second command runs the original saved-result verifier, rechecks 299 paired question IDs and 598 answer request hashes, and reconstructs the paired 95% interval with 50,000 draws at seed 299211. The recorded annotation trace must reconstruct every input by insertion alone. The command creates a fresh output directory.

Calendar eligibility uses the same explicit single-date question and date-only reference for both conditions. Known reference disputes are excluded before comparing the responses. The parser accepts ISO dates, unambiguous year-first or year-last numerical dates, and spelled-out English month formats with a four-digit year. It withholds a grade for partial dates, relative dates without an anchor, date ranges, invalid dates and additional answer text. The comparable denominator is the intersection of parsed answers, with the per-condition coverage shown separately. [Saved deterministic report](../../results/date_verification_20261121/REPORT.md) · [Every decision](../../results/date_verification_20261121/date_audit.jsonl) · [Summary](../../results/date_verification_20261121/summary.json)

All 49 tests passed in the current expanded repository suite. They cover month and year rollover, inclusive weekday resolution, embedded absolute dates, URL handling, timestamp failures, multiple relative expressions, immutable message order and the exclusion of references from retrieval and generation input. The frozen annotator requires the official timestamp header. An invalid calendar prefix raises when a relative date needs resolution. The code uses the date prefix and does not validate the time or timezone suffix. It leaves plain absolute dates and URLs unchanged, and can repeat a parenthetical date if already-annotated text is fed back through it. The production runs annotate only the raw context once. [Annotation tests](../../tests/test_date_annotation_pipeline.py) · [Calendar verifier tests](../../tests/test_date_verification.py)

## Healthcare comparison protocol

The pinned domain has 130 questions and 30,000 time-stamped messages. The preflight found no Healthcare question IDs in the archived development and design manifests it checked. The full domain list, model, prompt, decoder, date rule and bootstrap design were frozen before inference. Data for both conditions is retrieved once from the same E5 index and uses the original automated judge. [Preflight evidence](../../results/healthcare_date_validation_20261121/preflight.json) · [Frozen question list](../../results/healthcare_date_validation_20261121/selection_uids.json) · [Run manifest](../../results/healthcare_date_validation_20261121/run_manifest.json)

These commands reproduce the run protocol. For a repeat, replace the directory with a new path. The original local MLX serving configuration and weight checks must pass before inference. To rebuild the Healthcare analysis from the archived answers alone, run only the final command, with a fresh `--output-dir`. [Local model setup](../../docs/MODELS_AND_ENVIRONMENT.md)

```bash
python3 scripts/manage_mlx_server.py status
.venv/bin/python -B scripts/run_healthcare_date_validation.py preflight --run-dir results/healthcare_date_validation_20261121
.venv/bin/python -B scripts/run_healthcare_date_validation.py prepare --run-dir results/healthcare_date_validation_20261121
.venv/bin/python -B scripts/run_healthcare_date_validation.py qa --run-dir results/healthcare_date_validation_20261121
.venv/bin/python -B scripts/verify_date_answers.py --run-dir results/healthcare_date_validation_20261121 --output-dir results/healthcare_date_validation_20261121/date_verification
```

The completed comparison scored **40/130 → 50/130** under the original judge (+7.69 percentage points, paired 95% CI [−0.77, +16.15]). The interval includes zero. Temporal accuracy moved from 8/37 to 16/37 and abstention moved from 12/19 to 10/19. The calendar-only paired result was **9/31 → 16/31**, where both dates parsed. The QA stage took 43 minutes 13 seconds. It kept two answer generations that reached the output budget among the 260 saved predictions. [Per-type results and date check](../../results/healthcare_date_validation_20261121/date_verification/REPORT.md) · [QA resource measurements](../../results/healthcare_date_validation_20261121/qa_resources.json)

## Main findings

- **Development baselines.** With the same 128 questions and Top 10 budget, BM25 scored 41/128, E5 44/128 and full metadata reranking 41/128. The reranking results include all six categories and the matching content-fusion control. [Baseline summary](../../results/dev128_20261116/analysis/baseline_summary.json) · [Controlled reranking results](../../results/soft_rerank_20261118/analysis/summary.json)
- **Held-out comparison.** E5 raw, E5 date-annotated, reply raw and reply date-annotated scored 84, 111, 81 and 107 out of 299. The E5 comparison pairs the same questions and retrieved messages. The paired 95% bootstrap interval for the +9.03-point gain is [4.01, 14.05], based on 50,000 draws at seed 299211. [Paired statistics](../defense_20261120/reliability/paired_stats.json) · [AI review notes (Chinese)](../defense_20261120/reliability/CONCLUSION.md)
- **Backfill diagnostic.** A is E5 with date annotation. C can replace one later message. The primary analysis covers the 88 development cases outside the 40 used for rule design, piloting or case review. It contains 17 changed contexts and moves from 34 to 35 correct, with a paired 95% interval of [-3.41, 5.68] percentage points. The original judge gave three gains and two losses. AI evidence review judged one of the apparent losses incorrect in both conditions, leaving three substantive gains and one loss. [Paired backfill summary](../../results/dev128_conditional_backfill_20261120_153145/paired_summary.md)

## Event and version retrieval diagnostic

The closeout independently replays the teammate's committed method on the 128 development questions. It preserves the original E5-plus-dates baseline through exact request hashes and uses the same expanded pool for content fusion and version scoring. The review includes every question whose three automatic verdicts differ and two prespecified evidence probes, with probe priorities recorded before QA. The expanded repository suite passed all 49 tests. [Method and original run notes](../../docs/EVENT_MEMORY_EXPERIMENT.md) · [Replay manifest](../../results/event_memory_closeout_20261125/manifest.json) · [Frozen review rule](../../results/event_memory_closeout_20261125/review_plan.json) · [Paired results and evidence review](../../results/event_memory_closeout_20261125/EVIDENCE_REVIEW.md)

```bash
run=results/event_memory_replay
.venv/bin/python -B scripts/run_event_memory.py prepare --full-dev --run-dir "$run"
.venv/bin/python -B scripts/run_event_memory.py verify --run-dir "$run"
.venv/bin/python -B scripts/plan_event_memory.py --run-dir "$run"
.venv/bin/python -B scripts/run_event_memory.py qa --run-dir "$run"
```

For a review without inference, use the saved QA files from both runs alongside the archived retrieval and selection traces. The two archives contain byte-identical prepared inputs. The reconciliation traces three changes in grades to different answers generated for identical requests. The QA step requires the original loopback MLX server and pinned model. [Reconciliation and original files](../../results/event_memory_closeout_20261125/reconciliation_20261126/RECONCILIATION.md)

## Trace representative examples

Search each question ID in the paired predictions, then search for the message ID in the actual prompt context. The backfill field `original_e5_rank` records the pre-swap rank and `rank` records the position shown to the model. [Held-out evidence review](../../results/final_eval299_20261119_210500/evidence_audit.md) · [Backfill paired predictions](../../results/dev128_conditional_backfill_20261120_153145/paired_per_question.jsonl) · [Context A](../../results/dev128_conditional_backfill_20261120_153145/context_A.jsonl) · [Context C](../../results/dev128_conditional_backfill_20261120_153145/context_C.jsonl)

| Question | Evidence | What changed |
| --- | --- | --- |
| Finance/temporal/temporal_8 | Msg_17526 | July 27 was the posting date. “By Tuesday” resolves to July 29, which appears in the annotated answer. |
| Finance/multi_hop/multi_hop_1 | Msg_3651 (E5 #26 to slot #8) | Backfill recovered the Reporting deadline and the answer moved from July 27 to July 18. |
| Technology/multi_hop/multi_hop_13 | Msg_1926 (slot #7) replaced by Msg_4094 (E5 #72) | Removing the only explicit instruction for duplicate handling before replay caused the new answer to omit the order. |
| Finance/multi_hop/multi_hop_17 | Msg_19653 (E5 #31 to slot #10) | The context gained the feedback schema. The answer still chose the pilot-flow suggestion in Msg_9071. |
| Finance/multi_hop/multi_hop_39 | Msg_20898 in both contexts | The automated judge accepted A despite its missing reporting timing. C supplied timing but misidentified ownership of the control mapping. The evidence audit judged both answers incorrect. |

## Configuration, commands and original outputs

| Material | Source |
| --- | --- |
| Held-out configuration and run protocol | [Run manifest](../../results/final_eval299_20261119_210500/run_manifest.json) · [Baseline configuration](../../results/final_eval299_20261119_210500/baseline_config.json) · [Answer prompt](../../results/final_eval299_20261119_210500/agent_system.txt) · [Judge prompt](../../results/final_eval299_20261119_210500/judge_system.txt) |
| Held-out production code | [Prepare held-out run](../../scripts/prepare_final_eval299.py) · [Run and exact reuse](../../scripts/run_final_eval299.py) · [Date annotation](../../scripts/prepare_date_annotation_qa.py) |
| Original answers and automated grades | [E5 raw](../../results/final_eval299_20261119_210500/qa_dense.jsonl) · [E5 date-annotated](../../results/final_eval299_20261119_210500/qa_dense_inline.jsonl) · [Reply raw](../../results/final_eval299_20261119_210500/qa_reply_phase_action_date.jsonl) · [Reply date-annotated](../../results/final_eval299_20261119_210500/qa_reply_phase_action_date_inline.jsonl) |
| Backfill configuration and replay | [Sample manifest](../../results/dev128_conditional_backfill_20261120_153145/sample_manifest.json) · [Frozen inputs](../../results/dev128_conditional_backfill_20261120_153145/freeze.json) · [C configuration](../../results/dev128_conditional_backfill_20261120_153145/config.json) · [Actual run commands](../../results/dev128_conditional_backfill_20261120_153145/commands.txt) · [Selection rule](../../src/group_memory/conditional_backfill.py) |
| Costs | [Held-out resource report](../../results/final_eval299_20261119_210500/report.md) · [Development reranker measurements](../../results/soft_rerank_20261118/analysis/resource_accuracy_table.csv) · [Backfill QA measurements](../../results/dev128_conditional_backfill_20261120_153145/qa_run.json) |

Use a fresh run directory for new inference. The figures in the report and demo come from the archived outputs.

The [final report PDF](COURSE_REPORT_FINAL.pdf) is the double-spaced edition of the group-selected merged report. Build it with pdfLaTeX from the repository root:

```bash
report_build=$(mktemp -d)
for pass in 1 2; do
  pdflatex -halt-on-error -interaction=nonstopmode -output-directory="$report_build" \
    reports/submission_20261120/COURSE_REPORT_FINAL.tex || exit 1
done
```

The build writes the PDF to `$report_build`. Use ReportLab to rebuild the earlier report layout and workflow SVG or the current poster:

```bash
python reports/submission_20261120/render_report.py
python reports/submission_20261120/render_poster.py
```

The report renderer writes to [the archived layout PDF](archive/COURSE_REPORT_LAYOUT_DRAFT.pdf). Use `--check` to check its page fit. The offline demo guide gives the HTML and backup PDF replay commands. [Demo build and browser checks](../defense_20261120/README.md)

## Report editions and poster source

The group selected the merged report on 29 November. The [LaTeX source](COURSE_REPORT_FINAL.tex) preserves its links to the frozen run and reproducer at commit `2296714`. The earlier [Markdown draft](COURSE_REPORT_FINAL.md) remains at its historical path because the saved-results date verifier records its checksum. The [A1 poster](POSTER_FINAL.pdf) includes date-rule theory and selected clickable references. [Literature source ledger](../../docs/literature_sources.json)
