# Project 12 Poster Script

Aim for about one minute per speaker. Say “condition A” or “condition C” when referring to backfill so the experimental labels are distinct from the speaker assignments.

## Speaker 1 · Problem, method and one successful case

“Group chat answers often depend on who said something, in which channel and about which action. A message can be posted on Sunday and set a Tuesday deadline. Our final method retrieves ten messages with E5, then uses each message's own timestamp to annotate expressions such as ‘tomorrow’ and ‘by Friday.’ We also tested whether speaker, group and phase information could improve selection. In this development example, swapping in Msg_3651 recovered the deadline for Reporting to validate against the same standard. The answer changed from July 27 to July 18.”

Point to the pipeline and the evidence-recovery example. For the code interview, open [date annotation](../../scripts/prepare_date_annotation_qa.py) and [backfill selection](../../src/group_memory/conditional_backfill.py). Explain where question metadata enters the code and where the gold answer first enters judging.

## Speaker 2 · Main results, efficiency and judge reliability

“On 128 development questions, BM25 scored 41, E5 scored 44, and the full metadata reranker scored 41. The held-out comparison contains 299 questions. Keeping the same E5 messages and model, date annotation moved the automated score from 84 to 111, a 9.03-point gain. The paired interval runs from 4.01 to 14.05 percentage points. Annotation required no additional model calls. Our AI evidence audit examined 61 grading disagreements and eight sampled agreements, and confirmed 24 substantive gains and eight regressions.”

Point to the main chart. Use the [reproduction guide](RESULTS_AND_REPRODUCTION.md) to trace the count to the original answer and judge records. Explain why the audit is separate from the original automatic score.

## Speaker 3 · Two kinds of failure and the decision

“One question asks what happens first. Backfill removed Msg_1926, the only retrieved message that explicitly ordered duplicate handling before replay. The new answer omitted the order. In another question the correct feedback schema was present in Msg_19653, yet the model selected the pilot-flow suggestion from Msg_9071. One failure happened at retrieval and the other at generation. Across the 88 questions outside backfill development, the original automated result was 34 versus 35. The paired interval includes zero. We keep backfill as a diagnostic and choose the simpler E5 with deterministic date annotation.”

Point to the two failure cards. Show [paired A/C outputs](../../results/dev128_conditional_backfill_20261120_153145/paired_per_question.jsonl) if asked for the original trajectories.

## Likely questions

| Question | Answer |
| --- | --- |
| How can date annotation help a non-temporal question? | A multi-hop or ambiguous-term question can require a date to identify the applicable version or action. Exact mechanisms need evidence review at the question level. |
| Why report 88 and 40 separately? | Forty development questions contributed to backfill design, evidence review or piloting. The primary diagnostic uses the remaining 88 questions. |
| Why keep the automated judge results? | The automated judge is frozen and applied consistently across conditions. The AI evidence review records grading disagreements separately and covers a selected sample. |
| What was the main computational cost? | The four held-out QA conditions took about 3 h 29 min altogether. The date rule itself sends no model requests. |
