#!/usr/bin/env python3
"""Render the Project 12 56 x 86 cm print poster from the verified project snapshots."""
import argparse
import json
import shutil
from pathlib import Path
from xml.sax.saxutils import escape

import reportlab
from reportlab.lib.colors import HexColor, white
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph
from reportlab.graphics import renderPDF
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing

ROOT = Path(__file__).resolve().parent
W, H = 560 * mm, 860 * mm
M, GAP = 48, 34
CW = (W - 2*M - GAP)/2
L, R = M, M + CW + GAP
NAVY = HexColor("#092F68")
BLUE = HexColor("#2D6BB9")
TEAL = HexColor("#168176")
ORANGE = HexColor("#B05D36")
INK = HexColor("#172A3E")
GREY = HexColor("#5C6A78")
RULE = HexColor("#CCD7E3")
PALE = HexColor("#EDF3FA")
MINT = HexColor("#EAF5F1")
SAND = HexColor("#FBF1E9")
REPO = "https://github.com/PeiQi302035/aiaa4051-project12"
FORMAL_ARCHIVE = ROOT.parent / "results/final_eval299_20261119_210500"
CASE_REVIEW = REPO + "/blob/12ae998116669d4a89e17b265f7cb182e8efcc33/reports/defense_20261120/reliability/AI_REVIEW_TABLE.md"
RERANK_CASES = REPO + "/blob/12ae998116669d4a89e17b265f7cb182e8efcc33/results/soft_rerank_20261118/analysis/review_cases.json"

fonts = Path(reportlab.__file__).parent / "fonts"
pdfmetrics.registerFont(TTFont("Body", str(fonts/"Vera.ttf")))
pdfmetrics.registerFont(TTFont("Bold", str(fonts/"VeraBd.ttf")))
pdfmetrics.registerFontFamily("Body",normal="Body",bold="Bold",italic="Body",boldItalic="Bold")


def load(name):
    return json.loads((ROOT/name).read_text(encoding="utf-8"))


def text(c, s, x, y, size=22, color=INK, bold=False, align="left", width=None):
    font = "Bold" if bold else "Body"
    assert all(ord(ch) in pdfmetrics.getFont(font).face.charWidths or ch.isspace() for ch in s), s
    if width is not None:
        assert pdfmetrics.stringWidth(s,font,size) <= width + .1, ("width",s,width)
    c.setFillColor(color); c.setFont(font,size)
    fn = {"left":c.drawString,"center":c.drawCentredString,"right":c.drawRightString}[align]
    fn(x,H-y-size,s)


def para(c, s, x, y, width, size=22, leading=30, color=INK, bottom=None, align=TA_LEFT):
    p=Paragraph(s,ParagraphStyle("body",fontName="Body",fontSize=size,leading=leading,
                                 textColor=color,alignment=align))
    _, h=p.wrap(width,H)
    if bottom is not None:
        assert y+h <= bottom+.1, ("paragraph overflow",s,y+h,bottom)
    p.drawOn(c,x,H-y-h)
    return y+h


def box(c,x,y,w,h,fill=white,stroke=None,r=8):
    c.setFillColor(fill); c.setStrokeColor(stroke or fill)
    c.setLineWidth(1.2)
    c.roundRect(x,H-y-h,w,h,r,fill=1,stroke=bool(stroke))


def line(c,x1,y1,x2,y2,color=RULE,width=1):
    c.setStrokeColor(color); c.setLineWidth(width)
    c.line(x1,H-y1,x2,H-y2)


def arrow(c,x1,y1,x2,y2,color=GREY):
    import math
    line(c,x1,y1,x2,y2,color,2)
    angle=math.atan2(y2-y1,x2-x1)
    p=c.beginPath(); p.moveTo(x2,H-y2)
    for turn in [-.5,.5]:
        p.lineTo(x2-10*math.cos(angle+turn),H-y2+10*math.sin(angle+turn))
    p.close(); c.setFillColor(color); c.drawPath(p,fill=1,stroke=0)


