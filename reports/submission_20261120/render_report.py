"""Reproduce the earlier double-spaced course report draft."""
import re
import sys
from itertools import accumulate
from pathlib import Path
from urllib.parse import quote
from xml.sax.saxutils import escape

from reportlab.graphics import renderSVG
from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib.colors import HexColor, white
from reportlab.lib.enums import TA_JUSTIFY, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph, Table, TableStyle

folder = Path(__file__).resolve().parent
root = folder.parents[1]
md_path = folder / 'COURSE_REPORT_FINAL.md'
source = md_path.read_text().replace('<!-- pagebreak -->', '')
dry_run = '--check' in sys.argv
output = folder / 'archive' / 'COURSE_REPORT_LAYOUT_DRAFT.pdf'
regular = 'Times-Roman'
bold = 'Times-Bold'
ink = HexColor('#25292A')
blue = HexColor('#213D4B')
accent = HexColor('#226360')
muted = HexColor('#53666E')
rule = HexColor('#7E9195')
outline = HexColor('#B7C9C6')
wash = HexColor('#ECF3F1')
width, height = A4
edge = 50
column = width - 2 * edge
top = height - 61
bottom = 49
available = top - bottom
page_limit = 8

def style(name, size, leading, color=ink, **kwargs):
    return ParagraphStyle(name, fontName=regular, fontSize=size, leading=leading,
                          textColor=color, **kwargs)

styles = {
    'title': style('title', 27, 31, blue, spaceAfter=6),
    'meta': style('meta', 10, 20, accent, spaceAfter=0),
    'authors': style('authors', 10.5, 21, ink, spaceAfter=11),
    'h2': style('h2', 17, 23, blue, spaceBefore=6, spaceAfter=8),
    'h3': style('h3', 12.5, 25, blue, spaceBefore=4, spaceAfter=6),
    'text': style('text', 11.1, 22.2, alignment=TA_JUSTIFY, spaceAfter=8),
    'list': style('list', 11, 22, leftIndent=13, bulletIndent=0, spaceAfter=4),
    'reference': style('reference', 11, 22, leftIndent=16, firstLineIndent=-16, spaceAfter=3),
    'equation': style('equation', 10.5, 21, spaceAfter=7, leftIndent=13),
    'caption': style('caption', 10, 20, muted, spaceBefore=6, spaceAfter=6),
    'cell': style('cell', 11, 22),
    'number': style('number', 11, 22, alignment=TA_RIGHT),
    'th': style('th', 11, 22, blue),
    'th_number': style('th_number', 11, 22, blue, alignment=TA_RIGHT),
}
syntax = re.compile(r'\[([^\]]+)\]\(([^)]+)\)|\*\*([^*]+)\*\*|`([^`]+)`')
separator = re.compile(r':?-+:?')

def plain(txt):
    return escape(txt)

def html(txt):
    fragments = []
    last = 0
    for match in syntax.finditer(txt):
        fragments.append(plain(txt[last:match.start()]))
        label, url, strong, code = match.groups()
        if label is not None:
            if not url.startswith(('https://', 'http://')):
                target = (md_path.parent / url).resolve().relative_to(root)
                url = 'https://github.com/PeiQi302035/aiaa4051-project12/blob/main/' + quote(str(target))
            safe_url = escape(url, {'"': '&quot;'})
            fragments.append(f'<link href="{safe_url}" color="{accent.hexval()}">{plain(label)}</link>')
        elif strong is not None:
            fragments.append(f'<b>{plain(strong)}</b>')
        elif code is not None:
            fragments.append(f'<font color="{blue.hexval()}">{plain(code)}</font>')
        last = match.end()
    fragments.append(plain(txt[last:]))
    return ''.join(fragments)

def paragraph(txt, kind, bullet=False):
    return Paragraph(html(txt).replace('※', '<br/>'), styles[kind],
                     bulletText='•' if bullet else None)

