# AIAA4051 第十二题：多人、多群组对话记忆

我们用 GroupMemBench 的 Finance 和 Technology 两个领域，研究多人群聊问答中的两个问题：检索能否找到所问人物、群组和动作的证据，以及模型能否把「今天」「明天」「周五前」换算成正确日期。项目将 427 道题按领域与题型划为 128 道开发题和 299 道正式留出题。回答和裁判使用同一套本地量化 Qwen3-4B 配置。

## 项目做了什么

1. **复现基线。** 在相同的 128 道开发题上，固定 Top 10 消息预算，对比 BM25 和 E5。根据错题定位缺证据、混淆人物或阶段、误用旧指令和日期换算等问题。[开发集基线报告](reports/DEV128_BASELINES.md)
2. **比较证据选择方法。** 测试角色、群组、阶段软重排及消融，再测试条件式父回复和日期证据优先。父回复能补上下文，也可能挤掉直接证据，未持续提高准确率。[软重排与消融](reports/SOFT_RERANK_DEV128.md)
3. **验证程序日期标注。** 固定 E5 的十条消息和顺序，依据各条消息的时间戳，把相对日期换成绝对日期并附在原短语后。在 299 道留出题上对比两种检索各自有无标注，共四组。最终采用 **E5＋程序日期标注**。[四组正式评测](results/final_eval299_20261119_210500/report.md)
4. **复核判分并评估单条补位。** Codex 对正式主结果的 61 道自动分歧题和 8 道同判抽样题做证据复核，原自动分保留。另用开发集验证从 E5 第 11–100 名最多替换一条尾位消息的规则。补位会补回证据，也出现挤掉唯一顺序证据的退步，暂缓跨域。[判分可靠性](reports/defense_20261120/reliability/CONCLUSION.md) · [补位诊断](results/dev128_conditional_backfill_20261120_153145/decision.md)

| 对照 | 冻结的自动判分 |
| --- | --- |
| 开发集 128 题 | BM25 **41/128**，E5 **44/128** |
| 正式留出 299 题 | E5 原文 **84/299**，E5＋日期标注 **111/299**，差值 **+9.03 个百分点**，配对 95% 区间 **[+4.01, +14.05]** |
| 补位开发诊断 88 题 | A **34/88**，C **35/88**，配对 95% 区间 **[−3.41, +5.68]** 个百分点 |

## 课程材料

- [最终课程报告 PDF](reports/submission_20261120/COURSE_REPORT_FINAL.pdf) · [报告源稿](reports/submission_20261120/COURSE_REPORT_FINAL.md) · [Poster PDF](reports/submission_20261120/POSTER_FINAL.pdf)
- [离线答辩 HTML](reports/defense_20261120/demo/index.html) · [备用 PDF](reports/defense_20261120/demo/DEFENSE_BACKUP.pdf) · [三人讲解路线](reports/defense_20261120/DEFENSE_ROUTE.md)。在 GitHub 打开 HTML 文件后，选择 **Download raw file**，再双击下载的文件。
- [逐题对账与复现](reports/submission_20261120/RESULTS_AND_REPRODUCTION.md) · [AI 复核记录](reports/defense_20261120/reliability/AI_REVIEW_TABLE.md) · [提交前清单](reports/submission_20261120/HANDOFF_CHECKLIST.md)。题目说明与评分细则以课程平台为准。

仓库保留提交所需的冻结逐题结果、统计与证据。上游完整语料由固定版本脚本下载。模型权重、向量索引及可重建的运行缓存留在本机。

## 目录

```text
12_group_memory/
├── vendor/GroupMemBench/      官方 Git 仓库，保持原样，包含完整数据
├── vendor/provenance.json    官方 URL、固定 commit、许可信息
├── data/raw/                 指向官方数据的相对符号链接，不重复复制
├── data/manifest.json        数据数量、源文件 SHA-256
├── data/splits/              固定开发/评测问题 ID
├── data/processed/           后续处理结果
├── configs/baseline.json     模型、检索预算、QA 服务配置
├── src/group_memory/         数据、基线及soft_rerank.py软重排实现
├── scripts/                 安装、检查、下载、检索、问答入口
├── models/                  已固定版本的 E5-small-v2
├── stores/                  按领域保存的向量索引缓存
├── results/                 冻结逐题结果、判分和运行摘要
├── logs/                    索引与官方基线运行日志
├── reports/                 课程报告、海报、答辩和复核
├── docs/                    环境、模型和后续实验说明
└── tests/                   数据完整性与基线公平性检查
```

## 已固定的来源

