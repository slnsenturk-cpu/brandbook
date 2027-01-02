#!/usr/bin/env python3
"""Show the logo at the sizes people really meet it, pixel by pixel, and find the smallest one that still holds.

  logo_sizes.py <logo.svg>[@#ground] ... --out check/logo-sizes.png [--heights 16 24 32 48]
                [--brand brand.json] [--labels labels.json] [--json out.json]

A logo is approved large and used small. Each file is drawn at its true pixel height, as a browser tab or a list
draws it, and enlarged without smoothing, so that one can see what the screen has to work with. Give the version
for each ground with the ground behind it: mark.svg@#FFFFFF mark-white.svg@#101418. Without one it stands on white.

Measured for every whole height from 8 to 96 px, on a screen with one pixel per pixel, the hardest case. Every opening
is looked at, the space inside a letter and the space between two lines:
  closes    its middle is no longer clearly lighter than the lines around it: the letter fills up, the lines run together
  fades     the lines themselves reach less than half of their strength
The smallest height is the first one from which all openings hold at every larger one. The limit (half the strength) is
this skill's own, and it says that lines and spaces can be told apart, not that the shape is still even or pretty. So
look at the picture before the number goes into the book: fine decoration may close where the letters do not, and then
the letters decide. The corner where two
strokes meet is not counted: it narrows to nothing by design and closes without harm.
Also measured:
  thinnest line and narrowest gap, as a share of the height, to work out a size for print, embroidery or a stamp
  the round frame  profile pictures are cut to a circle. For a square file: how much of the drawing the circle cuts
            off, and how large the drawing may be so that nothing is
  the contrast of the drawing with its ground  3:1 is the floor (WCAG 2, as for any graphic). A file of which nothing
            reaches it is not seen, however well its lines stay apart. When only a part stays under it and lies open
            to the ground, that part is named and a person looks; a pale shape inside a dark one is not
--brand  compares logo.minimum.px with the result
Not measured: how a logo looks on a photograph, and whether white on dark looks heavier than dark on white. Both
grounds stand side by side on the picture for that.
Exit 0: the picture was written. Exit 1: the recorded minimum is smaller than what holds, a square file loses part
of its drawing in the circle, or a file cannot be seen on its ground. Exit 2: nothing could be read.
"""
import argparse, base64, io, json, os, re, sys

LABELS = {'title': 'The logo at its real sizes', 'note': 'Drawn at true pixel height, then enlarged without smoothing',
          'holds': 'lines stay apart', 'closes': 'lines run together', 'fades': 'lines fade', 'true': 'True size',
          'file': 'The file as it is', 'circle': 'The same file in a round frame', 'fits': 'Largest size that fits',
          'unseen': 'Cannot be told from its ground'}
SPAN = range(8, 97)
FLOOR = 3.0        # logo colors against their ground, references/standards.md


def shots(items, heights):
    """{file index: {height: RGBA array}} at true size, and one large picture of each file."""
    from playwright.sync_api import sync_playwright
    import numpy as np
    from PIL import Image
    out = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={'width': 2400, 'height': 1100})
        for i, (path, _) in enumerate(items):
            src = 'data:image/svg+xml;base64,' + base64.b64encode(open(path, 'rb').read()).decode()
            pg.set_content(f'<body style="margin:0;background:transparent"><img id="l" src="{src}" style="display:block"></body>')
            pg.wait_for_function('document.getElementById("l").complete')
            if not pg.evaluate('document.getElementById("l").naturalWidth'):
                out[i] = None
                continue
            out[i] = {}
            for h in [*heights, 1024]:
                pg.evaluate('h => { const l = document.getElementById("l"); l.style.height = h + "px"; l.style.width = "auto"; }', h)
                out[i][h] = np.array(Image.open(io.BytesIO(pg.locator('#l').screenshot(omit_background=True))).convert('RGBA')).astype(float)
        b.close()
    return out


def ink(a):
    """Strength of the drawing, 0 to 1. A file that brings its own ground is measured against that ground."""
    import numpy as np
    corners = np.array([a[0, 0], a[0, -1], a[-1, 0], a[-1, -1]])
    if (corners[:, 3] > 250).all() and np.ptp(corners[:, :3], axis=0).max() < 12:
        d = np.abs(a[:, :, :3] - corners[0, :3]).max(axis=2)
        return d / max(d.max(), 1)
    return a[:, :, 3] / 255


