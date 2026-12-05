# Project 12 poster defense

**Full presentation target: 10 minutes, including pointing and handoffs.** Each speaker has 3 minutes 20 seconds. Use the [final 56 × 86 cm poster](../submission/print/poster.pdf). The times are rehearsal targets, and the Q&A below is separate from the timed script.

| Speaker | Time | Point to | Handoff |
| --- | --- | --- | --- |
| Peidong Wang | 0:00–3:20 (3:20) | Task strip, left RQ1 method and development results, `Msg_9070` and `Msg_18926` | “Shing Yuet will show what happens when we hold retrieval fixed.” |
| Shing Yuet ZHANG | 3:20–6:40 (3:20) | Right RQ2 method, `Msg_17526` at bottom left, three headline cards and paired counts | “Qibo will show a case where the date is valid and the requested answer is still missing.” |
| Qibo Cai | 6:40–10:00 (3:20) | `Msg_23136` at bottom right, exact calendar matches, cost box and conclusion banner | “Thank you. We’re happy to take questions.” |

## 1. Peidong Wang · Why reranking had no net gain

**0:00–0:55. Point to the task strip. Use the two column titles to introduce the questions.**

> Good afternoon. We studied how a question-answering system uses long group-chat histories. The task is to answer from the conversation or abstain when it lacks the information. Our development and held-out questions come from a shared history of sixty thousand Finance and Technology messages, with no question overlap. Two things can go wrong. Retrieval can bring back a message from the wrong speaker or phase. An answer model can also misread a relevant message. The left column tests evidence selection on 128 development questions. The right column tests date interpretation on 299 held-out questions.

**0:55–1:50. Point from BM25 and E5 to the shared pool, then trace both branches.**

> In the left experiment, BM25 looks for lexical matches and E5 looks for semantic matches. We combine their hits into a shared pool of one hundred candidate messages. Both selectors use content ranks, apply the same penalty for redundancy and keep ten messages. The full reranker also uses group, phase, speaker and responsibility cues. Because the matched fusion control uses the same pool and budget, the paired comparison asks what those additional cues contribute. For example, a message about a blocker can look relevant to the query, while its author and phase point to a different decision.

**1:50–3:20. Point to the tied bars, the `Msg_9070` recovery and the `Msg_18926` regression. Pause at each answer before the handoff.**

> Here are the outcomes. Matched fusion and the full reranker each get 41 out of 128 right. Four answers improve and four regress. In this speaker example, User Nine asks about their blocker in Review Engine Implementation. Fusion brings in User Four’s “Security stamp” from an earlier phase. The reranker brings in message 9070 at rank seven. It matches the speaker and phase, and the answer becomes “Platform alignment on access patterns.” Now look at a loss. Message 18926 contains the July 5 mapping request and moves up from rank seven to rank three. The answer gives July 25, which matches message 21852, a separate requirements request from the same analyst. The correct evidence stayed available, and several context positions changed. Together, the examples explain why useful evidence changes can coexist with a tie in answer accuracy. Shing Yuet will show what happens when we hold retrieval fixed.

## 2. Shing Yuet ZHANG · Why date annotation helped

**3:20–4:15. Point to the shared Top 10 in the right column, then to the raw and annotated branches.**

> Our second experiment starts with the same retrieved evidence in both arms. For every one of the 299 held-out questions, the ten E5 message IDs and their order match. The prompts, model and judge settings are also fixed. The change is inside the retrieved text. We keep the original wording and insert calendar dates next to supported relative expressions. “Today” uses the posting date, and “tomorrow” advances it by one day. For “by Tuesday,” the weekday rule finds the first Tuesday on or after the post. This assumes the post is the intended anchor and the deadline falls within the next six days or on the posting day.

**4:15–5:20. Point to `Msg_17526` at bottom left. Trace the timestamp, the inline annotation and the two saved answers.**

> The Procurement example shows how that works. The post is dated Sunday, July 27. It asks Procurement to finalize the vendor pack “by Tuesday EOD.” The question asks for the deadline. Counting forward two days from the Sunday post gives Tuesday, July 29. In the raw arm, the model returns July 27, which is the posting date. In the annotated arm, the message says “by Tuesday,” followed by the absolute date, and the model returns July 29. The post and its deadline are already connected in the source message. Moving the calendar calculation into the annotation makes that connection easier to use when answering.

**5:20–6:40. Point to the overall headline card, then the paired counts and the two subgroup cards. Turn to Qibo for the handoff.**

> On the held-out Finance and Technology questions, the automatic score rises from 84 to 111 out of 299. The paired outcomes show 44 gains and 17 losses, for a net increase of 27 answers. That is 9.03 percentage points, with a paired 95 percent interval from 4.01 to 14.05 points. The interval comes from resampling questions with their saved outcomes kept together. The two other cards show where the overall average hides an important trade-off. Temporal questions rise from 12 to 24 out of 57. Correct abstentions fall from 22 to 19 out of 40. Those are descriptive subgroup results. The positive example shows a date conversion helping when the message gives the requested event. Qibo will show a case where the date is valid and the requested answer is still missing.

