#!/usr/bin/env python3
"""Read how something moves: a page (a file or a live address) or a recording.

  motion_read.py page  <guidelines.html | https://...> [--reduced] [--brand brand.json] [--json out.json]
  motion_read.py video <recording.mp4> [--box x,y,w,h] [--from s] [--to s] [--brand brand.json] [--json out.json]

page   lists every transition and animation the browser knows on the page, embedded pages included: which
       properties change, for how long, on which curve, on how many elements. Use it on the brand's present
       site before the motion tokens are chosen, and on a page you were asked to match.
       It names what moves on its own for more than five seconds (WCAG 2.2, 2.2.2 asks for a way to pause it
       when it stands beside other content) and what makes the browser lay the page out again on every frame.
--reduced  opens the page as a reader who asked for less motion. Movement must be gone: position, size,
       rotation, blur, a line that draws itself. Changes of color and opacity may stay (WCAG 2.2, 2.3.3 does
       not count them as motion animation). Anything that still moves fails. The first screen is also
       photographed three times, so a movement drawn by a script or a video is found as well.
       Exit 0: nothing moves. Exit 1: something still moves.
video  follows one moving element through a recording and measures how long it takes, how far it goes past
       its end and which curve fits its path. With --brand it names the brand's own token when one fits.
       The element is found by itself when it stands out from its ground and does not overlap its own start;
       otherwise give its box in the last frame, in pixels of the recording. The result is as exact as the
       frame rate allows; the script prints that margin.

Not read: motion drawn by a script on a canvas or frame by frame (page mode, without --reduced), and in
video mode a change of size, blur or color. Exit 2: nothing was read.
"""
import argparse, json, os, re, sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import motion_curve as mc  # noqa: E402

MOVE = re.compile(r'^(transform|translate|scale|rotate|perspective|offset|top|left|right|bottom|inset|width|height|min-|max-|margin|padding|'
                  r'gap|row-gap|column-gap|flex|grid|font-size|line-height|letter-spacing|word-spacing|text-indent|zoom|filter|backdrop-filter|'
                  r'clip|mask|stroke-dash|d$|r$|x$|y$|cx$|cy$|rx$|ry$|object-position|background-position|background-size|border-width|'
                  r'border-(top|right|bottom|left)-width|all$|--)')
LAYOUT = re.compile(r'^(top|left|right|bottom|inset|width|height|min-|max-|margin|padding|gap|row-gap|column-gap|flex|grid|font-size|line-height|'
                    r'letter-spacing|word-spacing|text-indent|border-width|border-(top|right|bottom|left)-width)')

JS = r"""
() => {
  const out = [];
  const split = v => (v || '').split(/,(?![^(]*\))/).map(s => s.trim());
  const ms = v => parseFloat(v) * (/ms$/.test(v) ? 1 : 1000) || 0;
  const name = el => {
    const c = (typeof el.className === 'string' ? el.className : '').trim().split(/\s+/).filter(Boolean)[0];
    return el.tagName.toLowerCase() + (el.id ? '#' + el.id : c ? '.' + c : '');
  };
  const off = el => el.closest('[data-off-system], [data-wrong], .tile.wrong');
  const seen = el => { const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
  document.querySelectorAll('*').forEach(el => {
    if (off(el)) return;
    for (const p of [null, '::before', '::after']) {
      const cs = getComputedStyle(el, p);
      if (p && (cs.content === 'none' || cs.content === 'normal')) continue;
      if (cs.transitionProperty === 'none') continue;
      const props = split(cs.transitionProperty), du = split(cs.transitionDuration), fn = split(cs.transitionTimingFunction);
      props.forEach((q, i) => {
        const d = ms(du[i % du.length]);
        if (d > 1) out.push({kind: 'transition', el: name(el) + (p || ''), prop: q, ms: Math.round(d), curve: fn[i % fn.length], loop: false, shown: seen(el)});
      });
    }
  });
  document.getAnimations().forEach(a => {
    const e = a.effect, t = e && e.target;
    if (!t || a instanceof CSSTransition || off(t)) return;
    const g = e.getComputedTiming();
    const props = new Set();
    let curve = null;
    (e.getKeyframes ? e.getKeyframes() : []).forEach(k => {
      Object.keys(k).forEach(q => { if (!['offset', 'computedOffset', 'easing', 'composite'].includes(q)) props.add(q.startsWith('--') ? q : q.replace(/[A-Z]/g, c => '-' + c.toLowerCase())); });
      if (!curve) curve = k.easing;
    });
    if (typeof g.duration !== 'number' || g.duration <= 1) return;
    [...props].forEach(q => out.push({kind: 'animation', el: name(t) + (e.pseudoElement || ''), prop: q, ms: Math.round(g.duration),
      curve: curve || g.easing, loop: g.iterations === Infinity || g.duration * g.iterations > 5000, running: a.playState === 'running', shown: seen(t)}));
  });
  return out;
}
"""


