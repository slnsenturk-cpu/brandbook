#!/usr/bin/env python3
"""Turn the audit outputs into one visual PDF: the report, then every finding with the
page it is about, then the revision request, then the fix prompt when there is one.

  audit_pdf.py <audit-folder> --out audit.pdf [--pages pages] [--title "..."]

Reads audit-report.md, audit-findings.md, revision-request.md and fix-prompt.md (only
written when an agent can edit the book: HTML source or brand.json delivered) from the folder,
and page images from <folder>/<pages>/ named pNNN.png (or page-N.png, NN-NN-NN.png:
any file whose name holds the page number).

Each finding row (| F-nn | page | area | severity | finding | evidence | fix |) gets a
card with the page image beside it. If the findings table has an extra last column
"Region" holding x,y,w,h as fractions of the page (for example 0.52,0.10,0.40,0.35),
that area is outlined in red on the image, so the reader sees exactly what is wrong.
A finding that names several places has several boxes, separated by ";". A box on another
page of the finding starts with its page ("14: 0.52,0.10,0.40,0.35"); the card then shows
that page as well. Every box is outlined, and the dimming around them leaves all of them clear.

It also prints plain-language notes on the report (they do not stop the PDF): an area in
the scores table without its one-line meaning (a <br> after the name), a Why cell that opens
with finding numbers or rubric shorthand, a verdict that leans on the rubric.

Needs: pip install markdown playwright && python -m playwright install chromium
"""
import argparse, base64, glob, html, os, re, sys


LIST_ITEM = re.compile(r'\s*(?:[-*+]|\d+[.)])\s+\S')


def lists_apart(text):
    """A list written right under a line of text ("**Needed**" then "1. ...") is still a list:
    put the blank line Markdown needs in front of it. Code blocks are left alone."""
    out, fence, prev = [], False, ''
    for line in text.splitlines():
        if line.lstrip().startswith('```'):
            fence = not fence
        elif (not fence and LIST_ITEM.match(line) and prev.strip() and not LIST_ITEM.match(prev)
              and not prev.startswith((' ', '\t'))):
            out.append('')
        out.append(line)
        prev = line
    return '\n'.join(out)


def md(text):
    import markdown
    return markdown.markdown(lists_apart(text), extensions=['tables', 'sane_lists'])


def cell(text):
    """One table cell as inline HTML. A cell is never a heading, list or quote, even when it
    starts like one ("#9A9A9A on #FAFAFA", "1. ...", "- ...", "> ...")."""
    t = (text or '').strip()
    t = re.sub(r'^([#>]|[-+*](?=\s))', r'\\\1', t)
    t = re.sub(r'^(\d+)([.)])(?=\s)', r'\1\\\2', t)
    return md(t).replace('<p>', '').replace('</p>', '').strip()


def png_size(path):
    """(width, height) of a PNG, read from its header (page images are PNG, see page_image)."""
    import struct
    with open(path, 'rb') as fh:
        head = fh.read(24)
    if head[:8] == b'\x89PNG\r\n\x1a\n':
        return struct.unpack('>II', head[16:24])
    return (210, 297)  # not a PNG: assume an A4 portrait page


def page_image(folder, n):
    pats = [f'p{n:03d}.png', f'p{n}.png', f'page-{n}.png', f'page-{n:02d}.png', f'page-{n:03d}.png']
    for p in pats:
        f = os.path.join(folder, p)
        if os.path.isfile(f):
            return f
    for f in sorted(glob.glob(os.path.join(folder, '*.png'))):
        nums = re.findall(r'\d+', os.path.basename(f))
        if nums and int(nums[0]) == n:
            return f
    return None


def data_uri(path):
    if path.lower().endswith('.png'):
        try:
            import cv2
            img = cv2.imread(path)
            h, w = img.shape[:2]
            if w > 1400:
                img = cv2.resize(img, (1400, int(h * 1400 / w)), interpolation=cv2.INTER_AREA)
            ok, buf = cv2.imencode('.jpg', img, [cv2.IMWRITE_JPEG_QUALITY, 82])
            return 'data:image/jpeg;base64,' + base64.b64encode(buf.tobytes()).decode()
        except Exception:
            pass
    with open(path, 'rb') as fh:
        return 'data:image/png;base64,' + base64.b64encode(fh.read()).decode()


BOX = r'([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)'


def parse_regions(region, page_field):
    """{page number: [(x, y, w, h) fractions]} from a Region cell. A box without a page prefix
    belongs to the finding's first page."""
    first = re.match(r'\s*(\d+)', page_field or '')
    out = {}
    for part in (region or '').split(';'):
        m = re.match(r'\s*(?:p?(\d+)\s*:\s*)?' + BOX + r'\s*$', part)
        if not m:
            continue
        pg = int(m.group(1)) if m.group(1) else (int(first.group(1)) if first else None)
        if pg is None:
            continue
        out.setdefault(pg, []).append(tuple(float(v) for v in m.groups()[1:]))
    return out