def section(c,title,x,y,w):
    box(c,x,y,w,43,NAVY,r=0)
    text(c,title,x+w/2,y+6,25,white,True,"center",w-20)


def header(c, formal):
    box(c,0,0,W,250,NAVY,r=0)
    text(c,'HKUST(GZ)  |  AIAA 4051 NLP',M,23,19,white,True)
    text(c,'PROJECT 12  /  GROUPMEMBENCH',W-M,23,19,white,True,'right')
    text(c,'Evidence Selection and Date Grounding',W/2,68,52,white,True,'center',W-2*M)
    text(c,'in Multi-Party Conversation Memory',W/2,132,46,white,True,'center',W-2*M)
    text(c,'Peidong Wang (50025488)   |   Shing Yuet ZHANG (50030108)   |   Qibo Cai (50026717)',
         W/2,210,20,white,False,'center',W-2*M)

    score = formal['official_automated_judge']
    lo, hi = formal['paired_95_ci_pp']
    types = formal['automated_by_type']
    main_w = CW - 80
    gap = 18
    type_w = (W - 2*M - main_w - 2*gap)/2
    box(c,M,266,main_w,127,MINT,r=9)
    text(c,'HELD-OUT 299  |  E5 RAW TO E5 + DATES',M+18,277,18,TEAL,True,width=main_w-36)
    text(c,f"{score['raw']} / {score['n']} to {score['annotation']} / {score['n']}",
         M+18,306,41,TEAL,True,width=main_w-36)
    text(c,f"{score['delta_pp']:+.2f} pp  |  paired 95% CI [{lo:.2f}, {hi:.2f}]  |  automated judge [9]",
         M+18,363,16,INK,width=main_w-36)
    for i, (key, label, tone, fill) in enumerate([
        ('temporal','TEMPORAL',TEAL,MINT),
        ('abstention','ABSTENTION',ORANGE,SAND),
    ]):
        x = M + main_w + gap + i*(type_w+gap)
        row = types[key]
        delta = 100*(row['annotation']-row['raw'])/row['n']
        box(c,x,266,type_w,127,fill,r=9)
        text(c,label,x+17,277,18,tone,True,width=type_w-34)
        text(c,f"{row['raw']} / {row['n']} to {row['annotation']} / {row['n']}",
             x+17,313,28,tone,True,width=type_w-34)
        text(c,f'{delta:+.1f} pp  |  held-out subgroup',x+17,363,16,INK,width=type_w-34)


def framing(c):
    box(c,M,418,W-2*M,87,PALE,r=9)
    text(c,'TASK  Answer questions from group history, or abstain when evidence is insufficient [1].',
         M+20,429,23,NAVY,True,width=W-2*M-40)
    text(c,'60,000 Finance and Technology messages  |  Disjoint dev/held-out questions, shared corpora  |  Local 4-bit Qwen3-4B answers and judges [10]',
         M+20,468,16,GREY,width=W-2*M-40)


