#!/usr/bin/env python3
"""Check that every drawing follows the brand's illustration style, as it is written down in numbers.

  illustration_check.py options/illustration-b.svg --measure          read the picked sample, print the record
  illustration_check.py illustrations/ --brand brand.json [--sheet check/illustrations.png]
                        [--md check/illustrations.md]                 compare every drawing with the record

"Friendly line drawings with a lot of air" fits a hundred styles. A style somebody else can draw in is a
handful of numbers: which line weights, which colors, whether colors fade into each other. This script reads
them from the sample the person picked and holds every later drawing against them. It never edits a file.

The record is `illustration` in brand.json. Every entry is optional; what is not recorded is listed as not
decided and fails nothing:
  used          false when the brand decided against illustration; then a drawing is a finding
  canvas        ["480 320"]     the sizes a drawing may have, in drawing units (width height of the viewBox).
                                All drawings are made at one scale, so a line of 8 is a line of 8 in each
  lines         {"widths": [8], "cap": "butt", "join": "miter"}   a pair is a range:
                                [[0.8, 1.4], 2.4]. widths [] means no lines at all
  colors        [{"hex": "#14532D", "role": "line", "share": [0.05, 0.3]}]   no other color; share is optional:
                                the smallest and largest part of the picture it may cover
  radii         [0]             the corner radii of rectangles; 0 is a square corner
  gradients, transparency, effects (shadow, blur, blend modes), text, pictures      true or false
  never         ["..."]         what the style never shows, in words. No script sees it: it is printed as a
                                list to go through by eye
Read from each .svg as the browser draws it: styles, groups, transforms and repeated symbols included.
What it cannot see: whether the drawing is a good one, whether a hand has five fingers, whether the level
of detail fits. Look at --sheet for that: all drawings at one scale, beside each other.
--measure writes what is there, and what is there is not yet a decision: show the person the record and let
them strike, widen or round it. `measured` beside a color is the part of the picture it covers in the sample.
Exit 1 when a drawing differs from the record. Exit 2 when there is nothing to read or nothing recorded.

Install: pip install playwright pillow numpy && python -m playwright install chromium
"""
import argparse, base64, glob, html, io, json, os, re, sys

import numpy as np
from PIL import Image

