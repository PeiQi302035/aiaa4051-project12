#!/usr/bin/env python3
"""Render a diagram-led A1 poster from the frozen experimental records."""
import argparse
import json
import math
from pathlib import Path

import reportlab
from reportlab.lib.colors import HexColor, white
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph
from reportlab.graphics import renderPDF
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing

ROOT = Path(__file__).resolve().parents[1]
W, H = 841 * mm, 594 * mm
EDGE, GAP = 62, 32
COL = (W - 2 * EDGE - 2 * GAP) / 3
X = [EDGE + i * (COL + GAP) for i in range(3)]
BG = HexColor('#FCFCFA')
NAVY = HexColor('#172F40')
INK = HexColor('#203746')
MUTED = HexColor('#5C7180')
TEAL = HexColor('#007D72')
GREEN = HexColor('#0C8D74')
MINT = HexColor('#E1F2EC')
BLUE = HexColor('#427BBD')
BLUE_BG = HexColor('#E9F1FB')
VIOLET = HexColor('#7963A4')
LAVENDER = HexColor('#F0EDF7')
ORANGE = HexColor('#BA5C25')
PEACH = HexColor('#FBEBDD')
LINE = HexColor('#D4DEE1')
LIGHT = HexColor('#F0F4F5')
GREY_FLOW = HexColor('#E0E6E7')
KEEP_FLOW = HexColor('#BBDCD1')
REPO = 'https://github.com/PeiQi302035/aiaa4051-project12'
FONTS = Path(reportlab.__file__).parent / 'fonts'
pdfmetrics.registerFont(TTFont('Poster', str(FONTS / 'Vera.ttf')))
pdfmetrics.registerFont(TTFont('PosterBold', str(FONTS / 'VeraBd.ttf')))
pdfmetrics.registerFontFamily('Poster', normal='Poster', bold='PosterBold', italic='Poster', boldItalic='PosterBold')
REG, BOLD = 'Poster', 'PosterBold'


def js(path):
    return json.loads((ROOT / path).read_text())


def records(path):
    rows = [json.loads(line) for line in (ROOT / path).read_text().splitlines() if line.strip()]
    result = {row['uid']: row for row in rows}
    assert len(result) == len(rows), ('duplicate question ID', path)
    return result