def methodology(c):
    section(c,'RQ1  Metadata reranking | Dev128',L,527,CW)
    section(c,'RQ2  Date annotation | Held-out 299',R,527,CW)
    text(c,'Does metadata improve evidence selection?',L+16,586,22,BLUE,True,width=CW-32)
    text(c,'Do explicit dates help with fixed evidence?',R+16,586,22,TEAL,True,width=CW-32)
    box(c,L,628,CW,278,PALE,RULE,r=12)
    box(c,R,628,CW,278,MINT,RULE,r=12)

    box(c,L+22,650,221,64,white,BLUE)
    text(c,'BM25 [4] + E5 [5]',L+132.5,666,20,BLUE,True,'center',205)
    arrow(c,L+248,682,L+303,682,BLUE)
    pool_x = L+310
    pool_w = CW-332
    box(c,pool_x,650,pool_w,64,white,BLUE)
    for row in range(2):
        for col in range(5):
            box(c,pool_x+17+col*12,670+row*12,8,8,BLUE,r=1)
    text(c,'Shared pool of 100',pool_x+88,665,21,NAVY,True,width=pool_w-100)

    center = pool_x+pool_w/2
    line(c,center,714,center,731,BLUE,2)
    for x,tone,title,sub in [
        (L+22,BLUE,'Matched fusion','RRF [6] and redundancy penalty'),
        (L+CW/2+11,TEAL,'Full metadata','Same score plus metadata cues')]:
        w = CW/2-33
        line(c,center,731,x+w/2,731,tone,2)
        arrow(c,x+w/2,731,x+w/2,745,tone)
        box(c,x,748,w,82,white,tone)
        text(c,title,x+w/2,756,23,tone,True,'center',w-16)
        text(c,sub,x+w/2,795,16,INK,False,'center',w-16)
    text(c,'Each arm selects 10 messages with a 0.10 Jaccard penalty.',L+22,844,18,INK,width=CW-44)
    text(c,'Weights: group .10, phase .25, speaker .15, responsibility .15.',L+22,875,16,GREY,width=CW-44)

    box(c,R+22,650,CW-44,64,white,TEAL)
    text(c,'E5 retrieves once',R+CW/2,656,23,TEAL,True,'center',CW-62)
    text(c,'Same ordered Top 10 on 299 / 299 pairs',R+CW/2,685,18,INK,False,'center',CW-62)
    middle = R+CW/2
    line(c,middle,714,middle,731,TEAL,2)
    for x,tone,title,sub in [
        (R+22,BLUE,'E5 raw','Original message text'),
        (R+CW/2+11,TEAL,'E5 + dates','Text with inline absolute dates')]:
        w = CW/2-33
        line(c,middle,731,x+w/2,731,tone,2)
        arrow(c,x+w/2,731,x+w/2,745,tone)
        box(c,x,748,w,82,white,tone)
        text(c,title,x+w/2,756,23,tone,True,'center',w-16)
        text(c,sub,x+w/2,795,16,INK,False,'center',w-16)
    text(c,'By weekday: offset = (target weekday - post weekday) mod 7 [7].',
         R+22,844,17,INK,width=CW-44)
    text(c,'Today and tomorrow use offsets 0 and 1. Prompts and settings stay fixed.',
         R+22,875,16,GREY,width=CW-44)


def selection_results(c, rr):
    text(c,'Development results',L+2,929,27,NAVY,True)
    text(c,'Automated correctness',L+CW-2,939,16,GREY,False,'right')
    start = L+220
    chart_w = CW-338
    n = rr['questions']
    for tick in (0,10,20,30,40,50):
        x = start+tick/50*chart_w
        line(c,x,978,x,1135,RULE)
        text(c,str(tick),x,1140,14,GREY,False,'center')
    for i,(label,key) in enumerate([
        ('BM25','bm25'),('E5','dense'),('Matched fusion','fusion'),('Full metadata','full')]):
        y = 980+39*i
        value = rr['methods'][key]['correct']
        tone = TEAL if key=='full' else BLUE
        text(c,label,L+2,y+1,20,INK,width=208)
        box(c,start,y+2,chart_w*value/50,27,tone,r=0)
        text(c,f'{value} / {n}',L+CW-2,y,23,tone,True,'right')

    gains, losses = (rr['full_vs']['fusion'][key] for key in ('full_only','other_only'))
    box(c,L,1174,CW,116,SAND,r=8)
    text(c,'Same score as matched fusion',L+19,1183,24,ORANGE,True,width=CW-38)
    text(c,f'{gains} gains and {losses} losses on the same development questions.',L+19,1217,18,INK,width=CW-38)
    para(c,'<b>Msg_18926</b> rose from rank 7 to 3 with the July 5 mapping request, and the model returned July 25, '
         f'the date of a separate requirements request (<link href="{RERANK_CASES}" color="#2D6BB9">Msg_21852</link>).',
         L+19,1243,CW-38,16,20,bottom=1285)
    ablations = rr['methods']
    text(c,f"Correct out of {n} after dropping person / group / group and phase: "
         f"{ablations['no_person']['correct']} / {ablations['no_group']['correct']} / {ablations['no_scope']['correct']}",
         L+2,1298,15,GREY,width=CW-4)

    text(c,'One recovery on a speaker-sensitive question',L+2,1320,23,NAVY,True,width=CW-4)
    text(c,'User_9 asks what is blocking Review Engine Implementation.',L+2,1356,17,INK,width=CW-4)
    w = (CW-18)/2
    for x,tone,fill,label,source,answer in [
        (L,ORANGE,SAND,'MATCHED FUSION','User_4 / Msg_17520 / rank 5','Security stamp'),
        (L+w+18,TEAL,MINT,'FULL METADATA','User_9 / Msg_9070 / rank 7','Platform alignment on access patterns')]:
        box(c,x,1388,w,123,fill,r=8)
        text(c,label,x+13,1400,15,tone,True,width=w-26)
        text(c,source,x+13,1428,15,GREY,width=w-26)
        para(c,answer,x+13,1453,w-26,22,24,tone,bottom=1506)
    text(c,'Msg_9070 matches the requested speaker and phase.',L+2,1519,17,GREY,width=CW-4)


