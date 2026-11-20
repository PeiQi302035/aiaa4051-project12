#!/usr/bin/env python3
"""Render the completed run and audited limitations into the repository report."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from group_memory.common import ROOT


def main():
    run = ROOT / "results/dev128_20261116"
    a = run / "analysis"
    s = json.loads((a / "baseline_summary.json").read_text())
    audit = json.loads((a / "review_summary.json").read_text())
    judge = json.loads((a / "judge_audit20.json").read_text())
    assert all(r["review"] != "pending" for r in judge["records"])
    oracle = json.loads((run / "qa_oracle/summary.json").read_text())
    assert oracle["total"] == 10 and oracle["api_failures"] == 0
    probe = json.loads((a / "field_probe_summary.json").read_text())
    pool_probe = json.loads((a / "candidate_pool_probe.json").read_text())
    methods = s["methods"]
    lines = [
        "# 128 道开发题：两组基线、错误分析与优化决定", "",
        "本轮完整运行 Finance 65 题、Technology 63 题；每个领域仍检索全部 30,000 条消息。299 道最终评测题未运行。", "",
        "## 结果与运行条件", "",
        "回答和 judge 均为本机 MLX 4-bit Qwen3-4B；向量模型 E5-small-v2。使用官方提示词/解析器，top10、相同上下文/输出预算与按问题固定的种子。模型版本和完整设置已冻结在本次结果目录。", "",
        "这是课程允许的本地模型替换，不是官方 GPT-5 / text-embedding-3-large 模型配置下的论文分数。分数全部保留原始自动判分，不按审查意见改写。", "",
        "| 方法 | 自动判对 | 准确率 | 检索秒 | QA+judge 分钟 | MLX 峰值 GiB | 检索峰值 RSS GiB |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for method, r in methods.items():
        lines.append(f"| {method} | {r['correct']}/128 | {100*r['accuracy']:.2f}% | {r['retrieval_wall_seconds']:.2f} | {r['qa_judge_wall_seconds']/60:.2f} | {r['mlx_peak_bytes']/1024**3:.3f} | {r['retrieval_kernel_max_rss_bytes']/1024**3:.3f} |")
    lines += ["", "| 题型 | 题数 | BM25 判对 | E5 判对 |", "|---|---:|---:|---:|"]
    names = {"multi_hop": "多跳", "knowledge_update": "知识更新", "temporal": "时间推理", "user_implicit": "隐含用户指代", "term_ambiguity": "术语歧义", "abstention": "信息不足时拒答"}
    for key, name in names.items():
        b, n = methods["bm25"]["by_question_type"][key]
        d, _ = methods["dense"]["by_question_type"][key]
        lines.append(f"| {name} | {n} | {b}/{n} | {d}/{n} |")
    p = s["paired_outcomes"]
    lines += ["", f"逐题配对：两者都对 {p.get('both_correct',0)} 题；仅 BM25 对 {p.get('bm25_only',0)} 题；仅 E5 对 {p.get('dense_only',0)} 题；两者都错 {p.get('both_wrong',0)} 题。", ""]
    for method, r in methods.items():
        lines.append(f"- {method}：完成 {r['api_calls_completed']} 次回答/判分调用；接口失败 {r['api_failures']}、judge 无法解析 {r['judge_unclear']}、回答截断 {r['agent_truncated']}、judge 截断 {r['judge_truncated']}。")
    lines += [
        "", "耗时复用既有向量缓存，不包含首次下载/编码/模型加载；运行期间同时进行了离线证据分析，因此是本机单次观测，不能当严格吞吐排名。Apple 统一内存下 MLX 分配峰值和 RSS 有重叠，不能相加为总内存。", "",
        "## 全量错题分类与证据核查", "",
        f"全部 {audit['total_automatic_method_errors']} 个方法×错题结果均按可观察表现归类。另对 {audit['reviewed_unique_questions']} 道重点题、{audit['reviewed_method_errors']} 个方法×错题进行了助手证据核查，保留消息 ID、原文、排名和分类理由。", "",
        "两层分类必须区分：输出表现可全量统计；根因需要查原始证据。未核查的根因明确标为 unverified，没有用题型标签或关键词命中冒充根因。", "",
        "| 可观察表现 | BM25 | E5 |", "|---|---:|---:|",
    ]
    labels = {"apparent_false_abstention":"有参考答案但输出拒答", "date_answer_mismatch":"日期答案不匹配", "unanswerable_question_judged_wrong":"无答案题被判错（含误判可能）", "other_answer_mismatch":"职责、范围、条件等其他不匹配", "api_failure":"接口失败", "answer_truncated":"回答截断"}
    for key, name in labels.items():
        lines.append(f"| {name} | {s['surface_error_counts']['bm25'].get(key,0)} | {s['surface_error_counts']['dense'].get(key,0)} |")
    groups = {
        "核实支持消息未命中": ["retrieval_missing_support"],
        "疑似证据缺口（非穷尽检查）": ["retrieval_support_gap_candidate"],
        "更新/必要条件理解不完整": ["answer_update_resolution", "answer_incomplete"],
        "人物/职责/事件选择错误": ["answer_speaker_scope", "answer_role_attribution", "answer_scope_selection"],
        "相对日期换算错误": ["answer_relative_date_resolution"],
        "日期锚点有争议": ["date_anchor_ambiguity"],
        "过严判分或判分边界争议": ["judge_false_negative", "judge_borderline"],
        "参考答案/确认状态范围争议": ["reference_scope_ambiguity", "reference_or_confirmation_ambiguity"],
        "无答案仍给具体值": ["unsupported_answer_on_unanswerable"],
        "预算截断": ["answer_budget_truncation"],
    }
    lines += ["", "下面仅统计96个已核查的方法×错题，含明确问题与中等置信度候选；样本为目的性选择，不能外推总体根因比例。", "", "| 核查分类 | BM25 | E5 |", "|---|---:|---:|"]
    for label, keys in groups.items():
        values = [sum(audit["by_method"][m]["primary_counts_within_reviewed_sample"].get(k,0) for k in keys) for m in ["bm25", "dense"]]
        lines.append(f"| {label} | {values[0]} | {values[1]} |")
    lines += [
        "", "核查样本中的主要机制：", "",
        "1. **具体关系证据未命中。** 同阶段的进展、验收和收尾讨论占据结果，真正说明谁审批/谁拥有例外权限的消息未取回。例如 Finance term_ambiguity_5 的 Msg_14751 明确 Finance Ops owns approvals and exception release。",
        "2. **更新证据取回后仍混用旧规则。** Finance knowledge_update_4/30、Technology knowledge_update_7/26 等包含明确变更，但回答继续沿用旧门槛或遗漏必要条件。",
        "3. **人物/职责/事件范围选择错误。** Technology term_ambiguity_10 已取回 Ops 与 SafetyCompliance 的责任说明，却答 Engineering；Finance temporal_34 已取回正确 Data Analyst 消息，却选其他讨论日期。",
        "4. **相对时间、确认状态和拒答边界。** Finance temporal_15 的消息日期为周一 July14、截止为 Friday July18，BM25 给了 July14；若存在多个 today/Thursday 锚点，则单列争议，不强行判成简单换算错误。",
        "5. **judge 和参考答案边界问题。** 正确四团队名单、明确未给 confirmed owners 的拒答、以及含正确审批职责的回答均出现过严判分；这些记录单列，不算作已证实的检索失败。", "",
        "核查为目的性样本，不是随机全体根因标注；其中的比例不能外推到所有错题。支持消息列表也不是穷尽的官方证据标签，缺少某个已核实 ID 不足以证明所有等价证据均缺失。助手审查尚需组员复核。", "",
        "## 诊断实验", "",
        f"**参考证据诊断（oracle）：** 固定挑选 10 道 BM25 失败题，使用人工式核实的 1–2 条支持消息，回答模型、提示词、种子与输出预算不变；自动判对 {oracle['correct']}/10。这是用参考答案辅助定位证据后的诊断，且减少了干扰消息，不是可部署的方法，也不是公平的主实验提升。", "",
        f"**检索小探针：** 在 {probe['reviewed_support_question_count']} 道具有核实支持消息的重点题上，至少命中一条支持消息的题数为：" + "；".join(f"{k}={v}" for k,v in probe["any_verified_support_hits"].items()) + "。", "",
        "探针仅改变检索，不新增 QA；样本经目的性选择，且支持集非穷尽，所以不能把这些数字称为全开发集 Recall@10。词义规则来自开发题检查，后续须单独消融及最终集验证。", "",
        "**候选池上限诊断：** 同一36题中，固定100条内容候选池至少包含一条核实支持消息的有 " + str(pool_probe["content_pool_any_support_hits"]) + " 题；改为40条BM25、40条E5、20条结构来源并去重补足100条后为 " + str(pool_probe["structural_pool_any_support_hits"]) + " 题。纯重排不能恢复池外证据；首轮保留内容池做清晰控制，候选扩展另做对照。", "",
        "judge 抽查使用固定 seed42，每方法抽 5 个判对、5 个判错，共20个。助手核查与原判分一致16条，发现明显过宽判对1条，另有3条边界争议；逐条意见见 judge_audit20.json。这是分层抽查，不能直接当总体误判率。目的性案例核查另外发现多条过严判错。", "",
        "参考证据诊断中的 Technology multi_hop_13 也出现明确误判：回答已写 first duplicate delivery, then reordered replay，judge仍要求逐字匹配。原oracle自动分6/10保留；详细意见见 oracle_audit.json。日期、当前方案选择和间接责任推断仍困难；精选支持也不是官方穷尽支持集。", "",
        "## 具体优化决定", "",
        "优先尝试**角色/群组/阶段感知的软重排**：在固定的 BM25+E5 候选池中，区分提问目标是说话者还是被讨论的责任人，让人物、群组与阶段信息参与选择；把角色别名与具体职责关系对齐。", "",
        "核心检索不新增 LLM 调用。候选池最多 100 条、最终仍为 10 条，保持现有模型及上下文预算。保留跨人、跨阶段证据，不按提问者或最新时间硬过滤。不能仅靠给 phase 加分就宣称方法有效。", "",
        "组合检索、格式/别名规范化、结构重排分别设置控制组；再移除 speaker 和 group/phase 特征做消融。日期换算、拒答和当前规则提示词修复另做回答侧对照，避免将其收益归给检索。完整算法、参数与实验矩阵见 docs/EXPERIMENT_PLAN.md。", "",
        "## 文件与复现", "",
        "- results/dev128_20261116/run_manifest.json：原始运行与冻结配置。",
        "- analysis/baseline_summary.json、paired_comparison.csv：完整配对指标和回答。",
        "- analysis/error_ledger.csv：全部错题的表现类别、核查状态与理由。",
        "- analysis/reviewed_casebook.md、reviewed_cases.json：已核查消息原文及方法间对比。",
        "- analysis/judge_audit20.json：固定分层判分抽查。",
        "- oracle_retrieval/、qa_oracle/：带明确诊断标记的参考证据实验。",
        "- analysis/field_probe*.json*：仅检索探针、输入快照和规则版本哈希。", "",
        "复核汇总：先运行 scripts/summarize_dev128.py，再运行 scripts/finalize_dev128_analysis.py 和 scripts/write_dev128_report.py。新增一次原始全量运行请给 scripts/run_dev128.py 传入全新 --run-dir，脚本拒绝覆盖已有目录。", "",
    ]
    path = ROOT / "reports/DEV128_BASELINES.md"
    path.write_text("\n".join(lines))
    print(path)


if __name__ == "__main__":
    main()
