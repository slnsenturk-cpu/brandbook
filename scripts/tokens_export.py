#!/usr/bin/env python3
"""Hand the brand's values to the people who build the site or the app, for light and dark.

  tokens_export.py brand.json --out site-tokens/ [--dark '.dark, [data-theme="dark"]'] [--prefix brand]
  tokens_export.py brand.json --book tokens.css

Reads color.modes, type.scale, type.faces, spacing.steps, shape.radius and motion.tokens from brand.json and writes:

  tokens.css        custom properties: roles for light, the same roles for dark, sizes, spacing, motion
  tailwind.css      the same tokens as a Tailwind CSS 4 theme (@theme inline)
  shadcn.css        shadcn/ui's variable names pointed at the brand's roles, light and dark
  tokens.tokens.json  the Design Tokens Format (Design Tokens Community Group, 2025.10), for Figma plugins and
                    build tools
  README.md         which file is for which project

color.modes holds what each role is in each mode, as a hex or as the name of a palette color:

  "modes": {"light": {"ground": "Paper", "surface": "#FFFFFF", "text": "Ink", "muted": "#595959", "line": "#D9D9D9",
                      "primary": "Blue", "onPrimary": "#FFFFFF", "focus": "Blue", "danger": "#B3261E"},
            "dark":  { ...the same roles... }}

It refuses to pass a set that would break on the first dark page:
  - a role that has a value in one mode and none in the other (dark text would stay dark on a dark ground)
  - text on its ground under 4.5:1 (WCAG 2.2, 1.4.3), a focus ring under 3:1 (WCAG 2.2, 1.4.11)
The files are written either way, so the values can be seen; the exit code says whether to send them.
Exit 0: complete. Exit 1: something to fix. Exit 2: brand.json has no color.modes, nothing was exported.

--book writes the one file the book's own pages read (assets/template/page.css): the brand's colors, faces, lines and
motion under the template's names, so the book looks like the brand and not like the template. Colors come from
color.modes, or from the roles in color.palette when there are no modes yet; faces from type.faces by their role
(display or heading, text or body, label), with the font file when it is recorded. What the record does not hold is
named, and the template keeps its plain fallback for it. Exit 1 when the ground, the text or the text face is missing.
"""
import argparse, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import contrast  # noqa: E402
import motion_curve as mc  # noqa: E402

# text role, ground role, floor, where the floor comes from
PAIRS = [('text', 'ground', 4.5, '1.4.3'), ('text', 'surface', 4.5, '1.4.3'), ('text', 'raised', 4.5, '1.4.3'), ('text', 'subtle', 4.5, '1.4.3'),
         ('muted', 'ground', 4.5, '1.4.3'), ('muted', 'surface', 4.5, '1.4.3'), ('muted', 'subtle', 4.5, '1.4.3'),
         ('onPrimary', 'primary', 4.5, '1.4.3'), ('onAccent', 'accent', 4.5, '1.4.3'), ('onDanger', 'danger', 4.5, '1.4.3'),
         ('danger', 'ground', 4.5, '1.4.3'), ('success', 'ground', 4.5, '1.4.3'), ('warning', 'ground', 4.5, '1.4.3'),
         ('focus', 'ground', 3, '1.4.11'), ('focus', 'surface', 3, '1.4.11')]

# shadcn/ui variable: the brand's roles that can fill it, the best first
SHADCN = [('background', 'ground'), ('foreground', 'text'), ('card', 'surface', 'ground'), ('card-foreground', 'text'),
          ('popover', 'raised', 'surface', 'ground'), ('popover-foreground', 'text'), ('primary', 'primary'), ('primary-foreground', 'onPrimary'),
          ('secondary', 'subtle', 'surface', 'ground'), ('secondary-foreground', 'text'), ('muted', 'subtle', 'surface', 'ground'), ('muted-foreground', 'muted', 'text'),
          ('accent', 'subtle', 'surface', 'ground'), ('accent-foreground', 'text'), ('destructive', 'danger'), ('border', 'line'), ('input', 'lineStrong', 'line'),
          ('ring', 'focus', 'primary'), ('sidebar', 'surface', 'ground'), ('sidebar-foreground', 'text'), ('sidebar-primary', 'primary'),
          ('sidebar-primary-foreground', 'onPrimary'), ('sidebar-accent', 'subtle', 'surface', 'ground'), ('sidebar-accent-foreground', 'text'),
          ('sidebar-border', 'line'), ('sidebar-ring', 'focus', 'primary')]


