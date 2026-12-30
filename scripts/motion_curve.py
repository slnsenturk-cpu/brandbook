#!/usr/bin/env python3
"""Motion from the brand's character: propose tokens, show them moving, draw a curve, check the record.

  motion_curve.py propose --words calm precise [--json options/motion.json]
  motion_curve.py board options/motion.json --out options/motion.html [--png options/motion.png] [--brand brand.json]
  motion_curve.py draw "cubic-bezier(.2, 0, 0, 1)" --ms 300 --out curve.svg [--frames 5] [--color "#0B0C0C"]
  motion_curve.py check --brand brand.json

A brand says "calm" or "playful" about itself, and its interface moves the same way as every other
interface. This script turns the word into two things that can be measured:

  overshoot   how far a movement goes past its end before it settles, as a share of the way (0% is still)
  arrival     when 90% of the way is covered, in ms

CHARACTERS below holds a starting set per character. The durations are steps of Material 3's published
scale (50 ms steps to 600 ms) and the curves without overshoot are Material 3's own easing tokens
(material-web, md-sys-motion). Which character fits which word, and the overshoot limits, are this
skill's proposal: show two or three side by side with `board`, let the person pick, and record the pick
in brand.json under motion.character with who picked it and when. Until then nothing here is a rule.

check reads motion.character and motion.tokens from brand.json and fails when an easing token goes
further past its end than the character allows, when a duration is outside the character's range, or
when the character has no owner. Exit 0: passes. Exit 1: failures. Exit 2: nothing recorded to check.
"""
import argparse, html, json, os, re, sys

KEYWORDS = {'linear': (0, 0, 1, 1), 'ease': (.25, .1, .25, 1), 'ease-in': (.42, 0, 1, 1),
            'ease-out': (0, 0, .58, 1), 'ease-in-out': (.42, 0, .58, 1)}

# words -> character. English first, then the same words in Turkish; add the brand's own language when needed.
CHARACTERS = [
    {'id': 'calm', 'title': 'Calm',
     'words': ['calm', 'trustworthy', 'trust', 'premium', 'elegant', 'quiet', 'serious',
               'sakin', 'g\u00fcvenilir', 'g\u00fcven', 'zarif', 'ciddi', 'sade'],
     'feel': 'Starts at once and takes its time to settle. Never goes past its end.',
     'costs': 'Can feel slow in a tool people use all day.',
     'overshoot': 0, 'range': [150, 600],
     'tokens': {'--fast': '150ms', '--base': '400ms', '--slow': '600ms',
                '--enter': 'cubic-bezier(.2, 0, 0, 1)', '--settle': 'cubic-bezier(.2, 0, 0, 1)'}},
    {'id': 'precise', 'title': 'Precise',
     'words': ['precise', 'technical', 'fast', 'efficient', 'sharp', 'expert', 'reliable',
               'net', 'teknik', 'h\u0131zl\u0131', 'keskin', 'uzman', 'verimli'],
     'feel': 'Short and exact. The answer is there before you look for it.',
     'costs': 'Gives a large movement, such as a panel, little time to be followed.',
     'overshoot': 0, 'range': [50, 350],
     'tokens': {'--fast': '100ms', '--base': '200ms', '--slow': '300ms',
                '--enter': 'cubic-bezier(0, 0, 0, 1)', '--settle': 'cubic-bezier(.2, 0, 0, 1)'}},
    {'id': 'lively', 'title': 'Lively',
     'words': ['lively', 'friendly', 'human', 'warm', 'open', 'fresh', 'approachable',
               'canl\u0131', 'samimi', 'insani', 's\u0131cak', 'taze'],
     'feel': 'Goes a hair past its end and comes back. You notice life, not a bounce.',
     'costs': 'The overshoot is not for text and figures: a number that moves past its place reads as a mistake.',
     'overshoot': 5, 'range': [100, 500],
     'tokens': {'--fast': '150ms', '--base': '300ms', '--slow': '450ms',
                '--enter': 'cubic-bezier(.3, 1.3, .6, 1)', '--settle': 'cubic-bezier(.2, 0, 0, 1)'}},
    {'id': 'playful', 'title': 'Playful',
     'words': ['playful', 'fun', 'bold', 'young', 'joyful',
               'oyuncu', 'e\u011flenceli', 'cesur', 'gen\u00e7', 'ne\u015feli'],
     'feel': 'A clear bounce at the end of a movement.',
     'costs': 'Tiring on anything seen many times a day, and wrong next to an error or a payment.',
     'overshoot': 15, 'range': [100, 600],
     'tokens': {'--fast': '150ms', '--base': '350ms', '--slow': '550ms',
                '--enter': 'cubic-bezier(.34, 1.56, .64, 1)', '--settle': 'cubic-bezier(.34, 1.3, .64, 1)'}},
]
BY_ID = {c['id']: c for c in CHARACTERS}