def make_table(rows):
    head = rows[0][0]
    count = len(rows[0])
    if count == 6:
        weights = [.31, .08, .13, .16, .15, .17]
    elif count == 5 and head == 'Condition':
        weights = [.34, .17, .15, .16, .18]
    elif head == 'Evidence-review category':
        weights = [.56, .11, .10, .11, .12]
    elif head == 'Held-out question type':
        weights = [.40, .20, .20, .20]
    elif count == 4:
        weights = [.26, .28, .23, .23]
    else:
        weights = [.65, .175, .175]
    assert len(weights) == count, (head, count)
    cells = []
    for index, line in enumerate(rows):
        cells.append([
            paragraph(f'**{cell}**', 'th_number' if col else 'th') if index == 0
            else paragraph(cell, 'number' if col else 'cell')
            for col, cell in enumerate(line)
        ])
    table = Table(cells, colWidths=[column * fraction for fraction in weights],
                  hAlign='LEFT', spaceBefore=4, spaceAfter=10)
    commands = [
        ('TOPPADDING', (0, 0), (-1, -1), 1.5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 1.5),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LINEABOVE', (0, 0), (-1, 0), .75, blue),
        ('LINEBELOW', (0, 0), (-1, 0), .45, rule),
        ('LINEBELOW', (0, -1), (-1, -1), .65, blue),
    ]
    if rows[-1][0].startswith('Total'):
        commands.append(('LINEABOVE', (0, -1), (-1, -1), .4, rule))
    if head == 'Condition' and rows[0][1] == 'Correct / 299':
        commands.append(('BACKGROUND', (0, 2), (-1, 2), wash))
    table.setStyle(TableStyle(commands))
    return table

def workflow():
    diagram = Drawing(column, 174)

    def connect(x0, y0, x1, y1):
        diagram.add(Line(x0, y0, x1, y1, strokeColor=muted, strokeWidth=1))

    def arrow(x0, x1, y):
        connect(x0, y, x1 - 4, y)
        diagram.add(Polygon([x1 - 4, y - 2.8, x1, y, x1 - 4, y + 2.8],
                            strokeColor=None, fillColor=muted))

    def box(x, y, w, heading, detail, fill):
        h = 39
        diagram.add(Rect(x, y, w, h, rx=2, ry=2, fillColor=fill,
                         strokeColor=outline, strokeWidth=.65))
        diagram.add(String(x + w / 2, y + 24, heading, textAnchor='middle',
                           fontName=bold, fontSize=11, fillColor=blue))
        diagram.add(String(x + w / 2, y + 10, detail, textAnchor='middle',
                           fontName=regular, fontSize=9.5, fillColor=muted))

    diagram.add(String(1, 163, 'RQ1  EVIDENCE SELECTION (DEV128)',
                       fontName=bold, fontSize=9.5, fillColor=accent))
    diagram.add(String(1, 103, 'RQ2  DATE INTERPRETATION (HELD OUT)',
                       fontName=bold, fontSize=9.5, fillColor=accent))
    box(1, 116, 140, 'BM25 and E5', 'Shared 100-candidate pool', wash)
    arrow(141, 158, 135.5)
    box(158, 116, 181, 'Content fusion vs. full reranker', 'Same pool and redundancy penalty', wash)
    arrow(339, 356, 135.5)
    box(356, 116, 138, 'Downstream QA', 'Compare selected Top 10', white)

    center, upper, lower = 48.5, 73.5, 24.5
    connect(141, center, 150, center)
    connect(150, lower, 150, upper)
    arrow(150, 159, upper)
    arrow(150, 159, lower)
    connect(339, upper, 348, upper)
    connect(339, lower, 348, lower)
    connect(348, lower, 348, upper)
    arrow(348, 356, center)
    box(1, 29, 140, 'E5 retrieves once', 'Same ordered Top 10', white)
    box(159, 54, 180, 'Original text', 'by Tuesday', white)
    box(159, 5, 180, 'Programmatic date annotation',
        'by Tuesday (2025-07-29)', wash)
    box(356, 29, 138, 'Local Qwen3-4B', 'Same generator and judge settings', white)
    return diagram


def layout(source):
    flowables = []
    pending_rows = []

    def flush_table():
        if pending_rows:
            flowables.append(make_table(pending_rows))
            pending_rows.clear()

    for line in source.strip().splitlines():
        if line.startswith('|'):
            row = [field.strip() for field in line.strip('|').split('|')]
            if not all(separator.fullmatch(field) for field in row):
                pending_rows.append(row)
            continue
        flush_table()
        if not line:
            continue
        if line.startswith('![Figure 1.') and line.endswith('(WORKFLOW.svg)'):
            flowables.append(workflow())
        elif line.startswith('# '):
            flowables.append(paragraph('**' + line[2:] + '**', 'title'))
        elif line.startswith('## '):
            flowables.append(paragraph(f'**{line[3:]}**', 'h2'))
        elif line.startswith('### '):
            flowables.append(paragraph(f'**{line[4:]}**', 'h3'))
        elif re.match(r'^- \[\d+\] ', line):
            flowables.append(paragraph(line[2:], 'reference'))
        elif line.startswith('- '):
            flowables.append(paragraph(line[2:], 'list', bullet=True))
        elif line.startswith('Peidong Wang ('):
            flowables.append(paragraph(line, 'authors'))
        elif line.startswith('`') and line.endswith('`'):
            flowables.append(paragraph(line, 'equation'))
        elif line.startswith('**Figure '):
            flowables.append(paragraph(line, 'caption'))
        else:
            flowables.append(paragraph(line, 'meta' if line.startswith('AIAA 4051') else 'text'))
    flush_table()
    return flowables

