#!/usr/bin/env python3
"""Render the editable-source A1 poster using ReportLab on macOS."""
import argparse
from pathlib import Path

from reportlab.lib.colors import HexColor, white
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph


TEAM = "第 12 题小组"
PAPER = (841 * mm, 594 * mm)
W, H = PAPER
EDGE = 78
GAP = 48
COLUMN = (W - 2 * EDGE - 2 * GAP) / 3
NAVY = HexColor("#102B37")
INK = HexColor("#19313C")
MUTED = HexColor("#496572")
TEAL = HexColor("#12665E")
MINT = HexColor("#DDF1E9")
AMBER = HexColor("#884927")
AMBER_BG = HexColor("#F8EDDD")
LINE = HexColor("#CDDAD8")
LIGHT = HexColor("#F2F6F4")
CANVAS_BG = HexColor("#FBFCF9")
PALE = HexColor("#C0D8D4")
REGULAR = "PosterRegular"
BOLD = "PosterBold"
pdfmetrics.registerFont(TTFont(REGULAR, "/System/Library/Fonts/STHeiti Light.ttc", subfontIndex=1))
pdfmetrics.registerFont(TTFont(BOLD, "/System/Library/Fonts/STHeiti Medium.ttc", subfontIndex=1))
pdfmetrics.registerFontFamily(REGULAR, normal=REGULAR, bold=BOLD, italic=REGULAR, boldItalic=BOLD)


def rect(pdf, x, y, w, h, fill, radius=0):
    pdf.setFillColor(fill)
    if radius:
        pdf.roundRect(x, y, w, h, radius, stroke=0, fill=1)
    else:
        pdf.rect(x, y, w, h, stroke=0, fill=1)


def text(pdf, text, x, y, size=28, color=INK, bold=False, right=False):
    pdf.setFont(BOLD if bold else REGULAR, size)
    pdf.setFillColor(color)
    (pdf.drawRightString if right else pdf.drawString)(x, y, text)


def paragraph(pdf, message, x, top, width, size=27, leading=39, color=INK):
    fmt = ParagraphStyle("poster", fontName=REGULAR, fontSize=size, leading=leading,
                         textColor=color, wordWrap="CJK")
    item = Paragraph(message, fmt)
    _, height = item.wrap(width, H)
    item.drawOn(pdf, x, top - height)
    return top - height


def rule(pdf, x, y, w, color=LINE, thickness=2):
    pdf.setStrokeColor(color)
    pdf.setLineWidth(thickness)
    pdf.line(x, y, x + w, y)


def section(pdf, x, y, title, color=INK):
    text(pdf, title, x, y, 43, color, True)
    rule(pdf, x, y - 24, COLUMN)
    return y - 59


def pipeline_item(pdf, x, y, label, detail, fill):
    height = 132
    rect(pdf, x, y-height, COLUMN, height, fill, 13)
    text(pdf, label, x+23, y-42, 30, TEAL, True)
    paragraph(pdf, detail, x+23, y-58, COLUMN-46, 24, 32)
    return y-height-13


def left(pdf, x, y):
    y = section(pdf, x, y, "问题与方法")
    y = paragraph(pdf, "群聊里同一个日期可能对应发帖、交付或批准。回答要同时对齐项目、角色和动作，还要识别哪个决定仍有效。", x,y,COLUMN)
    y -= 31
    y = pipeline_item(pdf,x,y,"取证 · E5 Top 10","按问题检索。消息带角色、群组、阶段和时间戳。",LIGHT)
    y = pipeline_item(pdf,x,y,"日期标注 · 只处理相对日期","结合本条消息时间戳，为 today、tomorrow 和 by Friday 追加绝对日期。",MINT)
    y = pipeline_item(pdf,x,y,"问答与判分 · 固定配置","本机 4-bit Qwen3-4B，统一提示、预算和裁判。",LIGHT)
    y -= 43
    text(pdf,"开发基线与结构消融",x,y,34,INK,True)
    y-=26
    y=paragraph(pdf,"<b>128 题</b> · BM25 41/128，E5 原文 44/128。内容融合与完整结构软重排均为 41/128，去人物 41，去群组 40。",x,y,COLUMN,25,36)
    y-=18
    y=paragraph(pdf,"父回复能还原被省略的条件，也会和直接证据争用 10 个位置。两种检索分别有、无日期标注，区分取证与日期换算。",x,y,COLUMN,25,36)
    y -= 31
    text(pdf,"计算成本",x,y,32,INK,True)
    y-=25
    y=paragraph(pdf,"程序标注无需额外模型调用。最终四组问答与判分实际墙钟约 3 小时 29 分，E5 两组模型分配峰值约 2.82 GiB。",x,y,COLUMN,24,34)
    return y


