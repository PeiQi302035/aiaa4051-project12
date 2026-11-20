#!/usr/bin/env python3
"""Write the completed soft-reranking experiment report without hiding replay cost."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from group_memory.common import ROOT


NAMES={"bm25":"BM25历史基线","dense":"E5历史基线","fusion":"内容融合＋文本去重控制","full":"完整软重排",
       "no_person":"关闭人物/职责评分","no_group":"关闭群组评分（保留阶段）","no_scope":"关闭群组＋阶段评分"}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--run-dir",type=Path,default=ROOT/"results/soft_rerank_20261118")
    args=p.parse_args();run=args.run_dir;a=run/"analysis";s=json.loads((a/"summary.json").read_text());ms=s["methods"]
    lines=["# 角色、群组、阶段软重排：128题与消融实验", "",
       "本轮仅使用固定的128道开发题（Finance 65、Technology 63），每个领域仍检索完整30,000条消息。299道最终评测题未运行。", "",
       "## 方法与公平性", "",
       "先取BM25与E5各50条，去重后交替补足100条内容候选。候选内使用归一化倒数排名融合分数，加群组0.10、阶段0.25、说话者0.15、职责关系0.15；使用0.10的文本相似性惩罚避免重复片段。最终仍给10条不同消息。", "",
       "所有新增条件使用相同候选池、相同文本去重算子、Qwen3-4B 4-bit、E5-small-v2、官方提示词/解析器、512回答/256判分token、非思考模式、温度0.2；以base seed=42按题和回答/judge角色派生固定种子。权重在QA开始前冻结，本轮没有根据中途分数调参。检索不新增LLM调用。", "",
       "人物特征区分说话者和正文中的责任人；根据my/I、显式User ID或角色请求识别目标说话者，问责任归属时不直接把作者当责任人。角色别名仅在职责特征内部匹配，不改写BM25/E5原搜索查询。群组、阶段只软加分，保留跨人、跨阶段候选。", "",
       "**消融关闭新增排序分量，不删除原始聊天文字或QA输入里的官方元数据。** no_person关闭说话者与职责关系两项；no_group只关闭channel评分而保留phase；no_scope同时关闭channel/phase。各条件仍计算完整特征再关闭权重，属于功能消融，不是裁剪计算后的性能优化。", "",
       "BM25/E5结果复用2026-11-16冻结记录，已核对数据、模型、原基线代码、配置和种子。新条件的模型输入完全相同时复用同一观测输出，键包含提示词、消息顺序、模型revision、预算、种子及judge参考答案；排序分数和方法名不进入模型输入。", "",
       "## 自动判分结果", "", "| 方法 | 判对/128 | 准确率 |", "|---|---:|---:|" ]
    for m in NAMES:
        row=ms[m];lines.append(f"| {NAMES[m]} | {row['correct']}/128 | {100*row['accuracy']:.2f}% |")
    lines += ["", "| 题型 | BM25 | E5 | 融合控制 | 完整 | 去人物 | 去群组 | 去群组＋阶段 |", "|---|---:|---:|---:|---:|---:|---:|---:|"]
    types={"multi_hop":"多跳","knowledge_update":"知识更新","temporal":"时间","user_implicit":"隐含用户","term_ambiguity":"术语歧义","abstention":"拒答"}
    for key,label in types.items():
        cells=[f"{ms[m]['by_type'][key][0]}/{ms[m]['by_type'][key][1]}" for m in NAMES]
        lines.append("| "+" | ".join([label]+cells)+" |")
    lines += ["", "## 配对改善与消融", "", "| 对照 | 完整多对 | 完整退步 | 准确率差（百分点） | 输入顺序/内容改变题数 |", "|---|---:|---:|---:|---:|"]
    for m,row in s["full_vs"].items():
        lines.append(f"| {NAMES[m]} | {row.get('full_only',0)} | {row.get('other_only',0)} | {row['accuracy_difference_points']:+.2f} | {row['ordered_contexts_changed']} |")
    fusion=s['full_vs']['fusion'];dense=s['full_vs']['dense'];person=s['full_vs']['no_person']
    net=ms['full']['correct']-ms['fusion']['correct']
    outcome="有净增益" if net>0 else "总分持平" if net==0 else "出现净退步"
    lines += ["", f"**本次结论：** 完整方法相对E5差{ms['full']['correct']-ms['dense']['correct']:+d}题（{dense['accuracy_difference_points']:+.2f}个百分点）；相对内容融合控制{outcome}，改善{fusion.get('full_only',0)}题、退步{fusion.get('other_only',0)}题，净差{net:+d}题。这反映当前配置在开发集上的结果，不是最终评测结论。",
              "",f"人物块相对关闭人物评分，改善{person.get('full_only',0)}题、退步{person.get('other_only',0)}题。必须结合案例解释正负作用，不能只因使用了角色信息就预设有效。"]
    phase=s['phase_without_group']
    lines += ["",f"阶段的补充条件对照：在群组评分关闭、人物评分保留时，no_group相对no_scope改善{phase.get('with_phase_only',0)}题、退步{phase.get('without_phase_only',0)}题，净差{phase['accuracy_difference_points']:+.2f}个百分点；有{phase['ordered_contexts_changed']}题输入改变。这是该背景下的阶段贡献，不是完整的特征交互实验。"]
    triggers=s['feature_trigger_questions_in_candidate_pool']
    lines += ["",f"在100候选内至少一次触发的题数：群组{triggers['group']}、阶段{triggers['phase']}、说话者{triggers['speaker']}、职责关系{triggers['relation']}（可重叠）。"]
    lines += ["", "完整相对内容融合控制的差异用于观察结构评分的额外作用；相对BM25/E5的差异还包含候选融合与文本去重。人物块同时含身份和职责/别名匹配，不能将其差异全解释为纯speaker-ID收益。", "",
       "群组线索触发范围较小，且阶段通常与群组相关。no_group保留阶段和原消息元数据，因此不等于移除所有群组信息；小样本下分数不变不能证明群组信息没有价值。no_scope考察联合范围评分，不能冒充完全独立的phase-only消融。", "",
       "## 耗时与内存", "",
       "| 方法 | 检索墙钟秒 | 检索峰RSS GiB | 累计请求分钟* | 本次QA墙钟分钟 | 复用题数 | MLX峰GiB* |", "|---|---:|---:|---:|---:|---:|---:|"]
    for m in NAMES:
        row=ms[m];actual=f"{row['qa_wall_seconds_observed']/60:.2f}" if m not in ["bm25","dense"] else "历史记录"
        reused=str(row["reused_pairs"]) if m not in ["bm25","dense"] else "—"
        lines.append(f"| {NAMES[m]} | {row['retrieval_wall_seconds']:.2f} | {row['retrieval_kernel_peak_rss_bytes']/1024**3:.3f} | {row['qa_request_seconds_equivalent_observed']/60:.2f} | {actual} | {reused} | {row['logical_peak_mlx_bytes_including_replay_sources']/1024**3:.3f} |")
    lines += ["", "*累计请求耗时与MLX峰包含复用来源的原始观测，用来描述完整逻辑工作量；不是每组重新跑满128题的独立无缓存测速。实际本次QA墙钟只计新增工作和重放开销，不能用来给不同方法做速度排名。完整原始秒数、字节数、实际执行峰值、缓存来源与token均保留在JSON/逐题记录中。", "",
       f"本轮新增 {s['new_unique_pair_evaluations']} 组不同的回答/判分输入，共 {s['new_chat_api_calls']} 次新chat调用；五个条件覆盖640组题×方法结果。同输入重放避免额外采样噪声，同时节省重复调用。基线的512次调用属于历史运行，不计入本轮新增。", "",
       "检索阶段每条件独立测量；向量索引复用完整语料缓存，不含首次下载/建库。历史基线与本轮跨日、非隔离机器测速，只能描述本机观测成本。Apple统一内存下MLX分配峰值和RSS重叠，不能相加。", "",
       "## 运行质量与局限", ""]
    for m in NAMES:
        row=ms[m];lines.append(f"- {NAMES[m]}：接口失败{row['api_failures']}；回答截断{row['agent_truncated']}；judge截断{row['judge_truncated']}。")
    lines += ["", f"各条件的截断数统计逻辑记录，可能重放同一次截断输出；本轮实际新增回答截断为{s['new_unique_answer_truncations']}次。不能将各条件截断相加当作不同的新失败请求。保留固定token预算和原始分数，不为个别方法单独加长回答。", "",
       "同一量化Qwen3-4B既回答又判分，上一轮已确认存在过严及过宽判断。所有表保留原自动分，不将其当独立人工真值。这里只是单次、固定种子的开发集比较，不能据小幅差异声称泛化或统计优势。", "",
       "候选池内软重排无法找回100候选以外的支持；也无法单独修复取回后混用旧方案、角色依赖误认和相对日期换算。改进/退步应回到检索原文与trace核查。", "",
       "当前继续以E5作为最强开发集参照，保留v1作为结构特征的可解释对照。下一轮先独立人工复核完整与融合的全部8个自动分歧，再分别验证具体答案/回复关系排序、原阶段与Revision的关系，以及固定检索下的证据绑定和相对日期规范化。这些是后续计划，本轮没有追加实现或评测。", "",
       "## 可复核与团队安排", "",
       "- analysis/summary.json：指标、资源来源和配对差异。",
       "- analysis/all_predictions.csv：全部896条题×方法结果（两历史基线＋五新增条件）。",
       "- analysis/paired_comparisons.csv：完整方法相对每个对照的128题配对。",
       "- analysis/review_cases.json、human_review_queue.csv：差异原文与待人工复核队列，导出不代表完成人工审查。",
       "- analysis/resource_accuracy_table.csv：准确率和各口径资源指标。",
       "- retrieval_*/：候选指纹、触发目标、逐条评分、元数据和消息ID。",
       "- qa_*/：回答、判分、finish_reason、种子、token、实际/复用来源。",
       "- run_manifest.json、preflight.json：冻结配置/代码hash、阶段状态和实际token预算验证。", "",
       "三人分工见 docs/TEAM_OF_THREE.md：A算法与检索，B实验与复现，C错误分析和材料集成；每人都有代码、案例复核和报告任务，并交叉审查。", "",
       "新目录复现入口：`.venv/bin/python scripts/run_soft_suite.py --run-dir results/soft_rerank_reproduction_01`。本轮实际分阶段命令保留在各资源JSON；复现入口在本轮运行期间整理，不冒充本轮启动程序。汇总命令：`scripts/summarize_soft_results.py`、`scripts/write_soft_report.py`。", ""]
    if (a/"assistant_delta_audit.json").exists():
        audit=json.loads((a/"assistant_delta_audit.json").read_text())
        lines += ["## 代表性案例核查", "", "以下为目的性选择的助手证据核查，不是独立人工真值或总体错误率估计；原分不变。完整记录见 analysis/assistant_delta_audit.json。", ""]
        for case in audit["cases"]:
            lines += [f"- **{case['uid']}**（{case['comparison']}；证据/核查消息：{', '.join(case.get('support_ids',[]))}）：{case['review']}", ""]
    path=ROOT/"reports/SOFT_RERANK_DEV128.md";path.write_text("\n".join(lines));print(path)


if __name__=="__main__":main()
