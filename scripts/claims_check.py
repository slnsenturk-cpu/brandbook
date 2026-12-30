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
    installed, available, operational, launched, certified (add the words of the
    book's own language in brand.json voice.statusWords)

What reads as a claim, in any language and any trade:
  - a percentage, before or after the number (99.9%, %99,9), a multiple (3x), a unit of
    power or data (50 kW), a number with a scale word or suffix (1.5 billion, 1,5 milyar,
    $2M), a number followed by + (500+), a year, a named certification (ISO 14001, SOC 2)
  - in data-copy: any other number with a word after it (40 branches, 28 kişilik ekip)
  - in an embedded page, where a screen is full of sample numbers: a number whose noun is in
    CLAIM_NOUNS or in brand.json voice.claimNouns
A number that is none of these (a price in a sample cart, a page count) is counted and listed as
"read these yourself", never passed in silence.

What counts as published: every string under voice.publishedClaims in brand.json
(any nesting), plus approved lines (voice.tagline, voice.lines, voice.signatures,
voice.linesApproved, voice.approvedLines). A figure passes if a published string holds the
same number with the same percent sign, currency, scale or unit; a number that is only a count
must also share a word with the published string. 2,487 and 2.487 are the same number.
A status passes if the same place-and-status pair is published. Elements marked
data-placeholder or data-allow-claim are skipped.

Figures that are specifications of the system itself (px, pt, mm, ms, em, rem,
hex colors, contrast ratios, 16:9, 1920 x 1080), dates and list numbers (01, 02) are not claims.

Exit 0: every statement read is published. Exit 1: a statement is not published. Exit 2: the book
marks no example copy and embeds no page, so no figure was checked; that is not a pass.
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
    copy: [...pg.querySelectorAll('[data-copy]')].map(textOf).join(' ¦ '),
    blocks: pg.querySelectorAll('[data-copy]').length,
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


# Nouns that make a bare number a claim inside an embedded page. Trade words of one brand go in
# brand.json voice.claimNouns, not here.
CLAIM_NOUNS = (r'(customers?|clients?|users?|members?|merchants?|teams?|compan(?:y|ies)|brands?|partners?|employees?|people|'
               r'countries|cities|offices|stores?|sites?|locations?|integrations?|connections?|banks?|transactions?|payments?|orders?|'
               r'downloads?|installs?|reviews?|stars?|projects?|years?|hours?|awards?|uptime|availability|latency|'
               r'less|more|fewer|faster|slower|cheaper|higher|lower|saved?|savings?|'
               r'gpus?|servers?|nodes?|pods?|racks?|tenants?|pue|energy|power|water|co2|carbon|capacity)')
NUM = r'\d{1,3}(?:[.,\u00a0\u202f\u2019]\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?'
SPEC = r'\s*(?:px|pt|mm|cm|ms|em|rem|vw|vh|fps|dpi|:\s?\d|\u00d7|x\s?\d|\u00b0)'
SCALES = {'k': 'thousand', 'thousand': 'thousand', 'bin': 'thousand', 'tausend': 'thousand', 'mille': 'thousand', 'mil': 'thousand',
          'm': 'million', 'mn': 'million', 'mio': 'million', 'million': 'million', 'millions': 'million', 'milyon': 'million',
          'millionen': 'million', 'millones': 'million', 'milioni': 'million',
          'b': 'billion', 'bn': 'billion', 'billion': 'billion', 'billions': 'billion', 'milyar': 'billion', 'mrd': 'billion',
          'milliarden': 'billion', 'milliard': 'billion', 'milliards': 'billion', 'miliardi': 'billion',
          't': 'trillion', 'tn': 'trillion', 'trillion': 'trillion', 'trilyon': 'trillion'}
# one letter is a scale only when it touches the number: $2M, 10k. "3 m" is a length.
SCALE_WORDS = '|'.join(sorted((w for w in SCALES if len(w) > 2), key=len, reverse=True))
CURRENCY = {'$': 'usd', 'usd': 'usd', '\u20ac': 'eur', 'eur': 'eur', '\u00a3': 'gbp', 'gbp': 'gbp', '\u20ba': 'try', 'tl': 'try', 'try': 'try',
            '\u00a5': 'jpy', 'jpy': 'jpy', '\u20b9': 'inr', 'inr': 'inr', 'chf': 'chf', 'kr': 'kr'}
MONTHS = (r'(?:january|february|march|april|may|june|july|august|september|october|november|december|'
          r'jan|feb|mar|apr|jun|jul|aug|sept?|oct|nov|dec|'
          r'ocak|\u015fubat|mart|nisan|may\u0131s|haziran|temmuz|a\u011fustos|eyl\u00fcl|ekim|kas\u0131m|aral\u0131k|'
          r'januar|februar|m\u00e4rz|mai|juni|juli|oktober|dezember|'
          r'janvier|f\u00e9vrier|mars|avril|juin|juillet|ao\u00fbt|septembre|octobre|novembre|d\u00e9cembre|'
          r'enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre)')
CERT = re.compile(r'\b(ISO(?:/IEC)?\s?\d{4,5}|PCI[\s-]?DSS|SOC\s?[123]|HIPAA|FedRAMP)\b')
FIG = re.compile(
    r'(?<![\w#.,\u2019\u00d7])(?P<pre>[%$\u20ac\u00a3\u20ba\u00a5\u20b9])?\s?(?P<num>' + NUM + r')'
    r'(?:(?P<abbr>(?:bn|mn|tn|[kKMBT])(?![\w]))|\s?(?P<scale>' + SCALE_WORDS + r')\b)?'
    r'\s?(?P<suf>%|\+|(?:x|kw|mw|gw|tb|pb|kwh|mwh)\b)?'
    r'(?:\s?(?P<cur>\$|\u20ac|\u00a3|\u20ba|(?:usd|eur|gbp|tl|try|chf)\b))?', re.I)


# a big figure and its unit are often two elements: "2,487" "million". \u2022 is the seam between them.
SEAM = re.compile(r'(?<=\d)\s\u2022\s(?=(?:%|\+|\$|\u20ac|\u00a3|\u20ba)|(?:' + SCALE_WORDS + r'|usd|eur|gbp|tl|kw|mw|gw)\b)|(?<=[%$\u20ac\u00a3\u20ba])\s\u2022\s(?=\d)', re.I)


def canon(num):
    """One spelling for a number: 2,487 and 2.487 are the same, and so are 10,000 and 10.000."""
    return re.sub(r'[,\u00a0\u202f\u2019]', '.', num)


FILLER = {'more', 'than', 'over', 'the', 'and', 'our', 'fazla', 'den', 'dan', 'ten', 'tan', 'a\u015fk\u0131n', 'als', 'mehr', 'plus', 'que', 'm\u00e1s'}


def words(text):
    """The first words after a number, shortened to a stem so an inflected word still matches."""
    return {w[:5] for w in re.findall(r'[^\W\d_]{3,}', text.lower())[:5] if w not in FILLER}


def figures(text, copy=True, nouns=None):
    """Numbers in a text that read as facts: [{value, num, kind, near, at}], and the rest.

    kind is 'percent', 'x', a unit, a currency and scale ('usd million'), 'plus', 'year', 'cert' or
    'count'. copy: the text is example copy, so a number with a word after it is a claim; without it
    only a number whose noun is known is. Returns (claims, unjudged)."""
    noun = re.compile(r'[\s\u00b7\u2022|:+-]{0,6}(?:[^\W\d_]+\s+){0,2}' + (nouns or CLAIM_NOUNS) + r'\b', re.I)
    text = SEAM.sub(' ', text)
    claims, rest = [], []
    for m in CERT.finditer(text):
        claims.append({'value': m.group(1), 'num': re.sub(r'[\s-]', '', m.group(1)).lower(), 'kind': 'cert', 'near': set(), 'at': m.start()})
    certs = [(m.start(), m.end()) for m in CERT.finditer(text)]
    for m in FIG.finditer(text):
        a, b = m.span()
        raw, num, after, before = m.group().strip(), m.group('num'), text[b:b + 48], text[max(0, a - 16):a]
        if any(x <= m.start('num') < y for x, y in certs):
            continue
        pre, suf = m.group('pre') or '', (m.group('suf') or '').lower()
        scale = SCALES.get((m.group('scale') or m.group('abbr') or '').lower(), '')
        cur = CURRENCY.get((pre if pre != '%' else '') or (m.group('cur') or '').lower(), '')
        item = {'value': raw, 'num': canon(num), 'near': words(after), 'at': m.start('num')}
        if re.fullmatch(r'0\d', num) or re.match(SPEC, text[m.end('num'):], re.I) or re.search(r'\d\s?(?:[:\u00d7]|x)\s?$', before):
            continue  # list numbering, a measure of the system, a ratio or a size
        if not scale and not suf and not cur and re.match(r'[.\s]*' + MONTHS + r'\b', after, re.I):
            continue  # a day in a date
        if not scale and not suf and not cur and re.match(r'\s*(?:of|von|sur|di|/)\s*\d', after, re.I):
            rest.append(raw)  # "2 of 4"
            continue
        if pre == '%' or suf == '%':
            item['kind'] = 'percent'
        elif suf and suf != '+':
            item['kind'] = suf
        elif scale:
            item['kind'] = (cur + ' ' + scale).strip()
        elif suf == '+':
            item['kind'] = 'plus'
        elif re.fullmatch(r'(?:19[9]\d|20\d\d)', num) and not cur:
            item['kind'] = 'year'
        elif cur:
            rest.append(raw)  # an amount: a price in a sample cart, or a claim. A person decides.
            continue
        elif noun.match(after) or (copy and re.match(r'(?:\s\u2022\s|[\s\u2019\'-]{0,2})[^\W\d_]{2,}', after)):
            item['kind'] = 'count'
        else:
            rest.append(raw)
            continue
        claims.append(item)
    return claims, rest


def published(item, corpus):
    """True when a published string holds the same statement."""
    for c in corpus:
        if c['num'] != item['num']:
            continue
        count = ('count', 'plus')
        if item['kind'] in count:
            if c['kind'] in count and (item['near'] & c['near'] or not item['near']):
                return True
        elif c['kind'] == item['kind'] or c['kind'].split(' ')[-1] == item['kind'] or item['kind'] == 'year':
            return True
    return False


STOP = {'The', 'This', 'That', 'It', 'What', 'Which', 'Something', 'Everything', 'One', 'A', 'An', 'Go', 'Status'}


def statuses(text, extra=()):
    """Status labels ("LISBON \u00b7 ACTIVE", "Lisbon: live") and sentences ("Lisbon is active")."""
    status = STATUS if not extra else STATUS[:-1] + '|' + '|'.join(re.escape(w) for w in extra) + ')'
    out = []
    for m in re.finditer(r'\b([^\W\d_][\w-]+)\s*[\u00b7:|]\s*(?i:' + status + r')\b', text):
        if m.group(1)[0].isupper() and m.group(1) not in STOP:
            out.append((m.group(1), m.group(2).lower()))
    for m in re.finditer(r'\b([^\W\d_][^\W\d_]{2,})\s+(?:is|are)\s+(?:now\s+)?(?i:' + status + r')\b', text):
        if m.group(1)[0].isupper() and m.group(1) not in STOP:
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
    # 'water' and 'supporting' are read for brand.json files written before v1.5
    lines = [s for s in strings([v.get(k) for k in ('publishedClaims', 'tagline', 'supporting', 'lines', 'signatures', 'linesApproved', 'water', 'approvedLines')])]
    corpus = ' \n '.join(norm(s) for s in lines)
    if not corpus.strip():
        sys.exit('no voice.publishedClaims in brand.json: read the live site and record its claims first')
    known = [f for s in lines for f in figures(s)[0]]
    nouns = CLAIM_NOUNS
    if v.get('claimNouns'):
        nouns = CLAIM_NOUNS[:-1] + '|' + '|'.join(re.escape(w) for w in v['claimNouns']) + ')'
    status_words = v.get('statusWords') or []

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

    found, seen, unjudged, read = [], set(), [], 0

    def pair_published(place, st):
        return any(s in corpus for s in (f'{place} {st}'.lower(), f'{st} at {place}'.lower(), f'{st} in {place}'.lower()))

    def check(text, where, copy):
        nonlocal read
        claims, rest = figures(text, copy, nouns)
        read += len(claims)
        unjudged.extend((where, r) for r in rest)
        for f in claims:
            if not published(f, known) and (f['value'], where) not in seen:
                seen.add((f['value'], where))
                found.append({'kind': 'figure', 'value': f['value'], 'where': where,
                              'context': text[max(0, f['at'] - 50): f['at'] + 60]})

    def check_status(text, where):
        for place, st in statuses(text, status_words):
            if not pair_published(place, st) and (f'{place} {st}'.lower(), where) not in seen:
                seen.add((f'{place} {st}'.lower(), where))
                found.append({'kind': 'status', 'value': f'{place} \u00b7 {st}', 'where': where, 'context': ''})

    for pgd in pages:
        where = f"p{pgd['page']}".replace('pp', 'p')
        if pgd['copy']:
            check(pgd['copy'], where, True)
        check_status(pgd['all'], where)
    for src, text in frame_text.items():
        check(text, src, False)
        check_status(text, src)

    blocks = sum(pgd['blocks'] for pgd in pages)
    print(f'read: {blocks} data-copy blocks, {len(frame_text)} embedded pages, {read} figures in them; '
          f'{len(known)} published figures; status labels on {len(pages)} pages')
    for f in found:
        print(f"{f['where']:<28} {f['kind']:<7} {f['value']:<28} {f['context']}")
    if unjudged:
        few = ', '.join(dict.fromkeys(f'{r} ({w})' for w, r in unjudged[:12]))
        more = ' \u2026' if len(unjudged) > 12 else ''
        print(f"{len(unjudged)} numbers are not clearly claims, read these yourself: {few}{more}")
    nothing = not blocks and not frame_text
    if nothing:
        loose = [f['value'] for pgd in pages for f in figures(pgd['all'], False, nouns)[0]]
        few = ', '.join(list(dict.fromkeys(loose))[:12])
        print('NOT CHECKED: figures: no element is marked data-copy and no local page is embedded. '
              + (f'The pages hold {len(loose)} figures outside data-copy, for example {few}. ' if loose else '')
              + 'Mark the example copy with data-copy and run again.')
    if found:
        print(f'\n{len(found)} statements not in voice.publishedClaims')
    elif not nothing:
        print('every statement read is published' if read else 'no figure in the example copy; nothing to compare')
    if a.json:
        json.dump({'found': found, 'read': {'copy': blocks, 'embedded': len(frame_text), 'figures': read},
                   'unjudged': [{'where': w, 'value': r} for w, r in unjudged]}, open(a.json, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    sys.exit(1 if found else 2 if nothing else 0)


if __name__ == '__main__':
    main()
