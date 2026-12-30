#!/usr/bin/env python3
"""The words of a book: a sheet to read aloud, and the differences between two editions.

  book_text.py sheet   guidelines.html --out check/text.md [--pages "[data-page]"] [--long 25]
  book_text.py compare <published.html | https://...> <source.html> [--pages "[data-page]"] [--md check/published.md]

sheet    writes every sentence of the book on a line of its own, page by page, without the layout. In a layout
         a stiff sentence hides behind the picture; on a plain sheet a native speaker hears it. It also names
         what is worth reading twice: sentences longer than --long words, three or more very short sentences in
         a row, and a sentence printed on more than one page. These are places to look at, not faults, and the
         sheet is not a pass: somebody who speaks the language reads it.
compare  finds what changed between the edition people see and the source it was built from. A published book
         gets edited where it stands: a word corrected in the hosted page, a rule rewritten by a colleague. The
         next build writes over it and nobody notices. Run it before every new edition is published, carry the
         changes you want into the source, and only then build.
         Pages are matched by their text, so an inserted page does not make every later page look changed.
         Pictures are compared by what they show, so a picture saved smaller is still the same picture. A picture
         that can only be reached on the internet is not compared.
         Exit 0: the same. Exit 1: they differ. Exit 2: no page was read.
"""
import argparse, difflib, os, re, sys
from collections import Counter, defaultdict

JS = r"""
sel => {
  let ps = [...document.querySelectorAll(sel)];
  if (!ps.length) ps = [];
  const BLOCK = /^(block|flex|grid|list-item|table|table-row|table-cell|table-caption|flow-root|inline-block|inline-flex|inline-grid)$/;
  const lines = root => {
    const out = [];
    let cur = '';
    const flush = () => { const t = cur.replace(/\s+/g, ' ').trim(); if (t) out.push(t); cur = ''; };
    const walk = n => {
      if (n.nodeType === 3) { cur += n.textContent; return; }
      if (n.nodeType !== 1 || /^(SCRIPT|STYLE|TEMPLATE|NOSCRIPT|IFRAME)$/.test(n.tagName)) return;
      if (n.tagName === 'BR') { cur += ' '; return; }
      const cs = getComputedStyle(n);
      if (cs.display === 'none') return;
      const b = BLOCK.test(cs.display) || n instanceof SVGElement && n.tagName === 'text';
      const gap = v => !b && parseFloat(v) >= 2;   // two words that only a margin keeps apart are two words
      if (b) flush();
      if (gap(cs.marginLeft) || gap(cs.paddingLeft)) cur += ' ';
      n.childNodes.forEach(walk);
      if (gap(cs.marginRight) || gap(cs.paddingRight)) cur += ' ';
      if (b) flush();
    };
    walk(root); flush();
    return out;
  };
  return ps.map((p, i) => {
    const h = p.querySelector('h1, h2, h3');
    return {id: p.getAttribute('data-page') || p.id || String(i + 1), n: i + 1, title: h ? h.innerText.replace(/\s+/g, ' ').trim() : '', lines: lines(p),
            pics: [...p.querySelectorAll('img')].map(x => x.getAttribute('src') || '')};
  });
}
"""


def read(target, sel):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={'width': 1440, 'height': 900}, reduced_motion='reduce')
        web = re.match(r'https?://', target)
        pg.goto(target if web else 'file://' + os.path.abspath(target), wait_until='load', timeout=300000)
        pg.wait_for_timeout(1500)
        pages = pg.evaluate(JS, sel)
        b.close()
    base = None if web else os.path.dirname(os.path.abspath(target))
    for x in pages:
        x['pics'] = [look(t, base) for t in x['pics']]
    return pages


SEEN = {}


def look(src, base):
    """What a picture shows: a small gray copy, so the same picture saved smaller or in another format counts as the same.
    A drawing (SVG) is compared by its code. None when it cannot be read here."""
    if src in SEEN:
        return SEEN[src]
    raw = None
    if src.startswith('data:'):
        import base64
        from urllib.parse import unquote_to_bytes
        head, _, body = src.partition(',')
        raw = base64.b64decode(body) if 'base64' in head else unquote_to_bytes(body)
    elif base:
        p = os.path.normpath(os.path.join(base, re.split(r'[?#]', src)[0]))
        raw = open(p, 'rb').read() if os.path.isfile(p) else None
    out = None
    if raw:
        try:
            import io
            from PIL import Image
            im = Image.open(io.BytesIO(raw)).convert('RGBA')
            flat = Image.new('RGBA', im.size, (128, 128, 128, 255))
            flat.alpha_composite(im)
            out = (im.width / im.height, list(flat.convert('L').resize((24, 24), Image.BOX).tobytes()))
        except Exception:
            out = re.sub(rb'\s+', b' ', raw).strip()
    SEEN[src] = out
    return out


