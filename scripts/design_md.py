#!/usr/bin/env python3
"""Write the book's decisions as one DESIGN.md, the file coding and design agents read before they build a screen.

  design_md.py brand.json --out DESIGN.md [--surfaces web app] [--description "one sentence"]

DESIGN.md is an open format (google-labs-code/design.md, version alpha): values at the top as tokens, then how to use
them, in fixed sections. It lies in the root of a project, beside the code. The brand's record is the source: when the
brand changes a value, change brand.json and write the file again.

Goes in
  colors        color.modes, light and dark as groups. Without modes the palette by name, and a role only where one
                color alone carries it: two grounds in a palette do not say which one a page stands on
  typography    type.scale with the face for each step; rounded and spacing; motion
  the logo      its files, where each form is used, the clear space, the smallest size, the header
  voice         words never used, one name for each thing, how products are written (names)
  components    parts: what each is for and what it is not for
  do and don't  rules, each with its reason and what it rests on. Only rules for the surfaces asked for (web and app
                when nothing is said) and rules for all surfaces
Stays out
  proposals (a default nobody decided is not a rule), names of people, open items and working notes
What the brand has not decided is left out of the values, listed under "Not decided" and, where the format has a field
for it, in "omitted". An agent that reads a gap asks; an agent that reads an invented value builds with it.
Exit 0: written and complete. Exit 1: written, and something a screen needs is not decided or fails its contrast.
Exit 2: the record holds no color at all, nothing was written.
"""
import argparse, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import motion_curve as mc  # noqa: E402
from tokens_export import check, modes_of, slug  # noqa: E402

NEED = [('text', 'the color of text'), ('ground', 'the ground of a page'), ('line', 'the color of lines and borders'), ('primary', 'the color of the main action'),
        ('onPrimary', 'the text on the main action'), ('focus', 'the focus ring'), ('danger', 'the color of an error')]
BASIS = {'decided': 'decided by the brand', 'measured': 'measured', 'source': 'from the brand\'s documents'}
q = lambda s: json.dumps(str(s), ensure_ascii=False)
dim = lambda v: f'{v:g}px' if isinstance(v, (int, float)) else re.sub(r'^0$', '0px', str(v))


def face_of(step, faces):
    """The face a step is set in: by its own name first, then display for headings, label for small print, else text."""
    kinds = {}
    for f in faces:
        for r in re.split(r'[,;/]', str(f.get('role') or 'text')):
            kinds.setdefault(r.strip().lower(), f)
    n = str(step.get('name', '')).lower()
    want = [step.get('face')] if step.get('face') else []
    if re.search(r'display|head|title|^h\d', n):
        want += ['display', 'heading', 'headline', 'title']
    elif re.search(r'label|caption|data|mono', n):
        want += ['label', 'caption', 'data']
    return next((kinds[str(w).lower()] for w in want + ['text', 'body'] if str(w).lower() in kinds), faces[0] if faces else None)


ROLE = {'text': 'text', 'ink': 'text', 'ground': 'ground', 'paper': 'ground', 'background': 'ground', 'line': 'line', 'hairline': 'line', 'border': 'line',
        'primary': 'primary', 'brand': 'primary', 'accent': 'primary', 'muted': 'muted', 'focus': 'focus', 'danger': 'danger', 'error': 'danger'}


def by_name(b):
    """Without color.modes: every palette color under its own name, and a role only where one single color carries it."""
    pal = [c for c in (b.get('color') or {}).get('palette') or [] if isinstance(c, dict) and c.get('name') and re.fullmatch(r'#[0-9A-Fa-f]{6}', str(c.get('hex')))]
    got = {}
    for c in pal:
        for r in re.split(r'[,;/]', str(c.get('role') or '')):
            if r.strip().lower() in ROLE:
                got.setdefault(ROLE[r.strip().lower()], set()).add(c['hex'].upper())
    o = {r: next(iter(h)) for r, h in got.items() if len(h) == 1}
    for c in pal:
        o.setdefault(slug(c['name']), c['hex'].upper())
    return {'light': o} if pal else {}


