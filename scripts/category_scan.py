#!/usr/bin/env python3
"""See what the brand's category looks like, so a direction can be shown to differ from it.

  category_scan.py read names.json --out options/category        names.json: [{"name": "...", "url": "..."}, ...]
  category_scan.py read https://a.example https://b.example --out options/category
  category_scan.py compare options/category/category.json --brand brand.json [--colors "#0F5C4A" ...] [--faces "Literata" ...]

read      opens the first screen of each site and records what can be measured there: the ground, the main color (the
          one its largest button carries, else the strongest color on the screen), the faces of the headline and the
          text, the corner of the button, how much of the screen is picture. It writes category.json with the address
          and the date of every reading, a photograph of each first screen, and sheet.png with all of them side by side.
          Take six to ten names: the ones the person's customers compare them with, then the ones everybody in the
          field knows. A site that answers with an error or a wall is listed as not read, never guessed.
compare   says what most of them have in common, and which of them the brand's own colors and faces come close to:
          color difference in OKLab times 100, under 8 is near (a proposal of this skill, not a standard).
          The result goes into category.json under common and near; direction_board.py prints it on the board.

What it cannot measure and somebody has to look at: what the pictures show, what the headlines promise, which forms
come back. Write what you see into "seen" in category.json, one sentence each, with the names it is true for.
The photographs are for the working board. They show other companies' pages and do not go into the book.
Exit 0: done. Exit 1: some sites were not read. Exit 2: none was read.
"""
import argparse, base64, colorsys, datetime, html, io, json, os, re, sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chart_palette as cp  # noqa: E402

NEAR = cp.PASS_DE  # the same distance chart_palette.py asks of two series that stand side by side
FAMILIES = [(15, 'red'), (42, 'orange'), (68, 'yellow'), (170, 'green'), (195, 'teal'), (255, 'blue'), (290, 'violet'), (345, 'pink'), (361, 'red')]

JS = r"""
() => {
  const vis = el => { const r = el.getBoundingClientRect(), c = getComputedStyle(el); return r.width > 1 && r.height > 1 && r.top < innerHeight && r.bottom > 0 && c.visibility !== 'hidden' && +c.opacity > .1 ? r : null; };
  const fam = el => el ? getComputedStyle(el).fontFamily.split(',')[0].replace(/["']/g, '').trim() : '';
  const heads = [...document.querySelectorAll('h1, h2, [role=heading]')].filter(vis).sort((a, b) => parseFloat(getComputedStyle(b).fontSize) - parseFloat(getComputedStyle(a).fontSize));
  const paras = [...document.querySelectorAll('p, li')].filter(e => vis(e) && e.textContent.trim().length > 40);
  const btns = [...document.querySelectorAll('a, button, [role=button], input[type=submit]')].map(e => [e, vis(e), getComputedStyle(e)])
    .filter(([e, r, c]) => r && r.height >= 24 && r.height <= 120 && r.width <= 480 && c.backgroundColor !== 'rgba(0, 0, 0, 0)')
    .map(([e, r, c]) => ({area: r.width * r.height, bg: c.backgroundColor, radius: Math.min(parseFloat(c.borderTopLeftRadius) || 0, r.height / 2), h: r.height, t: e.textContent.trim().slice(0, 30)}));
  let pic = 0;
  document.querySelectorAll('img, video, canvas, picture, svg').forEach(e => { const r = vis(e); if (r && r.width * r.height > 12000 && !e.closest('picture picture')) pic += Math.max(0, Math.min(r.right, innerWidth) - Math.max(r.left, 0)) * Math.max(0, Math.min(r.bottom, innerHeight) - Math.max(r.top, 0)); });
  let g = document.body; let bg = getComputedStyle(g).backgroundColor;
  if (bg === 'rgba(0, 0, 0, 0)') bg = getComputedStyle(document.documentElement).backgroundColor;
  const h = heads[0];
  return {title: document.title, text: document.body.innerText.length, ground: bg, headFace: fam(h), headSize: h ? Math.round(parseFloat(getComputedStyle(h).fontSize)) : 0, headline: h ? h.textContent.replace(/\s+/g, ' ').trim().slice(0, 120) : '',
          textFace: fam(paras[0] || document.body), buttons: btns, picture: Math.min(1, pic / (innerWidth * innerHeight))};
}
"""


