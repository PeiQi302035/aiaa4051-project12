# Frozen experiment archive

The run directory names identify the original archives. Start with the [reproduction guide](../reports/submission_20261120/RESULTS_AND_REPRODUCTION.md) for verification commands and case-level links.

| Role | Archive | Start here |
| --- | --- | --- |
| Formal 299-question evaluation | [Four frozen conditions](final_eval299_20261119_210500/) | [Results and costs](final_eval299_20261119_210500/report.md) · [Manifest](final_eval299_20261119_210500/run_manifest.json) |
| Formal score reliability | [Date check](date_verification_20261121/) · [AI review](../reports/defense_20261120/reliability/CONCLUSION.md) | [Calendar-value analysis](date_verification_20261121/REPORT.md) · [Paired statistics](../reports/defense_20261120/reliability/paired_stats.json) |
| Development baselines and metadata | [Dev128](dev128_20261116/) · [Reranking and ablations](soft_rerank_20261118/) | [Baseline breakdown](dev128_20261116/analysis/baseline_summary.json) · [Reranker summary](soft_rerank_20261118/analysis/summary.json) |
| Development backfill | [Frozen dev128 comparison](dev128_conditional_backfill_20261120_153145/) | [Paired summary](dev128_conditional_backfill_20261120_153145/paired_summary.md) · [Decision](dev128_conditional_backfill_20261120_153145/decision.md) |
| Development prompt and replay | [Short-prompt audit](dev_date_binding_ai_audit_20261120_145849/) · [Event/version replay](event_memory_closeout_20261125/) | [Short-prompt comparison](dev_date_binding_ai_audit_20261120_145849/paired_summary.md) · [Original and replay reconciliation](event_memory_closeout_20261125/reconciliation_20261126/RECONCILIATION.md) |
| Separate Healthcare transfer check | [Frozen Healthcare run](healthcare_date_validation_20261121/) | [Transfer date verification](healthcare_date_validation_20261121/date_verification/REPORT.md) · [Manifest](healthcare_date_validation_20261121/run_manifest.json) |

Official scores come from the stored automatic judge. AI evidence review and deterministic calendar checks are additional analyses with their own coverage and denominators.
