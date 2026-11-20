# 匿名审查说明

两位审查者分别接收自己的 reviewer 目录与本说明。分开提交，再由第三位裁决。协调者保存解盲映射，不发给审查者。

1. 先读 01_evidence.jsonl，记录目标动作、日期类型（发帖／请求、截止、发生、生效或不适用）、适用版本、支持消息 ID 和充分性（sufficient / partial / missing / uncertain）。
2. 按两轮文件分别读匿名答案。在 labels.csv 记录动作、日期类型、日期值和拒答是否合理，给出 correct / incorrect / ambiguous 及依据。不适用填 n/a。prior_exposure 填 yes / no / unsure。
3. 完成独立证据判断后再打开 04_reference_after_review.jsonl，单列是否满足参考、参考是否存在冲突。
4. 两份标签都提交后，协调者按 response_id 合并，第三位裁决分歧，保留原始两份标签。解盲后核对裁判过严、过宽或同义分歧。

扩展门槛要求证据充分且可裁决的时间／更新题净修复至少 3 道，保护样本、拒答和非时间对照中经确认的新增错误合计至多 1 道（每个 UID 只计一次）。待审、未裁决和歧义需单列。