def slug(s):
    s = re.sub(r'([a-z0-9])([A-Z])', r'\1-\2', str(s)).translate(str.maketrans('ıİğĞüÜşŞöÖçÇ', 'iIgGuUsSoOcC'))
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')


def modes_of(b):
    """({'light': {role: hex}, 'dark': {...}}, problems)."""
    names = {str(c.get('name', '')).lower(): c.get('hex') for c in (b.get('color') or {}).get('palette', []) if isinstance(c, dict)}
    out, bad = {}, []
    for mode, roles in ((b.get('color') or {}).get('modes') or {}).items():
        out[mode] = {}
        for role, v in roles.items():
            h = v if re.fullmatch(r'#[0-9A-Fa-f]{6}', str(v)) else names.get(str(v).lower())
            if h:
                out[mode][role] = h.upper()
            else:
                bad.append(f'{mode}.{role}: "{v}" is neither a hex value nor the name of a palette color')
    return out, bad


def check(modes):
    fails, rows = [], []
    if len(modes) == 2:
        (ma, a), (mb, b) = modes.items()
        fails += [f'{r}: a value for {ma}, none for {mb}. On a {mb} page it keeps its {ma} color' for r in a if r not in b]
        fails += [f'{r}: a value for {mb}, none for {ma}' for r in b if r not in a]
    elif len(modes) == 1:
        rows.append(f'one mode only ({next(iter(modes))}): fine for a brand that has decided against the other one, and worth saying in the book')
    for mode, roles in modes.items():
        for fg, bg, floor, sc in PAIRS:
            if fg in roles and bg in roles:
                r = contrast.wcag(roles[fg], roles[bg])
                (rows if r >= floor else fails).append(f'{mode}: {fg} on {bg} {r:.2f}:1' + ('' if r >= floor else f', needs {floor:g}:1 (WCAG 2.2, {sc})'))
    return fails, rows


def sizes(b):
    """[(css name, value, kind)] for type, spacing, radius and motion."""
    o = []
    for f in (b.get('type') or {}).get('faces') or []:
        if f.get('name'):
            o.append((f'font-{slug(f.get("role") or f["name"])}', f'"{f["name"]}", ' + ('ui-monospace, monospace' if 'mono' in f['name'].lower() else 'system-ui, sans-serif'), 'font'))
    for s in (b.get('type') or {}).get('scale') or []:
        n = slug(s['name'])
        o.append((f'text-{n}', f'{s["sizePx"] / 16:g}rem', 'text'))
        for k, css in (('lineHeight', 'line-height'), ('weight', 'font-weight'), ('tracking', 'letter-spacing')):
            if s.get(k) is not None:
                o.append((f'text-{n}--{css}', str(s[k]), 'text'))
    for v in (b.get('spacing') or {}).get('steps') or []:
        o.append((f'space-{v:g}', f'{v:g}px', 'space'))
    for k, v in ((b.get('shape') or {}).get('radius') or {}).items():
        o.append((f'radius-{slug(k)}', f'{v:g}px' if isinstance(v, (int, float)) else str(v), 'radius'))
    for k, v in mc.tokens_of(b.get('motion')).items():
        o.append((k.lstrip('-'), v, 'ease' if mc.parse(v) else 'duration'))
    return o