def norm(curve):
    p = mc.parse(curve)
    return p


def curve_name(curve, tokens):
    p = norm(curve)
    if p is None:
        return curve
    for n, v in tokens.items():
        q = mc.parse(v)
        if q and all(abs(a - b) < .005 for a, b in zip(p, q)):
            return f'{n} ({curve})'
    return curve


def moves(r):
    return bool(MOVE.match(r['prop']))


def open_page(p, target, reduced):
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 1440, 'height': 900}, reduced_motion='reduce' if reduced else 'no-preference')
    url = target if re.match(r'https?://|file://', target) else 'file://' + os.path.abspath(target)
    pg.goto(url, wait_until='load', timeout=180000)
    pg.wait_for_timeout(1500)
    return b, pg


def read_page(target, reduced):
    from playwright.sync_api import sync_playwright
    recs, drawn = [], None
    with sync_playwright() as p:
        b, pg = open_page(p, target, reduced)
        for fr in pg.frames:
            try:
                recs += [dict(r, frame='' if fr == pg.main_frame else os.path.basename(fr.url.split('?')[0])) for r in fr.evaluate(JS)]
            except Exception:  # a frame of another site, or one that went away
                continue
        if reduced:
            shots = []
            for _ in range(3):
                shots.append(pg.screenshot())
                pg.wait_for_timeout(400)
            drawn = len(set(shots)) > 1 and changed_part(shots)
        b.close()
    return recs, drawn


def changed_part(shots):
    """Share of the first screen that changed between two photographs, in percent; 0 when only noise did."""
    try:
        import io
        import numpy as np
        from PIL import Image
    except ImportError:
        return 100.0
    f = [np.asarray(Image.open(io.BytesIO(s)).convert('L')).astype(int) for s in shots]
    share = max((abs(a - b) > 12).mean() for a, b in zip(f, f[1:])) * 100
    return round(share, 2) if share > .01 else 0


def report_page(a, tokens):
    recs, drawn = read_page(a.target, a.reduced)
    res = {'target': a.target, 'reduced': a.reduced, 'records': recs}
    code = 0
    if a.reduced:
        left = [r for r in recs if moves(r)]
        kept = [r for r in recs if not moves(r)]
        for (el, prop, ms_), n in Counter((r['el'], r['prop'], r['ms']) for r in left).most_common(20):
            print(f'STILL MOVES  {el}: {prop}, {ms_} ms' + (f'  ({n} times)' if n > 1 else ''))
        if drawn and any(r.get('running') and moves(r) for r in recs):
            drawn = None  # the loops named above explain it
        if drawn:
            print(f'STILL MOVES  something on the first screen that no stylesheet names (a script, a canvas, a video): {drawn}% of the screen changed')
        if kept:
            print(f'{len(kept)} change{"s" if len(kept) > 1 else ""} of color or opacity stay{"" if len(kept) > 1 else "s"}, which is right: things still appear and disappear')
        elif not left:
            print('no change of color or opacity is left either. It may stay: without it a panel or a message appears with no sign of where it came from')
        print(f'{len(recs)} transitions and animations read with reduced motion, {len(left) + bool(drawn)} still move')
        res['drawn'] = drawn
        code = 1 if left or drawn else 0
    elif not recs:
        print('NOT READ: the browser knows no transition or animation on this page. Motion drawn by a script is not read here: record the screen and use video')
        code = 2
    else:
        by = defaultdict(list)
        for r in recs:
            by[(r['ms'], r['curve'])].append(r)
        print(f'{len(recs)} transitions and animations, {len(by)} pairs of duration and curve')
        for (ms_, cv), rs in sorted(by.items(), key=lambda x: -len(x[1]))[:16]:
            props = ', '.join(p for p, _ in Counter(r['prop'] for r in rs).most_common(4))
            print(f'  {ms_:>5} ms  {curve_name(cv, tokens):<34} {len(rs):>4} x  {props}  (for example {rs[0]["el"]})')
        loops = [r for r in recs if r['loop'] and r['kind'] == 'animation']
        for el, n in Counter(r['el'] for r in loops).most_common(8):
            print(f'MOVES ON ITS OWN  {el}' + (f', {n} properties' if n > 1 else '') + ': longer than five seconds. Beside other content it needs a way to pause, stop or hide it (WCAG 2.2, 2.2.2)')
        lay = Counter(r['prop'] for r in recs if LAYOUT.match(r['prop']))
        if lay:
            print('lays the page out on every frame: ' + ', '.join(f'{p} ({n})' for p, n in lay.most_common(6)) + '. Transform and opacity do the same work without it')
        alls = sum(1 for r in recs if r['prop'] == 'all')
        if alls:
            print(f'{alls} times "all": every property that changes will move, also the ones nobody meant. Name the property')
        durs = Counter(r['ms'] for r in recs if not r['loop'])
        curves = Counter(r['curve'] for r in recs if not r['loop'] and norm(r['curve']))
        res['durations'], res['curves'] = durs.most_common(), curves.most_common()
        print('most used: ' + ', '.join(f'{m} ms' for m, _ in durs.most_common(4)) + ('; ' + '; '.join(c for c, _ in curves.most_common(3)) if curves else '')
              + '. This is what the page does today, not yet what the brand decided')
    return res, code