def data():
    formal = js('results/date_verification_20261121/summary.json')
    healthcare = js('results/healthcare_date_validation_20261121/date_verification/summary.json')
    rerank_base = 'results/soft_rerank_20261118/analysis/'
    rerank = js(rerank_base + 'summary.json')
    speaker_uid = 'Technology/user_implicit/user_implicit_26'
    speaker = next(row for row in js(rerank_base + 'review_cases.json')['cases']
                   if row['uid'] == speaker_uid and row['comparison'] == 'full_vs_fusion')
    added = next(m for m in speaker['full_context'] if m['msg_node'] == 'Msg_9070')
    distractor = next(m for m in speaker['other_context'] if m['msg_node'] == 'Msg_17520')
    assert added['author'] in speaker['targets']['authors']
    assert speaker['full_correct'] and not speaker['other_correct']
    assert all(m['msg_node'] != added['msg_node'] for m in speaker['other_context'])
    assert speaker['full_answer'].strip('<>') in added['formatted_passage']
    assert speaker['other_answer'].strip('<>') in distractor['formatted_passage']
    dev = js('reports/submission_20261120/verified_counts.json')['dev_main_full_exposed'][0]
    paired = records('results/dev128_conditional_backfill_20261120_153145/paired_per_question.jsonl')
    base = 'results/final_eval299_20261119_210500/'
    qa = records(base + 'qa_dense.jsonl')
    qb = records(base + 'qa_dense_inline.jsonl')
    ra = records(base + 'retrieval_dense.jsonl')
    rb = records(base + 'retrieval_dense_inline.jsonl')
    uid = 'Finance/temporal/temporal_8'
    example = {'A': qa[uid], 'B': qb[uid], 'raw': ra[uid], 'annotated': rb[uid]}
    assert qa[uid]['retrieved_ids'] == qb[uid]['retrieved_ids']
    assert qa[uid]['agent_answer'] == '2025-07-27' and qb[uid]['agent_answer'] == '2025-07-29'
    assert 'by Tuesday EOD' in ra[uid]['retrieved'][0]['formatted_passage']
    assert 'by Tuesday (2025-07-29) EOD' in rb[uid]['retrieved'][0]['formatted_passage']
    assert ra[uid]['retrieved'][0]['msg_node'] == 'Msg_17526'
    transitions = {
        'kept_correct': sum(qa[u]['correct'] and qb[u]['correct'] for u in qa),
        'gain': sum(not qa[u]['correct'] and qb[u]['correct'] for u in qa),
        'loss': sum(qa[u]['correct'] and not qb[u]['correct'] for u in qa),
        'kept_wrong': sum(not qa[u]['correct'] and not qb[u]['correct'] for u in qa),
    }
    assert transitions == {'kept_correct': 67, 'gain': 44, 'loss': 17, 'kept_wrong': 171}
    for question_type in ('temporal', 'abstention'):
        subgroup = [u for u in qa if qa[u]['question_type'] == question_type]
        scores = formal['automated_by_type'][question_type]
        assert (len(subgroup), sum(qa[u]['correct'] for u in subgroup), sum(qb[u]['correct'] for u in subgroup)) == (
            scores['n'], scores['raw'], scores['annotation'])
    for uid in ['Finance/multi_hop/multi_hop_1', 'Technology/multi_hop/multi_hop_13', 'Finance/multi_hop/multi_hop_17']:
        row = paired[uid]
        assert len(row['contexts']['A']) == len(row['contexts']['C']) == 10
        diff = [i + 1 for i, (a, b) in enumerate(zip(row['contexts']['A'], row['contexts']['C'])) if a != b]
        assert diff == [row['slot']]
        assert row['contexts']['A'][row['slot'] - 1] == row['removed_id']
        assert row['contexts']['C'][row['slot'] - 1] == row['inserted_id']
    return formal, healthcare, rerank, (speaker, distractor, added), dev, paired, example, transitions


def rect(c, x, top, w, h, fill=white, stroke=None, r=10):
    c.setFillColor(fill)
    c.setStrokeColor(stroke or fill)
    c.roundRect(x, top - h, w, h, r, fill=1, stroke=bool(stroke))


def txt(c, s, x, y, size=24, color=INK, bold=False, anchor='left', maxw=None):
    font = BOLD if bold else REG
    if maxw is not None:
        assert pdfmetrics.stringWidth(s, font, size) <= maxw, ('text width', s)
    c.setFont(font, size)
    c.setFillColor(color)
    getattr(c, {'left': 'drawString', 'center': 'drawCentredString', 'right': 'drawRightString'}[anchor])(x, y, s)


def para(c, s, x, top, w, size=23, leading=31, color=INK, align=TA_LEFT, min_y=None):
    style = ParagraphStyle('p', fontName=REG, fontSize=size, leading=leading, textColor=color, alignment=align)
    p = Paragraph(s, style)
    _, h = p.wrap(w, 1600)
    if min_y is not None:
        assert top - h >= min_y, ('paragraph overflow', s, top - h, min_y)
    p.drawOn(c, x, top - h)
    return top - h


def line(c, x0, y0, x1, y1, color=LINE, width=2, dash=None):
    c.saveState()
    c.setStrokeColor(color)
    c.setLineWidth(width)
    if dash:
        c.setDash(dash)
    c.line(x0, y0, x1, y1)
    c.restoreState()


def arrow(c, points, color=MUTED, width=2.7, head=9, dash=None):
    c.saveState()
    c.setStrokeColor(color)
    c.setLineWidth(width)
    if dash:
        c.setDash(dash)
    p = c.beginPath()
    p.moveTo(*points[0])
    for point in points[1:]:
        p.lineTo(*point)
    c.drawPath(p)
    x0, y0 = points[-2]
    x1, y1 = points[-1]
    angle = math.atan2(y1 - y0, x1 - x0)
    q = c.beginPath()
    q.moveTo(x1, y1)
    q.lineTo(x1 - head * math.cos(angle - .45), y1 - head * math.sin(angle - .45))
    q.lineTo(x1 - head * math.cos(angle + .45), y1 - head * math.sin(angle + .45))
    q.close()
    c.setFillColor(color)
    c.drawPath(q, fill=1, stroke=0)
    c.restoreState()