def hex_of(v):
    m = re.match(r'rgba?\(([\d.]+), ([\d.]+), ([\d.]+)(?:, ([\d.]+))?\)', v or '')
    return '#' + ''.join(f'{round(float(x)):02X}' for x in m.groups()[:3]) if m and float(m.group(4) or 1) > .6 else None


def hls(h):
    a, l, s = colorsys.rgb_to_hls(*(x / 255 for x in cp.parse(h)))
    return a * 360, l, s


def colorful(h):
    r = cp.parse(h)
    return max(r) - min(r) >= 45


def family(h):
    if not h:
        return 'no color'
    if not colorful(h):
        l = hls(h)[1]
        return 'black' if l < .15 else 'white' if l > .9 else 'gray'
    a, l, _ = hls(h)
    if 10 <= a < 50 and l < .42:
        return 'brown'
    return next(n for t, n in FAMILIES if a < t)


def strongest(png):
    """The colorful color that covers most of the screen, if it covers a hundredth of it."""
    from PIL import Image
    im = Image.open(io.BytesIO(png)).convert('RGB').resize((160, 100)).quantize(24).convert('RGB')
    c = Counter(im.getdata())
    best = [(n, '#%02X%02X%02X' % k) for k, n in c.items() if colorful('#%02X%02X%02X' % k)]
    n, h = max(best, default=(0, None))
    return h if n >= 160 else None


