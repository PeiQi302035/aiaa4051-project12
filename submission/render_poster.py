#!/usr/bin/env python3
"""Render the Project 12 56 x 86 cm print poster from the verified project snapshots."""
import argparse
import json
import shutil
from pathlib import Path

import reportlab
from reportlab.lib.colors import HexColor, white
from reportlab.lib.enums import TA_LEFT, TA_CENTER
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
INTRO_SHIFT = 140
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


def stage(c,x,y,n,title,tone,fill):
    box(c,x,y,CW,122,fill,RULE)
    box(c,x,y,77,122,tone,r=0)
    text(c,str(n),x+38.5,y+26,34,white,True,"center")
    text(c,"STEP",x+38.5,y+69,14,white,True,"center")
    text(c,title,x+95,y+12,23,tone,True,width=CW-112)
    return x+95


def dot(c,x,y,r,color,stroke=None):
    c.setFillColor(color); c.setStrokeColor(stroke or color)
    c.setLineWidth(2); c.circle(x,H-y,r,fill=1,stroke=bool(stroke))


def avatar(c,x,y,tone):
    dot(c,x,y,27,tone)
    dot(c,x,y-8,8,white)
    box(c,x-15,y+3,30,17,white,r=8)


def document_stack(c,x,y,label,tone):
    for offset in [12,6,0]:
        box(c,x+offset,y-offset,78,100,white,tone,r=4)
    for i,w in enumerate([46,54,33,46,29]):
        line(c,x+12,y+19+i*14,x+12+w,y+19+i*14,tone,3)
    text(c,label,x+45,y+111,20,tone,True,'center')


def message_grid(c,x,y,cols,rows,cell,gap,tone,height=None):
    height=cell if height is None else height
    for r in range(rows):
        for k in range(cols):
            box(c,x+k*(cell+gap),y+r*(height+gap),cell,height,tone,r=2)


def calendar_day(c,x,y,day,date,tone,fill):
    box(c,x,y,104,134,fill,tone,r=7)
    box(c,x,y,104,30,tone,r=0)
    for bx in [x+24,x+80]:
        line(c,bx,y-6,bx,y+9,tone,4)
    text(c,day,x+52,y+5,17,white,True,'center')
    text(c,str(date),x+52,y+47,43,tone,True,'center')
    text(c,'JUL 2025',x+52,y+107,13,GREY,False,'center')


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
    section(c,'Motivation: Who Said What, and When?',M,275,W-2*M)
    text(c,'A SPEAKER-SENSITIVE CASE',L+5,333,20,NAVY,True)
    avatar(c,L+59,400,NAVY)
    box(c,L+112,365,CW-156,82,PALE,RULE,r=12)
    text(c,'QUERY / User_9 / shortened',L+130,376,13,GREY,True)
    text(c,'Which item is blocking my work?',L+130,403,21,INK,True,width=CW-192)
    center=L+112+(CW-156)/2
    line(c,center,448,center,462,NAVY,2)
    for x,tone in [(L+CW*.25,ORANGE),(L+CW*.75,TEAL)]:
        line(c,center,462,x,462,tone,2)
        arrow(c,x,462,x,473,tone)
        avatar(c,x,501,tone)
    inset=14; gap=32; w=(CW-gap-2*inset)/2
    for x,tone,fill,user,answer,phase in [
        (L+inset,ORANGE,SAND,'User_4 / Msg_17520','Security stamp','Define Requirements'),
        (L+inset+w+gap,TEAL,MINT,'User_9 / Msg_9070','Platform alignment on access patterns','Review Engine Implementation')]:
        box(c,x,536,w,104,fill,tone,r=10)
        text(c,user,x+13,547,17,tone,True,width=w-26)
        para(c,answer,x+13,574,w-26,19,23,tone,bottom=621)
        text(c,phase,x+13,623,12,GREY,width=w-26)
    text(c,'Fusion: wrong speaker and phase  |  Full: both cues, rank 7',L+14,647,16,GREY,width=CW-28)

    text(c,'TASK: Answer from group history, or abstain [1].',R+5,333,19,NAVY,True,width=CW-10)
    gap=24; w=(CW-gap)/2
    for x,tone,fill,num,title,question in [
        (R,BLUE,PALE,'1','Find the right<br/>evidence','Do speaker, group and phase cues beat content fusion?'),
        (R+w+gap,TEAL,MINT,'2','Interpret fixed<br/>evidence','Do dates help with the same ten messages in the same order?')]:
        box(c,x,370,w,215,fill,r=12)
        dot(c,x+w/2,410,24,tone)
        text(c,num,x+w/2,392,31,white,True,'center')
        para(c,'<b>'+title+'</b>',x+17,445,w-34,23,27,tone,bottom=500,align=TA_CENTER)
        para(c,question,x+22,511,w-44,18,23,INK,bottom=581,align=TA_CENTER)
    for x,y,num,label in [(R+8,602,'60,000','messages'),(R+CW/2+10,602,'128','dev questions'),
                          (R+8,634,'299','held out'),(R+CW/2+10,634,'130','Healthcare')]:
        text(c,num,x,y,23,NAVY,True)
        label_x=x+(105 if num=='60,000' else 62)
        text(c,label,label_x,y+5,16,GREY)
    text(c,'No question overlap; shared corpora.  4-bit Qwen3-4B answers and judges [10]; fixed prompts, seeds, budgets; T = 0.2.',
         W/2,665,16,GREY,False,'center',W-2*M)


