# 逐题补进、挤出与证据充分性

括号是原 E5 名次。B 和 C 使用同一题、同一尾位。命中为已核实支持，充分性由 AI 阅读实际上下文后评估。程序只有在离线选样和事后评分时查看支持标签。

| 样本 | UID | 触发与理由 | 移出 | B 补入 | C 补入 | 支持命中 A／B／C | 证据充分性 A／B／C | 补回必要证据 | AI 证据比较 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 池内 | Finance/multi_hop/multi_hop_17 | 是，补入匹配更高的句段，替换弱或重复尾位 | Msg_485（#10） | Msg_431（#11） | Msg_19653（#31） | — ／ — ／ Msg_19653 | 部分 ／ 部分 ／ 充分 | C | 移出 Msg_485 是 AML reason-code 任务。B 的 Msg_431 也是另一项目。C 的 Msg_19653 来自试点阶段 Risk Analyst，明确 “harden the feedback schema in the spec thread first”，足以回答。 |
| 池内 | Finance/temporal/temporal_25 | 是，补入匹配更高的句段，替换弱或重复尾位 | Msg_21417（#7） | Msg_25848（#11） | Msg_15588（#81） | — ／ — ／ Msg_15588 | 部分 ／ 部分 ／ 充分 | C | 移出 Msg_21417 是其他项目的控制路线投票。B 的 Msg_25848 只谈 UAT 和合规包。C 的第 81 名由 Compliance Officer 确认 “true regulatory deltas by Friday” 并剔除 implementation noise，原时间戳明确 7/25，补到所问动作、角色和日子。 |
| 池内 | Technology/multi_hop/multi_hop_29 | 否，无通过动作、对象、时间或范围约束的候选 | — | — | — | — ／ — ／ — | 不足 ／ 不足 ／ 不足 | — | 上下文相同，沿用上轮 AI 对实际 Top 10 的证据判断。 |
| 池内 | Technology/temporal/temporal_13 | 否，候选未明显超过原上下文 | — | — | — | — ／ — ／ — | 部分 ／ 部分 ／ 部分 | — | 上下文相同，沿用上轮 AI 对实际 Top 10 的证据判断。 |
| 池内 | Technology/temporal/temporal_19 | 否，无通过动作、对象、时间或范围约束的候选 | — | — | — | — ／ — ／ — | 部分 ／ 部分 ／ 部分 | — | 上下文相同，沿用上轮 AI 对实际 Top 10 的证据判断。 |
| 池内 | Technology/temporal/temporal_24 | 是，补入匹配更高的句段，替换弱或重复尾位 | Msg_5911（#7） | Msg_10486（#11） | Msg_10242（#37） | — ／ Msg_10486 ／ Msg_10242 | 部分 ／ 充分 ／ 充分 | B, C | 移出 Msg_5911 是遥测 pass/fail 与漂移记录要求。B 的 Msg_10486 直说 “Friday locked for the contract signoff on names, labels, and cadence”，7/15 的 Friday 为 7/18。C 的 Msg_10242 明示 schema drift 以及 Platform/Observability 要 “confirm the contract for metric names, labels, and cadence” by Friday。两组都补足合同确认期限。 |
| 池内 | Technology/temporal/temporal_26 | 否，无通过动作、对象、时间或范围约束的候选 | — | — | — | — ／ — ／ — | 不足 ／ 不足 ／ 不足 | — | 上下文相同，沿用上轮 AI 对实际 Top 10 的证据判断。 |
| 池外 | Finance/knowledge_update/knowledge_update_30 | 是，补入匹配更高的句段，替换弱或重复尾位 | Msg_22165（#8） | Msg_2497（#11） | Msg_2497（#11） | — ／ — ／ — | 不足 ／ 不足 ／ 不足 | — | B/C 都用第 11 名 Msg_2497，其 “no Finance signoff, no merge” 是同一项目旧路径。删除的是其他阶段 UAT 的 Msg_22165。目标是 Msg_3163 的 conditional merge 与 release 前复跑审批，移入旧政策未补齐，还会增加旧方案干扰。 |
| 池外 | Finance/knowledge_update/knowledge_update_4 | 是，补入匹配更高的句段，替换弱或重复尾位 | Msg_6606（#6） | Msg_9318（#11） | Msg_4229（#21） | — ／ — ／ — | 部分 ／ 部分 ／ 部分 | — | 移出 Msg_6606 是 freeze 与 rework 的早期选择。B 的 Msg_9318 只有进度和依赖。C 的 Msg_4229 确切谈 reporting logic 与 high-risk metrics，却仍是 “lock the reporting logic owner first”。真正后续要求暂停、指定临时 owner、重验指标由池外 Msg_4571 给出。 |
| 池外 | Finance/temporal/temporal_12 | 否，无通过动作、对象、时间或范围约束的候选 | — | — | — | — ／ — ／ — | 部分 ／ 部分 ／ 部分 | — | 上下文相同，沿用上轮 AI 对实际 Top 10 的证据判断。 |
| 池外 | Finance/temporal/temporal_22 | 否，无通过动作、对象、时间或范围约束的候选 | — | — | — | — ／ — ／ — | 部分 ／ 部分 ／ 部分 | — | 上下文相同，沿用上轮 AI 对实际 Top 10 的证据判断。 |
| 池外 | Finance/temporal/temporal_43 | 否，候选未明显超过原上下文 | — | — | — | — ／ — ／ — | 不足 ／ 不足 ／ 不足 | — | 上下文相同，沿用上轮 AI 对实际 Top 10 的证据判断。 |
| 池外 | Finance/temporal/temporal_45 | 是，补入匹配更高的句段，替换弱或重复尾位 | Msg_16908（#6） | Msg_5195（#11） | Msg_21549（#84） | — ／ — ／ — | 部分 ／ 部分 ／ 部分 | — | 移出 Msg_16908 是另一项目 UAT 的数据验证。B 的 Msg_5195 只给 “July 27 target”，没有映射三个 blocker 的完成日。C 的 Msg_21549 写 “freeze the suspect mapping path now” 以及支付接口 replay 的 7/21，日期碰巧相同，所问映射动作不存在。必要 Msg_1755 在池外。 |
| 池外 | Technology/knowledge_update/knowledge_update_27 | 是，补入匹配更高的句段，替换弱或重复尾位 | Msg_16313（#6） | Msg_16354（#11） | Msg_14563（#26） | — ／ — ／ — | 部分 ／ 部分 ／ 部分 | — | 移出 Msg_16313 是原阶段确认 release sequence 后再冻结。B 的 Msg_16354 内容重复。C 的 Msg_14563 把 SRE/CI/CD 的确认放在锁定 wording 前，但没有明确 “only lock the UX copy until the rollback point and dependency window are confirmed”。改动旧阶段干扰，未补足必要版本决策。 |
| 池外 | Technology/term_ambiguity/term_ambiguity_29 | 否，无通过动作、对象、时间或范围约束的候选 | — | — | — | — ／ — ／ — | 不足 ／ 不足 ／ 不足 | — | 上下文相同，沿用上轮 AI 对实际 Top 10 的证据判断。 |
| 控制 | Finance/knowledge_update/knowledge_update_10 | 否，无通过动作、对象、时间或范围约束的候选 | — | — | — | Msg_3764 ／ Msg_3764 ／ Msg_3764 | 充分 ／ 充分 ／ 充分 | — | 上下文相同，沿用上轮 AI 对实际 Top 10 的证据判断。 |
| 控制 | Finance/multi_hop/multi_hop_7 | 否，无通过动作、对象、时间或范围约束的候选 | — | — | — | Msg_11737 ／ Msg_11737 ／ Msg_11737 | 充分 ／ 充分 ／ 充分 | — | 上下文相同，沿用上轮 AI 对实际 Top 10 的证据判断。 |
| 控制 | Finance/temporal/temporal_20 | 否，候选未明显超过原上下文 | — | — | — | Msg_2150 ／ Msg_2150 ／ Msg_2150 | 充分 ／ 充分 ／ 充分 | — | 上下文相同，沿用上轮 AI 对实际 Top 10 的证据判断。 |
| 控制 | Finance/temporal/temporal_32 | 否，候选未明显超过原上下文 | — | — | — | Msg_22075 ／ Msg_22075 ／ Msg_22075 | 充分 ／ 充分 ／ 充分 | — | 上下文相同，沿用上轮 AI 对实际 Top 10 的证据判断。 |
| 控制 | Finance/user_implicit/user_implicit_1 | 否，无通过动作、对象、时间或范围约束的候选 | — | — | — | Msg_20416 ／ Msg_20416 ／ Msg_20416 | 充分 ／ 充分 ／ 充分 | — | 上下文相同，沿用上轮 AI 对实际 Top 10 的证据判断。 |
| 控制 | Finance/user_implicit/user_implicit_15 | 否，无通过动作、对象、时间或范围约束的候选 | — | — | — | Msg_29199, Msg_5769 ／ Msg_29199, Msg_5769 ／ Msg_29199, Msg_5769 | 充分 ／ 充分 ／ 充分 | — | 上下文相同，沿用上轮 AI 对实际 Top 10 的证据判断。 |
| 控制 | Technology/knowledge_update/knowledge_update_12 | 否，候选未明显超过原上下文 | — | — | — | Msg_3740 ／ Msg_3740 ／ Msg_3740 | 充分 ／ 充分 ／ 充分 | — | 上下文相同，沿用上轮 AI 对实际 Top 10 的证据判断。 |
| 控制 | Technology/knowledge_update/knowledge_update_3 | 否，无通过动作、对象、时间或范围约束的候选 | — | — | — | Msg_4055 ／ Msg_4055 ／ Msg_4055 | 充分 ／ 充分 ／ 充分 | — | 上下文相同，沿用上轮 AI 对实际 Top 10 的证据判断。 |
| 控制 | Technology/knowledge_update/knowledge_update_35 | 否，无通过动作、对象、时间或范围约束的候选 | — | — | — | Msg_3731 ／ Msg_3731 ／ Msg_3731 | 充分 ／ 充分 ／ 充分 | — | 上下文相同，沿用上轮 AI 对实际 Top 10 的证据判断。 |
| 控制 | Technology/multi_hop/multi_hop_36 | 否，候选未明显超过原上下文 | — | — | — | Msg_26353 ／ Msg_26353 ／ Msg_26353 | 充分 ／ 充分 ／ 充分 | — | 上下文相同，沿用上轮 AI 对实际 Top 10 的证据判断。 |
| 控制 | Technology/temporal/temporal_34 | 否，候选未明显超过原上下文 | — | — | — | Msg_7852, Msg_7860 ／ Msg_7852, Msg_7860 ／ Msg_7852, Msg_7860 | 充分 ／ 充分 ／ 充分 | — | 上下文相同，沿用上轮 AI 对实际 Top 10 的证据判断。 |
| 控制 | Technology/temporal/temporal_35 | 是，补入匹配更高的句段，替换弱或重复尾位 | Msg_4190（#9） | Msg_16638（#11） | Msg_20773（#35） | Msg_14759 ／ Msg_14759 ／ Msg_14759, Msg_20773 | 充分 ／ 充分 ／ 充分 | — | 三组均保留原第 1 名 Msg_14759 给出的带标签案例 7/10。移出 Msg_4190 是别项目的样例。B 的 Msg_16638 仍是另项目 7/31；C 的 Msg_20773 直接要求 “post three tagged pilot examples by Thursday” 即 7/10，新增已核实佐证，补位前已经足够回答。 |
| 控制 | Technology/temporal/temporal_5 | 否，无通过动作、对象、时间或范围约束的候选 | — | — | — | Msg_19383 ／ Msg_19383 ／ Msg_19383 | 充分 ／ 充分 ／ 充分 | — | 上下文相同，沿用上轮 AI 对实际 Top 10 的证据判断。 |
| 控制 | Technology/term_ambiguity/term_ambiguity_30 | 否，无通过动作、对象、时间或范围约束的候选 | — | — | — | Msg_1010 ／ Msg_1010 ／ Msg_1010 | 充分 ／ 充分 ／ 充分 | — | 上下文相同，沿用上轮 AI 对实际 Top 10 的证据判断。 |