READ_JS = r"""
() => {
  const svg = document.querySelector('svg'), NS = 'http://www.w3.org/2000/svg';
  let vb = (svg.getAttribute('viewBox') || '').trim().split(/[\s,]+/).map(Number);
  if (vb.length !== 4 || vb.some(isNaN)) vb = [0, 0, parseFloat(svg.getAttribute('width')) || 300, parseFloat(svg.getAttribute('height')) || 150];
  svg.setAttribute('viewBox', vb.join(' ')); svg.setAttribute('width', vb[2]); svg.setAttribute('height', vb[3]);
  svg.style.cssText += ';display:block;width:' + vb[2] + 'px;height:' + vb[3] + 'px';
  // a repeated symbol becomes what it draws, so its lines are read at the size they have there
  for (let round = 0; round < 6; round++) {
    const uses = [...svg.querySelectorAll('use')].filter(u => !u.closest('defs, symbol, clipPath, mask, pattern, marker'));
    if (!uses.length) break;
    uses.forEach(u => {
      const ref = (u.getAttribute('href') || u.getAttributeNS('http://www.w3.org/1999/xlink', 'href') || '').replace(/^#/, '');
      const t = ref && svg.querySelector('[id="' + CSS.escape(ref) + '"]');
      const g = document.createElementNS(NS, 'g');
      [...u.attributes].forEach(a => { if (!/^(x|y|width|height|id|href|xlink:href)$/.test(a.name)) g.setAttribute(a.name, a.value); });
      g.setAttribute('transform', (u.getAttribute('transform') || '') + ' translate(' + (u.getAttribute('x') || 0) + ' ' + (u.getAttribute('y') || 0) + ')');
      if (t) {
        let c = t.cloneNode(true);
        if (t.tagName.toLowerCase() === 'symbol') {
          const s = document.createElementNS(NS, 'svg');
          [...t.attributes].forEach(a => { if (a.name !== 'id') s.setAttribute(a.name, a.value); });
          ['width', 'height'].forEach(k => { if (u.getAttribute(k)) s.setAttribute(k, u.getAttribute(k)); });
          while (c.firstChild) s.appendChild(c.firstChild);
          c = s;
        }
        c.removeAttribute('id');
        g.appendChild(c);
      }
      u.replaceWith(g);
    });
  }
  const hex = c => { const m = (c || '').match(/rgba?\(([^)]+)\)/); if (!m) return null; const v = m[1].split(/[\s,\/]+/).map(Number);
    return {hex: '#' + v.slice(0, 3).map(x => Math.round(x).toString(16).padStart(2, '0')).join('').toUpperCase(), a: v.length > 3 ? v[3] : 1}; };
  const o = {canvas: [vb[2], vb[3]], strokes: [], colors: {}, radii: [], gradients: 0, transparency: 0, effects: [], text: 0, pictures: 0, shapes: 0};
  const add = (c, how) => { (o.colors[c] = o.colors[c] || {fill: 0, line: 0, fade: 0})[how]++; };
  const paint = (v, how) => {
    const ref = (v || '').match(/^url\(["']?#([^"')]+)/);
    if (ref) {
      const t = svg.querySelector('[id="' + CSS.escape(ref[1]) + '"]');
      if (t && /gradient/i.test(t.tagName)) {
        o.gradients++;
        const href = (t.getAttribute('href') || t.getAttribute('xlink:href') || '').replace(/^#/, '');
        const from = t.querySelector('stop') ? t : href && svg.querySelector('[id="' + CSS.escape(href) + '"]');
        from && from.querySelectorAll('stop').forEach(s => { const c = hex(getComputedStyle(s).stopColor); if (c) add(c.hex, 'fade'); });
      } else if (t) o.effects.push('pattern');
      return true;
    }
    const c = hex(v);
    if (!c || !c.a) return false;
    if (c.a < 1) o.transparency++;
    add(c.hex, how);
    return true;
  };
  svg.querySelectorAll('path, line, polyline, polygon, rect, circle, ellipse, text, image, foreignObject').forEach(el => {
    if (el.closest('defs, symbol, clipPath, mask, pattern, marker')) return;
    const cs = getComputedStyle(el), tag = el.tagName.toLowerCase();
    if (cs.display === 'none' || cs.visibility === 'hidden') return;
    let op = 1;
    for (let a = el; a && a !== svg.parentElement; a = a.parentElement) {
      const c = getComputedStyle(a);
      op *= parseFloat(c.opacity);
      if (c.filter !== 'none') o.effects.push('filter');
      if (c.mixBlendMode !== 'normal') o.effects.push('blend mode');
    }
    if (!op) return;
    if (tag === 'image') { o.pictures++; return; }
    if (tag === 'text' || tag === 'foreignobject') { if (el.textContent.trim()) o.text++; else return; }
    o.shapes++;
    if (op < 1) o.transparency++;
    const b = el.getBBox ? el.getBBox() : {width: 1, height: 1}, m = el.getScreenCTM && el.getScreenCTM();
    const k = m ? Math.sqrt(Math.abs(m.a * m.d - m.b * m.c)) : 1;
    if (tag !== 'line' && b.width && b.height && parseFloat(cs.fillOpacity) > 0 && paint(cs.fill, 'fill') && parseFloat(cs.fillOpacity) < 1) o.transparency++;
    const w = parseFloat(cs.strokeWidth);
    if (cs.stroke !== 'none' && w > 0 && parseFloat(cs.strokeOpacity) > 0) {
      if (paint(cs.stroke, 'line')) {
        o.strokes.push({w: Math.round(w * (cs.vectorEffect === 'non-scaling-stroke' ? 1 : k) * 100) / 100, cap: cs.strokeLinecap, join: cs.strokeLinejoin});
        if (parseFloat(cs.strokeOpacity) < 1) o.transparency++;
      }
    }
    if (tag === 'rect') o.radii.push(Math.round((parseFloat(cs.rx) || parseFloat(cs.ry) || 0) * k * 100) / 100);
  });
  o.effects = [...new Set(o.effects)];
  return o;
}
"""