def official_chart(pdf,x,y):
    scale=(COLUMN-246)/45
    start=x+229
    for label, pct, count, color in (("E5 原文",28.09,"84/299",PALE),
                                     ("E5＋日期标注",37.12,"111/299",TEAL)):
        text(pdf,label,x,y-35,27,INK,True)
        rect(pdf,start,y-49,45*scale,58,LIGHT,8)
        rect(pdf,start,y-49,pct*scale,58,color,8)
        text(pdf,f"{pct:.2f}%  ·  {count}",start+12,y-29,26,white if color==TEAL else INK,True)
        y-=89
    for tick in (0,10,20,30,40):
        tx=start+tick*scale
        text(pdf,f"{tick}%",tx,y+4,19,MUTED)
    return y-37


def interval_graph(pdf,x,top):
    lo,hi=-6,8
    pad=24
    length=COLUMN-2*pad
    def convert(v):
        return x+pad+length*(v-lo)/(hi-lo)
    y=top-40
    rule(pdf,x+pad,y,length,LINE,5)
    pdf.setStrokeColor(MUTED)
    pdf.setLineWidth(2)
    pdf.line(convert(0),y-30,convert(0),y+34)
    rule(pdf,convert(-3.41),y,convert(5.68)-convert(-3.41),TEAL,8)
    pdf.setFillColor(TEAL)
    pdf.circle(convert(1.14),y,10,stroke=0,fill=1)
    text(pdf,"−3.41",convert(-3.41)-26,y-45,22,MUTED)
    text(pdf,"0",convert(0)-6,y-57,20,MUTED)
    text(pdf,"+5.68",convert(5.68)-24,y-45,22,MUTED)
    text(pdf,"+1.14",convert(1.14)-28,y+26,26,TEAL,True)
    return y-86


def middle(pdf,x,y):
    y=section(pdf,x,y,"正式结果 · 299 题",TEAL)
    y=official_chart(pdf,x,y)
    text(pdf,"+9.03 个百分点",x,y,45,TEAL,True)
    y-=24
    y=paragraph(pdf,"时间题 12/57 → 24/57。父回复＋日期规则在加标注后为 107/299。本项目采用 <b>E5＋程序日期标注</b>。",x,y,COLUMN,25,36)
    y-=62
    y=section(pdf,x,y,"开发诊断 · 主分析 88 题")
    text(pdf,"34/88 → 35/88",x,y-10,49,INK,True)
    y-=46
    text(pdf,"C−A 配对 95% 区间（百分点）",x,y-14,23,MUTED)
    y=interval_graph(pdf,x,y-35)
    y=paragraph(pdf,"冻结 C 在 E5 第 11–100 名寻找更匹配的消息，最多替换 1 条尾位。主分析实际换位 17/88。完整 dev128 为 48/128 → 51/128，已参与开发 40 题为 14/40 → 16/40。",x,y,COLUMN,24,34)
    y-=22
    y=paragraph(pdf,"<b>原自动分</b> 3 转对、2 转错。<b>AI 证据复核</b> 3 转对、1 转错。另 1 道 A 漏报报告时点，原裁判仍给通过。",x,y,COLUMN,24,34)
    y-=24
    y=paragraph(pdf,"<b>短提示诊断</b> 40 题自动分 14→16，AI 两组各确认 13 道。时间题 3/16→3/16。",x,y,COLUMN,24,34,MUTED)
    return y


