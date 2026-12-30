#!/usr/bin/env python3
"""Measure the label of every interactive element in every frame of its hover, not only at both ends.

  hover_contrast.py guidelines.html [--brand brand.json] [--pages "[data-page], section.page"]
                    [--steps N] [--lost 25] [--reduced] [--strips check/hover] [--all-strips]
                    [--md check/hover.md] [--json out.json]

text_contrast.py measures text at rest and contrast.py measures color pairs, so a hover can pass at
both ends while its label breaks up or fades in between: a crossfade that swaps the text and fill
colors, a sweep or a mask edge that passes over the letters. The rule: every frame of a hover keeps
the label at its contrast floor, not only the two end states.

The page is rendered in Chromium at 1440 px. Its own timers wait while an element is measured. Every a, button, [role=button], [role=switch] and
[tabindex] is hovered with the mouse, and focused from the keyboard (:focus-visible). When that starts
a transition or an animation in the element, everything it started is paused and stepped on one shared
clock, from 0% to 100% of the longest one: one step per display frame at 60 Hz (never fewer than 9), so
a fast edge is not missed between two steps. --steps N forces a fixed number instead. A change longer
than 2 seconds is capped at 121 steps, and its report line says so.

At each step the label is measured from pixels, because the ground under a moving mask, a gradient or
a pattern cannot be read from computed styles:

  ground    a screenshot with the text hidden
  glyph     the same frame with the text; where the two differ, there is a letter
  expected  where the letters should be: their shape at the end states (the text painted white, then
            black), placed on each character's box in this frame

Per character:
  ratio     WCAG 2 contrast of the glyph color on its ground: the ratio three quarters of the solid
            glyph pixels reach (lost pixels left out while at least half of them remain)
  lost      share of the expected glyph pixels that cannot be told from the ground (under 1.2:1)

Fails when any step puts a character under the floor (brand.json color.contrast.text, default 4.5, and
color.contrast.largeText, default 3, as in text_contrast.py) or loses more than --lost percent of its
pixels. For each failure a strip is written as PNG to --strips: at most 9 pictures, always the first, the
last and the worst step, then failing steps before passing ones.

Not failed, but listed:
  - characters that are there at one end only (a word that appears on hover): judged at that end
  - an element that changes with no transition or animation the browser knows about (at once, or drawn
    by a script frame by frame): there is nothing to step
  - a label filled with a background (background-clip: text), or with no visible text
Two copies of one label, one leaving while the other arrives, are read as one label. Text that turns
or changes shape is compared with its shape at the nearer end state.

--reduced is a separate pass with prefers-reduced-motion: reduce. Only the final state is measured, and an
element that still moves (position, size, rotation, blur) is listed. A change of color or opacity may stay.

Elements inside a wrong-use example (.tile.wrong, [data-wrong]) or data-off-system are skipped.
Embedded pages (iframes with a local src) are read once each, as in text_contrast.py.

Exit 0: no failures. Exit 1: failures. Exit 2: no label was measured, nothing was checked.
"""
import argparse, io, json, math, os, re, sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import embedded  # noqa: E402
from text_contrast import large, load_brand  # noqa: E402

SCALE = 2           # device pixels per CSS pixel
LOST_RATIO = 1.2    # a glyph pixel under this ratio cannot be told from its ground
TOLERANCE = 0.05    # 8-bit rounding of the rendered colors
FRAME_MS = 16.7     # one display frame at 60 Hz
MIN_STEPS = 9
MAX_STEPS = 121     # 2 seconds of frames; a longer change is sampled more coarsely and says so
PICTURES = 9        # the most pictures in one strip
MIN_PIXELS = 6      # fewer expected pixels than this is not a readable character

# Runs before the page's own scripts. While an element is measured its timers and animation frames wait,
# so a script cannot change the page between two screenshots of one step (a menu that opens on a delay).
HOLD_JS = r"""
(() => {
  const {setTimeout: later, setInterval: every, requestAnimationFrame: frame} = window;
  const hold = window.__hcHold = {on: false, queue: [], frame: frame.bind(window)};
  hold.release = () => { hold.on = false; hold.queue.splice(0).forEach(f => later(f, 0)); };
  const held = f => function (...args) { hold.on ? hold.queue.push(() => f.apply(this, args)) : f.apply(this, args); };
  window.setTimeout = (f, ...rest) => later(typeof f === 'function' ? held(f) : f, ...rest);
  window.requestAnimationFrame = f => frame(held(f));
  window.setInterval = (f, ...rest) => every(typeof f === 'function' ? (...args) => { if (!hold.on) f(...args); } : f, ...rest);
})();
"""