def content_height(item, wrapped_height):
    return item.getSpaceBefore() + wrapped_height + item.getSpaceAfter()


def paginate(flowables):
    """Use the fewest pages, with evenly filled pages among equally short layouts."""
    items = [(item, item.wrap(column, available)[1]) for item in flowables]
    cumulative = list(accumulate((content_height(*item) for item in items), initial=0))
    kinds = [item.style.name if isinstance(item, Paragraph) else type(item).__name__
             for item in flowables]
    # Keep headings and the figure with their following content, and the equation with its lead-in.
    cuts = [0] + [i for i in range(1, len(items))
                  if kinds[i - 1] not in {'title', 'meta', 'authors', 'h2', 'h3', 'Drawing'}
                  and kinds[i] != 'equation'] + [len(items)]
    plans = {0: (0, 0.0, [])}
    for end in cuts[1:]:
        candidates = []
        for start, (count, cost, breaks) in plans.items():
            space = available - (cumulative[end] - cumulative[start])
            if space >= 0:
                candidates.append((count + 1, cost + space ** 2, [*breaks, end]))
        if candidates:
            plans[end] = min(candidates)
    if len(items) not in plans or plans[len(items)][0] > page_limit:
        raise ValueError(f'Report does not fit within {page_limit} pages')
    ends = plans[len(items)][2]
    return [items[start:end] for start, end in zip([0, *ends[:-1]], ends)]


assert all(styles[key].leading == 2 * styles[key].fontSize for key in
           ('text', 'list', 'reference', 'cell', 'number', 'th', 'th_number', 'caption', 'authors', 'meta', 'equation'))
pages = paginate(layout(source))
if not dry_run:
    output.parent.mkdir(exist_ok=True)
canvas = None if dry_run else Canvas(str(output), pagesize=A4, pageCompression=1, invariant=1)
if canvas:
    canvas.setTitle('Evidence Selection and Date Grounding in Multi-Party Conversation Memory')
    canvas.setAuthor('Peidong Wang; Shing Yuet ZHANG; Qibo Cai')
    canvas.setSubject('AIAA 4051 NLP Project 12 group report')
for index, schedule in enumerate(pages):
    used = sum(content_height(*item) for item in schedule)
    print(f'page {index + 1}: {used:.1f} / {available:.1f} pt')
    if canvas is None:
        continue
    canvas.setFont(bold, 9)
    canvas.setFillColor(accent)
    canvas.drawString(edge, height - 37, 'AIAA 4051 NLP')
    canvas.setFont(regular, 8.5)
    canvas.setFillColor(muted)
    canvas.drawRightString(width - edge, height - 37, 'PROJECT 12')
    canvas.setStrokeColor(blue)
    canvas.setLineWidth(.5)
    canvas.line(edge, height - 44, width - edge, height - 44)
    canvas.setStrokeColor(rule)
    canvas.line(edge, 37, width - edge, 37)
    canvas.drawString(edge, 23, 'GroupMemBench · Finance / Technology')
    canvas.drawRightString(width - edge, 23, f'{index + 1} / {len(pages)}')
    y = top
    for position, (item, item_height) in enumerate(schedule):
        if isinstance(item, Paragraph) and item.style.name in {'h2', 'h3'}:
            target = f'heading_{index + 1}_{position}'
            canvas.bookmarkHorizontalAbsolute(target, y)
            canvas.addOutlineEntry(item.getPlainText(), target)
        y -= item.getSpaceBefore() + item_height
        item.drawOn(canvas, edge, y)
        y -= item.getSpaceAfter()
    canvas.showPage()

if canvas:
    canvas.save()
    renderSVG.drawToFile(workflow(), str(folder / 'WORKFLOW.svg'), autoSize=False)
