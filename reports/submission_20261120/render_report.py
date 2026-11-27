"""Render the eight-page course report with double-spaced prose and references."""
import re
import sys
from pathlib import Path
from urllib.parse import quote
from xml.sax.saxutils import escape

from reportlab.graphics import renderSVG
from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib.colors import HexColor, white
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph, Table, TableStyle

folder = Path(__file__).resolve().parent
root = folder.parents[1]
md_path = folder / 'COURSE_REPORT_FINAL.md'
sources = md_path.read_text().strip().split('<!-- pagebreak -->')
dry_run = '--check' in sys.argv
output = folder / 'COURSE_REPORT_FINAL.pdf'
regular = 'Helvetica'
bold = 'Helvetica-Bold'
ink = HexColor('#263747')
blue = HexColor('#16394A')
accent = HexColor('#216274')
muted = HexColor('#526572')
rule = HexColor('#CCD9DF')
light = HexColor('#F3F7F8')
wash = HexColor('#E7F2F3')
width, height = A4
edge = 50
column = width - 2 * edge
top = height - 67
bottom = 49
available = top - bottom

def style(name, size, leading, color=ink, **kwargs):
    return ParagraphStyle(name, fontName=regular, fontSize=size, leading=leading,
                          textColor=color, **kwargs)

styles = {
    'title': style('title', 25, 30, blue, spaceAfter=8),
    'meta': style('meta', 9, 18, muted, spaceAfter=6),
    'authors': style('authors', 9.5, 19, blue, spaceAfter=8),
    'h2': style('h2', 17, 24, blue, spaceBefore=4, spaceAfter=8),
    'h3': style('h3', 12.4, 24.8, blue, spaceBefore=4, spaceAfter=6),
    'text': style('text', 11, 22, spaceAfter=6),
    'list': style('list', 11, 22, leftIndent=13, bulletIndent=0, spaceAfter=4),
    'reference': style('reference', 9, 18, leftIndent=14, firstLineIndent=-14, spaceAfter=3),
    'equation': style('equation', 9.5, 19, spaceAfter=6, leftIndent=10),
    'caption': style('caption', 9.5, 19, spaceAfter=6),
    'cell': style('cell', 9, 18),
    'number': style('number', 9, 18, alignment=TA_CENTER),
    'th': style('th', 9, 18, white, alignment=TA_LEFT),
    'th_center': style('th_center', 9, 18, white, alignment=TA_CENTER),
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
            fragments.append(f'<link href="{safe_url}" color="#216274">{plain(label)}</link>')
        elif strong is not None:
            fragments.append(f'<b>{plain(strong)}</b>')
        elif code is not None:
            fragments.append(f'<font color="#194F66">{plain(code)}</font>')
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
        weights = [.36, .17, .15, .16, .16]
    elif head == 'Development sample':
        weights = [.30, .13, .13, .15, .29]
    elif count == 4:
        weights = [.26, .28, .23, .23]
    else:
        weights = [.65, .175, .175]
    assert len(weights) == count, (head, count)
    cells = []
    for index, line in enumerate(rows):
        centered_cols = range(1, count)
        cells.append([
            paragraph(cell,
                      ('th_center' if col in centered_cols else 'th') if index == 0
                      else ('number' if col in centered_cols else 'cell'))
            for col, cell in enumerate(line)
        ])
    table = Table(cells, colWidths=[column * fraction for fraction in weights],
                  hAlign='LEFT', spaceAfter=8)
    commands = [
        ('BACKGROUND', (0, 0), (-1, 0), blue),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [white, light]),
        ('TOPPADDING', (0, 0), (-1, -1), 2.8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2.8),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LINEBELOW', (0, 0), (-1, 0), .5, blue),
        ('LINEBELOW', (0, 1), (-1, -1), .35, rule),
    ]
    if head == 'Condition' and rows[0][1] == 'Correct / 299':
        commands.append(('BACKGROUND', (0, 2), (-1, 2), wash))
    table.setStyle(TableStyle(commands))
    return table