SETUP_JS = r"""
(sel) => {
  const TARGETS = 'a, button, [role=button], [role=switch], [tabindex]';
  const off = el => el.closest('[data-off-system], [data-wrong], .tile.wrong');
  const css = document.createElement('style');
  // the text painted in one flat color, or not at all; everything else stays as it is
  const paint = (mode, color, alpha) => `
    [data-hc="${mode}"], [data-hc="${mode}"] *, [data-hc="${mode}"]::before, [data-hc="${mode}"]::after,
    [data-hc="${mode}"] *::before, [data-hc="${mode}"] *::after {
      -webkit-text-fill-color: ${color} !important; -webkit-text-stroke-color: ${color} !important }
    [data-hc="${mode}"] :is(text, tspan, textPath) {
      fill: ${color} !important; stroke: ${mode === 'hide' ? 'none' : 'revert-layer'} !important; fill-opacity: ${alpha} !important }`;
  css.textContent = paint('hide', 'transparent', 0) + paint('white', '#fff', 1) + paint('black', '#000', 1);
  document.head.appendChild(css);

  const H = window.__hc = {els: [], base: new Set(), got: new Set(), armed: false};
  const live = a => a.timeline instanceof DocumentTimeline && a.effect;
  const all = () => document.getAnimations().filter(live);
  const finite = a => Number.isFinite(a.effect.getComputedTiming().endTime);
  const end = a => {
    const t = a.effect.getComputedTiming();
    return finite(a) ? t.endTime : t.delay + (Number(t.duration) || 0);
  };
  const catchNew = () => { for (const a of all()) if (!H.base.has(a) && !H.got.has(a)) { a.pause(); H.got.add(a); } };

  let pages = [...document.querySelectorAll(sel)];
  if (!pages.length) pages = [document.body];
  const seen = new Set();
  let skipped = 0;
  pages.forEach((page, pi) => {
    const id = page.getAttribute('data-page') || page.id || String(pi + 1);
    page.querySelectorAll(TARGETS).forEach(el => {
      if (seen.has(el)) return;
      seen.add(el);
      if (off(el)) { skipped++; return; }
      const cls = [...el.classList].slice(0, 3).map(c => '.' + c).join('');
      H.els.push({el, page: id, name: el.tagName.toLowerCase() + (el.id ? '#' + el.id : cls)});
    });
  });

  // finish what still runs, so the next measurement starts from rest
  H.settle = () => {
    for (let i = 0; i < 5; i++) {
      const run = all().filter(a => finite(a) && a.playState !== 'finished');
      if (!run.length) break;
      run.forEach(a => { try { a.finish(); } catch (e) { a.cancel(); } });
    }
    all().forEach(a => { if (!finite(a)) a.pause(); });
  };
  H.show = i => {
    const el = H.els[i].el;
    el.scrollIntoView({block: 'center', inline: 'center', behavior: 'instant'});
    return el.checkVisibility({visibilityProperty: true, opacityProperty: true});
  };
  // the name in the report, read when the element is measured: a closed menu has no text at load
  H.text = i => {
    const el = H.els[i].el, clean = s => (s || '').replace(/\s+/g, ' ').trim();
    const words = clean(el.innerText) || clean(el.getAttribute('aria-label')) || clean(el.textContent);
    return words.replace(/^(.+) ?\1$/, '$1').slice(0, 60);   // a label drawn twice is named once
  };
  // a point where the mouse reaches the element, and a corner where it does not
  H.points = i => {
    const el = H.els[i].el, inside = (x, y) => { const e = document.elementFromPoint(x, y); return e && el.contains(e); };
    let at = null;
    for (const r of el.getClientRects()) {
      for (const [fx, fy] of [[.5, .5], [.25, .5], [.75, .5], [.1, .5], [.9, .5], [.5, .15], [.5, .85]]) {
        const x = r.left + r.width * fx, y = r.top + r.height * fy;
        if (x >= 0 && y >= 0 && x < innerWidth && y < innerHeight && inside(x, y)) { at = [x, y]; break; }
      }
      if (at) break;
    }
    const away = [[1, 1], [innerWidth - 2, 1], [1, innerHeight - 2], [innerWidth - 2, innerHeight - 2]].find(p => !inside(...p));
    return {at, away: away || [1, 1]};
  };
  H.arm = () => {
    H.base = new Set(all()); H.got = new Set(); H.armed = true;
    const tick = () => { if (!H.armed) return; catchNew(); __hcHold.frame(tick); };
    tick();
  };
  H.caught = (i, state) => {
    const el = H.els[i].el;
    __hcHold.on = true;
    catchNew();
    H.armed = false;
    const own = new Set(el.getAnimations({subtree: true}));
    const mine = [...H.got].filter(a => own.has(a) && end(a) > 0);
    const FADE = /^(color|opacity|fill|stroke|visibility|outline|box-shadow|text-shadow|background-color|text-decoration-color|caret-color|column-rule-color|(border|outline)(-[a-z]+)*-color|outline-.*)$/;
    const props = a => a.transitionProperty ? [a.transitionProperty] : a.effect.getKeyframes().flatMap(k => Object.keys(k))
      .filter(k => !['offset', 'computedOffset', 'easing', 'composite'].includes(k)).map(k => k.replace(/[A-Z]/g, c => '-' + c.toLowerCase()));
    return {on: el.matches(state), focusable: el.tabIndex >= 0,
            own: mine.length, moves: [...new Set(mine.flatMap(props).filter(p => !FADE.test(p)))],
            length: Math.max(0, ...[...H.got].map(end))};
  };
  H.seek = t => { H.got.forEach(a => { a.currentTime = Math.min(t, end(a)); }); };
  H.release = () => {
    H.armed = false;
    H.got.forEach(a => { try { finite(a) ? a.finish() : a.cancel(); } catch (e) { a.cancel(); } });
    H.got = new Set();
    __hcHold.release();
  };
  // A running transition wins over !important, so one that animates the text paint itself gets the
  // flat paint as its keyframes. A page with "transition: all" also answers the paint with
  // transitions of its own: those are finished at once.
  const PAINT = {hide: ['transparent', '0'], white: ['#fff', '1'], black: ['#000', '1']};
  let swapped = [];
  H.paint = (i, mode) => {
    const el = H.els[i].el;
    swapped.forEach(([a, k]) => a.effect.setKeyframes(k));
    swapped = [];
    if (mode) {
      el.setAttribute('data-hc', mode);
      const [color, alpha] = PAINT[mode];
      H.got.forEach(a => {
        const t = a.effect.target, p = a.transitionProperty;
        if (!p || !t || !el.contains(t)) return;
        const svg = t instanceof SVGTextContentElement;
        const key = p === '-webkit-text-fill-color' ? 'webkitTextFillColor' : p === '-webkit-text-stroke-color' ? 'webkitTextStrokeColor'
          : svg && p === 'fill' ? 'fill' : svg && p === 'fill-opacity' ? 'fillOpacity' : null;
        if (!key) return;
        const v = key === 'fillOpacity' ? alpha : color;
        swapped.push([a, a.effect.getKeyframes()]);
        a.effect.setKeyframes({[key]: [v, v]});
      });
    } else el.removeAttribute('data-hc');
    for (let n = 0; n < 5; n++) {
      const extra = all().filter(a => !H.got.has(a) && !H.base.has(a) && a.playState !== 'finished');
      if (!extra.length) break;
      extra.forEach(a => { try { a.finish(); } catch (e) { a.cancel(); } });
    }
  };
  H.box = i => { const r = H.els[i].el.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; };
  // every character of the label, in a fixed order, with its box in this frame
  H.chars = i => {
    const el = H.els[i].el, out = [];
    let clipped = false;
    const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    let n, k = 0;
    while ((n = w.nextNode())) {
      const p = n.parentElement;
      if (!n.data.trim() || !p || p.closest('script, style, noscript, title, desc, defs, template')) continue;
      const cs = getComputedStyle(p), node = k++;
      for (let a = p; a; a = a.parentElement) {
        const s = getComputedStyle(a);
        if ((s.webkitBackgroundClip || s.backgroundClip || '').includes('text') && s.backgroundImage !== 'none') clipped = true;
        if (a === el) break;
      }
      const key = n.data.replace(/\s+/g, ' ').trim(), r = document.createRange();
      let j = 0;
      for (let o = 0; o < n.data.length;) {
        const ch = String.fromCodePoint(n.data.codePointAt(o));
        if (ch.trim()) {
          r.setStart(n, o); r.setEnd(n, o + ch.length);
          const q = [...r.getClientRects()].find(b => b.width > 0 && b.height > 0);
          out.push({id: node + ':' + j, key: key + '\u0000' + j, ch, box: q ? [q.left, q.top, q.right, q.bottom] : null,
                    size: parseFloat(cs.fontSize), weight: parseInt(cs.fontWeight) || 400});
          j++;
        }
        o += ch.length;
      }
    }
    return {chars: out, clipped};
  };
  return {els: H.els.map(({page, name}) => ({page, name})), skipped};
}
"""


