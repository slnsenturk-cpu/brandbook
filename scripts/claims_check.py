#!/usr/bin/env python3
"""Find statements of fact in the book that the organization does not publish.

  claims_check.py guidelines.html --brand brand.json [--pages "[data-page], section.page"] [--json out.json]

A guideline shows example copy: headlines, posts, status labels, website and
deck mockups. Readers copy it. Any figure or status in that copy must be one the
organization publishes today, or it must be marked as a placeholder.

What is scanned:
  - every embedded page (iframe), whole, hidden states included (menus, panels):
    these are the mockups
  - elements marked data-copy in the book's own pages (example copy)
  - status labels anywhere in the book: a place or product next to active, live,
    installed, available, operational, launched, certified

What counts as published: every string under voice.publishedClaims in brand.json
(any nesting), plus approved lines (voice.tagline, voice.lines, voice.signatures,
voice.linesApproved, voice.water.approved). A figure passes if the same number
appears in a published claim; a status passes if the same place-and-status pair
does. Elements marked data-placeholder or data-allow-claim are skipped.

Figures that are specifications of the system itself (px, pt, mm, ms, em, rem,
hex colors, contrast ratios) are not claims and are ignored.
Exit 1 if any statement is not published.
"""
import argparse, json, os, re, sys

STATUS = r'(active|live|installed|available|operational|launched|certified|running|online)'

JS = r"""
(sel) => {
  const skip = el => el.closest('[data-placeholder],[data-allow-claim],[data-allow-banned]');
  const textOf = root => {
    const out = [];
    const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    let n;
    while ((n = w.nextNode())) {
      const p = n.parentElement;
      if (!p || skip(p)) continue;
      const cs = getComputedStyle(p);
      if (cs.display === 'none' || cs.visibility === 'hidden') continue;
      const t = n.textContent.replace(/\s+/g, ' ').trim();
      if (t) out.push(t);
    }
    return out.join(' • ');
  };
  let pages = [...document.querySelectorAll(sel)];
  if (!pages.length) pages = [document.body];
  return pages.map((pg, i) => ({
    page: pg.getAttribute('data-page') || pg.id || String(i + 1),
    copy: [...pg.querySelectorAll('[data-copy]')].map(textOf).join(' • '),
    all: textOf(pg),
    frames: [...pg.querySelectorAll('iframe')].map(f => f.getAttribute('src') || '')
  }));
}
"""

FRAME_JS = r"""
() => {
  const out = [];
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let n;
  while ((n = w.nextNode())) {
    const p = n.parentElement;
    if (!p || p.closest('[data-placeholder],[data-allow-claim],script,style,noscript')) continue;
    const t = n.textContent.replace(/\s+/g, ' ').trim();
    if (t) out.push(t);
  }
  return out.join(' • ');
}
"""