def parse(curve):
    """(x1, y1, x2, y2) for a CSS easing: a keyword or cubic-bezier(). None for anything else."""
    s = str(curve).strip().lower()
    if s in KEYWORDS:
        return tuple(float(v) for v in KEYWORDS[s])
    m = re.fullmatch(r'cubic-bezier\(\s*([-\d.]+)\s*,\s*([-\d.]+)\s*,\s*([-\d.]+)\s*,\s*([-\d.]+)\s*\)', s)
    if not m:
        return None
    p = tuple(float(v) for v in m.groups())
    return p if 0 <= p[0] <= 1 and 0 <= p[2] <= 1 else None


def bezier(p):
    """progress(time) for one curve, time and progress from 0 to 1, as CSS computes it."""
    x1, y1, x2, y2 = p

    def at(t, a, b):
        return 3 * (1 - t) ** 2 * t * a + 3 * (1 - t) * t * t * b + t ** 3

    def f(x):
        if x <= 0 or x >= 1:
            return min(max(x, 0), 1)
        lo, hi = 0.0, 1.0
        for _ in range(48):  # x(t) only grows, so halving always finds it
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if at(mid, x1, x2) < x else (lo, mid)
        return at((lo + hi) / 2, y1, y2)
    return f


def measure(curve, ms):
    """{'overshoot': % past the end, 'arrival': ms to 90% of the way, 'undershoot': % before the start}."""
    p = parse(curve)
    if p is None:
        return None
    f = bezier(p)
    ys = [f(i / 1000) for i in range(1001)]
    return {'overshoot': round((max(ys) - 1) * 100, 1) if max(ys) > 1.0005 else 0.0,
            'undershoot': round(-min(ys) * 100, 1) if min(ys) < -0.0005 else 0.0,
            'arrival': round(next(i for i, y in enumerate(ys) if y >= .9) / 1000 * ms)}


def svg(curve, ms, color='#0B0C0C', line='#D9D9D9', frames=5, size=160, font='system-ui, sans-serif'):
    """The curve as a drawing for the book, and for print the movement as frames at equal times."""
    f = bezier(parse(curve))
    m = measure(curve, ms)
    top = 24 + (max(m['overshoot'], 0) / 100) * size
    base = top + size
    pts = ' '.join(f'{24 + i / 60 * size:.1f},{base - f(i / 60) * size:.1f}' for i in range(61))
    w = 24 + size + (48 + 384 if frames else 24)
    h = base + 48
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:g}" height="{h:g}" viewBox="0 0 {w:g} {h:g}" role="img" '
         f'aria-label="{html.escape(str(curve))}, {ms:g} ms, 90% of the way at {m["arrival"]} ms, {m["overshoot"]:g}% past the end">',
         f'<path d="M24 {base:g}H{24 + size}M24 {top:g}H{24 + size}" stroke="{line}" fill="none"/>',
         f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2"/>',
         f'<g font-family="{html.escape(font, quote=True)}" font-size="14" fill="{color}">'
         f'<text x="24" y="{base + 20:g}">0</text><text x="{24 + size}" y="{base + 20:g}" text-anchor="end">{ms:g} ms</text>']
    if frames:
        x0, travel, step = 24 + size + 48, 280, size / frames
        for i in range(frames):
            t = i / (frames - 1) if frames > 1 else 1
            y = top + i * step
            o.append(f'<path d="M{x0} {y + step - 8:g}H{x0 + travel + 24}" stroke="{line}"/>'
                     f'<rect x="{x0 + f(t) * travel:.1f}" y="{y:g}" width="24" height="{max(step - 12, 8):g}" fill="{color}"/>'
                     f'<text x="{x0 + travel + 36}" y="{y + step / 2 + 2:g}">{t * ms:.0f} ms</text>')
    return ''.join(o) + '</g></svg>'