# ---------------------------------------------------------------- video

def load_video(path, t0, t1):
    import cv2
    import numpy as np
    v = cv2.VideoCapture(path)
    fps = v.get(cv2.CAP_PROP_FPS) or 0
    if not v.isOpened() or not fps:
        sys.exit(f'{path}: not a recording this machine can open')
    frames, i = [], 0
    while True:
        ok, f = v.read()
        if not ok:
            break
        t = i / fps
        i += 1
        if t0 is not None and t < t0 or t1 is not None and t > t1:
            continue
        frames.append((t, cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)))
    v.release()
    if len(frames) < 4:
        sys.exit(f'{path}: {len(frames)} frames in this part, too few to measure')
    return fps, [t for t, _ in frames], np.stack([f for _, f in frames])


def find_object(F):
    """Box of the moving element in the last frame: the changed area that stands out from what is around it there."""
    import cv2
    import numpy as np
    first, last = F[0].astype(int), F[-1].astype(int)
    mask = (abs(first - last) > 24).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    n, _, st, _ = cv2.connectedComponentsWithStats(mask)
    boxes = sorted((tuple(int(x) for x in st[i][:4]) for i in range(1, n) if st[i][4] >= 64), key=lambda b: -b[2] * b[3])[:4]
    H, W = last.shape

    def stands_out(img, b):
        x, y, w, h = b
        X0, Y0, X1, Y1 = max(0, x - 6), max(0, y - 6), min(W, x + w + 6), min(H, y + h + 6)
        ring = np.ones((Y1 - Y0, X1 - X0), bool)
        ring[y - Y0:y - Y0 + h, x - X0:x - X0 + w] = False
        return abs(np.median(img[y:y + h, x:x + w]) - np.median(img[Y0:Y1, X0:X1][ring])) if ring.any() else 0
    ends = [b for b in boxes if stands_out(last, b) > stands_out(first, b) + 8]
    starts = [b for b in boxes if stands_out(first, b) > stands_out(last, b) + 8]
    if len(ends) == 1 and len(starts) == 1:
        return ends[0]
    return None


def track(F, box):
    """Center of the element in every frame, to a fraction of a pixel, and how sure each match is."""
    import cv2
    import numpy as np
    x, y, w, h = box
    pad = 6  # its edges carry the position, so a little of the ground is matched with it
    H, W = F[0].shape
    X0, Y0, X1, Y1 = max(0, x - pad), max(0, y - pad), min(W, x + w + pad), min(H, y + h + pad)
    tpl = F[-1][Y0:Y1, X0:X1]
    pts, last = [], (X0, Y0)
    gx, gy = np.meshgrid(np.arange(W - tpl.shape[1] + 1), np.arange(H - tpl.shape[0] + 1))
    for f in F[::-1]:  # backwards from the box, so a second element that looks the same is not taken for this one
        m = cv2.matchTemplate(f, tpl, cv2.TM_CCOEFF_NORMED)
        py, px = np.unravel_index(int(np.argmax(m - .2 * np.hypot(gx - last[0], gy - last[1]) / W)), m.shape)
        s = m[py, px]
        if s > .5:
            last = (px, py)

        def sub(a, b, c):
            d = a - 2 * b + c
            return 0 if abs(d) < 1e-9 else max(-.5, min(.5, .5 * (a - c) / d))
        dx = sub(m[py, px - 1], m[py, px], m[py, px + 1]) if 0 < px < m.shape[1] - 1 else 0
        dy = sub(m[py - 1, px], m[py, px], m[py + 1, px]) if 0 < py < m.shape[0] - 1 else 0
        pts.append((px + dx, py + dy, s))
    return np.array(pts[::-1])