def node(c, x, top, w, h, label, sub='', fill=LIGHT, color=INK, size=23):
    rect(c, x, top, w, h, fill, r=9)
    if sub:
        label_size = min(size, 20) if h < 60 else size
        para(c, '<b>' + label + '</b>', x + 10, top - 7, w - 20, label_size, label_size + 3,
             color, TA_CENTER, top - h + 21)
        txt(c, sub, x + w / 2, top - h + 11, 16, MUTED, anchor='center', maxw=w - 14)
    else:
        para(c, '<b>' + label + '</b>', x + 10, top - (h - size - 5) / 2, w - 20,
             size, size + 5, color, TA_CENTER, top - h + 5)


def heading(c, x, y, number, title):
    c.setFillColor(TEAL)
    c.circle(x + 21, y - 1, 21, fill=1, stroke=0)
    txt(c, number, x + 21, y - 9, 21, white, True, 'center')
    txt(c, title, x + 56, y - 10, 31, INK, True, maxw=COL - 56)
    line(c, x, y - 31, x + COL, y - 31)


def problem(c, x):
    heading(c, x, 1410, '1', 'Retrieve the right evidence')
    txt(c, 'A posting date is not a deadline.', x, 1347, 25, INK, True)
    # Exact evidence phrase, abbreviated around the dated instruction.
    rect(c, x + 5, 1320, COL - 10, 146, white, LINE)
    c.setFillColor(BLUE_BG)
    c.circle(x + 47, 1266, 25, fill=1, stroke=0)
    txt(c, 'U2', x + 47, 1259, 17, BLUE, True, 'center')
    txt(c, 'Msg_17526  |  posted 2025-07-27', x + 88, 1288, 18, MUTED)
    txt(c, '"by Tuesday EOD"', x + 88, 1245, 33, TEAL, True)
    txt(c, 'Procurement: finalize the vendor-sourced pack', x + 88, 1208, 20, INK, maxw=COL - 115)
    txt(c, 'Q: When must Procurement deliver?', x + 6, 1136, 24, INK, True)
    xs = [x + 24, x + (COL - 156) / 2, x + COL - 180]
    line(c, xs[0] + 78, 1081, xs[2] + 78, 1081, BLUE, 3)
    for px, day, date, role, fill, color in [
        (xs[0], 'SUN', '27 JUL', 'message date', PEACH, ORANGE),
        (xs[1], 'MON', '28 JUL', '+1 day', LIGHT, MUTED),
        (xs[2], 'TUE', '29 JUL', 'deadline', MINT, TEAL),
    ]:
        rect(c, px, 1105, 156, 92, fill, r=8)
        txt(c, day, px + 78, 1080, 17, color, True, 'center')
        txt(c, date, px + 78, 1048, 27, color, True, 'center')
        txt(c, role, px + 78, 1025, 16, color, anchor='center')
    txt(c, 'Weekday offset = (target weekday - post weekday) mod 7', x, 981, 20, MUTED, maxw=COL)


