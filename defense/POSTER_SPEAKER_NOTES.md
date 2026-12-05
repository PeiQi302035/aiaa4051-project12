# Project 12 poster walkthrough

Target: 7.5 minutes including pointing and handovers; reserve 2.5 minutes for questions within the ten-minute session. Rehearse aloud and adjust to actual pace.

| Time | Speaker | Point to |
| --- | --- | --- |
| 0:00–2:30 | Peidong Wang | Left column from the RQ1 method through the development results, the `Msg_18926` regression and the `Msg_9070` recovery |
| 2:30–5:00 | Shing Yuet ZHANG | Right column from the RQ2 method through the paired counts and cost, then the headline cards and the lower-left `Msg_17526` case |
| 5:00–7:30 | Qibo Cai | Lower-right `Msg_23136` case, the calendar check in the RQ2 column and the bottom conclusion |

## 1. Peidong Wang — selection versus interpretation

> Our task is to answer questions from a multi-party conversation history, or abstain when the history does not support an answer. A memory system must identify the right participant, event and conversational phase, then interpret the evidence it retrieves.
>
> We tested those steps separately. The left column follows our metadata reranking experiment on 128 development questions from method to result. The right column follows date annotation on 299 held-out questions. The three cards under the title summarize the held-out experiment.
>
> For selection, BM25 and E5 supply a shared pool of one hundred candidates. Both methods select ten messages and use the same redundancy penalty. The full reranker adds group, phase, speaker and responsibility features. The matched fusion control sets those feature weights to zero.
>
> In the chat example, “my blocker” refers to User Nine in Review Engine Implementation. Fusion uses User Four's “Security stamp” from Define Requirements. Reranking brings in message 9070 at rank seven and returns User Nine's “Platform alignment on access patterns.” The new message matches both the speaker and the phase.
>
> Across 128 development questions, matched fusion and the full reranker each score 41. Four answers improve and four regress. In one regression, message 18926 moves from rank seven to rank three. It asks BI and accounting to confirm the mappings on July fifth. The model answers July twenty-fifth, the date of message 21852, a separate request about reporting requirements from the same analyst. The correct evidence is still present. Shing Yuet will now show the intervention that keeps retrieved evidence fixed.

Pointing pause. Stay in the left column. Trace the shared pool into the two selectors, show the speaker recovery below the results, then point to the `Msg_18926` sentence beside the four gains and four losses.

Evidence: [reranking summary](../results/soft_rerank_20261118/analysis/summary.json), [speaker recovery and date regression](../results/soft_rerank_20261118/analysis/review_cases.json).

## 2. Shing Yuet ZHANG — paired result and cost

> Both arms of our second experiment receive the same ten E5 message IDs in the same order. We checked this invariant on all two hundred and ninety-nine held-out pairs. The annotator makes selected relative dates explicit beside the original wording.
>
> The lower-left case shows message 17526. A Sunday post on July twenty-seventh asks Procurement to finish the vendor pack by Tuesday. The rule uses the weekday offset to add July twenty-ninth. The raw answer gives July twenty-seventh, the posting date. The annotated answer gives July twenty-ninth, the deadline. The rule assumes the posting date is the right anchor and the event falls zero to six days after it.
>
> Under the title, the first card shows automated correctness rising from eighty-four to one hundred and eleven out of two hundred and ninety-nine. Both arms use the same prompts, budgets, answer model and judge. The four paired counts in the right column show forty-four gains and seventeen losses. Sixty-seven answers stay correct and one hundred and seventy-one stay wrong.
>
> The net difference is nine point zero three percentage points. The paired question-bootstrap interval is four point zero one to fourteen point zero five. It describes uncertainty conditional on the saved outputs, rather than repeated generation.
>
> The two cards beside the main result show why the average needs context. Temporal answers rise from twelve to twenty-four out of fifty-seven, while correct abstentions fall from twenty-two to nineteen out of forty. These are descriptive results. A clearer deadline helps when the evidence answers the question. The model still has to check answerability.
>
> The intervention adds two point five five percent logical input tokens and no extra logical model calls. Recorded logical request time rises by one point two four minutes, with the same measured peak model allocation. Logical time includes reused requests. Qibo will show the case next to the Procurement deadline, where a correct date conversion still leaves the requested information missing.

Pointing pause. Follow the RQ2 method down the right column to the paired counts and cost. Use the three cards below the title to show the two subgroup directions. Point to the left card of the bottom case study when describing the Procurement answer.