def propose(words):
    """Characters for the brand's words, the best match first, and the words nothing matched."""
    words = [w.replace('\u0130', 'i').lower().strip(' ,.') for w in words]
    score = {c['id']: [w for w in words if w in c['words']] for c in CHARACTERS}
    unknown = [w for w in words if not any(w in v for v in score.values())]
    ranked = sorted((c for c in CHARACTERS if score[c['id']]), key=lambda c: -len(score[c['id']]))
    for c in CHARACTERS:  # always at least two, so the person has something to compare
        if len(ranked) >= 2:
            break
        if c not in ranked:
            ranked.append(c)
    out = []
    for i, c in enumerate(ranked[:3]):
        t = c['tokens']
        o = {k: c[k] for k in ('id', 'title', 'feel', 'costs', 'overshoot', 'range', 'tokens')}
        o['matched'] = score[c['id']]
        o['measured'] = {n: measure(v, float(t['--base'][:-2])) for n, v in t.items() if parse(v)}
        o['recommended'] = i == 0 and bool(score[c['id']])
        out.append(o)
    return out, unknown


BOARD_CSS = """
*{box-sizing:border-box}body{margin:0;padding:48px;background:var(--ground);color:var(--ink);font:16px/1.5 var(--font)}
h1{font-size:32px;line-height:1.2;margin:0 0 8px}p{margin:0}.lead{max-width:70ch;color:var(--muted);margin-bottom:32px}
.opts{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:24px}
.opt{border:1px solid var(--line);padding:24px;display:flex;flex-direction:column;gap:16px}.opt.rec{border-color:var(--ink)}
.opt h2{font-size:24px;line-height:1.2;margin:0}.tag{font-size:14px;color:var(--muted)}
.stage{border:1px solid var(--line);padding:16px;height:232px;position:relative;overflow:hidden}
.row{height:48px;border-bottom:1px solid var(--line);display:flex;align-items:center;padding:0 8px;position:relative}
.dot{width:24px;height:24px;background:var(--primary);transition:transform var(--base) var(--enter)}
.panel{position:absolute;left:16px;right:16px;bottom:16px;height:88px;background:var(--primary);color:var(--on);display:flex;align-items:center;
padding:0 16px;opacity:0;transform:translateY(32px);transition:transform var(--slow) var(--enter),opacity var(--fast) linear}
.on .panel{opacity:1;transform:none}.on .dot{transform:translateX(calc(var(--w) - 24px))}
button{font:inherit;padding:8px 16px;min-height:44px;border:1px solid var(--ink);background:none;color:inherit;cursor:pointer;align-self:start}
dl{display:grid;grid-template-columns:auto 1fr;gap:4px 16px;margin:0;font-size:14px}dt{color:var(--muted)}dd{margin:0}
svg{max-width:100%;height:auto}
@media (prefers-reduced-motion:reduce){.dot{transition:none}.panel{transition:opacity var(--fast) linear;transform:none}}
"""
BOARD_JS = """
document.querySelectorAll('.opt').forEach(o=>{const s=o.querySelector('.stage'),b=o.querySelector('button');
s.style.setProperty('--w',(s.clientWidth-48)+'px');
const play=()=>{s.classList.remove('on');void s.offsetWidth;setTimeout(()=>s.classList.add('on'),350)};b.onclick=play;play()});
document.querySelector('#all').onclick=()=>document.querySelectorAll('.opt button').forEach(b=>b.click());
"""