def date_results(c, ev, formal, calendar, health):
    text(c,'Held-out E5 results',R+2,929,27,NAVY,True)
    text(c,'Paired automated outcomes',R+CW-2,939,16,GREY,False,'right')
    counts = formal['official_automated_judge']
    gap = 10
    w = (CW-3*gap)/4
    for i,(key,label,tone,fill) in enumerate([
        ('annotation_only','gained',TEAL,MINT),('raw_only','lost',ORANGE,SAND),
        ('both_correct','stayed correct',BLUE,PALE),('both_wrong','stayed wrong',GREY,PALE)]):
        x = R+i*(w+gap)
        box(c,x,978,w,83,fill,r=8)
        text(c,str(counts[key]),x+w/2,984,33,tone,True,'center',w-12)
        text(c,label,x+w/2,1028,16,INK,False,'center',w-12)

    text(c,'Exact calendar matches',R+2,1090,23,NAVY,True)
    box(c,R,1125,CW,132,MINT,r=8)
    formal_calendar = calendar['formal']
    text(c,'All eligible single-date questions',R+18,1140,18,INK,width=CW*.61)
    text(c,'Both saved answers parse as dates',R+18,1177,18,INK,width=CW*.61)
    for y,key in ((1135,'primary'),(1172,'both_answers_parse')):
        score = formal_calendar[key]
        text(c,f"{score['raw']} to {score['annotation']} / {score['n']}",R+CW-18,y,23,TEAL,True,'right')
    text(c,'Reference-based date matching; the both-parse subset is diagnostic.',
         R+18,1223,16,GREY,width=CW-36)

    cost = ev['resource_costs']
    raw, annotated = (cost[key] for key in ('dense','dense_inline'))
    tokens = 100*(annotated['logical_input_tokens']/raw['logical_input_tokens']-1)
    minutes = annotated['logical_minutes']-raw['logical_minutes']
    box(c,R,1275,CW,108,PALE,r=8)
    text(c,f'E5 + dates cost  |  {tokens:+.2f}% input tokens  |  0 extra logical calls',
         R+18,1288,19,NAVY,True,width=CW-36)
    text(c,f"{minutes:+.2f} logical min  |  {annotated['peak_mlx_gib']:.3f} GiB peak MLX allocation in both arms",
         R+18,1327,17,INK,width=CW-36)
    text(c,'Apple M5, 16 GiB  |  Logical time includes reused requests.',R+18,1353,15,GREY,width=CW-36)

    text(c,'Additional comparisons',R+2,1414,22,NAVY,True)
    summary = health['official_automated_judge']
    lo,hi = health['paired_95_ci_pp']
    text(c,f"Healthcare: {summary['raw']} to {summary['annotation']} / {summary['n']}; 95% CI [{lo:.2f}, {hi:.2f}] pp.",
         R+2,1449,17,INK,width=CW-4)
    text(c,'Other frozen retrieval variant, reply/date: 81 to 107 / 299 with dates.',
         R+2,1481,17,INK,width=CW-4)
    text(c,'Automated scores use the same model for generation and judging.',
         R+2,1519,16,GREY,width=CW-4)