def retrieval(c, x, rerank, speaker_case):
    txt(c, 'Development alternative: metadata selection', x, 929, 24, VIOLET, True, maxw=COL)
    node(c, x + 221, 906, 290, 53, 'Question + history', fill=LAVENDER, size=23)
    node(c, x + 24, 819, 270, 55, 'BM25 [4]', 'lexical match', LIGHT)
    node(c, x + COL - 294, 819, 270, 55, 'E5 [5]', 'dense similarity', BLUE_BG)
    arrow(c, [(x + 301, 853), (x + 301, 838), (x + 159, 838), (x + 159, 820)])
    arrow(c, [(x + 431, 853), (x + 431, 838), (x + COL - 159, 838), (x + COL - 159, 820)])
    node(c, x + 216, 722, 300, 61, 'RRF fusion [6]', '100 shared candidates', LAVENDER, VIOLET)
    arrow(c, [(x + 159, 764), (x + 159, 745), (x + 285, 745), (x + 285, 723)], VIOLET)
    arrow(c, [(x + COL - 159, 764), (x + COL - 159, 745), (x + 445, 745), (x + 445, 723)], VIOLET)
    rect(c, x + 25, 623, COL - 50, 83, LIGHT, r=9)
    txt(c, 'group  .10     phase  .25     speaker  .15     relation  .15', x + COL / 2, 590, 19, INK, anchor='center', maxw=COL-62)
    txt(c, 'score = normalized RRF + matches - redundancy', x + COL / 2, 559, 20, VIOLET, True, 'center', maxw=COL - 75)
    arrow(c, [(x + COL / 2, 661), (x + COL / 2, 625)], VIOLET)
    arrow(c, [(x + COL / 2, 540), (x + COL / 2, 505)], VIOLET)
    node(c, x + 216, 505, 300, 47, 'Select 10 messages', fill=LAVENDER, color=VIOLET, size=23)
    # Small, zero-based development chart: shared budget, actual saved counts.
    txt(c, f"Development: correct out of {rerank['questions']}", x, 437, 21, INK, True)
    start, width = x + 202, COL - 274
    methodspec = [('BM25', 'bm25', MUTED), ('E5', 'dense', BLUE),
                  ('Fusion', 'fusion', VIOLET), ('Full metadata', 'full', VIOLET)]
    for i, (name, method, color) in enumerate(methodspec):
        value = rerank['methods'][method]['correct']
        y = 407 - i * 28
        txt(c, name, x + 5, y - 6, 19, INK)
        line(c, start, y, start + width, y, LIGHT, 7)
        line(c, start, y, start + value / 50 * width, y, color, 7)
        c.setFillColor(color)
        c.circle(start + value / 50 * width, y, 6, fill=1, stroke=0)
        txt(c, str(value), x + COL - 11, y - 6, 21, color, True, 'right')
    txt(c, '0', start, 303, 15, MUTED)
    txt(c, '50', start + width, 303, 15, MUTED, anchor='right')
    pair = rerank['full_vs']['fusion']
    txt(c, f"No net gain vs. fusion: {pair['full_only']} gains, {pair['other_only']} losses.",
        x, 274, 21, VIOLET, True, maxw=COL)
    speaker, distractor, added = speaker_case
    rect(c, x, 260, COL, 97, LAVENDER, r=9)
    txt(c, 'Speaker + phase recover one answer', x+12, 237, 20, VIOLET, True, maxw=COL-24)
    txt(c, 'Q: What is my blocker in Review Engine Implementation?',
        x+12, 215, 17, INK, maxw=COL-24)
    before = speaker['other_answer'].strip('<>')
    after = speaker['full_answer'].strip('<>')
    txt(c, f"Fusion: {distractor['author']}, {distractor['msg_node']} | {before}",
        x+12, 194, 17, INK, maxw=COL-24)
    txt(c, f"Rank {added['rank']}: {added['author']}, {added['msg_node']} | {after}",
        x+12, 173, 17, INK, True, maxw=COL-24)