def other_picture(x, y):
    if x is None or y is None:
        return False
    if isinstance(x, tuple) and isinstance(y, tuple):
        far = [abs(p - q) for p, q in zip(x[1], y[1])]
        return abs(x[0] / y[0] - 1) > .03 or sum(far) / len(far) > 3 or sorted(far)[-6] > 24
    return x != y


def sentences(line):
    """Cut after . ! ? and the quote that closes it, not after a number (3.5), an initial or a short form (e.g. Dr. vb.)."""
    out, start = [], 0
    for m in re.finditer(r'[.!?\u2026]+["\u201d\u2019\u00bb)]*\s+(?=[^\s])', line):
        before = re.search(r'(\S+)$', line[start:m.start()])
        word = before.group(1) if before else ''
        nxt = line[m.end()]
        if line[m.start()] == '.' and (len(word) <= 3 and not word.isdigit() and word[:1].isalpha() and not word.isupper() and nxt.islower() or '.' in word or nxt.islower() or len(word) == 1):
            continue
        if word.isdigit() and nxt.islower():
            continue
        out.append(line[start:m.end()].strip())
        start = m.end()
    out.append(line[start:].strip())
    return [s for s in out if s]


def words(s):
    return len(re.findall(r'[^\W_]+(?:[\u2019\'\-][^\W_]+)*', s))


def sheet(a):
    pages = read(a.book, a.pages)
    if not pages:
        print(f'NOT READ: no element matches {a.pages} in {a.book}')
        sys.exit(2)
    o, long, short, where = [f'# {os.path.basename(a.book)}: every sentence', ''], [], [], defaultdict(set)
    total = 0
    for p in pages:
        o += ['', f'## {p["id"]}' + (f' · {p["title"]}' if p['title'] else ''), '']
        for line in p['lines']:
            ss = sentences(line)
            run = 0
            for s in ss:
                total += 1
                n = words(s)
                whole = bool(re.search(r'[.!?\u2026]["\u201d\u2019\u00bb)]*$', s))
                note = ''
                if n > a.long:
                    long.append((p['id'], n, s))
                    note = f'  ({n} words)'
                run = run + 1 if whole and n <= 4 else 0
                if run == 3:
                    short.append((p['id'], s))
                    note += '  (third very short sentence in a row)'
                if whole and n >= 5:
                    where[s].add(p['id'])
                o.append(f'- {s}{note}')
    again = sorted(((len(v), k, v) for k, v in where.items() if len(v) > 1), key=lambda x: -x[0])
    top = ['', '## Worth reading twice', '']
    top += [f'- {i}: {n} words. {s}' for i, n, s in long] + [f'- {i}: three or more very short sentences in a row, up to "{s}"' for i, s in short]
    top += [f'- on {n} pages ({", ".join(sorted(v)[:8])}): {s}' for n, s, v in again[:40]]
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    open(a.out, 'w', encoding='utf-8').write('\n'.join(o[:2] + top + o[2:]) + '\n')
    print(f'{total} sentences and labels from {len(pages)} pages in {a.out}')
    print(f'worth reading twice: {len(long)} longer than {a.long} words, {len(short)} runs of very short sentences, {len(again)} printed on more than one page')
    print('Not a pass: a native speaker of the book\'s language reads the sheet aloud')


def match(A, B):
    """Pairs of pages that are the same page: equal ids and titles first, then the closest text, in order."""
    key = lambda p: '\n'.join(p['lines'])
    ka, kb = [key(p) for p in A], [key(p) for p in B]
    pairs, free_a, free_b = {}, set(range(len(A))), set(range(len(B)))

    def take(i, j):
        pairs[i] = j
        free_a.discard(i)
        free_b.discard(j)
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, ka, kb, autojunk=False).get_opcodes():
        if tag == 'equal':
            for i, j in zip(range(i1, i2), range(j1, j2)):
                take(i, j)
    count = Counter(p['title'].lower() for p in A if p['title'])
    count_b = Counter(p['title'].lower() for p in B if p['title'])
    byt = {p['title'].lower(): j for j, p in enumerate(B) if p['title'] and count_b[p['title'].lower()] == 1}
    for i in sorted(free_a.copy()):
        t = A[i]['title'].lower()
        if t and count[t] == 1 and byt.get(t) in free_b:
            take(i, byt[t])
    sa, sb = [set(p['lines']) for p in A], [set(p['lines']) for p in B]
    scored = sorted(((len(sa[i] & sb[j]) / max(1, min(len(sa[i]), len(sb[j]))) + (.1 if A[i]['id'] == B[j]['id'] else 0), i, j) for i in free_a for j in free_b), reverse=True)
    for s, i, j in scored:
        if s >= .4 and i in free_a and j in free_b:
            take(i, j)
    for i in sorted(free_a.copy()):  # a page rewritten from top to bottom still sits between the same neighbours
        j = pairs.get(i - 1, -2) + 1
        if j in free_b and A[i]['id'] == B[j]['id']:
            take(i, j)
    return pairs, sorted(free_a), sorted(free_b)