DATE_CASES = (
    ('Finance/temporal/temporal_8','Msg_17526','A deadline the evidence gives',
     'When was the Procurement deadline?',
     '@Procurement: finalize the vendor-sourced pack', 'by Tuesday EOD', 'by Tuesday (2025-07-29) EOD',
     'July 29 is the deadline for the requested action. The raw answer gave the July 27 posting date.',
     True),
    ('Finance/abstention/abstention_37','Msg_23136','A timestamp the evidence lacks',
     'What was the exact timestamp of the ESG interpretation stamp?',
     'Legal should post the exact timestamp in-thread', 'today', 'today (2025-07-17)',
     'July 17 is when Legal was asked to post the timestamp. The actual timestamp is still missing, so abstention is supported.',
     False),
)


def date_cases(c):
    uids = {case[0] for case in DATE_CASES}
    records = {}
    for name in ('qa_dense','qa_dense_inline','retrieval_dense','retrieval_dense_inline'):
        with (FORMAL_ARCHIVE/f'{name}.jsonl').open(encoding='utf-8') as rows:
            records[name] = {row['uid']: row for row in map(json.loads, rows) if row['uid'] in uids}

    section(c,'RQ2 case study | When does an explicit date answer the question?',M,1562,W-2*M)
    para(c,f'Each pair uses the same ordered messages. The excerpts and answers come from saved outputs. '
         f'<link href="{CASE_REVIEW}" color="#2D6BB9">AI evidence review</link> agrees with the automated verdicts.',
         M+2,1620,W-2*M-4,18,23,bottom=1648)

    for x,(uid,mid,title,question,lead,raw_phrase,inline_phrase,explanation,gained) in zip((L,R),DATE_CASES):
        before, after = (records[name][uid] for name in ('qa_dense','qa_dense_inline'))
        raw, inline = (next(msg for msg in records[name][uid]['retrieved'] if msg['msg_node']==mid)
                       for name in ('retrieval_dense','retrieval_dense_inline'))
        assert before['retrieved_ids']==after['retrieved_ids'] and raw['rank']==inline['rank']
        assert lead in raw['formatted_passage'] and raw_phrase in raw['formatted_passage']
        assert inline_phrase in inline['formatted_passage']
        assert (before['correct'],after['correct'])==(not gained,gained)
        tone,fill = (TEAL,MINT) if gained else (ORANGE,SAND)
        stamp = raw['formatted_passage'].split('timestamp=',1)[1].split(' / ',1)[0].replace('T',' ')

        box(c,x,1662,CW,526,fill,r=12)
        text(c,title,x+20,1678,28,tone,True,width=CW-40)
        para(c,f'<b>{escape(question)}</b>',x+20,1724,CW-40,23,27,bottom=1780)
        text(c,f'{mid}  |  rank {raw["rank"]}  |  posted {stamp}',x+20,1793,17,GREY,width=CW-40)
        para(c,f'&quot;{escape(lead)} ... <b>{escape(raw_phrase)}</b>&quot;',
             x+20,1825,CW-40,23,27,bottom=1880)
        box(c,x+20,1891,CW-40,47,white,r=6)
        text(c,'INLINE DATE',x+32,1904,15,tone,True,width=143)
        text(c,inline_phrase,x+178,1898,23,INK,True,width=CW-201)
        for y,label,row in ((1953,'E5 raw',before),(2023,'E5 + dates',after)):
            verdict = 'correct' if row['correct'] else 'incorrect'
            color = TEAL if row['correct'] else ORANGE
            text(c,label,x+20,y,18,NAVY,True,width=137)
            text(c,verdict,x+20,y+25,16,color,width=137)
            para(c,f'&quot;{escape(row["judge_input_answer"])}&quot;',x+166,y,CW-186,19,23,bottom=y+61)
            line(c,x+20,y+63,x+CW-20,y+63)
        para(c,explanation,x+20,2100,CW-40,19,24,bottom=2178)