SHORTHAND = re.compile(r'\b(rubric|anchor|caps? (?:this|it|the score)? ?at|capped at)\b', re.I)


def plain_language_notes(report):
    """Places in the report that a reader who never saw the rubric would not follow."""
    notes = []
    for line in report.splitlines():
        c = [x.strip() for x in line.strip().strip('|').split('|')] if line.strip().startswith('|') else []
        if len(c) >= 5 and re.match(r'[\d.]+$', c[1] or '') and 'total' not in c[0].lower():
            area = re.sub(r'<br>.*', '', c[0]).strip('* ')
            if '<br>' not in c[0]:
                notes.append(f'scores table: "{area}" has no one-line meaning under its name')
            why = c[4] if len(c) > 4 else ''
            if why and re.match(r'F-\d+', why):
                notes.append(f'scores table: the Why cell of "{area}" opens with finding numbers, not with what the score means')
            if SHORTHAND.search(why):
                notes.append(f'scores table: the Why cell of "{area}" uses rubric shorthand ("{SHORTHAND.search(why).group(0)}") without saying what it means')
    m = re.search(r'## Verdict\n(.*?)(?:\n## |\Z)', report, re.S)
    if m and SHORTHAND.search(m.group(1)):
        notes.append(f'verdict: uses rubric shorthand ("{SHORTHAND.search(m.group(1)).group(0)}")')
    return notes


def parse_findings(text):
    out = []
    for line in text.splitlines():
        if not re.match(r'\|\s*F-\d+', line):
            continue
        c = [x.strip() for x in line.strip().strip('|').split('|')]
        f = {'id': c[0], 'page': c[1], 'area': c[2], 'sev': c[3], 'finding': c[4],
             'evidence': c[5] if len(c) > 5 else '', 'fix': c[6] if len(c) > 6 else '',
             'region': c[7] if len(c) > 7 else ''}
        out.append(f)
    return out


CSS = """
@page{size:A4;margin:16mm 14mm}
*{box-sizing:border-box}
body{font:10.5pt/1.5 -apple-system,'Helvetica Neue',Arial,sans-serif;color:#111;margin:0}
h1{font-size:22pt;line-height:1.15;margin:0 0 10pt}
h2{font-size:14pt;margin:18pt 0 6pt}
h3{font-size:11.5pt;margin:12pt 0 4pt}
table{border-collapse:collapse;width:100%;font-size:8.8pt;margin:8pt 0}
th,td{border-bottom:1px solid #ddd;padding:4pt 5pt;text-align:left;vertical-align:top}
th{font-weight:600;color:#555}
code{font-size:8.5pt;background:#f3f3f3;padding:0 2pt}
.part{page-break-before:always}
.card{page-break-inside:avoid;border:1px solid #ddd;margin:0 0 10pt;padding:9pt}
.head{display:flex;gap:8pt;align-items:baseline;margin-bottom:5pt;flex-wrap:wrap}
.id{font-weight:700}
.sev{font-size:8pt;font-weight:700;text-transform:uppercase;letter-spacing:.04em;padding:1pt 5pt;border-radius:2pt;color:#fff}
.sev.blocker{background:#b3261e}.sev.major{background:#c25e00}.sev.minor{background:#5f6368}
.meta{color:#666;font-size:8.5pt}
.shots{display:flex;gap:8pt;align-items:flex-start;margin:6pt 0}
.fig{flex:1 1 0;min-width:0}
.shot{position:relative;border:1px solid #ccc;overflow:hidden;max-width:100%}
.shot img{display:block;width:100%;height:100%}
.box{position:absolute;border:2.5px solid #e0261b}
.dim{position:absolute;inset:0;width:100%;height:100%}
.onpage{font-size:8pt;color:#666;margin:0 0 2pt}
.lab{font-size:8pt;font-weight:700;color:#555;text-transform:uppercase;letter-spacing:.04em;margin-top:5pt}
p{margin:0 0 6pt}
"""


# The tallest a page image may be on a card, so that header, image, evidence and fix share
# one A4 page (265 mm of printable height). Two or more pages of a finding sit side by side.
IMAGE_MAX_MM = 150


def shot(img, boxes):
    """The page image with every box outlined; the page around the boxes is dimmed, the boxes stay clear.
    The frame is sized to the image (never taller than IMAGE_MAX_MM), so the boxes stay on the image."""
    w, h = png_size(img)
    size = f'aspect-ratio:{w}/{h};width:min(100%, {IMAGE_MAX_MM * w / max(h, 1):.2f}mm)'
    if not boxes:
        return f'<div class="shot" style="{size}"><img src="{data_uri(img)}"></div>'
    holes = ''.join(f'M{x * 100:.3f} {y * 100:.3f}h{w * 100:.3f}v{h * 100:.3f}h{-w * 100:.3f}z' for x, y, w, h in boxes)
    dim = (f'<svg class="dim" viewBox="0 0 100 100" preserveAspectRatio="none">'
           f'<path fill="rgba(255,255,255,.35)" fill-rule="evenodd" d="M0 0H100V100H0Z{holes}"/></svg>')
    outl = ''.join(f'<div class="box" style="left:{x * 100}%;top:{y * 100}%;width:{w * 100}%;height:{h * 100}%"></div>'
                   for x, y, w, h in boxes)
    return f'<div class="shot" style="{size}"><img src="{data_uri(img)}">{dim}{outl}</div>'