- 官方仓库：<https://github.com/UCSB-NLP-Chang/GroupMemBench>
- 代码 commit：`461f00c3e8a1a4a3a2ed5814b729014502c4702f`。
- 官方代码未修改；本地适配层调用官方加载器、消息格式化函数和 BM25 分词器。
- E5-small-v2：<https://huggingface.co/intfloat/e5-small-v2>。
- 模型 revision：`ffb93f3bd4047442299a41ebb6fa998a38507c52`。
- 量化生成模型：`mlx-community/Qwen3-4B-4bit`，revision `4dcb3d101c2a062e5c1d4bb173588c54ea6c4d25`，4-bit/group-size 64；回答与 judge 共用同一进程。
- 代码 MIT、数据 CC BY 4.0，保留官方 README、LICENSE 与引用信息。

## 数据与划分

| 领域 | 消息数 | 问题数 | 本阶段用途 |
|---|---:|---:|---|
| Finance | 30,000 | 214 | 主实验 |
| Technology | 30,000 | 213 | 主实验 |
| Healthcare | 30,000 | 130 | 可选扩展 |
| Manufacturing | 30,000 | 158 | 可选扩展 |
| 合计 | 120,000 | 715 | 已全部下载 |

主实验的 427 个问题按领域和题型分层，以 seed=42 划分为 **128 个开发问题、299 个评测问题**。这是项目建议划分，不是官方 train/test 划分，也不是老师指定的固定比例。所有原始问题 ID 均保留；额外使用 `domain/question_type/id` 组合 ID 避免跨领域重名。

开发与评测共享预先给定的历史聊天语料，这是检索任务的设置；问题集合分离。开发阶段先调试检索和提示，最终用 299 题比较冻结的 E5 条件。单条补位只在开发集验证。

## 本机快速使用

```bash
source .venv/bin/activate
python scripts/check_environment.py
python -m unittest discover -s tests -v
```

若在新机器上重新配置，使用 Python 3.12（兼容范围为 3.10-3.13）：

```bash
bash scripts/fetch_upstream.sh
bash scripts/setup_environment.sh /path/to/python3.12
.venv/bin/python scripts/prepare_data.py
.venv/bin/python scripts/download_embedding.py
```

`requirements.txt` 是主依赖清单；`requirements.lock.txt` 记录当前已验证的客户端依赖版本。GPU 推理服务使用独立环境，见 `docs/MODELS_AND_ENVIRONMENT.md`。

## 运行检索基线

每个领域使用全部 30,000 条消息作为候选语料；`--limit` 只限制问题数，不截断聊天历史。默认 top-k=10，与官方脚本一致。

```bash
python scripts/run_retrieval.py --method bm25 --limit 10
python scripts/run_retrieval.py --method dense --limit 10
```

输出：

- `results/retrieval_bm25_dev/{Finance,Technology}.jsonl`
- `results/retrieval_dense_dev/{Finance,Technology}.jsonl`
- 各输出目录的 `summary.json`：语料规模、问题数量、索引时间、查询时间、设备与配置。

每条记录包含问题 ID、消息 ID、作者、群组、排名、分数及官方格式的检索消息。不含参考答案；离线分析用的题型字段不参与检索查询。

E5 使用 `query: ` / `passage: ` 前缀、attention-mask mean pooling、L2 归一化和余弦相似度，最长 512 tokens。消息较长时截断为此长度，并在配置和索引 manifest 中记录。首次编码后复用索引；源数据、模型 revision 或关键编码设置变更时重建。

本地 E5 是课程允许的嵌入模型替换，官方原始 dense 使用 `text-embedding-3-large`。应在报告中说明这一差别，不能将本地分数当作论文原设置复现。

只运行某个领域或整个开发集：

```bash
python scripts/run_retrieval.py --method bm25 --domains Finance --limit 10
python scripts/run_retrieval.py --method dense --limit 0
```

原始官方 BM25 的纯建索引入口也已验证，不需要付费 API：

```bash
python vendor/GroupMemBench/baselines/bm25/eval_benchmark.py \
  --conversation-json data/raw/conversations/Finance/synthetic_domain_channels_rolevariants_Finance.json \
  --questions-jsonl data/raw/questions/Finance/multi_hop.jsonl \
  --env-file /dev/null --ingest-only \
  --output-jsonl results/official_bm25_unused.jsonl
```

## 完整 QA 与判分阶段

配置使用量化 Qwen3-4B 回答／判分服务，默认地址 `http://127.0.0.1:8012/v1`，实际服务模型 ID 为 `mlx-community/Qwen3-4B-4bit`。详细环境与部署步骤见 `docs/MODELS_AND_ENVIRONMENT.md`。

```bash
python scripts/manage_mlx_server.py status
python scripts/manage_mlx_server.py start
# 不再使用时释放模型内存：
python scripts/manage_mlx_server.py stop
```