def methodology(c):
    section(c,'Methodology: Two Controlled Comparisons',M,701,W-2*M)
    text(c,'RQ1  Dev128 metadata reranking',L+CW/2,757,25,BLUE,True,'center',CW)
    text(c,'RQ2  Held-out 299 date annotation',R+CW/2,757,24,TEAL,True,'center',CW)
    box(c,L,800,CW,509,PALE,RULE,r=12)
    box(c,R,800,CW,509,MINT,RULE,r=12)

    document_stack(c,L+39,842,'BM25 [4]',BLUE)
    document_stack(c,L+214,842,'E5 [5]',TEAL)
    text(c,'+',L+178,880,29,NAVY,True,'center')
    arrow(c,L+320,898,L+440,898,NAVY)
    message_grid(c,L+474,843,10,10,10,2,BLUE)
    text(c,'100 candidates',L+533,812,19,NAVY,True,'center')
    mid=L+533
    line(c,mid,965,mid,995,BLUE,2)
    for x,tone,title,sub in [
        (L+20,BLUE,'Matched fusion','RRF [6] - redundancy'),
        (L+CW/2+15,TEAL,'Full metadata','RRF + cues - redundancy')]:
        w=CW/2-35
        line(c,mid,995,x+w/2,995,tone,2)
        arrow(c,x+w/2,995,x+w/2,1012,tone)
        box(c,x,1014,w,98,white,tone,r=10)
        text(c,title,x+w/2,1033,23,tone,True,'center',w-16)
        text(c,sub,x+w/2,1076,16,GREY,False,'center',w-16)
        arrow(c,x+w/2,1114,x+w/2,1134,tone)
        message_grid(c,x+(w-150)/2,1139,5,2,26,5,tone)
        text(c,'10 selected messages',x+w/2,1208,18,tone,True,'center')
    text(c,'Same pool + 0.10 Jaccard penalty; then answer QA.',L+CW/2,1233,18,INK,False,'center',CW-20)
    text(c,'Metadata: group .10 / phase .25 / speaker .15',L+CW/2,1260,16,GREY,False,'center',CW-20)
    text(c,'Responsibility .15; weights are heuristic.',L+CW/2,1282,15,GREY,False,'center',CW-20)

    text(c,'E5 once: same ordered Top 10 on 299 / 299 pairs',R+CW/2,812,19,TEAL,True,'center',CW-20)
    gx=R+(CW-150)/2
    message_grid(c,gx,847,5,2,26,5,TEAL)
    line(c,R+CW/2,907,R+CW/2,918,TEAL,2)
    for x,tone,label,detail in [
        (R+20,BLUE,'RAW CONTEXT','by Tuesday EOD'),
        (R+CW/2+15,TEAL,'ANNOTATED CONTEXT','by Tuesday EOD<br/><b>(2025-07-29)</b>')]:
        w=CW/2-35
        line(c,R+CW/2,918,x+w/2,918,tone,2)
        arrow(c,x+w/2,918,x+w/2,934,tone)
        box(c,x,936,w,85,white,tone,r=9)
        text(c,label,x+14,946,13,tone,True)
        para(c,detail,x+14,974,w-28,18,21,bottom=1017)
    text(c,'Msg_17526: post on Sunday; deadline by Tuesday',R+CW/2,1034,17,INK,True,'center',CW-20)
    xs=[R+70,R+CW/2-52,R+CW-174]
    for x,day,date,tone in [(xs[0],'SUN',27,BLUE),(xs[1],'MON',28,GREY),(xs[2],'TUE',29,TEAL)]:
        calendar_day(c,x,1070,day,date,tone,white)
    for x1,x2 in zip(xs,xs[1:]):
        arrow(c,x1+114,1144,x2-10,1144,TEAL)
        text(c,'+1 day',(x1+104+x2)/2,1118,13,TEAL,True,'center')
    text(c,'k = (target weekday - post weekday) mod 7',R+CW/2,1220,18,INK,True,'center',CW-20)
    text(c,'k in {0,...,6}; valid posting anchor required [7].',R+CW/2,1248,16,GREY,False,'center',CW-20)
    text(c,'Raw answer: Jul 27',R+18,1282,19,ORANGE,True)
    arrow(c,R+CW*.48,1295,R+CW*.55,1295,TEAL)
    text(c,'With dates: Jul 29',R+CW-18,1282,19,TEAL,True,'right')