KNOWN = {'linear': 'linear', 'ease': 'ease', 'ease-in': 'ease-in', 'ease-out': 'ease-out', 'ease-in-out': 'ease-in-out',
         'Material 3 standard': 'cubic-bezier(.2, 0, 0, 1)', 'Material 3 standard decelerate': 'cubic-bezier(0, 0, 0, 1)',
         'Material 3 standard accelerate': 'cubic-bezier(.3, 0, 1, 1)', 'Material 3 emphasized decelerate': 'cubic-bezier(.05, .7, .1, 1)',
         'Material 3 emphasized accelerate': 'cubic-bezier(.3, 0, .8, .15)',
         **{f'this skill\'s {c["id"]} {k}': c['tokens'][k] for c in mc.CHARACTERS for k in ('--enter', '--settle') if mc.measure(c['tokens'][k], 100)['overshoot']}}


def shape(p):
    """The curve as a table, so thousands of tries stay fast."""
    import numpy as np
    t = np.linspace(0, 1, 401)
    x = 3 * (1 - t) ** 2 * t * p[0] + 3 * (1 - t) * t * t * p[2] + t ** 3
    y = 3 * (1 - t) ** 2 * t * p[1] + 3 * (1 - t) * t * t * p[3] + t ** 3
    return x, y


def away(tab, s, d, ts, ps):
    import numpy as np
    return float(np.sqrt(np.mean((np.interp(np.clip((ts - s) / d, 0, 1), *tab) - ps) ** 2)))


def timed(p, ts, ps, frame):
    """The start and length that suit one curve best: (error, start, length)."""
    import numpy as np
    tab, best = shape(p), (9.0, 0, 0)
    for st in (frame / 2, frame / 10):
        ds = np.arange(2 * frame, ts[-1] - ts[0] + frame, st) if best[2] == 0 else np.arange(best[2] - frame, best[2] + frame, st)
        for d in ds:
            ss = np.arange(ts[0] - frame, ts[-1] - d + 2 * frame, st) if st == frame / 2 else np.arange(at[1] - frame, at[1] + frame, st)
            for x in ss:
                e = away(tab, x, max(d, frame), ts, ps)
                if e < best[0]:
                    best = (e, float(x), float(d))
        at = best
    return best


def fit(ts, ps, frame, seeds):
    """A curve of its own that follows the path, for a movement no known curve explains."""
    best = (9.0, None)
    for p, s, d in seeds:
        v, step = list(p) + [s, d], [.12, .12, .12, .12, frame / 2, frame]

        def err(v):
            ok = 0 <= v[0] <= 1 and 0 <= v[2] <= 1 and -1 <= v[1] <= 2.5 and -1 <= v[3] <= 2.5 and v[5] > frame
            return away(shape(v[:4]), v[4], v[5], ts, ps) if ok else 9.0
        e = err(v)
        while step[0] > .004:
            better = False
            for i in range(6):
                for sign in (1, -1):
                    w = v[:]
                    w[i] += sign * step[i]
                    x = err(w)
                    if x < e - 1e-7:
                        v, e, better = w, x, True
                        break
            if not better:
                step = [q / 2 for q in step]
        if e < best[0]:
            best = (e, v)
    return best


def fits(curves, ts, ps, frame):
    """[(error, name, curve, start, length)] for named curves, the best first."""
    out = []
    for n, c in curves.items():
        p = mc.parse(c)
        if p:
            e, s, d = timed(p, ts, ps, frame)
            out.append((e, n, c, s, d))
    return sorted(out)