def luminance(px):
    c = px / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return c @ np.array([0.2126, 0.7152, 0.0722])


def ratios(a, b):
    x, y = luminance(a), luminance(b)
    return (np.maximum(x, y) + 0.05) / (np.minimum(x, y) + 0.05)


class Frame:
    """Screenshots of one region of the page, as arrays, and the boxes of the characters in it."""

    def __init__(self, pg, clip):
        self.pg, self.clip = pg, clip

    def shot(self):
        x, y, r, b = self.clip
        png = self.pg.screenshot(clip={'x': x, 'y': y, 'width': r - x, 'height': b - y}, animations='allow', caret='hide')
        self.png = png
        return np.asarray(Image.open(io.BytesIO(png)).convert('RGB'))

    def place(self, box):
        """A character's box in device pixels of the screenshot: exact left and top, whole width and height."""
        x, y = self.clip[0], self.clip[1]
        return ((box[0] - x) * SCALE, (box[1] - y) * SCALE,
                max(1, round((box[2] - box[0]) * SCALE)), max(1, round((box[3] - box[1]) * SCALE)))


def differs(a, b):
    return bool((np.abs(a.astype(np.int16) - b).max(axis=2) > 8).any())


def cut(img, left, top, w, h):
    """img[top:top+h, left:left+w]; what lies outside the picture is NaN."""
    out = np.full((h, w) + img.shape[2:], np.nan)
    y0, x0, y1, x1 = max(top, 0), max(left, 0), min(top + h, img.shape[0]), min(left + w, img.shape[1])
    if y1 > y0 and x1 > x0:
        out[y0 - top:y1 - top, x0 - left:x1 - left] = img[y0:y1, x0:x1]
    return out


