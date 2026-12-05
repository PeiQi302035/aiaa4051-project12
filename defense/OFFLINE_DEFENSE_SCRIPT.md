# AIAA4051 Project 12 · Three-speaker defense script

**Target time: 4 minutes 30 seconds, including handoffs.** Open the [offline HTML](demo/index.html) and press **P** for presentation mode. The [poster](../submission/POSTER_FINAL.pdf) shows the speaker case and the three result cards directly below the title. The [report](../submission/COURSE_REPORT_FINAL.pdf) pairs the speaker and group cases. The [backup PDF](demo/DEFENSE_BACKUP.pdf) follows the same chapter numbers. Use chapter 06 or backup page 8 only in Q&A.

| Speaker | Time | What to show | Backup |
| --- | --- | --- | --- |
| Peidong Wang | 0:00–1:20 · 80 sec | 01 Problem and the poster’s speaker case | Page 1 and poster |
| Shing Yuet ZHANG | 1:20–3:00 · 100 sec | 02 Method and 03 Results | Pages 2–3 and poster |
| Qibo Cai | 3:00–4:30 · 90 sec | 04 Checks, 05 Cases and 07 Conclusion | Pages 4–7, then page 9 |

## Peidong Wang · Retrieve the right evidence

### 0:00–1:20 · Problem and speaker case

*Show 01 Problem. Point to the first column of the poster for the matched comparison and the speaker case, from Msg_17520 to Msg_9070.*

> In a long group chat, a relevant-looking message can belong to a different speaker or phase. Our first experiment tests metadata reranking on 128 development questions. Our second tests date annotation with fixed evidence on 299 held-out questions.
>
> Take the question “What is the gating item I need resolved?” Here, “I” refers to User 9 in Review Engine Implementation. Fusion used User 4’s “Security stamp” from an earlier phase. The reranker brought in message 9070 at rank seven, matching both speaker and phase. It answered “Platform alignment on access patterns.”
>
> The report pairs this with a channel recovery. Message 15937 enters at rank nine from the Regulatory Compliance Program and the field-map answer changes from July 16 to July 17. Across dev128, matched fusion and metadata reranking each scored 41, with four gains and four losses on the same candidate pool and context budget.
>
> **Handoff.** Shing Yuet, what can we improve when the retrieved messages are already fixed?

*Advance to 02 Method.* [Saved speaker and group cases](../results/soft_rerank_20261118/analysis/review_cases.json) · [Matched counts](../results/soft_rerank_20261118/analysis/summary.json)

## Shing Yuet ZHANG · Ground the date and show the result

### 1:20–2:03 · Method

*Switch from Original to Date annotation and expand the two recorded answers.*

> Both formal conditions use the same ten E5 messages in the same order. The answer model and automated judge are also the same. The change is a deterministic date annotation inside each retrieved message.
>
> This Procurement message was posted on Sunday, July 27, and says “by Tuesday.” The rule ties “Tuesday” to that specific post and makes July 29 explicit in the text. With the raw message, the model returned the posting date. With the annotation, it returned the deadline.

### 2:03–3:00 · Results

*Show Overall first. On the poster, point to the overall, Temporal and Abstention cards below the title. In HTML, select **Question type** to show the two subgroups.*

> On 299 held-out questions, the automatic score rose from 84 to 111, a gain of 9.03 percentage points. The paired 95 percent interval runs from 4.01 to 14.05 points. Forty-four answers improved and seventeen regressed.
>
> Temporal questions went from 12 to 24 correct out of 57. Abstention went from 22 to 19 correct out of 40. These are descriptive subgroup results. Making a date explicit helps with the calendar calculation while the model still has to decide whether the evidence answers the question.
>
> **Handoff.** Qibo, where did we still see failures?

*Advance to 04 Checks.* [Date annotation and subgroup scores](../results/date_verification_20261121/REPORT.md) · [Full saved scores](../results/date_verification_20261121/summary.json)

## Qibo Cai · Diagnose the failures and conclude

### 3:00–3:31 · Checks

*Show the calendar-only check. The report and poster include both denominators.*

> Exact calendar matches rose from 23 to 45 on all 94 eligible held-out questions. Among the 63 where both answers supplied parseable dates, matches rose from 23 to 36. That comparison checks date values. The AI evidence review and the 299-question automated score are reported separately.

### 3:31–4:09 · Cases

*Move to 05 Cases. Show Evidence displaced and Evidence overlooked.*

> The single-swap experiment shows two different failure points. On one question the swap removed the only message that specified which operation came first. The answer lost that ordering. On another question the correct feedback schema entered the context, but the answer still chose the pilot flow. That is a failure to use available evidence. The primary 88-question comparison gained one answer, and its interval includes zero.

### 4:09–4:30 · Conclusion

*Press **End** with focus outside any message panel, or select 07 Conclusion directly. In the backup PDF, jump to page 9.*

> The metadata reranker recovered useful messages on individual questions and had no net gain over matched fusion on dev128. We selected E5 with deterministic date annotation for the evaluated setting. The rule makes relevant dates explicit. Selecting the right event and abstaining when evidence is missing remain separate tasks. Thank you.

## Q&A only · Dev Replay

*Open 06 Dev Replay or backup page 8 only if asked about the two development runs.*

> E5 with dates stayed at 48 out of 128. Expanded retrieval went from 49 to 47, and version cues went from 49 to 50. All 384 paired answer requests matched. The A baseline was reused. Thirty-one answers differed and three grade labels changed. All 354 identical judge requests retained their verdicts. The differences were observed in generated answers, and their underlying cause remains open. The replay interval for version cues versus expanded retrieval includes zero.

*If asked for a specific disagreement, open the v1 UI case.*

> Both version-scored answers put the two named states into the interface. The source puts them in logs and asks the interface to show one generic badge. The automated judge accepted the replay answer. Our AI evidence review flagged the same flaw in both answers.

[Replay reconciliation](../results/event_memory_closeout_20261125/reconciliation_20261126/RECONCILIATION.md) · [Running order](DEFENSE_ROUTE.md)

## Q&A only · Healthcare

> On the separate Healthcare set, automated correctness rose from 40 to 50 out of 130. The paired 95 percent interval is minus 0.77 to plus 16.15 percentage points, so the overall transfer effect remains uncertain.