def dtcg(modes, siz, b):
    def color(h):
        return {'$value': {'colorSpace': 'srgb', 'components': [round(int(h[i:i + 2], 16) / 255, 4) for i in (1, 3, 5)], 'hex': h.lower()}}
    d = {'color': {'$type': 'color', **{m: {slug(r): color(h) for r, h in roles.items()} for m, roles in modes.items()}}}
    for s in (b.get('type') or {}).get('scale') or []:
        d.setdefault('fontSize', {'$type': 'dimension'})[slug(s['name'])] = {'$value': {'value': s['sizePx'], 'unit': 'px'}}
        if isinstance(s.get('weight'), int):
            d.setdefault('fontWeight', {'$type': 'fontWeight'})[slug(s['name'])] = {'$value': s['weight']}
    for f in (b.get('type') or {}).get('faces') or []:
        if f.get('name'):
            d.setdefault('fontFamily', {'$type': 'fontFamily'})[slug(f.get('role') or f['name'])] = {'$value': f['name']}
    for n, v, kind in siz:
        m = re.fullmatch(r'([\d.]+)(px|ms|s)', v)
        if kind in ('space', 'radius') and m:
            d.setdefault(kind, {'$type': 'dimension'})[n.split('-', 1)[1]] = {'$value': {'value': float(m.group(1)), 'unit': 'px'}}
        elif kind == 'duration' and m:
            d.setdefault('duration', {'$type': 'duration'})[n] = {'$value': {'value': float(m.group(1)), 'unit': m.group(2)}}
        elif kind == 'ease':
            d.setdefault('easing', {'$type': 'cubicBezier'})[n] = {'$value': list(mc.parse(v))}
    return d


# the template's name: the roles that can fill it, the best first (color.modes, then palette roles)
BOOK = [('--ink', 'text', 'ink'), ('--paper', 'ground', 'paper', 'background'), ('--muted', 'muted', 'secondary text', 'text secondary'),
        ('--hairline', 'line', 'hairline', 'border'), ('--accent', 'primary', 'accent', 'brand')]
FACES = [('--font-text', 'text', 'body'), ('--font-display', 'display', 'heading', 'headline', 'title'), ('--font-label', 'label', 'caption', 'data')]


def palette_roles(b):
    """{role: hex} from color.palette when the record has no modes yet. A role may name several: "text, line"."""
    o = {}
    for c in (b.get('color') or {}).get('palette') or []:
        for r in re.split(r'[,;/]', str(c.get('role') or '') if isinstance(c, dict) else ''):
            if r.strip() and c.get('hex'):
                o.setdefault(r.strip().lower(), c['hex'].upper())
    return o