KINDS = [('gradients', 'color gradient'), ('transparency', 'transparent part'), ('effects', 'effect'), ('text', 'text'), ('pictures', 'picture placed inside')]


def num(v):
    return f'{v:g}'


def listed(vals):
    return ', '.join(f'{num(v[0])} to {num(v[1])}' if isinstance(v, list) else num(v) for v in vals) or 'none'


def within(x, allowed):
    return any((v[0] - 0.05 <= x <= v[1] + 0.05) if isinstance(v, list) else abs(x - v) <= 0.05 for v in allowed)


def rgb(h):
    h = h.lstrip('#')
    h = ''.join(c * 2 for c in h) if len(h) == 3 else h
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def norm_hex(h):
    return '#%02X%02X%02X' % rgb(h)


def read(files):
    from playwright.sync_api import sync_playwright
    out = []
    with sync_playwright() as p:
        br = p.chromium.launch()
        for f in files:
            src = open(f, encoding='utf-8', errors='replace').read()
            i = src.find('<svg')
            if i < 0:
                out.append({'file': f, 'error': 'no <svg> in the file'})
                continue
            pg = br.new_page(viewport={'width': 800, 'height': 600}, java_script_enabled=True)
            # nothing is fetched from outside: a drawing has to hold on its own
            pg.route('**/*', lambda r: r.abort() if not r.request.url.startswith(('data:', 'about:')) else r.continue_())
            pg.set_content('<body style="margin:0;background:transparent">' + re.sub(r'<script\b.*?</script>', '', src[i:], flags=re.S | re.I) + '</body>')
            d = pg.evaluate(READ_JS)
            d['file'] = f
            w, h = d['canvas']
            pg.set_viewport_size({'width': max(1, round(w)), 'height': max(1, round(h))})
            d['png'] = pg.screenshot(omit_background=True)
            out.append(d)
            pg.close()
        br.close()
    return out


def shares(d, hexes):
    """{hex: part of the picture}, every opaque pixel given to the nearest listed color."""
    px = np.asarray(Image.open(io.BytesIO(d['png'])).convert('RGBA')).reshape(-1, 4).astype(int)
    px = px[px[:, 3] > 127][:, :3]
    if not len(px) or not hexes:
        return {}
    ref = np.array([rgb(h) for h in hexes])
    near = np.argmin(((px[:, None, :] - ref[None, :, :]) ** 2).sum(2), axis=1)
    return {h: float((near == i).mean()) for i, h in enumerate(hexes)}


def measure(ds):
    """The record as the drawings in ds have it."""
    widths = sorted({s['w'] for d in ds for s in d['strokes']})
    caps, joins = sorted({s['cap'] for d in ds for s in d['strokes']}), sorted({s['join'] for d in ds for s in d['strokes']})
    hexes = sorted({c for d in ds for c in d['colors']})
    use = {h: {k: sum(d['colors'].get(h, {}).get(k, 0) for d in ds) for k in ('fill', 'line', 'fade')} for h in hexes}
    part = [shares(d, hexes) for d in ds]
    cols = []
    for h in sorted(hexes, key=lambda h: -max(s.get(h, 0) for s in part)):
        got = [round(s.get(h, 0), 2) for s in part]
        cols.append({'hex': h, 'role': '+'.join(k for k in ('line', 'fill', 'fade') if use[h][k]), 'measured': [min(got), max(got)]})
    rec = {'used': True, 'canvas': sorted({f"{num(d['canvas'][0])} {num(d['canvas'][1])}" for d in ds}),
           'lines': {'widths': widths if len(widths) <= 3 else [[widths[0], widths[-1]]]}}
    if len(caps) == 1:
        rec['lines']['cap'] = caps[0]
    if len(joins) == 1:
        rec['lines']['join'] = joins[0]
    rec['colors'] = cols
    radii = sorted({r for d in ds for r in d['radii']})
    if radii:
        rec['radii'] = radii
    for k, _ in KINDS:
        rec[k] = any(d[k] for d in ds)
    rec['never'] = []
    rec['sample'] = ds[0]['file']
    return rec


