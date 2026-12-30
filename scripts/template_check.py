#!/usr/bin/env python3
"""Check the templates people fill in: social posts, stories, banners, covers, posters. And see them side by side.

  template_check.py templates/ [more files] --brand brand.json [--size 1080x1350] [--seen-at 390] [--floor 11]
                    [--safe 64] [--sheet check/templates.png] [--md check/templates.md]

A template is used by people who never read the book, a hundred times, with other words in it. So a fault in
it is a fault in a hundred posts. Each file is an HTML page that is exactly one piece: its canvas is the element
marked data-template, or the body. The size it must have is data-size="1080x1350" on that element, the entry
in brand.json application.templates, or --size.

Checked on the rendered template:
  size       the canvas is exactly the stated size
  readable   text at the size people really see it: a 1080 px post on a 390 px wide phone shows 32 px as 11.6 px.
             --seen-at is the width it is seen at, --floor the smallest size that may reach the eye (both are this
             skill's proposals; the brand can record its own under application.seenAt and application.floorPx)
  edge       no text closer to the edge than --safe, none cut off, none outside the canvas. Text that is cut on
             purpose (a card that leaves the picture) carries data-cut-ok, small print the law asks for data-small.
             A canvas whose sides differ (a vertical film under an app's buttons) says so: data-safe="14% 6% 35% 6%",
             top, right, bottom, left, in percent or px
  logo       the logo is there once, placed from a file (an img or svg from the logo folder, or data-logo), not typed.
             A piece of a longer one that carries the logo elsewhere (a film's name card) says so: data-no-logo="why"
  color      every color is in the palette or a recorded tint (skipped on data-photo and data-other-brand)
  filled     no text runs out of its box. Fill it with the longest real words, not with short ones: data-longest="..."
             on a text holds the longest text it is made for, and the check puts it in and measures again

--sheet draws all of them on one picture, at one scale, by occasion. Look at it before you call them a set: ten
posts from one mould are as wrong as ten that share nothing.
Exit 0: no failures. Exit 1: failures. Exit 2: no template was read.
"""
import argparse, glob, json, os, re, sys

JS = r"""
fill => {
  const root = document.querySelector('[data-template]') || document.body;
  if (fill) root.querySelectorAll('[data-longest]').forEach(e => { e.textContent = e.dataset.longest; });
  const R = root.getBoundingClientRect();
  const box = r => ({x: r.left - R.left, y: r.top - R.top, w: r.width, h: r.height});
  const nm = el => el.tagName.toLowerCase() + (el.id ? '#' + el.id : typeof el.className === 'string' && el.className.trim() ? '.' + el.className.trim().split(/\s+/)[0] : '');
  const cx = document.createElement('canvas').getContext('2d');
  const texts = [], logos = [], colors = [], over = [];
  root.querySelectorAll('*').forEach(el => {
    const cs = getComputedStyle(el), r = el.getBoundingClientRect();
    if (cs.visibility === 'hidden' || cs.display === 'none' || !r.width || !r.height || +cs.opacity === 0) return;
    const skip = el.closest('[data-photo], [data-other-brand], [data-off-system]');
    if (!skip) {
      if (cs.backgroundColor !== 'rgba(0, 0, 0, 0)') colors.push([nm(el), cs.backgroundColor]);
      if (el instanceof SVGElement && el.tagName !== 'svg' && !el.closest('[data-logo]')) ['fill', 'stroke'].forEach(k => { if (/^rgb/.test(cs[k]) && !/, 0\)$/.test(cs[k])) colors.push([nm(el), cs[k]]); });
    }
    const src = el.tagName === 'IMG' ? el.getAttribute('src') || '' : '';
    if (el.hasAttribute('data-logo') || /(^|\/)logos?\//i.test(src) && !el.closest('[data-other-brand]')) logos.push(nm(el));
    const own = [...el.childNodes].filter(n => n.nodeType === 3 && n.textContent.trim());
    if (!own.length || el.closest('[data-photo]')) return;
    const scale = el instanceof SVGElement && el.getScreenCTM ? Math.hypot(el.getScreenCTM().a, el.getScreenCTM().b) : 1;
    const rg = document.createRange();
    cx.font = `${cs.fontStyle} ${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
    own.forEach(n => {
      rg.selectNodeContents(n);
      const b = box(rg.getBoundingClientRect());
      // the letters, not the empty part of their line: that part is where the edge distance goes wrong
      const m = cx.measureText(cs.textTransform === 'uppercase' ? n.textContent.toUpperCase() : n.textContent);
      const up = Math.max(0, m.fontBoundingBoxAscent - m.actualBoundingBoxAscent) * scale, dn = Math.max(0, m.fontBoundingBoxDescent - m.actualBoundingBoxDescent) * scale;
      if (b.h > up + dn) { b.y += up; b.h -= up + dn; }
      texts.push({el: nm(el), t: n.textContent.replace(/\s+/g, ' ').trim().slice(0, 48), px: parseFloat(cs.fontSize) * scale, ...b, small: !!el.closest('[data-small]'), cut: !!el.closest('[data-cut-ok]')});
    });
    if (!skip) colors.push([nm(el), cs.color]);
    if (!(el instanceof SVGElement) && (el.scrollWidth > el.clientWidth + 2 || el.scrollHeight > el.clientHeight + Math.max(4, parseFloat(cs.fontSize) * .25)) && el.clientWidth && cs.display !== 'inline')
      over.push(nm(el));
  });
  return {w: R.width, h: R.height, size: root.dataset.size || '', safe: root.dataset.safe || '', noLogo: root.dataset.noLogo || '', occasion: root.dataset.template || '', texts, logos, colors, over, longest: root.querySelectorAll('[data-longest]').length};
}
"""