def read(a):
    from playwright.sync_api import sync_playwright
    names = []
    for t in a.sites:
        names += json.load(open(t, encoding='utf-8')) if t.endswith('.json') else [{'name': re.sub(r'^https?://(www\.)?|/.*$', '', t), 'url': t}]
    os.makedirs(a.out, exist_ok=True)
    day, out = datetime.date.today().isoformat(), []
    with sync_playwright() as p:
        br = p.chromium.launch()
        for i, n in enumerate(names):
            r = {'name': n['name'], 'url': n['url'], 'read': day}
            pg = br.new_page(viewport={'width': 1440, 'height': 900})
            try:
                here = not re.match(r'https?://|file://', n['url'])
                res = pg.goto('file://' + os.path.abspath(n['url']) if here else n['url'], wait_until='load', timeout=45000)
                pg.wait_for_timeout(1500)
                d = pg.evaluate(JS)
                status = res.status if res else 200
                if status >= 400 or d['text'] < 60:
                    raise RuntimeError(f'answered {status}' if status >= 400 else 'almost no text on it: a wall, an empty page or one drawn by a script')
                png = pg.screenshot()
                shot = f'{i + 1:02d}.png'
                open(os.path.join(a.out, shot), 'wb').write(png)
                b = sorted((x for x in d['buttons'] if hex_of(x['bg'])), key=lambda x: (not colorful(hex_of(x['bg'])), -x['area']))
                main = hex_of(b[0]['bg']) if b and colorful(hex_of(b[0]['bg'])) else strongest(png) or (hex_of(b[0]['bg']) if b else None)
                r.update(screen=shot, ground=hex_of(d['ground']) or '#FFFFFF', main=main, mainFrom='button' if b and main == hex_of(b[0]['bg']) else 'screen',
                         headFace=d['headFace'], textFace=d['textFace'], headSize=d['headSize'], headline=d['headline'],
                         corner=('pill' if b[0]['radius'] >= b[0]['h'] / 2 - 1 else round(b[0]['radius'])) if b else None, picture=round(d['picture'], 2))
                print(f'{r["name"]}: ground {r["ground"]}, main {main} ({family(main)}), {r["headFace"]} / {r["textFace"]}, picture {d["picture"] * 100:.0f}%')
            except Exception as e:
                r['notRead'] = str(e).split('\n')[0][:160]
                print(f'NOT READ  {r["name"]}: {r["notRead"]}')
            out.append(r)
            pg.close()
        ok = [r for r in out if 'notRead' not in r]
        if ok:
            cards = ''.join(f'<figure><img src="data:image/png;base64,{base64.b64encode(open(os.path.join(a.out, r["screen"]), "rb").read()).decode()}"><figcaption><b>{html.escape(r["name"])}</b>'
                            f'<i style="background:{r["ground"]}"></i><i style="background:{r["main"] or "none"}"></i> {html.escape(r["headFace"])}</figcaption></figure>' for r in ok)
            pg = br.new_page(viewport={'width': 1600, 'height': 300})
            pg.set_content('<style>body{margin:40px;font:16px/1.4 system-ui;display:grid;grid-template-columns:repeat(4,1fr);gap:32px 24px;background:#E6E6E6;color:#222}figure{margin:0}img{width:100%;display:block}'
                           'figcaption{margin-top:10px;display:flex;gap:8px;align-items:center}b{font-weight:600}i{width:18px;height:18px;border:1px solid #888}</style>' + cards)
            pg.screenshot(path=os.path.join(a.out, 'sheet.png'), full_page=True)
        br.close()
    f = os.path.join(a.out, 'category.json')
    old = json.load(open(f, encoding='utf-8')) if os.path.exists(f) else {}
    d = {'sites': out, 'seen': old.get('seen') or [], 'common': common(ok)}
    json.dump(d, open(f, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    tell(d)
    print(f'{len(ok)} of {len(out)} sites read, {f}. Look at sheet.png and write what the pictures and headlines have in common into "seen"')
    sys.exit(0 if len(ok) == len(out) else 1 if ok else 2)


def common(ok):
    """What more than half of them share, each as {what, value, count, of, who}."""
    o, n = [], len(ok)
    if n < 3:
        return o

    def share(what, val):
        c = {}
        for r in ok:
            v = val(r)
            if v not in (None, ''):
                c.setdefault(v, []).append(r['name'])
        for v, who in sorted(c.items(), key=lambda x: -len(x[1])):
            if len(who) > n / 2:
                o.append({'what': what, 'value': v, 'count': len(who), 'of': n, 'who': who})
    share('main color', lambda r: family(r['main']))
    share('ground', lambda r: 'light' if hls(r['ground'])[1] > .85 else 'dark' if hls(r['ground'])[1] < .2 else family(r['ground']))
    share('headline face', lambda r: r['headFace'])
    share('button corner', lambda r: 'pill' if r['corner'] == 'pill' else None if r['corner'] is None else 'square' if r['corner'] <= 2 else 'rounded')
    share('first screen', lambda r: 'mostly picture' if r['picture'] >= .5 else 'mostly text' if r['picture'] < .15 else None)
    return o


def tell(d):
    for c in d.get('common') or []:
        print(f'  {c["count"]} of {c["of"]}: {c["what"]} {c["value"]}')


def compare(a):
    d = json.load(open(a.category, encoding='utf-8'))
    ok = [r for r in d['sites'] if 'notRead' not in r]
    if not ok:
        print('NOT COMPARED: no site in this file was read')
        sys.exit(2)
    b = json.load(open(a.brand, encoding='utf-8')) if a.brand else {}
    cols = [(c.get('name') or c['hex'], c['hex']) for c in (b.get('color') or {}).get('palette') or [] if c.get('hex') and colorful(c['hex'])] + [(h, h) for h in a.colors]
    faces = [f['name'] for f in (b.get('type') or {}).get('faces') or [] if f.get('name')] + a.faces
    d['common'], near = common(ok), []
    tell(d)
    for name, h in cols:
        by = sorted((cp.de(h, r['main'], 'normal'), r['name']) for r in ok if r.get('main') and colorful(r['main']))
        close = [x for x in by if x[0] < NEAR]
        near.append({'color': h, 'name': name, 'near': [w for _, w in close]})
        print(f'{name + " " if name != h else ""}{h} ({family(h)}): ' + (f'near {", ".join(f"{w} ({v:.0f})" for v, w in close)}' if close else 'near none of them' + (f'; the closest is {by[0][1]} ({by[0][0]:.0f})' if by else '')))
    for f in dict.fromkeys(faces):
        who = [r['name'] for r in ok if f.lower() in (r['headFace'].lower(), r['textFace'].lower())]
        near.append({'face': f, 'near': who})
        print(f'{f}: ' + (f'also used by {", ".join(who)}' if who else 'used by none of them'))
    d['near'] = near
    json.dump(d, open(a.category, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    print('A color can be near and still be right: it is the brand\'s own. Then something else has to tell the two apart, and the board says what')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    r = sub.add_parser('read')
    r.add_argument('sites', nargs='+')
    r.add_argument('--out', required=True)
    c = sub.add_parser('compare')
    c.add_argument('category')
    c.add_argument('--brand')
    c.add_argument('--colors', nargs='*', default=[])
    c.add_argument('--faces', nargs='*', default=[])
    a = ap.parse_args()
    (read if a.cmd == 'read' else compare)(a)


if __name__ == '__main__':
    main()