def report_video(a, tokens):
    import numpy as np
    fps, ts, F = load_video(a.target, a.t0, a.t1)
    frame = 1 / fps
    box = tuple(int(float(v)) for v in a.box.split(',')) if a.box else find_object(F)
    if not box:
        print('NOT READ: no single element could be told apart. Give its box in the last frame with --box x,y,w,h, and one movement at a time with --from and --to')
        return {}, 2
    P = track(F, box)
    start, end = P[0, :2], P[-1, :2]
    way = end - start
    length = float(np.hypot(*way))
    if length < 8:
        print(f'NOT READ: the element ends {length:.0f} px from where it began, too little to measure. A change of size, blur or color is not read here')
        return {}, 2
    prog = (P[:, :2] - start) @ way / length ** 2
    keep = [i for i in range(len(ts)) if P[i, 2] > .5]
    # a recording often repeats frames: a frame that stands still between two that move is a repeat, not a stop
    use = [i for j, i in enumerate(keep) if not (0 < j < len(keep) - 1 and .01 < prog[i] < .99 and abs(prog[i] - prog[keep[j - 1]]) < 1e-4)]
    tt, pp = np.array([ts[i] for i in use]), np.array([float(prog[i]) for i in use])
    over = max(0.0, float(pp.max()) - 1) * 100
    known = fits(KNOWN, tt, pp, frame)
    own = fits(tokens, tt, pp, frame) if tokens else []
    e, name, curve, s0, d = known[0]
    if e > .006:  # no known curve explains the path: look for one of its own, from the nearest known ones and a springy one
        spring = mc.parse('cubic-bezier(.34, 1.4, .64, 1)')
        ee, v = fit(tt, pp, frame, [(mc.parse(k[2]), k[3], k[4]) for k in (known + own)[:3]] + [(spring, *timed(spring, tt, pp, frame)[1:])])
        if ee < e * .6 and ee < e - .003:  # a known curve is kept unless the other one is clearly closer
            e, name, curve, s0, d = ee, '', 'cubic-bezier(' + ', '.join(f'{x:.2f}' for x in v[:4]) + ')', v[4], v[5]
    ms_ = d * 1000
    # between two frames the 90% point is read off the line that joins them
    k = next((i for i, p in enumerate(pp) if p >= .9), len(pp) - 1)
    t90 = tt[k] if not k else tt[k - 1] + (tt[k] - tt[k - 1]) * (.9 - pp[k - 1]) / max(pp[k] - pp[k - 1], 1e-9)
    arrive = max(0.0, float(t90) - s0)
    print(f'{len(F)} frames at {fps:g} per second; element {box[2]} x {box[3]} px, way {length:.0f} px')
    print(f'about {ms_:.0f} ms (one frame is {frame * 1000:.0f} ms), 90% of the way after {arrive * 1000:.0f} ms, {over:.1f}% past its end')
    print(f'closest curve: {name + ", " if name and name != curve else ""}{curve}, off by {e * 100:.1f}% of the way')
    res = {'fps': fps, 'box': box, 'ms': round(ms_), 'arrival': round(arrive * 1000), 'overshoot': round(over, 1), 'curve': curve, 'name': name, 'error': round(e * 100, 2)}
    near = [k[1] for k in known if k[1] != name and k[0] <= e + .003][:3]
    inside = int(((pp > .01) & (pp < .99)).sum())
    if near:
        print(f'as close, within what this recording can tell apart: {", ".join(near)}')
    if inside < 12:
        print(f'only {inside} frames show it on its way: trust the time and the end, not the curve. Record at 60 frames per second to read the curve')
    res['framesOnTheWay'] = inside
    if own:
        q, n, c, _, dd = own[0]
        if q <= e:
            res.update(ms=round(dd * 1000), curve=c, name=n)
        if q <= max(e + .003, .006):
            print(f'the brand\'s {n} ({c}) fits as well, at {dd * 1000:.0f} ms: off by {q * 100:.1f}%')
            res['token'] = n
        else:
            print(f'no motion token of the brand fits; the closest is {n}, off by {q * 100:.1f}%')
    if e > .03:
        print('The path is not one cubic-bezier: a spring that swings more than once, or two movements in one recording. Cut it with --from and --to')
    return res, 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('page')
    p.add_argument('target')
    p.add_argument('--reduced', action='store_true')
    v = sub.add_parser('video')
    v.add_argument('target')
    v.add_argument('--box', help='x,y,w,h of the moving element in the last frame')
    v.add_argument('--from', dest='t0', type=float)
    v.add_argument('--to', dest='t1', type=float)
    for q in (p, v):
        q.add_argument('--brand')
        q.add_argument('--json')
    a = ap.parse_args()
    b = json.load(open(a.brand, encoding='utf-8')) if a.brand else {}
    tokens = {k: t for k, t in mc.tokens_of(b.get('motion')).items() if mc.parse(t)}
    res, code = (report_page if a.cmd == 'page' else report_video)(a, tokens)
    if a.json:
        json.dump(res, open(a.json, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    sys.exit(code)


if __name__ == '__main__':
    main()