def board(options, brand=None, words=None, labels=None):
    b = brand or {}
    t_ = lambda x: (labels or {}).get(x, x)  # the board speaks the language of the person who picks
    pal = {str(c.get('role', '')).lower(): c.get('hex') for c in (b.get('color') or {}).get('palette', []) if isinstance(c, dict)}
    pick = lambda *r: next((pal[k] for k in pal for q in r if q in k and pal[k]), None)
    vivid = max((h for h in pal.values() if re.fullmatch(r'#[0-9A-Fa-f]{6}', h or '')), default=None,
                key=lambda h: max(int(h[i:i + 2], 16) for i in (1, 3, 5)) - min(int(h[i:i + 2], 16) for i in (1, 3, 5)))
    var = {'ground': pick('ground', 'background') or '#FFFFFF', 'ink': pick('text', 'ink') or '#111111',
           'primary': pick('brand', 'primary', 'accent') or vivid or '#111111', 'on': '#FFFFFF', 'muted': '#595959', 'line': '#D9D9D9',
           'font': 'system-ui, -apple-system, "Segoe UI", sans-serif'}
    e = html.escape
    cards = []
    for i, o in enumerate(options):
        t = o['tokens']
        ms = float(t['--base'][:-2])
        m = measure(t['--enter'], ms)
        why = f'{t_("Fits your words")}: {", ".join(o["matched"])}. ' if o.get('matched') else t_('Here to compare with.') + ' '
        cards.append(
            f'<section class="opt{" rec" if o.get("recommended") else ""}" style="{e(";".join(f"{k}:{v}" for k, v in t.items()), quote=True)}">'
            f'<div><p class="tag">{e(t_("Option"))} {chr(65 + i)}{" · " + e(t_("fits best")) if o.get("recommended") else ""}</p><h2>{e(t_(o["title"]))}</h2></div>'
            f'<div class="stage"><div class="row"><span class="dot"></span></div><div class="panel">{e(t_("A panel opens"))}</div></div>'
            f'<button type="button">{e(t_("Play again"))}</button><p>{e(t_(o["feel"]))}</p>'
            f'<p class="tag">{e(why)}{e(t_(o["costs"]))}</p>'
            f'{svg(t["--enter"], ms, color=var["ink"], line=var["line"])}'
            f'<dl><dt>{e(t_("Small change"))}</dt><dd>{e(t["--fast"])}</dd><dt>{e(t_("Most movement (the dot)"))}</dt><dd>{e(t["--base"])}</dd><dt>{e(t_("A large area (the panel)"))}</dt><dd>{e(t["--slow"])}</dd>'
            f'<dt>{e(t_("90% of the way"))}</dt><dd>{m["arrival"]} ms</dd><dt>{e(t_("Past the end"))}</dt><dd>{m["overshoot"]:g}%</dd></dl></section>')
    root = ':root{' + ';'.join(f'--{k}:{v}' for k, v in var.items()) + '}'
    lead = (f'{t_("Your words")}: {", ".join(words)}. ' if words else '') + t_('The same dot and the same panel, moved by each character. Pick one, or say what to change.')
    return (f'<!DOCTYPE html><html lang="{e(t_("en"))}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
            f'<title>{e(b.get("brand", {}).get("name", "") if isinstance(b.get("brand"), dict) else "")} {e(t_("How the brand moves"))}</title><style>{root}{BOARD_CSS}</style></head><body>'
            f'<h1>{e(t_("How the brand moves"))}</h1><p class="lead">{e(lead)}</p><p style="margin-bottom:24px"><button type="button" id="all">{e(t_("Play all together"))}</button></p>'
            f'<div class="opts">{"".join(cards)}</div><script>{BOARD_JS}</script></body></html>')


def tokens_of(motion):
    """{name: value} from motion.tokens, written as a map or as a list of {name, value}."""
    t = (motion or {}).get('tokens') or {}
    if isinstance(t, dict):
        return {k: str(v) for k, v in t.items()}
    return {x['name']: str(x.get('value')) for x in t if isinstance(x, dict) and x.get('name')}


def ms_of(v):
    m = re.fullmatch(r'([\d.]+)(ms|s)', str(v).strip())
    return float(m.group(1)) * (1 if m.group(2) == 'ms' else 1000) if m else None


