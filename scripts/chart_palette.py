#!/usr/bin/env python3
"""Derive and validate a categorical chart palette from the brand tokens.

  chart_palette.py derive --ground "#F4EFE6" --accent Clay=#D9733B --rest Stone=#5E6B66 --from Pine=#1F3D36
                          [--slots 4] [--steps 100 80 60 45 30] [--md check/chart-palette.md] [--json]
  chart_palette.py check  --ground "#F4EFE6" Clay=#D9733B Pine=#1F3D36 "Pine 45%=#97A39C"
                          [--tokens Clay=#D9733B Pine=#1F3D36] [--pairs all|adjacent] [--ordinal]
  chart_palette.py check  --brand brand.json --mode light       reads color.chart.light (ground, slots)

derive  Slot 1 is the accent: the series the message is about. Slot 2 (--rest) is the quiet series for
        everything else, a neutral or a tint (name=#hex@45 is that color at 45% on the ground). The other
        slots are picked from the
        --from colors and their tints (each color mixed with the ground at --steps percent), never a new
        hue: at each step the candidate that stays farthest from every slot already picked, under normal,
        protan, deutan and tritan vision, wins. Candidates below 3:1 on the ground are used only when no
        other candidate is left, and are flagged.
check   Runs the checks on a palette in slot order:
        contrast   every slot against the ground: 3:1 passes; 2:1 to 3:1 warns (label every value of
                   that series); below 2:1 fails
        vision     every pair (--pairs all, the default) or neighboring slots (--pairs adjacent): OKLab
                   difference x100 under normal, protan, deutan and tritan vision (Machado 2009, full
                   severity). 8 and above passes; 5 to 8 warns (direct labels required, never side by
                   side without them); below 5 fails (the two never appear in one chart)
        tokens     with --tokens: every slot is a token or a tint of one on this ground (within 2 per
                   channel at a whole 5% step); anything else is a color outside the system
        ordinal    with --ordinal: one hue, lightness monotone, neighboring steps at least 0.06 apart in
                   OKLab L, every step at least 2:1 on the ground
Exit 1 when any check fails.
"""
import argparse, itertools, json, math, sys

MACHADO = {
    'protan': ((0.152286, 1.052583, -0.204868), (0.114503, 0.786281, 0.099216), (-0.003882, -0.048116, 1.051998)),
    'deutan': ((0.367322, 0.860646, -0.227968), (0.280085, 0.672501, 0.047413), (-0.011820, 0.042940, 0.968881)),
    'tritan': ((1.255528, -0.076749, -0.178779), (-0.078411, 0.930809, 0.147602), (0.004733, 0.691367, 0.303900)),
}
VISIONS = ('normal', 'protan', 'deutan', 'tritan')
PASS_DE, FAIL_DE = 8.0, 5.0


def parse(h):
    h = h.strip().lstrip('#')
    if len(h) == 3:
        h = ''.join(c * 2 for c in h)
    if len(h) != 6:
        raise SystemExit(f'not a hex color: #{h}')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def hexs(rgb):
    return '#' + ''.join(f'{round(c):02X}' for c in rgb)


def mix(fg, bg, pct):
    a = pct / 100
    return hexs(tuple(f * a + b * (1 - a) for f, b in zip(parse(fg), parse(bg))))