def against(a, ground):
    """(contrast of the best part of the drawing with the ground, share that reaches the floor, share that does not and
    lies open to the ground). A file that brings its own ground is measured against that one."""
    import cv2
    import numpy as np

    def light(c):
        c = c / 255
        return (np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4) * [.2126, .7152, .0722]).sum(axis=-1)
    corners = np.array([a[0, 0], a[0, -1], a[-1, 0], a[-1, -1]])
    own = (corners[:, 3] > 250).all() and np.ptp(corners[:, :3], axis=0).max() < 12
    under = np.array([int(ground[i:i + 2], 16) for i in (1, 3, 5)], float)      # seen wherever the file is empty
    part = a[:, :, 3:] / 255
    g, d = light(corners[0, :3] if own else under), light(a[:, :, :3] * part + under * (1 - part))
    ratio = (np.maximum(g, d) + .05) / (np.minimum(g, d) + .05)
    m = (ink(a) > .5).astype('uint8')
    inner = cv2.erode(m, np.ones((3, 3), 'uint8')) > 0      # the smoothed edge is a mix with the ground, not a color
    inner = inner if inner.any() else m > 0
    pale = inner & (ratio < FLOOR)
    n, label = cv2.connectedComponents(pale.astype('uint8'))
    rim = cv2.dilate((m == 0).astype('uint8'), np.ones((7, 7), 'uint8')) > 0
    open_ = np.isin(label, np.setdiff1d(np.unique(label[rim & pale]), [0]))
    return float(np.percentile(ratio[inner], 98)), 1 - float(pale.sum() / inner.sum()), float(open_.sum() / inner.sum())


def openings(big):
    """The spaces a reader has to see: inside letters, between lines. [(width as a share of the height, points in the
    middle of the space, points on the lines around it)], all points as shares of the picture."""
    import cv2
    import numpy as np
    m = big > .5
    H, W = m.shape
    between = np.zeros_like(m)
    for turn in (False, True):      # what lies between two lines, along rows and along columns
        g, o = (m.T, np.zeros_like(m.T)) if turn else (m, np.zeros_like(m))
        for r in range(g.shape[0]):
            e = np.flatnonzero(np.diff(np.concatenate(([0], g[r].astype(int), [0]))))
            for a, b in zip(e[1:-1:2], e[2::2]):
                if b - a <= H * .22:
                    o[r, a:b] = True
        between |= o.T if turn else o
    far = cv2.distanceTransform((~m).astype('uint8'), cv2.DIST_L2, 5)
    line = cv2.distanceTransform(m.astype('uint8'), cv2.DIST_L2, 5)
    spine = (line >= cv2.dilate(line, np.ones((3, 3)))) & (line > 2)
    n, label, box, _ = cv2.connectedComponentsWithStats(between.astype('uint8'))
    out = []
    for k in range(1, n):
        x, y, w, h, _ = box[k]
        part = label[y:y + h, x:x + w] == k
        deep = np.where(part, far[y:y + h, x:x + w], 0)
        top = float(deep.max())
        if top < 2.5:
            continue
        gy, gx = np.nonzero(deep >= .75 * top)
        pad = int(3 * top + .08 * H)
        py, px = np.unravel_index(deep.argmax(), deep.shape)
        near = np.s_[max(0, y + py - 2):y + py + 3, max(0, x + px - 2):x + px + 3]
        outward = (far[near][label[near] != k] > top).any()
        # widest at its open end and narrowing from there: the corner where two strokes meet, which closes without harm
        corner = outward and max(np.ptp(gy), np.ptp(gx)) + 1 < .55 * max(w, h)
        y0, x0 = max(0, y + gy.min() - pad), max(0, x + gx.min() - pad)
        ly, lx = np.nonzero(spine[y0:y + gy.max() + pad, x0:x + gx.max() + pad])
        if len(ly) and not corner:
            out.append((2 * top / H, ((gy + y + .5) / H, (gx + x + .5) / W), ((ly + y0 + .5) / H, (lx + x0 + .5) / W)))
    usual = np.median([o[0] for o in out]) if out else 0
    return [o for o in out if o[0] >= .5 * usual]      # not a slice at the edge of a wide one


def verdict(a, rooms):
    """holds when the middle of every opening differs from the lines around it by half the full strength."""
    import numpy as np
    h, w = a.shape
    at = lambda p: a[np.minimum(h - 1, (p[0] * h).astype(int)), np.minimum(w - 1, (p[1] * w).astype(int))]
    if not rooms:
        return 'holds' if a.max() > .5 else 'fades'
    seen = [(float(np.percentile(at(lines), 75)), float(np.median(at(mid)))) for _, mid, lines in rooms]
    bad = [(x, g) for x, g in seen if x - g < .5]
    if not bad:
        return 'holds'
    return 'closes' if sum(g > x / 2 for x, g in bad) * 2 >= len(bad) else 'fades'      # is the space dark, or are the lines pale?


