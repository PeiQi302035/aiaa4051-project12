# Project 12 poster walkthrough

Target: 7.5 minutes including pointing and handovers; reserve 2.5 minutes for questions within the ten-minute session. Rehearse aloud and adjust to actual pace.

| Time | Speaker | Point to |
| --- | --- | --- |
| 0:00–2:30 | Peidong Wang | Top-left chat diagram, research questions, left retrieval diagram |
| 2:30–5:00 | Shing Yuet ZHANG | Right calendar diagram, main result bars, paired matrix, resource box and lower-left question-type plot |
| 5:00–7:30 | Qibo Cai | Speaker case interpretation, lower-right Healthcare interval, calendar subsets and conclusion |

## 1. Peidong Wang — selection versus interpretation

> Our task is to answer questions from a multi-party conversation history, or abstain when the history does not support an answer. A memory system must identify the right participant, event and conversational phase, then interpret the evidence it retrieves.
>
> Consider the first example. A message posted on Sunday, July twenty-seventh, says “by Tuesday EOD.” The posting date is July twenty-seventh, but the deadline is July twenty-ninth. Retrieving the message and understanding its date are different problems. This motivates our two questions: can metadata improve selection, and can date grounding help when selection is fixed?
>
> For selection, BM25 and E5 supply a shared pool of one hundred candidates. Both methods select ten messages and use the same redundancy penalty. The full reranker adds group, phase, speaker and responsibility features. This matched control examines the additional metadata heuristic, rather than merely combining two retrievers.
>
> The speaker case shows a local success. “My blocker” refers to User Nine in the Review Engine phase. Fusion uses User Four's “Security stamp.” Reranking brings in User Nine's message at rank seven and returns “Platform alignment on access patterns.” Speaker and phase features act together, so we do not attribute the improvement to either alone.
>
> Across all one hundred and twenty-eight development questions, matched fusion and the full reranker each score forty-one. Four answers improve and four regress. Metadata changes evidence sets without establishing a net improvement. Shing Yuet will now show the intervention that keeps retrieved evidence fixed.

Pointing pause: trace the two matched selectors in the left method column before giving the null result. Do not describe the metadata comparison as held-out evaluation.

Evidence: [reranking summary](../results/soft_rerank_20261118/analysis/summary.json), [speaker cases](../results/soft_rerank_20261118/analysis/review_cases.json).

## 2. Shing Yuet ZHANG — paired result and cost

> Both arms of our second experiment receive the same ten E5 message IDs in the same order. We checked this invariant on all two hundred and ninety-nine held-out pairs. The annotator makes selected relative dates explicit beside the original wording.
>
> For “by Tuesday,” the weekday difference modulo seven gives the unique offset from zero to six. It selects the first matching day on or after the post, including the same day. This reasoning is valid only if the posting date is the intended anchor and the deadline falls in that window. It does not prove that the model chose the right event.
>
> Both arms use the same prompts, budgets, answer model and judge. Automated correctness rises from eighty-four to one hundred and eleven out of two hundred and ninety-nine. The paired-outcome matrix records forty-four gains and seventeen losses; sixty-seven answers stay correct and one hundred and seventy-one stay wrong.
>
> The net difference is nine point zero three percentage points. The paired question-bootstrap interval is four point zero one to fourteen point zero five. It describes uncertainty conditional on the saved outputs, rather than repeated generation.
>
> The benefit is uneven. Temporal answers rise from twelve to twenty-four out of fifty-seven; correct abstentions fall from twenty-two to nineteen out of forty. Explicit dates can clarify a deadline without establishing answerability.
>
> The intervention adds two point five five percent logical input tokens and no extra logical model calls. Recorded logical request time rises by one point two four minutes, with the same measured peak model allocation. Logical time charges reused requests; incremental runtime depends on caching. Qibo will explain what remains unresolved.

Pointing pause: show gains and losses together in the matrix, then the temporal and abstention contrasts in the lower-left question-type plot. Hollow blue markers are raw answers; filled teal markers are annotated answers. An overlapping pair means no aggregate change. Distinguish percentage points from percent improvement.

