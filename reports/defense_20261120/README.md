# Project 12｜答辩与判分补充材料

- [离线演示](demo/index.html) · [备用 PDF](demo/DEFENSE_BACKUP.pdf) · [三人讲解路线](DEFENSE_ROUTE.md)
- [正式配对统计与审查结论](reliability/CONCLUSION.md) · [逐份 AI 审查](reliability/AI_REVIEW_TABLE.md) · [仅含匿名材料的 ZIP](reliability/BLIND_REVIEW_PACKET.zip) · [组员盲审说明](reliability/REVIEWER_HANDOFF.md)
- [299 题原自动分配对](reliability/pairs_299.jsonl) · [分层分母及锁定 UID](reliability/sample_lock.json) · [匿名阶段 AI 笔记](reliability/ai_blind_notes.tsv) · [逐份机器可读审查](reliability/ai_answer_review.jsonl) · [解匿名映射](reliability/unblind_key.jsonl)
- [课程报告与 poster 保留原交付](../submission_20261120/HANDOFF_CHECKLIST.md) · [检索补位的开发结果](../submission_20261120/RESULTS_AND_REPRODUCTION.md)

## 复算与检查

从项目根目录运行以下命令。所有脚本都读取冻结的本地存档。重新导出不会变更原始模型回答或裁判分。

```sh
.venv/bin/python reports/defense_20261120/prepare.py
.venv/bin/python reports/defense_20261120/finalize_review.py
.venv/bin/python reports/defense_20261120/build_demo.py
```

[验收脚本](verify_demo.cjs)用 Chrome 和 Playwright，把单个 HTML 复制到空目录，再用 `file://` 在离线浏览器上下文运行。开发机可在 node 的模块搜索路径中提供 Playwright，或用 `P12_PLAYWRIGHT` 指向已有安装。默认 Chrome 路径是 macOS 的 /Applications，可用 `P12_CHROME` 覆盖。正常打开 HTML 时无需安装这些工具。 [验收输出](demo_verification.json)

保存的 AI 笔记、样本及案例内容由 [匿名阶段哈希](reliability/blind_freeze_sha256.json) 校验。答辩数据来自两个已冻结的结果目录，页面的来源展开区标明 UID 和文件路径。
