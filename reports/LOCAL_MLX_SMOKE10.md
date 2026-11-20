# 本机量化 Qwen3-4B：10 题完整流程验证

本机 M5、16 GiB 统一内存，已部署 MLX 4-bit Qwen3-4B；回答和 judge 共用一个模型进程，逐次串行调用。两种方法使用相同的 10 个开发问题（两个领域各 5 题，覆盖六类题型），每种方法 10 次回答 + 10 次判分。全部请求成功，无截断、无无法解析的判分。

| 方法 | 自动 judge 判对 | 检索阶段秒 | QA+judge 阶段秒 | 合计秒 | 模型服务 MLX 峰值 GiB | 检索进程峰值 RSS GiB |
|---|---:|---:|---:|---:|---:|---:|
| bm25 | 5/10 | 2.21 | 88.11 | 90.32 | 2.817 | 0.866 |
| dense | 3/10 | 4.67 | 88.70 | 93.37 | 2.826 | 1.238 |

合计耗时包括检索阶段和 QA/判分客户端运行，复用既有完整领域索引，不含一次性下载、服务加载或此前的首次向量建库。各领域仍检索完整 30,000 条消息。原始秒数与字节数、token 数、逐请求内存都已保存。

**内存口径：** MLX 分配峰值包括模型权重和生成过程的 MLX 缓冲；RSS 是操作系统进程驻留内存。Apple 统一内存下两者存在重叠和计量差异，不相加为总内存。RSS 另提供 50ms 采样值及检索子进程的内核最大 RSS。系统剩余内存受其他应用影响，不归因于本项目。

**分数口径：** 这是同一量化模型作为 judge 的自动判分，用于验证流程。10 题结果不足以判断哪种检索更优，且 judge 可能对答案完整性有偏差。保留自动分数，并在 `smoke10_manual_audit.csv` 标记抽查与需复核案例，不按人工判断改写原始分数。

## 重现与服务

- 固定问题：`data/splits/smoke10_ids.json`
- 量化模型与 revision：`configs/local_mlx_server.json`、`models/quantized_model_manifest.json`
- 服务加载记录：`reports/mlx_server_load.json`
- 服务状态：`.venv/bin/python scripts/manage_mlx_server.py status`
- 启动/停止：上述命令将 `status` 换成 `start` / `stop`
- 逐题回答、判分、耗时、内存：`results/smoke10/qa_bm25/` 与 `qa_dense/`
- 分阶段资源记录：`reports/smoke10_*_resources.json`
- 后续按此汇总：`.venv/bin/python scripts/summarize_smoke10.py`

服务仅绑定 `127.0.0.1:8012`，不公开到网络。每个请求重建 KV 缓存并使用按问题和角色固定的随机种子；同一问题在两个检索条件下使用相同种子。非思考模式，回答预算 512 tokens，judge 预算 256 tokens，温度沿用官方 0.2。