def hex_of(v):
    m = re.match(r'rgba?\(([\d.]+), ([\d.]+), ([\d.]+)(?:, ([\d.]+))?\)', v)
    if not m or (m.group(4) and float(m.group(4)) < 1):
        return None   # a see-through color is judged where it is mixed, by eye and by text_contrast.py
    return '#' + ''.join(f'{round(float(x)):02X}' for x in m.groups()[:3])


def sides(v, w, h):
    """[top, right, bottom, left] in px from '14% 6% 35% 6%' or '64px'."""
    p = v.split()
    p = (p * 4)[:4] if len(p) in (1, 2) else p + p[1:2] if len(p) == 3 else p[:4]
    return [float(x.rstrip('%px')) * ((h if i % 2 == 0 else w) / 100 if x.endswith('%') else 1) for i, x in enumerate(p)]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('files', nargs='+')
    ap.add_argument('--brand')
    ap.add_argument('--size')
    ap.add_argument('--seen-at', type=float)
    ap.add_argument('--floor', type=float)
    ap.add_argument('--safe', type=float)
    ap.add_argument('--sheet')
    ap.add_argument('--md')
    a = ap.parse_args()
    b = json.load(open(a.brand, encoding='utf-8')) if a.brand else {}
    app = b.get('application') or {}
    base = os.path.dirname(os.path.abspath(a.brand)) if a.brand else ''
    rec = {os.path.normpath(os.path.join(base, t['file'])): t for t in app.get('templates') or [] if t.get('file')}
    files = [f for x in a.files for f in (sorted(glob.glob(os.path.join(x, '**', '*.html'), recursive=True)) if os.path.isdir(x) else [x])]
    seen = a.seen_at or app.get('seenAt') or 390
    floor = a.floor or app.get('floorPx') or 11
    safe = a.safe if a.safe is not None else app.get('safePx', 64)
    col = b.get('color') or {}
    pal = {c['hex'].upper() for c in col.get('palette', []) if isinstance(c, dict) and c.get('hex')} | {str(t).upper() for t in col.get('tints') or []}
    pal |= {h.upper() for h in re.findall(r'#[0-9A-Fa-f]{6}', json.dumps(col.get('chart') or {}) + json.dumps(col.get('modes') or {}))}
    if not files:
        print('NOT CHECKED: no .html template in ' + ', '.join(a.files))
        sys.exit(2)
    from playwright.sync_api import sync_playwright
    out, shots = [], []
    with sync_playwright() as p:
        br = p.chromium.launch()
        for f in files:
            r = rec.get(os.path.normpath(os.path.abspath(f)), {})
            head = open(f, encoding='utf-8').read()
            m = re.search(r'data-size\s*=\s*["\'](\d+)\s*[x\u00d7]\s*(\d+)', head)
            want = (int(m[1]), int(m[2])) if m else tuple(int(v) for v in re.findall(r'\d+', r.get('size') or a.size or '')[:2])
            pg = br.new_page(viewport={'width': want[0] if want else 1080, 'height': want[1] if len(want) > 1 else 1350}, reduced_motion='reduce')
            pg.goto('file://' + os.path.abspath(f), wait_until='load', timeout=120000)
            pg.wait_for_timeout(400)
            fails, notes, first = [], [], set()
            for full in (False, True):
                d = pg.evaluate(JS, full)
                if full and not d['longest']:
                    break
                tag = ', filled with its longest text' if full else ''
                if not want:
                    fails.append('size: no stated size. Put data-size on the canvas, or the size in application.templates')
                elif not full and (abs(d['w'] - want[0]) > .5 or abs(d['h'] - want[1]) > .5):
                    fails.append(f'size: {d["w"]:g} x {d["h"]:g} px, stated {want[0]} x {want[1]}')
                k = seen / d['w'] if d['w'] > seen else 1
                small = {}
                for t in d['texts']:
                    if t['px'] * k < floor - .05 and not t['small']:
                        small.setdefault(round(t['px'], 1), t)
                    gaps = (t['y'], d['w'] - t['x'] - t['w'], d['h'] - t['y'] - t['h'], t['x'])  # top, right, bottom, left
                    side = min(gaps)
                    if t['cut']:
                        continue
                    if side < -1:
                        fails.append(f'edge: "{t["t"]}" is cut off by the edge{tag}')
                    elif d['safe']:
                        fails += [f'edge: "{t["t"]}" is {g:.0f} px from the {k_}, {s_:.0f} is the least there{tag}'
                                  for g, s_, k_ in zip(gaps, sides(d['safe'], d['w'], d['h']), ('top', 'right side', 'bottom', 'left side')) if g < s_ - 1]
                    elif side < safe - 1:
                        fails.append(f'edge: "{t["t"]}" is {side:.0f} px from the edge, {safe:g} is the least{tag}')
                if not full:
                    fails += [f'readable: "{t["t"]}" is {px:g} px and reaches the eye at {px * k:.1f} px ({floor:g} is the least)' for px, t in sorted(small.items())]
                    if d['noLogo'] and not d['logos']:
                        notes.append(f'no logo here: {d["noLogo"]}')
                    elif len(d['logos']) != 1:
                        fails.append('logo: ' + ('none found. Place it from its file, or mark it data-logo' if not d['logos'] else f'{len(d["logos"])} logos: {", ".join(d["logos"][:4])}'))
                    if pal:
                        bad = {}
                        for el, v in d['colors']:
                            h = hex_of(v)
                            if h and h not in pal and h not in ('#FFFFFF', '#000000'):
                                bad.setdefault(h, el)
                        fails += [f'color: {h} is not in the palette ({el})' for h, el in list(bad.items())[:6]]
                    if not d['longest']:
                        notes.append('no data-longest: nobody knows how much text it takes')
                fails += [f'filled: text runs out of {e}{tag}' for e in dict.fromkeys(d['over'])]
                if full:  # what was wrong before it was filled is not named twice
                    fails = [x for x in fails if not (x.endswith(tag) and x[:-len(tag)] in first)]
                first = set(fails)
                occ = d['occasion'] or r.get('occasion') or ''
            if a.sheet:
                pg.reload(wait_until='load')
                pg.wait_for_timeout(400)
                loc = pg.locator('[data-template]')
                shots.append((occ, os.path.basename(f), (loc.first if loc.count() else pg.locator('body')).screenshot()))
            out.append((f, occ, list(dict.fromkeys(fails)), notes))
            pg.close()
        if a.sheet:
            import base64
            groups = {}
            for o, n, s in shots:
                groups.setdefault(o, []).append((n, base64.b64encode(s).decode()))
            body = ''.join(f'<section><h2>{o or "&nbsp;"}</h2><div>' + ''.join(f'<figure><img src="data:image/png;base64,{s}"><figcaption>{n}</figcaption></figure>' for n, s in g) + '</div></section>' for o, g in groups.items())
            pg = br.new_page(viewport={'width': 1600, 'height': 200})
            pg.set_content('<style>body{margin:48px;font:14px/1.4 system-ui,sans-serif;background:#ECECEC;color:#333;display:flex;flex-wrap:wrap;gap:40px 24px;align-items:flex-start}h2{font-size:18px;margin:0 0 12px}'
                           'div{display:flex;flex-wrap:wrap;gap:24px;align-items:flex-start}figure{margin:0;width:276px}img{width:100%;display:block}figcaption{margin-top:8px;color:#595959}</style>' + body)
            pg.wait_for_timeout(300)
            os.makedirs(os.path.dirname(os.path.abspath(a.sheet)), exist_ok=True)
            pg.screenshot(path=a.sheet, full_page=True)
        br.close()
    lines, n = [], 0
    for f, occ, fails, notes in out:
        n += len(fails)
        lines.append(f'{os.path.basename(f)}' + (f' ({occ})' if occ else '') + (': passes' if not fails else ''))
        lines += [f'  FAIL  {x}' for x in fails] + [f'  {x}' for x in notes]
    print('\n'.join(lines))
    if not pal:
        print('NOT CHECKED: color, no palette given (--brand)')
    print(f'{len(out)} templates read, {n} failures. Seen at {seen:g} px wide, nothing under {floor:g} px')
    if a.sheet:
        print(f'{a.sheet}: look at all of them together. Do they belong to one brand, and is each one worth its own place?')
    if a.md:
        os.makedirs(os.path.dirname(os.path.abspath(a.md)), exist_ok=True)
        open(a.md, 'w', encoding='utf-8').write('# Templates\n\n' + '\n'.join(('- ' if not x.startswith('  ') else '  - ') + x.strip() for x in lines) + '\n')
    sys.exit(1 if n else 0)


if __name__ == '__main__':
    main()