def check(b):
    """(failures, notes, tokens read)."""
    mo = b.get('motion') or {}
    ch, toks = mo.get('character') or {}, tokens_of(mo)
    fails, notes = [], []
    if not ch:
        return fails, notes, 0
    known = BY_ID.get(ch.get('id'), {})
    limit = ch.get('overshootMax', known.get('overshoot'))
    lo, hi = ch.get('range') or known.get('range') or (0, 1000)
    if not ch.get('by') or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', str(ch.get('date') or '')):
        fails.append('motion.character: picked, but by whom and when is not recorded')
    if limit is None:
        fails.append('motion.character: needs overshootMax, or an id this script knows (' + ', '.join(BY_ID) + ')')
        limit = 1000
    read = 0
    for name, v in toks.items():
        d = ms_of(v)
        if d is not None:
            read += 1
            if name.lstrip('-') in ('live', 'loop') or name in (ch.get('exempt') or []):
                notes.append(f'{name}: {v}, not compared (a repeating motion or an exception on record)')
            elif not lo <= d <= hi:
                fails.append(f'{name}: {v} is outside the {ch.get("id", "chosen")} range of {lo:g} to {hi:g} ms')
        elif parse(v):
            read += 1
            m = measure(v, 1000)
            if m['overshoot'] > limit + .05:
                fails.append(f'{name}: {v} goes {m["overshoot"]:g}% past its end, the {ch.get("id", "chosen")} character allows {limit:g}%')
            else:
                notes.append(f'{name}: {m["overshoot"]:g}% past its end, 90% of the way after {m["arrival"] / 10:g}% of its time')
        else:
            notes.append(f'{name}: {v}, not a duration or a cubic-bezier curve, not compared')
    return fails, notes, read


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('propose')
    p.add_argument('--words', nargs='+', required=True)
    p.add_argument('--json')
    p = sub.add_parser('board')
    p.add_argument('options')
    p.add_argument('--out', required=True)
    p.add_argument('--png')
    p.add_argument('--brand')
    p = sub.add_parser('draw')
    p.add_argument('curve')
    p.add_argument('--ms', type=float, default=300)
    p.add_argument('--out', required=True)
    p.add_argument('--frames', type=int, default=5)
    p.add_argument('--color', default='#0B0C0C')
    p = sub.add_parser('check')
    p.add_argument('--brand', required=True)
    a = ap.parse_args()

    if a.cmd == 'propose':
        opts, unknown = propose(a.words)
        for i, o in enumerate(opts):
            m = o['measured']['--enter']
            print(f'{chr(65 + i)}  {o["title"]}{"  (fits best)" if o["recommended"] else ""}: {o["feel"]}')
            print('   ' + '  '.join(f'{k} {v}' for k, v in o['tokens'].items()))
            print(f'   90% of the way at {m["arrival"]} ms, {m["overshoot"]:g}% past the end. {o["costs"]}')
        if unknown:
            print(f'no character is listed for: {", ".join(unknown)}. Decide with the person which one is closest.')
        print('These are proposals, not rules: show them moving (board) and record the pick with its owner.')
        if a.json:
            os.makedirs(os.path.dirname(os.path.abspath(a.json)), exist_ok=True)
            json.dump({'words': a.words, 'options': opts}, open(a.json, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    elif a.cmd == 'board':
        d = json.load(open(a.options, encoding='utf-8'))
        b = json.load(open(a.brand, encoding='utf-8')) if a.brand else None
        open(a.out, 'w', encoding='utf-8').write(board(d['options'], b, d.get('words'), d.get('labels')))
        print('wrote', a.out)
        if a.png:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as pw:
                br = pw.chromium.launch()
                pg = br.new_page(viewport={'width': 1280, 'height': 900})
                pg.goto('file://' + os.path.abspath(a.out))
                pg.wait_for_timeout(1600)
                pg.screenshot(path=a.png, full_page=True)
                br.close()
            print('wrote', a.png)
    elif a.cmd == 'draw':
        if parse(a.curve) is None:
            sys.exit(f'{a.curve}: not a CSS easing keyword or a cubic-bezier() with x from 0 to 1')
        open(a.out, 'w', encoding='utf-8').write(svg(a.curve, a.ms, color=a.color, frames=a.frames))
        m = measure(a.curve, a.ms)
        print(f'wrote {a.out}: 90% of the way at {m["arrival"]} ms, {m["overshoot"]:g}% past the end')
    else:
        fails, notes, read = check(json.load(open(a.brand, encoding='utf-8')))
        for n in notes:
            print('  ' + n)
        for f in fails:
            print('FAIL  ' + f)
        if not read and not fails:
            print('NOT CHECKED: brand.json has no motion.character with motion.tokens beside it')
            sys.exit(2)
        print(f'{read} motion tokens read, {len(fails)} failures')
        sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
