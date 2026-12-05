# AIAA4051 Project 12 · Three-speaker defense script

**Target time: 4 minutes 30 seconds, including handoffs.** Open the [offline HTML](demo/index.html) and press **P** for presentation mode. Keep the [poster](../submission/POSTER_FINAL.pdf) available for the headline cards and the two date cases along its bottom. The [backup PDF](demo/DEFENSE_BACKUP.pdf) follows the same HTML chapter numbers. Use chapter 06 or backup page 8 only in Q&A.

| Speaker | Time | What to show | Backup |
| --- | --- | --- | --- |
| Peidong Wang | 0:00–1:20 · 80 sec | 01 Problem and the poster's left RQ1 column | Page 1 and poster |
| Shing Yuet ZHANG | 1:20–3:00 · 100 sec | 02 Method, 03 Results and poster case `Msg_17526` | Pages 2–3 and poster |
| Qibo Cai | 3:00–4:30 · 90 sec | 04 Checks, poster case `Msg_23136` and 07 Conclusion | Page 4, poster, then page 9 |

## Peidong Wang · Retrieve the right evidence

### 0:00–1:20 · Problem and RQ1 cases

*Show 01 Problem. Follow the poster's left column from the shared pool and selectors to the development bars, speaker recovery and July-date regression.*

> In a long group chat, a relevant-looking message can belong to a different speaker or phase. Our first experiment tests metadata reranking on 128 development questions. Our second tests date annotation with fixed evidence on 299 held-out questions.
>
> Take the question “What is the gating item I need resolved?” Here, “I” refers to User 9 in Review Engine Implementation. Fusion used User 4’s “Security stamp” from an earlier phase. The reranker brought in message 9070 at rank seven, matching both speaker and phase. It answered “Platform alignment on access patterns.”
>
> Across dev128, matched fusion and metadata reranking each scored 41, with four gains and four losses. In one loss, message 18926 moved from rank seven to rank three with the July 5 mapping request. The model answered July 25, the date of a separate requirements request in message 21852. The correct evidence was still in the context.
>
> **Handoff.** Shing Yuet, what can we improve when the retrieved messages are already fixed?

*Advance to 02 Method.* [Saved RQ1 cases](../results/soft_rerank_20261118/analysis/review_cases.json) · [Matched counts](../results/soft_rerank_20261118/analysis/summary.json)

## Shing Yuet ZHANG · Ground the date and show the result

### 1:20–2:03 · Method

*Switch from Original to Date annotation and expand the two recorded answers. On the poster, use the right-hand method and the lower-left case, Msg_17526.*

> Both formal conditions use the same ten E5 messages in the same order. The answer model and automated judge are also the same. The change is a deterministic date annotation inside each retrieved message.
>
> This Procurement message was posted on Sunday, July 27, and says “by Tuesday.” The rule ties “Tuesday” to that specific post and makes July 29 explicit in the text. With the raw message, the model returned the posting date. With the annotation, it returned the deadline.

### 2:03–3:00 · Results

*Show Overall first. On the poster, point to the three headline cards and the paired outcomes in the right column. In HTML, select **Question type** to show the two subgroups.*

> On 299 held-out questions, the automatic score rose from 84 to 111, a gain of 9.03 percentage points. The paired 95 percent interval runs from 4.01 to 14.05 points. Forty-four answers improved and seventeen regressed.
>
> Temporal questions went from 12 to 24 correct out of 57. Abstention went from 22 to 19 correct out of 40. These are descriptive subgroup results. Making a date explicit helps with the calendar calculation while the model still has to decide whether the evidence answers the question.
>
> **Handoff.** Qibo, what happens when the text asks someone to supply the date we need?

*Advance to 04 Checks.* [Date annotation and subgroup scores](../results/date_verification_20261121/REPORT.md) · [Full saved scores](../results/date_verification_20261121/summary.json)

## Qibo Cai · Diagnose the failures and conclude

### 3:00–3:31 · Checks

*Show the calendar-only check. The report and poster include both denominators.*

> Exact calendar matches rose from 23 to 45 on all 94 eligible held-out questions. Among the 63 where both answers supplied parseable dates, matches rose from 23 to 36. That comparison checks date values. The AI evidence review and the 299-question automated score are reported separately.

### 3:31–4:09 · Date case pair

*Use the lower-right card of the poster beside Msg_17526. The two saved answers are shown there. With HTML alone, describe this case aloud while 04 Checks remains open.*

> Message 23136 asks Legal to post the exact ESG interpretation timestamp today. “Today” becomes July 17, which dates that request. The message still lacks the actual timestamp. The raw answer correctly says it is missing. The answer with dates gives July 17 and is scored incorrect. Compare that with the Procurement case, where the text really does state the requested deadline.

### 4:09–4:30 · Conclusion

*Press **End** with focus outside any message panel, or select 07 Conclusion directly. In the backup PDF, jump to page 9.*

> The metadata reranker recovered useful messages on individual questions and had no net gain over matched fusion on dev128. We selected E5 with deterministic date annotation for the evaluated setting. The rule makes relevant dates explicit. Selecting the right event and abstaining when evidence is missing remain separate tasks. Thank you.

[Saved answers and AI evidence review](../reports/defense_20261120/reliability/AI_REVIEW_TABLE.md)

## Q&A only · Backfill and other retrieval cases

*Open 05 Cases or backup pages 5–7 if asked how evidence can be added or displaced.*

> One swap removed the only message specifying the order of two operations. Another supplied the correct feedback schema while the answer still chose the pilot flow. The primary 88-question comparison gained one answer and its interval includes zero. The report also contrasts the speaker recovery with a group case using message 15937.

## Q&A only · Dev Replay

*Open 06 Dev Replay or backup page 8 only if asked about the two development runs.*

> E5 with dates stayed at 48 out of 128. Expanded retrieval went from 49 to 47, and version cues went from 49 to 50. All 384 paired answer requests matched. The A baseline was reused. Thirty-one answers differed and three grade labels changed. All 354 identical judge requests retained their verdicts. The differences were observed in generated answers, and their underlying cause remains open. The replay interval for version cues versus expanded retrieval includes zero.

*If asked for a specific disagreement, open the v1 UI case.*

> Both version-scored answers put the two named states into the interface. The source puts them in logs and asks the interface to show one generic badge. The automated judge accepted the replay answer. Our AI evidence review flagged the same flaw in both answers.

[Replay reconciliation](../results/event_memory_closeout_20261125/reconciliation_20261126/RECONCILIATION.md) · [Running order](DEFENSE_ROUTE.md)

## Q&A only · Healthcare

> On the separate Healthcare set, automated correctness rose from 40 to 50 out of 130. The paired 95 percent interval is minus 0.77 to plus 16.15 percentage points, so the overall transfer effect remains uncertain.
