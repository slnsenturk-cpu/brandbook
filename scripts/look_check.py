#!/usr/bin/env python3
"""Find the looks nobody decided: the ones a page gets when it is generated and nobody chose.

  look_check.py <guidelines.html | board.html | templates/ | https://...> [more] [--brand brand.json]
                [--pages "[data-page]"] [--md check/look.md]

Pages made by a tool lean on the same few devices whatever the brand is: small labels in spaced capitals, a
monospace face for captions, words strung together with middle dots, the same card with the same soft shadow around
everything. Each of them is right for some brand. None is right because it was there first. This script names each one
it finds, how often and where, so that somebody decides.

A look counts as decided, and is not reported, when the record says so:
  - a color in color.palette or color.modes, a face in type.faces
  - an entry in brand.json looks: {"id": "caps", "why": "...", "by": "...", "date": "..."}
--brand gives that record. Without it every look is listed.

  caps        labels in spaced capitals
  mono        a monospace face on text that is not code
  dots        words joined with middle dots
  off-black   a black that is almost black and in no palette
  one-card    the same corner and the same soft shadow on every box
  gradient    a gradient from blue to violet, or text filled with a gradient
  lines       thin full-width lines above and below everything
  numbers     01, 02, 03 on parts that have no order
  arrows      an arrow at the end of every link or button
  one-word    a word or a part of a headline in another color, face or slant
  paper-clay  a cream ground with a serif headline and a clay accent
  black-acid  a black ground with one very bright green, yellow or orange
  stock-face  a face that comes with every tool (Inter, Roboto, Arial, the system's own)

The list is this skill's own reading of what is common today, not a standard, and it will age. It says nothing about
beauty: a page can pass and be dull. What it cannot see is whether the idea is the brand's own; ask that of every
direction before it is shown (references/build/imagery.md, "Would another company get the same answer?").
Exit 0: nothing undecided. Exit 1: something to decide. Exit 2: no page was read.
"""
import argparse, colorsys, glob, json, os, re, sys
from collections import Counter, defaultdict

LOOKS = {
    'caps': ('labels in spaced capitals', 'Write labels as words, in the label style the brand picked'),
    'mono': ('a monospace face on text that is not code', 'Set labels in the brand\'s own face; a second face needs a job only it can do'),
    'dots': ('words joined with middle dots', 'Say how the parts belong together, or give each its own line'),
    'off-black': ('a black that is almost black and in no palette', 'Use the brand\'s darkest color, or black'),
    'one-card': ('the same corner and the same soft shadow on every box', 'Frame only what is compared side by side; the rest stands on the ground'),
    'gradient': ('a blue to violet gradient, or text filled with a gradient', 'Use a color of the palette'),
    'lines': ('thin full-width lines above and below everything', 'Let space separate; keep a line where it divides two things that would be mistaken for one'),
    'numbers': ('numbers on parts that have no order', 'Number steps and rankings only'),
    'arrows': ('an arrow at the end of every link or button', 'Let the words say where it goes'),
    'one-word': ('part of a headline in another color, face or slant', 'Let the sentence carry the weight'),
    'paper-clay': ('a cream ground with a serif headline and a clay accent', 'Start from the brand\'s own colors and letters'),
    'black-acid': ('a black ground with one very bright accent', 'Start from the brand\'s own colors'),
    'stock-face': ('a face that comes with every tool', 'Pick a face on the typography board'),
}
STOCK = {'inter', 'roboto', 'arial', 'helvetica', 'helvetica neue', 'system-ui', '-apple-system', 'blinkmacsystemfont', 'segoe ui', 'open sans', 'sans-serif', 'serif', 'ui-sans-serif'}