def shape_of(cover, place):
    """Coverage of one character (0 to 1, relative to its strongest pixel), or None when it is not visible."""
    left, top, w, h = place
    a = np.nan_to_num(cut(cover, int(np.floor(left)), int(np.floor(top)), w, h))
    peak = a.max() if a.size else 0
    if peak < 0.05:
        return None
    a = a / peak
    return a if (a >= 0.5).sum() >= MIN_PIXELS else None


def measure(shown, ground, place, shape, shape_place):
    """(ratio, share of pixels lost) of one character in one frame."""
    left, top, w, h = place
    if shape.shape != (h, w):
        shape = np.asarray(Image.fromarray((shape * 255).astype(np.uint8)).resize((w, h), Image.BILINEAR)) / 255.0
        moved = True
    else:
        moved = any(abs((p - q) - round(p - q)) > 0.05 for p, q in zip(place[:2], shape_place[:2]))
    x0, y0 = int(np.floor(left)), int(np.floor(top))
    want = shape >= 0.5
    best = None
    # a character that moved by part of a pixel is anti-aliased differently: take the best fit around it
    for dy in ((0, -1, 1) if moved else (0,)):
        for dx in ((0, -1, 1) if moved else (0,)):
            a, g = cut(shown, x0 + dx, y0 + dy, w, h), cut(ground, x0 + dx, y0 + dy, w, h)
            q = np.nan_to_num(ratios(a, g), nan=1.0)
            lost = float((q[want] < LOST_RATIO).mean())
            if best is None or lost < best[0]:
                best = (lost, q, a, g)
    lost, q, a, g = best
    solid = shape >= 0.995
    if solid.sum() < 8:
        # a thin letter has no solid pixel: take the coverage out of the color it shows
        solid = shape >= min(0.8, float(np.sort(shape, axis=None)[-min(8, shape.size)]))
        cov = np.clip(shape, 0.05, 1)[..., None]
        q = np.nan_to_num(ratios(np.clip(g + (a - g) / cov, 0, 255), g), nan=1.0)
    vals = q[solid]
    kept = vals[vals >= LOST_RATIO]
    if kept.size * 2 < vals.size:
        return float(np.median(vals)), lost
    return float(np.percentile(kept, 75 if moved else 25)), lost


