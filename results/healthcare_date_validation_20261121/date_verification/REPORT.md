# Paired E5 date verification

The frozen automated judge scored **40/130** for E5 raw and **50/130** for E5 annotated. The paired difference was **+7.69 percentage points** (95% CI [-0.77, +16.15]). 20 switched to correct and 10 switched to incorrect.

Date annotation inserted 741 dates across 669 message occurrences in 129/130 questions.

| Question type | Raw | Annotated | Difference, pp | Paired 95% CI |
| --- | ---: | ---: | ---: | --- |
| abstention | 12/19 | 10/19 | -10.53 | [-31.58, +10.53] |
| knowledge_update | 6/17 | 3/17 | -17.65 | [-35.29, +0.00] |
| multi_hop | 12/48 | 19/48 | +14.58 | [+0.00, +29.17] |
| temporal | 8/37 | 16/37 | +21.62 | [+5.41, +37.84] |
| term_ambiguity | 1/7 | 1/7 | +0.00 | Descriptive (n < 10) |
| user_implicit | 1/2 | 1/2 | +0.00 | Descriptive (n < 10) |

## Deterministic calendar-value check

**51/130** questions met the shared reference and question rule. Only a standalone, unambiguous calendar date with a four-digit year is scored. The check does not judge action selection, conditions, time-of-day or the validity of an unknown reference.

| Condition | Parsed / eligible | Calendar matches / parsed | Disagrees with original judge |
| --- | ---: | ---: | ---: |
| raw | 33/51 | 9/33 | 0 |
| annotation | 44/51 | 22/44 | 0 |

**Same paired denominator:** 31/51 eligible questions parsed in both conditions. Raw 9/31, annotated 16/31. Calendar gains 8, calendar losses 1. Excluded or unparsed answers are unverified. The original automated scores remain the reported grades.

## Disagreements with the automated judge

Among the automated flips, 9 had two verifiable calendar values, 6 had at least one unverified answer despite an eligible reference, and 15 were outside the reference/question rule. Existing AI notes are linked in the per-question records.

No deterministic disagreement was found among the answers this rule could score.


The file [date_audit.jsonl](date_audit.jsonl) contains the eligibility and parse reasons for every question, original output pointers and any archived Codex evidence review. No human verdict was collected in this run.