def paired_method(c, x, example):
    heading(c, x, 1410, '2', 'Ground the date')
    txt(c, 'Formal experiment: retrieval stays fixed', x, 1347, 23, TEAL, True)
    node(c, x + 205, 1319, 322, 58, 'E5 retrieves Top 10', fill=BLUE_BG, color=BLUE, size=24)
    # Stack of evidence rows stands for the same, ordered ten-message input.
    for i in range(10):
        yy = 1230 - i * 4
        line(c, x + 260 + i * 2, yy, x + 470 + i * 2, yy, LINE, 2)
    txt(c, 'same IDs + same order', x + COL / 2, 1161, 20, BLUE, True, 'center')
    arrow(c, [(x + COL / 2, 1261), (x + COL / 2, 1236)], BLUE)
    left, right, bw = x + 4, x + COL / 2 + 18, COL / 2 - 22
    arrow(c, [(x + COL / 2, 1144), (left + bw / 2, 1144), (left + bw / 2, 1113)], ORANGE)
    arrow(c, [(x + COL / 2, 1144), (right + bw / 2, 1144), (right + bw / 2, 1113)], TEAL)
    rect(c, left, 1111, bw, 129, PEACH)
    rect(c, right, 1111, bw, 129, MINT)
    txt(c, 'RAW CONTEXT', left + bw / 2, 1081, 18, ORANGE, True, 'center')
    txt(c, 'DATE ANNOTATED', right + bw / 2, 1081, 18, TEAL, True, 'center')
    txt(c, 'by Tuesday EOD', left + bw / 2, 1039, 24, INK, True, 'center', maxw=bw - 15)
    txt(c, 'by Tuesday', right + bw / 2, 1046, 24, INK, True, 'center')
    txt(c, '(2025-07-29) EOD', right + bw / 2, 1013, 22, TEAL, True, 'center')
    # Independent lanes; the boxes do not merge model inputs.
    txt(c, 'Qwen3-4B [10]', x + COL / 2, 944, 18, MUTED, True, 'center')
    txt(c, 'same prompts + budgets', x + COL / 2, 922, 14, MUTED, anchor='center')
    for px, color in [(left, ORANGE), (right, TEAL)]:
        arrow(c, [(px + bw / 2, 982), (px + bw / 2, 913)], color)
        node(c, px + 20, 910, bw - 40, 55, 'Generate + judge', fill=LIGHT, size=21)
        arrow(c, [(px + bw / 2, 855), (px + bw / 2, 825)], color)
    rect(c, left, 822, bw, 71, PEACH)
    rect(c, right, 822, bw, 71, MINT)
    txt(c, example['A']['agent_answer'], left + bw / 2, 782, 27, ORANGE, True, 'center')
    txt(c, example['B']['agent_answer'], right + bw / 2, 782, 27, TEAL, True, 'center')
    txt(c, 'wrong date', left + bw / 2, 760, 15, ORANGE, anchor='center')
    txt(c, 'correct deadline', right + bw / 2, 760, 15, TEAL, anchor='center')
    txt(c, 'The rule anchors “Tuesday” to the message timestamp.',
        x + COL / 2, 736, 17, MUTED, anchor='center', maxw=COL)


def ribbon(c, x0, x1, a_top, a_bot, b_top, b_bot, color):
    dx = (x1 - x0) * .48
    p = c.beginPath()
    p.moveTo(x0, a_top)
    p.curveTo(x0 + dx, a_top, x1 - dx, b_top, x1, b_top)
    p.lineTo(x1, b_bot)
    p.curveTo(x1 - dx, b_bot, x0 + dx, a_bot, x0, a_bot)
    p.close()
    c.setFillColor(color)
    c.drawPath(p, fill=1, stroke=0)


