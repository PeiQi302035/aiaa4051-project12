# Part 3 held-out retrieval comparison

Every arm uses the original 299 Finance and Technology questions, two 30,000-message corpora, the same local 4-bit Qwen3-4B, fixed answer and judge requests, and ten raw messages. The metadata scorer is the development-frozen full variant with a 100-message BM25/E5 candidate union. The question IDs are disjoint from rule development and had been evaluated previously for the date study. The run did not tune the rule on these outcomes. Exact request hashes and parsed grades were verified for all 299 reused E5 answer/judge pairs.

## Automated results

| Question type | n | BM25 raw | E5 raw | Full raw |
| --- | ---: | ---: | ---: | ---: |
| Overall | 299 | 103/299 (34.45%) | 84/299 (28.09%) | 97/299 (32.44%) |
| Multi-hop | 63 | 25/63 (39.68%) | 19/63 (30.16%) | 22/63 (34.92%) |
| Knowledge update | 47 | 12/47 (25.53%) | 7/47 (14.89%) | 12/47 (25.53%) |
| Temporal | 57 | 15/57 (26.32%) | 12/57 (21.05%) | 14/57 (24.56%) |
| Implicit user | 31 | 13/31 (41.94%) | 11/31 (35.48%) | 14/31 (45.16%) |
| Term ambiguity | 61 | 8/61 (13.11%) | 13/61 (21.31%) | 14/61 (22.95%) |
| Abstention | 40 | 30/40 (75.00%) | 22/40 (55.00%) | 21/40 (52.50%) |

| Comparator | Full only correct | Comparator only correct | Full minus comparator | Paired 95% interval |
| --- | ---: | ---: | ---: | ---: |
| E5 | 36 | 23 | +4.35 pp | [-0.67, +9.36] pp |
| BM25 | 35 | 41 | -2.01 pp | [-7.69, +3.68] pp |

The full selector scores 13 more correct than E5 and six fewer than BM25. Both paired intervals include zero. The full-system comparisons mix fusion and metadata effects. The development comparison with matched fusion isolates the added metadata cues in that setting. The original date-intervention comparison remains 84/299 to 111/299, +9.03 pp with paired 95% CI [+4.01, +14.05] pp. The saved formal outputs were verified against the original SHA-256 hashes.

## Speaker and group evidence

On the 26 questions with a rule-identified target author, a matching author appears at rank 1 on 13 for BM25, 13 for E5 and 22 for full. The same-author message appears somewhere in Top 10 on 23, 25 and 25, respectively. On ten explicit group targets, the named channel appears in Top 10 on eight, eight and nine. These are metadata matches. The rubric-relevant answer support is examined separately in the 40-question AI review.

- **Evidence use improved.** Finance implicit-user question 2. Full moves User_3’s Msg_29592 from E5 rank 8 to rank 2 and answers the original-cycle blocker. E5 picked User_2’s blocker, and BM25 picked another cycle. The explicit author detector did not fire on “I flagged,” so this gain cannot be assigned to the speaker bonus.
- **Direct support was still misused.** Technology multi-hop question 31. Msg_17842 is rank 1 for full and BM25. It sets July 22 for the decision, yet full answers July 27 after considering a different source-mapping instruction.
- **Automatic gains include judge disagreements.** In Finance implicit-user question 14, Msg_13505 names Reporting. Both E5 and full omit Reporting while naming Compliance, yet full receives an automatic positive. No scores were overwritten.

## Reproduction and cost

The seed-299211 paired percentile bootstrap uses 50,000 draws of questions. The retrieval check reproduces 128 saved BM25 development lists and the 42 full reranker lists available in the archived case records. The new answers and grades took about 2 hours 3 minutes on the local model service. Across the two new arms, the cache records 598 new answer requests and 468 new judge requests. Exact equivalent requests reuse saved outputs. The highest executed MLX model allocation was about 2.82 GiB. These measurements are scoped to this run.

[Commands](commands.txt) · [Frozen manifest](run_manifest.json) · [Machine-readable scores](summary.json) · [AI evidence review](AI_SCOPE_REVIEW.md) · [Metadata ranks](scope_retrieval.json) · [QA resource record](qa_resources.json)