## 3. Qibo Cai · Why abstention fell and what we chose

**6:40–8:00. Point to `Msg_23136` at bottom right. Trace the wording “should post,” the annotation and the two saved answers. Briefly point back to the Procurement example.**

> The question here asks for the exact timestamp of an ESG interpretation stamp. Message 23136 says Legal should post that timestamp “today.” The message was posted on July 17, so the calendar conversion is correct. July 17 dates the request to supply the timestamp. The value the question asks for is still missing. With the raw text, the model says the exact timestamp is unavailable. With the annotated text, it gives July 17 and is scored incorrect. This differs from the Procurement case because that message states a deadline for the requested action. In the timestamp case, the model needs to check whether the evidence actually supplies the requested value. Across the 40 abstention questions, there are seven losses and four gains. This case illustrates one failure within that subgroup.

**8:00–9:05. Point to the two rows in “Exact calendar matches” and keep their denominators visible.**

> We also wanted a check that looks directly at calendar values. The same local model generates answers and judges them, so we compare saved answers against single-date references as a second measure. Across all 94 eligible held-out questions, exact matches rise from 23 to 45. Among the 63 questions where both answers already provide a parseable date, they rise from 23 to 36. The second comparison is useful because both answers already express dates in a form we can compare. It shows changes in date values within that selected subset. These are calendar checks. The headline result still uses the original automated judge across all 299 questions.

**9:05–10:00. Point to the resource box and the conclusion banner, then face the evaluators.**

> Finally, the date intervention works with the existing retrieval index and adds zero logical model calls. It adds about 2.55 percent logical input tokens, while measured peak model allocation is unchanged at the reported precision. We selected E5 with inline dates for this pipeline because it gives the strongest observed held-out result at small measured overhead. Our two experiments show where to intervene. Retrieval has to bring the right evidence into the context. When that evidence gives the requested event, date grounding helps make it usable. When the evidence is incomplete, abstention still matters. Thank you. We’re happy to take questions.

## Likely evaluator questions

| Question | First speaker | Short answer |
| --- | --- | --- |
| **Why did metadata reranking show no net gain?** | Peidong | It helped select the right speaker or phase on some questions. Other questions regressed even with the right evidence present. In the July example, the answer matched the date of a separate request. The four gains and four losses cancel on dev128. |
| **Why did date annotation help if you retrieved the same messages?** | Shing Yuet | It makes the calendar calculation explicit at the point where the model reads the evidence. In the Procurement case, the Sunday post already implied July 29. The annotation made the deadline explicit while keeping retrieval fixed. |
| **Why did abstention get worse?** | Qibo | The abstention subset had seven losses and four gains. In one loss, the date belongs to a request to post a timestamp. The model gives that date as the requested value. This shows a failure to check whether the evidence supplies the answer. |
| **How do you know the gain is more than a change in answer format?** | Qibo | Across 94 eligible single-date questions, explicit matches rise from 23 to 45. Among the 63 pairs where both answers already parse, matches rise from 23 to 36. That supports date-value correction on that subset. The shared-model judge still limits the full score’s interpretation. |
| **When does the weekday rule work?** | Shing Yuet | It picks the first matching weekday on or after the post, within zero to six days. That assumes the post is the intended anchor and the deadline falls in that window. Quoted dates and later-week deadlines can break those assumptions. |
| **Can you conclude that the result generalizes?** | Shing Yuet | The held-out Finance and Technology estimate gains 9.03 points, with a paired 95% interval from 4.01 to 14.05. Healthcare rises from 40 to 50 out of 130, and its interval includes zero. The overall transfer effect remains uncertain. |
| **How much extra computation does the final method need?** | Shing Yuet | It adds about 2.55 percent logical input tokens and 1.24 logical request minutes across the run. The index and the logical number of model calls stay fixed. The measured peak model allocation is the same at the reported precision. |

## Evidence for the rehearsal

- RQ1. [Matched development scores](../results/soft_rerank_20261118/analysis/summary.json) and [saved speaker recovery and date regression](../results/soft_rerank_20261118/analysis/review_cases.json).
- RQ2. [Paired held-out results and costs](../submission/VERIFIED_EVIDENCE.json), [calendar check](../submission/CALENDAR_VERIFICATION.json) and [saved answers with AI evidence review](../reports/defense_20261120/reliability/AI_REVIEW_TABLE.md).
- Additional cases, Healthcare details and Dev Replay. [Offline backup script](OFFLINE_DEFENSE_SCRIPT.md).
