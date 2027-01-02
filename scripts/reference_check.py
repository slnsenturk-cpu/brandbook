#!/usr/bin/env python3
"""Keep a reference a reference: what was taken from it as an idea, what was left, and whether that held.

  reference_check.py brand.json [guidelines.html] [--sheet check/references.png] [--md check/references.md]
                     [--labels labels.json] [--final]

"Make it like this" comes with a picture somebody else made. Its idea may be used; its drawing, words and
arrangement belong to somebody. Nobody can say afterwards which was which, unless it is written down at the
moment the picture is opened.

brand.json records them in `references` (a list, for the work, never printed in the book):
  {"name": "Railway poster, 1930s", "file": "references/poster.jpg",   the picture, beside brand.json
   "from": "the owner", "date": "YYYY-MM-DD", "address": "...",        who showed it, where it is from
   "took": ["one large object on an empty ground"],     the idea, in words that fit any brand
   "left": ["the locomotive", "the lettering"],         what makes it that piece and no other
   "words": ["The fast way north"],                     its slogans and names, when it has any
   "pages": ["61", "64"],                               the pages of the book drawn after it
   "compared": {"by": "...", "date": "...", "result": "..."}}          the look at the end, by a person

Checks: every reference says what was taken and what was left. The book has the pages it names. None of its
words stand in the book. Its picture is not in the book, also mirrored, resized or recolored (a page that
shows it on purpose puts it inside data-reference with the label "Reference, not <brand>").
--sheet lays each reference beside the pages drawn after it. Whether they look too much alike is for a person
to say: this script knows a copied file, not a copied idea, and it does not find a picture that was cropped
or redrawn. --final also fails a reference nobody has compared yet; use it before delivery.
This is about originality, not a legal opinion.
Exit 1 when a check fails. Exit 2 when no reference is recorded.

Install: pip install playwright pillow numpy && python -m playwright install chromium
"""
import argparse, base64, html, io, json, os, re, sys
from urllib.parse import unquote

LABELS = {'took': 'Taken as an idea', 'left': 'Left where it is', 'reference': 'Reference', 'pages': 'Drawn after it', 'page': 'Page',
          'none': 'No page recorded', 'nofile': 'No picture on file'}

READ_JS = r"""
(sel) => {
  let pages = [...document.querySelectorAll(sel)];
  if (!pages.length) pages = [document.body];
  return pages.map((p, i) => ({
    id: p.getAttribute('data-page') || p.id || String(i + 1), text: p.innerText || '',
    pics: [...p.querySelectorAll('img')].filter(x => !x.closest('[data-reference]')).map(x => x.getAttribute('src') || '')
      .concat([...p.querySelectorAll('*')].filter(x => !x.closest('[data-reference]')).map(x => (getComputedStyle(x).backgroundImage.match(/url\("([^"]+)"\)/) || [])[1]).filter(Boolean)),
  }));
}
"""


def prints(im):
    """Two fingerprints of a picture, as it is and mirrored: which of two neighbors is lighter, 16 x 16 times."""
    import numpy as np
    from PIL import Image, ImageOps
    g = ImageOps.autocontrast(im.convert('L'))
    out = []
    for x in (g, ImageOps.mirror(g)):
        a = np.asarray(x.resize((17, 16), Image.LANCZOS)).astype(int)
        out.append((a[:, 1:] > a[:, :-1]).flatten())
    return out


def picture(src, base):
    """The picture a src names: a data: address or a local file. None for vectors and anything else."""
    from PIL import Image
    try:
        if src.startswith('data:'):
            head, _, body = src.partition(',')
            raw = base64.b64decode(body) if ';base64' in head else unquote(body).encode()
        else:
            path = unquote(re.sub(r'^file://', '', src).split('#')[0].split('?')[0])
            raw = open(path if os.path.isabs(path) else os.path.join(base, path), 'rb').read()
        return Image.open(io.BytesIO(raw)).convert('RGB')
    except Exception:
        return None