def stack(f):
    return ', '.join([f['name'], *([f['fallback']] if f.get('fallback') else ['ui-monospace, monospace' if 'mono' in f['name'].lower() else 'system-ui, sans-serif'])])


def build(b, surfaces, description):
    """(text, what is not decided, contrast failures, proposals left out)"""
    name = (b.get('brand') or {}).get('name', '') if isinstance(b.get('brand'), dict) else b.get('name', '')
    modes, bad = modes_of(b)
    lack, omit = list(bad), []
    if not modes:
        modes = by_name(b)
        if not modes:
            return None, [], [], 0
        lack.append('which color is the text, the ground, the line and so on, in light and in dark (color.modes)')
    fails = check(modes)[0] if not bad else []
    first = next(iter(modes))
    lack += [what + f' (color role {r})' for r, what in NEED if not any(r in m for m in modes.values())]
    motion, shape, typ = b.get('motion') or {}, b.get('shape') or {}, b.get('type') or {}
    ch, faces, scale = motion.get('character') or {}, [f for f in typ.get('faces') or [] if f.get('name')], typ.get('scale') or []
    words = ch.get('words') or []
    y = ['---', 'version: alpha', f'name: {q(name)}', f'description: {q(description or f"The design system of {name}, written from its brand book." + (" Character: " + ", ".join(words) + "." if words else ""))}']
    y.append('colors:')
    if len(modes) == 1:
        y += [f'  {slug(r)}: "{h}"' for r, h in modes[first].items()]
    else:
        for m, roles in modes.items():
            y += [f'  {slug(m)}:'] + [f'    {slug(r)}: "{h}"' for r, h in roles.items()]
    if scale:
        y.append('typography:')
        for s in scale:
            f = face_of(s, faces)
            y += [f'  {slug(s["name"])}:'] + ([f'    fontFamily: {q(stack(f))}'] if f else []) + [f'    fontSize: {dim(s["sizePx"])}']
            y += [f'    {k}: {v}' for k, v in (('fontWeight', s.get('weight')), ('lineHeight', s.get('lineHeight')), ('letterSpacing', dim(s['tracking']) if s.get('tracking') not in (None, '') else None)) if v is not None]
    else:
        omit.append(('typography', 'the steps of the type scale (type.scale)'))
    for key, vals, what in (('rounded', {slug(k): dim(v) for k, v in (shape.get('radius') or {}).items()}, 'the corners (shape.radius)'),
                            ('spacing', {f'{v:g}': f'{v:g}px' for v in (b.get('spacing') or {}).get('steps') or []}, 'the spacing steps (spacing.steps)')):
        if vals:
            y += [f'{key}:'] + [f'  {q(k)}: {v}' for k, v in vals.items()]
        else:
            omit.append((key, what))
    toks = mc.tokens_of(motion)
    times = {k.lstrip('-'): v for k, v in toks.items() if not mc.parse(v)}
    curves = {k.lstrip('-'): v for k, v in toks.items() if mc.parse(v)}
    ms = lambda v: f'{float(v[:-1]) * 1000:g}ms' if re.fullmatch(r'[\d.]+s', v) else v
    if times:
        y.append('motion:')
        for k, v in times.items():
            y += [f'  {slug(k)}:', f'    duration: {ms(v)}'] + ([f'    timingFunction: {q(next(iter(curves.values())))}'] if len(set(curves.values())) == 1 else [])
    else:
        omit.append(('motion', 'how long a movement takes (motion.tokens)'))
    omit.append(('components', 'the record holds what each part is for, not its measures: take those from the book or the product'))
    y += ['omitted:'] + [f'  - section: {s}\n    reason: {q("not decided: " + w if s != "components" else w)}' for s, w in omit] + ['---', '']
    lack += [w for s, w in omit if s != 'components']

    o = [f'# {name}', '', 'Written from the brand\'s record (`brand.json`) by brandbook. Change the record and write this file again; a value changed here is lost.', '', '## Overview', '']
    o.append((f'The brand describes itself as {", ".join(words)}. ' if words else '') + (str(ch['why']) if ch.get('why') else '') or f'{name} has not recorded words for its character yet.')
    o += ['', 'Use the roles and steps below and nothing beside them. Where a value is missing, ask: do not take one from elsewhere.', '']
    logo = b.get('logo') or {}
    lg = []
    for f in logo.get('forms') or []:
        lg.append(f'- **{f["name"]}**: ' + ', '.join(f'`{x}`' for x in f.get('files') or []) + (f'. {f["use"]}' if f.get('use') else ''))
    if logo.get('clearSpace'):
        lg.append(f'- Clear space on every side: {logo["clearSpace"]}.')
    if (logo.get('minimum') or {}).get('px'):
        lg.append(f'- Never smaller than {logo["minimum"]["px"]} px high.')
    h = logo.get('header') or {}
    for k, t in (('top', 'at the top of the page'), ('scrolled', 'after scrolling'), ('mobile', 'on a phone')):
        x = h.get(k) or {}
        if x.get('barPx') and x.get('logoPx'):
            lg.append(f'- Header {t}: bar {x["barPx"]} px, logo {x["logoPx"]} px' + (f', from {x["afterPx"]} px of scrolling' if x.get('afterPx') else '') + (f', `scroll-padding-top: {x["anchorPx"]}px`' if x.get('anchorPx') else '') + '.')
    if lg:
        o += ['### Logo', '', 'The logo is placed from its files. It is never redrawn, recolored or typed.', ''] + lg + ['']
    names = {c.get('hex', '').upper(): c for c in (b.get('color') or {}).get('palette') or [] if isinstance(c, dict)}
    o += ['## Colors', '']
    for r in dict.fromkeys(r for m in modes.values() for r in m):
        v = [(m, x[r]) for m, x in modes.items() if r in x]
        n = names.get(v[0][1])
        if n and slug(n.get('name', '')) == slug(r):        # a color under its own name: say what it is for
            o.append(f'- **{slug(r)}**: `{v[0][1]}`' + (f' ({n["role"]})' if n.get('role') else ''))
            continue
        o.append(f'- **{slug(r)}**: ' + ', '.join(f'`{h}`' + (f' in {m}' if len(modes) > 1 else '') for m, h in v) + (f' ({n["name"]})' if n and n.get('name') else ''))
    rest = [c for c in names.values() if c.get('name') and not any(c['hex'].upper() in m.values() for m in modes.values())]
    if rest:
        o += ['', 'Also in the palette, without a role on a screen: ' + ', '.join(f'{c["name"]} `{c["hex"].upper()}`' + (f' ({c["role"]})' if c.get('role') else '') for c in rest) + '.']
    o += ['', '## Typography', '']
    o += [f'- **{f["name"]}**: {f.get("role") or "text"}' + (f'. License: {f["license"]}' if f.get('license') else '') for f in faces] or ['The brand has not recorded a typeface yet.']
    lack += [] if faces else ['the typeface (type.faces)']
    steps = (b.get('spacing') or {}).get('steps') or []
    if steps:
        o += ['', '## Layout', '', 'Padding, margins and gaps take one of these steps: ' + ', '.join(f'{v:g}' for v in steps) + ' px.']
    sh = [f'{k}: {dim(v)}' for k, v in (shape.get('radius') or {}).items()]
    if sh or shape.get('line') is not None:
        o += ['', '## Shapes', ''] + ([f'- Corners: {", ".join(sh)}.'] if sh else []) + ([f'- Lines: {dim(shape["line"])}.' if shape['line'] else '- No lines around or between parts.'] if shape.get('line') is not None else [])
    mo = []
    if curves:
        mo.append('- Curves: ' + ', '.join(f'{k} `{v}`' for k, v in curves.items()) + '. The browser\'s own `ease` is not one of them.')
    sc = motion.get('scroll') or {}
    if sc.get('page'):
        mo.append('- ' + ('The browser scrolls the page; no script takes the wheel.' if sc['page'] == 'native' else 'The site smooths scrolling.')
                  + (' Scrolling moves nothing else.' if sc.get('drives') == [] else ''.join(f' Scrolling moves {d.get("what")}, to tell {d.get("tells")}.' for d in sc.get('drives') or [])))
    if times or mo:
        mo.append('- With `prefers-reduced-motion` nothing travels, grows, turns or blurs. Color and opacity may still change.')
        o += ['', '## Motion & Micro-interaction', ''] + mo
    voice, vo = b.get('voice') or {}, []
    if isinstance(b.get('brand'), dict) and (b['brand'].get('language') or b['brand'].get('spelling')):
        vo.append(f'- Language: {b["brand"].get("spelling") or b["brand"]["language"]}.')
    for n in b.get('names') or []:
        if n.get('name'):
            vo.append(f'- Write **{n.get("written") or n["name"]}**' + (f' for the {n["kind"]}' if n.get('kind') else '') + (', never ' + ', '.join(f'"{x}"' for x in n['not']) if n.get('not') else '') + '.')
    for t in (voice.get('terms') or []):
        if t.get('say'):
            vo.append(f'- Say **{t["say"]}**' + (', not ' + ', '.join(f'"{x}"' for x in t['not']) if t.get('not') else '') + '.')
    never = [w if isinstance(w, str) else w.get('word') for w in (voice.get('words') or {}).get('never') or []]
    if never:
        vo.append('- Never use: ' + ', '.join(f'"{w}"' for w in never if w) + '.')
    if vo:
        o += ['', '## Voice & Content Strategy', ''] + vo
    parts = []
    for p in b.get('parts') or []:
        nf = p.get('notFor')
        nf = nf if isinstance(nf, str) else '; '.join((x if isinstance(x, str) else str(x.get('case', '')) + (f' (take {x["instead"]})' if x.get('instead') else '')) for x in nf or [])
        parts.append(f'- **{p.get("name")}**: for {p.get("useFor")}.' + (f' Not for {nf}.' if nf else ''))
    if parts:
        o += ['', '## Components', ''] + [re.sub(r'\.\.$', '.', x) for x in parts]
    do, left = [], 0
    for r in b.get('rules') or []:
        on = r.get('surfaces') or ['common']
        if r.get('source') == 'proposed':
            left += 1
        elif r.get('rule') and ('common' in on or set(on) & set(surfaces)):
            base = BASIS.get(r.get('source')) or r.get('evidence') or r.get('source')
            do.append(f'- {r["rule"]}' + (f' {r["why"]}' if r.get('why') else '') + f' ({base})')
    if do:
        o += ['', '## Do\'s and Don\'ts', ''] + do
    if lack:
        o += ['', '## Not decided', '', 'The brand has not decided these yet. Ask before building something that needs one.', ''] + [f'- {x}' for x in lack]
    return '\n'.join(y + o).rstrip() + '\n', lack, fails, left


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('brand')
    ap.add_argument('--out', default='DESIGN.md')
    ap.add_argument('--surfaces', nargs='+', default=['web', 'app'], help='whose rules go in, besides those for every surface')
    ap.add_argument('--description', help='one sentence on what the system is for')
    a = ap.parse_args()
    b = json.load(open(a.brand, encoding='utf-8'))
    text, lack, fails, left = build(b, a.surfaces, a.description)
    if text is None:
        print('NOT WRITTEN: brand.json holds no colors yet')
        sys.exit(2)
    if os.path.exists(a.out) and 'by brandbook' not in open(a.out, encoding='utf-8').read():
        print(f'NOT WRITTEN: {a.out} is there already and was not written by this script. Read it, settle the differences with the team, then give another name or move it')
        sys.exit(2)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    open(a.out, 'w', encoding='utf-8').write(text)
    for x in lack:
        print('NOT DECIDED  ' + x)
    for x in fails:
        print('FAIL  ' + x)
    if left:
        print(f'{left} proposal{"s" if left > 1 else ""} left out: nobody has decided {"them" if left > 1 else "it"}')
    print(f'wrote {a.out}' + (f': {len(lack)} not decided, {len(fails)} under contrast' if lack or fails else ''))
    sys.exit(1 if lack or fails else 0)


if __name__ == '__main__':
    main()
