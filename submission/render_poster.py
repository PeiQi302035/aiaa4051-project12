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
        box(c,x+offset,y-offset,78,72,white,tone,r=4)
    for i,w in enumerate([46,54,33]):
        line(c,x+12,y+19+i*14,x+12+w,y+19+i*14,tone,3)
    text(c,label,x+45,y+84,20,tone,True,'center')


def message_grid(c,x,y,cols,rows,cell,gap,tone,height=None):
    height=cell if height is None else height
    for r in range(rows):
        for k in range(cols):
            box(c,x+k*(cell+gap),y+r*(height+gap),cell,height,tone,r=2)


def calendar_day(c,x,y,day,date,tone,fill):
    box(c,x,y,118,105,fill,tone,r=7)
    box(c,x,y,118,28,tone,r=0)
    for bx in [x+27,x+91]:
        line(c,bx,y-6,bx,y+9,tone,4)
    text(c,day,x+59,y+3,16,white,True,'center')
    text(c,str(date),x+59,y+35,38,tone,True,'center')
    text(c,'JUL 2025',x+59,y+82,12,GREY,False,'center')


def header(c):
    box(c,0,0,W,250,NAVY,r=0)
    text(c,'HKUST(GZ)  |  AIAA 4051 NLP',M,23,19,white,True)
    text(c,'PROJECT 12  /  GROUPMEMBENCH',W-M,23,19,white,True,'right')
    text(c,'Evidence Selection and Date Grounding',W/2,68,52,white,True,'center',W-2*M)
    text(c,'in Multi-Party Conversation Memory',W/2,132,46,white,True,'center',W-2*M)
    text(c,'Peidong Wang (50025488)   |   Shing Yuet ZHANG (50030108)   |   Qibo Cai (50026717)',
         W/2,210,20,white,False,'center',W-2*M)
    section(c,'Motivation: Who Said What, and When?',M,275,W-2*M)


def framing(c):
    text(c,'A SPEAKER-SENSITIVE CASE',L+5,333,20,NAVY,True)
    avatar(c,L+39,395,NAVY)
    box(c,L+84,365,CW-89,74,PALE,RULE,r=12)
    text(c,'QUERY / User_9 / shortened',L+101,373,13,GREY,True)
    text(c,'Which item is blocking my work?',L+101,395,22,INK,True,width=CW-123)
    center=L+84+(CW-89)/2
    line(c,center,440,center,453,NAVY,2)
    for x,tone in [(L+CW*.25,ORANGE),(L+CW*.75,TEAL)]:
        line(c,center,453,x,453,tone,2)
        arrow(c,x,453,x,468,tone)
        avatar(c,x,497,tone)
    gap=22; w=(CW-gap)/2
    for x,tone,fill,user,answer,phase in [
        (L,ORANGE,SAND,'User_4 / Msg_17520','Security stamp','Define Requirements'),
        (L+w+gap,TEAL,MINT,'User_9 / Msg_9070','Platform alignment on access patterns','Review Engine Implementation')]:
        box(c,x,531,w,100,fill,tone,r=10)
        text(c,user,x+13,540,17,tone,True,width=w-26)
        para(c,answer,x+13,565,w-26,20,24,tone,bottom=613)
        text(c,phase,x+13,614,12,GREY,width=w-26)
    text(c,'Fusion: wrong owner  |  Reranker: User_9, rank 7',L+4,640,17,GREY,width=CW-8)

    text(c,'TWO DIFFERENT FAILURE POINTS [1]',R+5,333,20,NAVY,True)
    box(c,R,369,CW,97,PALE,r=8)
    dot(c,R+38,408,23,BLUE); text(c,'1',R+38,391,29,white,True,'center')
    text(c,'Find the right evidence',R+78,380,24,BLUE,True)
    para(c,'Do speaker, group and phase cues improve selection beyond content fusion?',
         R+78,414,CW-94,20,24,bottom=464)
    box(c,R,482,CW,97,MINT,r=8)
    dot(c,R+38,522,23,TEAL); text(c,'2',R+38,505,29,white,True,'center')
    text(c,'Interpret fixed evidence',R+78,493,24,TEAL,True)
    para(c,'Do explicit dates help when the same ten messages stay in the same order?',
         R+78,527,CW-94,20,24,bottom=577)
    para(c,'<b>Task:</b> answer from group history, or abstain.<br/>'
         '<b>Dev / held out:</b> Finance 65 / 149; Technology 63 / 150.',
         R+5,594,CW-10,19,25,bottom=648)

    labels=[('60,000','historical messages'),('128','development questions'),
            ('299','held-out questions'),('130','Healthcare transfer')]
    gap=18; bw=(W-2*M-3*gap)/4
    for i,(num,label) in enumerate(labels):
        x=M+i*(bw+gap)
        box(c,x,674,bw,64,PALE,r=5)
        text(c,num,x+15,679,27,NAVY,True)
        text(c,label,x+bw-13,711,15,GREY,False,'right')
    text(c,'No question overlap; shared corpora.  4-bit Qwen3-4B answers and judges [10]; fixed prompts, seeds, budgets; T = 0.2.',
         W/2,747,17,GREY,False,'center',W-2*M)