JS = r"""
sel => {
  let ps = sel ? [...document.querySelectorAll(sel)] : [];
  if (!ps.length) ps = [document.body];
  const off = el => el.closest('[data-off-system], [data-wrong], .tile.wrong, .wrong .tile, [data-photo], [data-other-brand], pre, code, kbd, samp');
  const nm = el => el.tagName.toLowerCase() + (typeof el.className === 'string' && el.className.trim() ? '.' + el.className.trim().split(/\s+/)[0] : '');
  const own = el => [...el.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join(' ').replace(/\s+/g, ' ').trim();
  return ps.map((p, i) => {
    const R = p.getBoundingClientRect();
    const o = {id: p.getAttribute('data-page') || p.id || String(i + 1), texts: [], boxes: [], lines: [], heads: [], grounds: [], accents: []};
    [p, ...p.querySelectorAll('*')].forEach(el => {
      const cs = getComputedStyle(el), r = el.getBoundingClientRect();
      if (cs.display === 'none' || cs.visibility === 'hidden' || !r.width || !r.height || off(el)) return;
      const t = own(el), px = parseFloat(cs.fontSize);
      if (t && !(el instanceof SVGElement && el.closest('[data-logo]'))) {
        o.texts.push({el: nm(el), t: t.slice(0, 80), px, color: el instanceof SVGElement ? cs.fill : cs.color, fam: cs.fontFamily.split(',')[0].replace(/["']/g, '').trim(),
          caps: cs.textTransform === 'uppercase', sp: parseFloat(cs.letterSpacing) / px || 0, link: !!el.closest('a, button, [role=button]'), clip: /text/.test(cs.webkitBackgroundClip || cs.backgroundClip) && /gradient/.test(cs.backgroundImage)});
      }
      if (/^H[12]$/.test(el.tagName)) {
        const kids = [...el.querySelectorAll('em, i, b, strong, span, mark')].filter(k => { const c = getComputedStyle(k); return k.textContent.trim() && (c.color !== cs.color || c.fontStyle !== cs.fontStyle || c.fontFamily !== cs.fontFamily || c.backgroundImage !== 'none'); });
        const a = el.textContent.trim().length, b = kids.reduce((x, k) => x + k.textContent.trim().length, 0);
        o.heads.push({t: el.textContent.replace(/\s+/g, ' ').trim().slice(0, 80), serif: /serif/.test(cs.fontFamily) && !/sans/.test(cs.fontFamily), odd: kids.length && b < a / 2 ? kids[0].textContent.trim().slice(0, 40) : ''});
      }
      const big = r.width >= R.width * .8;
      if (cs.backgroundColor !== 'rgba(0, 0, 0, 0)') (r.width * r.height > R.width * R.height * .4 ? o.grounds : o.accents).push(cs.backgroundColor);
      if (/gradient/.test(cs.backgroundImage)) o.boxes.push({el: nm(el), grad: cs.backgroundImage.slice(0, 300)});
      const rad = parseFloat(cs.borderTopLeftRadius), framed = cs.boxShadow !== 'none' || parseFloat(cs.borderTopWidth) > 0 && parseFloat(cs.borderLeftWidth) > 0;
      if (framed && r.width > 80 && r.height > 60 && el !== p) o.boxes.push({el: nm(el), rad, sh: cs.boxShadow});
      if (big && el.tagName !== 'TR' && el.tagName !== 'TD' && el.tagName !== 'TH' && el.tagName !== 'TABLE') {
        const side = k => parseFloat(cs['border' + k + 'Width']) > 0 && parseFloat(cs['border' + k + 'Width']) <= 1.5 && !/, 0\)$/.test(cs['border' + k + 'Color']);
        if ((side('Top') || side('Bottom')) && !side('Left') && !side('Right')) o.lines.push(nm(el));
        if (el.tagName === 'HR' || r.height <= 1.5 && cs.backgroundColor !== 'rgba(0, 0, 0, 0)') o.lines.push(nm(el));
      }
    });
    return o;
  });
}
"""


def rgb(v):
    m = re.match(r'rgba?\(([\d.]+), ([\d.]+), ([\d.]+)(?:, ([\d.]+))?\)', v or '')
    return tuple(round(float(x)) for x in m.groups()[:3]) if m and float(m.group(4) or 1) > .5 else None


def hexs(c):
    return '#' + ''.join(f'{x:02X}' for x in c)


def hsl(c):
    h, l, s = colorsys.rgb_to_hls(*(x / 255 for x in c))
    return h * 360, s, l