def nums(s):
    return re.findall(r'\d+(?:[.,]\d+)*', s)


def compare(a):
    A, B = read(a.published, a.pages), read(a.source, a.pages)
    if not A or not B:
        print(f'NOT READ: no element matches {a.pages} in ' + (a.published if not A else a.source))
        sys.exit(2)
    pairs, only_a, only_b = match(A, B)
    o, changed, figures, pics = ['# Published and source', '', f'- published: {a.published}, {len(A)} pages', f'- source: {a.source}, {len(B)} pages', ''], 0, 0, 0
    for i in only_a:
        o += [f'## Only in the published edition: {A[i]["id"]} · {A[i]["title"]}', ''] + [f'- {x}' for x in A[i]['lines'][:12]] + ['']
    for j in only_b:
        o += [f'## Only in the source: {B[j]["id"]} · {B[j]["title"]}', '']
    # the page number itself changes on every later page when one page is added: not a change of the page
    drop = lambda p: [x for x in p['lines'] if not (x.isdigit() and int(x) in range(p['n'] - 2, p['n'] + 3))]
    for i, j in sorted(pairs.items()):
        x, y = drop(A[i]), drop(B[j])
        diff = []
        if x != y:
            for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, x, y, autojunk=False).get_opcodes():
                if tag == 'equal':
                    continue
                was, now = ' / '.join(x[i1:i2]), ' / '.join(y[j1:j2])
                if sorted(re.sub(r'\W+', '', was)) == sorted(re.sub(r'\W+', '', now)) and was.replace(' / ', ' ').split() == now.replace(' / ', ' ').split():
                    continue  # the same words on other lines
                fig = Counter(nums(was)) != Counter(nums(now))
                figures += fig
                diff.append((fig, was, now))
        p = [k for k in range(min(len(A[i]['pics']), len(B[j]['pics']))) if other_picture(A[i]['pics'][k], B[j]['pics'][k])]
        npic = len(A[i]['pics']) != len(B[j]['pics'])
        if diff:
            changed += 1
        if p or npic:
            pics += 1
        if diff or p or npic:
            o += [f'## {A[i]["id"]} · {A[i]["title"] or B[j]["title"]}' + (f' (page {B[j]["id"]} in the source)' if A[i]['id'] != B[j]['id'] else ''), '']
            for fig, was, now in sorted(diff, key=lambda d: not d[0]):
                o += [('- **a figure changed**' if fig else '-') + '', f'  - published: {was or "(nothing)"}', f'  - source: {now or "(nothing)"}']
            if npic:
                o.append(f'- pictures: {len(A[i]["pics"])} published, {len(B[j]["pics"])} in the source')
            elif p:
                o.append(f'- pictures that differ: number {", ".join(str(k + 1) for k in p)} on the page')
            o.append('')
    same = not (changed or pics or only_a or only_b)
    text = '\n'.join(o) + '\n'
    if a.md:
        os.makedirs(os.path.dirname(os.path.abspath(a.md)), exist_ok=True)
        open(a.md, 'w', encoding='utf-8').write(text)
    else:
        print(text)
    print('the same text and pictures' if same else
          f'pages with other text: {changed} (places with another figure: {figures}); with other pictures: {pics}; only published: {len(only_a)}; only in the source: {len(only_b)}')
    if not same:
        print('Carry into the source what should stay before the next edition is published: publishing the source as it is takes these changes away')
    sys.exit(0 if same else 1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('sheet')
    p.add_argument('book')
    p.add_argument('--out', required=True)
    p.add_argument('--long', type=int, default=25)
    q = sub.add_parser('compare')
    q.add_argument('published')
    q.add_argument('source')
    q.add_argument('--md')
    for x in (p, q):
        x.add_argument('--pages', default='[data-page]')
    a = ap.parse_args()
    (sheet if a.cmd == 'sheet' else compare)(a)


if __name__ == '__main__':
    main()
