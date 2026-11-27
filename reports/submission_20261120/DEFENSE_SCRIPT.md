# Project 12 Poster Walkthrough

Use the three numbered columns from left to right. Aim for about three minutes total, around one minute per speaker. The diagrams are schematics of the implemented pipelines and recorded context changes, not measurements of neural attention. The output phrases in the right-hand cases are answer summaries; original answers remain in the linked archives.

## 1 · Peidong Wang · Retrieve the right evidence

**Point first to the message bubble and the three calendar cards.**

> A posting date is not necessarily a deadline. This message was posted on Sunday, July twenty-seventh, but asks Procurement to deliver by Tuesday. The deadline is July twenty-ninth. A model needs both the relevant message and the right date anchor.
>
> We first tested whether speaker, group, phase and responsibility signals help select evidence. Here, BM25 and E5 feed the same hundred-candidate pool. Rank fusion and metadata scores select ten messages. On the 128 development questions, full metadata scoring tied content fusion at 41 and trailed E5 at 44. Individual cases improved, but there was no aggregate gain.
>
> We therefore also tested the other stage: using the evidence already retrieved. Shing Yuet will explain the paired comparison.

**Point down the arrows, not across every line of text.** The purple pipeline is a development alternative, not the retriever used in the formal E5 comparison. If asked, explain the four feature weights, the redundancy penalty, and the fixed ten-message budget. [Selection code](../../src/group_memory/soft_rerank.py)

## 2 · Shing Yuet ZHANG · Ground the date

**Point to the shared evidence stack, then trace the two independent lanes.**

> Both formal conditions receive the same ten messages in the same order. The right lane only appends absolute dates to relative expressions. Both lanes use the same local Qwen3-4B model, prompts and budgets. In this recorded example, the raw answer was July twenty-seventh; the annotated answer was July twenty-ninth.
>
> The flow diagram summarizes all 299 held-out questions. Ribbon widths represent question counts. Sixty-seven were correct in both conditions and 171 wrong in both. Forty-four changed from wrong to correct, while seventeen changed the other way. That is a net gain of 27 questions, or 9.03 percentage points, under the automated judge.
>
> The rule adds no extra model calls. The paired interval excludes zero here, but the evidence and failure cases still need inspection.

**Trace the teal and orange ribbons separately.** Raw correct = 67 + 17 = 84; annotated correct = 67 + 44 = 111. The interval is conditional on this model/judge protocol and does not measure human-score uncertainty. [Date rule](../../scripts/prepare_date_annotation_qa.py) · [Saved scores](../../results/final_eval299_20261119_210500/comparison.json)

## 3 · Qibo Cai · Explain the failure

**Point to the colored slot in each before/after pair.**

> These cases change only one of ten context slots. In the first, slot eight gains the direct Reporting deadline and the answer becomes correct. In the second, slot seven loses the only explicit ordering instruction, and the answer omits the order. In the third, slot ten gains the feedback schema, but the answer still says pilot flow. The first two concern evidence selection; the third shows a synthesis failure despite retrieved support.
>
> Across the primary 88-question backfill set, the gain was only one question and its interval included zero. Healthcare also improved under the same automated judge, but its interval crosses zero. We retain E5 with date annotation as the strongest formal setting, and keep the retrieval variants as diagnostics. Our AI evidence review remains separate from human adjudication.

**Use the forest plot to explain the dashed zero line.** Avoid presenting one favorable case or the replay's 50/128 as a stable method improvement. [Backfill cases](../../results/dev128_conditional_backfill_20261120_153145/paired_per_question.jsonl) · [Replay reconciliation](../../results/event_memory_closeout_20261125/reconciliation_20261126/RECONCILIATION.md)

## Questions to rehearse together

| Question | Answer and place to point |
| --- | --- |
| What do the two colored flows measure? | Observed automatic-grade changes, not token influence, attention or human correctness. Point to 44 gains and 17 losses. |
| Did metadata selection produce the main gain? | No. The metadata pipeline is a development comparison. The formal date intervention keeps E5 retrieval fixed. Trace the blue shared stack in column 2. |
| What does a colored slot represent? | The one recorded context position whose message changes; the other nine IDs and positions stay the same. Use the displayed message IDs to trace the original archive. |
| Does the rule understand which decision is authoritative? | No. It normalizes a narrow set of date expressions relative to the message date. It cannot resolve every event, quoted date, timezone or conflicting rule. |
| What does the Healthcare interval mean? | The estimated automatic-score change is positive, but its interval includes zero. It is limited transfer evidence, not an established generalization gain. |
| Why can identical seeded requests give different answers in the replay? | The archived requests and seeds match, but generated text differed. The low-level cause is undetermined. The A baseline is reused exactly; do not call this a full independent rerun of A. |
| Did the AI review replace the reported score? | No. Original automated grades are preserved. The 69-case formal AI review is targeted and includes nine unresolved questions; it does not estimate human accuracy for all 299 questions. |
| Is annotation computationally free? | It adds no model calls or index rebuild, but adds CPU work and tokens. Across answer/judge requests, logical input tokens rise 2.55%; replay-equivalent logical request time rises 1.24 minutes. |

Before the presentation, rehearse without reading message IDs aloud, then practice opening one archived answer and source message for the code interview. Scan the footer QR code only as a convenience for the code/data repository; the printed poster contains the full core story.