def results(c,ev,formal,rr):
    section(c,'Results & Computational Efficiency',M,1303+INTRO_SHIFT,W-2*M)
    text(c,'RQ2  Four frozen held-out conditions',L,1495,22,NAVY,True,width=CW)
    labelw=200; start=L+labelw; chartw=CW-labelw-118
    for tick in [0,10,20,30,40]:
        x=start+tick/40*chartw
        line(c,x,1538,x,1658,RULE)
        text(c,str(tick),x,1662,14,GREY,False,'center')
    for i,(label,key,color) in enumerate([
        ('E5 raw','dense',BLUE),('E5 + dates','dense_inline',TEAL),
        ('Reply/date raw','reply_phase_action_date',BLUE),
        ('Reply/date + dates','reply_phase_action_date_inline',TEAL)]):
        y=1540+i*29
        score=100*ev['formal_correct'][key]/299
        text(c,label,L,y,18,INK,key=='dense_inline',width=labelw-9)
        box(c,start,y+1,score/40*chartw,26,color,r=0)
        text(c,f'{score:.2f}%',L+CW,y,20,color,True,'right')
    text(c,'Automated correctness (%)',start+chartw/2,1678,14,GREY,False,'center')
    text(c,'Reply/date is a separate retrieval variant.',L,1695,15,GREY,width=CW)
    # A categorical 2x2 count matrix: area is not proportional to the counts.
    table=L+280; cell=(CW-280-12)/2
    text(c,'E5 PAIRED OUTCOMES',L,1712,14,NAVY,True)
    text(c,'After: correct',table+cell/2,1710,15,GREY,False,'center')
    text(c,'After: incorrect',table+cell+12+cell/2,1710,15,GREY,False,'center')
    text(c,'Raw correct',L+5,1743,17,INK)
    text(c,'Raw incorrect',L+5,1799,17,INK)
    counts=formal['official_automated_judge']
    for x,y,value,label,tone,fill in [
        (table,1735,counts['both_correct'],'stay correct',BLUE,PALE),
        (table+cell+12,1735,counts['raw_only'],'losses',ORANGE,SAND),
        (table,1789,counts['annotation_only'],'gains',TEAL,MINT),
        (table+cell+12,1789,counts['both_wrong'],'stay incorrect',GREY,PALE)]:
        box(c,x,y,cell,48,fill,r=5)
        text(c,str(value),x+cell/2,y+1,25,tone,True,'center')
        text(c,label,x+cell/2,y+31,12,tone,False,'center')

    text(c,'RQ1  Dev128 metadata reranking',R,1495,22,NAVY,True,width=CW)
    bx=R+196; bw=CW-196-112
    for tick in [0,10,20,30,40,50]:
        x=bx+tick/50*bw
        line(c,x,1538,x,1658,RULE)
        text(c,str(tick),x,1662,13,GREY,False,'center')
    for i,(label,key) in enumerate([('BM25','bm25'),('E5','dense'),('Matched fusion','fusion'),('Full metadata','full')]):
        y=1540+29*i; value=rr['methods'][key]['correct']
        color=TEAL if key=='full' else BLUE
        text(c,label,R,y,19,INK,width=188)
        box(c,bx,y+1,bw*value/50,25,color,r=0)
        text(c,f'{value} / 128',R+CW,y,19,color,True,'right')
    text(c,'Correct answers (count)',bx+bw/2,1678,14,GREY,False,'center')
    text(c,'No net gain: 4 gains, 4 losses vs. fusion.',R+5,1699,20,ORANGE,True,width=CW-10)
    text(c,'Ablations: -person 41 / -group 40 / -group & phase 41',R+5,1723,16,GREY,width=CW-10)
    box(c,R,1748,CW,89,PALE,r=5)
    cost=ev['resource_costs']
    token_increase=(cost['dense_inline']['logical_input_tokens']/cost['dense']['logical_input_tokens']-1)*100
    text(c,f'+{token_increase:.2f}%',R+18,1754,25,TEAL,True)
    text(c,'E5 + dates input tokens',R+18,1783,14,GREY)
    text(c,'0',R+CW*.48,1754,25,TEAL,True,'center')
    text(c,'extra logical model calls',R+CW*.48,1783,14,GREY,False,'center')
    text(c,'2.817 GiB',R+CW-18,1754,25,NAVY,True,'right')
    text(c,'peak model allocation',R+CW-18,1783,14,GREY,False,'right')
    line(c,R+18,1801,R+CW-18,1801)
    text(c,'+1.24 logical minutes (includes reused requests)  |  Apple M5, 16 GiB',
         R+18,1808,15,INK,width=CW-36)


