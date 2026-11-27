# Evidence Selection and Date Grounding in Multi-Party Conversation Memory

AIAA 4051 NLP · Project 12 · Group report · 27 November 2026

Peidong Wang (50025488) · Shing Yuet ZHANG (50030108) · Qibo Cai (50026717)

## Abstract

We study evidence selection and date interpretation in long group conversations. On 128 GroupMemBench development questions, a speaker/group-aware reranker scored 41/128, versus 41/128 for BM25 and 44/128 for E5. Keeping the same ten ordered E5 messages, deterministic date annotation raised the automated score from 84/299 to 111/299 on held-out questions: +9.03 percentage points, paired 95% CI [4.01, 14.05]. Separate Healthcare validation and evidence checks qualify this finding. Retrieval variants sometimes recover decisive messages but can displace evidence or mix old and new rules. We recommend E5 with date annotation for the evaluated setting.

## 1. Motivation and contribution

A posting date is not necessarily an action deadline. Similar messages may concern different speakers, channels or decisions. We ask: do conversational metadata improve message selection, and does resolving relative dates improve answers when retrieval is fixed? Our contribution is a controlled empirical comparison, a lightweight annotation, and traceable failure analysis. We do not claim a new general-purpose temporal parser or memory architecture.

![Figure 1. Paired comparison with the same ten ordered messages and QA settings.](WORKFLOW.svg)

**Figure 1.** Annotation follows retrieval. Relative expressions are augmented; original text and message order remain.

<!-- pagebreak -->

## 2. Related work and positioning

**Collaborative memory.** GroupMemBench [1] evaluates speaker-grounded, multi-channel memory across six reasoning categories. EverMemBench [2] studies long-horizon collaborative dialogue and highlights attribution, evolving decisions and retrieval. These motivate our scope features and version diagnostic. We evaluate GroupMemBench only; our numbers do not replicate EverMemBench or directly compare with either paper's leaderboard.

**Retrieval and generation.** RAG combines a retriever with a generator [3]. We use that separation as an experimental principle, without training the original RAG architecture. BM25 supplies lexical retrieval [4], E5 supplies contrastively learned text representations [5], and reciprocal rank fusion (RRF) combines rankings [6]. We test whether speaker, group and phase signals add value beyond a matched fusion control. The negative aggregate result therefore matters even when individual cases improve.

**Time normalization and evidence use.** SUTime established deterministic temporal tagging and normalization [7]. Our independent annotator handles a much narrower expression set, anchored to each message timestamp; SUTime is not an evaluated baseline. Liu et al. [8] show that relevant information can be poorly used depending on context position. This motivates separating evidence coverage from answer correctness. We do not manipulate positions independently, so our failures do not establish that positional bias caused them.

**Evaluation reliability.** Zheng et al. [9] document LLM-judge limitations, including verbosity and self-enhancement biases. Their results for stronger judges do not validate our quantized 4B judge. We preserve its grades, add a deterministic calendar check, and keep AI evidence reviews separate from human adjudication. Qwen3 [10] provides our shared local backbone; its family-level results do not establish accuracy on this task.

<!-- pagebreak -->

## 3. Data, methods and protocol

| Domain | Messages | Development | Held out |
| --- | ---: | ---: | ---: |
| Finance | 30,000 | 65 | 149 |
| Technology | 30,000 | 63 | 150 |
| Total | 60,000 | 128 | 299 |

Question IDs are stratified by domain/category with seed 42; splits share the historical corpora. The 32-question pilot uses development questions. Four formal conditions were frozen before held-out inference. [Splits](../../data/splits/split_ids.json) · [Manifest](../../results/final_eval299_20261119_210500/run_manifest.json)

