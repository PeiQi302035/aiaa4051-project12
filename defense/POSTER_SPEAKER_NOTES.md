# Project 12 poster walkthrough

Target: 7.5 minutes including pointing and handovers; reserve 2.5 minutes for questions within the ten-minute session. Rehearse aloud and adjust to actual pace.

| Time | Speaker | Point to |
| --- | --- | --- |
| 0:00–2:30 | Peidong Wang | Chat diagram, RQ1 Dev128 metadata diagram and development bars |
| 2:30–5:00 | Shing Yuet ZHANG | Right-hand date diagram, headline scores below the title, paired matrix and resource box |
| 5:00–7:30 | Qibo Cai | Report's paired retrieval cases, formal calendar check and conclusion |

## 1. Peidong Wang — selection versus interpretation

> Our task is to answer questions from a multi-party conversation history, or abstain when the history does not support an answer. A memory system must identify the right participant, event and conversational phase, then interpret the evidence it retrieves.
>
> We tested those steps separately. The left diagram is our metadata reranking experiment on 128 development questions. The right diagram is our date annotation experiment on 299 held-out questions. The scores below the title belong to the held-out experiment.
>
> For selection, BM25 and E5 supply a shared pool of one hundred candidates. Both methods select ten messages and use the same redundancy penalty. The full reranker adds group, phase, speaker and responsibility features. The matched fusion control sets those feature weights to zero.
>
> In the chat example, “my blocker” refers to User Nine in Review Engine Implementation. Fusion uses User Four's “Security stamp” from Define Requirements. Reranking brings in message 9070 at rank seven and returns User Nine's “Platform alignment on access patterns.” The new message matches both the speaker and the phase.
>
> Across all one hundred and twenty-eight development questions, matched fusion and the full reranker each score forty-one. Four answers improve and four regress. Metadata changes evidence sets without establishing a net improvement. Shing Yuet will now show the intervention that keeps retrieved evidence fixed.

Pointing pause. Trace the two matched selectors in the left method column, then point to their two equal bars in the development chart.

Evidence: [reranking summary](../results/soft_rerank_20261118/analysis/summary.json), [speaker cases](../results/soft_rerank_20261118/analysis/review_cases.json).

## 2. Shing Yuet ZHANG — paired result and cost

> Both arms of our second experiment receive the same ten E5 message IDs in the same order. We checked this invariant on all two hundred and ninety-nine held-out pairs. The annotator makes selected relative dates explicit beside the original wording.
>
> In message 17526, a Sunday post on July twenty-seventh says “by Tuesday EOD.” The rule uses the posting date and the weekday offset to add July twenty-ninth. The raw answer gives the posting date. The annotated answer gives the deadline. The conversion assumes the post is the anchor and the deadline is zero to six days after posting.
>
> Under the title, the first card shows automated correctness rising from eighty-four to one hundred and eleven out of two hundred and ninety-nine. Both arms use the same prompts, budgets, answer model and judge. In the paired matrix, forty-four answers improve and seventeen regress. Sixty-seven stay correct and one hundred and seventy-one stay wrong.
>
> The net difference is nine point zero three percentage points. The paired question-bootstrap interval is four point zero one to fourteen point zero five. It describes uncertainty conditional on the saved outputs, rather than repeated generation.
>
> The two cards beside the main result show why the average needs context. Temporal answers rise from twelve to twenty-four out of fifty-seven, while correct abstentions fall from twenty-two to nineteen out of forty. These are descriptive results. A clearer deadline helps when the evidence answers the question. The model still has to check answerability.
>
> The intervention adds two point five five percent logical input tokens and no extra logical model calls. Recorded logical request time rises by one point two four minutes, with the same measured peak model allocation. Logical time charges reused requests; incremental runtime depends on caching. Qibo will explain what remains unresolved.

Pointing pause. Start at the three cards below the title, then use the matrix to show where the net gain comes from. The lower-left plot gives the six question types if asked for detail.

Evidence: [formal comparison and resources](../results/final_eval299_20261119_210500/comparison.json), [paired verification](../submission/VERIFIED_EVIDENCE.json).