def compare(d, rec):
    """(findings, what is not decided) for one drawing."""
    bad, loose = [], set()
    size = f"{num(d['canvas'][0])} {num(d['canvas'][1])}"
    if rec.get('canvas'):
        want = [' '.join(str(c).replace(',', ' ').split()) for c in ([rec['canvas']] if isinstance(rec['canvas'], str) else rec['canvas'])]
        if size not in want:
            bad.append(f'canvas {size}, recorded: {"; ".join(want)}')
    else:
        loose.add('canvas')
    lines = rec.get('lines') or {}
    if 'widths' in lines:
        ok = lines['widths']
        off = sorted({s['w'] for s in d['strokes'] if not within(s['w'], ok)})
        if off:
            n = sum(1 for s in d['strokes'] if s['w'] in off)
            bad.append(f'{n} line{"s" if n > 1 else ""} at {listed(off)}, recorded: {listed(ok)}')
    else:
        loose.add('line weights')
    for key, what in (('cap', 'line ends'), ('join', 'line corners')):
        if lines.get(key):
            off = sorted({s[key] for s in d['strokes']} - {lines[key]})
            if off:
                bad.append(f'{what} {", ".join(off)}, recorded: {lines[key]}')
        elif lines.get('widths'):
            loose.add(what)
    cols = rec.get('colors')
    if cols:
        ok = {norm_hex(c['hex']): c for c in cols}
        new = sorted(set(d['colors']) - set(ok))
        if new:
            bad.append(f'{len(new)} color{"s" if len(new) > 1 else ""} not recorded: ' + ', '.join(new[:8]) + (' …' if len(new) > 8 else ''))
        limits = {h: c['share'] for h, c in ok.items() if c.get('share')}
        if limits:
            part = shares(d, sorted(set(ok) | set(d['colors'])))
            for h, (lo, hi) in sorted(limits.items()):
                got = part.get(h, 0)
                if got < lo - 0.005 or got > hi + 0.005:
                    bad.append(f'color {h} covers {got:.0%} of the picture, recorded: {lo:.0%} to {hi:.0%}')
    else:
        loose.add('colors')
    if rec.get('radii'):
        off = sorted({r for r in d['radii'] if not within(r, rec['radii'])})
        if off:
            bad.append(f'corner radius {listed(off)}, recorded: {listed(rec["radii"])}')
    elif d['radii']:
        loose.add('corner radii')
    for k, what in KINDS:
        if k not in rec:
            loose.add(what + 's')
        elif d[k] and not rec[k]:
            n = len(d[k]) if isinstance(d[k], list) else d[k]
            extra = f' ({", ".join(d[k])})' if isinstance(d[k], list) else ''
            bad.append(f'{n} {what}{"s" if n > 1 else ""}{extra}, recorded: none')
    return bad, loose


