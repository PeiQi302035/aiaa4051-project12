# Project 12 Results and Reproduction Guide

After fetching the pinned GroupMemBench snapshot and installing the Python dependencies, run `.venv/bin/python reports/submission_20261120/verify_saved_results.py` from the repository root. This reads saved files and checks the frozen inputs, original scores, matched backfill cases and paired intervals. [Verified counts](verified_counts.json) · [Setup](../../README.md#set-up-the-project)

## Main findings

- **Development baselines.** With the same 128 questions and Top 10 budget, BM25 scored 41/128, E5 44/128 and full metadata reranking 41/128. The reranking results include all six categories and the matching content-fusion control. [Baseline summary](../../results/dev128_20261116/analysis/baseline_summary.json) · [Controlled reranking results](../../results/soft_rerank_20261118/analysis/summary.json)
- **Held-out comparison.** E5 raw, E5 date-annotated, reply raw and reply date-annotated scored 84, 111, 81 and 107 out of 299. The E5 comparison pairs the same questions and retrieved messages. The paired 95% bootstrap interval for the +9.03-point gain is [4.01, 14.05], based on 50,000 draws at seed 299211. [Paired statistics](../defense_20261120/reliability/paired_stats.json) · [AI review notes (Chinese)](../defense_20261120/reliability/CONCLUSION.md)
- **Backfill diagnostic.** A is E5 with date annotation. C can replace one later message. The primary analysis covers the 88 development cases outside the 40 used for rule design, piloting or case review. It contains 17 changed contexts and moves from 34 to 35 correct, with a paired 95% interval of [-3.41, 5.68] percentage points. The original judge gave three gains and two losses. AI evidence review judged one of the apparent losses incorrect in both conditions, leaving three substantive gains and one loss. [Paired backfill summary](../../results/dev128_conditional_backfill_20261120_153145/paired_summary.md)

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