def cases(c,calendar,formal,health):
    section(c,'Where Does Date Grounding Help?',L,1847,CW)
    section(c,'Transfer & Limits',R,1847,CW)
    text(c,'Held-out question types',L+4,1903,23,NAVY,True)
    dot(c,L+CW-188,1918,6,white,BLUE)
    text(c,'Raw',L+CW-174,1905,17,GREY)
    dot(c,L+CW-99,1918,6,TEAL)
    text(c,'+ dates',L+CW-85,1905,17,GREY)
    x0=L+206; width=CW-285
    for tick in [0,20,40,60]:
        x=x0+tick/60*width
        line(c,x,1970,x,2156,RULE)
        text(c,str(tick),x,1947,15,GREY,False,'center')
    text(c,'Change',L+CW,1947,14,GREY,True,'right')
    types=formal['automated_by_type']
    assert sum(row['n'] for row in types.values())==299
    assert sum(row['raw'] for row in types.values())==84
    assert sum(row['annotation'] for row in types.values())==111
    for i,(key,label) in enumerate([('multi_hop','Multi-hop'),('knowledge_update','Update'),
        ('temporal','Temporal'),('user_implicit','Implicit user'),
        ('term_ambiguity','Term ambiguity'),('abstention','Abstention')]):
        row=types[key]; y=1984+i*32
        raw=100*row['raw']/row['n']; after=100*row['annotation']/row['n']
        xr=x0+raw/60*width; xa=x0+after/60*width
        tone=TEAL if after>=raw else ORANGE
        text(c,f"{label} ({row['n']})",L+4,y-12,16,INK,width=193)
        line(c,xr,y,xa,y,tone,4)
        dot(c,xr,y,7,white,BLUE); dot(c,xa,y,5,TEAL)
        text(c,f'{after-raw:+.1f}',L+CW,y-12,17,tone,True,'right')
    text(c,'Automated correctness (%)  |  change in pp',x0+width/2,2161,15,GREY,False,'center')
    text(c,'Descriptive contrasts; no uniform gain across tasks.',L+4,2182,15,GREY,width=CW-8)

    text(c,'Healthcare: 40 / 130 to 50 / 130',R+5,1904,23,NAVY,True,width=CW-10)
    text(c,'+7.69 pp; 95% CI [-0.77, 16.15] includes zero.',R+5,1938,19,ORANGE,True,width=CW-10)
    lo,hi=health['paired_95_ci_pp']
    delta=health['official_automated_judge']['delta_pp']
    def pos(v): return R+60+(v+5)/25*(CW-100)
    line(c,pos(-5),1985,pos(20),1985,RULE,1.3)
    line(c,pos(0),1967,pos(0),1987,GREY,1.2)
    line(c,pos(lo),1978,pos(hi),1978,TEAL,4)
    for value in [lo,hi]: line(c,pos(value),1971,pos(value),1985,TEAL,2)
    dot(c,pos(delta),1978,6,TEAL)
    for tick in [-5,0,5,10,15,20]: text(c,str(tick),pos(tick),1991,12,GREY,False,'center')
    text(c,'pp',R+CW-4,1991,12,GREY,False,'right')
    text(c,'Calendar matches (raw to annotated)',R+5,2021,20,INK,True,width=CW-10)
    text(c,'ALL ELIGIBLE',R+CW*.57,2051,14,GREY,True,'right')
    text(c,'BOTH PARSE',R+CW-5,2051,14,GREY,True,'right')
    for y,label,key in [(2077,'Formal','formal'),(2107,'Healthcare','healthcare')]:
        a,b=calendar[key]['primary'],calendar[key]['both_answers_parse']
        text(c,label,R+5,y,19)
        text(c,f"{a['raw']} to {a['annotation']} / {a['n']}",R+CW*.57,y,19,TEAL,True,'right')
        text(c,f"{b['raw']} to {b['annotation']} / {b['n']}",R+CW-5,y,19,TEAL,True,'right')
    para(c,'Unparseable = no explicit match. Same-model grading and shared conversations limit validity; '
         'human accuracy is unmeasured. The speaker case is a local recovery, not an aggregate gain.',
         R+5,2140,CW-10,16,19,bottom=2200)


def footer(c,lit):
    box(c,M,2207,W-2*M,81,NAVY,r=0)
    text(c,"Date grounding helps interpretation; evidence sufficiency still matters.",
         W/2,2217,27,white,True,"center",W-2*M-26)
    text(c,"The right message, the right event and sufficient evidence still matter.",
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
    c=Canvas(str(path),pagesize=(W,H),pageCompression=1,invariant=1)
    c.setTitle("Evidence Selection and Date Grounding in Multi-Party Conversation Memory")
    c.setAuthor("Peidong Wang; Shing Yuet ZHANG; Qibo Cai")
    c.setSubject("AIAA 4051 Project 12; 56 x 86 cm portrait research poster")
    header(c,formal)
    c.saveState();c.translate(0,-INTRO_SHIFT)
    framing(c);methodology(c)
    c.restoreState()
    # The lower panels keep their original spacing below the compact results section.
    c.saveState();c.translate(0,-30)
    results(c,ev,formal,rr)
    cases(c,calendar,formal,health);footer(c,snapshot["literature"])
    c.restoreState()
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