def flat(im):
    """A picture with hardly any detail gives a fingerprint that fits everything."""
    import numpy as np
    return np.asarray(im.convert('L').resize((32, 32))).std() < 8


def words(t):
    return re.sub(r'[\W_]+', ' ', t.lower()).strip()


def sheet(refs, shots, path, T, base):
    from playwright.sync_api import sync_playwright
    esc, rows = html.escape, ''
    for r in refs:
        f = os.path.join(base, r['file']) if r.get('file') else ''
        pic = picture(f, base) if f else None
        if pic:
            pic.thumbnail((1100, 1100))
            b = io.BytesIO()
            pic.save(b, 'JPEG', quality=88)
            left = f'<img src="data:image/jpeg;base64,{base64.b64encode(b.getvalue()).decode()}">'
        else:
            left = f'<p class="no">{esc(T["nofile"])}</p>'
        lst = lambda k: f'<h3>{esc(T[k])}</h3><ul>' + ''.join(f'<li>{esc(x)}</li>' for x in r.get(k) or ['?']) + '</ul>'
        own = ''.join(f'<figure><img src="data:image/png;base64,{base64.b64encode(shots[str(p)]).decode()}"><figcaption>{esc(T["page"])} {esc(str(p))}</figcaption></figure>'
                      for p in r.get('pages') or [] if str(p) in shots)
        rows += (f'<section><div><h3>{esc(T["reference"])}</h3><h2>{esc(r.get("name") or "")}</h2>{left}<div class="two"><div>{lst("took")}</div><div>{lst("left")}</div></div></div>'
                 f'<div><h3>{esc(T["pages"])}</h3><div class="own">{own or "<p class=no>" + esc(T["none"]) + "</p>"}</div></div></section>')
    doc = ('<!doctype html><meta charset="utf-8"><style>*{box-sizing:border-box;margin:0}body{width:1600px;padding:48px;background:#fff;color:#111;font:16px/24px system-ui,sans-serif}'
           'section{display:grid;grid-template-columns:600px 1fr;gap:64px;padding:32px 0 48px;border-top:1px solid #ccc}h2{font-size:24px;line-height:32px;margin:4px 0 16px}h3{font-size:14px;line-height:24px;color:#555}'
           'img{display:block;max-width:100%;max-height:640px}.own{display:grid;grid-template-columns:1fr 1fr;gap:24px;margin-top:8px}.own img{width:100%;outline:1px solid #ddd}figcaption{margin-top:4px;color:#555}'
           '.two{display:grid;grid-template-columns:1fr 1fr;gap:24px;margin-top:16px}ul{padding-left:18px}.no{color:#777}</style>' + rows)
    with sync_playwright() as p:
        br = p.chromium.launch()
        pg = br.new_page(viewport={'width': 1600, 'height': 200})
        pg.set_content(doc)
        pg.screenshot(path=path, full_page=True)
        br.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('brand')
    ap.add_argument('html', nargs='?')
    ap.add_argument('--pages', default='[data-page]', help='CSS selector for one page (default: [data-page])')
    ap.add_argument('--sheet')
    ap.add_argument('--labels', help=f'JSON with the words of the sheet in another language: {", ".join(LABELS)}')
    ap.add_argument('--final', action='store_true', help='before delivery: also fail a reference nobody has compared')
    ap.add_argument('--md')
    a = ap.parse_args()
    refs = json.load(open(a.brand, encoding='utf-8')).get('references') or []
    if not refs:
        sys.stderr.write(f'reference_check: no "references" in {a.brand}. When nobody showed one, there is nothing to check.\n')
        sys.exit(2)
    base = os.path.dirname(os.path.abspath(a.brand))
    T = dict(LABELS, **(json.load(open(a.labels, encoding='utf-8')) if a.labels else {}))
    fails, notes, still, known, used = [], [], [], [], {}
    for i, r in enumerate(refs):
        n = r.get('name') or f'(reference {i + 1})'
        if not r.get('took'):
            fails.append(f'{n}: what was taken as an idea is not written down ("took")')
        if not r.get('left'):
            fails.append(f'{n}: what was left is not written down ("left")')
        same = {words(x) for x in r.get('took') or []} & {words(x) for x in r.get('left') or []}
        if same:
            fails.append(f'{n}: taken and left at once: {", ".join(sorted(same))}')
        if r.get('file'):
            im = picture(os.path.join(base, r['file']), base)
            if im is None:
                fails.append(f'{n}: {r["file"]} cannot be read as a picture')
            elif flat(im):
                notes.append(f'{n}: too little detail in the picture to look for it in the book')
            else:
                known.append((n, prints(im)))
        elif not r.get('address'):
            fails.append(f'{n}: neither the picture ("file") nor its address is recorded')
        if not (r.get('compared') or {}).get('date'):
            still.append(n)
    shots = {}
    if a.html:
        from playwright.sync_api import sync_playwright
        need = {str(p) for r in refs for p in r.get('pages') or []}
        with sync_playwright() as p:
            br = p.chromium.launch()
            pg = br.new_page(viewport={'width': 1440, 'height': 900})
            pg.goto('file://' + os.path.abspath(a.html), wait_until='load', timeout=180000)
            pg.wait_for_timeout(1000)
            book = pg.evaluate(READ_JS, a.pages)
            if a.sheet:
                loc = pg.locator(a.pages)
                for i, x in enumerate(book):
                    if x['id'] in need and loc.count() > i:
                        loc.nth(i).scroll_into_view_if_needed()
                        pg.wait_for_timeout(300)
                        shots[x['id']] = loc.nth(i).screenshot()
            br.close()
        ids, here = {x['id'] for x in book}, os.path.dirname(os.path.abspath(a.html))
        for r in refs:
            n = r.get('name') or ''
            gone = [str(p) for p in r.get('pages') or [] if str(p) not in ids]
            if gone:
                fails.append(f'{n}: the book has no page {", ".join(gone)}')
            for w in r.get('words') or []:
                on = [x['id'] for x in book if words(w) and f' {words(w)} ' in f' {words(x["text"])} ']
                if on:
                    fails.append(f'{n}: its words "{w}" stand in the book (page {", ".join(on[:5])})')
        seen = {}
        for x in book:
            for s in set(x['pics']):
                if known and s and s not in seen:
                    im = picture(s, here)
                    seen[s] = prints(im)[0] if im is not None and not flat(im) else None
                if known and seen.get(s) is not None:
                    for n, fp in known:
                        if min(int((seen[s] != f).sum()) for f in fp) <= 24:  # of 256. Tried on 160 pictures: copies made small, gray, tinted, mirrored differ in less, others in more
                            used.setdefault(n, []).append(x['id'])
        for n, on in used.items():
            fails.append(f'{n}: its own picture is in the book (page {", ".join(dict.fromkeys(on))}). Draw your own, or put it inside data-reference with its label')
        notes.append(f'{len(book)} pages and {len(seen)} pictures of the book read')
    if still and a.final:
        fails += [f'{n}: nobody has laid it beside the finished pages ("compared")' for n in still]
    out = ['# References', '', f'{len(refs)} recorded.', '', '## Failures', ''] + ([f'- {f}' for f in fails] or ['None.'])
    if still and not a.final:
        out += ['', '## Still to compare before delivery', ''] + [f'- {n}' for n in still]
    if notes:
        out += ['', '## Notes', ''] + [f'- {n}' for n in notes]
    out += ['', '## Ask for each of them, with the sheet in front of you', '',
            '- Covering both logos, would somebody who knows the reference name it when they see our page?',
            '- Is anything from the "left" list on the page after all, in another color or another place?',
            '- Would our page still make sense if the reference had never existed?', '']
    text = '\n'.join(out)
    if a.md:
        open(a.md, 'w', encoding='utf-8').write(text)
    print(text)
    if a.sheet:
        sheet(refs, shots, a.sheet, T, base)
        print(f'sheet: {a.sheet}')
    print(f'{len(refs)} references, {len(fails)} failures')
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
