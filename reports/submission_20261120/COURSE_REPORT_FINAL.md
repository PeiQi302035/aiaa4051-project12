# Evidence Selection and Date Grounding in Multi-Party Conversation Memory

AIAA 4051 NLP · Project 12 · Group report · 26 November 2026

## Abstract

Answering a question about a long group conversation requires finding the relevant speaker, channel and action, then interpreting the evidence in its original context. We reproduced BM25 and dense E5 retrieval on GroupMemBench and tested a reranker that uses speaker, group, phase and responsibility cues during selection. On 128 development questions, the reranker scored 41/128, compared with 41/128 for BM25 and 44/128 for E5. A separate comparison kept the same ten E5 messages in the same order and appended absolute dates to relative expressions. On 299 held-out questions, the automated score rose from 84/299 (28.09%) to 111/299 (37.12%), a gain of 9.03 percentage points (paired 95% CI [4.01, 14.05]). Evidence review identified date-grounding improvements and failures caused by selecting the wrong event. We recommend E5 with deterministic date annotation for the evaluated setting.

## 1. Motivation and research questions

In group chat, similar messages can refer to different speakers, channels or events. A posting date can also differ from the deadline it announces. We test whether conversational metadata improves evidence selection and whether date annotation improves the use of a fixed set of messages. Figure 1 shows the second comparison.

![Figure 1. The paired E5 workflow from retrieval through date annotation, answer generation and judging.](WORKFLOW.svg)

**Figure 1.** Date annotation happens after retrieval and before answer generation. Both paths use the same ten ordered E5 messages and the same answering and judging settings.

## 2. Related work

GroupMemBench models multi-channel conversations with participant roles, reply relationships and questions spanning six reasoning categories [1]. EverMemBench studies long-horizon memory in interleaved, collaborative conversations [2]. We use GroupMemBench as our primary benchmark. BM25 provides a lexical baseline and E5 provides a dense retrieval baseline [3]. Our experiments distinguish whether evidence entered the model context from whether the model used it to answer the question.

<!-- pagebreak -->

## 3. Data, methods and evaluation

| Domain | Historical messages | Development | Held out |
| --- | ---: | ---: | ---: |
| Finance | 30,000 | 65 | 149 |
| Technology | 30,000 | 63 | 150 |
| Total | 60,000 | 128 | 299 |

We split 427 questions by domain and category with seed 42. Development and held-out question IDs are disjoint and use the same historical message collections. The 32-question pilot came from the development split. We froze the four formal conditions and checked 128 ordered inputs from the pilot before running the held-out set. [Split IDs](../../data/splits/split_ids.json) · [Run manifest](../../results/final_eval299_20261119_210500/run_manifest.json)

### 3.1 Content-based baselines