def workflow():
    diagram = Drawing(column, 126)

    def connect(x0, y0, x1, y1):
        diagram.add(Line(x0, y0, x1, y1, strokeColor=muted, strokeWidth=1))

    def arrow(x0, x1, y):
        connect(x0, y, x1 - 4, y)
        diagram.add(Polygon([x1 - 4, y - 2.8, x1, y, x1 - 4, y + 2.8],
                            strokeColor=None, fillColor=muted))

    def box(x, y, w, heading, details, fill, h=42):
        diagram.add(Rect(x, y, w, h, rx=5, ry=5, fillColor=fill,
                         strokeColor=rule, strokeWidth=.7))
        diagram.add(String(x + w / 2, y + h - 13, heading, textAnchor='middle',
                           fontName=bold, fontSize=9, fillColor=blue))
        for i, detail in enumerate(details):
            diagram.add(String(x + w / 2, y + h - 26 - i * 10, detail,
                               textAnchor='middle', fontName=regular, fontSize=8, fillColor=ink))

    for x, label in [(1, 'RETRIEVE'), (241, 'PREPARE CONTEXT'), (401, 'ANSWER AND GRADE')]:
        diagram.add(String(x, 114, label, fontName=bold, fontSize=8, fillColor=accent))

    center, upper, lower = 54, 78, 26
    arrow(98, 115, center)
    connect(214, center, 225, center)
    connect(225, lower, 225, upper)
    arrow(225, 237, upper)
    arrow(225, 237, lower)
    connect(380, upper, 391, upper)
    connect(380, lower, 391, lower)
    connect(391, lower, 391, upper)
    arrow(391, 401, center)
    box(1, 33, 97, 'Question + history', ['Query and chat corpus'], light)
    box(115, 33, 99, 'E5 ranks messages', ['Same ordered Top 10'], light)
    box(237, 58, 143, 'E5 raw', ['Pass original message text'], light, h=40)
    box(237, 2, 143, 'E5 + date annotation',
        ['Use each message timestamp', 'by Tuesday (2025-07-29)'], wash, h=48)
    box(401, 33, 93, 'Local Qwen3-4B', ['Generate, then judge'], light)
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

bookmarks = [
    'Abstract and motivation',
    'Related work and positioning',
    'Data, methods and evaluation',
    'Development results and failure analysis',
    'Held-out results and computational cost',
    'Calendar checks and evaluation reliability',
    'Follow-up diagnostics and conclusions',
    'Contributions, AI assistance and references',
]
assert len(sources) == len(bookmarks)
assert len(sources) <= 8
assert all(styles[key].leading == 2 * styles[key].fontSize for key in
           ('text', 'list', 'reference', 'cell', 'number', 'th', 'th_center', 'caption', 'authors', 'meta', 'equation'))
canvas = None if dry_run else Canvas(str(output), pagesize=A4, pageCompression=1, invariant=1)
if canvas:
    canvas.setTitle('Evidence Selection and Date Grounding in Multi-Party Conversation Memory')
    canvas.setAuthor('Peidong Wang; Shing Yuet ZHANG; Qibo Cai')
    canvas.setSubject('AIAA 4051 NLP Project 12 group report')
for index, source in enumerate(sources):
    schedule = []
    for item in layout(source):
        _, item_height = item.wrap(column, available)
        schedule.append((item, item_height))
    used = sum(item.getSpaceBefore() + item_height + item.getSpaceAfter()
               for item, item_height in schedule)
    print(f'page {index + 1}: {used:.1f} / {available:.1f} pt')
    if used > available:
        raise ValueError(f'page {index + 1} requires {used - available:.1f} extra points')
    if canvas is None:
        continue
    canvas.bookmarkPage(f'page_{index + 1}')
    canvas.addOutlineEntry(bookmarks[index], f'page_{index + 1}')
    canvas.setFont(bold, 8.2)
    canvas.setFillColor(accent)
    canvas.drawString(edge, height - 37, 'AIAA 4051 NLP')
    canvas.setFont(regular, 8.5)
    canvas.setFillColor(muted)
    canvas.drawRightString(width - edge, height - 37, 'PROJECT 12')
    canvas.setStrokeColor(rule)
    canvas.setLineWidth(.55)
    canvas.line(edge, height - 46, width - edge, height - 46)
    canvas.line(edge, 37, width - edge, 37)
    canvas.drawString(edge, 23, 'GroupMemBench · Finance / Technology')
    canvas.drawRightString(width - edge, 23, f'{index + 1} / {len(sources)}')
    y = top
    for item, item_height in schedule:
        y -= item.getSpaceBefore() + item_height
        item.drawOn(canvas, edge, y)
        y -= item.getSpaceAfter()
    canvas.showPage()

if canvas:
    canvas.save()
    renderSVG.drawToFile(workflow(), str(folder / 'WORKFLOW.svg'), autoSize=False)