def thin(m):
    """Thinnest line in m as a share of its height (the narrowest tenth of its ridge)."""
    import cv2
    import numpy as np
    d = cv2.distanceTransform(np.pad(m, 2).astype('uint8'), cv2.DIST_L2, 5)
    ridge = d[(d >= cv2.dilate(d, np.ones((3, 3)))) & (d > 2.5)]
    return 2 * float(np.percentile(ridge, 10)) / m.shape[0] if len(ridge) else None


def circle(big):
    """For a square file: (share of the drawing outside the circle, largest share of the width the drawing may take)."""
    import numpy as np
    H, W = big.shape
    if abs(H - W) > 2:
        return None
    ys, xs = np.nonzero(big > .5)
    out = float((np.hypot(ys - H / 2 + .5, xs - W / 2 + .5) > W / 2).mean())
    cy, cx = (ys.min() + ys.max()) / 2, (xs.min() + xs.max()) / 2
    side = max(np.ptp(ys), np.ptp(xs)) + 1
    return out, min(1.0, side / (2 * float(np.hypot(ys - cy, xs - cx).max()))), side / W


def sheet(items, pics, rows, heights, lab, path):
    from playwright.sync_api import sync_playwright
    from PIL import Image

    def url(a, n=None):
        im = Image.fromarray(a.astype('uint8'))      # four channels: RGBA
        im = im.resize((im.width * n, im.height * n), 0) if n else im
        f = io.BytesIO()
        im.save(f, 'PNG')
        return 'data:image/png;base64,' + base64.b64encode(f.getvalue()).decode()
    body = ''
    for i, (file, ground) in enumerate(items):
        r = rows[i]
        if not r:
            continue
        wide = r['aspect'] > 1.6
        size = 96 if wide else 192
        cells = ''
        unseen = f' <span class="bad">{lab["unseen"]}</span>' if r['unseen'] else ''
        for h in heights:
            v = r['at'][h]
            n = max(1, size // h)
            img = url(pics[i][h], n)
            cells += (f'<figure><div class="g c" style="background:{ground};min-width:{size + 34}px;height:{size + 34}px"><img src="{img}"></div><figcaption><b>{h} px</b> '
                      f'<span class="{"" if v == "holds" else "bad"}">{lab[v]}</span></figcaption></figure>')
        small = ''.join(f'<img src="{url(pics[i][h])}" title="{h}">' for h in heights)
        body += (f'<section><h2>{os.path.basename(file)}{unseen}</h2><div class="row">{cells}</div><div class="row end"><figure><div class="g t" style="background:{ground}">{small}</div>'
                 f'<figcaption>{lab["true"]}</figcaption></figure>')
        if r.get('circle'):
            cut, fit, now = r['circle']
            src = url(pics[i][1024])
            own = (pics[i][1024][0, 0, 3] > 250)
            bg = '' if own else f'background:{ground};'
            s = min(1, fit / now * .999)
            frame = lambda c, k, t, bad='': (f'<figure class="f"><div class="a {c}" style="{bg}"><img src="{src}" style="transform:scale({k:.3f})"></div>'
                                             f'<figcaption class="{bad}">{t}</figcaption></figure>')
            body += frame('', 1, lab['file']) + frame('o', 1, lab['circle'], 'bad' if cut > .002 else '')
            if cut > .002 and not own:
                body += frame('o', s, f'{lab["fits"]}: {100 * fit:.0f}%')
        body += '</div></section>'
    html = f'''<meta charset="utf-8"><style>*{{box-sizing:border-box;margin:0}}body{{font:16px/1.4 system-ui,sans-serif;color:#111;background:#fff;padding:48px;width:max-content;min-width:960px}}
h1{{font-size:28px;line-height:1.2}}h1+p{{color:#555;margin-top:8px}}h2{{font-size:18px;margin-bottom:16px}}section{{margin-top:40px;padding-top:24px;border-top:1px solid #ccc}}
.row{{display:flex;gap:24px;align-items:flex-start}}.end{{margin-top:32px}}.g{{padding:16px;border:1px solid #ccc;width:max-content}}.c{{display:flex;align-items:center;justify-content:center}}.g img{{display:block;image-rendering:pixelated}}
.t{{display:flex;gap:24px;align-items:flex-end;min-height:72px}}figcaption{{margin-top:8px}}.f{{width:168px}}.bad{{color:#B3261E}}.a{{width:168px;height:168px;overflow:hidden;outline:1px solid #ccc}}.a img{{width:100%;height:100%;display:block}}
.o{{border-radius:50%;outline:0;box-shadow:0 0 0 1px #ccc}}</style><body><h1>{lab["title"]}</h1><p>{lab["note"]}</p>{body}</body>'''
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={'width': 1200, 'height': 800})
        pg.set_content(html)
        pg.wait_for_timeout(200)
        pg.locator('body').screenshot(path=path)
        b.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('files', nargs='+', help='logo.svg, or logo.svg@#ground')
    ap.add_argument('--out', required=True, help='the picture (.png)')
    ap.add_argument('--heights', nargs='+', type=int, default=[16, 24, 32, 48])
    ap.add_argument('--brand')
    ap.add_argument('--labels', help='json with the words of the picture in the book\'s language: ' + ', '.join(LABELS))
    ap.add_argument('--json')
    a = ap.parse_args()
    items = []
    for f in a.files:
        m = re.fullmatch(r'(.+)@(#[0-9A-Fa-f]{6})', f)
        items.append((m.group(1), m.group(2)) if m else (f, '#FFFFFF'))
    miss = [f for f, _ in items if not os.path.isfile(f)]
    if miss:
        sys.exit('not found: ' + ', '.join(miss))
    lab = dict(LABELS, **(json.load(open(a.labels, encoding='utf-8')) if a.labels else {}))
    pics = shots(items, sorted(set(SPAN) | set(a.heights)))
    rows, res, bad, smallest = [], [], 0, []
    for i, (f, ground) in enumerate(items):
        if not pics[i] or ink(pics[i][1024]).max() < .5:
            print(f'NOT READ  {f}: the browser shows nothing for this file')
            rows.append(None)
            continue
        big = ink(pics[i][1024])
        rooms = openings(big)
        at = {h: verdict(ink(x), rooms) for h, x in pics[i].items() if h != 1024}
        held = [h for h in SPAN if all(at[k] == 'holds' for k in SPAN if k >= h)]
        low = held[0] if held else None
        line, gap = thin(big > .5), min((float(o[0]) for o in rooms), default=None)
        c = circle(big)
        best, clear, lost = against(pics[i][1024], ground)
        unseen = clear < .02
        rows.append({'aspect': big.shape[1] / big.shape[0], 'at': at, 'circle': c, 'unseen': unseen})
        res.append({'file': f, 'ground': ground, 'smallest_px': low, 'at': {str(h): at[h] for h in a.heights}, 'thinnest_line': line, 'narrowest_gap': gap,
                    'circle': {'cut': c[0], 'fits': c[1]} if c else None,
                    'contrast': round(best, 2), 'seen': not unseen, 'lost': round(lost, 3)})
        if not unseen:
            smallest.append(low)
        print(f'{f} on {ground}')
        if unseen:
            bad += 1
            print(f'  NOT SEEN  the drawing reaches {int(best * 100) / 100:.2f}:1 against its ground, the floor is {FLOOR:g}:1. What follows is about its lines only')
        elif lost > .02:
            print(f'  {100 * lost:.0f}% of the drawing is under {FLOOR:g}:1 against its ground and lies open to it: look whether the logo is still whole')
        print('  ' + ', '.join(f'{h} px {LABELS[at[h]]}' for h in a.heights))
        print(f'  holds from {low} px' + ('. That is smaller than a browser tab shows it: the openings stay open, look whether the shape is still itself' if low < 16 else '') if low else f'  does not hold at any height up to {SPAN[-1]} px')
        if line:
            print(f'  thinnest line {100 * line:.1f}% of the height' + (f', narrowest gap {100 * gap:.1f}%' if gap else '')
                  + f': at 10 mm high {10 * line:.2f} mm' + (f' and {10 * gap:.2f} mm' if gap else '') + '. Ask the printer or the embroiderer what they can hold')
        if c:
            if c[0] > .002:
                bad += 1
                print(f'  CUT  a round frame takes away {100 * max(c[0], .001):.1f}% of the drawing. Its longer side may take at most {100 * c[1]:.0f}% of the width, now {100 * c[2]:.0f}%')
            else:
                print('  a round frame cuts nothing off')
    if not res:
        sys.exit(2)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    sheet(items, pics, rows, a.heights, lab, a.out)
    if a.brand:
        rec = (((json.load(open(a.brand, encoding='utf-8')).get('logo') or {}).get('minimum')) or {}).get('px')
        need = None if None in smallest or not smallest else max(smallest)
        if rec is None:
            print('logo.minimum.px is not recorded yet')
        elif not smallest:
            print('logo.minimum.px is not compared: no file can be seen on its ground')
        elif need is None or rec < need:
            bad += 1
            print(f'NOT AS RECORDED  logo.minimum.px is {rec}, and the files hold from {need or "no height measured"}{" px" if need else ""}')
        else:
            print(f'logo.minimum.px is {rec}: every file ' + ('' if len(smallest) == len(res) else 'that can be seen ') + 'holds there')
    if a.json:
        json.dump(res, open(a.json, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    print(f'wrote {a.out}: look at it before a number goes into the book')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
