# Project 12｜逐题对账与复现入口

从项目根目录运行 `.venv/bin/python reports/submission_20261120/verify_saved_results.py`。脚本只读已保存的逐题 JSONL 和冻结清单，不调用模型。它核对 128 道配对记录、26 道换位复核、各分层配对区间和四组 299 题原分。已核对的输出见 [verified_counts.json](verified_counts.json)。

## 主分析五道自动翻转

主分析为 88 道未参与单条补位开发的问题。已参与开发的 40 道题是 29 题离线试跑、8 题 QA 和参与定规则的既有病例的去重并集。17 道主分析题实际换位。所有原答案和原自动分沿用存档。

| UID | 自动 A→C | AI 证据 A→C | 对账依据 |
| --- | --- | --- | --- |
| Finance/multi_hop/multi_hop_1 | 错→对 | 错→对 | 新 Msg_3651 把 Reporting 核验企业 ESG 标准的截止日定在 7/18，A 答了 7/27。 |
| Finance/temporal/temporal_15 | 错→对 | 错→对 | 新 Msg_8110 将三条 override 路径及 proof artifacts 与 7/18 写在同一句，A 采用另一阶段的 7/08。原 Msg_26954 也支持 7/18，属于强化已有证据。 |
| Technology/multi_hop/multi_hop_19 | 错→对 | 错→对 | 新 UX 消息 Msg_29585 将关闭 `Detected` 与 7/08 对应，A 说未给明确日期。 |
| Technology/multi_hop/multi_hop_13 | 对→错 | 对→错 | 移出 Msg_1926 后，C 只讲冲突处理机制，漏掉重复事件和乱序回放的先后次序。 |
| Finance/multi_hop/multi_hop_39 | 对→错 | 错→错 | 共有 Msg_20898 给出控制映射归属和报告时点。A 两项都在讲所有权或审批，裁判过宽放行。C 提到了报告节奏，但仍把控制映射归属答成政策文字归属。 |

自动净增 1 道来自 3 道转对和 2 道转错。AI 核实净增 2 道来自 3 道转对和 1 道转错。唯一差异是 Finance multi_hop_39 的 A 过宽判分。五道都有归因，当前 AI 复核中未决为 0。仍需组员独立核对。补充的 40 道中还有一次 A 过宽的自动转错，Technology knowledge_update_27 的 A、C 都遗漏仅冻结 UX copy 的关键条件。短提示的 40 题 AI 复核另有 2 道未决，属于另一实验。[配对汇总](../../results/dev128_conditional_backfill_20261120_153145/paired_summary.md) · [全部补位案](../../results/dev128_conditional_backfill_20261120_153145/ai_changed_case_review.md)

## 演示时打开的三条案例

在 [逐题 JSONL](../../results/dev128_conditional_backfill_20261120_153145/paired_per_question.jsonl) 搜索完整 UID，再到实际送入模型的 [A 上下文](../../results/dev128_conditional_backfill_20261120_153145/context_A.jsonl) 或 [C 上下文](../../results/dev128_conditional_backfill_20261120_153145/context_C.jsonl) 搜索消息 ID。用 `original_e5_rank` 识别原排名，用 `rank` 识别入模位置。

| 讲解 | 定位 | 一句话说明 |
| --- | --- | --- |
| 补入后答对 | `Finance/multi_hop/multi_hop_1` · C 补入 `Msg_3651`（E5 #26 → 槽位 #8） | 检索补回 Reporting 核验同一企业标准的 7/18 期限，答案从 7/27 改为 7/18。 |
| 挤出后答错 | `Technology/multi_hop/multi_hop_13` · A 的 `Msg_1926`（#7）被 `Msg_4094`（#72）替换 | 排序挤出了唯一正面说明先重复、后乱序的消息，C 只描述冲突处理，漏掉顺序。 |
| 进了上下文仍答错 | `Finance/multi_hop/multi_hop_17` · C 补入 `Msg_19653`（#31 → #10） | 正确的 `feedback schema` 已入模，回答仍采用 `Msg_9071` 的 `pilot flow` 备选。 |

## 配置、命令与可追踪证据

| 内容 | 入口 |
| --- | --- |
| 299 题正式四组和资源口径 | [正式汇总](../../results/final_eval299_20261119_210500/report.md) · [冻结与哈希](../../results/final_eval299_20261119_210500/run_manifest.json) · [模型和检索配置](../../results/final_eval299_20261119_210500/baseline_config.json) |
| 299 题原逐题结果 | [E5 原文](../../results/final_eval299_20261119_210500/qa_dense.jsonl) · [E5 标注](../../results/final_eval299_20261119_210500/qa_dense_inline.jsonl) · [父回复原文](../../results/final_eval299_20261119_210500/qa_reply_phase_action_date.jsonl) · [父回复标注](../../results/final_eval299_20261119_210500/qa_reply_phase_action_date_inline.jsonl) |
| 原模型提示与日期标注 | [回答提示](../../results/final_eval299_20261119_210500/agent_system.txt) · [裁判提示](../../results/final_eval299_20261119_210500/judge_system.txt) · [日期标注实现](../../scripts/prepare_date_annotation_qa.py) |
| dev128 样本、规则、实际命令 | [样本清单](../../results/dev128_conditional_backfill_20261120_153145/sample_manifest.json) · [冻结清单](../../results/dev128_conditional_backfill_20261120_153145/freeze.json) · [C 配置](../../results/dev128_conditional_backfill_20261120_153145/config.json) · [执行命令](../../results/dev128_conditional_backfill_20261120_153145/commands.txt) · [规则实现](../../src/group_memory/conditional_backfill.py) |
| dev128 逐题、评测与资源 | [逐题检索轨迹](../../results/dev128_conditional_backfill_20261120_153145/decisions.jsonl) · [A 原答案与分数](../../results/dev128_conditional_backfill_20261120_153145/qa_A.jsonl) · [C 原答案与分数](../../results/dev128_conditional_backfill_20261120_153145/qa_C.jsonl) · [资源记录](../../results/dev128_conditional_backfill_20261120_153145/qa_run.json) |
| 短提示开发诊断 | [原自动结果](../../results/dev_date_binding_20261120_140848/report.md) · [AI 复核结果](../../results/dev_date_binding_ai_audit_20261120_145849/paired_summary.md) |

本轮展示使用保存结果。命令档案供正式复现，涉及推理时应另建目录。复算 AI 标签前先核对成对输出一致。
