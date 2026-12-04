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


def header(c):
    box(c,0,0,W,250,NAVY,r=0)
    text(c,"HKUST(GZ)  |  AIAA 4051 NLP",M,23,19,white,True)
    text(c,"PROJECT 12  /  GROUPMEMBENCH",W-M,23,19,white,True,"right")
    text(c,"Evidence Selection and Date Grounding",W/2,68,52,white,True,"center",W-2*M)
    text(c,"in Multi-Party Conversation Memory",W/2,132,46,white,True,"center",W-2*M)
    text(c,"Peidong Wang (50025488)   |   Shing Yuet ZHANG (50030108)   |   Qibo Cai (50026717)",
         W/2,210,20,white,False,"center",W-2*M)
    section(c,"Introduction & Motivation",M,275,W-2*M)
    para(c,"A relevant message can still yield a wrong answer: its speaker, phase or "
         "deadline may be misinterpreted. We separate <b>finding the right evidence</b> from "
         "<b>interpreting fixed evidence</b> in long multi-party conversations [1].",
         M+5,335,W-2*M-10,23,31,bottom=402)
    labels=[("60,000","historical messages"),("128","development questions"),
            ("299","held-out questions"),("130","Healthcare transfer")]
    gap=18; bw=(W-2*M-3*gap)/4
    for i,(num,label) in enumerate(labels):
        x=M+i*(bw+gap)
        box(c,x,411,bw,60,PALE,r=5)
        text(c,num,x+17,418,28,NAVY,True)
        text(c,label,x+bw-15,434,17,GREY,False,"right")


def framing(c):
    section(c,"Problem & Research Questions",L,494,CW)
    section(c,"Experimental Design",R,494,CW)
    para(c,"<b>Task.</b> Given a question and group history, return a supported answer or abstain.",
         L+5,551,CW-10,23,30,bottom=618)
    box(c,L,623,CW,62,PALE,r=4)
    para(c,"<b>RQ1  Selection:</b> do speaker, group and phase cues improve retrieval beyond content fusion?",
         L+13,631,CW-26,21,24,bottom=683)
    box(c,L,697,CW,62,MINT,r=4)
    para(c,"<b>RQ2  Interpretation:</b> do explicit dates help when message IDs and their order stay fixed?",
         L+13,705,CW-26,21,24,bottom=757)

    text(c,"DOMAIN",R+8,550,18,GREY,True)
    for x,s in [(R+CW*.61,"DEV"),(R+CW*.81,"HELD OUT")]:
        text(c,s,x,550,18,GREY,True,"right")
    line(c,R,579,R+CW,579,NAVY,1.4)
    for y,name,dev,held in [(588,"Finance",65,149),(624,"Technology",63,150)]:
        text(c,name,R+8,y,22)
        text(c,str(dev),R+CW*.61,y,22,INK,False,"right")
        text(c,str(held),R+CW*.81,y,22,INK,False,"right")
    line(c,R,660,R+CW,660)
    para(c,"No question overlap; historical corpora are shared. "
         "<b>4-bit Qwen3-4B</b> generates and judges [10]: same prompts, seeds and token budgets; temperature 0.2.",
         R+5,672,CW-10,20,27,bottom=754)