## 3. Qibo Cai — failures, scope and conclusion

> The report puts the speaker case beside a group case. For the speaker, message 9070 restores User Nine's blocker. For the group, message 15937 enters at rank nine from the Regulatory Compliance Program and ties the field-map instruction to July seventeenth. The fusion answer was July sixteenth. Both cases illustrate useful context changes. The full dev128 comparison still has four gains and four losses.
>
> A separate backfill case shows what can go wrong. Swapping out message 1926 removes the only instruction to handle duplicates before replay. Another swap adds the correct feedback schema, yet the answer still describes the pilot flow. These cases separate loss of evidence from failure to use it.
>
> Because the same model generates and judges, we also compare explicit dates with single-date references. On all ninety-four eligible held-out questions, matches rise from twenty-three to forty-five. Among the sixty-three questions where both saved answers parse, matches rise from twenty-three to thirty-six. That subset shows gains in date values even when both answers already give a parseable date.
>
> Our conclusion is that date annotation helps interpretation in this evaluated pipeline at small measured overhead. It does not recover missing evidence or guarantee the right event. Next steps are untouched evaluation of the full metadata reranker and blinded human adjudication. Thank you; we welcome questions.

Pointing pause. Point to the chat case, then the report's side-by-side table if it is open. Indicate the two calendar columns and finish at the bottom banner. Save Healthcare and Dev Replay details for Q&A.

Evidence: [paired retrieval cases](../results/soft_rerank_20261118/analysis/review_cases.json), [backfill cases](../results/dev128_conditional_backfill_20261120_153145/paired_per_question.jsonl), [calendar snapshot](../submission/CALENDAR_VERIFICATION.json).

## Short answers for Q&A

- **Why 94 and 63 formal calendar questions?** Ninety-four pass the archived reference/question eligibility rule; sixty-three of those have two parseable saved answers. The latter is an answer-dependent diagnostic, not the full endpoint. Neither is general QA accuracy.
- **Why Healthcare 51 versus 52?** Fifty-one is the original strict set. The reference-only sensitivity set adds multi_hop_39, excluded by the original compound/time-specific filter. Results are 9 to 22/51 versus 9 to 23/52. No answer or grade changed.
- **Did the overall result transfer to Healthcare?** Automated correctness rose from 40/130 to 50/130. The paired 95% interval is [−0.77, 16.15] percentage points, so the overall transfer effect remains uncertain.
- **Semantic improvement or formatting?** Both-parse gains support some corrected date values; the full endpoint also rewards explicitness. Neither establishes full semantics. The AI audit is partially blinded, not independent human validation.
- **What does the formula guarantee?** A unique first matching weekday within zero to six days. The post must be the intended anchor. Quoted instructions, event confusion, later-week deadlines and time zones can violate the assumptions.
- **Why did retrieval not improve?** Four gains and four losses. Features may rarely match, support may be absent, or a replacement may remove another required fact. These are diagnostics, not isolated causal frequencies.
- **Does the CI measure model stability?** No. It resamples saved question outcomes, not repeated generations. Questions sharing conversations may also be dependent.
- **Why unchanged memory?** The recorded E5 peak allocation is the same at the reported precision. This is a local observation, not a general zero-memory-cost guarantee.
- **Can an examiner check the numbers offline?** From submission/, run python verify_evidence.py .. and python check_calendar.py .. --check. They need NumPy, but no model server or upstream download. The ZIP includes the records; the QR leads to a private repository.
- **Why did replay scores change?** All 384 answer requests matched; A was reused, B/V produced 31 different answers and three changed grades. Scores were 48/49/49 originally and 48/47/50 on replay. The generation-variation source remains undetermined. Open [reconciliation](../results/event_memory_closeout_20261125/reconciliation_20261126/RECONCILIATION.md) only if asked.

## Rehearsal check

Each member should explain their panel and trace one result to its source. Rehearse transitions, denominators, logical versus incremental cost, and AI review versus human adjudication. Use the poster for the main talk; the offline demo is backup material.