def methodology(c):
    section(c,'Methodology: Two Controlled Comparisons',M,774,W-2*M)
    text(c,'RQ1  Metadata-aware selection',L+CW/2,831,25,BLUE,True,'center',CW)
    text(c,'RQ2  Date grounding with fixed evidence',R+CW/2,831,24,TEAL,True,'center',CW)
    box(c,L,875,CW,404,PALE,RULE,r=10)
    box(c,R,875,CW,404,MINT,RULE,r=10)

    document_stack(c,L+29,904,'BM25 [4]',BLUE)
    document_stack(c,L+194,904,'E5 [5]',TEAL)
    text(c,'+',L+174,925,24,NAVY,True,'center')
    arrow(c,L+297,938,L+396,938,NAVY)
    message_grid(c,L+430,908,10,10,14,2,BLUE,height=7)
    text(c,'100 candidates',L+514,883,18,NAVY,True,'center')
    # Both selectors consume the same pool. The diagram does not depict learned weights.
    mid=L+514
    line(c,mid,998,mid,1025,BLUE,2)
    for x,tone,title,sub in [
        (L+15,BLUE,'Matched fusion','RRF [6] - redundancy'),
        (L+CW/2+10,TEAL,'Full metadata','RRF + cues - redundancy')]:
        w=CW/2-25
        line(c,mid,1025,x+w/2,1025,tone,2)
        arrow(c,x+w/2,1025,x+w/2,1042,tone)
        box(c,x,1043,w,71,white,tone,r=8)
        text(c,title,x+w/2,1051,22,tone,True,'center',w-16)
        text(c,sub,x+w/2,1085,16,GREY,False,'center',w-16)
        arrow(c,x+w/2,1115,x+w/2,1131,tone)
        message_grid(c,x+(w-257)/2,1135,10,1,23,3,tone)
        text(c,'10 selected messages',x+w/2,1168,18,tone,True,'center')
    text(c,'Same pool + 0.10 Jaccard penalty; then answer QA.',L+CW/2,1204,19,INK,False,'center',CW-20)
    text(c,'Metadata cues: group .10 / phase .25 / speaker .15',L+CW/2,1234,16,GREY,False,'center',CW-20)
    text(c,'Responsibility .15; weights are heuristic.',L+CW/2,1256,16,GREY,False,'center',CW-20)

    text(c,'E5 once: same ordered Top 10 on 299 / 299 pairs',R+CW/2,885,19,TEAL,True,'center',CW-20)
    gx=R+(CW-287)/2
    message_grid(c,gx,916,10,1,26,3,TEAL)
    line(c,R+CW/2,946,R+CW/2,954,TEAL,2)
    for x,tone,fill,label,detail in [
        (R+15,BLUE,white,'RAW CONTEXT','by Tuesday EOD'),
        (R+CW/2+10,TEAL,white,'ANNOTATED CONTEXT','by Tuesday EOD (2025-07-29)')]:
        w=CW/2-25
        line(c,R+CW/2,954,x+w/2,954,tone,2)
        arrow(c,x+w/2,954,x+w/2,969,tone)
        box(c,x,970,w,64,fill,tone,r=7)
        text(c,label,x+10,978,13,tone,True)
        para(c,detail,x+10,999,w-20,17,20,bottom=1031)
    text(c,'Msg_17526: post on Sunday; deadline by Tuesday',R+CW/2,1041,17,INK,True,'center',CW-20)
    xs=[R+68,R+CW/2-59,R+CW-186]
    for x,day,date,tone,fill in [(xs[0],'SUN',27,BLUE,white),(xs[1],'MON',28,GREY,white),(xs[2],'TUE',29,TEAL,white)]:
        calendar_day(c,x,1078,day,date,tone,fill)
    arrow(c,xs[0]+126,1135,xs[1]-10,1135,TEAL)
    arrow(c,xs[1]+126,1135,xs[2]-10,1135,TEAL)
    for x1,x2 in zip(xs,xs[1:]):
        text(c,'+1 day',(x1+118+x2)/2,1110,12,TEAL,True,'center')
    text(c,'k = (target weekday - post weekday) mod 7',R+CW/2,1193,18,INK,True,'center',CW-20)
    text(c,'k in {0,...,6}; valid posting anchor required [7].',R+CW/2,1220,16,GREY,False,'center',CW-20)
    text(c,'Raw answer: Jul 27',R+18,1249,19,ORANGE,True)
    arrow(c,R+CW*.48,1262,R+CW*.55,1262,TEAL)
    text(c,'With dates: Jul 29',R+CW-18,1249,19,TEAL,True,'right')