def methodology(c):
    section(c,"Methodology: Two Controlled Comparisons",M,774,W-2*M)
    text(c,"RQ1  Metadata-aware evidence selection",L+CW/2,831,24,BLUE,True,"center",CW)
    text(c,"RQ2  Date grounding with fixed evidence",R+CW/2,831,24,TEAL,True,"center",CW)

    x=stage(c,L,874,1,"Build a shared candidate pool",BLUE,PALE)
    bw=(CW-130)/2
    box(c,x,923,bw,48,white,RULE,r=4)
    box(c,x+bw+18,923,bw,48,white,RULE,r=4)
    text(c,"BM25 [4] + E5 [5]",x+bw/2,933,19,BLUE,True,"center",bw-8)
    text(c,"100 candidates",x+bw+18+bw/2,933,19,BLUE,True,"center",bw-8)
    arrow(c,x+bw+2,947,x+bw+15,947,BLUE)

    x=stage(c,L,1014,2,"Compare matched selectors",TEAL,MINT)
    para(c,"<b>Control:</b> RRF [6] - redundancy<br/>"
         "<b>Full:</b> RRF + metadata - redundancy",
         x,1056,CW-115,21,28,bottom=1114)
    text(c,"Weights: group .10 / phase .25 / person .15 / responsibility .15",
         x,1114,16,GREY,width=CW-115)
    x=stage(c,L,1154,3,"Select 10 messages, then answer",ORANGE,SAND)
    para(c,"Same candidate pool and 0.10 Jaccard penalty.<br/>"
         "<b>Development control:</b> fusion vs. full reranker.",
         x,1200,CW-115,21,28,bottom=1264)

    x=stage(c,R,874,1,"Retrieve once with E5",BLUE,PALE)
    para(c,"Both arms use the <b>same ordered Top 10</b>.<br/>"
         "Invariant verified on <b>299 / 299</b> held-out pairs.",
         x,920,CW-115,21,29,bottom=986)
    x=stage(c,R,1014,2,"Ground relative dates [7]",TEAL,MINT)
    text(c,"k = (target weekday - post weekday) mod 7",x,1055,20,INK,True,width=CW-115)
    para(c,"Unique k in {0,...,6}: first matching day on/after the post. "
         "Assumes a valid posting-date anchor.",
         x,1086,CW-115,18,23,bottom=1134)
    x=stage(c,R,1154,3,"Answer and judge in both arms",ORANGE,SAND)
    text(c,'Msg_17526, Sunday 27 July: "by Tuesday EOD"',x,1198,19,INK,True,width=CW-115)
    text(c,"Raw: July 27",x,1232,22,ORANGE,True)
    arrow(c,x+187,1249,x+237,1249,TEAL)
    text(c,"With dates: July 29",x+252,1232,22,TEAL,True,width=CW-367)
    for col in [L,R]:
        for y in [997,1137]:
            arrow(c,col+CW/2,y,col+CW/2,y+15,NAVY)


def results(c,ev,formal,rr):
    section(c,"Results & Computational Efficiency",M,1303,W-2*M)
    box(c,L,1362,CW,93,MINT,r=5)
    delta=(ev["formal_correct"]["dense_inline"]-ev["formal_correct"]["dense"])*100/299
    text(c,f"+{delta:.2f} pp",L+18,1368,45,TEAL,True)
    text(c,"84 / 299  to  111 / 299",L+CW-18,1380,24,TEAL,True,"right")
    text(c,"Paired 95% CI [4.01, 14.05]  |  same automated judge [9]",
         L+18,1423,19,GREY,width=CW-36)
    text(c,"Four frozen conditions on held-out questions",L,1470,22,NAVY,True,width=CW)
    labelw=200; start=L+labelw; chartw=CW-labelw-118
    # Zero-based axis: comparable bar length for every condition.
    for tick in [0,10,20,30,40]:
        x=start+tick/40*chartw
        line(c,x,1512,x,1692,RULE)
        text(c,str(tick),x,1698,15,GREY,False,"center")
    for i,(label,key,color) in enumerate([
        ("E5 raw","dense",BLUE),("E5 + dates","dense_inline",TEAL),
        ("Reply/date raw","reply_phase_action_date",BLUE),
        ("Reply/date + dates","reply_phase_action_date_inline",TEAL)]):
        y=1518+i*43
        correct=ev["formal_correct"][key]; score=100*correct/299
        text(c,label,L,y,19,INK,key=="dense_inline",width=labelw-9)
        box(c,start,y+1,score/40*chartw,27,color,r=0)
        text(c,f"{score:.2f}%",L+CW,y,20,color,True,"right")
    text(c,"Automated correctness (%)",start+chartw/2,1720,16,GREY,False,"center")
    box(c,L,1755,CW,69,PALE,r=5)
    text(c,"44 gains  /  17 losses",L+15,1764,24,NAVY,True)
    text(c,"67 correct in both; 171 wrong in both",L+15,1798,17,GREY)

    text(c,"Development baselines (n = 128)",R,1367,23,NAVY,True)
    text(c,"METHOD",R+8,1406,17,GREY,True)
    text(c,"CORRECT",R+CW-8,1406,17,GREY,True,"right")
    line(c,R,1433,R+CW,1433,NAVY,1.4)
    for i,(label,key) in enumerate([("BM25","bm25"),("E5","dense"),("Matched fusion","fusion"),("Full metadata","full")]):
        y=1442+34*i
        text(c,label,R+8,y,21)
        text(c,f"{rr['methods'][key]['correct']} / 128",R+CW-8,y,21,NAVY,True,"right")
    line(c,R,1580,R+CW,1580)
    text(c,"No net gain: 4 gains, 4 losses vs. fusion.",R+8,1590,21,ORANGE,True,width=CW-16)
    text(c,"Ablations: -person 41 / -group 40 / -group & phase 41",
         R+8,1623,18,GREY,width=CW-16)
    box(c,R,1667,CW,157,PALE,r=5)
    cost=ev["resource_costs"]
    token_increase=(cost["dense_inline"]["logical_input_tokens"]/cost["dense"]["logical_input_tokens"]-1)*100
    text(c,f"+{token_increase:.2f}%",R+18,1680,34,TEAL,True)
    text(c,"input tokens",R+18,1721,18,GREY)
    text(c,"0",R+CW*.48,1680,34,TEAL,True,"center")
    text(c,"extra model calls",R+CW*.48,1721,18,GREY,False,"center")
    text(c,"2.817 GiB",R+CW-18,1686,26,NAVY,True,"right")
    text(c,"peak model allocation",R+CW-18,1721,16,GREY,False,"right")
    line(c,R+18,1753,R+CW-18,1753)
    text(c,"+1.24 logical request minutes  |  Apple M5, 16 GiB",R+18,1765,18,INK,width=CW-36)
    text(c,"Logical costs charge reused requests; no index rebuild.",R+18,1794,16,GREY,width=CW-36)