def case_card(pdf, x, y, label, identifier, body, footer, tone, fill):
    h=193
    rect(pdf,x,y-h,COLUMN,h,fill,12)
    text(pdf,label,x+22,y-38,30,tone,True)
    text(pdf,identifier,x+22,y-72,20,MUTED)
    end=paragraph(pdf,body,x+22,y-89,COLUMN-44,24,33)
    assert end>=y-h+30
    text(pdf,footer,x+22,y-h+15,19,tone,True)
    return y-h-18


def right(pdf,x,y):
    y=section(pdf,x,y,"三道题看清失败环节")
    y=case_card(pdf,x,y,"补回证据后答对","Finance · multi_hop_1  /  Msg_3651",
                "检索补回 Reporting 核验企业 ESG 标准的期限，答案从 7/27 改为 7/18。",
                "证据补回 · 槽位 8",TEAL,MINT)
    y=case_card(pdf,x,y,"挤掉顺序证据后答错","Technology · multi_hop_13  /  Msg_1926",
                "排序挤出唯一正面给出先处理重复、再处理乱序的消息，答案随之漏掉顺序。",
                "排序挤出 · 槽位 7",AMBER,AMBER_BG)
    y=case_card(pdf,x,y,"补回证据后仍答错","Finance · multi_hop_17  /  Msg_19653",
                "正确的 feedback schema 已经入模，回答仍采用 Msg_9071 的 pilot flow 备选。",
                "回答选错依据 · 槽位 10",INK,LIGHT)
    y-=34
    text(pdf,"C 的去留",x,y,39,AMBER,True)
    y-=27
    y=paragraph(pdf,"主分析有新收益，配对区间跨零，且原本证据充分的一题实际转错。<b>C 留作开发诊断，暂缓跨域。</b>",x,y,COLUMN,28,39)
    y-=33
    text(pdf,"评测边界",x,y,30,MUTED,True)
    y-=22
    y=paragraph(pdf,"两个模拟领域、同一量化模型与本地裁判。证据审查由 AI 完成。表中分数保留原自动判分。",x,y,COLUMN,23,33,MUTED)
    return y


def render(path):
    pdf=Canvas(str(path), pagesize=PAPER, pageCompression=1)
    pdf.setTitle("多人多群组对话记忆中的日期绑定与证据选择")
    pdf.setSubject("AIAA 4051 Project 12 学术海报")
    rect(pdf,0,0,W,H,CANVAS_BG)
    rect(pdf,0,H-300,W,300,NAVY)
    text(pdf,"AIAA 4051 NLP   /   PROJECT 12",EDGE,H-62,26,PALE,True)
    text(pdf,TEAM,W-EDGE,H-62,24,PALE,False,True)
    text(pdf,"多人多群组对话记忆中的日期绑定与证据选择",EDGE,H-161,75,white,True)
    text(pdf,"GroupMemBench  ·  Finance & Technology  ·  60,000 条消息  ·  128 道开发题 / 299 道留出题",
         EDGE,H-243,32,PALE)
    body=H-375
    ends=[fn(pdf,EDGE+i*(COLUMN+GAP),body) for i,fn in enumerate((left,middle,right))]
    assert min(ends)>105, ends
    rule(pdf,EDGE,98,W-2*EDGE)
    paragraph(pdf,"来源 · Yang 等，GroupMemBench（2026） · Wang 等，E5（2022） · Project 12 冻结配置、逐题结果与证据复核",
              EDGE,75,W-2*EDGE,20,28,MUTED)
    pdf.showPage()
    pdf.save()
    print("Column end positions:",[round(v,1) for v in ends])


if __name__=="__main__":
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument("output",nargs="?",type=Path,default=Path(__file__).with_name("POSTER_FINAL.pdf"))
    render(args.parse_args().output)