def card(f, pages_dir):
    sev = f['sev'].lower()
    first = re.match(r'(\d+)', f['page'])
    img_html = ''
    if first:
        regions = parse_regions(f['region'], f['page'])
        shown = [int(first.group(1))] + sorted(p for p in regions if p != int(first.group(1)))
        figs = [(pg, page_image(pages_dir, pg)) for pg in shown]
        figs = [(pg, img) for pg, img in figs if img]
        if figs:
            label = len(figs) > 1
            img_html = '<div class="shots">' + ''.join(
                f'<div class="fig">' + (f'<div class="onpage">Page {pg}</div>' if label else '')
                + shot(img, regions.get(pg, [])) + '</div>' for pg, img in figs) + '</div>'
    inline = cell
    return (f'<div class="card"><div class="head"><span class="id">{html.escape(f["id"])}</span>'
            f'<span class="sev {sev}">{html.escape(f["sev"])}</span>'
            f'<span class="meta">Page {html.escape(f["page"])} · {html.escape(f["area"])}</span></div>'
            f'<p>{inline(f["finding"])}</p>{img_html}'
            f'<div class="lab">Evidence</div><p class="meta">{inline(f["evidence"])}</p>'
            f'<div class="lab">Suggested fix</div><p>{inline(f["fix"])}</p></div>')


def build_html(folder, pages='pages'):
    """The PDF's HTML, and what went into it: {findings, missing, fix_prompt, notes}."""
    def read(name):
        path = os.path.join(folder, name)
        if not os.path.isfile(path):
            return ''
        with open(path, encoding='utf-8') as fh:
            return fh.read()
    report, findings_md, revision, fix = (read('audit-report.md'), read('audit-findings.md'),
                                          read('revision-request.md'), read('fix-prompt.md'))
    if not report or not findings_md:
        sys.exit('audit-report.md and audit-findings.md are required in ' + folder)
    findings = parse_findings(findings_md)
    order = {'blocker': 0, 'major': 1, 'minor': 2}
    findings.sort(key=lambda f: (order.get(f['sev'].lower(), 3), f['id']))
    pages_dir = os.path.join(folder, pages)
    missing = [f['id'] for f in findings if re.match(r'\d+', f['page']) and not page_image(pages_dir, int(re.match(r'\d+', f['page']).group()))]
    body = (f'<section>{md(report)}</section>'
            f'<section class="part"><h1>Findings with the pages they are about</h1>'
            f'<p class="meta">{len(findings)} findings, blockers first. Each card shows the page the finding is about.</p>'
            + ''.join(card(f, pages_dir) for f in findings) + '</section>')
    if revision:
        body += f'<section class="part" id="revision-request">{md(revision)}</section>'
    if fix:
        body += f'<section class="part" id="fix-prompt">{md(fix)}</section>'
    doc = f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body>{body}</body></html>'
    return doc, {'findings': findings, 'missing': missing, 'fix_prompt': bool(fix), 'notes': plain_language_notes(report)}


def write_pdf(doc, out):
    """Print the HTML to an A4 PDF with page numbers."""
    tmp = os.path.abspath(out) + '.html'
    with open(tmp, 'w', encoding='utf-8') as fh:
        fh.write(doc)
    from playwright.sync_api import sync_playwright
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            pg = b.new_page()
            pg.goto('file://' + tmp, wait_until='load')
            pg.pdf(path=out, format='A4', print_background=True,
                   display_header_footer=True, header_template='<span></span>',
                   footer_template='<div style="font-size:7pt;color:#888;width:100%;text-align:center"><span class="pageNumber"></span> / <span class="totalPages"></span></div>',
                   margin={'top': '16mm', 'bottom': '16mm', 'left': '14mm', 'right': '14mm'})
            b.close()
    finally:
        os.remove(tmp)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('folder')
    ap.add_argument('--out', default='audit.pdf')
    ap.add_argument('--pages', default='pages')
    a = ap.parse_args()
    doc, info = build_html(a.folder, a.pages)
    findings, missing = info['findings'], info['missing']
    write_pdf(doc, a.out)
    print(f'{a.out}: {len(findings)} findings' + (f'; no page image for {", ".join(missing)}' if missing else '')
          + ('; the fix prompt is the last section' if info['fix_prompt'] else '; no fix-prompt.md in the folder'))
    for n in info['notes']:
        print('plain language: ' + n)


if __name__ == '__main__':
    main()
