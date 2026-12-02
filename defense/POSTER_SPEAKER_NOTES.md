# Project 12 Poster Walkthrough

Allow about three minutes for all three speakers. Use the numbered columns from left to right. The poster pairs each result with the comparison that produced it.

## 1 · Peidong Wang · Retrieve the right evidence

**Point to the Tuesday example, then the purple pipeline and the speaker case.**

> A model reading a group chat needs to find whose message answers the question and interpret what that message means. We first tested evidence selection. The matched fusion and metadata reranker share the same 100 candidates and select ten messages. The reranker adds speaker, group, phase and responsibility cues.
>
> In one case, “I” refers to User 9. Fusion returned “Security stamp,” which appears in User 4’s message. The reranker brought in User 9’s message at rank seven and answered “Platform alignment on access patterns.” It helped on this question. Over 128 development questions, the two methods each scored 41. Four answers improved and four regressed.
>
> Shing Yuet will show what happened when we kept retrieval fixed and clarified the date.

Point to `Msg_17520` and `Msg_9070`. The corrected answer comes from the requested phase and speaker. The comparison applies the metadata features together. [Saved speaker case and reranking traces](../results/soft_rerank_20261118/analysis/review_cases.json) · [Paired reranking counts](../results/soft_rerank_20261118/analysis/summary.json)

## 2 · Shing Yuet ZHANG · Ground the date

**Trace the shared Top 10 into both answer paths. Point to the two question-type rows after the main score.**

> Both arms use the same ten E5 messages in the same order, and the same answer model and judge. The rule uses each message’s posting date to make a relative date explicit. For “by Tuesday” in a Sunday, July 27 post, it writes July 29 next to the phrase. The raw answer used the posting date. With the annotation, the answer gave the deadline.
>
> On 299 held-out questions, automatic correctness rose from 84 to 111. There were 44 gains and 17 losses, for a net gain of 9.03 percentage points. Temporal questions went from 12 to 24 correct out of 57. Abstention went from 22 to 19 correct out of 40. The rule clarifies dates. It leaves the answerability decision to the model.
>
> Qibo will show where the remaining failures come from.

The overall paired 95% interval is [4.01, 14.05] percentage points. Use 2.55% extra logical input tokens and zero extra model calls to discuss cost. [Date rule](../scripts/prepare_date_annotation_qa.py) · [Saved paired and question-type scores](../results/date_verification_20261121/summary.json)

## 3 · Qibo Cai · Explain the failure

**Point to one lost-evidence case and one evidence-use case. Finish on the conclusion.**

> When a single swap removed the only explicit order for duplicate handling, the model omitted that order. In another question, the swap found the feedback schema, yet the model still answered with the pilot-flow suggestion. The first failure comes from evidence selection. The second comes from how the model uses its evidence.
>
> Backfill gained one answer on the primary 88-question development set, with an interval that includes zero. Healthcare also has an interval that includes zero. We keep E5 with date annotation as the final method for the evaluated setting. The retrieval experiments tell us where evidence can be recovered or lost.

[Backfill cases](../results/dev128_conditional_backfill_20261120_153145/paired_per_question.jsonl) · [Healthcare date check](../results/healthcare_date_validation_20261121/date_verification/REPORT.md)

## Q&A only

- **Why did the replay scores change?** Open chapter 06 in the [offline demo](demo/index.html) only if asked. Across the two dev128 runs, E5 with dates stayed at 48/128, expanded retrieval went from 49/128 to 47/128, and version cues went from 49/128 to 50/128. All 384 paired answer requests matched. Thirty-one answers differed and three grade labels changed. All 354 identical judge requests kept their verdicts. The A baseline was reused, and the source of the generation differences remains open. The paired interval for the replay’s version-cue improvement over expanded retrieval includes zero. [Replay reconciliation](../results/event_memory_closeout_20261125/reconciliation_20261126/RECONCILIATION.md)
- **Why do abstention scores fall?** Explicit dates do not supply missing events or conditions. Abstention losses are an observed subgroup result. The experiment does not establish that annotation alone caused the model to be overconfident.
- **How did you deal with judge errors?** Codex reviewed 69 cases against evidence, including all 61 automatic flips. The formal numbers remain the saved automatic results. [Review conclusions](../reports/defense_20261120/reliability/CONCLUSION.md)
