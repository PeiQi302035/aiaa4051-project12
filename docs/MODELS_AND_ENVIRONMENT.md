# 环境和模型检查

## 已安装并可验证的检索环境

本项目使用独立 `.venv`，Python 3.12.14。当前主机为 macOS、arm64、16 GiB 统一内存，PyTorch 检测到 MPS，未检测到 CUDA。

| 部件 | 当前配置 | 需求 |
|---|---|---|
| BM25 | rank-bm25 + NumPy + 官方分词器 | CPU 即可，无模型权重 |
| 本地向量检索 | PyTorch 2.9.0、Transformers 4.57.1、E5-small-v2 | CPU/MPS/CUDA 均可选择 |
| 向量模型 | E5-small-v2，33.4M 参数，384 维 | 权重已下载到 `models/e5-small-v2` |
| 回答模型 | MLX 4-bit Qwen3-4B | 权重已下载，服务已完成真实请求验证 |
| judge | 与回答模型共用同一进程，固定设置 | 10 题两种方法的判分已完成，已抽查并标记边界案例 |

环境诊断用 `scripts/check_environment.py`；正式耗时和内存见 [存档](../results/final_eval299_20261119_210500/report.md)。不需要安装 Faiss 或 sentence-transformers：当前语料规模使用 NumPy 精确余弦搜索，E5 直接通过 Transformers 编码。

现有 Hugging Face 缓存中的 Qwen3-8B 只有配置与分词器，没有模型权重。当前实际使用单独下载的 Qwen3-4B MLX 4-bit 权重，没有调用商业 API。

## 已验证的本机量化部署

- 主机：Apple M5，16 GiB 统一内存，macOS 26.5。
- 模型：`mlx-community/Qwen3-4B-4bit`，revision `4dcb3d101c2a062e5c1d4bb173588c54ea6c4d25`，4-bit/group-size 64。
- 独立服务环境：`.venv-mlx`；已验证 MLX 0.32.4、mlx-lm 0.32.2、Transformers 5.23.0。固定依赖在 `requirements.mlx.lock.txt`，未替换检索 `.venv` 的 PyTorch 或 Transformers。
- 服务：`scripts/serve_mlx.py` 以 MLX 为推理核心，提供本机 OpenAI-compatible 模型列表与文本聊天接口；每请求串行执行、重建 KV 缓存，并记录资源指标。只绑定 `127.0.0.1:8012`。
- 已对相同 10 个开发问题完成两个基线，共 40 次回答/判分调用。正式对照的耗时、内存和自动判分见 [复现指南](REPRODUCTION.md)。

在另一台 Apple Silicon Mac 重建服务：

```bash
.venv/bin/python -m venv .venv-mlx
.venv-mlx/bin/python -m pip install -r requirements.mlx.lock.txt
.venv/bin/python scripts/download_quantized.py
.venv/bin/python scripts/manage_mlx_server.py start
.venv/bin/python scripts/manage_mlx_server.py status
```

模型权重约 2.26 GB；本次真实请求的 MLX 分配峰值约 2.82 GiB。RSS 与 MLX 分配口径不同且不相加，内存阈值仅作用于该 MLX 进程，未修改系统 wired-memory 或安全设置。

## 建议的完整实验环境

本机适合数据准备、开发及当前检索验证。正式 QA 可在 Linux NVIDIA GPU 服务器部署一个课程允许的 4B-8B 指令模型，再通过 OpenAI-compatible 接口连接。对于本项目预设的 4B 模型，24 GB 显存可作为规划起点；实际显存和吞吐量需要用真实上下文做 pilot 确认，这不是保证值。

本机量化生成与 judge 已通过小规模实测；Linux GPU 服务器部署尚未实测，可供后续完整实验选择。切换为原始 Qwen3-4B 服务时，需将客户端模型 ID 改为服务器实际暴露的 ID，并作为不同模型设置单独记录，不与量化结果混用。

不要向当前检索 `.venv` 直接安装 vLLM，以免它替换已验证的 PyTorch 依赖。在 GPU 服务器另建推理环境，例如：

```bash
python3.12 -m venv .venv-server
.venv-server/bin/python -m pip install vllm
.venv-server/bin/vllm serve Qwen/Qwen3-4B \
  --host 127.0.0.1 --port 8012 \
  --dtype auto --max-model-len 8192 \
  --gpu-memory-utilization 0.85
```

该命令是在合适 GPU 服务器上的部署示例，未在本机执行。安装时按照服务器 CUDA/驱动和 vLLM 官方安装说明匹配版本，完成 pilot 后记录模型 revision、vLLM 版本和服务参数。适配层每次请求显式关闭 Qwen3 thinking，避免短输出预算被思考内容耗尽。

若服务器在远端，可将其端口转发到本机：

```bash
ssh -L 8012:127.0.0.1:8012 <username>@<gpu-host>
```

在 `configs/baseline.json` 中将 `qa.base_url`、`agent_model`、`judge_model` 设置为实际服务地址和模型 ID。默认地址只访问本机 `127.0.0.1:8012`，检查脚本会对 localhost 绕过系统代理。检查时本机 8000 端口已被其他 HTTP 服务占用，因此本项目预留 8012 端口；本次没有启动新的服务。

```bash
python scripts/check_environment.py
python scripts/run_qa.py --retrieval-dir results/dev128_20261116/retrieval_dense --check-only
```

服务器若设置了认证，显式导出 `PROJECT12_LOCAL_API_KEY`。项目不自动读取 `.env`，不依赖商业 API key。

## 与原仓库的区别

- 官方 BM25 算法、tokenizer、数据加载与消息展示格式保持不变。
- 官方 dense 默认调用 `text-embedding-3-large`；本项目使用课程允许的本地 E5，保留内容检索 + 精确余弦排名结构。
- 本地 QA 适配层保留官方提示词和判分解析，使用本地端点并记录成本与失败；已完成 10 题、两种检索的真实生成与判分验证。
- 检索阶段本身不输出 Accuracy、F1 或 Recall；本次 QA 阶段保存自动 judge accuracy。原始问题文件没有统一的支持消息 ID 字段，自动计算证据召回率需先明确证据标注来源。

## 官方参考

- GroupMemBench：<https://github.com/UCSB-NLP-Chang/GroupMemBench>
- E5 模型与前缀、池化方法：<https://huggingface.co/intfloat/e5-small-v2>
- Qwen3-4B 与非思考模式：<https://huggingface.co/Qwen/Qwen3-4B>
- vLLM 安装：<https://docs.vllm.ai/en/latest/getting_started/installation/>
- PyTorch MPS：<https://docs.pytorch.org/docs/2.9/notes/mps.html>