def lin(c):
    c /= 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def lum(h):
    r, g, b = (lin(c) for c in parse(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def wcag(a, b):
    x, y = sorted((lum(a), lum(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


def oklab(rgb_lin):
    r, g, b = rgb_lin
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    return (0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
            1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
            0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s)


def seen(h, vision):
    v = [lin(c) for c in parse(h)]
    if vision != 'normal':
        M = MACHADO[vision]
        v = [min(1.0, max(0.0, sum(M[i][j] * v[j] for j in range(3)))) for i in range(3)]
    return oklab(v)


def de(a, b, vision):
    p, q = seen(a, vision), seen(b, vision)
    return 100 * sum((x - y) ** 2 for x, y in zip(p, q)) ** 0.5


def worst_de(a, b):
    return min((de(a, b, v), v) for v in VISIONS)


def status(ok, warn=False):
    return 'PASS' if ok else ('WARN' if warn else 'FAIL')


def check(slots, ground, pairs='all', tokens=None, ordinal=False):
    """slots: list of (name, hex). Returns (rows, failed)."""
    rows = []
    for name, h in slots:
        r = wcag(h, ground)
        s = status(r >= 3, r >= 2)
        rows.append(('contrast', s, f'{name} {h}: {r:.2f}:1 on {ground}'
                     + ('; label every value of this series' if s == 'WARN' else '')))
    idx = list(itertools.combinations(range(len(slots)), 2)) if pairs == 'all' else [(i, i + 1) for i in range(len(slots) - 1)]
    for i, j in idx:
        (n1, h1), (n2, h2) = slots[i], slots[j]
        d, v = worst_de(h1, h2)
        s = status(d >= PASS_DE, d >= FAIL_DE)
        note = {'WARN': '; direct labels required', 'FAIL': '; never in one chart'}.get(s, '')
        rows.append(('vision', s, f'{n1} / {n2}: worst {d:.1f} ({v}){note}'))
    if tokens:
        for name, h in slots:
            hit = None
            for tn, th in tokens.items():
                for pct in range(100, 0, -5):
                    if max(abs(x - y) for x, y in zip(parse(mix(th, ground, pct)), parse(h))) <= 2:
                        hit = f'{tn} {pct}%' if pct < 100 else tn
                        break
                if hit:
                    break
            rows.append(('tokens', status(bool(hit)), f'{name} {h}: ' + (f'= {hit}' if hit else 'not a token or a tint of one')))
    if ordinal:
        labs = [seen(h, 'normal') for _, h in slots]
        L = [x[0] for x in labs]
        mono = all(a > b for a, b in zip(L, L[1:])) or all(a < b for a, b in zip(L, L[1:]))
        rows.append(('ordinal', status(mono), 'OKLab lightness by slot ' + ', '.join(f'{x:.2f}' for x in L)))
        gaps = [abs(a - b) for a, b in zip(L, L[1:])]
        rows.append(('ordinal', status(min(gaps) >= 0.06), f'smallest step {min(gaps):.3f} (floor 0.06)'))
        hues = [math.degrees(math.atan2(b, a)) % 360 for _, a, b in labs if (a * a + b * b) ** 0.5 > 0.02]
        spread = 0 if len(hues) < 2 else max(min(abs(x - y), 360 - abs(x - y)) for x, y in itertools.combinations(hues, 2))
        rows.append(('ordinal', status(spread <= 12), f'hue spread {spread:.0f} degrees (one hue: 12 at most)'))
    return rows, any(r[1] == 'FAIL' for r in rows)


def tint(spec, ground):
    """name=#hex or name=#hex@pct -> (label, hex, source name, pct)"""
    name, rest = spec.rsplit('=', 1)
    h, _, pct = rest.partition('@')
    pct = int(pct or 100)
    return (name if pct == 100 else f'{name} {pct}%', mix(hexs(parse(h)), ground, pct), name, pct)


def derive(ground, accent, rest, sources, n, steps):
    chosen = [accent] + ([rest] if rest else [])
    cands = []
    for name, h in sources:
        for pct in steps:
            t = mix(h, ground, pct)
            cands.append((name if pct == 100 else f'{name} {pct}%', t, name, pct))
    def keep(c, picked):  # a second tint of one color stays at least 25 points from the first
        return c[1] != picked[1] and (c[2] != picked[2] or abs(c[3] - picked[3]) >= 25)
    for p in chosen:
        cands = [c for c in cands if keep(c, p)]
    while len(chosen) < n and cands:
        def score(c):
            sep = min(worst_de(c[1], x[1])[0] for x in chosen)
            return (wcag(c[1], ground) >= 3, sep)
        best = max(cands, key=score)
        chosen.append(best)
        cands = [c for c in cands if keep(c, best)]
    return chosen


def kv(items):
    out = []
    for it in items:
        if '=' not in it:
            raise SystemExit(f'expected name=#hex, got {it}')
        k, v = it.rsplit('=', 1)
        out.append((k, hexs(parse(v))))
    return out


def report(title, rows, slots, ground, failed):
    lines = [f'## {title}', '', f'Ground {ground}. Slots in order: ' + ', '.join(f'{i + 1} {n} {h}' for i, (n, h) in enumerate(slots)), '', '| Check | Result | Detail |', '|---|---|---|']
    lines += [f'| {k} | {s} | {d} |' for k, s, d in rows]
    lines += ['', 'Result: ' + ('FAILED, fix the marked checks' if failed else 'all checks pass or warn; every WARN needs direct labels'), '']
    return '\n'.join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('cmd', choices=['derive', 'check'])
    ap.add_argument('colors', nargs='*', metavar='name=#hex')
    ap.add_argument('--ground')
    ap.add_argument('--accent', metavar='name=#hex')
    ap.add_argument('--rest', metavar='name=#hex[@pct]', help='slot 2, the quiet series for everything else (default: the first --from color)')
    ap.add_argument('--from', dest='sources', nargs='+', metavar='name=#hex', default=[])
    ap.add_argument('--slots', type=int, default=4)
    ap.add_argument('--steps', type=int, nargs='+', default=[100, 80, 60, 45, 30])
    ap.add_argument('--tokens', nargs='+', metavar='name=#hex')
    ap.add_argument('--pairs', choices=['all', 'adjacent'], default='all')
    ap.add_argument('--ordinal', action='store_true')
    ap.add_argument('--brand')
    ap.add_argument('--mode', default='light')
    ap.add_argument('--title')
    ap.add_argument('--md', help='append the report to this Markdown file')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_intermixed_args()

    tokens = dict(kv(a.tokens)) if a.tokens else None
    extra = {}
    if a.cmd == 'derive':
        if not (a.ground and a.accent and a.sources):
            ap.error('derive needs --ground, --accent and --from')
        ground = hexs(parse(a.ground))
        rest = tint(a.rest, ground) if a.rest else None
        picked = derive(ground, tint(a.accent, ground), rest, kv(a.sources), a.slots, a.steps)
        slots = [(n, h) for n, h, _, _ in picked]
        extra['slots'] = [{'name': n, 'hex': h, 'source': s, 'percent': p} for n, h, s, p in picked]
        if len(picked) < a.slots:
            extra['short'] = f'only {len(picked)} of {a.slots} slots can be told apart on this ground: charts on it take {len(picked)} series at most'
        tokens = tokens or dict(kv([x.split('@')[0] for x in [a.accent] + ([a.rest] if a.rest else []) + a.sources]))
    elif a.brand:
        b = json.load(open(a.brand, encoding='utf-8'))
        ch = (b.get('color') or {}).get('chart', {}).get(a.mode)
        if not ch:
            sys.exit(f'no color.chart.{a.mode} in {a.brand}')
        ground = hexs(parse(ch['ground']))
        slots = [(s['name'], hexs(parse(s['hex']))) for s in ch['slots']]
        tokens = tokens or {c['name']: c['hex'] for c in b['color'].get('palette', []) if 'hex' in c}
    else:
        if not (a.ground and a.colors):
            ap.error('check needs --ground and name=#hex colors, or --brand')
        ground = hexs(parse(a.ground))
        slots = kv(a.colors)

    rows, failed = check(slots, ground, a.pairs, tokens, a.ordinal)
    title = a.title or f"Chart palette · {a.mode if a.brand else ground}{' · ordinal' if a.ordinal else ''}"
    if a.json:
        print(json.dumps({'ground': ground, 'slots': extra.get('slots') or [{'name': n, 'hex': h} for n, h in slots],
                          'checks': [{'check': k, 'result': s, 'detail': d} for k, s, d in rows], 'failed': failed,
                          **({'note': extra['short']} if extra.get('short') else {})}, indent=1))
    else:
        if extra.get('slots'):
            print('derived slots:')
            for i, s in enumerate(extra['slots']):
                print(f"  {i + 1}  {s['name']:<16} {s['hex']}  from {s['source']} at {s['percent']}%")
        if extra.get('short'):
            print('  note: ' + extra['short'])
        for k, s, d in rows:
            print(f'  [{s}] {k:<9} {d}')
        print('  -> ' + ('FAILED: fix the marked checks' if failed else 'all checks pass or warn (every WARN needs direct labels)'))
    if a.md:
        with open(a.md, 'a', encoding='utf-8') as f:
            f.write(report(title, rows, slots, ground, failed) + (f"Note: {extra['short']}.\n\n" if extra.get('short') else '\n'))
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
