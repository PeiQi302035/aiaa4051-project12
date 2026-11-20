# Project 12｜提交前清单

## 已完成

- [课程报告修订版 PDF](COURSE_REPORT_FINAL.pdf) · [可编辑 Markdown](COURSE_REPORT_FINAL.md)。[旧版报告](../AIAA4051_PROJECT12_COURSE_REPORT.pdf)已保留。
- [单页 poster PDF](POSTER_FINAL.pdf) · [可编辑排版源](render_poster.py)。项目目录未找到旧 poster 文件，本版按 A1 横版制作。
- [三人讲稿与答辩问答](DEFENSE_SCRIPT.md) · [逐题对账、配置和复现](RESULTS_AND_REPRODUCTION.md)。
- [只读复算脚本](verify_saved_results.py) · [核对输出](verified_counts.json)。本轮使用保存的结果，未运行推理或评测。

## 待组员核对的事实

- **成员 A**　独立打开三道案例的实际上下文，核对 Msg_3651 的日期、Msg_1926 的先后语义，以及 Msg_19653 与 Msg_9071 所属的两项建议。同时核实从原第 26、72 与 31 名入位的轨迹。
- **成员 B**　用复算脚本复查 299 题 84/299 与 111/299、88 题 34/88 与 35/88、配对区间和 40/88 划分。资源说明分开报实际调用、复用和 MLX 分配。
- **成员 C**　独立复核 Finance multi_hop_39 两答是否均遗漏原文要求，以及 Technology multi_hop_13 是否真转错。确认短提示的未决题和补位主分析的归因分开写。保存组员意见和 AI 记录。
- **全组**　确认署名顺序、姓名学号与提交格式。按课程渠道确认 poster 打印尺寸。当前海报用通用小组标识，打印前在排版源的 `TEAM` 补署名。

## 展示时如何解释 C 暂缓跨域

“C 在新题上仍有可定位的补证据收益。88 题原自动分净增 1，配对 95% 区间跨零。AI 核实 3 道转对和 1 道转错，其中转错直接来自挤掉唯一正面说明顺序的证据。因此 C 作为开发诊断保留，暂缓跨域。课程正式成绩表继续采用 299 题上已冻结的 E5＋程序日期标注结果。”
