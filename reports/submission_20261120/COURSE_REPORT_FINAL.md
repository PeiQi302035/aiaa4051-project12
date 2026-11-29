# Evidence Selection and Date Grounding in Multi-Party Conversation Memory

AIAA 4051 NLP · Project 12 · Group report · 28 November 2026

Peidong Wang (50025488) · Shing Yuet ZHANG (50030108) · Qibo Cai (50026717)

## Abstract

On 128 GroupMemBench development questions, metadata-aware reranking tied matched content fusion at 41/128, with four gains and four losses. BM25 scored 41/128 and E5 scored 44/128. On 299 held-out questions, keeping E5's ordered Top 10 fixed, programmatic date annotation raised automated correctness from 84/299 to 111/299 (+9.03 percentage points, paired 95% CI [+4.01, +14.05]). Logical input tokens rose 2.55%, with no additional model calls. Time and multi-hop reasoning improved, while abstention declined.

## 1. Motivation and research questions

The same action can recur in different channels, and a post can refer to a date other than its own. A memory system must first retain the relevant messages and then interpret who said what, about which event, and when.

**RQ1 (selection).** Do speaker, group and related metadata improve retrieval and downstream QA beyond matched content fusion? **RQ2 (interpretation).** With the same retrieved messages, does adding absolute dates improve QA? RQ1 addresses the project's retrieval objective. RQ2 tests a downstream repair.

![Figure 1. Two research questions, a shared ordered Top 10 and parallel QA arms.](WORKFLOW.svg)

**Figure 1.** RQ1 compares selection on dev128. For RQ2, only context text changes after E5 retrieval. The same QA and judge settings apply to both arms.

<!-- pagebreak -->

## 2. Related work and experimental design

**Collaborative memory.** GroupMemBench [1] tests six reasoning categories in synthetic multi-channel conversations. EverMemBench [2] motivates attention to attribution and changing decisions. We evaluate on GroupMemBench. RAG [3] provides the retrieval/generation split. BM25 [4] supplies lexical matching, E5 [5] semantic matching and reciprocal rank fusion (RRF) [6] combines rankings. A matched fusion control isolates the contribution of metadata from combining retrievers.

**Interpretation and scoring.** SUTime [7] motivates deterministic time normalization. We test a narrower timestamp-based rule with a fixed generator. Prior work on context position [8] motivates checking whether a retrieved message is actually used. We did not vary position independently. LLM judging [9] supports scalable scoring, and the shared Qwen3 [10] backbone makes independent validity checks important.

| Domain | Messages | Development | Held out |
| --- | ---: | ---: | ---: |
| Finance | 30,000 | 65 | 149 |
| Technology | 30,000 | 63 | 150 |
| Total | 60,000 | 128 | 299 |

