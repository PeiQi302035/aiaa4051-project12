#!/usr/bin/env python3
"""Render the editable-source A1 poster using ReportLab."""
import argparse
import json
from pathlib import Path

from reportlab.lib.colors import HexColor, white
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph


TEAM = "PROJECT 12 TEAM"
ROOT = Path(__file__).resolve().parents[2]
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
REGULAR = "Helvetica"
BOLD = "Helvetica-Bold"


def read_results():
    formal = ROOT / "results/date_verification_20261121/summary.json"
    healthcare = ROOT / "results/healthcare_date_validation_20261121/date_verification/summary.json"
    event = ROOT / "results/event_memory_closeout_20261125/reconciliation_20261126/comparison.json"
    dev = Path(__file__).with_name("verified_counts.json")
    return (json.loads(formal.read_text()), json.loads(healthcare.read_text()),
            json.loads(dev.read_text())["dev_main_full_exposed"][0], json.loads(event.read_text()))


def paired_text(row):
    return f"{row['raw']}/{row['n']} to {row['annotation']}/{row['n']}"


def interval_text(values):
    return f"[{values[0]:+.2f}, {values[1]:+.2f}]"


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
                         textColor=color)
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
    y = section(pdf, x, y, "Question and method")
    y = paragraph(pdf, "A date in a group chat can refer to a request, an action or a deadline. "
                  "Answering requires the right speaker, channel, event and date anchor.", x, y, COLUMN)
    y -= 25
    y = pipeline_item(pdf, x, y, "Retrieve ten messages",
                      "E5 ranks message text. The paired runs keep the same ordered Top 10.", LIGHT)
    y = pipeline_item(pdf, x, y, "Resolve relative dates",
                      "Use the timestamp of each message to annotate today, tomorrow and by a weekday.", MINT)
    y = pipeline_item(pdf, x, y, "Answer and judge",
                      "Keep the 4-bit Qwen3-4B backbone, prompts and output budgets fixed.", LIGHT)
    y -= 36
    text(pdf, "Baselines and ablations", x, y, 33, INK, True)
    y = paragraph(pdf, "On 128 development questions, BM25 scored <b>41</b>, E5 <b>44</b>, "
                  "content fusion <b>41</b> and metadata reranking <b>41</b>. "
                  "Removing person or group cues yielded <b>41</b> or <b>40</b>.", x, y-21, COLUMN, 25, 34)
    y -= 21
    y = paragraph(pdf, "During selection, soft reranking uses speaker, group, phase and responsibility. "
                  "Reply-aware selection uses parent links and phase-matched date evidence. "
                  "After selection, <b>by Tuesday</b> in a July 27 message becomes July 29 (Msg_17526).",
                  x, y, COLUMN, 25, 34)
    y -= 29
    text(pdf, "Cost", x, y, 32, INK, True)
    return paragraph(pdf, "Date annotation adds no model calls. The four held-out conditions took "
                     "about 3 h 29 min together. E5 model memory peaked at 2.82 GiB in both settings.",
                     x, y-21, COLUMN, 24, 33)


def official_chart(pdf,x,y,stats):
    scale=(COLUMN-246)/45
    start=x+229
    for label, key, color in (("E5 raw", "raw", PALE), ("E5 annotated", "annotation", TEAL)):
        pct = stats[key] * 100 / stats["n"]
        count = f"{stats[key]}/{stats['n']}"
        text(pdf,label,x,y-35,27,INK,True)
        rect(pdf,start,y-49,45*scale,58,LIGHT,8)
        rect(pdf,start,y-49,pct*scale,58,color,8)
        text(pdf,f"{pct:.2f}%  ·  {count}",start+12,y-29,26,white if color==TEAL else INK,True)
        y-=89
    for tick in (0,10,20,30,40):
        tx=start+tick*scale
        text(pdf,f"{tick}%",tx,y+4,19,MUTED)
    return y-37