BM25 uses the official tokenizer and searches message text. The dense baseline uses E5-small-v2 with query and passage prefixes, a 512-token limit, masked mean pooling, L2 normalization and cosine similarity. Each condition returns ten messages. The shared formatter adds speaker, role, channel, phase, timestamp, message ID and reply ID where available. [Pinned GroupMemBench code](https://github.com/UCSB-NLP-Chang/GroupMemBench/tree/461f00c3e8a1a4a3a2ed5814b729014502c4702f)

### 3.2 Speaker- and group-aware memory selection

We represent a message with its speaker, group, timestamp, reply target and content, together with its project phase. We fuse BM25 and E5 rankings using reciprocal rank fusion to form 100 candidates. Soft reranking adds weighted matches for group (0.10), phase (0.25), speaker (0.15) and responsibility (0.15) to the normalized fusion score, with a 0.10 redundancy penalty. The content-fusion control keeps the penalty and sets the metadata weights to zero. We remove person features, group features, and group plus phase features in separate ablations. These features affect which memories reach the model. [Configuration](../../configs/soft_rerank_v1.json) · [Implementation](../../src/group_memory/soft_rerank.py)

A second variant starts from E5 Top 100, protects the first five results and uses up to two later slots for selected reply parents or matching date evidence. A parent must pass a dependency check and its child stays in context. For questions with an explicit phase and a date target, the selector favors evidence that also matches the action and object. [Reply and date configuration](../../configs/reply_phase_action_date.json)

### 3.3 Date annotation and shared QA protocol

After retrieval, a deterministic rule resolves “today,” “tomorrow” and “by + weekday” using each message's calendar date. For a Sunday 27 July message, “by Tuesday” becomes “by Tuesday (2025-07-29).” The original expression, IDs and order are preserved. The weekday rule selects the next matching day, inclusive of the message date. [Annotation implementation](../../scripts/prepare_date_annotation_qa.py)

Comparisons share local 4-bit Qwen3-4B for answering and judging, the upstream prompts and parsing protocol, temperature 0.2, fixed per-question and per-role seeds, and 512/256 output-token budgets. The frozen formal judge input strips one outer pair of angle brackets and preserves the original output. Retrieval and generation do not receive gold answers or category labels. Only the judge uses gold answers. Qwen and E5 are course-permitted alternatives. [Frozen configuration](../../results/final_eval299_20261119_210500/baseline_config.json)

<!-- pagebreak -->

## 4. Development results and failure analysis

| Question type | N | BM25 | E5 | Fusion | Full rerank |
| --- | ---: | ---: | ---: | ---: | ---: |
| Multi-hop reasoning | 26 | 11 (42.3%) | 14 (53.8%) | 8 (30.8%) | 8 (30.8%) |
| Knowledge update | 21 | 7 (33.3%) | 9 (42.9%) | 8 (38.1%) | 8 (38.1%) |
| Temporal reasoning | 25 | 5 (20.0%) | 3 (12.0%) | 6 (24.0%) | 6 (24.0%) |
| Implicit user reference | 12 | 8 (66.7%) | 7 (58.3%) | 8 (66.7%) | 7 (58.3%) |
| Term ambiguity | 27 | 0 (0.0%) | 2 (7.4%) | 0 (0.0%) | 1 (3.7%) |
| Abstention | 17 | 10 (58.8%) | 9 (52.9%) | 11 (64.7%) | 11 (64.7%) |
| Total correct | 128 | 41 (32.0%) | 44 (34.4%) | 41 (32.0%) | 41 (32.0%) |

Parentheses show accuracy within each row. Overall accuracy was 32.03% for BM25, fusion and full reranking and 34.38% for E5. The no-person, no-group and no-group/phase ablations scored 41, 40 and 41. Full reranking changed 48 of 128 message sets relative to fusion, with four answers changing in each direction. Against E5 it gained 12 questions and lost 15. [Category results and ablations](../../results/soft_rerank_20261118/analysis/summary.json)

### 4.1 What went wrong

The 171 automatically incorrect method-question records were labeled by observable output. For BM25/E5, date mismatches were 28/34, refusals on answerable questions 13/2, incorrect responses on abstention questions 7/8, other mismatches 39/39 and truncations 0/1. A separate, purposive AI evidence review inspected 96 of those errors from 54 questions. Its root-cause counts describe that reviewed subset. [Baseline analysis](../DEV128_BASELINES.md) · [Review counts](../../results/dev128_20261116/analysis/review_summary.json)

| Evidence-review category | BM25 | E5 |
| --- | ---: | ---: |
| Verified supporting message absent / suspected evidence gap | 28 / 7 | 1 / 29 |
| Update or necessary-condition error | 5 | 3 |
| Speaker, role or event selection error | 3 | 1 |
| Relative-date error / disputed temporal anchor | 1 / 2 | 0 / 3 |
| Strict or borderline judge / ambiguous reference | 4 / 2 | 3 / 1 |
| Unsupported answer on unanswerable question / truncation | 1 / 0 | 1 / 1 |

### 4.2 How structure helped or failed

- **Group and speaker cues can resolve ambiguity.** Group scoring replaced AML messages with Regulatory Compliance Program evidence including Msg_15937, moving the Finance temporal_31 answer from July 16 to July 17. Speaker and phase cues brought Msg_9070 into context for Technology user_implicit_26, resolving the asker's own gating item.
- **A higher evidence rank can still lead to the wrong action.** Msg_18926 moved from seventh to third for Finance temporal_34, yet the new answer selected July 25 instead of July 5. In Technology multi_hop_13, fusion and full reranking both dropped Msg_1926, which stated the ordering rule. Their identical context isolates this loss to the shared selection stage.
- **Reply context competes for slots.** In a fixed 32-question pilot, the original reply method scored 9/32. Allowing eligible lower-ranked children as anchors yielded 11/32, and adding phase/action date selection yielded 12/32. Held-out results test whether that benefit persists. [Reranking cases](../SOFT_RERANK_DEV128.md) · [Reply pilot](../../results/reply_phase_action_date_20261119_173607/QA32_REPORT.md)

<!-- pagebreak -->

## 5. Held-out results and computational cost

| Condition | Correct / 299 | Accuracy | Finance / 149 | Technology / 150 |
| --- | ---: | ---: | ---: | ---: |
| E5 raw | 84 | 28.09% | 47 | 37 |
| E5 + date annotation | **111** | **37.12%** | **64** | **47** |
| Reply + date selection, raw | 81 | 27.09% | 43 | 38 |
| Reply + date selection, annotated | 107 | 35.79% | 60 | 47 |

| Question type | N | E5 raw | E5 annotated | Reply raw | Reply annotated |
| --- | ---: | ---: | ---: | ---: | ---: |
| Multi-hop reasoning | 63 | 19 (30.2%) | 29 (46.0%) | 22 (34.9%) | 28 (44.4%) |
| Knowledge update | 47 | 7 (14.9%) | 8 (17.0%) | 8 (17.0%) | 6 (12.8%) |
| Temporal reasoning | 57 | 12 (21.1%) | 24 (42.1%) | 12 (21.1%) | 24 (42.1%) |
| Implicit user reference | 31 | 11 (35.5%) | 11 (35.5%) | 11 (35.5%) | 14 (45.2%) |
| Term ambiguity | 61 | 13 (21.3%) | 20 (32.8%) | 11 (18.0%) | 16 (26.2%) |
| Abstention | 40 | 22 (55.0%) | 19 (47.5%) | 17 (42.5%) | 19 (47.5%) |

For fixed E5 retrieval, 44 questions improved, 17 regressed, 67 were correct in both conditions and 171 were incorrect in both. The 95% paired bootstrap interval for the 9.03-point gain was [4.01, 14.05] (50,000 question-level replicates, seed 299211). The reply-based condition also gained 26 questions with annotation. At fixed annotation, switching from E5 to reply-based retrieval gained 14 and lost 18. Temporal reasoning improved in both retrieval conditions. E5 abstention accuracy fell from 22/40 to 19/40. [Paired results](../../results/final_eval299_20261119_210500/comparison.json) · [Interval data](../defense_20261120/reliability/paired_stats.json)

| Condition | New answer / judge calls | New request min | Logical request min | MLX peak GiB |
| --- | ---: | ---: | ---: | ---: |
| E5 raw | 299 / 299 | 68.19 | 68.19 | 2.817 |
| E5 annotated | 277 / 190 | 60.46 | 69.43 | 2.817 |
| Reply raw | 196 / 116 | 41.05 | 68.02 | 2.817 |
| Reply annotated | 192 / 82 | 38.79 | 68.01 | 2.832 |

Annotation inserted 1,394 dates across 277 E5 inputs, adding about 2.55% logical input tokens across answer and judge requests without an additional model or index rebuild. Logical request time includes replayed calls at their original measured cost. The four conditions ran for 3 h 28 min 35 s with 178.6 MiB peak coordinator RSS. Shared retrieval and prechecks took 12.56 s at 1.22 GiB peak RSS. The E5 comparison shows a 9.03-point gain with the same measured peak model allocation and 1.24 additional logical request minutes. [Resource and reuse records](../../results/final_eval299_20261119_210500/report.md)

### 5.1 Deterministic date-answer check

Of 299 questions, 94 explicitly ask for a single date with an unambiguous date-only reference. Raw and annotated answers parsed on 65/94 and 81/94. On the same 63 questions where both parsed, matches rose from 23/63 to 36/63, with 15 gains and two losses. The checked values agreed with the original judge. The rule leaves nine prior AI-review disputes unresolved. [Eligibility, results and evidence](../../results/date_verification_20261121/REPORT.md)

<!-- pagebreak -->

## 6. Evidence trajectories and follow-up diagnostics

### 6.1 Date grounding and judge reliability

**Correct deadline.** Finance temporal_8 asks when Procurement must deliver the vendor pack. Msg_17526 was posted on July 27 and says “by Tuesday EOD.” E5 raw answered July 27, while E5 annotated answered the July 29 deadline. [Formal evidence audit](../../results/final_eval299_20261119_210500/evidence_audit.md)

**Correct calendar date, wrong event.** Technology temporal_14 asks when feedback was requested. Msg_17440 was posted on July 27 and says feedback is due tomorrow. E5 annotated selected July 28, the delivery deadline. The model still needs to identify which event the question asks about.

Codex AI reviewed all 61 formal E5 grading disagreements and eight sampled agreements. The model ID was unrecorded. Codex identified 24 substantive gains and eight regressions, with nine reviewed questions unresolved. In Technology multi_hop_38, both answers gave the freeze condition from Msg_20857, but the judge accepted only one. We retain the automatic scores. [Audit protocol and counts](../defense_20261120/reliability/CONCLUSION.md)

### 6.2 Conditional single-message backfill

Condition A uses E5 plus date annotation. C searches ranks 11 to 100 for evidence matching the action, object, date and any explicit group or phase. It can replace one of ranks 6 to 10 and falls back when there is no clear candidate. We froze the rule after the pilot and used the 88 development questions outside the 40 used to develop it as the primary diagnostic set.

| Development sample | A correct | C correct | Difference, pp | Paired 95% CI, pp |
| --- | ---: | ---: | ---: | ---: |
| Primary set | 34/88 | 35/88 | +1.14 | [-3.41, +5.68] |
| All development | 48/128 | 51/128 | +2.34 | [-2.34, +7.03] |
| Previously used for this rule | 14/40 | 16/40 | +5.00 | [-5.00, +15.00] |

- **Evidence recovered.** Finance multi_hop_1 gained Msg_3651, which set the reporting check against the same standard for July 18. C corrected the July 27 answer.
- **Evidence displaced.** Technology multi_hop_13 lost Msg_1926, the only explicit first-duplicate-then-replay instruction. C omitted the order.
- **Evidence present but overlooked.** Finance multi_hop_17 gained Msg_19653, which specifies the feedback schema. C still gave the competing pilot-flow suggestion from Msg_9071.

The primary set changed 17 contexts. One automatic loss was incorrect in both conditions under AI review. C remains a development diagnostic. A separate short-prompt test scored 14/40 and 16/40, with 13 confirmed by AI review for each condition. [Backfill trajectories](RESULTS_AND_REPRODUCTION.md) · [Short-prompt audit](../../results/dev_date_binding_ai_audit_20261120_145849/paired_summary.md)

### 6.3 Event and version retrieval

For E5 plus dates, expanded content retrieval and version scoring on the same pool, the original dev128 scores were 48/128, 49/128 and 49/128. The replay scored 48/128, 47/128 and 50/128. All 384 answer requests matched across runs. Three verdicts changed after the generated answer changed, while all identical judge requests kept the same verdict. The version replay gained 1.56 points over E5 plus dates (paired 95% CI [-2.34, +5.47]). In eight reviewed replay cases, Codex AI found one of four automatic version gains fully supported. The version method remains a development diagnostic. [Paired run reconciliation](../../results/event_memory_closeout_20261125/reconciliation_20261126/RECONCILIATION.md)

<!-- pagebreak -->

## 7. Limitations and conclusions

**Separate Healthcare validation.** We applied the frozen contrast once to all 130 questions. The original automated judge scored 40/130 for raw and 50/130 for dates (+7.69 points, paired 95% CI [−0.77, +16.15]). The interval includes zero. Temporal scores rose from 8/37 to 16/37 and abstention fell from 12/19 to 10/19. Annotation triggered on 129/130. The deterministic check rose from 9/31 to 16/31 where both answers parsed. [Healthcare audit](../../results/healthcare_date_validation_20261121/date_verification/REPORT.md)

**Retrieval and interpretation.** Metadata can help distinguish similar speakers, teams and phases, but soft matching can also favor generic discussion at the expense of a decisive instruction. Reply selection competes for the same ten-message budget. The held-out reply condition combines reply expansion and date-evidence selection, so its result does not isolate those components. The cases show both better evidence selection and errors after correct evidence entered the context. Group and speaker cues fired on 6 and 19 development questions, respectively, under our candidate matching rules. The purposive evidence review does not estimate an overall reduction in speaker or group errors.

**Date expressions and updates.** Annotation covers a narrow set of explicit English expressions anchored to the message calendar date. It does not model time zones, quoted dates, business calendars or which of two conflicting decisions is authoritative. Msg_19477, posted at midnight on July 28, implies July 29 for “tomorrow,” while the reference gives July 28. The gains refer to the measured intervention and the evaluated corpus.

**Judging and generalization.** The same quantized model answers and grades. The confidence interval measures variation across questions under this automated judge. The AI audit concentrates on disagreements and cannot estimate human-scored accuracy for all 299 questions. The final configuration was selected using Finance and Technology. Healthcare is a separate synthetic-domain check. Generalization to other benchmarks, real conversations and human-scored evaluation remains open.

**Conclusion.** E5 plus deterministic date annotation was the strongest evaluated configuration at 111/299. The metadata-aware reranker is a controlled negative result. It improved selected speaker and group cases without producing a higher aggregate score under a fixed budget. Date annotation improved the use of existing evidence, while event selection, uncertain references and abstention remain important sources of error.

## 8. Reproducibility

The course repository contains code, configurations, question splits, saved per-question outputs, original judge verdicts and representative trajectories. The setup script retrieves the pinned upstream snapshot. The result verifier reproduces the saved counts without calling a model. [Repository and setup](../../README.md) · [Reproduction and case index](RESULTS_AND_REPRODUCTION.md) · [English demonstration](../defense_20261120/demo/index.html)

## References

- [1] Yang, J., Lai, K.-H., Wang, X., Chang, S., Harari, Y., and Gabrilovich, E. (2026). [GroupMemBench: Benchmarking LLM Agent Memory in Multi-Party Conversations](https://arxiv.org/abs/2605.14498).
- [2] Hu et al. (2026). [Evaluating Long-Horizon Memory for Multi-Party Collaborative Dialogues](https://arxiv.org/abs/2602.01313).
- [3] Wang et al. (2022). [Text Embeddings by Weakly-Supervised Contrastive Pre-training](https://arxiv.org/abs/2212.03533).