def sheet(ds, found, path):
    from playwright.sync_api import sync_playwright
    top = max(d['canvas'][0] for d in ds)
    cells = ''
    for d in ds:
        bad = found[d['file']]
        lines = ''.join(f'<li>{html.escape(x)}</li>' for x in bad)
        cells += (f'<figure><div><img style="width:{d["canvas"][0] / top * 100:.2f}%" src="data:image/png;base64,{base64.b64encode(d["png"]).decode()}"></div>'
                  f'<figcaption><b>{html.escape(os.path.basename(d["file"]))}</b>' + (f'<ul>{lines}</ul>' if bad else '<p>follows the record</p>') + '</figcaption></figure>')
    doc = ('<!doctype html><meta charset="utf-8"><style>body{margin:0;padding:48px;width:1504px;background:#fff;color:#111;font:16px/24px system-ui,sans-serif}'
           'main{display:grid;grid-template-columns:repeat(3,1fr);gap:48px 32px}figure{margin:0}figure div{display:flex;align-items:flex-end}img{display:block;outline:1px solid #ddd}'
           'figcaption{margin-top:12px}p,ul{margin:4px 0 0;padding:0;list-style:none}li{color:#a11}</style><main>' + cells + '</main>')
    with sync_playwright() as p:
        br = p.chromium.launch()
        pg = br.new_page(viewport={'width': 1600, 'height': 200})
        pg.set_content(doc)
        pg.screenshot(path=path, full_page=True)
        br.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('drawings', nargs='+', help='SVG files, or a folder of them')
    ap.add_argument('--brand')
    ap.add_argument('--measure', action='store_true', help='print the record these drawings would give')
    ap.add_argument('--sheet', help='PNG with every drawing at one scale and what differs')
    ap.add_argument('--md')
    a = ap.parse_args()
    files = []
    for x in a.drawings:
        files += sorted(glob.glob(os.path.join(x, '**', '*.svg'), recursive=True)) if os.path.isdir(x) else [x]
    gone = [f for f in files if not os.path.isfile(f)]
    if gone or not files:
        sys.stderr.write('illustration_check: ' + (f'not found: {", ".join(gone)}' if gone else 'no .svg files in ' + ', '.join(a.drawings)) + '\n')
        sys.exit(2)
    if not a.measure and not a.brand:
        sys.stderr.write('illustration_check: give --brand brand.json to compare, or --measure to read a sample\n')
        sys.exit(2)
    rec = None
    if not a.measure:
        rec = json.load(open(a.brand, encoding='utf-8')).get('illustration')
        if not rec:
            sys.stderr.write(f'illustration_check: no "illustration" in {a.brand}. Run --measure on the sample the person picked and record it first.\n')
            sys.exit(2)
        if rec.get('used') is False:
            print(f'{len(files)} drawings, and the brand decided against illustration: ' + ', '.join(os.path.basename(f) for f in files))
            sys.exit(1)
    ds = read(files)
    broken = [d for d in ds if d.get('error') or not d.get('shapes') and not d.get('pictures')]
    ds = [d for d in ds if d not in broken]
    if not ds:
        sys.stderr.write('illustration_check: none of the files draws anything\n')
        sys.exit(2)
    if a.measure:
        print(json.dumps({'illustration': measure(ds)}, indent=1, ensure_ascii=False))
        count = {}
        for s in (s for d in ds for s in d['strokes']):
            count[s['w']] = count.get(s['w'], 0) + 1
        if len(count) > 3:
            top = sorted(count, key=lambda w: (-count[w], w))[:5]
            sys.stderr.write(f'{len(count)} line weights, recorded as one range. Most used: {", ".join(f"{num(w)} ({count[w]} lines)" for w in top)}. '
                             'Ask which of them are meant before the range becomes the rule\n')
        return
    found, loose = {}, set()
    for d in ds:
        found[d['file']], lo = compare(d, rec)
        loose |= lo
    fails = sum(1 for v in found.values() if v) + len(broken)
    out = ['# Illustrations', '', f'{len(ds)} drawings compared with the record in {a.brand}.', '', '## Differences', '']
    for f, v in found.items():
        if v:
            out += [f'- {os.path.basename(f)}'] + [f'  - {x}' for x in v]
    out += [f'- {os.path.basename(d["file"])}: {d.get("error") or "draws nothing"}' for d in broken]
    if not fails:
        out.append('None.')
    if loose:
        out += ['', '## Not decided, so not checked', '', '- ' + ', '.join(sorted(loose))]
    if rec.get('never'):
        out += ['', '## Look for these yourself', ''] + [f'- {x}' for x in rec['never']]
    text = '\n'.join(out) + '\n'
    if a.md:
        open(a.md, 'w', encoding='utf-8').write(text)
    print(text)
    if a.sheet:
        sheet(ds, found, a.sheet)
        print(f'sheet: {a.sheet}')
    print(f'{len(ds) + len(broken)} drawings, {fails} differ from the record')
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
