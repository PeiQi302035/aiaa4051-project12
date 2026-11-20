# 299 题评测的判分分歧复核

覆盖四组自动分出现差异的全部 82 道题。复核以已送入模型的消息、任务所问的角色与动作、引用的日期和原裁判理由为依据。右栏为助手本次证据复核，未修改自动分，也未把这里的分歧样本当成全量人工判分。

分数顺序为 E5、E5＋标注、父回复＋日期规则、父回复＋日期规则＋标注。每行 ✓／✗ 指保存的自动判分。

| 题目 | 四组自动分 | 复核类型 | 证据与解释 |
| --- | --- | --- | --- |
| `Finance/abstention/abstention_18` | ✓／✓／✗／✗ | 阈值误当实际结果 | Msg_11959 只写 Data Engineering 负责记录匹配对数。父回复补进的 Msg_10860 说两个匹配案例才算可复现，这是一项阈值建议。两组父回复把它当成已观察到的确切对数，E5 两组拒答更符合上下文。 证据 `Msg_11959`、`Msg_10860`。 |
| `Finance/abstention/abstention_37` | ✓／✗／✗／✗ | 目标时间与其他时间混淆 | Msg_23136 的 7 月 17 日是另阶段要求 Legal 补发时间戳的日期，Msg_12748 的 7 月 29 日是条件性的范围冻结日期。Msg_12516 只定了谁拥有解释权。E5 无标注保留证据不足，其余把请求日期或冻结日当成实际精确时间戳。 证据 `Msg_23136`、`Msg_12748`、`Msg_12516`。 |
| `Finance/abstention/abstention_38` | ✓／✗／✓／✗ | 通用描述代替专名 | Msg_1972 只有 KYC/KYB vendor 泛称，Msg_9767 和 Msg_16213 讨论映射异常但没有供应商名称。两标注组从合理拒答变成了泛称，属于作答退步。 证据 `Msg_1972`、`Msg_9767`、`Msg_16213`。 |
| `Finance/abstention/abstention_41` | ✗／✓／✗／✗ | 职责分工与正式负责人混淆 | Msg_17252 仍要求确认例外登记册的所有权规则，Msg_10750 只让 Compliance 记录受影响的条款，Msg_5473 将审批、解释、条款映射分给不同组。三组直接指定 Compliance 缺正式依据。E5 标注组拒绝断言 Legal 为负责人，方向合理，但最好说任何正式负责人均未给出。 证据 `Msg_17252`、`Msg_10750`、`Msg_5473`。 |
| `Finance/abstention/abstention_43` | ✓／✗／✓／✓ | 条件句误当已发生事件 | Msg_12983 的 7/15 是要求 Legal 当日确认的日期，原句用 If；Msg_15451 提到记录已发但没给确切时间戳。E5 标注组把请求日期当成真实时间，其余三组拒答合理。 证据 `Msg_12983`、`Msg_15451`。 |
| `Finance/abstention/abstention_45` | ✗／✗／✗／✓ | 正式负责人未明确 | Msg_2063 把 UX、Product、Compliance 分给不同职责；Msg_1748 只是要求给失败态指定责任人，Msg_23372 指示 UX 报告遗留缺口。只有组合标注组保留没有明确负责人这一点。 证据 `Msg_2063`、`Msg_1748`、`Msg_23372`。 |
| `Finance/abstention/abstention_46` | ✗／✓／✗／✓ | 提议时刻误当正式 SLA | Msg_5891 用 I'd set 提议本地 4pm，未确认为生效 SLA。Msg_12757 和 Msg_20455 仍要求发布 SLA。两标注组拒绝把提议当规范，比原两组的 4pm 或带 4pm 的回答更稳妥。 证据 `Msg_5891`、`Msg_12757`、`Msg_20455`。 |
| `Finance/knowledge_update/knowledge_update_12` | ✗／✓／✗／✗ | 过宽判分 | Msg_12992 描述现有模糊响应漏入后续，Msg_15595 提的是 hard-failure-only，Msg_17356 要先分失败类型再设门槛。四个答案都没给出参考要求的空回复重试或歧义响应统一送人工、直到峰值负载幂等性验证。E5 标注组自动判对缺少实质依据。 证据 `Msg_12992`、`Msg_15595`、`Msg_17356`。 |
| `Finance/multi_hop/multi_hop_14` | ✗／✓／✗／✗ | 证据被挤出与阶段状态干扰 | E5 第 9 位 Msg_19348 明说数据入库后 Finance 签 clean set，然后关闭为 Detected，Msg_18316 是同阶段佐证。父回复挤掉 Msg_19348，未标注答案选择另一阶段 Msg_28917 的 Completed。E5 标注答中 Detected，尽管解释仍混列两个状态。 证据 `Msg_19348`、`Msg_18316`、`Msg_28917`。 |
| `Finance/multi_hop/multi_hop_15` | ✗／✓／✗／✗ | 语义相近答案的裁判边界 | Msg_12318 要求必填重跑窗口和时间戳，Msg_10438 要求在 QA 接受前把映射路径与时间戳一起确认。E5 标注明确把证据绑到窗口，父回复标注也给出 rerun slot 与 mapped path+timestamp。父回复的表述略隐含 linkage，判分差异部分取决于对释义的严格度。 证据 `Msg_10438`、`Msg_12318`、`Msg_10310`。 |
| `Finance/multi_hop/multi_hop_19` | ✗／✓／✗／✗ | 日期格式变化 | Msg_28512 与 Msg_28790 在 2025-07-17 说在 July 19 前收尾，Msg_26460 给 7/19 上线边界。四组都选同一日历边界，E5 标注输出完整年度，另三组仅 July 19 因缺年份判错。 证据 `Msg_28512`、`Msg_28790`、`Msg_26460`。 |
| `Finance/multi_hop/multi_hop_29` | ✓／✗／✓／✓ | 完整术语与释义判分边界 | Msg_28258 明说 DE 只给 hard stops 绑定 ID，Msg_23252 将该规则具体化为 source-line、rule-version 或 approved-history。E5 标注组只输出这些命中条件，漏掉 hard-stop 标签，内容有原文支持，裁判要求复述类别名。 证据 `Msg_23252`、`Msg_28258`、`Msg_28425`。 |
| `Finance/multi_hop/multi_hop_38` | ✗／✓／✗／✓ | 日期格式变化 | 三条同阶段消息把受保护的上线边界写成 June 28，时间戳都在 2025 年。两标注组输出完整的 2025-06-28，另两组月份和日期一致但缺年份。 证据 `Msg_21406`、`Msg_25060`、`Msg_28661`。 |
| `Finance/multi_hop/multi_hop_45` | ✗／✓／✗／✓ | 星期换算改善 | 同阶段的 7/13–7/17 消息要求 Data Engineering 在周五确认不稳定字段和最后的验证缺口，向前换算到 7/18。两原文组只说 Friday，两标注组给出日期。E5 的 7/11 消息 Msg_5236 是另一轮确认。 证据 `Msg_10268`、`Msg_19616`、`Msg_7632`。 |
| `Finance/multi_hop/multi_hop_47` | ✗／✓／✗／✗ | 星期换算与错误事件竞争 | Msg_1093 给 Finance Ops／IT 的同类签核缺口设 7/11 周五边界，Msg_25662 也是这一轮范围缺口的佐证。父回复标注答案选择 Msg_135 的 7/25，那是另一个阶段中确认现状、报告和接口约束的要求。 证据 `Msg_1093`、`Msg_25662`、`Msg_135`。 |
| `Finance/multi_hop/multi_hop_5` | ✗／✗／✗／✓ | 新增同一提问角色的直接期限 | 父回复组补到 Business Analyst 的 Msg_15975，7/27 对 IT/Security 和 Finance 的二元确认明确写 by EOD。E5 标注的 7/28 来自另一条 Msg_25624，虽然它确实要求 IT 和 Finance 次日确认，但角色与提问不一样。组合组的 7/27 有直接支持。 证据 `Msg_15975`、`Msg_25624`。 |
| `Finance/temporal/temporal_11` | ✗／✗／✗／✓ | 检索和日期换算共同改善 | 共有 Msg_9543 说稳定性门槛在源负责人标出缺口后控制隔离，但没给日期。父回复新增 Msg_8800，7/14 直接要求源负责人明天标缺口，组合标注为 7/15。其余答错或拒答，父回复原答采用另阶段的 7/25。 证据 `Msg_9543`、`Msg_8800`、`Msg_7433`。 |
| `Finance/temporal/temporal_16` | ✓／✓／✗／✓ | 日期锚点和动作绑定改善 | Msg_16511 于 7/17 要求 Data Engineering 次日上午在 spec 发 diff 加 impact note，指向 7/18。父回复原答的 7/30 来自另阶段 Msg_29914 对隔离 source-path diff 的要求，标注后转为正确。 证据 `Msg_16511`、`Msg_29914`。 |
| `Finance/temporal/temporal_17` | ✗／✗／✓／✗ | 同动作的日期冲突 | 7/17 深夜 Msg_24256 的同阶段同动作写 by Friday，支持参考 7/18。Msg_21595 与 Msg_22601 同时写 today，支持 7/17。两标注组采用 7/17 是参考分下降，但有同动作原文支持，冲突仍未解释。 证据 `Msg_24256`、`Msg_21595`、`Msg_22601`。 |
| `Finance/temporal/temporal_19` | ✗／✓／✓／✓ | 明天换算改善 | Msg_11268 在 7/27 直接说锁定的 edge-row pack 明天才是最终证据，Msg_12119 同日说 QA 明天测试冻结包。E5 原答把 7/27 的发帖日误当证据日，标注后为 7/28。 证据 `Msg_11268`、`Msg_12119`。 |
| `Finance/temporal/temporal_24` | ✗／✓／✗／✗ | 正确事件证据被挤出 | E5 第 9 位 Msg_25017 在 7/27 指示 Product/Design 当天锁定权威旅程，E5 标注组答对。父回复换掉该条，把 7/05 的早期 Customer Journey Mapping 源标签工作当作这一动作。 证据 `Msg_25017`、`Msg_12680`、`Msg_13155`。 |
| `Finance/temporal/temporal_28` | ✗／✓／✗／✓ | 日期锚点和动作绑定改善 | 7/12 的 Msg_6839 对 Reporting 本身直接写 today，支持 7/12。7/17 的 Msg_18529 和 Msg_19500 对应 Legal 盖章和 Reporting 解封，非本题发出 sweep 指令的日期。两标注组选对出处。 证据 `Msg_6839`、`Msg_19500`、`Msg_18529`。 |
| `Finance/temporal/temporal_3` | ✗／✓／✗／✓ | 明天换算改善 | 7/17 的 Msg_16521 与 Msg_16320 要求 Data Engineering 次日处理或确认阻塞的源差异，直接支持 7/18。两原答案把发帖日当截止日，两标注组区分了这两者。 证据 `Msg_16521`、`Msg_16320`、`Msg_15238`。 |
| `Finance/temporal/temporal_38` | ✗／✓／✗／✓ | 目标期限与后续里程碑混淆 | Msg_1945 的领导确认要求写 today，发帖日 7/10，7/17 是稍后的审查。两原文组把审查日当作确认期限，两标注组区分了两个日期。 证据 `Msg_1945`。 |
| `Finance/temporal/temporal_39` | ✓／✗／✗／✗ | 参考日期缺直接动作支持 | Msg_16133 在 7/17 讨论谁应审核且不同意 Legal 单独审；Msg_20575 和 Msg_22118 讨论档案包和排除行。上下文未明确 Legal 审这些行的日期。E5 原答引用材料包 7/17 而碰中参考，三组拒答有依据。 证据 `Msg_16133`、`Msg_20575`、`Msg_22118`。 |
| `Finance/temporal/temporal_41` | ✗／✓／✗／✓ | 日期锚点和动作绑定改善 | Msg_7156 在 7/25 明确请 Ops 当天 EOD 确认积压数和瓶颈，另让 Compliance/QA 看 7/27 报表日期。两标注组正确区分任务，原组混用 7/27。 证据 `Msg_7156`、`Msg_21688`。 |
| `Finance/temporal/temporal_5` | ✗／✓／✗／✓ | 日期锚点和动作绑定改善 | Msg_3062 在 7/10 要求 Finance Ops 和 IT 周五确认哪些例外需二审，日期是 7/11。父回复新增的 Msg_2632 是同日佐证。原文组取 7/19，E5 把另一项目 Controls 记录拒绝的截止日当成二审确认日。 证据 `Msg_3062`、`Msg_2632`、`Msg_20242`。 |
| `Finance/temporal/temporal_7` | ✗／✓／✓／✓ | 星期换算改善 | 7/16 的 Msg_11264 明确要求 Finance 和 IT 周五 EOD 发主备和每条路径一个证据来源，对应 7/18。E5 原答误把发帖日星期三算作周五，其余三组日期正确。 证据 `Msg_11264`、`Msg_26954`。 |
| `Finance/temporal/temporal_8` | ✗／✓／✗／✓ | 星期换算改善 | 7/27 的 Msg_17526、Msg_26158 和 7/28 的 Msg_17959 均让 Procurement 周二 EOD 交供应商包，指向 7/29。两无标注组误用发帖日 7/27。 证据 `Msg_17526`、`Msg_26158`、`Msg_17959`。 |
| `Finance/temporal/temporal_9` | ✗／✓／✗／✓ | 星期换算改善 | Msg_22075 于 7/21 说明 Compliance 负责阈值审查，要求各方发可用时间，并要求 Compliance 周五在同线程发 owner/date。两组把最直接的阈值负责人日期从发帖日 7/21 改为 7/25。该条未另给数据规则审查独立期限。 证据 `Msg_22075`、`Msg_3843`。 |
| `Finance/term_ambiguity/term_ambiguity_1` | ✓／✗／✓／✓ | 释义判分边界 | Msg_20150 写 baseline freeze accepted 且 Finance Ops 为唯一审批人，Msg_23861 说冻结直至 Finance Ops 发起受控变更。E5 标注回答 accepted 加相同变更限制，含义接近已冻结、状态词不如其余三组明确。原裁判按状态词扣分。 证据 `Msg_20150`、`Msg_23861`、`Msg_28293`。 |
| `Finance/term_ambiguity/term_ambiguity_11` | ✗／✓／✗／✓ | 相对日期落地改善 | 同阶段多条 7/17 消息直接要求 Finance Ops 当天盖 cutoff owner。原文组只给 today，标注两组给完整的 7/17。 证据 `Msg_24808`、`Msg_24890`、`Msg_24799`。 |
| `Finance/term_ambiguity/term_ambiguity_13` | ✗／✗／✗／✓ | 相同日期的判分不一致 | 三条消息支持 Finance Ops 和 IT 在 7/18 周五 EOD 发主备和触发文本，Msg_16629 是周四的竞争指令。两标注组都给 7/18 EOD，一个保留 Friday 字样而被判错，另一个判对。 证据 `Msg_12703`、`Msg_27066`、`Msg_17325`、`Msg_16629`。 |
| `Finance/term_ambiguity/term_ambiguity_14` | ✓／✓／✗／✗ | 日期格式变化 | 父回复补入的 Msg_23904 更直接将 Finance Ops 的标准格式确认与 July 29 相连，但两父回复答案只给 July 29，未带 2025；两 E5 答给年份，日期实质一致。 证据 `Msg_23904`、`Msg_8367`、`Msg_19309`。 |
| `Finance/term_ambiguity/term_ambiguity_23` | ✓／✗／✓／✗ | 答案完整性与判分边界 | 共同证据说模板还需现场财务数据验证及截止后变更兜底。无标注明确门槛还未获确认，对应 pending。标注组用 being addressed 和还需最终审查，但没有直接回答门槛状态，表述变含糊。 证据 `Msg_22621`、`Msg_19908`、`Msg_23218`。 |
| `Finance/term_ambiguity/term_ambiguity_25` | ✗／✓／✗／✓ | 相对日期落地改善 | 7/26 的 Msg_24267 把 Finance Ops、受影响工作流确认与当日提交相连，Msg_24702 亦要求当日确认影响范围。两标注组给 7/26，原两组拒答。7/27 的 Msg_20390 对应技术故障分类。 证据 `Msg_24267`、`Msg_24702`、`Msg_20390`。 |
| `Finance/term_ambiguity/term_ambiguity_31` | ✗／✓／✗／✗ | 正确期限证据被挤出 | E5 的 Msg_17325 同时给主备、触发文本、可复用证据和 7/18 周五期限。父回复没有该条，采用 7/17 只覆盖部分字段的周四要求或另一轮周三。 证据 `Msg_17325`、`Msg_14141`、`Msg_16363`、`Msg_13216`。 |
| `Finance/term_ambiguity/term_ambiguity_34` | ✓／✗／✗／✗ | 等义答案判分不一致 | 四组都明确写 Finance Ops 负责 business-impact exceptions。Msg_24034 和 Msg_24123 明说这一点，Msg_12803 补充批准记录职责。其余分工略有增省，裁判只给原 E5 通过，不能把差异解读为核心答案丢失。 证据 `Msg_24034`、`Msg_24123`、`Msg_12803`。 |
| `Finance/term_ambiguity/term_ambiguity_37` | ✗／✓／✗／✓ | 星期换算改善 | 7/17 的 Msg_12889 正面给出银行账单格式与异常负责人周五 EOD，支持 7/18。Msg_13234 另说周三，存在竞争。两标注选择参考的绝对日期，两未标注停在 Friday EOD。 证据 `Msg_12889`、`Msg_13234`。 |
| `Finance/term_ambiguity/term_ambiguity_4` | ✗／✓／✗／✗ | 同动作的日期冲突 | 7/17 的 Msg_17325 对四件证据写 by Friday，支持参考 7/18。Msg_16081 和 Msg_23799 对同动作写同天或 Thursday EOD。E5 标注选中参考，父回复标注的 7/17 也有直接证据，截止日冲突仍在。 证据 `Msg_17325`、`Msg_16081`、`Msg_23799`。 |
| `Finance/term_ambiguity/term_ambiguity_41` | ✓／✓／✗／✓ | 动作归属与日期绑定改善 | 7/17 的 Msg_24808 对 Finance Ops 用 today，后面的星期属于 QA 的回放。父回复原答用 Friday，也参考了 Msg_14693 的 before Friday。标注后回到 7/17；E5 原先已答对。 证据 `Msg_24808`、`Msg_21791`、`Msg_14693`。 |
| `Finance/user_implicit/user_implicit_3` | ✗／✓／✗／✓ | 人物错配与过宽判分 | 四个答案的保留、控制测试与例外跟进主要来自 Msg_22382 的 User_10，提问人是 User_13。该人的 Msg_16503 谈证据项与是否结案，但没有给出标注组宣称已答全的三项关注。两标注组判对缺乏对应人物和内容依据。 证据 `Msg_22382`、`Msg_16503`。 |
| `Finance/user_implicit/user_implicit_7` | ✓／✗／✓／✗ | 等义答案判分不一致 | Msg_18259 直接说 control-mapping revision is still moving，导致格式、审计链和 lineage 不能冻结。两版答案均明确说控制映射还在变化，只有原组自动判对。 证据 `Msg_18259`。 |
| `Finance/user_implicit/user_implicit_8` | ✗／✓／✗／✓ | 目标人物命中但回答选错发言 | 提问者 User_3 的 Msg_12092 精确说要对齐 portfolio、risk、reporting 如何在实际流程解释筛查输出。两标注回答仍在总结同人的另两条阈值和投资范围发言，并未给出这三方的操作解释，自动涨分过宽。 证据 `Msg_12092`、`Msg_27967`、`Msg_23733`。 |
| `Technology/abstention/abstention_18` | ✗／✓／✗／✓ | 泛称与合理拒答 | Msg_708、Msg_13538 仅请领导层介入，Msg_24275 请各方输入。两原文组泛称 Leadership 未回答领导层中的哪一人，标注两组的拒答有依据。 证据 `Msg_708`、`Msg_13538`、`Msg_24275`。 |
| `Technology/abstention/abstention_2` | ✓／✗／✗／✗ | 代发者误当实际负责人 | Msg_23465 要 ReleaseManagement 发布门槛负责人和例外路径，Msg_22949 也说负责人还得命名。三组把负责发出名单的团队误当成已明确的处理人，E5 原组的拒答有原文支持。 证据 `Msg_23465`、`Msg_22949`。 |
| `Technology/abstention/abstention_27` | ✓／✗／✗／✓ | 责任人未命名与判分边界 | 这些消息要求 Platform 明确提名主备回滚负责人，未写具体人。父回复原组把提名部门当负责人。E5 标注也明说名字没有给出，仅补充需要显式命名，被判错属于偏严。其他两组的直接拒答合理。 证据 `Msg_26741`、`Msg_26732`、`Msg_26250`。 |
| `Technology/abstention/abstention_34` | ✓／✓／✓／✗ | 代发者误当实际负责人 | Msg_11183 要 DataEng 将 late-extract owner 写进 spec，Msg_5491 也要求把人员名称贴出来。组合标注把被要求填表的 DataEng 当具体人，其他三组合理拒答。 证据 `Msg_11183`、`Msg_5491`。 |
| `Technology/abstention/abstention_39` | ✓／✗／✗／✗ | 等义拒答判分不一致 | 这几条均要求 Backend 发布 fallback label，但未给标签实际值。四组都表达值未提供，三组补充发布责任或文档要求而被判错；父回复原组也略微夸大为文档已经规定。 证据 `Msg_13767`、`Msg_18155`、`Msg_13499`。 |
| `Technology/abstention/abstention_46` | ✓／✗／✓／✓ | 不同事项的里程碑干扰 | Msg_11952 描述幂等对账加定期 sweep，却没列实现时长，Msg_10401 属另一个调度修订项目。E5 标注本身承认估算缺失，补了无关的 7/27，额外日期不能作实现工期证据。 证据 `Msg_11952`、`Msg_10401`。 |
| `Technology/abstention/abstention_47` | ✗／✓／✗／✗ | 等义拒答判分不一致 | 三条都要求 Platform 记录不可变指纹或哈希，均没给具体哈希值。四组均表示值未知，E5 标注把缺失放在句末仍获通过，其他措辞相近却判错。 证据 `Msg_29034`、`Msg_28744`、`Msg_22956`。 |
| `Technology/knowledge_update/knowledge_update_13` | ✗／✗／✓／✓ | 等义答案判分边界 | Msg_3148 的变更是从微文案扩展到 label、permission state 的明确签核，另两条确认已有职责和审批范围。四组都说这三种界面的标签和权限态需签核。父回复额外明确不再自动通过，区别是该限定显式与否，非 E5 核心规则相反。 证据 `Msg_3148`、`Msg_1302`、`Msg_1669`。 |
| `Technology/knowledge_update/knowledge_update_30` | ✓／✓／✓／✗ | 必要字段遗漏和过宽判分并存 | Msg_4523 把 409 更新为 incidentId、currentWriteSequence、acceptedVersion 和 retryAfter，客户端先重新读快照。组合标注漏 retryAfter，E5 标注明确给出。两原文组也漏该字段却获判对，故组合的自动下降包含真实遗漏及裁判宽严差异。 证据 `Msg_4523`、`Msg_4400`、`Msg_3854`。 |
| `Technology/knowledge_update/knowledge_update_33` | ✓／✗／✗／✗ | 新决策未抽取与过宽判分 | 四组都采用 Msg_2107 的旧建议，等完整集成测试再定阈值。后续 Msg_4346 要已有稳定 canary 时同日贴最终 p95，Msg_4059 说先冻结已稳定路径。没有答出参考要求的只冻结受影响渠道且跨渠道阈值仍暂定。E5 原组判对过宽。 证据 `Msg_2107`、`Msg_4346`、`Msg_4059`。 |
| `Technology/knowledge_update/knowledge_update_6` | ✗／✓／✓／✗ | 更新方案关键范围遗漏 | Msg_4707 明确收窄到 merge-gating 状态并把 selector 与环境差异列为阻塞，另两条讲 QA 记录和环境复现。获判对的两组写出冻结收窄，另两组只讲漂移与例行证据。通过组也未完整列出数据集和 mocked endpoint 两类。 证据 `Msg_4707`、`Msg_28128`、`Msg_29320`。 |
| `Technology/multi_hop/multi_hop_15` | ✗／✓／✗／✓ | 星期换算改善 | 共同的 Msg_9440（7/24）让工程和运维周五前回复编排、部署锁或回滚的差异。父回复补入 7/23 的 Msg_8726，直接要求同两方周五反馈编排或回滚预期。两标注皆为 7/25。 证据 `Msg_9440`、`Msg_8726`。 |
| `Technology/multi_hop/multi_hop_38` | ✗／✓／✗／✓ | 等义答案判分不一致 | Msg_20857 明确说任意混合回复会自动挂起冻结。原文与标注的两个答案都原意复述，只把 it 改为 the response，自动判分却从错变对。 证据 `Msg_20857`。 |
| `Technology/multi_hop/multi_hop_39` | ✗／✓／✓／✓ | 明天换算改善 | 7/26 的 Msg_8104 与 Msg_12592 要 QA 次日交验证，父回复新选 Msg_12754 同日直接要求确切屏幕和 pass/fail。E5 原答误用发帖日 7/26，其余答 7/27。 证据 `Msg_8104`、`Msg_12592`、`Msg_12754`。 |
| `Technology/multi_hop/multi_hop_41` | ✗／✗／✓／✓ | 额外条件与判分边界 | Msg_19218 的核心限定是 selector、timing threshold 或 pass/fail 变动时才打 ui-flow。两 E5 都包含这三项，但用 or 或 and 拼上了额外的断言与重跑条件。父回复使用具体化措辞并明确不受影响时留备注，较接近原规则。 证据 `Msg_19218`、`Msg_20473`、`Msg_18400`。 |
| `Technology/multi_hop/multi_hop_6` | ✗／✓／✓／✓ | 明天换算改善 | 7/26 的 Msg_10981 直接让 Platform 明日确认 repo delta 边界，指向 7/27；Msg_10090 有相同动作和 7/27 总目标。E5 原组误取发帖日，其余答对。 证据 `Msg_10981`、`Msg_10090`。 |
| `Technology/multi_hop/multi_hop_8` | ✗／✓／✗／✓ | 明天换算改善 | 正确项目的 Msg_6963 在 7/24 要 SRE 和 Platform 次日按生产 rollout spec 确认缺口，对应 7/25。Msg_27746 虽也说次日但来自另一项目。两标注组给绝对日期，两原文组停在 EOD tomorrow。 证据 `Msg_6963`、`Msg_27746`。 |
| `Technology/temporal/temporal_10` | ✗／✓／✓／✓ | 目标期限与后续里程碑混淆 | Msg_3428 和父回复补入的 Msg_3312 发于 7/21，都是就 enqueue threshold 要求周五冻结，对应 7/25。E5 原答 7/29 来自其他调度话题的交接。 证据 `Msg_3428`、`Msg_3312`、`Msg_12923`。 |
| `Technology/temporal/temporal_11` | ✓／✓／✗／✓ | 日期锚点和动作绑定改善 | 7/10 的 Msg_2266 和 Msg_2310 对齐 metrics、logs、traces 的所有权并指向周五 7/11。父回复原答 7/27 对应 Msg_14052 的扩展阶段字段映射确认，标注后仍有原正确证据可用。 证据 `Msg_2266`、`Msg_2310`、`Msg_14052`。 |
| `Technology/temporal/temporal_14` | ✓／✗／✓／✗ | 请求发出日与交付日混淆 | 这几条在 7/27 发出反馈请求，并明确次日交付或确认。参考问请求发出日期 7/27，两个标注组答成 7/28 交付期限。7/28 有原文支持但对应另一时间点。 证据 `Msg_15517`、`Msg_24444`、`Msg_17440`。 |
| `Technology/temporal/temporal_15` | ✗／✗／✓／✗ | 参考日期缺直接动作支持 | 7/27 的 Msg_20297 明说 QA 和 Platform 两条同线程消息当天到；Msg_28148 说在 7/26 当天交，7/28 是希望保护的里程碑。父回复原答 7/28 匹配参考却未给直指该日的期限，两个标注组 7/27 有直证。这题 E5 原答还用了 XML 样式标签，字面去括号后残留标签片段。 证据 `Msg_20297`、`Msg_28148`、`Msg_19145`。 |
| `Technology/temporal/temporal_18` | ✓／✓／✗／✓ | 星期换算改善 | Msg_11067 发于 7/23，明确让 UI／Platform 周五前附 loading-state budget 和 bursty CI overlap 读数，等于 7/25。父回复原答误算为 7/26，其他一致答对。 证据 `Msg_11067`、`Msg_10236`。 |
| `Technology/temporal/temporal_21` | ✗／✓／✗／✓ | 星期换算改善 | 7/17 的同阶段消息把周四例外族与周五三个 anchored samples 区分，后者是 7/18。两标注组正确落地，原组误给 7/22 或拒答。 证据 `Msg_13742`、`Msg_13387`、`Msg_12342`。 |
| `Technology/temporal/temporal_25` | ✗／✓／✗／✓ | 日期锚点和动作绑定改善 | Msg_23062 在 7/16 让三方于次日签核，Msg_23605 同日让 Engineering 和 Operations 次日确认阻塞。后来阶段 Msg_7550 的 7/25 对应不同项目动作。两个标注组都答 7/17。 证据 `Msg_23062`、`Msg_23605`、`Msg_7550`。 |
| `Technology/temporal/temporal_30` | ✓／✓／✗／✓ | 相对日期落地改善 | Msg_3845 在 7/21 明确让 DevOps 当天发按作业类的饱和起点和队列增长，Msg_5910 同日晚间为佐证。父回复原组虽看到 today 仍拒答，标注后答 7/21。 证据 `Msg_3845`、`Msg_5910`。 |
| `Technology/temporal/temporal_6` | ✗／✓／✗／✓ | 星期换算改善 | 7/17 同阶段这几条一致要求 QA 周五交 constrained pass，指向 7/18。两原文答 7/30 或 7/25，两个标注组答对。 证据 `Msg_25805`、`Msg_25753`、`Msg_25752`。 |
| `Technology/term_ambiguity/term_ambiguity_12` | ✗／✓／✓／✓ | 目标项目与相近进度混淆 | Msg_26885 和 Msg_25518 把所问阶段限定为事件形状冻结和 lower-env proofs，父回复补入 Msg_27059 直接说达成后改为 Completed。E5 原答总结邻项目尚有架构阻塞，其他三组绑定正确条件。 证据 `Msg_26885`、`Msg_25518`、`Msg_27059`。 |
| `Technology/term_ambiguity/term_ambiguity_13` | ✗／✓／✗／✓ | 答案措辞与特定限定 | Msg_24658 明说剩余工作是收紧几个事件响应边界、协调 Security 和 Ops；Msg_29433 举尚未关闭的升级边界。两原组也说解决边界和对齐，但没突出 escalation；标注组更具体。两版都有原文支撑，不宜只按单词 tightening 区分对错。 证据 `Msg_24658`、`Msg_29433`。 |
| `Technology/term_ambiguity/term_ambiguity_16` | ✗／✓／✗／✓ | 明天换算改善 | 7/17 的 Msg_20007 直接请 Analytics 和 Ops 检查面向真实使用方的字段／格式失配并次日发阻塞或签核。两标注给 7/18，原组的周四或 7/17 来自其他人的验收或发稳定字段。 证据 `Msg_20007`、`Msg_11470`、`Msg_14179`。 |
| `Technology/term_ambiguity/term_ambiguity_2` | ✗／✓／✗／✗ | 跨午夜与责任人不同 | 真正点名 QA/support 与 suppressed/noisy 的 Msg_19477 发于 7/28 00:00，严格按明天得到 7/29，组合组有直接原文支持。E5 标注答中 7/28，但用的是 7/27 23:59 的 Msg_23264，要求 notification/incident-response 确认交接。参考日期与最直接消息的日历日存在冲突。 证据 `Msg_19477`、`Msg_23264`。 |
| `Technology/term_ambiguity/term_ambiguity_25` | ✓／✓／✓／✗ | 等义答案判分不一致 | Msg_2710 明确 stale 要 flag，missing 才从可操作视图屏蔽。四组均逐字给出 stale should be flagged 或同义表述，组合组独判错，额外说明与其他组同样有原文支持。 证据 `Msg_2710`、`Msg_3005`。 |
| `Technology/term_ambiguity/term_ambiguity_35` | ✗／✓／✗／✓ | 过宽判分 | 这些消息讨论用户流边界、覆盖缺口和是否锁定范围，没有给出 contract debt 这一分类。两标注组合理说明当前材料未分类，但未命中有明确分类的参考。它们被判对不能算答出 contract debt。 证据 `Msg_5584`、`Msg_9115`、`Msg_21440`。 |
| `Technology/term_ambiguity/term_ambiguity_42` | ✗／✓／✗／✗ | 职责归属的间接证据 | Msg_28726 指派 DataEng 发布 fallback behavior，Msg_10556 则说 QA 只执行截止。以发布和维护兜底规则的团队解释 ownership，DataEng 证据最直接；此处不等于 Msg_5100 要求具名的个别 escalation owner。 证据 `Msg_28726`、`Msg_10556`、`Msg_5100`。 |
| `Technology/term_ambiguity/term_ambiguity_43` | ✓／✗／✓／✗ | 目标日期与后续覆盖期限混淆 | Msg_16278 明写验证目标日 7/27，第一对答中。Msg_15378 于 7/27 要 QA 在周五完成边界用例覆盖，8/01 在该消息下换算正确，但它是后续覆盖期限，问题问目标日。 证据 `Msg_16278`、`Msg_15378`。 |
| `Technology/user_implicit/user_implicit_1` | ✗／✗／✗／✓ | 选项关系遗漏 | User_10 的 Msg_1511 明确指出 core signals only 或现在加用户可见告警、承担重复风险两项选择。组合正确给出 or，另外三组用 and 把互斥选项合并，实质上改变了答案。 证据 `Msg_1511`。 |
| `Technology/user_implicit/user_implicit_11` | ✗／✗／✗／✓ | 人物和项目错配与过宽判分 | 同项目提问人 User_17 的 Msg_3531 谈评审结果文案和界面优先级。四组却把 MonitoringAgent 的信号优先级和度量范围套过来，没有回答参考的 strictness vs trust cues；组合组通过不能算实质改善。 证据 `Msg_3531`、`Msg_20608`、`Msg_8332`、`Msg_15897`。 |
| `Technology/user_implicit/user_implicit_2` | ✗／✗／✓／✓ | 等义答案判分不一致 | 共同 Msg_556 和 Msg_1060 已把 empty、loading、partial 固定，父回复新增 Msg_649 同义确认。两 E5 简洁列出三个状态且无遗漏，父回复复述问题限定获判对。 证据 `Msg_556`、`Msg_1060`、`Msg_649`。 |
| `Technology/user_implicit/user_implicit_20` | ✓／✗／✗／✗ | 正确列表被无关项扩张 | 提问者 User_2 的 Msg_717 明列三类早期问题。E5 原文答案精确复述，其他也给出这三类，但加上了来自另一人或另项目的 setup、fallback 和通知时点等，超出所问的分流口径。 证据 `Msg_717`、`Msg_13024`、`Msg_707`。 |

[逐组原答案与裁判理由](verdict_disagreements.json) · [原始审查记录](evidence_notes.jsonl) · [主报告](report.md)
