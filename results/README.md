# Experiment results

These records accompany the [final report](../submission/COURSE_REPORT_FINAL.pdf) and [poster](../submission/POSTER_FINAL.pdf). The QA JSONL files retain the saved answers and original automated grades. Codex evidence reviews and deterministic date checks use their own denominators.

## Formal evaluations

| Experiment | Original automated result | Files |
| --- | --- | --- |
| **RQ1: held-out raw retrieval** | BM25 **103/299**, E5 **84/299**, full metadata reranker **97/299**. The full reranker is +4.35 pp vs E5 and −2.01 pp vs BM25. Both paired intervals include zero. | [Results by question type and paired intervals](part3_eval299_20261208/REPORT.md) · [Summary JSON](part3_eval299_20261208/summary.json) · [Speaker/group AI review](part3_eval299_20261208/AI_SCOPE_REVIEW.md) |
| **RQ2: date annotation with unchanged E5 Top 10** | **84/299 → 111/299**, +9.03 pp, paired 95% CI [+4.01, +14.05]. There are 44 gains and 17 losses. | [Four-arm results and costs](final_eval299_20261119_210500/comparison.json) · [Evidence cases](final_eval299_20261119_210500/evidence_audit.md) |
| **Healthcare transfer** | **40/130 → 50/130**, +7.69 pp, paired 95% CI [−0.77, +16.15]. | [Summary by question type and calendar check](healthcare_date_validation_20261121/date_verification/summary.json) · [Frozen run](healthcare_date_validation_20261121/run_manifest.json) |

- RQ1 saved QA: [BM25](part3_eval299_20261208/qa_bm25.jsonl), [E5](part3_eval299_20261208/qa_dense.jsonl), [full reranker](part3_eval299_20261208/qa_full.jsonl). [Run manifest](part3_eval299_20261208/run_manifest.json) · [Commands](part3_eval299_20261208/commands.txt)
- RQ2 saved QA: [E5 raw](final_eval299_20261119_210500/qa_dense.jsonl), [E5 plus dates](final_eval299_20261119_210500/qa_dense_inline.jsonl), [reply/date selection raw](final_eval299_20261119_210500/qa_reply_phase_action_date.jsonl), [reply/date selection plus dates](final_eval299_20261119_210500/qa_reply_phase_action_date_inline.jsonl). [Run manifest](final_eval299_20261119_210500/run_manifest.json)
- The deterministic date check found **23/94 → 45/94** explicit matches on eligible Finance/Technology questions and **9/51 → 22/51** on the primary Healthcare subset. [Formal date summary](date_verification_20261121/summary.json) · [Per-question date audit](date_verification_20261121/date_audit.jsonl)
- The 69-pair Codex evidence review covers 61 automatic flips and eight sampled agreements. [Review table and message evidence](https://github.com/PeiQi302035/aiaa4051-project12/blob/8d1a37f7c59c1df512421845adc465727308bd79/reports/defense_20261120/reliability/AI_REVIEW_TABLE.md)

## Development diagnostics

| Experiment | Files |
| --- | --- |
| Dev128 baselines and failure taxonomy | [Baseline summary](dev128_20261116/analysis/baseline_summary.json) · [96-record AI review distribution](dev128_20261116/analysis/review_summary.json) |
| Matched metadata ablation | [Scores and paired outcomes](soft_rerank_20261118/analysis/summary.json) · [Speaker and group examples](soft_rerank_20261118/analysis/review_cases.json) |
| One-swap backfill | [Paired results on the 88-question primary subset and full dev128](dev128_conditional_backfill_20261120_153145/paired_summary.json) |
| Short date-binding prompt | [Archived 40-question AI review](https://github.com/PeiQi302035/aiaa4051-project12/blob/8d1a37f7c59c1df512421845adc465727308bd79/results/dev_date_binding_ai_audit_20261120_145849/paired_summary.md) |
| Event/version retrieval replay | [Comparison of the two dev128 runs](event_memory_closeout_20261125/reconciliation_20261126/comparison.json) |

The [archived reproduction guide](https://github.com/PeiQi302035/aiaa4051-project12/blob/8d1a37f7c59c1df512421845adc465727308bd79/docs/REPRODUCTION.md) documents the original commands and dependencies. Full reruns require the pinned benchmark and local models. The saved QA, ranked messages, and evaluation manifests are available here for inspection.