def outcome(c, x, formal, trans):
    txt(c, 'Paired outcomes on 299 held-out questions', x, 708, 23, INK, True, maxw=COL)
    s, top, gap = .56, 635, 14
    raw_ok = (top, top - 84*s)
    raw_bad = (raw_ok[1] - gap, raw_ok[1] - gap - 215*s)
    ann_ok = (top, top - 111*s)
    ann_bad = (ann_ok[1] - gap, ann_ok[1] - gap - 188*s)
    left, right, barw = x + 30, x + COL - 66, 36
    txt(c, 'RAW', left, 674, 17, MUTED, True)
    txt(c, '84/299  |  28.09%', left, 646, 23, ORANGE, True)
    txt(c, 'ANNOTATED', right + barw, 674, 17, MUTED, True, 'right')
    txt(c, '111/299  |  37.12%', right + barw, 646, 23, TEAL, True, 'right')
    # Stable paths first, then the two changed-answer paths.
    ribbon(c, left+barw, right, raw_bad[0]-44*s, raw_bad[1], ann_bad[0]-17*s, ann_bad[1], GREY_FLOW)
    ribbon(c, left+barw, right, top, top-67*s, top, top-67*s, KEEP_FLOW)
    ribbon(c, left+barw, right, raw_bad[0], raw_bad[0]-44*s, top-67*s, ann_ok[1], TEAL)
    ribbon(c, left+barw, right, top-67*s, raw_ok[1], ann_bad[0], ann_bad[0]-17*s, ORANGE)
    for px, ok, bad in [(left, raw_ok, raw_bad), (right, ann_ok, ann_bad)]:
        rect(c, px, ok[0], barw, ok[0]-ok[1], TEAL, r=2)
        rect(c, px, bad[0], barw, bad[0]-bad[1], HexColor('#AEBFC4'), r=2)
    txt(c, '67 correct in both', x + COL/2, 609, 20, INK, True, 'center')
    txt(c, '171 incorrect in both', x + COL/2, 505, 21, MUTED, anchor='center')
    txt(c, 'Ribbon widths encode question counts', x + COL/2, 438, 13, MUTED, anchor='center')
    rect(c, x + 18, 426, 21, 21, TEAL, r=3)
    txt(c, f"{trans['gain']} gains", x + 49, 408, 24, TEAL, True)
    rect(c, x + 375, 426, 21, 21, ORANGE, r=3)
    txt(c, f"{trans['loss']} losses", x + 406, 408, 24, ORANGE, True)
    txt(c, '+9.03 pp', x, 353, 51, TEAL, True)
    txt(c, 'paired 95% CI [4.01, 14.05]', x + COL, 360, 20, INK, anchor='right')
    txt(c, 'Automatic grades under the same judge [9].', x, 325, 19, MUTED, maxw=COL)
    rect(c, x, 313, COL, 102, LIGHT, r=9)
    raw_x, dates_x, change_x = x + COL*.51, x + COL*.69, x + COL - 14
    txt(c, 'QUESTION TYPE', x + 14, 288, 17, MUTED, True)
    txt(c, 'RAW', raw_x, 288, 16, MUTED, True, 'right')
    txt(c, 'WITH DATES', dates_x, 288, 16, MUTED, True, 'right')
    txt(c, 'CHANGE', change_x, 288, 16, MUTED, True, 'right')
    line(c, x + 13, 280, change_x, 280)
    for key, label, color, y in [('temporal', 'Temporal', TEAL, 254), ('abstention', 'Abstention', ORANGE, 226)]:
        row = formal['automated_by_type'][key]
        txt(c, label, x + 14, y, 20, INK, True)
        txt(c, f"{row['raw']}/{row['n']}", raw_x, y, 20, INK, anchor='right')
        txt(c, f"{row['annotation']}/{row['n']}", dates_x, y, 20, color, True, 'right')
        txt(c, f"{row['delta_pp']:+.1f} pp", change_x, y, 20, color, True, 'right')
    txt(c, '0 extra model calls   |   +2.55% logical input tokens', x, 194, 19, TEAL, True, maxw=COL)
    txt(c, 'Model peak 2.82 GiB   |   +1.24 logical request minutes', x, 169, 16, MUTED, maxw=COL)


def slots(c, x, top, width, slot, color):
    step = width / 10
    for i in range(10):
        rect(c, x + i * step, top, step - 4, 32,
             color if i+1 == slot else GREY_FLOW, r=3)
        txt(c, str(i+1), x + i*step + (step-4)/2, top-24, 13,
            white if i+1 == slot else MUTED, i+1 == slot, 'center')