def merge(results):
    """The copies of one label: the best one counts."""
    return min(results, key=lambda r: (r[1], -r[0]))


class Label:
    """The characters of one element: their shape at the two end states, then a verdict per frame."""

    def __init__(self, first, last, floors, lost_limit):
        """first, last: {'chars', 'frame', 'cover'}; cover is where text is painted at that end."""
        self.floors, self.lost_limit = floors, lost_limit
        self.ends, self.sides, self.one_ended = {}, {}, set()
        for side, end in (('a', first), ('b', last)):
            for c in end['chars']:
                if c['box']:
                    place = end['frame'].place(c['box'])
                    shape = shape_of(end['cover'], place)
                    if shape is not None:
                        self.ends.setdefault(c['id'], {})[side] = (shape, place)
        keys = {c['id']: c['key'] for c in first['chars'] + last['chars']}
        for i, e in self.ends.items():
            self.sides.setdefault(keys[i], set()).add('ab' if len(e) == 2 else next(iter(e)))

    def judge(self, t, chars, frame, shown, ground):
        """One frame: {'t', 'chars', 'fails'}."""
        groups = {}
        for c in chars:
            e = self.ends.get(c['id'])
            if not e:
                continue
            pair = False
            if len(e) == 1:
                side = next(iter(e))
                pair = {'a', 'b'} <= self.sides[c['key']]
                if not pair:
                    self.one_ended.add(c['id'])
                    if t != (0.0 if side == 'a' else 1.0):
                        continue
            shape, at = e.get('a' if t < 0.5 else 'b') or next(iter(e.values()))
            res = measure(shown, ground, frame.place(c['box']), shape, at) if c['box'] else (1.0, 1.0)
            groups.setdefault(c['key'] if pair else c['id'], []).append((res, c))
        out = []
        for copies in groups.values():
            res = merge([r for r, _ in copies])
            c = next(c for r, c in copies if r == res)
            floor = self.floors[1] if large(c) else self.floors[0]
            out.append({'ch': c['ch'], 'box': c['box'], 'ratio': res[0], 'lost': res[1], 'floor': floor,
                        'low': res[0] < floor - TOLERANCE, 'broken': res[1] > self.lost_limit})
        return {'t': t, 'chars': out, 'fails': [c for c in out if c['low'] or c['broken']]}


def step_count(ms, forced=None):
    """(steps, capped): one per display frame, unless a number is forced."""
    if forced:
        return forced, False
    n = max(MIN_STEPS, math.ceil(ms / FRAME_MS) + 1)
    return min(n, MAX_STEPS), n > MAX_STEPS


def spread(items, n):
    """n of the items, evenly spaced over the list."""
    if n >= len(items):
        return list(items)
    return [items[int((k + 0.5) * len(items) / n)] for k in range(n)]


def pick(steps, worst, n=PICTURES):
    """The steps a strip shows, in order: first, last and worst, then failing steps, then passing ones."""
    chosen = {0, len(steps) - 1, worst}
    for bad in (True, False):
        rest = [i for i, s in enumerate(steps) if i not in chosen and bool(s['fails']) == bad]
        chosen.update(spread(rest, max(0, n - len(chosen))))
    return sorted(chosen)


def ranges(steps):
    """The failing steps as stretches: '13%, 25% to 34%'."""
    out, run = [], []
    for s in steps + [{'at': None, 'fail': False}]:
        if s['fail']:
            run.append(s['at'])
        elif run:
            out.append(f'{run[0]:.0%}' + (f' to {run[-1]:.0%}' if len(run) > 1 else ''))
            run = []
    return ', '.join(out)


def severity(c):
    """How far a character is from passing; the higher, the worse."""
    return max(c['lost'], 1 - min(c['ratio'] / c['floor'], 1))


def union(boxes):
    return [min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)]


def font(size):
    try:
        return ImageFont.load_default(size)
    except TypeError:   # Pillow before 10.1 has one size
        return ImageFont.load_default()