早期流程测试使用固定 10 题（Finance 和 Technology 各 5 题）。[流程测试汇总](reports/smoke10_summary.json)。以下命令在 `results/smoke10/` 生成这一轮的检索与 QA：

```bash
python scripts/run_retrieval.py --method bm25 --ids-file data/splits/smoke10_ids.json --limit 0 --output-dir results/smoke10/retrieval_bm25
python scripts/run_retrieval.py --method dense --ids-file data/splits/smoke10_ids.json --limit 0 --output-dir results/smoke10/retrieval_dense
python scripts/run_qa.py --retrieval-dir results/smoke10/retrieval_bm25 --output-dir results/smoke10/qa_bm25
python scripts/run_qa.py --retrieval-dir results/smoke10/retrieval_dense --output-dir results/smoke10/qa_dense
python scripts/summarize_smoke10.py
```

要同时测量重跑的客户端耗时和 RSS，可用 `.venv-mlx/bin/python scripts/measure_command.py --output <资源JSON路径> --log <日志路径> -- <上述运行命令>`；模型服务另在每次响应中返回 MLX 峰值及 RSS。当前测量已保存。

```bash
python scripts/run_qa.py --retrieval-dir results/retrieval_bm25_dev --check-only
python scripts/run_qa.py --retrieval-dir results/retrieval_bm25_dev
python scripts/run_qa.py --retrieval-dir results/retrieval_dense_dev
```

适配层保留官方回答/判分提示词、参考答案只供 judge 使用、官方答案提取与判分解析，补充组合 ID、调用成本和失败记录。Qwen3 请求显式设置 `enable_thinking=false`，生成温度保留官方的 0.2。每道问题、每个角色使用固定随机种子，两个检索条件共享种子安排。10 题流程验证、128 题开发集和 299 题正式评测均已完成。[开发基线汇总](results/dev128_20261116/analysis/baseline_summary.json) · [正式评测汇总](results/final_eval299_20261119_210500/report.md)。

LLM-as-a-judge 的判断需要人工抽查。更换本地 judge 后，应注明模型、版本与评测设置，不直接声称与官方 GPT-5 judge 的分数等价。

## 结构软重排与消融

`configs/soft_rerank_v1.json` 固定100候选→10条上下文，控制与消融使用同一候选池；不使用参考答案或合成过程标签重排。人物消融关闭说话者与职责评分，群组消融只关闭channel评分并保留phase，另有同时关闭group/phase的条件。

模型输入、顺序、版本、种子与预算全部相同时复用已观测输出。本轮198组新回答/判分对、396次新调用；实际增量QA墙钟和包含复用来源的累计请求耗时分别记录，不以缓存耗时给方法做速度排名。原BM25/E5沿用11月16日冻结记录。

在新目录复现实验（会生成新的本机推理调用，仅支持128道开发题）：

```bash
.venv/bin/python scripts/manage_mlx_server.py status
.venv/bin/python scripts/run_soft_suite.py --run-dir results/soft_rerank_reproduction_01
.venv/bin/python scripts/summarize_soft_results.py --run-dir results/soft_rerank_reproduction_01
.venv/bin/python scripts/export_soft_review.py --run-dir results/soft_rerank_reproduction_01
```

本轮汇总在 `results/soft_rerank_20261118/analysis/`：`summary.json`、`resource_accuracy_table.csv`、`paired_comparisons.csv`、`validation.json`。`review_cases.json`与`human_review_queue.csv`包含69个配对案例、42道不同问题；助手核查覆盖11例及完整方法相对融合控制的全部8个分歧，不能当作组员已完成人工复核。

## 从已保存结果复核分数

完成上游下载和 Python 依赖安装后，从仓库根目录运行。这个过程使用已经记录的答案、判分和配置，不调用模型。

```bash
.venv/bin/python reports/submission_20261120/verify_saved_results.py
```

[冻结配置、逐题文件和指标口径](reports/submission_20261120/RESULTS_AND_REPRODUCTION.md) · [判分可靠性与答辩复现](reports/defense_20261120/README.md)

## 后续实验约定

- 先复现两种基线，再根据开发集失败分析选择一个检索改动。
- 基线只索引消息内容，元数据在取回后按官方格式展示；改进需要让元数据参与选择或排序。
- 提问者不一定是答案来源消息的作者，不能无条件只检索提问者本人。
- `is_noise`、`is_decision_point`、`decision_label` 等合成过程标注不能被当作推理时的答案线索。
- 所有方法固定回答模型、嵌入模型、上下文预算和评测设置；额外调用计入成本。
- 使用开发集设计与调参，冻结后再运行评测集。后续方案见 `docs/EXPERIMENT_PLAN.md`。