def results(c,ev,formal,rr):
    section(c,'Results & Computational Efficiency',M,1303,W-2*M)
    box(c,L,1362,CW,89,MINT,r=5)
    delta=(ev['formal_correct']['dense_inline']-ev['formal_correct']['dense'])*100/299
    text(c,f'+{delta:.2f} pp',L+18,1368,45,TEAL,True)
    text(c,'84 / 299  to  111 / 299',L+CW-18,1380,24,TEAL,True,'right')
    text(c,'Paired 95% CI [4.01, 14.05]  |  automated judge [9]',L+18,1423,18,GREY,width=CW-36)
    text(c,'Four frozen held-out conditions',L,1464,22,NAVY,True,width=CW)
    labelw=200; start=L+labelw; chartw=CW-labelw-118
    for tick in [0,10,20,30,40]:
        x=start+tick/40*chartw
        line(c,x,1504,x,1652,RULE)
        text(c,str(tick),x,1657,14,GREY,False,'center')
    for i,(label,key,color) in enumerate([
        ('E5 raw','dense',BLUE),('E5 + dates','dense_inline',TEAL),
        ('Reply/date raw','reply_phase_action_date',BLUE),
        ('Reply/date + dates','reply_phase_action_date_inline',TEAL)]):
        y=1509+i*36
        score=100*ev['formal_correct'][key]/299
        text(c,label,L,y,18,INK,key=='dense_inline',width=labelw-9)
        box(c,start,y+1,score/40*chartw,26,color,r=0)
        text(c,f'{score:.2f}%',L+CW,y,20,color,True,'right')
    text(c,'Automated correctness (%)',start+chartw/2,1678,14,GREY,False,'center')
    # A categorical 2x2 count matrix: area is not proportional to the counts.
    table=L+200; cell=(CW-200-10)/2
    text(c,'PAIRED OUTCOMES',L,1712,14,NAVY,True)
    text(c,'After: correct',table+cell/2,1710,15,GREY,False,'center')
    text(c,'After: incorrect',table+cell+10+cell/2,1710,15,GREY,False,'center')
    text(c,'Raw correct',L+5,1743,17,INK)
    text(c,'Raw incorrect',L+5,1790,17,INK)
    counts=formal['official_automated_judge']
    for x,y,value,label,tone,fill in [
        (table,1735,counts['both_correct'],'stay correct',BLUE,PALE),
        (table+cell+10,1735,counts['raw_only'],'losses',ORANGE,SAND),
        (table,1782,counts['annotation_only'],'gains',TEAL,MINT),
        (table+cell+10,1782,counts['both_wrong'],'stay incorrect',GREY,PALE)]:
        box(c,x,y,cell,40,fill,r=4)
        text(c,str(value),x+10,y+4,25,tone,True)
        text(c,label,x+cell-9,y+13,14,tone,False,'right')

    text(c,'Development baselines (n = 128)',R,1367,23,NAVY,True)
    bx=R+196; bw=CW-196-112
    for tick in [0,10,20,30,40,50]:
        x=bx+tick/50*bw
        line(c,x,1412,x,1558,RULE)
        text(c,str(tick),x,1562,13,GREY,False,'center')
    for i,(label,key) in enumerate([('BM25','bm25'),('E5','dense'),('Matched fusion','fusion'),('Full metadata','full')]):
        y=1417+35*i; value=rr['methods'][key]['correct']
        color=TEAL if key=='full' else BLUE
        text(c,label,R,y,19,INK,width=188)
        box(c,bx,y+1,bw*value/50,25,color,r=0)
        text(c,f'{value} / 128',R+CW,y,19,color,True,'right')
    text(c,'Correct answers (count)',bx+bw/2,1581,14,GREY,False,'center')
    text(c,'No net gain: 4 gains, 4 losses vs. fusion.',R+5,1606,21,ORANGE,True,width=CW-10)
    text(c,'Ablations: -person 41 / -group 40 / -group & phase 41',R+5,1635,17,GREY,width=CW-10)
    box(c,R,1667,CW,157,PALE,r=5)
    cost=ev['resource_costs']
    token_increase=(cost['dense_inline']['logical_input_tokens']/cost['dense']['logical_input_tokens']-1)*100
    text(c,f'+{token_increase:.2f}%',R+18,1680,34,TEAL,True)
    text(c,'input tokens',R+18,1721,18,GREY)
    text(c,'0',R+CW*.48,1680,34,TEAL,True,'center')
    text(c,'extra model calls',R+CW*.48,1721,18,GREY,False,'center')
    text(c,'2.817 GiB',R+CW-18,1686,26,NAVY,True,'right')
    text(c,'peak model allocation',R+CW-18,1721,16,GREY,False,'right')
    line(c,R+18,1753,R+CW-18,1753)
    text(c,'+1.24 logical request minutes  |  Apple M5, 16 GiB',R+18,1765,18,INK,width=CW-36)
    text(c,'Logical costs charge reused requests; no index rebuild.',R+18,1794,16,GREY,width=CW-36)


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


def footer(c,formal,lit):
    box(c,M,2207,W-2*M,81,NAVY,r=0)
    text(c,"Date grounding helps interpretation; evidence sufficiency still matters.",
         W/2,2217,27,white,True,"center",W-2*M-26)
    text(c,"Temporal: 12 to 24 / 57   |   Abstention: 22 to 19 / 40   |   Preserve answerability checks.",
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
    header(c);framing(c);methodology(c);results(c,ev,formal,rr)
    cases(c,calendar,formal,health);footer(c,formal,snapshot["literature"])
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