def case(c, x, top, row, label, before_note, after_note, before_answer, after_answer, outcome_text, recovered, support_added=False):
    h = 229
    rect(c, x, top, COL, h, white, LINE, r=11)
    tone = TEAL if recovered else ORANGE
    txt(c, label, x+17, top-32, 26, tone, True)
    txt(c, row['uid'].replace('/multi_hop/', ' / multi_hop_').replace('multi_hop_multi_hop_', 'multi_hop_'),
        x+17, top-57, 15, MUTED, maxw=COL-30)
    a, b, sw = x+17, x+COL/2+23, COL/2-40
    txt(c, 'BEFORE', a, top-83, 14, MUTED, True)
    txt(c, 'AFTER: ONE SWAP', b, top-83, 14, MUTED, True)
    slots(c, a, top-94, sw, row['slot'], MUTED if support_added else TEAL)
    slots(c, b, top-94, sw, row['slot'], TEAL if support_added else ORANGE)
    arrow(c, [(x+COL/2-16,top-110),(x+COL/2+10,top-110)], MUTED, 2, 7)
    txt(c, row['removed_id'], a, top-149, 18, INK, True)
    txt(c, row['inserted_id'], b, top-149, 18, INK, True)
    txt(c, before_note, a+134, top-149, 16, MUTED, maxw=sw-130)
    txt(c, after_note, b+134, top-149, 16, MUTED, maxw=sw-130)
    txt(c, before_answer, a, top-181, 22, ORANGE if not row['A']['correct'] else TEAL, True, maxw=sw)
    txt(c, after_answer, b, top-181, 22, ORANGE if not row['C']['correct'] else TEAL, True, maxw=sw)
    txt(c, outcome_text, x+17, top-h+15, 18, tone, True, maxw=COL-34)
    return top-h-13


def forest(c, x, formal, healthcare):
    txt(c, 'Checks beyond the headline', x, 547, 25, INK, True)
    start, width, low, high = x+245, COL-276, -5, 20
    px = lambda value: start+(value-low)/(high-low)*width
    line(c, px(0), 392, px(0), 498, MUTED, 1.5, [5,4])
    for y, name, n, row, ci, color in [
        (474,'Formal',299,formal['official_automated_judge'],formal['paired_95_ci_pp'],TEAL),
        (421,'Healthcare',130,healthcare['official_automated_judge'],healthcare['paired_95_ci_pp'],BLUE),
    ]:
        txt(c, f'{name} (n={n})', x, y-7, 19, INK)
        line(c, px(ci[0]), y, px(ci[1]), y, color, 5)
        line(c, px(ci[0]), y-8, px(ci[0]), y+8, color, 2)
        line(c, px(ci[1]), y-8, px(ci[1]), y+8, color, 2)
        c.setFillColor(color);c.circle(px(row['delta_pp']), y, 6, fill=1, stroke=0)
    for tick in [-5,0,10,20]:
        txt(c,str(tick),px(tick),371,15,MUTED,anchor='center')
    txt(c,'Difference in percentage points (95% paired CI)',x+COL,345,16,MUTED,anchor='right')
    health = healthcare['official_automated_judge']
    txt(c,f"Healthcare {health['raw']}/{health['n']} to {health['annotation']}/{health['n']}. Its CI includes zero.",
        x,318,19,ORANGE,True,maxw=COL)
    txt(c,'Calendar-only check (both answers parse)',x,284,18,MUTED)
    txt(c,'Formal 23/63 to 36/63',x,255,21,TEAL,True)
    txt(c,'Health 9/31 to 16/31',x+COL,255,21,BLUE,True,'right')
    txt(c,'Use E5 + dates; keep retrieval variants diagnostic.',x,210,22,TEAL,True,maxw=COL)
    txt(c,'Codex AI reviewed 69 formal cases; 9 unresolved. No human accuracy claim.',x,185,15,MUTED,maxw=COL)


def evidence(c, x, paired, formal, healthcare, dev):
    heading(c,x,1410,'3','Explain the failure')
    txt(c,'Backfill: ten slots, one swap, answer summaries',x,1347,21,MUTED,maxw=COL)
    top=1322
    top=case(c,x,top,paired['Finance/multi_hop/multi_hop_1'],
        'Evidence recovered','risk','deadline','2025-07-27','2025-07-18',
        'Direct Reporting deadline recovered at slot 8.',True,True)
    top=case(c,x,top,paired['Technology/multi_hop/multi_hop_13'],
        'Evidence displaced','order','conflict','duplicate, then replay','order omitted',
        'The only explicit ordering instruction leaves slot 7.',False)
    top=case(c,x,top,paired['Finance/multi_hop/multi_hop_17'],
        'Evidence present, still wrong','AML','schema','pilot flow','pilot flow',
        'Schema added at #10; the answer still says pilot flow.',False,True)
    assert top>560,top
    ci=dev['paired_bootstrap_95_pp']
    txt(c,f"Backfill primary: {dev['A_correct']}/{dev['n']} to {dev['C_correct']}/{dev['n']}; 95% CI [{ci[0]:+.2f}, {ci[1]:+.2f}] pp",
        x,584,18,MUTED,maxw=COL)
    forest(c,x,formal,healthcare)