def cases(c,calendar,formal,health):
    section(c,"Case Study & Interpretation",L,1847,CW)
    section(c,"Robustness & Limitations",R,1847,CW)
    text(c,"Whose blocker is it?",L+5,1904,25,NAVY,True)
    text(c,'"My blocker" = User_9, Review Engine phase',L+5,1940,20,INK,width=CW-10)
    for y,tag,name,answer,tone,fill in [
        (1980,"BEFORE","User_4 / Msg_17520","Security stamp",BLUE,PALE),
        (2060,"AFTER","User_9 / Msg_9070, rank 7","Platform alignment on access patterns",TEAL,MINT)]:
        box(c,L,y,CW,70,fill,r=4)
        text(c,tag,L+14,y+10,14,tone,True)
        text(c,name,L+115,y+8,18,GREY)
        text(c,answer,L+115,y+35,21,tone,True,width=CW-130)
    para(c,"Speaker and phase cues act together. This local recovery does not establish an aggregate gain.",
         L+5,2144,CW-10,19,26,bottom=2203)

    text(c,"Healthcare: 40 / 130 to 50 / 130",R+5,1904,23,NAVY,True,width=CW-10)
    text(c,"+7.69 pp; 95% CI [-0.77, 16.15] includes zero.",R+5,1938,19,ORANGE,True,width=CW-10)
    text(c,"Calendar matches (raw to annotated)",R+5,1978,21,INK,True,width=CW-10)
    text(c,"ALL ELIGIBLE",R+CW*.57,2011,15,GREY,True,"right")
    text(c,"BOTH PARSE",R+CW-5,2011,15,GREY,True,"right")
    for y,label,key in [(2039,"Formal","formal"),(2072,"Healthcare","healthcare")]:
        a,b=calendar[key]["primary"],calendar[key]["both_answers_parse"]
        text(c,label,R+5,y,20)
        text(c,f"{a['raw']} to {a['annotation']} / {a['n']}",R+CW*.57,y,20,TEAL,True,"right")
        text(c,f"{b['raw']} to {b['annotation']} / {b['n']}",R+CW-5,y,20,TEAL,True,"right")
    para(c,"Unparseable = no explicit date match. Same-model grading and shared conversations limit validity; "
         "independent human accuracy is unmeasured.",
         R+5,2113,CW-10,18,24,bottom=2193)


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
        print_copy = ROOT / "print" / "Qibo_Cai-50026717.pdf"
        print_copy.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(output, print_copy)