def book_css(b, base, out):
    """(css, names not set). Paths of font files are written relative to the file."""
    modes, bad = modes_of(b)
    modes = modes or {'light': palette_roles(b)}
    first = 'light' if 'light' in modes else next(iter(modes))
    other = next((m for m in modes if m != first), None)
    low = {m: {str(k).lower(): v for k, v in r.items()} for m, r in modes.items()}
    lack, faces, root, dark = list(bad), [], [], []
    for n, *want in BOOK:
        v = next((low[first][r] for r in want if r in low[first]), None)
        root += [f'  {n}: {v};'] if v else []
        lack += [] if v else [f'{n} (role {want[0]})']
        d = next((low[other][r] for r in want if r in low[other]), None) if other else None
        dark += [f'{n}: {d};'] if d else []
    kinds = {}
    for f in (b.get('type') or {}).get('faces') or []:
        if not f.get('name'):
            continue
        for r in re.split(r'[,;/]', str(f.get('role') or 'text')):
            kinds.setdefault(r.strip().lower(), f)
        for one in [f['file']] if isinstance(f.get('file'), str) else f.get('file') or []:  # one file, or one for each set of letters
            src = os.path.relpath(os.path.join(base, one), os.path.dirname(os.path.abspath(out))).replace(os.sep, '/')
            faces.append(f'@font-face {{ font-family: "{f["name"]}"; src: url("{src}"); font-weight: {f.get("weights", "100 900")}; font-display: block; }}')
    for n, *want in FACES:
        f = next((kinds[r] for r in want if r in kinds), None)
        if f:
            mono = 'mono' in f['name'].lower()
            root.append(f'  {n}: "{f["name"]}", {f.get("fallback") or ("ui-monospace, monospace" if mono else "system-ui, sans-serif")};')
        elif n == '--font-text':
            lack.append('--font-text (a face with the role text)')
    for want, n in ((('display', 'h1', 'heading', 'title'), '--weight-display'), (('label', 'caption'), '--weight-label')):
        w = next((x.get('weight') for x in (b.get('type') or {}).get('scale') or [] if any(k in str(x.get('name', '')).lower() for k in want) and x.get('weight')), None)
        root += [f'  {n}: {w};'] if w else []
    line = (b.get('shape') or {}).get('line')
    if line is not None:
        root.append(f'  --line: {line:g}px;' if isinstance(line, (int, float)) else f'  --line: {line};')
    root += [f'  {k if k.startswith("--") else "--" + slug(k)}: {v};' for k, v in mc.tokens_of(b.get('motion')).items()]
    name = (b.get('brand') or {}).get('name', '') if isinstance(b.get('brand'), dict) else b.get('name', '')
    css = (f'/* {name}: the book\'s values, written by scripts/tokens_export.py --book from brand.json. Change brand.json and write it again. */\n'
           + ''.join(x + '\n' for x in faces) + ':root {\n' + '\n'.join(root) + '\n}\n' + (f'.page.dark {{ {" ".join(dark)} }}\n' if dark else ''))
    return css, lack


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('brand')
    ap.add_argument('--out', help='folder for the site\'s files')
    ap.add_argument('--book', help='write tokens.css for the book\'s own pages to this path')
    ap.add_argument('--dark', default='.dark, [data-theme="dark"]', help='the selector the site puts its dark mode on')
    ap.add_argument('--prefix', default='brand', help='put before every name, so no token shares a name with one of the site or of Tailwind')
    a = ap.parse_args()
    b = json.load(open(a.brand, encoding='utf-8'))
    if not a.out and not a.book:
        ap.error('give --out for a site or --book for the book')
    if a.book:
        css, lack = book_css(b, os.path.dirname(os.path.abspath(a.brand)), a.book)
        os.makedirs(os.path.dirname(os.path.abspath(a.book)), exist_ok=True)
        open(a.book, 'w', encoding='utf-8').write(css)
        for x in lack:
            print(f'NOT SET  {x}: the page keeps the template\'s plain fallback')
        need = [x for x in lack if x.startswith(('--ink', '--paper', '--font-text'))]
        print(f'wrote {a.book}' + (', the book still shows the template where a value is missing' if need else ''))
        if not a.out:
            sys.exit(1 if need else 0)
    modes, bad = modes_of(b)
    if not modes:
        print('NOT EXPORTED: brand.json has no color.modes. A palette names colors; a site needs to know which one is the text, the ground and the line, in light and in dark')
        sys.exit(2)
    pre = f'{slug(a.prefix) or "brand"}-'
    siz = sizes(b)
    first = 'light' if 'light' in modes else next(iter(modes))
    other = next((m for m in modes if m != first), None)
    name = (b.get('brand') or {}).get('name', '') if isinstance(b.get('brand'), dict) else b.get('name', '')
    head = f'/* {name} tokens, written by scripts/tokens_export.py from brand.json. Change brand.json and write them again; do not edit here. */\n'
    var = lambda n: f'var(--{pre}{n})'

    def block(sel, mode, extra=()):
        return (f'{sel} {{\n  color-scheme: {mode if mode in ("light", "dark") else "normal"};\n' + ''.join(f'  --{pre}color-{slug(r)}: {h};\n' for r, h in modes[mode].items())
                + ''.join(f'  --{pre}{n}: {v};\n' for n, v, _ in extra) + '}\n')
    css = head + block(':root', first, siz) + ('\n' + block(a.dark, other) if other else '')
    tw = [f'  --color-{slug(r)}: {var("color-" + slug(r))};' for r in modes[first]]
    tw += [f'  --{n}: {var(n)};' for n, _, k in siz if k in ('text', 'radius', 'font')]
    tw += [f'  --ease-{n}: {var(n)};' for n, _, k in siz if k == 'ease']
    # not --spacing-8: that would turn Tailwind's own p-8 (32 px) into 8 px everywhere in the site
    tw += [f'  --spacing-{n}: {var(n)};' for n, _, k in siz if k == 'space']
    tail = head + '/* gives text-text, bg-ground, border-line, text-body, p-space-16, ease-settle and so on */\n@import "./tokens.css";\n\n@theme inline {\n' + '\n'.join(tw) + '\n}\n'
    ch = (b.get('color') or {}).get('chart') or {}

    def shad(mode):
        o = []
        for v, *want in SHADCN:
            r = next((r for r in want if r in modes[mode]), None)
            if r:
                o.append(f'  --{v}: {var("color-" + slug(r))};')
        slots = (ch.get(mode) or {}).get('slots') or []
        o += [f'  --chart-{i + 1}: {s["hex"]};' for i, s in enumerate(slots[:5]) if isinstance(s, dict) and s.get('hex')]
        return o
    left = [v for v, *want in SHADCN if not any(r in modes[first] for r in want)]
    rad = next((var(n) for n, _, k in siz if k == 'radius'), None)
    # named on the dark selector too: a name that points at a role is filled in where it is written, so a dark
    # section inside a light page would otherwise keep the light values
    sh = head + '@import "./tokens.css";\n\n:root' + (f', {a.dark}' if other else '') + ' {\n' + '\n'.join(shad(first)) + (f'\n  --radius: {rad};' if rad else '') + '\n}\n'
    if other and (ch.get(other) or {}).get('slots'):  # the chart colors are values of their own in each mode
        sh += f'\n{a.dark} {{\n' + '\n'.join(x for x in shad(other) if '--chart-' in x) + '\n}\n'
    os.makedirs(a.out, exist_ok=True)
    w = lambda f, t: open(os.path.join(a.out, f), 'w', encoding='utf-8').write(t)
    w('tokens.css', css)
    w('tailwind.css', tail)
    w('shadcn.css', sh)
    w('tokens.tokens.json', json.dumps(dtcg(modes, siz, b), indent=2, ensure_ascii=False) + '\n')
    w('README.md', f'''# {name} tokens

Written from the brand's record. When the brand changes a value, these files are written again; a value changed here is lost.

| The project | Load |
|---|---|
| Any site | `tokens.css`, then use `var(--{pre}color-text)` |
| Tailwind CSS 4 | `@import "./tailwind.css"` after `@import "tailwindcss"`; it loads `tokens.css` itself |
| shadcn/ui | `@import "./shadcn.css"` in place of the color blocks of `globals.css`; keep the project's `@theme inline` block |
| Figma, Style Dictionary and other tools | `tokens.tokens.json` (Design Tokens Format 2025.10) |

Dark mode is switched on with `{a.dark}` on a parent. Roles (`text`, `ground`, `line`) carry both modes; use them, not a color by name.
''')
    fails, rows = check(modes)
    fails = [x for x in fails if not any(y.split(':')[0].split('.')[1] == x.split(':')[0] for y in bad)]  # named once, as the wrong value it is
    for r in rows:
        print('  ' + r)
    for f in bad + fails:
        print('FAIL  ' + f)
    if left:
        print('no role of the brand fills these shadcn/ui names, the project keeps its own: ' + ', '.join(left))
    missing = [n for n, k in (('type.scale', 'text'), ('spacing.steps', 'space'), ('shape.radius', 'radius'), ('motion.tokens', 'duration')) if not any(x[2] == k for x in siz)]
    if missing:
        print('not in brand.json, so not exported: ' + ', '.join(missing))
    print(f'wrote 5 files to {a.out}: {len(modes[first])} roles in {len(modes)} mode{"s" if len(modes) > 1 else ""}, {len(siz)} sizes, {len(bad) + len(fails)} to fix')
    sys.exit(1 if bad or fails else 0)


if __name__ == '__main__':
    main()