Evidence: [formal comparison and resources](../results/final_eval299_20261119_210500/comparison.json), [paired verification](../submission/VERIFIED_EVIDENCE.json).

## 3. Qibo Cai — failures, scope and conclusion

> The speaker case illustrates a local recovery, but four gains and four losses cancel out across development questions. A separate backfill case in the report shows the opposite outcome: removing message nineteen twenty-six from slot seven loses the instruction to handle duplicates before replay. Selection must preserve the set of evidence needed for the complete answer.
>
> Other reviewed cases retain or add relevant evidence without correcting the answer. We distinguish evidence selection from evidence use. The cases illustrate mechanisms; they do not estimate their population frequencies.
>
> The confidence intervals limit our conclusion. In the separate Healthcare domain, the automated score rises from forty to fifty out of one hundred and thirty, but its interval includes zero. We do not claim established general transfer.
>
> Because the same model generates and judges, we also compare explicit dates with single-date references. The table has two denominators. All eligible formal questions give twenty-three to forty-five matches out of ninety-four; unparseable answers count as no explicit match. Among sixty-three questions where both answers parse, matches rise from twenty-three to thirty-six. Those thirteen net gains include changed date values, while the full endpoint also rewards increased parseability.
>
> Strict Healthcare counts are nine to twenty-two out of fifty-one. The report also documents a fifty-two-question sensitivity set that relaxes one compound-question exclusion. The verifier traces saved answers to their source and reproduces both definitions.
>
> Our conclusion is that date annotation helps interpretation in this evaluated pipeline at small measured overhead. It does not recover missing evidence or guarantee the right event. Next steps are untouched evaluation of the full metadata reranker and blinded human adjudication. Thank you; we welcome questions.

Pointing pause: indicate the two calendar columns explicitly. Finish with the interpretation/evidence distinction.

Evidence: [backfill cases](../results/dev128_conditional_backfill_20261120_153145/paired_per_question.jsonl), [calendar snapshot](../submission/CALENDAR_VERIFICATION.json).

## Short answers for Q&A

- **Why 94 and 63 formal calendar questions?** Ninety-four pass the archived reference/question eligibility rule; sixty-three of those have two parseable saved answers. The latter is an answer-dependent diagnostic, not the full endpoint. Neither is general QA accuracy.
- **Why Healthcare 51 versus 52?** Fifty-one is the original strict set. The reference-only sensitivity set adds multi_hop_39, excluded by the original compound/time-specific filter. Results are 9 to 22/51 versus 9 to 23/52. No answer or grade changed.
- **Semantic improvement or formatting?** Both-parse gains support some corrected date values; the full endpoint also rewards explicitness. Neither establishes full semantics. The AI audit is partially blinded, not independent human validation.
- **What does the formula guarantee?** A unique first matching weekday within zero to six days. The post must be the intended anchor. Quoted instructions, event confusion, later-week deadlines and time zones can violate the assumptions.
- **Why did retrieval not improve?** Four gains and four losses. Features may rarely match, support may be absent, or a replacement may remove another required fact. These are diagnostics, not isolated causal frequencies.
- **Does the CI measure model stability?** No. It resamples saved question outcomes, not repeated generations. Questions sharing conversations may also be dependent.
- **Why unchanged memory?** The recorded E5 peak allocation is the same at the reported precision. This is a local observation, not a general zero-memory-cost guarantee.
- **Can an examiner check the numbers offline?** From submission/, run python verify_evidence.py .. and python check_calendar.py .. --check. They need NumPy, but no model server or upstream download. The ZIP includes the records; the QR leads to a private repository.
- **Why did replay scores change?** All 384 answer requests matched; A was reused, B/V produced 31 different answers and three changed grades. Scores were 48/49/49 originally and 48/47/50 on replay. The generation-variation source remains undetermined. Open [reconciliation](../results/event_memory_closeout_20261125/reconciliation_20261126/RECONCILIATION.md) only if asked.

## Rehearsal check

Each member should explain their panel and trace one result to its source. Rehearse transitions, denominators, logical versus incremental cost, and AI review versus human adjudication. Use the poster for the main talk; the offline demo is backup material.