def footer(c):
    line(c,EDGE,157,W-EDGE,157,LINE,2)
    txt(c,'SELECTED REFERENCES  |  numbering follows the report; clickable primary sources',EDGE,134,14,MUTED,True)
    papers={r['id']:r for r in js('docs/literature_sources.json')['references']}
    fw=(W-2*EDGE-152-GAP)/2
    for i,identifier in enumerate([1,4,5,6,7,8,9,10]):
        r=papers[identifier]
        para(c,f'[{identifier}] <link href="{r["url"]}" color="#5C7180">{r["poster_label"]}</link>',
            EDGE+(i//4)*(fw+GAP),115-(i%4)*23,fw,14,18,MUTED,min_y=19)
    qr=QrCodeWidget(REPO)
    x0,y0,x1,y1=qr.getBounds();size=100
    d=Drawing(size,size,transform=[size/(x1-x0),0,0,size/(y1-y0),0,0]);d.add(qr)
    renderPDF.draw(d,c,W-EDGE-109,36)
    c.linkURL(REPO,(W-EDGE-109,36,W-EDGE-9,136),relative=0,thickness=0)
    txt(c,'PRIVATE REPO',W-EDGE-59,20,13,MUTED,True,'center')


def render(path):
    formal,healthcare,rerank,speaker_case,dev,paired,example,trans=data()
    c=Canvas(str(path),pagesize=(W,H),pageCompression=1,invariant=1)
    c.setTitle('Evidence Selection and Date Grounding in Multi-Party Conversation Memory')
    c.setAuthor('Peidong Wang; Shing Yuet ZHANG; Qibo Cai')
    c.setSubject('AIAA4051 Project12: diagram-led paired evidence and date study')
    rect(c,0,H,W,H,BG,r=0)
    rect(c,0,H,W,230,NAVY,r=0)
    txt(c,'AIAA 4051 NLP  /  PROJECT 12',EDGE,H-37,20,HexColor('#B8D2DB'),True)
    txt(c,'PAIRED EXPERIMENT  /  LOCAL 4-BIT MODEL',W-EDGE,H-37,18,HexColor('#B8D2DB'),anchor='right')
    title='Evidence Selection and Date Grounding in Multi-Party Conversation Memory'
    title_size=min(53,(W-2*EDGE)/pdfmetrics.stringWidth(title,BOLD,1))
    txt(c,title,EDGE,H-99,title_size,white,True,maxw=W-2*EDGE+.1)
    score = formal['official_automated_judge']
    takeaway = (f"Same 10 messages. Adding dates raised the automated score from "
                f"{score['raw']}/{score['n']} to {score['annotation']}/{score['n']}.")
    txt(c,takeaway,EDGE,H-143,30,HexColor('#A8E4D6'),True,maxw=W-2*EDGE)
    txt(c,'Peidong Wang (50025488)   /   Shing Yuet ZHANG (50030108)   /   Qibo Cai (50026717)',EDGE,H-180,23,white)
    txt(c,'GroupMemBench  |  60,000 messages  |  128 development + 299 held-out questions  |  Separate Healthcare validation',EDGE,H-212,21,HexColor('#B8D2DB'),maxw=W-2*EDGE)
    problem(c,X[0]);retrieval(c,X[0],rerank,speaker_case)
    paired_method(c,X[1],example);outcome(c,X[1],formal,trans)
    evidence(c,X[2],paired,formal,healthcare,dev)
    footer(c)
    c.showPage();c.save()
    print(json.dumps({'poster':str(path),'diagram_sections':6,'paired_transitions':trans,'source_message':'Msg_17526','slots_verified':[8,7,10]}))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',nargs='?',type=Path,default=Path(__file__).with_name('POSTER_FINAL.pdf'))
    render(p.parse_args().output)
