#!/usr/bin/env python3
"""Read how something moves: a page (a file or a live address) or a recording.

  motion_read.py page  <guidelines.html | https://...> [--reduced] [--brand brand.json] [--screens 40] [--json out.json]
  motion_read.py video <recording.mp4> [--box x,y,w,h] [--from s] [--to s] [--brand brand.json] [--json out.json]

page   lists every transition and animation the browser knows on the page, embedded pages included: which
       properties change, for how long, on which curve, on how many elements. Use it on the brand's present
       site before the motion tokens are chosen, and on a page you were asked to match.
       It names what moves on its own for more than five seconds (WCAG 2.2, 2.2.2 asks for a way to pause it
       when it stands beside other content) and what makes the browser lay the page out again on every frame.
       Then it scrolls through the page and names
         what scrolling moves: a thing that travels, turns, grows or draws itself while the page goes by, on top of
           going by with it. Pinned and sticky parts that stand still are not named
         what a script moves when it is reached, or all the time
         a page that takes the wheel: it stops the browser's own scrolling and moves in its own time
         a link inside the page whose target ends up under the header
       With --brand the finding is compared with motion.scroll, when the owner has decided on it.
--reduced  opens the page as a reader who asked for less motion. Movement must be gone: position, size,
       rotation, blur, a line that draws itself. Changes of color and opacity may stay (WCAG 2.2, 2.3.3 does
       not count them as motion animation). Anything that still moves fails, also what moves only while the page is
       scrolled: the page goes by, nothing in it does more than that. The first screen is also photographed three
       times, so a movement drawn by a script or a video is found as well. A part that has to move to say what it
       says (a line that shows how far one has read) carries data-scroll-ok="why" and is named, not failed.
       Exit 0: nothing moves. Exit 1: something still moves.
video  follows one moving element through a recording and measures how long it takes, how far it goes past
       its end and which curve fits its path. With --brand it names the brand's own token when one fits.
       The element is found by itself when it stands out from its ground and does not overlap its own start;
       otherwise give its box in the last frame, in pixels of the recording. The result is as exact as the
       frame rate allows; the script prints that margin.

The page is opened 1440 px wide; look at the phone's width yourself. A long page is read at --screens places spread
over it, and the script says how many of its screens that is.
--screens 0 leaves the scrolling out.
Not read: what a canvas or a film shows while the page is scrolled (each large one is named: look at it), motion a
script draws on a canvas or frame by frame (page mode, without --reduced), the scrolling of a page embedded in this
one, and in video mode a change of size, blur or color.
Exit 1 without --reduced: the page scrolls in a way the owner decided against. Exit 2: nothing was read, or the page
draws its own scrolling and could not be read.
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


SCROLL = r"""
async (most) => {
  const STEP = 60, wait = ms => new Promise(r => setTimeout(r, ms)), frame = () => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
  const name = el => {
    const c = (typeof el.className === 'string' ? el.className : '').trim().split(/\s+/).filter(Boolean)[0];
    return el.tagName.toLowerCase() + (el.id ? '#' + el.id : c ? '.' + c : '');
  };
  // what scrolls: the page, or in an app the largest box that does
  let box = document.scrollingElement || document.documentElement;
  if (box.scrollHeight <= innerHeight + 10) {
    box = [...document.querySelectorAll('body *')].filter(e => /auto|scroll/.test(getComputedStyle(e).overflowY) && e.scrollHeight > e.clientHeight + 10 && e.clientHeight > innerHeight * .4)
      .sort((a, b) => b.clientWidth * b.clientHeight - a.clientWidth * a.clientHeight)[0];
  }
  if (!box) return {none: true};
  const page = box === document.scrollingElement || box === document.documentElement, H = page ? innerHeight : box.clientHeight, max = box.scrollHeight - H;
  const go = y => box.scrollTo({top: y, behavior: 'instant'}), at = () => box.scrollTop;
  const turn = t => { const m = /^matrix(3d)?\(([^)]*)\)/.exec(t); if (!m) return 0; const v = m[2].split(',').map(Number); return Math.atan2(v[1], v[0]) * 180 / Math.PI; };
  const size = (el, t, r) => {     // of a turned part: its own size, not the box around it
    const m = /^matrix\(([^)]*)\)/.exec(t), v = m && m[1].split(',').map(Number);
    return v && el.offsetWidth && Math.abs(v[1]) > .001 ? [el.offsetWidth * Math.hypot(v[0], v[1]), el.offsetHeight * Math.hypot(v[2], v[3])] : [r.width, r.height];
  };
  const snap = () => {
    const o = new Map();
    document.querySelectorAll('body *').forEach(el => {
      const r = el.getBoundingClientRect();
      if (r.width * r.height < 16 || r.bottom < -80 || r.top > innerHeight + 80 || r.right < -innerWidth || r.left > 2 * innerWidth) return;
      if (el.closest('[data-off-system], [data-wrong], .tile.wrong')) return;
      const c = getComputedStyle(el);
      if (c.visibility === 'hidden' || c.display === 'none') return;
      const [w, h] = size(el, c.transform, r), cx = r.left + r.width / 2, cy = r.top + r.height / 2;
      o.set(el, {x: cx - w / 2, y: cy - h / 2, w, h, a: turn(c.transform), t: c.transform + c.translate + c.rotate + c.scale + (el.getAttribute('style') || ''),
        dash: c.strokeDasharray === 'none' ? 0 : 100 * (parseFloat(c.strokeDashoffset) || 0) / (parseFloat(c.strokeDasharray) || 1), bg: c.backgroundImage === 'none' ? '' : c.backgroundPosition, clip: c.clipPath + (c.maskPosition || ''), blur: c.filter, v: el.tagName === 'VIDEO' ? el.currentTime : 0});
    });
    return o;
  };
  const held = el => { for (let e = el; e && e !== document.body; e = e.parentElement) { const p = getComputedStyle(e).position; if (p === 'sticky' || p === '-webkit-sticky') return true; } return false; };
  // what a pair of pictures shows beyond the page going by: {what: how much}
  const more = (el, p, q, d) => {
    const o = {}, dx = q.x - p.x, dy = q.y - p.y, T = 1.5;
    const middle = dx + (q.w - p.w) / 2;     // a part that only grows does not travel
    if (Math.abs(q.w - p.w) > T ? Math.min(Math.abs(dx), Math.abs(middle)) > T : Math.abs(dx) > T) o.sideways = Math.abs(q.w - p.w) > T ? middle : dx;
    if (Math.abs(q.w - p.w) > T) o.width = q.w - p.w;
    if (Math.abs(q.h - p.h) > T) o.height = q.h - p.h;
    const turned = ((q.a - p.a + 540) % 360) - 180;
    if (Math.abs(turned) > .4) o.turn = turned;
    if (o.turn && el.offsetWidth === undefined) { delete o.width; delete o.height; }     // a turned shape in an SVG has only the box around it
    const byPage = Math.abs(dy + d), still = Math.abs(dy);
    if (Math.min(byPage, still) > T && !(held(el) && dy <= T && dy >= -d - T) && !o.height && !o.turn) o['another speed'] = dy + d;
    if (Math.abs(q.dash - p.dash) > .5) o['line that draws itself'] = q.dash - p.dash;
    if (p.bg && q.bg && p.bg !== q.bg) o['picture behind it'] = 1;
    if (p.clip !== q.clip) o['cut-out'] = 1;
    if (p.blur !== q.blur) o.blur = 1;
    if (Math.abs(q.v - p.v) > .02 && el.paused) o['film played by scrolling'] = 1;
    return o;
  };
  const found = new Map(), came = new Map(), n = Math.max(1, Math.ceil(max / H) + 1), stops = Math.min(most, n);
  const note = (map, el, what, sum, y) => {
    const k = name(el), v = map.get(k) || {el: k, what: {}, screens: new Set(), n: new Set(), ok: ''};
    v.what[what] = Math.max(v.what[what] || 0, Math.abs(sum)); v.screens.add(Math.round(y / H) + 1); v.n.add(el);
    const ok = el.closest('[data-scroll-ok]');
    if (ok) v.ok = ok.dataset.scrollOk.trim();      // without a reason it is not an exception
    map.set(k, v);
  };
  // a child that goes along with its parent is not a second finding
  const top = (el, m) => {
    for (let e = el.parentElement; e; e = e.parentElement) { const b = m.get(e); if (b && ('turn' in b || 'width' in b || 'height' in b)) return false; }
    const p = el.parentElement, a = m.get(el), b = p && m.get(p); return !b || Object.keys(a).some(k => !(k in b) || Math.abs(a[k] - b[k]) > 2);
  };
  const never = new Set(), late1 = new Map();     // still moving after the wait: looked at again at the end
  const own = () => {             // loops stand still while the page is read; true while one that ends still runs
    let on = false;
    document.getAnimations().forEach(g => {
      if (g.playState !== 'running' || !(g.timeline instanceof DocumentTimeline)) return;
      const t = g.effect && g.effect.getComputedTiming();
      if (t && t.iterations === Infinity) g.pause(); else if (t && t.duration) on = true;
    });
    return on;
  };
  const calm = async (y, rounds = 14) => {     // wait until nothing moves by itself; what a script moves meanwhile has come in
    own();
    let a = snap(), late = new Map(), hot = new Map();
    const from = a;
    for (let i = 0; i < rounds; i++) {
      await wait(90);
      const busy = own(), b = snap();
      hot = new Map();
      b.forEach((q, el) => { const p = a.get(el); if (p && !never.has(el) && p.t !== q.t) { const o = more(el, p, q, 0); delete o['another speed']; if (Math.abs(q.y - p.y) > 1.5) o['up or down'] = q.y - p.y; if (Object.keys(o).length) hot.set(el, o); } });
      hot.forEach((o, el) => { if (!el.getAnimations().length) late.set(el, o); });
      a = b;
      if (!hot.size && !busy) break;
    }
    hot.forEach((o, el) => { never.add(el); late1.set(el, [o, y]); late.delete(el); });
    late.forEach((o, el) => { if (top(el, late)) { const p = from.get(el), q = a.get(el); Object.keys(o).forEach(k => note(came, el, k, p && q ? (k === 'sideways' ? q.x - p.x : k === 'up or down' ? q.y - p.y : k === 'width' ? q.w - p.w : k === 'height' ? q.h - p.h : k === 'turn' ? q.a - p.a : o[k]) : o[k], y)); } });
    return a;
  };
  const start = at();
  for (let k = 0; k < stops; k++) {
    const y0 = stops === 1 ? 0 : Math.round(k * Math.max(0, max - 3 * STEP) / (stops - 1));
    go(y0); await frame();
    let prev = await calm(y0, k ? 14 : 45), pos = at();      // a page may open with a movement of its own
    const parts = [];
    for (let j = 1; j <= 3; j++) {
      go(Math.min(max, y0 + j * STEP)); await frame();
      const cur = await calm(y0), d = at() - pos, m = new Map();
      if (d > 5) cur.forEach((q, el) => { const p = prev.get(el); if (p && ![...never].some(e => e.contains(el))) { const o = more(el, p, q, d); if (Object.keys(o).length) m.set(el, o); } });
      parts.push([m, d]); prev = cur; pos = at();
    }
    // once is a change of state (a header that gets smaller), twice in a row in one direction is a movement tied to the page
    const sum = new Map();
    parts.forEach(([m]) => m.forEach((o, el) => Object.keys(o).forEach(w => { const s = sum.get(el) || {}; (s[w] = s[w] || []).push(o[w]); sum.set(el, s); })));
    const real = new Map();
    sum.forEach((s, el) => { const o = {}; Object.keys(s).forEach(w => { if (s[w].length >= 2 && (s[w].every(x => x > 0) || s[w].every(x => x < 0))) o[w] = s[w].reduce((a, b) => a + b, 0) / s[w].length / STEP * 100; }); if (Object.keys(o).length) real.set(el, o); });
    real.forEach((o, el) => { if (top(el, real)) Object.keys(o).forEach(w => note(found, el, w, o[w], y0)); });
  }
  // what was still moving when the wait was over: does it ever stop?
  if (never.size) {
    const put = el => { const r = el.getBoundingClientRect(); return [r.left, r.top + at(), r.width, r.height, getComputedStyle(el).transform, getComputedStyle(el).strokeDashoffset].join(); };
    const still = new Map(), ends = new Set(never);
    for (let i = 0; i < 12; i++) { never.forEach(el => { const v = put(el); if (still.has(el) && still.get(el) !== v) ends.delete(el); still.set(el, v); }); await wait(250); }
    ends.forEach(el => { never.delete(el); const [o, y] = late1.get(el); if (el.isConnected) Object.keys(o).forEach(k => { note(came, el, k, 0, y); came.get(name(el)).what[k] = 0; }); });     // how far is not known: the wait was shorter
  }
  const stay = [...document.querySelectorAll('body *')].filter(e => { const c = getComputedStyle(e); return c.backgroundAttachment === 'fixed' && /url\(/.test(c.backgroundImage); });
  stay.forEach(el => note(found, el, 'picture standing behind it', 1, Math.max(0, el.getBoundingClientRect().top + at())));
  // where a link inside the page lands
  const under = [], seen = new Set();
  for (const l of document.querySelectorAll('a[href*="#"]')) {
    let id; try { const u = new URL(l.href); if (u.pathname !== location.pathname || u.search !== location.search) continue; id = decodeURIComponent(u.hash.slice(1)); } catch { continue; }
    const t = id && document.getElementById(id);
    if (!t || seen.has(id) || seen.size >= 40) continue;
    seen.add(id); t.scrollIntoView({block: 'start', behavior: 'instant'}); await frame(); await frame();
    const words = document.createTreeWalker(t, NodeFilter.SHOW_TEXT, {acceptNode: x => x.textContent.trim() && x.parentElement.getClientRects().length ? 1 : 3}).nextNode();
    const g = document.createRange(); if (!words) continue; g.selectNodeContents(words);
    const r = g.getClientRects()[0]; if (!r || r.top > innerHeight) continue;
    let bar = document.elementFromPoint(Math.min(innerWidth - 2, Math.max(1, r.left + Math.min(20, r.width / 2))), Math.max(1, r.top + r.height * .4));
    while (bar && bar !== document.body && !/fixed|sticky/.test(getComputedStyle(bar).position)) bar = bar.parentElement;
    if (!bar || bar === document.body || bar.contains(t) || t.contains(bar)) continue;
    const b = bar.getBoundingClientRect();
    if (b.top <= 2 && b.bottom > r.top + 1) under.push({to: '#' + id, bar: name(bar), high: Math.round(b.bottom), over: Math.round(b.bottom - r.top)});
  }
  go(start);
  const list = m => [...m.values()].map(v => ({el: v.el, what: v.what, screens: [...v.screens].sort((a, b) => a - b), n: v.n.size, ok: v.ok}));
  const big = [...document.querySelectorAll('canvas')].filter(c => { const r = c.getBoundingClientRect(); return r.width * r.height > innerWidth * innerHeight * .2; }).map(name);
  return {screens: n, read: stops, inside: page ? '' : name(box), found: list(found), came: list(came), never: [...new Set([...never].map(name))], under, canvas: [...new Set(big)]};
}
"""

PLAIN = {'picture behind it': 'the picture behind it moves', 'picture standing behind it': 'the picture behind it stands still while the part goes by',
         'cut-out': 'its cut-out moves', 'blur': 'its blur changes', 'film played by scrolling': 'scrolling plays its film'}
UNIT = {'sideways': 'px sideways', 'width': 'px of width', 'height': 'px of height', 'turn': 'degrees', 'another speed': 'px beside the page\'s own speed',
        'line that draws itself': 'percent of a line that draws itself', 'up or down': 'px up or down'}


def wheel(pg):
    """Does the page take the wheel, and how long does it go on after one turn? (taken, ms) or None when it cannot scroll."""
    pg.evaluate("""() => { window.__w = null; addEventListener('wheel', e => setTimeout(() => { window.__w = e.defaultPrevented; }), {capture: true, passive: true}); scrollTo({top: 0, behavior: 'instant'}); }""")
    pg.wait_for_timeout(200)
    pg.mouse.move(720, 450)
    pg.mouse.wheel(0, 600)
    ys = pg.evaluate("""async () => { const o = [], s = performance.now(); while (performance.now() - s < 2600) { o.push([performance.now() - s, scrollY]); await new Promise(r => requestAnimationFrame(r)); } return o; }""")
    taken = pg.evaluate('window.__w')
    end = ys[-1][1]
    if taken is None:
        return None
    late = [t for t, y in ys if abs(y - end) > 2]
    return bool(taken), round(late[-1]) if late else 0, end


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


def read_page(target, reduced, screens=40):
    from playwright.sync_api import sync_playwright
    recs, drawn, scroll = [], None, None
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
        if screens:
            scroll = pg.evaluate(SCROLL, screens)
            scroll['wheel'] = wheel(pg)
        b.close()
    return recs, drawn, scroll


def said(v, per):
    """What one part does while the page is scrolled, in words, and where."""
    much = [f'{x:.0f} {UNIT[k]}' if x else k for k, x in v['what'].items() if k in UNIT]
    o = ([' and '.join(much) + (' for every 100 px of scrolling' if per else '')] if much else []) + [PLAIN[k] for k in v['what'] if k in PLAIN]
    on = v['screens']
    where = ('screen ' if len(on) == 1 else 'screens ') + ', '.join(map(str, on[:5])) + (' and more' if len(on) > 5 else '')
    return ', '.join(o), where + (f', {v["n"]} of them' if v['n'] > 1 else '')


def report_scroll(sc, reduced, decided):
    """Prints what scrolling does. (how many things still move or go against the decision, could it be read)"""
    if not sc:
        return 0, True
    w = sc.get('wheel')
    if sc.get('none'):
        if w and w[0]:
            print('NOT READ  the page takes the wheel and draws the scrolling itself: the browser sees nothing to scroll. Record the screen and look')
            return 0, False
        print('the page fits its screen: nothing to scroll')
        return 0, True
    bad = 0
    for v in sc['found'][:20]:
        what, where = said(v, True)
        if v['ok']:
            print(f'kept on purpose  {v["el"]}: {what}. {v["ok"]}')
            continue
        bad += 1
        print(f'{"STILL MOVES" if reduced else "MOVES WITH THE PAGE"}  {v["el"]}: {what} ({where})')
    known = {v['el'] for v in sc['found']}
    for v in [v for v in sc['came'] if not v['ok'] and v['el'] not in known][:20]:
        what, where = said(v, False)
        bad += 1
        print(f'{"STILL MOVES" if reduced else "COMES IN BY ITSELF"}  {v["el"]}: {what}, moved by a script when it is reached ({where})')
    for el in sc['never'][:12]:
        bad += 1
        print(f'{"STILL MOVES" if reduced else "MOVES ALL THE TIME"}  {el}: a script moves it, scrolled or not')
    if w and w[0]:
        slow = w[1] > 200
        bad += slow
        then = f' and goes on for {w[1]} ms after one turn of the wheel' if w[2] else ' and does not move on: the part under the pointer keeps the wheel for itself, or a script draws the scrolling'
        print(f'{"STILL MOVES" if reduced and slow else "TAKES THE WHEEL"}  the page stops the browser\'s own scrolling{then}')
    for u in sc['under'][:12]:
        print(f'UNDER THE HEADER  a link to {u["to"]} ends with {u["over"]} px of its first line behind {u["bar"]}. scroll-padding-top of at least {u["high"]} px on the page keeps it free')
    for c in sc['canvas']:
        print(f'NOT READ  {c}: a large canvas. Scroll past it and look')
    quiet = not (sc['found'] or sc['came'] or sc['never'] or (w and w[0]))
    print(f'scrolled at {sc["read"]} of {sc["screens"]} screens' + (f' inside {sc["inside"]}' if sc['inside'] else '')
          + (': the page goes by and nothing in it moves on top of that' if quiet else ''))
    if reduced:
        return bad, True
    want, wrong = decided.get('scroll') or {}, []
    if want.get('page') == 'native' and w and w[0]:
        wrong.append('motion.scroll says the browser scrolls the page, and this page takes the wheel')
    names = [v['el'] for v in sc['found'] if not v['ok']]
    if want.get('drives') == [] and names:
        wrong.append('motion.scroll says scrolling moves nothing, and it moves ' + ', '.join(names[:6]))
    if decided.get('anchorPx') and sc['under']:
        wrong.append(f'logo.header.scrolled.anchorPx leaves {decided["anchorPx"]} px free above a title that was jumped to, and this page hides {len(sc["under"])} of them')
    for x in wrong:
        print('NOT AS DECIDED  ' + x)
    return len(wrong), True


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
    recs, drawn, sc = read_page(a.target, a.reduced, a.screens)
    res = {'target': a.target, 'reduced': a.reduced, 'records': recs, 'scroll': sc}
    b = json.load(open(a.brand, encoding='utf-8')) if a.brand else {}
    bar = ((b.get('logo') or {}).get('header') or {}).get('scrolled') or {}
    decided = {'scroll': (b.get('motion') or {}).get('scroll'), 'anchorPx': bar.get('anchorPx')}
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
        rest, seen = report_scroll(sc, True, decided)
        print(f'{len(recs)} transitions and animations read with reduced motion, {len(left) + bool(drawn) + rest} still move' + ('' if seen else '. The scrolling was not read, so this is not a pass'))
        res['drawn'] = drawn
        code = 1 if left or drawn or rest else 0 if seen else 2
    elif not recs:
        moved = sc and (any(sc.get(k) for k in ('found', 'came', 'never')) or (not sc.get('none') and (sc.get('wheel') or [0])[0]))
        print('no transition or animation with a duration on this page. What moves is tied to scrolling or comes from a script:' if moved else
              'NOT READ: the browser knows no transition or animation on this page. Motion drawn by a script is not read here: record the screen and use video')
        code = 1 if report_scroll(sc, False, decided)[0] else 0 if moved else 2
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
        code = 1 if report_scroll(sc, False, decided)[0] else 0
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
    p.add_argument('--screens', type=int, default=40, help='how many places of a long page to scroll to; 0 leaves the scrolling out')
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