def footer(c,lit):
    box(c,M,2207,W-2*M,81,NAVY,r=0)
    text(c,"Date grounding helps when the evidence supports the requested event.",
         W/2,2217,27,white,True,"center",W-2*M-26)
    text(c,"A date on a request to supply a value is evidence about the request.",
         W/2,2258,19,white,False,"center",W-2*M-26)
    refs={r["id"]:r for r in lit["references"]}
    text(c,"SELECTED REFERENCES  /  numbering follows the report",M,2297,12,GREY,True)
    width=(W-2*M-116-26)/2
    for i,n in enumerate([1,4,5,6,7,8,9,10]):
        r=refs[n]
        # Concise source labels maintain the report's citation numbering.
        label={1:"Yang et al. (2026). GroupMemBench.",4:"Robertson & Zaragoza (2009). BM25 and Beyond.",
               5:"Wang et al. (2022). E5 text embeddings.",6:"Cormack et al. (2009). Reciprocal Rank Fusion.",
               7:"Chang & Manning (2012). SUTime.",8:"Liu et al. (2024). Lost in the Middle.",
               9:"Zheng et al. (2023). LLM-as-a-Judge.",10:"Yang et al. (2025). Qwen3 Technical Report."}[n]
        para(c,f'[{n}] <link href="{r["url"]}" color="#5C6A78">{label}</link>',
             M+(i//4)*(width+26),2317+(i%4)*15,width,13,15,GREY,bottom=2379)
    qr=QrCodeWidget(REPO); x0,y0,x1,y1=qr.getBounds(); size=72
    drawing=Drawing(size,size,transform=[size/(x1-x0),0,0,size/(y1-y0),0,0]);drawing.add(qr)
    renderPDF.draw(drawing,c,W-M-82,H-2303-size)
    c.linkURL(REPO,(W-M-82,H-2303-size,W-M-10,H-2303),relative=0,thickness=0)
    text(c,"PRIVATE REPO",W-M-46,2378-11,9,GREY,True,"center")


def render(path):
    snapshot=load("POSTER_DATA.json")
    formal,health,rr,*_=snapshot["data"]
    ev=load("VERIFIED_EVIDENCE.json")
    calendar=load("CALENDAR_VERIFICATION.json")["datasets"]
    assert ev["formal_correct"]=={"dense":84,"dense_inline":111,"reply_phase_action_date":81,"reply_phase_action_date_inline":107}
    assert ev["identical_ordered_top10_pairs"]==299
    assert (calendar["formal"]["primary"]["n"],calendar["healthcare"]["primary"]["n"])==(94,51)
    types = formal['automated_by_type'].values()
    assert [sum(row[k] for row in types) for k in ('n','raw','annotation')]==[299,84,111]
    c=Canvas(str(path),pagesize=(W,H),pageCompression=1,invariant=1)
    c.setTitle("Evidence Selection and Date Grounding in Multi-Party Conversation Memory")
    c.setAuthor("Peidong Wang; Shing Yuet ZHANG; Qibo Cai")
    c.setSubject("AIAA 4051 Project 12; 56 x 86 cm portrait research poster")
    header(c,formal)
    framing(c)
    methodology(c)
    selection_results(c,rr)
    date_results(c,ev,formal,calendar,health)
    date_cases(c)
    footer(c,snapshot["literature"])
    c.showPage();c.save()
    print(json.dumps({"poster":str(path),"format":"56 x 86 cm portrait","size_mm":[560,860],
                      "formal_correct":ev["formal_correct"],"fixed_context_pairs":299}))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",nargs="?",type=Path,default=ROOT/"POSTER_FINAL.pdf")
    output = parser.parse_args().output
    render(output)
    if output.resolve() == (ROOT / "POSTER_FINAL.pdf").resolve():
        print_copy = ROOT / "print" / "poster.pdf"
        print_copy.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(output, print_copy)