Evidence: [formal comparison and resources](../results/final_eval299_20261119_210500/comparison.json), [paired verification](../submission/VERIFIED_EVIDENCE.json).

## 3. Qibo Cai — failures, scope and conclusion

> Compare the two cases at the bottom. The Procurement message states a deadline. In message 23136, Legal is asked to post the exact timestamp today. The annotator correctly expands today to July seventeenth, which dates the request to supply the timestamp. The timestamp itself is still missing.
>
> The raw answer correctly says the stamp time is missing. The annotated answer gives July seventeenth and is scored incorrect. Both runs see the same ordered messages. The two cards show a supported deadline and a request date mistaken for the missing value. This is one of the abstention regressions.
>
> Because the same model generates and judges, we also compare explicit dates with single-date references. On all ninety-four eligible held-out questions, matches rise from twenty-three to forty-five. Among the sixty-three questions where both saved answers parse, matches rise from twenty-three to thirty-six. That subset shows gains in date values even when both answers already give a parseable date.
>
> We selected E5 with inline date annotation for the evaluated setting. It makes relevant deadlines explicit at small measured overhead. A system still has to match the date to the event in the question and abstain when the required information is missing. Thank you; we welcome questions.

Pointing pause. Compare the two case cards, then point back to the two calendar rows in the right column. Finish at the bottom banner. Save the group case, backfill, Healthcare and Dev Replay details for Q&A.

Evidence: [saved answer and evidence review](../reports/defense_20261120/reliability/AI_REVIEW_TABLE.md), [calendar snapshot](../submission/CALENDAR_VERIFICATION.json).

## Short answers for Q&A

- **Why 94 and 63 formal calendar questions?** Ninety-four pass the archived reference/question eligibility rule; sixty-three of those have two parseable saved answers. The latter is an answer-dependent diagnostic, not the full endpoint. Neither is general QA accuracy.
- **Why Healthcare 51 versus 52?** Fifty-one is the original strict set. The reference-only sensitivity set adds multi_hop_39, excluded by the original compound/time-specific filter. Results are 9 to 22/51 versus 9 to 23/52. No answer or grade changed.
- **Did the overall result transfer to Healthcare?** Automated correctness rose from 40/130 to 50/130. The paired 95% interval is [−0.77, 16.15] percentage points, so the overall transfer effect remains uncertain.
- **Semantic improvement or formatting?** Both-parse gains support some corrected date values; the full endpoint also rewards explicitness. Neither establishes full semantics. The AI audit is partially blinded, not independent human validation.
- **What does the formula guarantee?** A unique first matching weekday within zero to six days. The post must be the intended anchor. Quoted instructions, event confusion, later-week deadlines and time zones can violate the assumptions.
- **What does the July 25 regression show?** Message 18926 gives the July 5 mapping request and moves to rank three. Both contexts also contain message 21852, a July 25 request about which fields belong in the requirements spec. The wrong answer matches that other date. Several context changes happened together, so the archive supports an evidence-use failure while leaving the effect of rank alone unresolved.
- **What other cases show retrieval failure and recovery?** On dev128, message 15937 adds the Regulatory Compliance Program field-map instruction at rank nine. In a separate backfill diagnostic, removing message 1926 loses the only ordering instruction, and adding message 19653 supplies the feedback schema while the model still gives the pilot flow. The [report](../submission/COURSE_REPORT_FINAL.pdf) documents these cases.
- **Does the CI measure model stability?** No. It resamples saved question outcomes, not repeated generations. Questions sharing conversations may also be dependent.
- **Why unchanged memory?** The recorded E5 peak allocation is the same at the reported precision. This is a local observation, not a general zero-memory-cost guarantee.
- **Can an examiner check the numbers offline?** From submission/, run python verify_evidence.py .. and python check_calendar.py .. --check. They need NumPy, but no model server or upstream download. The ZIP includes the records; the QR leads to a private repository.
- **Why did replay scores change?** All 384 answer requests matched; A was reused, B/V produced 31 different answers and three changed grades. Scores were 48/49/49 originally and 48/47/50 on replay. The generation-variation source remains undetermined. Open [reconciliation](../results/event_memory_closeout_20261125/reconciliation_20261126/RECONCILIATION.md) only if asked.

## Rehearsal check

Each member should explain their panel and trace one result to its source. Rehearse transitions, denominators, logical versus incremental cost, and AI review versus human adjudication. Use the poster for the main talk; the offline demo is backup material.
