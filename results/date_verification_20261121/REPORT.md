# Paired E5 date verification

The frozen automated judge scored **84/299** for E5 raw and **111/299** for E5 annotated. The paired difference was **+9.03 percentage points** (95% CI [+4.01, +14.05]). 44 switched to correct and 17 switched to incorrect.

Date annotation inserted 1394 dates across 1243 message occurrences in 277/299 questions.

| Question type | Raw | Annotated | Difference, pp | Paired 95% CI |
| --- | ---: | ---: | ---: | --- |
| abstention | 22/40 | 19/40 | -7.50 | [-22.50, +7.50] |
| knowledge_update | 7/47 | 8/47 | +2.13 | [-4.26, +10.64] |
| multi_hop | 19/63 | 29/63 | +15.87 | [+6.35, +26.98] |
| temporal | 12/57 | 24/57 | +21.05 | [+8.77, +33.33] |
| term_ambiguity | 13/61 | 20/61 | +11.48 | [+0.00, +22.95] |
| user_implicit | 11/31 | 11/31 | +0.00 | [-12.90, +12.90] |

## Deterministic calendar-value check

**94/299** questions met the shared reference and question rule. Only a standalone, unambiguous calendar date with a four-digit year is scored. The check does not judge action selection, conditions, time-of-day or the validity of an unknown reference.

| Condition | Parsed / eligible | Calendar matches / parsed | Disagrees with original judge |
| --- | ---: | ---: | ---: |
| raw | 65/94 | 23/65 | 0 |
| annotation | 81/94 | 45/81 | 0 |

**Same paired denominator:** 63/94 eligible questions parsed in both conditions. Raw 23/63, annotated 36/63. Calendar gains 15, calendar losses 2. Excluded or unparsed answers are unverified. The original automated scores remain the reported grades.

## Disagreements with the automated judge

Among the automated flips, 17 had two verifiable calendar values, 9 had at least one unverified answer despite an eligible reference, and 35 were outside the reference/question rule. Existing AI notes are linked in the per-question records.

No deterministic disagreement was found among the answers this rule could score.


## Prior AI evidence-review cases still unresolved

| Case | UID | Reference calendar | Raw parsed | Annotated parsed | Why it remains unresolved |
| --- | --- | --- | --- | --- | --- |
| [J043](../../reports/defense_20261120/reliability/ai_pair_review.jsonl#L43) | Finance/abstention/abstention_46 | None | None | None | Codex AI evidence review J043: conflict |
| [J050](../../reports/defense_20261120/reliability/ai_pair_review.jsonl#L50) | Finance/temporal/temporal_17 | 2025-07-18 | 2025-07-19 | 2025-07-17 | Codex AI evidence review J050: conflict |
| [J039](../../reports/defense_20261120/reliability/ai_pair_review.jsonl#L39) | Finance/temporal/temporal_39 | 2025-07-17 | 2025-07-17 | None | Codex AI evidence review J039: conflict |
| [J004](../../reports/defense_20261120/reliability/ai_pair_review.jsonl#L4) | Finance/temporal/temporal_9 | 2025-07-25 | 2025-07-21 | 2025-07-25 | Codex AI evidence review J004: partial |
| [J011](../../reports/defense_20261120/reliability/ai_pair_review.jsonl#L11) | Finance/term_ambiguity/term_ambiguity_32 | None | None | None | Codex AI evidence review J011: conflict |
| [J025](../../reports/defense_20261120/reliability/ai_pair_review.jsonl#L25) | Finance/term_ambiguity/term_ambiguity_37 | 2025-07-18 | None | 2025-07-18 | Codex AI evidence review J025: conflict |
| [J058](../../reports/defense_20261120/reliability/ai_pair_review.jsonl#L58) | Finance/term_ambiguity/term_ambiguity_4 | 2025-07-18 | None | None | Codex AI evidence review J058: conflict |
| [J066](../../reports/defense_20261120/reliability/ai_pair_review.jsonl#L66) | Technology/term_ambiguity/term_ambiguity_2 | 2025-07-28 | None | 2025-07-28 | Codex AI evidence review J066: conflict |
| [J056](../../reports/defense_20261120/reliability/ai_pair_review.jsonl#L56) | Technology/term_ambiguity/term_ambiguity_35 | None | None | None | Codex AI evidence review J056: partial |

Even where a parsed value equals a disputed reference (for example J066), the deterministic check leaves the original dispute unresolved.

The file [date_audit.jsonl](date_audit.jsonl) contains the eligibility and parse reasons for every question, original output pointers and any archived Codex evidence review. No human verdict was collected in this run.
