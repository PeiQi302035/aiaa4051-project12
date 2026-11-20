# AIAA4051 第十二题：多人、多群组对话记忆

复现 GroupMemBench 的 BM25 与 E5 检索，检验群聊回答中的相对日期换算和证据选择。

| 实验 | 冻结的自动判分 |
| --- | --- |
| 开发集检索基线 | BM25 41/128，E5 44/128 |
| 299 题正式对照 | E5 原文 84/299，E5＋程序日期标注 111/299（+9.03 个百分点） |
| 条件式单条补位 | 88 道未参与补位开发的题上，原方案 34/88，补位 35/88。保留为开发诊断。 |

此仓库收录项目代码、配置、数据划分和复现入口。上游代码与数据由固定版本脚本下载。模型、索引、逐题结果、课程交付文件和已嵌入证据的演示在本地实验工作区保存。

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
├── results/                 逐题检索结果和运行摘要
├── logs/                    索引与官方基线运行日志
├── reports/                 环境检查与当前状态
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

本机已有量化 Qwen3-4B 回答/判分服务，地址 `http://127.0.0.1:8012/v1`，实际服务模型 ID 为 `mlx-community/Qwen3-4B-4bit`。详细环境与部署步骤见 `docs/MODELS_AND_ENVIRONMENT.md`。

```bash
python scripts/manage_mlx_server.py status
python scripts/manage_mlx_server.py start
# 不再使用时释放模型内存：
python scripts/manage_mlx_server.py stop
```

本次固定 10 题（Finance/Technology 各 5 题）的结果在 `results/smoke10/`，汇总见 `reports/smoke10_summary.json`。其他检索目录保留初次各 10 题、合计 20 题的结果，不要混同两个问题子集。重跑本次检索与 QA：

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

适配层保留官方回答/判分提示词、参考答案只供 judge 使用、官方答案提取与判分解析，补充组合 ID、调用成本和失败记录。Qwen3 请求显式设置 `enable_thinking=false`，生成温度保留官方的 0.2。每道问题、每个角色使用固定随机种子，两个检索条件共享种子安排。10题流程验证与128题完整开发集评测均已完成；完整开发集的冻结设置、资源与逐题输出在 `results/dev128_20261116/`，最终评测集尚未运行。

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

## 后续实验约定

- 先复现两种基线，再根据开发集失败分析选择一个检索改动。
- 基线只索引消息内容，元数据在取回后按官方格式展示；改进需要让元数据参与选择或排序。
- 提问者不一定是答案来源消息的作者，不能无条件只检索提问者本人。
- `is_noise`、`is_decision_point`、`decision_label` 等合成过程标注不能被当作推理时的答案线索。
- 所有方法固定回答模型、嵌入模型、上下文预算和评测设置；额外调用计入成本。
- 使用开发集设计与调参，冻结后再运行评测集。后续方案见 `docs/EXPERIMENT_PLAN.md`。
