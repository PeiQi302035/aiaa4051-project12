# AIAA4051 Project 12 · Three-speaker defense script

**Target time · 4 minutes 30 seconds, including handoffs.** Replace the two name placeholders before rehearsal. Text in italics is an operation cue. Read the block quotes aloud.

| Speaker | Time | Offline HTML chapters | Backup PDF |
| --- | --- | --- | --- |
| 1 | 0:00–1:10 · 70 sec | 01 Problem, 02 Method | Pages 1–2 |
| 2 | 1:10–2:30 · 80 sec | 03 Results, 04 Checks | Pages 3–4 |
| 3 | 2:30–4:30 · 120 sec | 05 Cases, 06 Dev Replay, 07 Conclusion | Pages 5–9 |

Open [the offline HTML](demo/index.html) and press **P** to enter presentation mode. The outgoing speaker advances to the next chapter after their handoff line. The labels below also work with the [nine-page backup PDF](demo/DEFENSE_BACKUP.pdf).

## Speaker 1 · Problem and method

### 0:00–0:23 · Chapter 01 · PDF page 1

*Point to “by Tuesday.”*

> In a long group chat, finding a message is only half the job. The answer can depend on who spoke, which group they meant, and whether a date marks a request or a deadline. Our project tests how retrieval and date annotation help a model answer these questions.

### 0:23–1:10 · Chapter 02 · PDF page 2

*Show Original, switch to Date annotation, then expand the two recorded answers.*

> We use E5 to retrieve ten messages. For the main comparison, both conditions receive the same ten messages in the same order. They use the same answering model and judge. The date rule uses each message’s own timestamp to resolve expressions such as “today,” “tomorrow,” and “by Tuesday.”
>
> This Procurement message was posted on July twenty-seventh. Tuesday is July twenty-ninth. With the raw message, the model returned the posting date. With the annotation, it returned the deadline.
>
> **Handoff.** [Speaker 2 name], how often did this help across the held-out questions?

*Advance to 03 Results.*

## Speaker 2 · Formal results and checks

### 1:10–1:55 · Chapter 03 · PDF page 3

*Keep Overall selected. Point to the two scores and the interval.*

> On the same 299 held-out questions, E5 with raw messages scored 84. Adding dates raised that to 111, a gain of 9.03 percentage points. The paired 95 percent interval runs from 4.01 to 14.05 points.
>
> Forty-four answers moved from incorrect to correct, and seventeen went the other way. These are automatic grades. Our separate AI evidence review covered all 61 disagreements and eight sampled agreements. Nine reviewed questions still had an unresolved answer.

### 1:55–2:30 · Chapter 04 · PDF page 4

*Point to the calendar check, then to Healthcare.*

> We also checked the calendar value directly. On the 63 questions where both answers parsed as single dates, exact matches rose from 23 to 36. In Healthcare, the same automated judge scored 40 and 50 out of 130. That interval includes zero, and the abstention score fell.
>
> **Handoff.** [Speaker 3 name], what did we learn from changing which messages the model sees?

*Advance to 05 Cases.*

## Speaker 3 · Retrieval cases, development replay and conclusion

### 2:30–3:02 · Chapter 05 · PDF pages 5–7

*Briefly show Evidence recovered, then select Evidence displaced and Evidence overlooked. Keep the full messages collapsed unless asked.*

> A single-message swap sometimes recovered the missing deadline. In the duplicate-handling case, it removed the only message that said what should happen first. In the feedback case, the right schema entered the context, yet the model still answered with the pilot-flow suggestion.
>
> Those cases distinguish losing evidence during retrieval from overlooking evidence during answering. We also tested a broader retrieval variant that favors messages with version cues.

### 3:02–4:15 · Chapter 06 Dev Replay · PDF page 8

*Point across the two score columns, then to the explanation and the decision at the bottom.*

> Both runs used the same 128 development questions. The E5 baseline with dates stayed at 48. Expanded retrieval went from 49 to 47, and adding version cues to that same pool went from 49 to 50.
>
> We checked the actual inputs. The message order matched for each question and condition, and so did all 384 pairs of answer requests. The model gave 31 different answers. Three of those changes flipped a grade, and all 354 identical judge requests gave the same verdict. The differences arose during answer generation. Their underlying cause remains open.
>
> Version cues tied the expanded-pool control in the original run. In the replay, the 95 percent interval for adding those cues still included zero. Our formal date comparison kept retrieval fixed and improved from 84 to 111 out of 299. That is the result behind our choice of E5 with date annotation.

*Advance to 07 Conclusion.*

### 4:15–4:30 · Chapter 07 · PDF page 9

> Our final method is E5 with deterministic date annotation. The retrieval variants help explain where evidence gets lost or misused, and they remain development diagnostics. Thank you.

## If asked about a concrete grading change

*Return to 06 Dev Replay and open the v1 UI case. The backup PDF shows the aggregate comparison on page 8.*

> Both version-scored answers placed the two named states in the interface. The source says those states belong in logs and the interface should show one generic badge. The automated judge accepted the replay answer. Our AI evidence review flagged the same flaw in both.

[Development reconciliation and original records](../../results/event_memory_closeout_20261125/reconciliation_20261126/RECONCILIATION.md) · [Formal date analysis](../../results/date_verification_20261121/REPORT.md) · [Presentation running order](DEFENSE_ROUTE.md)