**Data and controls.** Question UIDs were stratified by domain and category (seed 42). Splits share the historical corpora. The four held-out configurations were frozen before inference. Healthcare (130 questions) is a separate synthetic-domain check. Reference answers enter the judge only during inference. Question-type labels and synthetic decision/noise flags do not enter retrieval or generation. [Split UIDs](https://github.com/PeiQi302035/aiaa4051-project12/blob/22967148b5e4ec61c15d583bb9117691dc6d37d0/data/splits/split_ids.json) · [Formal manifest](https://github.com/PeiQi302035/aiaa4051-project12/blob/22967148b5e4ec61c15d583bb9117691dc6d37d0/results/final_eval299_20261119_210500/run_manifest.json)

**Evaluation.** We report answer correctness under the saved judge. Evidence review traces whether support was available, selected and used. Shared corpora and fixed judge outputs bound what the paired intervals describe.

<!-- pagebreak -->

## 3. Methods and protocol

**Content baselines.** BM25 uses the official tokenizer. E5-small-v2 uses query/passage prefixes, a 512-token limit, masked mean pooling, L2 normalization and cosine similarity. Both supply 10 messages with metadata headers. [Pinned upstream](https://github.com/UCSB-NLP-Chang/GroupMemBench/tree/461f00c3e8a1a4a3a2ed5814b729014502c4702f)

**RQ1.** Take the first 50 hits per retriever, deduplicate and fill the 100-candidate pool in rotation. Sum reciprocal ranks over lists containing the message, with rank constant 60. Divide by the candidate maximum. Select 10 greedily using the score below, with zero redundancy for the first pick.

`score(m | S) = normalized RRF(m) + weighted metadata matches - 0.10 max Jaccard(m, s), s in S`

Jaccard uses content tokens. Heuristic weights are group .10, phase .25, speaker .15 and responsibility .15. The matched fusion control keeps the same pool and redundancy term, with feature weights set to zero. [Implementation](https://github.com/PeiQi302035/aiaa4051-project12/blob/22967148b5e4ec61c15d583bb9117691dc6d37d0/src/group_memory/soft_rerank.py) · [Weights](https://github.com/PeiQi302035/aiaa4051-project12/blob/22967148b5e4ec61c15d583bb9117691dc6d37d0/configs/soft_rerank_v1.json)

**RQ2.** Use each message's calendar date to augment today, tomorrow and by-weekday expressions. For by-weekday, the inclusive offset is (target weekday minus post weekday) modulo 7. A Sunday post on July 27 referring to Tuesday becomes July 29. The original text remains visible. The comparison measures the annotation as implemented, including the added tokens. [Date rules](https://github.com/PeiQi302035/aiaa4051-project12/blob/22967148b5e4ec61c15d583bb9117691dc6d37d0/scripts/prepare_date_annotation_qa.py)

**Formal retrieval variant.** The distinct reply/date variant protects E5's first five slots and may use up to two later slots for reply parents or action-matched date evidence. The 32-question development pilot gave 9/32, 11/32 and 12/32 as these rules were added. [Pilot](https://github.com/PeiQi302035/aiaa4051-project12/blob/22967148b5e4ec61c15d583bb9117691dc6d37d0/results/reply_phase_action_date_20261119_173607/QA32_REPORT.md)

**Answer and judge.** Both use local 4-bit Qwen3-4B, fixed prompts and question/role seeds, temperature 0.2, 512/256 output tokens and thinking disabled. One outer angle-bracket pair is stripped before judging. [QA settings](https://github.com/PeiQi302035/aiaa4051-project12/blob/22967148b5e4ec61c15d583bb9117691dc6d37d0/results/final_eval299_20261119_210500/baseline_config.json)

<!-- pagebreak -->

## 4. RQ1: Development results and metadata cases

| Question type | N | BM25 | E5 | Fusion | Full rerank |
| --- | ---: | ---: | ---: | ---: | ---: |
| Multi-hop | 26 | 11 | 14 | 8 | 8 |
| Knowledge update | 21 | 7 | 9 | 8 | 8 |
| Temporal | 25 | 5 | 3 | 6 | 6 |
| Implicit user | 12 | 8 | 7 | 8 | 7 |
| Term ambiguity | 27 | 0 | 2 | 0 | 1 |
| Abstention | 17 | 10 | 9 | 11 | 11 |
| Total correct | 128 | 41 | 44 | 41 | 41 |

**No net gain against matched fusion.** Reranking changed 48 message sets, with four gains and four losses. Against E5, it gained 12 and lost 15. Removing person, group or group/phase cues gave 41, 40 and 41 correct. The candidate pools contained group and speaker matches for 6/128 and 19/128 questions. These counts describe opportunities for the features to fire. [Ablations](https://github.com/PeiQi302035/aiaa4051-project12/blob/22967148b5e4ec61c15d583bb9117691dc6d37d0/results/soft_rerank_20261118/analysis/summary.json)

**Group case (Finance temporal_31).** Fusion returned messages from a different project about similar fields and answered July 16 for Ops' field-map date. The group cue brought the Regulatory Compliance Program's `Msg_15937` to rank 9, displacing an AML project message. Posted July 17, it asks Ops to publish “the final field map today” once the backup owner is explicit. The answer changed to July 17 and matched the reference.

**Speaker and phase case (Technology user_implicit_26).** The question's “I” refers to User_9. Fusion answered “Security stamp,” language found in User_4's `Msg_17520` from Define Requirements. Full reranking dropped that message and added User_9's `Msg_9070` at rank 7. It names “Platform alignment on access patterns” as User_9's gating item in Review Engine Implementation. The answer matched the reference. Both speaker and phase bonuses applied to `Msg_9070`. [Both case records](https://github.com/PeiQi302035/aiaa4051-project12/blob/22967148b5e4ec61c15d583bb9117691dc6d37d0/results/soft_rerank_20261118/analysis/review_cases.json)

<!-- pagebreak -->

## 5. Failure analysis: Selection and interpretation

**Observable symptoms.** The 171 automatic development errors comprise 87 BM25 and 84 E5 outputs. BM25/E5 counts are 28/34 date mismatches, 13/2 apparent false refusals, 7/8 errors on unanswerable questions, 0/1 truncations and 39/39 other mismatches.

**Evidence review.** Codex AI assigned one primary label to each of 96 selected error records from 54 questions. Percentages use the 96 reviewed records. Population rates would require representative annotation.

| Evidence-review category | BM25 | E5 | Total | Share |
| --- | ---: | ---: | ---: | ---: |
| Known support missed by Top 10 | 28 | 1 | 29 | 30.2% |
| Suspected evidence gap | 7 | 29 | 36 | 37.5% |
| Update or necessary-condition error | 5 | 3 | 8 | 8.3% |
| Speaker, role or event selection error | 3 | 1 | 4 | 4.2% |
| Relative-date error | 1 | 0 | 1 | 1.0% |
| Disputed temporal anchor | 2 | 3 | 5 | 5.2% |
| Strict or borderline judge | 4 | 3 | 7 | 7.3% |
| Ambiguous reference | 2 | 1 | 3 | 3.1% |
| Unsupported answer on unanswerable question | 1 | 1 | 2 | 2.1% |
| Truncation | 0 | 1 | 1 | 1.0% |
| Total | 53 | 43 | 96 | 100% |

The 29 known omissions have identified supporting messages. The 36 suspected gaps lack that confirmation. The grouped labels cannot separately quantify channel confusion, belief attribution, reply loss or cross-participant reasoning. Support labels are incomplete, so population Recall@10 is unmeasured. [Review counts](https://github.com/PeiQi302035/aiaa4051-project12/blob/22967148b5e4ec61c15d583bb9117691dc6d37d0/results/dev128_20261116/analysis/review_summary.json)

**Where repair fails.** The RQ1 cases show successful evidence recovery. Both fusion and full reranking also omitted the ordering instruction in `Msg_1926`. For Finance temporal_34, full reranking promoted `Msg_18926` from rank 7 to 3, yet the answer changed from the correct July 5 to July 25. The first case shows evidence loss during selection. The second shows a later interpretation error. [Case records](https://github.com/PeiQi302035/aiaa4051-project12/blob/22967148b5e4ec61c15d583bb9117691dc6d37d0/results/soft_rerank_20261118/analysis/review_cases.json)

<!-- pagebreak -->

## 6. RQ2: Held-out results and computational efficiency

| Condition | Correct / 299 | Accuracy | Finance / 149 | Technology / 150 |
| --- | ---: | ---: | ---: | ---: |
| E5 raw | 84 | 28.09% | 47 | 37 |
| E5 + dates | **111** | **37.12%** | **64** | **47** |
| Reply/date raw | 81 | 27.09% | 43 | 38 |
| Reply/date annotated | 107 | 35.79% | 60 | 47 |

Fixed E5 retrieval gives 44 gains, 17 losses, 67 correct in both and 171 wrong in both. The +9.03-point paired 95% bootstrap interval is [+4.01, +14.05] (50,000 UID-level draws, seed 299211). Annotation adds 27 correct with E5 and 26 with reply/date selection. Their contrast differs by 1/299, a descriptive comparison. [Paired scores](https://github.com/PeiQi302035/aiaa4051-project12/blob/22967148b5e4ec61c15d583bb9117691dc6d37d0/reports/defense_20261120/reliability/paired_stats.json)

| Held-out question type | E5 raw | E5 + dates | Change (pp) |
| --- | ---: | ---: | ---: |
| Multi-hop | 19/63 | 29/63 | +15.9 |
| Knowledge update | 7/47 | 8/47 | +2.1 |
| Temporal | 12/57 | 24/57 | +21.1 |
| Implicit user | 11/31 | 11/31 | 0.0 |
| Term ambiguity | 13/61 | 20/61 | +11.5 |
| Abstention | 22/40 | 19/40 | -7.5 |

**Quality versus cost.** On an Apple M5 with 16 GiB unified memory, annotation inserts 1,394 dates in 277 E5 contexts. Logical answer/judge time rises from 68.19 to 69.43 min (+1.24 min); input tokens rise 2.55%. Peak MLX allocation is 2.817 GiB in both arms. The 4-bit backbone fits local memory. Annotation needs no extra LLM calls or index rebuild.

**Reuse and scope.** Logical time counts reused requests at their recorded cost. The annotated arm executes 277 answer and 190 judge calls in 60.46 request min after reuse. Shared retrieval/prechecks take 12.56 s at 1.22 GiB peak RSS. These measurements describe different stages. [Resource records](https://github.com/PeiQi302035/aiaa4051-project12/blob/22967148b5e4ec61c15d583bb9117691dc6d37d0/results/final_eval299_20261119_210500/report.md)

<!-- pagebreak -->

## 7. Checks, limitations and conclusions

**Date values and event types.** Of 94 eligible single-date questions, 65 raw and 81 annotated answers parse. On the 63 where both parse, date matches improve from 23/63 to 36/63. In Finance temporal_8, `Msg_17526` anchors “by Tuesday EOD” to July 29. In Technology temporal_14, July 28 is the deadline; the question asks when feedback was requested. A valid date can describe the wrong event. [Calendar check](https://github.com/PeiQi302035/aiaa4051-project12/blob/22967148b5e4ec61c15d583bb9117691dc6d37d0/results/date_verification_20261121/REPORT.md) · [Date cases](https://github.com/PeiQi302035/aiaa4051-project12/blob/22967148b5e4ec61c15d583bb9117691dc6d37d0/results/final_eval299_20261119_210500/evidence_audit.md)

**Transfer.** Frozen Healthcare scores improve from 40/130 to 50/130 (+7.69 points, paired 95% CI [-0.77, +16.15]). Temporal improves from 8/37 to 16/37 and abstention falls from 12/19 to 10/19. The overall interval includes zero. [Transfer records](https://github.com/PeiQi302035/aiaa4051-project12/blob/22967148b5e4ec61c15d583bb9117691dc6d37d0/results/healthcare_date_validation_20261121/date_verification/REPORT.md)

**Judge validity.** The same model answers and grades. Codex AI reviewed 61 grade flips and eight same-grade pairs, finding 24 substantive gains, eight regressions and nine unresolved cases among other outcomes. Equivalent freeze-condition answers for Technology multi_hop_38 received different grades. The reviewer model ID was unrecorded. The question-level intervals describe the saved automatic results; neither they nor the targeted review estimate independent human accuracy. [Audit](https://github.com/PeiQi302035/aiaa4051-project12/blob/22967148b5e4ec61c15d583bb9117691dc6d37d0/reports/defense_20261120/reliability/CONCLUSION.md)

**Development diagnostics.** Single-swap backfill improves 34/88 to 35/88 outside its design subset (95% CI [-3.41, +5.68] points). The short prompt and event/version replay also lack stable gains. [Backfill](https://github.com/PeiQi302035/aiaa4051-project12/blob/22967148b5e4ec61c15d583bb9117691dc6d37d0/results/dev128_conditional_backfill_20261120_153145/paired_summary.md) · [Short prompt](https://github.com/PeiQi302035/aiaa4051-project12/blob/22967148b5e4ec61c15d583bb9117691dc6d37d0/results/dev_date_binding_ai_audit_20261120_145849/paired_summary.md) · [Replay](https://github.com/PeiQi302035/aiaa4051-project12/blob/22967148b5e4ec61c15d583bb9117691dc6d37d0/results/event_memory_closeout_20261125/reconciliation_20261126/RECONCILIATION.md)

**Conclusion.** We recommend E5 with dates among the four formal settings. Metadata cues can recover needed evidence, but RQ1 has no net development gain. The full reranker still lacks an independent evaluation and an aggregate measure of speaker/group errors. RQ2 supports a narrow date repair whose benefit depends on selecting the right event and retaining appropriate abstention.

<!-- pagebreak -->

## 8. Reproducibility, contributions and references

**Reproducibility.** Project links resolve to the archived evidence and code at commit [2296714](https://github.com/PeiQi302035/aiaa4051-project12/tree/22967148b5e4ec61c15d583bb9117691dc6d37d0). The repository is private and requires assessor access. Use the [reproduction guide](https://github.com/PeiQi302035/aiaa4051-project12/blob/22967148b5e4ec61c15d583bb9117691dc6d37d0/reports/submission_20261120/RESULTS_AND_REPRODUCTION.md) and [saved-results verifier](https://github.com/PeiQi302035/aiaa4051-project12/blob/22967148b5e4ec61c15d583bb9117691dc6d37d0/reports/submission_20261120/verify_saved_results.py) to recount the formal and development results without model calls. The [formal manifest](https://github.com/PeiQi302035/aiaa4051-project12/blob/22967148b5e4ec61c15d583bb9117691dc6d37d0/results/final_eval299_20261119_210500/run_manifest.json) identifies frozen inputs and outputs.

**Contributions.** Peidong Wang led retrieval/method implementation and algorithm checks. Shing Yuet ZHANG led experiment reproduction, statistics and efficiency checks. Qibo Cai led evidence review, literature and report/poster integration. All three share final review and responsibility for the full pipeline.

**AI assistance.** Codex assisted coding, analysis, literature verification, drafting and layout. ChatGPT assisted editorial restructuring and synthesis. AI evidence reviews are identified separately from the original grades.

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
