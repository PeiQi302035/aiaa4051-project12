#!/usr/bin/env python3
"""Verify paired pilot outputs and summarize both latency and separately scoped memory metrics."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from group_memory.common import ROOT, now, write_json


def main():
    frozen = json.loads((ROOT / "data/splits/smoke10_ids.json").read_text())
    report = {
        "generated_at": now(), "stage": "development_end_to_end_pilot",
        "question_count": 10, "domains": frozen["domains"], "question_types": frozen["question_types"],
        "model": json.loads((ROOT / "configs/local_mlx_server.json").read_text()),
        "model_load": json.loads((ROOT / "reports/mlx_server_load.json").read_text()),
        "methods": {},
        "memory_notes": [
            "MLX peak is the allocator's peak for each serialized request, including resident weights; it is not system-wide peak RAM.",
            "Process RSS is sampled separately; on Apple unified memory these metrics overlap and must not be added.",
            "Retrieval and QA wall time exclude one-time model download/load and reuse existing complete-domain embedding indexes.",
        ],
        "limitations": ["Ten development questions only; no final test evaluation or statistical ranking.",
                        "Same quantized model supplies answers and judging; retain automated verdicts and inspect borderline judgments.",
                        "A single local run, not a repeated throughput benchmark."],
    }
    all_ids = []
    for method in ["bm25", "dense"]:
        qa = json.loads((ROOT / f"results/smoke10/qa_{method}/summary.json").read_text())
        records = [json.loads(line) for path in sorted((ROOT / f"results/smoke10/qa_{method}").glob("*.jsonl")) for line in path.read_text().splitlines()]
        ids = {r["uid"] for r in records}
        assert ids == set(frozen["ids"]) and len(records) == qa["total"] == 10
        assert qa["api_failures"] == qa["judge_unclear"] == qa["agent_truncated"] == qa["judge_truncated"] == 0
        assert all(r["agent_answer"] and r["judge_answer"] for r in records)
        assert all(r[c]["server"].get("mlx_peak_allocated_bytes", 0) > 0 for r in records for c in ["agent_cost", "judge_cost"])
        all_ids.append(ids)
        retrieval_resources = json.loads((ROOT / f"reports/smoke10_{method}_retrieval_resources.json").read_text())
        qa_resources = json.loads((ROOT / f"reports/smoke10_{method}_qa_resources.json").read_text())
        assert retrieval_resources["return_code"] == qa_resources["return_code"] == 0
        report["methods"][method] = {
            "questions": 10, "judge_correct": qa["correct"], "judge_accuracy": qa["accuracy"],
            "api_calls": 20, "retrieval_wall_seconds": retrieval_resources["wall_seconds"],
            "qa_and_judge_wall_seconds": qa_resources["wall_seconds"],
            "end_to_end_wall_seconds": retrieval_resources["wall_seconds"] + qa_resources["wall_seconds"],
            "peak_mlx_allocated_bytes": qa["peak_server_mlx_allocated_bytes"],
            "sampled_peak_model_server_rss_bytes": qa["sampled_peak_server_rss_bytes"],
            "sampled_peak_retrieval_rss_bytes": retrieval_resources["sampled_peak_process_tree_rss_bytes"],
            "kernel_max_retrieval_rss_bytes": retrieval_resources["kernel_max_child_rss_bytes"],
            "sampled_peak_qa_client_rss_bytes": qa_resources["sampled_peak_process_tree_rss_bytes"],
            "input_tokens": qa["input_tokens"], "output_tokens": qa["output_tokens"],
            "categories": qa["categories"],
            "api_failures": qa["api_failures"], "truncated_outputs": qa["agent_truncated"] + qa["judge_truncated"],
            "min_observed_system_available_bytes": min(retrieval_resources["min_system_available_bytes"], qa_resources["min_system_available_bytes"]),
        }
    assert all_ids[0] == all_ids[1]
    write_json(ROOT / "reports/smoke10_summary.json", report)
    rows = []
    for name, s in report["methods"].items():
        rows.append(f"| {name} | {s['judge_correct']}/10 | {s['retrieval_wall_seconds']:.2f} | {s['qa_and_judge_wall_seconds']:.2f} | {s['end_to_end_wall_seconds']:.2f} | {s['peak_mlx_allocated_bytes']/1024**3:.3f} | {s['kernel_max_retrieval_rss_bytes']/1024**3:.3f} |")
    text = """# 本机量化 Qwen3-4B：10 题完整流程验证

本机 M5、16 GiB 统一内存，已部署 MLX 4-bit Qwen3-4B；回答和 judge 共用一个模型进程，逐次串行调用。两种方法使用相同的 10 个开发问题（两个领域各 5 题，覆盖六类题型），每种方法 10 次回答 + 10 次判分。全部请求成功，无截断、无无法解析的判分。

| 方法 | 自动 judge 判对 | 检索阶段秒 | QA+judge 阶段秒 | 合计秒 | 模型服务 MLX 峰值 GiB | 检索进程峰值 RSS GiB |
|---|---:|---:|---:|---:|---:|---:|
""" + "\n".join(rows) + """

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
"""
    (ROOT / "reports/LOCAL_MLX_SMOKE10.md").write_text(text)
    print(json.dumps(report["methods"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