**Content retrieval.** BM25 [4] uses the official tokenizer. E5-small-v2 [5] uses query/passage prefixes, a 512-token limit, masked mean pooling, L2 normalization and cosine similarity. Ten messages retain metadata headers. [Pinned upstream](https://github.com/UCSB-NLP-Chang/GroupMemBench/tree/461f00c3e8a1a4a3a2ed5814b729014502c4702f)

**Soft selection.** BM25/E5 rankings form 100 shared candidates. RRF [6] is divided by its candidate maximum; greedy selection adds feature matches and penalizes redundancy:

`RRF(m) = sum_r 1 / (60 + rank_r(m))`

`score(m | S) = normalized_RRF(m) + sum_j w_j f_j(q,m) - 0.10 max_{s in S} Jaccard(m,s)`

S is the already-selected set; features encode metadata matches and Jaccard uses content tokens. Group, phase, speaker and responsibility weights are 0.10, 0.25, 0.15 and 0.15. Fusion sets them to zero; ablations remove person, group, or group/phase features. A reply/date variant protects E5's first five messages and may use two later slots for eligible parents or action-matched date evidence. [Configuration](../../configs/soft_rerank_v1.json)

**Dates and QA.** The rule annotates today, tomorrow and by-weekday using each message's calendar date, inclusively. The shared 4-bit Qwen3-4B [10] answers and judges with fixed prompts, temperature 0.2, question/role seeds, 512/256 output budgets and thinking disabled. Judging strips one outer angle-bracket pair under the frozen rule. Gold answers are used only for judging; categories and synthetic decision/noise flags do not enter retrieval or generation. [Annotator](../../scripts/prepare_date_annotation_qa.py) · [QA settings](../../results/final_eval299_20261119_210500/baseline_config.json)

<!-- pagebreak -->

## 4. Development results and error analysis

| Question type | N | BM25 | E5 | Fusion | Full rerank |
| --- | ---: | ---: | ---: | ---: | ---: |
| Multi-hop | 26 | 11 | 14 | 8 | 8 |
| Knowledge update | 21 | 7 | 9 | 8 | 8 |
| Temporal | 25 | 5 | 3 | 6 | 6 |
| Implicit user | 12 | 8 | 7 | 8 | 7 |
| Term ambiguity | 27 | 0 | 2 | 0 | 1 |
| Abstention | 17 | 10 | 9 | 11 | 11 |
| Total correct | 128 | 41 | 44 | 41 | 41 |

Cells are correct counts. Accuracies are 32.03% for BM25, fusion and full reranking, and 34.38% for E5. No-person, no-group and no-group/phase score 41, 40 and 41. Full reranking changes 48 contexts versus fusion, with four gains and four losses; versus E5, it gains 12 and loses 15. [Full ablations](../../results/soft_rerank_20261118/analysis/summary.json)

**Selection trade-off.** Group scoring brings in Msg_15937 for Finance temporal_31, correcting July 16 to July 17. Speaker/phase cues recover Msg_9070, the asker's gating item for Technology user_implicit_26. However, moving Msg_18926 from rank seven to three in Finance temporal_34 still yields the wrong action date. Fusion and full reranking both drop Msg_1926, the ordering instruction for Technology multi_hop_13; that loss belongs to their shared selection stage.

**Review denominator.** We label 171 automatically incorrect BM25/E5 records by observable output. A purposive AI review covers 96 errors from 54 questions, distinguishing verified missing support, suspected gaps, update/condition errors, attribution errors and grading disputes. These are reviewed-subset findings, not population recall or human accuracy. [Review records](../../results/dev128_20261116/analysis/review_summary.json)

**Reply pilot.** On 32 development questions, original reply selection scores 9/32, lower-ranked child anchors 11/32, and added phase/action date selection 12/32. The held-out comparison evaluates the combined method, without isolating its two components. [Pilot](../../results/reply_phase_action_date_20261119_173607/QA32_REPORT.md)

<!-- pagebreak -->

## 5. Held-out results and computational efficiency

| Condition | Correct / 299 | Accuracy | Finance / 149 | Technology / 150 |
| --- | ---: | ---: | ---: | ---: |
| E5 raw | 84 | 28.09% | 47 | 37 |
| E5 + dates | **111** | **37.12%** | **64** | **47** |
| Reply/date raw | 81 | 27.09% | 43 | 38 |
| Reply/date annotated | 107 | 35.79% | 60 | 47 |

With fixed E5 retrieval, 44 questions improve and 17 regress; 67 are correct in both conditions and 171 incorrect in both. The +9.03-point paired 95% bootstrap interval is [4.01, 14.05] (50,000 question-level draws, seed 299211). Temporal scores rise from 12/57 to 24/57; abstention falls from 22/40 to 19/40. [Categories and pairs](../../results/final_eval299_20261119_210500/comparison.json)

| Condition | New answer / judge calls | New request min | Logical request min | MLX peak GiB |
| --- | ---: | ---: | ---: | ---: |
| E5 raw | 299 / 299 | 68.19 | 68.19 | 2.817 |
| E5 + dates | 277 / 190 | 60.46 | 69.43 | 2.817 |
| Reply/date raw | 196 / 116 | 41.05 | 68.02 | 2.817 |
| Reply/date annotated | 192 / 82 | 38.79 | 68.01 | 2.832 |

**Measurement.** Runs use an Apple M5, 16 GiB unified memory and macOS 26.5. Logical time includes identical-input reuse at its recorded cost; new time measures executed requests. Four conditions take 3 h 28 min 35 s; coordinator peak RSS is 178.6 MiB. Shared retrieval/prechecks take 12.56 s at 1.22 GiB peak RSS. RSS and MLX allocation are not added.

**Quality versus cost.** Annotation inserts 1,394 dates into 277 E5 inputs, adding 2.55% logical input tokens across answer/judge requests and 1.24 logical request minutes, with unchanged measured peak model allocation. It adds no LLM calls or index rebuild. Four-bit inference is a local feasibility choice, not a measured improvement over full precision. [Resource records](../../results/final_eval299_20261119_210500/report.md)

<!-- pagebreak -->

## 6. Calendar checks, generalization and reliability

**Calendar-only check.** Of 299 questions, 94 request a single date with an unambiguous date-only reference. Raw/annotated answers parse on 65/94 and 81/94. On the same 63 where both parse, matches rise from 23 to 36, with 15 gains and two losses. This conditional denominator is not overall accuracy. The check agrees with the judge on evaluated date values and leaves nine prior AI-review disputes unresolved. [Rules and records](../../results/date_verification_20261121/REPORT.md)

**Date trajectories.** Finance temporal_8 asks for Procurement's vendor-pack deadline: Msg_17526 is posted July 27 and says by Tuesday EOD. Annotation changes the answer from July 27 to July 29. Technology temporal_14 instead asks when feedback was requested. Annotation yields July 28, the delivery deadline, rather than the requested event date. Correct normalization does not establish event relevance. [Evidence](../../results/final_eval299_20261119_210500/evidence_audit.md)

**Healthcare validation.** We apply the frozen contrast once to all 130 questions in a separate synthetic domain:

| Measure | Raw | Annotated |
| --- | ---: | ---: |
| Automatic correct / 130 | 40 | 50 |
| Temporal correct / 37 | 8 | 16 |
| Abstention correct / 19 | 12 | 10 |
| Calendar matches, both parsed / 31 | 9 | 16 |

The +7.69-point paired interval [-0.77, +16.15] includes zero. Annotation triggers on 129/130 inputs. This is a limited transfer check, not validation on real conversations. [Healthcare audit](../../results/healthcare_date_validation_20261121/date_verification/REPORT.md)

**Judge reliability.** Codex AI reviews all 61 E5 grading disagreements and eight sampled agreements: 24 substantive gains, eight regressions, and nine unresolved questions. Its model ID was unrecorded. Equivalent freeze-condition answers for Technology multi_hop_38 receive different automatic grades. We retain those grades; targeted AI review does not estimate human accuracy, and [9]'s stronger-judge agreement cannot be transferred to our 4B generator/judge. [Audit](../defense_20261120/reliability/CONCLUSION.md)

<!-- pagebreak -->

## 7. Follow-up diagnostics and conclusions

**Single-message backfill.** From E5 plus dates, C may replace one of ranks 6-10 with action/object/date-matched evidence from ranks 11-100. The primary set excludes the 40 questions used to develop this rule.

| Development sample | A | C | Difference, pp | Paired 95% CI, pp |
| --- | ---: | ---: | ---: | ---: |
| Primary, 88 questions | 34/88 | 35/88 | +1.14 | [-3.41, +5.68] |
| All 128 questions | 48/128 | 51/128 | +2.34 | [-2.34, +7.03] |

Backfill recovers Msg_3651's deadline for Finance multi_hop_1, displaces Msg_1926's ordering rule for Technology multi_hop_13, and retrieves Msg_19653's schema without correcting Finance multi_hop_17. Its primary interval includes zero. A short-prompt test gives 14/40 versus 16/40, but AI review confirms 13 each. [Trajectories](RESULTS_AND_REPRODUCTION.md)

**Event/version replay.** A uses E5 plus dates; B expands candidates and uses content fusion; V adds version cues to B's pool.

| Run, 128 development questions | A | B | V |
| --- | ---: | ---: | ---: |
| Original | 48 | 49 | 49 |
| Independent replay | 48 | 47 | 50 |

All 384 answer requests match between runs. The baseline is reused; B/V produce 31 different answers and three changed grades. Identical judge requests retain identical verdicts; the underlying generation variation is undetermined. V's replay gain over A has interval [-2.34, +5.47] points. AI review fully supports only one of four automatic gains. These variants remain development diagnostics. [Reconciliation](../../results/event_memory_closeout_20261125/reconciliation_20261126/RECONCILIATION.md)

**Limits and conclusion.** E5 plus dates is the strongest formal setting, at 111/299. Metadata can recover or displace evidence; normalization cannot adjudicate conflicting decisions, time zones, quoted dates or business calendars. Bootstrap intervals condition on one model/judge protocol, not repeated-generation or human-score uncertainty. This synthetic-domain, single-backbone study establishes a measured intervention, not a universally superior memory system.

<!-- pagebreak -->

## 8. Contributions, AI assistance and reproducibility

**Contributions.** Peidong Wang led retrieval/method implementation and algorithm checks. Shing Yuet ZHANG led experiment reproduction, statistical and efficiency checks. Qibo Cai led evidence review, literature and report/poster integration. All three share final review and responsibility for understanding the full pipeline.

**AI assistance.** Codex assisted coding/debugging, analysis, literature verification, drafting and layout. AI evidence reviews are labeled and do not replace recorded automatic grades. No independent human-adjudicated accuracy is claimed. Saved code, configurations, outputs and message IDs support verification. [Repository/setup](../../README.md) · [Reproduction guide](RESULTS_AND_REPRODUCTION.md)

## References

- [1] Yang, J., et al. (2026). [GroupMemBench: Benchmarking LLM Agent Memory in Multi-Party Conversations](https://arxiv.org/abs/2605.14498). arXiv:2605.14498.
- [2] Hu, C., et al. (2026). [Evaluating Long-Horizon Memory for Multi-Party Collaborative Dialogues](https://arxiv.org/abs/2602.01313). arXiv:2602.01313.
- [3] Lewis, P., et al. (2020). [Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks](https://arxiv.org/abs/2005.11401). NeurIPS 33, 9459-9474.
- [4] Robertson, S., and Zaragoza, H. (2009). [The Probabilistic Relevance Framework: BM25 and Beyond](https://doi.org/10.1561/1500000019). Foundations and Trends in Information Retrieval, 3(4), 333-389.
- [5] Wang, L., et al. (2022). [Text Embeddings by Weakly-Supervised Contrastive Pre-training](https://arxiv.org/abs/2212.03533). arXiv:2212.03533.
- [6] Cormack, G. V., Clarke, C. L. A., and Büttcher, S. (2009). [Reciprocal Rank Fusion outperforms Condorcet and individual Rank Learning Methods](https://doi.org/10.1145/1571941.1572114). SIGIR, 758-759.
- [7] Chang, A. X., and Manning, C. D. (2012). [SUTime: A Library for Recognizing and Normalizing Time Expressions](https://aclanthology.org/L12-1122/). LREC, 3735-3740.
- [8] Liu, N. F., et al. (2024). [Lost in the Middle: How Language Models Use Long Contexts](https://aclanthology.org/2024.tacl-1.9/). TACL 12, 157-173.
- [9] Zheng, L., et al. (2023). [Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena](https://arxiv.org/abs/2306.05685). NeurIPS Datasets and Benchmarks.
- [10] Yang, A., et al. (2025). [Qwen3 Technical Report](https://arxiv.org/abs/2505.09388). arXiv:2505.09388.