def find(pages, decided_colors, decided_faces):
    """{look id: [(page, example)]}"""
    hit = defaultdict(list)
    for p in pages:
        i = p['id']
        labels = [t for t in p['texts'] if t['px'] <= 18 and len(re.sub(r'[^\w]', '', t['t'])) >= 4]
        for t in labels:
            letters = re.sub(r'[\W\d_]+', '', t['t'])
            if t['sp'] >= .04 and (t['caps'] or len(letters) >= 4 and letters.isupper()):
                hit['caps'].append((i, t['t']))
        for t in p['texts']:
            if re.search(r'mono|courier|consolas|menlo', t['fam'], re.I) and t['fam'].lower() not in decided_faces:
                hit['mono'].append((i, f'{t["t"]} ({t["fam"]})'))
            if re.search(r'\w \u00b7 \w', t['t']):
                hit['dots'].append((i, t['t']))
            if t['link'] and re.search(r'[\u2192\u2197\u203a]$', t['t']):
                hit['arrows'].append((i, t['t']))
            if t['clip']:
                hit['gradient'].append((i, t['t']))
            if t['fam'].lower() in STOCK and t['fam'].lower() not in decided_faces:
                hit['stock-face'].append((i, t['fam']))
        darks = {rgb(v) for v in p['grounds'] + p['accents'] + [t['color'] for t in p['texts']]}
        for c in darks - {None}:
            if 0 < max(c) <= 0x1C and max(c) - min(c) <= 6 and hexs(c) not in decided_colors:
                hit['off-black'].append((i, hexs(c)))
        soft = [b for b in p['boxes'] if b.get('rad', 0) >= 6 and re.search(r'rgba\(\d+, \d+, \d+, 0?\.[01]\d*\)', b.get('sh', ''))]
        if len(soft) >= 3 and len({(b['rad'], b['sh']) for b in soft}) == 1:
            hit['one-card'].append((i, f'{len(soft)} x {soft[0]["el"]}, corner {soft[0]["rad"]:g} px'))
        for b in p['boxes']:
            cs = [rgb(x) for x in re.findall(r'rgba?\([^)]*\)', b.get('grad', ''))]
            hs = [hsl(c) for c in cs if c and hsl(c)[1] > .3 and .12 < hsl(c)[2] < .9]
            if len(hs) >= 2 and all(205 <= h[0] <= 320 for h in hs) and max(h[0] for h in hs) >= 250 and max(h[0] for h in hs) - min(h[0] for h in hs) >= 15 and not all(hexs(c) in decided_colors for c in cs if c):
                hit['gradient'].append((i, b['el']))
        if len(p['lines']) >= 3:
            hit['lines'].append((i, f'{len(p["lines"])} lines: {", ".join(dict.fromkeys(p["lines"]))}'))
        nums = [t['t'] for t in p['texts'] if re.fullmatch(r'0\d', t['t'])]
        if 3 <= len(nums) < 8:  # eight and more is a list of contents
            hit['numbers'].append((i, ', '.join(nums[:4])))
        hit['one-word'] += [(i, f'"{h["odd"]}" in "{h["t"]}"') for h in p['heads'] if h['odd']]
        g = next((rgb(v) for v in p['grounds'] if rgb(v)), None)
        acc = [rgb(v) for v in p['accents'] + [t['color'] for t in p['texts']]]
        acc = [hsl(c) for c in acc if c and hexs(c) not in decided_colors and max(c) - min(c) > 60]
        if g and hexs(g) not in decided_colors:
            h, s, l = hsl(g)
            if l > .88 and max(g) - min(g) >= 6 and 25 <= h <= 65 and any(x['serif'] for x in p['heads']) and any(8 <= a[0] <= 28 for a in acc):
                hit['paper-clay'].append((i, hexs(g)))
            if l < .08 and acc and all(a[1] > .75 and (60 <= a[0] <= 160 or 5 <= a[0] <= 25) for a in acc):
                hit['black-acid'].append((i, hexs(g)))
    for k, least in (('dots', 3), ('arrows', 3), ('caps', 2)):  # once is a detail, more is a habit
        if 0 < len(hit.get(k, [])) < least:
            del hit[k]
    return {k: v for k, v in hit.items() if v}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('targets', nargs='+')
    ap.add_argument('--brand')
    ap.add_argument('--pages', default='[data-page]')
    ap.add_argument('--md')
    a = ap.parse_args()
    b = json.load(open(a.brand, encoding='utf-8')) if a.brand else {}
    col = b.get('color') or {}
    colors = {h.upper() for h in re.findall(r'#[0-9A-Fa-f]{6}', json.dumps([col.get(k) for k in ('palette', 'modes', 'tints', 'chart', 'guideOnly')]))}
    faces = {f['name'].lower() for f in (b.get('type') or {}).get('faces') or [] if f.get('name')}
    said = {x['id']: x for x in b.get('looks') or [] if x.get('id')}
    files = [f for t in a.targets for f in (sorted(glob.glob(os.path.join(t, '**', '*.html'), recursive=True)) if os.path.isdir(t) else [t])]
    from playwright.sync_api import sync_playwright
    pages = []
    with sync_playwright() as p:
        br = p.chromium.launch()
        for f in files:
            pg = br.new_page(viewport={'width': 1440, 'height': 900}, reduced_motion='reduce')
            pg.goto(f if re.match(r'https?://', f) else 'file://' + os.path.abspath(f), wait_until='load', timeout=180000)
            pg.wait_for_timeout(600)
            got = pg.evaluate(JS, a.pages)
            for x in got:
                x['id'] = (os.path.basename(f) + ' ' if len(files) > 1 else '') + x['id']
            pages += [x for x in got if x['texts']]
            pg.close()
        br.close()
    if not pages:
        print('NOT READ: no page with text in ' + ', '.join(a.targets))
        sys.exit(2)
    hit = find(pages, colors, faces)
    o, open_ = [], 0
    for k, (what, take) in LOOKS.items():
        if k not in hit:
            continue
        on = list(dict.fromkeys(i for i, _ in hit[k]))
        ex = [e for e, _ in Counter(e for _, e in hit[k]).most_common(3)]
        where = f'{len(hit[k])} times on {len(on)} of {len(pages)} pages ({", ".join(on[:6])}{", ..." if len(on) > 6 else ""})'
        if k in said and said[k].get('why'):
            o.append(f'decided   {k}: {what}, {where}. {said[k]["why"]}')
            continue
        open_ += 1
        o.append(f'DECIDE    {k}: {what}, {where}. For example: {"; ".join(ex)}\n          {take}, or record why it is this brand\'s own (brand.json looks)')
    o.append(f'{len(pages)} pages read, {open_} looks nobody decided' + ('' if a.brand else '. No brand.json given, so every look is listed'))
    print('\n'.join(o))
    if a.md:
        os.makedirs(os.path.dirname(os.path.abspath(a.md)), exist_ok=True)
        open(a.md, 'w', encoding='utf-8').write('# Looks nobody decided\n\n' + '\n'.join('- ' + re.sub(r'\s*\n\s*', ' ', x) for x in o) + '\n')
    sys.exit(1 if open_ else 0)


if __name__ == '__main__':
    main()