def strings(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for v in x.values():
            yield from strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from strings(v)


def norm(s):
    return re.sub(r'\s+', ' ', s.replace('·', ' ').replace('•', ' ')).strip().lower()


CLAIM_NOUNS = r'(gpus?|b\d{3}|h\d{3}|servers?|nodes?|pods?|racks?|sites?|customers?|pue|energy|power|water|latency|uptime|availability|efficien|less|more|faster|cheaper|saving|co2|carbon|mw|kw|installed|capacity|tenants?)'


def figures(text):
    """Numbers that read as facts: with a unit, a year, or a claim noun right after them.
    Specifications of the system (px, pt, mm, ms, em, rem, hex, ratios) are not claims."""
    out = []
    for m in re.finditer(r'(?<![#\w.])(\d+(?:[.,]\d+)?)(\s*(?:%|x|kw|mw|gw|tb|pb)?)(?!\s*(?:px|pt|mm|ms|em|rem|:1|\u00d7|°))\b', text, re.I):
        num, unit = m.group(1), m.group(2).strip().lower()
        if re.fullmatch(r'0\d', num):
            continue  # list and navigation numbering (01, 02)
        after = text[m.end():m.end() + 40].lower()
        noun = re.match(r'[\s\u00b7\u2022|:-]{0,6}(?:\w+\s+){0,2}' + CLAIM_NOUNS, after)
        if len(num) == 4 and num.isdigit() and 1990 < int(num) < 2100:
            out.append((num, re.escape(num)))
        elif unit:
            out.append((num + unit, re.escape(num) + r'\s*' + re.escape(unit)))
        elif noun:
            out.append((f'{num} {noun.group(1)}', re.escape(num) + r'[\s\u00b7\u2022|:-]{0,6}(?:\w+\s+){0,2}' + re.escape(noun.group(1))))
    return out


STOP = {'The', 'This', 'That', 'It', 'What', 'Which', 'Something', 'Everything', 'One', 'A', 'An', 'Go', 'Status'}


def statuses(text):
    """Status labels ("PARIS \u00b7 ACTIVE", "Paris: live") and sentences ("Paris is active")."""
    out = []
    for m in re.finditer(r'\b([A-Z][A-Za-z-]{1,})\s*[\u00b7:|]\s*(?i:' + STATUS + r')\b', text):
        if m.group(1) not in STOP:
            out.append((m.group(1), m.group(2).lower()))
    for m in re.finditer(r'\b([A-Z][a-z]{2,})\s+(?:is|are)\s+(?:now\s+)?(?i:' + STATUS + r')\b', text):
        if m.group(1) not in STOP:
            out.append((m.group(1), m.group(2).lower()))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('html')
    ap.add_argument('--brand', required=True)
    ap.add_argument('--pages', default='[data-page], section.page')
    ap.add_argument('--json')
    a = ap.parse_args()
    b = json.load(open(a.brand, encoding='utf-8'))
    v = b.get('voice', {})
    corpus = ' \n '.join(norm(s) for s in strings([v.get(k) for k in ('publishedClaims', 'tagline', 'supporting', 'lines', 'signatures', 'linesApproved', 'water', 'approvedLines')]))
    if not corpus.strip():
        sys.exit('no voice.publishedClaims in brand.json: read the live site and record its claims first')

    from playwright.sync_api import sync_playwright
    root = os.path.dirname(os.path.abspath(a.html))
    with sync_playwright() as p:
        br = p.chromium.launch()
        pg = br.new_page(viewport={'width': 1440, 'height': 900})
        pg.goto('file://' + os.path.abspath(a.html), wait_until='load', timeout=180000)
        pg.wait_for_timeout(1000)
        pages = pg.evaluate(JS, a.pages)
        frame_text = {}
        for src in sorted({s.split('#')[0] for pgd in pages for s in pgd['frames'] if s and not s.startswith(('http', 'data:'))}):
            path = os.path.join(root, src)
            if os.path.isfile(path):
                fp = br.new_page(viewport={'width': 1440, 'height': 900})
                fp.goto('file://' + path, wait_until='load', timeout=60000)
                frame_text[src] = fp.evaluate(FRAME_JS)
                fp.close()
        br.close()

    found = []
    seen = set()

    def check(text, where):
        for f, pattern in figures(text):
            n = re.match(r'[\d.,]+', f).group()
            if not re.search(pattern, corpus) and (f, where) not in seen:
                seen.add((f, where))
                ctx = text[max(0, text.find(n) - 50): text.find(n) + 60]
                found.append({'kind': 'figure', 'value': f, 'where': where, 'context': ctx})
        for place, st in statuses(text):
            pair = f'{place} {st}'.lower()
            if pair not in corpus and f'{st} at {place}'.lower() not in corpus and f'{st} in {place}'.lower() not in corpus and (pair, where) not in seen:
                seen.add((pair, where))
                found.append({'kind': 'status', 'value': f'{place} · {st}', 'where': where, 'context': ''})

    for pgd in pages:
        if pgd['copy']:
            check(pgd['copy'], f"p{pgd['page']}".replace('pp', 'p'))
        for place, st in statuses(pgd['all']):
            pair = f'{place} {st}'.lower()
            if pair not in corpus and (pair, pgd['page']) not in seen:
                seen.add((pair, pgd['page']))
                found.append({'kind': 'status', 'value': f'{place} · {st}', 'where': pgd['page'], 'context': ''})
    for src, text in frame_text.items():
        check(text, src)

    for f in found:
        print(f"{f['where']:<28} {f['kind']:<7} {f['value']:<28} {f['context']}")
    print(f"\n{len(found)} statements not in voice.publishedClaims" if found else 'every statement is published')
    if a.json:
        json.dump(found, open(a.json, 'w'), indent=1, ensure_ascii=False)
    sys.exit(1 if found else 0)


if __name__ == '__main__':
    main()