def strip(frames, steps, title, path):
    """Pictures side by side (in rows when they are wide), each with its position, worst ratio and worst loss."""
    pics = [Image.open(io.BytesIO(f['png'])).convert('RGB') for f in frames]
    w, h = pics[0].size
    f, small, gap, foot = font(24), font(20), 24, 66
    cell = max(w, 200)
    cols = max(1, min(len(pics), 2400 // (cell + gap)))
    rows = -(-len(pics) // cols)
    f_title = font(26)
    probe = ImageDraw.Draw(Image.new('RGB', (1, 1)))
    width = max(cols * (cell + gap) + gap, int(probe.textlength(title, font=f_title)) + 2 * gap)
    out = Image.new('RGB', (width, 64 + rows * (h + foot + gap)), '#FFFFFF')
    d = ImageDraw.Draw(out)
    d.text((gap, 18), title, fill='#111111', font=f_title)
    for i, (pic, st, fr) in enumerate(zip(pics, steps, frames)):
        x, y = gap + (i % cols) * (cell + gap), 64 + (i // cols) * (h + foot + gap)
        out.paste(pic, (x, y))
        bad = bool(st['fails'])
        d.rectangle([x - 3, y - 3, x + w + 2, y + h + 2], outline='#C62828' if bad else '#BDBDBD', width=3 if bad else 1)
        if bad:
            c = max(st['fails'], key=severity)
            if c['box']:
                l, t, cw, chh = fr['frame'].place(c['box'])
                d.rectangle([x + l - 2, y + t - 2, x + l + cw + 1, y + t + chh + 1], outline='#C62828', width=2)
        ink = '#C62828' if bad else '#444444'
        d.text((x, y + h + 8), f'{st["t"]:.0%}' + ('  FAIL' if bad else ''), fill=ink, font=f)
        if st['chars']:
            d.text((x, y + h + 38), f'{min(c["ratio"] for c in st["chars"]):.2f}:1, {max(c["lost"] for c in st["chars"]):.0%} lost',
                   fill=ink, font=small)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    out.save(path)


class Checker:
    def __init__(self, a, floors):
        self.a, self.floors = a, floors
        self.results, self.notes, self.skipped, self.total, self.hidden, self.still = [], [], 0, 0, 0, 0

    def page(self, pg, selector, where=None):
        got = pg.evaluate(SETUP_JS, selector)
        self.skipped += got['skipped']
        self.total += len(got['els'])
        pg.keyboard.press('Tab')   # from here on, focus set by the script counts as keyboard focus
        pg.evaluate('document.activeElement && document.activeElement.blur()')
        for i, e in enumerate(got['els']):
            e['page'] = where or e['page']
            visible = pg.evaluate('i => __hc.show(i)', i)
            pg.wait_for_timeout(30)
            pg.evaluate('__hc.settle()')
            pt = pg.evaluate('i => __hc.points(i)', i) if visible else {'at': None}
            if not pt['at']:
                self.hidden += 1
                continue
            e['text'] = pg.evaluate('i => __hc.text(i)', i)
            moved = [self.state(pg, i, e, pt, s) for s in ('hover', 'focus-visible')]
            if not any(moved):
                self.still += 1

    def note(self, e, state, what):
        self.notes.append({'page': e['page'], 'element': e['name'], 'text': e['text'], 'state': state, 'what': what})

    def state(self, pg, i, e, pt, state):
        """Measure one element in one state. True when it was measured or listed, False when nothing changes."""
        pg.mouse.move(*pt['away'])
        pg.evaluate('__hc.settle()')
        size = pg.viewport_size

        def region(boxes, pad=6):
            l, t, r, b = union(boxes)
            return (max(0, int(l) - pad), max(0, int(t) - pad), min(size['width'], int(r) + pad + 1), min(size['height'], int(b) + pad + 1))
        rest_clip = region([pg.evaluate('i => __hc.box(i)', i)])
        rest = Frame(pg, rest_clip).shot()
        pg.evaluate('__hc.arm()')
        if state == 'hover':
            pg.mouse.move(*pt['at'])
        else:
            pg.evaluate('i => __hc.els[i].el.focus({preventScroll: true, focusVisible: true})', i)
        pg.wait_for_timeout(60)
        info = pg.evaluate('([i, s]) => __hc.caught(i, s)', [i, ':' + state])
        try:
            if not info['on'] or (state == 'focus-visible' and not info['focusable']):
                return False
            if not info['own'] and not (self.a.reduced and info['length'] == 0):
                changed = differs(Frame(pg, rest_clip).shot(), rest)
                if changed and state == 'hover':
                    self.note(e, state, 'changes with no transition or animation to step (at once, or drawn by a script)')
                    return True
                return False   # a focus ring that appears at once is not a change of the label
            if self.a.reduced and not info['own']:
                if not differs(Frame(pg, rest_clip).shot(), rest):
                    return False
            boxes = [pg.evaluate('i => __hc.box(i)', i)]
            for t in (0, 1):
                pg.evaluate('t => __hc.seek(t)', t * info['length'])
                boxes.append(pg.evaluate('i => __hc.box(i)', i))
            clip = region(boxes)
            if self.a.reduced and info['moves']:
                self.note(e, state, f'still moves with reduced motion ({", ".join(info["moves"])}, {info["length"]:.0f} ms)')
            count, capped = (1, False) if self.a.reduced else step_count(info['length'], self.a.steps)
            points = [1.0] if count == 1 else [k / (count - 1) for k in range(count)]
            ends = []
            for t in (points[0], points[-1]):
                pg.evaluate('t => __hc.seek(t)', t * info['length'])
                fr, seen = Frame(pg, clip), pg.evaluate('i => __hc.chars(i)', i)
                white = self.painted(pg, i, fr, 'white').astype(np.float64)
                cover = np.clip((white - self.painted(pg, i, fr, 'black')).mean(axis=2) / 255, 0, 1)
                pg.evaluate('i => __hc.paint(i, null)', i)
                ends.append({'chars': seen['chars'], 'frame': fr, 'cover': cover})
            if seen['clipped']:
                self.note(e, state, 'not measured: text filled with a background')
                return True
            label = Label(*ends, self.floors, self.a.lost / 100)
            if not label.ends:
                self.note(e, state, 'no visible text to measure')
                return True
            frames, steps = [], []
            for t in points:
                pg.evaluate('t => __hc.seek(t)', t * info['length'])
                fr, chars = Frame(pg, clip), pg.evaluate('i => __hc.chars(i)', i)['chars']
                shown = fr.shot()
                frames.append({'frame': fr, 'png': fr.png})
                ground = self.painted(pg, i, fr, 'hide')
                pg.evaluate('i => __hc.paint(i, null)', i)
                steps.append(label.judge(t, chars, fr, shown, ground))
            if label.one_ended:
                self.note(e, state, f'{len(label.one_ended)} characters are there at one end only: judged at that end')
            info['capped'] = capped
            self.results.append(self.result(e, state, info, frames, steps))
            return True
        finally:
            pg.evaluate('i => { __hc.paint(i, null); __hc.release(); document.activeElement && document.activeElement.blur(); }', i)

    @staticmethod
    def painted(pg, i, fr, mode):
        pg.evaluate('([i, m]) => __hc.paint(i, m)', [i, mode])
        return fr.shot()

    def result(self, e, state, info, frames, steps):
        r = {'page': e['page'], 'element': e['name'], 'text': e['text'], 'state': state, 'ms': round(info['length']),
             'fail': any(s['fails'] for s in steps), 'stepCount': len(steps), 'capped': info['capped'],
             'steps': [{'at': round(s['t'], 4), 'fail': bool(s['fails']),
                        'ratio': round(min((c['ratio'] for c in s['chars']), default=0), 2),
                        'lost': round(max((c['lost'] for c in s['chars']), default=0), 3)} for s in steps]}
        pool = [(i, c) for i, s in enumerate(steps) for c in (s['fails'] if r['fail'] else s['chars'])]
        k, c = max(pool, key=lambda p: severity(p[1]))
        r['worst'] = {'at': round(steps[k]['t'], 4), 'character': c['ch'], 'ratio': round(c['ratio'], 2), 'floor': c['floor'], 'lost': round(c['lost'], 3)}
        if self.a.strips and (r['fail'] or self.a.all_strips):
            slug = re.sub(r'[^a-z0-9]+', '-', f'{e["name"]} {e["text"][:24]} {state}{" reduced" if self.a.reduced else ""}'.lower()).strip('-')
            r['strip'] = os.path.join(self.a.strips, f'{len(self.results) + 1:02d}-{slug}.png')
            show = pick(steps, k)
            strip([frames[i] for i in show], [steps[i] for i in show], f'{e["name"]} "{e["text"][:40]}"  :{state}, {r["ms"]} ms, {len(show)} of {len(steps)} steps  {"FAIL" if r["fail"] else "pass"}', r['strip'])
        return r


def line(r):
    w = r['worst']
    n = f'{r["stepCount"]} step' + ('' if r['stepCount'] == 1 else 's')
    if r['capped']:
        n += f', capped at {MAX_STEPS}: one every {r["ms"] / (r["stepCount"] - 1):.0f} ms'
    s = f'- page {r["page"]}: {r["element"]} "{r["text"]}" :{r["state"]} ({r["ms"]} ms, {n}): worst at {w["at"]:.0%}, ' \
        f'character "{w["character"]}": {w["ratio"]:.2f}:1 (floor {w["floor"]:g}:1), {w["lost"]:.0%} of its pixels lost'
    if r['fail']:
        s += f'; fails at {ranges(r["steps"])}'
    return s + (f'; {r["strip"]}' if r.get('strip') else '')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('html')
    ap.add_argument('--brand')
    ap.add_argument('--pages', default='[data-page], section.page')
    ap.add_argument('--steps', type=int, help='a fixed number of steps from 0%% to 100%% (without it: one per display frame at 60 Hz)')
    ap.add_argument('--lost', type=float, default=25, help='percent of a character\'s pixels that may be lost (default 25)')
    ap.add_argument('--reduced', action='store_true', help='check the final state with prefers-reduced-motion: reduce instead')
    ap.add_argument('--strips', default=os.path.join('check', 'hover'), help='folder for the PNG strips (default check/hover)')
    ap.add_argument('--all-strips', action='store_true', help='a strip for every measured element, not only the failures')
    ap.add_argument('--md')
    ap.add_argument('--json')
    a = ap.parse_args()
    if a.steps is not None and a.steps < 2:
        ap.error('--steps must be 2 or more')
    floor, floor_large, _ = load_brand(a.brand)
    ck = Checker(a, (floor, floor_large))
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        opts = {'device_scale_factor': SCALE, 'reduced_motion': 'reduce' if a.reduced else 'no-preference'}
        pg = b.new_page(viewport={'width': 1440, 'height': 900}, **opts)
        pg.add_init_script(HOLD_JS)
        pg.goto('file://' + os.path.abspath(a.html), wait_until='load', timeout=180000)
        pg.wait_for_timeout(1500)
        embeds, e_off, e_remote = embedded.find(pg, a.pages)
        ck.page(pg, a.pages)
        for e in embeds:
            ep = embedded.open_page(b, e, init=HOLD_JS, **opts)
            ck.page(ep, 'body', embedded.label(e))
            ep.close()
        b.close()
    fails = [r for r in ck.results if r['fail']]
    head = (f'{ck.total} interactive elements: {len(ck.results)} hover or focus changes measured'
            f'{" in their final state (reduced motion)" if a.reduced else f" in {a.steps} steps each (--steps)" if a.steps else ", one step per display frame at 60 Hz"}, '
            f'{ck.still} elements that do not change, {ck.hidden} not visible or not reachable'
            + (f', {ck.skipped} inside wrong-use examples or data-off-system skipped' if ck.skipped else '') + '.')
    out = ['# Hover contrast', '', head,
           f'Floor {floor:g}:1, large text {floor_large:g}:1' + ('' if a.brand else ' (defaults: no --brand given)')
           + f'; a character may lose {a.lost:g}% of its pixels.']
    if embeds or e_off or e_remote:
        out.append(embedded.summary(embeds, e_off, e_remote) + '.')
    if not ck.results:
        out += ['', 'NOT RUN: no label was measured, nothing was checked.']
    for title, rows in (('Failures', [line(r) for r in fails]), ('Passed', [line(r) for r in ck.results if not r['fail']]),
                        ('Not stepped or not measured', [f'- page {n["page"]}: {n["element"]} "{n["text"]}" :{n["state"]}: {n["what"]}' for n in ck.notes])):
        out += ['', f'## {title}', ''] + (rows or ['None.'])
    text = '\n'.join(out) + '\n'
    if a.md:
        open(a.md, 'w', encoding='utf-8').write(text)
    if a.json:
        json.dump({'results': ck.results, 'notes': ck.notes}, open(a.json, 'w'), indent=1)
    print(text)
    if not ck.results:
        sys.stderr.write(f'hover_contrast: NOT RUN: no label with a hover or focus change measured in {a.html}.\n')
        sys.exit(2)
    print(f'{len(ck.results)} changes measured, {len(fails)} failures')
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