def middle(pdf, x, y, formal, healthcare, dev, event):
    held_out = formal["official_automated_judge"]
    y = section(pdf, x, y, "Formal results", TEAL)
    y = official_chart(pdf, x, y, held_out)
    text(pdf, f"{held_out['delta_pp']:+.2f} percentage points", x, y, 41, TEAL, True)
    y = paragraph(pdf, f"Automated judge. Paired 95% CI {interval_text(formal['paired_95_ci_pp'])}. "
                  f"Temporal {paired_text(formal['automated_by_type']['temporal'])}. "
                  f"Abstention {paired_text(formal['automated_by_type']['abstention'])}.",
                  x, y-21, COLUMN, 24, 33)
    y -= 38
    y = section(pdf, x, y, "Separate Healthcare validation")
    cross = healthcare["official_automated_judge"]
    y = paragraph(pdf, f"<b>{paired_text(cross)}</b> on the same automated judge "
                  f"({cross['delta_pp']:+.2f} points). Paired 95% CI "
                  f"{interval_text(healthcare['paired_95_ci_pp'])} includes zero. "
                  f"Temporal {paired_text(healthcare['automated_by_type']['temporal'])}. "
                  f"Abstention {paired_text(healthcare['automated_by_type']['abstention'])}.",
                  x, y, COLUMN, 24, 33)
    y -= 38
    y = section(pdf, x, y, "Calendar check and backfill")
    y = paragraph(pdf, f"Single-date matches where both answers parsed. Formal: <b>{paired_text(formal['date_paired'])}</b>. "
                  f"Healthcare: <b>{paired_text(healthcare['date_paired'])}</b>.", x, y, COLUMN, 24, 33)
    y -= 17
    y = paragraph(pdf, f"Single-message backfill moved from {dev['A_correct']}/{dev['n']} to "
                     f"{dev['C_correct']}/{dev['n']} on the primary development set. Paired 95% CI "
                     f"{interval_text(dev['paired_bootstrap_95_pp'])} percentage points.",
                     x, y, COLUMN, 24, 33)
    y -= 50
    y = section(pdf, x, y, "Event and version retrieval")
    scores = event["by_condition"]
    modes = ("dense_inline", "event_pool", "event_version")
    score_lines = ["E5 + dates / Expanded pool / Version cues"]
    for source, label in (("original", "Original"), ("replay", "Replay")):
        values = " · ".join(f"{scores[mode][source]['overall']}/{event['questions']}" for mode in modes)
        score_lines.append(f"{label} <b>{values}</b>")
    y = paragraph(pdf, "<br/>".join(score_lines), x, y, COLUMN, 24, 33)
    paired = event["replay_paired_results"]["dense_inline__event_version"]
    return paragraph(pdf, "Same ordered context and 384 answer requests. Three verdicts changed after "
                     "answers changed. Replay version cues vs. E5 + dates had a paired 95% CI of "
                     f"{interval_text(paired['descriptive_paired_95_pp'])} points.",
                     x, y-17, COLUMN, 24, 33, MUTED)


def case_card(pdf, x, y, label, identifier, body, footer, tone, fill):
    h=214
    rect(pdf,x,y-h,COLUMN,h,fill,12)
    text(pdf,label,x+22,y-38,30,tone,True)
    text(pdf,identifier,x+22,y-72,20,MUTED)
    end=paragraph(pdf,body,x+22,y-89,COLUMN-44,24,33)
    assert end>=y-h+30
    text(pdf,footer,x+22,y-h+15,19,tone,True)
    return y-h-18


def right(pdf, x, y):
    y = section(pdf, x, y, "Three retrieval cases")
    y = case_card(pdf, x, y, "Evidence recovered", "Finance multi_hop_1  /  Msg_3651",
                  "The new message states the reporting deadline. The answer changes from July 27 to July 18.",
                  "Direct support recovered", TEAL, MINT)
    y = case_card(pdf, x, y, "Evidence displaced", "Technology multi_hop_13  /  Msg_1926",
                  "One swap removes the only explicit first-duplicate-then-replay instruction. The answer loses the order.",
                  "Essential ordering lost", AMBER, AMBER_BG)
    y = case_card(pdf, x, y, "Evidence overlooked", "Finance multi_hop_17  /  Msg_19653",
                  "The context now includes the feedback schema. The model still selects the pilot-flow suggestion in Msg_9071.",
                  "Competing evidence selected", INK, LIGHT)
    y -= 30
    text(pdf, "Decision", x, y, 35, AMBER, True)
    y = paragraph(pdf, "<b>Use E5 with date annotation.</b> Keep backfill as a development diagnostic. "
                  "It recovered evidence in some cases and displaced essential evidence in another.",
                  x, y-23, COLUMN, 27, 36)
    y -= 26
    return paragraph(pdf, "Codex AI reviewed 69 formal questions. Nine remain unresolved. The formal scores use the original automated judge.",
                     x, y, COLUMN, 24, 32, MUTED)


def render(path):
    formal, healthcare, dev, event = read_results()
    pdf=Canvas(str(path), pagesize=PAPER, pageCompression=1, invariant=1)
    pdf.setTitle("Evidence Selection and Date Grounding in Multi-Party Conversation Memory")
    pdf.setSubject("AIAA 4051 Project 12 poster")
    rect(pdf,0,0,W,H,CANVAS_BG)
    rect(pdf,0,H-300,W,300,NAVY)
    text(pdf,"AIAA 4051 NLP   /   PROJECT 12",EDGE,H-62,26,PALE,True)
    text(pdf,TEAM,W-EDGE,H-62,24,PALE,False,True)
    title = "Evidence Selection and Date Grounding in Multi-Party Conversation Memory"
    size = 56
    assert pdfmetrics.stringWidth(title, BOLD, size) < W - 2 * EDGE
    text(pdf, title, EDGE, H-159, size, white, True)
    text(pdf,"GroupMemBench  /  Finance and Technology  /  60,000 messages  /  128 development and 299 held-out questions",
         EDGE,H-243,32,PALE)
    body=H-375
    ends = [left(pdf, EDGE, body), middle(pdf, EDGE + COLUMN + GAP, body, formal, healthcare, dev, event),
            right(pdf, EDGE + 2 * (COLUMN + GAP), body)]
    assert min(ends)>105, ends
    rule(pdf,EDGE,98,W-2*EDGE)
    paragraph(pdf,"Yang et al., GroupMemBench (2026)  /  Wang et al., E5 (2022)  /  Project 12 frozen results and evidence audit",
              EDGE,75,W-2*EDGE,20,28,MUTED)
    pdf.showPage()
    pdf.save()
    print("Column end positions:",[round(v,1) for v in ends])


if __name__=="__main__":
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument("output",nargs="?",type=Path,default=Path(__file__).with_name("POSTER_FINAL.pdf"))
    render(args.parse_args().output)
