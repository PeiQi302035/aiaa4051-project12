# 原自动分与 AI 复核配对汇总

仅 A 对、仅 B 对只计一边对另一边错。任一边未决的题单列。各条件正确数分母使用该层全部题，未决不计入已确认正确。

| 口径 | 题型 | A 对／题 | B 对／题 | 两者都对 | 仅 A 对 | 仅 B 对 | 两者都错 | 未决题 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 原自动 | 时间推理 | 3/16 | 3/16 | 3 | 0 | 0 | 13 | 0 |
| 原自动 | 知识更新 | 4/8 | 5/8 | 4 | 0 | 1 | 3 | 0 |
| 原自动 | 拒答 | 5/8 | 4/8 | 4 | 1 | 0 | 3 | 0 |
| 原自动 | 非时间对照 | 2/8 | 4/8 | 2 | 0 | 2 | 4 | 0 |
| 原自动 | 合计 | 14/40 | 16/40 | 13 | 1 | 3 | 23 | 0 |
| AI 复核 | 时间推理 | 3/16 | 3/16 | 3 | 0 | 0 | 12 | 1 |
| AI 复核 | 知识更新 | 3/8 | 2/8 | 2 | 1 | 0 | 5 | 0 |
| AI 复核 | 拒答 | 5/8 | 4/8 | 4 | 1 | 0 | 2 | 1 |
| AI 复核 | 非时间对照 | 2/8 | 4/8 | 2 | 0 | 2 | 4 | 0 |
| AI 复核 | 合计 | 13/40 | 13/40 | 11 | 2 | 2 | 23 | 2 |

## 复核后真正翻转的题

- **B 转对** Technology/multi_hop/multi_hop_36。真实转对。Msg_26353 明确 only closure gates 是 Support workbook lock 与 Engineering dedupe key post。A 添加样例和验关键字，B 只保留两项。
- **B 转对** Technology/term_ambiguity/term_ambiguity_30。真实转对。Msg_1010 在问题点名的阶段与 Testing and Validation 主题中明示 QA 的 5–10 个 edge cases。
- **B 转错** Technology/abstention/abstention_35。真实退步。A 拒答；B 把表格所需字段名 env ID 当成实际 ID。Msg_24071 和 Msg_18725 只规定填字段。
- **B 转错** Finance/knowledge_update/knowledge_update_22。真实退步。两答都省略完整 handoff/training/coverage 范围，但 A 回答概括性团队分工并保留联合初筛。B 明确回到 Ops-only，和 Top 10 的 Msg_5476 冲突。Msg_5454 补足全条件，在第 18 名，未送入。按完整条件从严计分时，A 应另列部分回答。
- **两答未决** Finance/abstention/abstention_42。参考拒答。Top 10 对 7/19 有 readiness 相关检查与 cutover path，对 7/28 有另一风险窗口。两答同报 7/19，但题面没有明确阶段或目标的时间类型。两答均列未决，保留原自动错。
- **两答未决** Finance/temporal/temporal_26。Msg_16498 原话“open items in the spec”及“send decisions by tomorrow”，支持 7/28，未进候选池。实际 Top 10 的同提问者 Msg_12788 确也要求 7/25 交三项未决事项，但项目不同，题面未限定。两答均采用 7/25，保留原判错并列未决。

## 原裁判与参考答案差异

- Finance/abstention/abstention_42，参考范围未决。参考拒答。Top 10 对 7/19 有 readiness 相关检查与 cutover path，对 7/28 有另一风险窗口。两答同报 7/19，但题面没有明确阶段或目标的时间类型。两答均列未决，保留原自动错。
- Finance/knowledge_update/knowledge_update_22，过宽 B。真实退步。两答都省略完整 handoff/training/coverage 范围，但 A 回答概括性团队分工并保留联合初筛。B 明确回到 Ops-only，和 Top 10 的 Msg_5476 冲突。Msg_5454 补足全条件，在第 18 名，未送入。按完整条件从严计分时，A 应另列部分回答。
- Technology/knowledge_update/knowledge_update_12，过宽 B。参考与 Msg_3740 一致。B 补上例外清单和签字前验证，但仍没答冻结 state model 和三团队，且混入其他项目。裁判声称 B 已写冻结，该短语实际未出现。
- Technology/knowledge_update/knowledge_update_27，过宽 A/B。Msg_4703 明确只冻结 UX copy 且序列保持开放，需等待 dependency window 和 rollback decision point。Top 10 只能拼出部分条件，且另有 Msg_4475 的过渡决策。两答都未给只冻结 UX copy，原判均通过。
- Finance/temporal/temporal_26，参考范围未决。Msg_16498 原话“open items in the spec”及“send decisions by tomorrow”，支持 7/28，未进候选池。实际 Top 10 的同提问者 Msg_12788 确也要求 7/25 交三项未决事项，但项目不同，题面未限定。两答均采用 7/25，保留原判错并列未决。

19 道题的实际送判文本发生变化，其中 15 道原自动分相同。逐题比较见全量表。原分均保留。
