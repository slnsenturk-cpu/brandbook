#!/usr/bin/env python3
"""Direction options board: visual language, typography, iconography, illustration and photography.

Two steps:

  direction_board.py icons --out options/icons [--sets lucide phosphor:bold tabler:1.5]
                           [--icons home search user ...] [--map names.json]
  direction_board.py render options/directions.json --out options/board.html [--png options/board.png]

icons    downloads the same icons from each openly licensed set (pinned to the
         version jsDelivr resolves today) and writes sets.json with each set's
         package, version and license as published in its package.json.
         A set may carry a variant: phosphor:<weight> (thin, light, regular,
         bold, fill, duotone) or <stroke set>:<stroke width> (lucide:1.5).
         The downloaded files are kept as published; recoloring and stroke
         width are applied on the board.
render   draws one board from directions.json (see references/build/imagery.md,
         Direction options): one row for each area it holds, in the order they
         depend on each other (visual language, typography, iconography,
         illustration, photography), two or three options per row, each with
         its reason. Give two or three rows at a time, not all five.
         Mark the best fit in each row with "recommended": true. With
         "unattended": true the board lists those picks and their reasons
         at the top, for a run nobody answers.
         Icons are drawn in the brand colors; the stroke of each set is
         measured on the rendered icons as a share of the icon box.

         A visual language is shown at work: the same idea on the same two to
         four surfaces for every option. A typeface is shown on the brand's own
         words; with --png the script says when a font did not load and which
         letters of the brand's language it lacks.
         "labels" translates the board's own words, e.g. {"Option": "Seçenek"}.
         A line about the field is one phrase, {"{count} of {of}: {what}, {value}": "..."}, so its words can change places.

         Three fields keep the board from showing what any company would have been shown:
         "category"   path of category.json from category_scan.py: a first row with what the others in the field do
         "expected"   in an area: what anybody would propose for this brief. Write it down before drawing; an option
                      that comes out the same is replaced, or its reason says why it is still right
         "own"        in an option: why it is this brand's and would be wrong for another company in the field
         The script names a visual language or a typeface without "own", and two options with the same one.

Needs network for icons, and Playwright for --png.
"""
import argparse, html, json, os, re, sys, urllib.request

CONCEPTS = ['home', 'search', 'user', 'settings', 'mail', 'calendar', 'download', 'chart', 'lock', 'arrow-right']

SETS = {
    'lucide': {'pkg': 'lucide-static', 'path': 'icons/{n}.svg', 'kind': 'stroke',
               'names': {'home': 'house', 'settings': 'settings', 'chart': 'chart-column'}},
    'phosphor': {'pkg': '@phosphor-icons/core', 'path': 'assets/{w}/{n}{s}.svg', 'kind': 'fill',
                 'names': {'home': 'house', 'search': 'magnifying-glass', 'settings': 'gear', 'mail': 'envelope',
                           'download': 'download-simple', 'chart': 'chart-bar'}},
    'tabler': {'pkg': '@tabler/icons', 'path': 'icons/outline/{n}.svg', 'kind': 'stroke',
               'names': {'chart': 'chart-bar'}},
}
CDN = 'https://cdn.jsdelivr.net/npm/{pkg}@{ver}/{path}'


def get(url, as_json=False):
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'brandbook-skill'}), timeout=30) as r:
        data = r.read().decode('utf-8')
    return json.loads(data) if as_json else data


def parse_set(spec):
    name, _, variant = spec.partition(':')
    if name not in SETS:
        sys.exit(f'unknown set {name}; known: {", ".join(SETS)}')
    return name, variant


def cmd_icons(a):
    names_override = json.load(open(a.map)) if a.map else {}
    os.makedirs(a.out, exist_ok=True)
    manifest, missing = {}, []
    for spec in a.sets:
        name, variant = parse_set(spec)
        s = SETS[name]
        ver = get(f'https://data.jsdelivr.com/v1/packages/npm/{s["pkg"]}/resolved', True)['version']
        pkg = get(CDN.format(pkg=s['pkg'], ver=ver, path='package.json'), True)
        key = spec.replace(':', '-')
        folder = os.path.join(a.out, key)
        os.makedirs(folder, exist_ok=True)
        weight = variant if name == 'phosphor' and variant else 'regular'
        stroke = float(variant) if s['kind'] == 'stroke' and variant else None
        files = {}
        for c in a.icons:
            n = names_override.get(c, {}).get(name) or s['names'].get(c, c)
            path = s['path'].format(n=n, w=weight, s='' if weight == 'regular' else f'-{weight}')
            url = CDN.format(pkg=s['pkg'], ver=ver, path=path)
            try:
                svg = get(url)
            except Exception as e:
                missing.append(f'{spec} {c} ({n}): {e}')
                continue
            open(os.path.join(folder, f'{c}.svg'), 'w', encoding='utf-8').write(svg)
            files[c] = url
        manifest[key] = {'set': name, 'variant': variant or None, 'package': s['pkg'], 'version': ver,
                         'license': pkg.get('license'), 'homepage': pkg.get('homepage'),
                         'kind': s['kind'], 'weight': weight if name == 'phosphor' else None,
                         'stroke': stroke, 'files': files}
        print(f'{key}: {s["pkg"]}@{ver}, license {pkg.get("license")}, {len(files)}/{len(a.icons)} icons')
    json.dump({'icons': a.icons, 'sets': manifest}, open(os.path.join(a.out, 'sets.json'), 'w'), indent=1)
    for m in missing:
        print('! missing', m)
    if missing:
        print('Pass --map names.json ({"concept": {"set": "icon-name"}}) to name them in that set.')
        sys.exit(1)


def inline_svg(path, size, stroke=None):
    s = open(path, encoding='utf-8').read()
    s = re.sub(r'<\?xml.*?\?>|<!--.*?-->', '', s, flags=re.S)
    s = re.sub(r'\s(width|height|class)="[^"]*"', '', s, count=3)
    if stroke:
        s = re.sub(r'stroke-width="[^"]*"', f'stroke-width="{stroke}"', s)
    style = f'width:{size}px;height:{size}px'
    s = s.replace('<svg', f'<svg style="{style}"' + (f' data-stroke="{stroke}"' if stroke else ''), 1)
    return s


CSS = """
*{box-sizing:border-box;margin:0}
body{background:var(--ground);color:var(--ink);font:16px/1.45 var(--font);width:1920px;padding:64px 72px 72px}
header{display:flex;align-items:flex-end;justify-content:space-between;gap:48px;padding-bottom:40px}
header img{height:56px;display:block}
header h1{font-size:40px;font-weight:600;margin-top:24px}
header p{max-width:760px;color:var(--muted);margin-top:8px}
.traits{display:flex;flex-wrap:wrap;gap:8px;justify-content:flex-end;max-width:760px}
.chip{border:1px solid var(--line);padding:4px 10px;font-size:14px;white-space:nowrap}
.chip b{font-weight:600}
.sw{display:inline-block;width:12px;height:12px;border-radius:50%;vertical-align:-1px;margin-right:6px;border:1px solid var(--line)}
section{display:grid;grid-template-columns:260px 1fr;gap:40px;padding:40px 0}
section h2{font-size:24px;font-weight:600}
section .q{color:var(--muted);margin-top:8px;font-size:15px}
.opts{display:grid;grid-template-columns:repeat(var(--n,3),1fr);gap:24px}
.card{background:var(--card);border:1px solid var(--line);padding:24px;display:flex;flex-direction:column;gap:16px;position:relative}
.card.rec{border:2px solid var(--primary);padding:23px}
.id{font-size:15px;font-weight:600;color:var(--muted)}
.tag{position:absolute;top:20px;right:20px;font-size:14px;font-weight:600;background:var(--primary);color:var(--on-primary);padding:3px 10px}
.card h3{font-size:20px;font-weight:600;line-height:1.25}
.reason{font-size:15px}
.meta{font-size:14px;color:var(--muted);margin-top:auto}
.own{font-size:15px;border-top:1px solid var(--line);padding-top:12px}.own b{font-weight:600}
.icons{display:grid;grid-template-columns:repeat(5,1fr);gap:18px 0;justify-items:center;padding:20px 0;background:var(--ground)}
.icons.dark{background:var(--ink)}
.inline{display:flex;align-items:center;gap:8px;font-size:16px;padding:10px 14px;border:1px solid var(--line);width:max-content}
.sample{height:240px;overflow:hidden;background:var(--ground);display:flex;align-items:center;justify-content:center}
.sample svg,.sample img{width:100%;height:100%;display:block;object-fit:cover}
.none{color:var(--muted);font-size:15px;text-align:center;padding:24px;border:1px dashed var(--line);width:100%;height:100%;display:flex;align-items:center;justify-content:center}
dl{display:grid;grid-template-columns:112px 1fr;gap:6px 12px;font-size:15px}
dt{color:var(--muted)}
.grade{display:flex;height:28px;overflow:hidden}
.grade span{flex:1}
.label{font-size:14px;color:var(--muted)}
section .exp{margin-top:16px;font-size:15px}section .exp b{display:block;font-weight:600}
.sites{display:grid;grid-template-columns:repeat(4,1fr);gap:24px}.sites figure{margin:0}.sites img{width:100%;display:block;border:1px solid var(--line)}
.sites figcaption{font-size:14px;margin-top:8px;color:var(--muted)}.sites b{color:var(--ink);font-weight:600;margin-right:8px}
.most{margin:0 0 24px;padding:0;list-style:none;display:grid;grid-template-columns:repeat(2,1fr);gap:6px 24px;font-size:16px}
.main{overflow:hidden;background:var(--ground);border:1px solid var(--line)}
.main svg,.main img{width:100%;height:auto;display:block}
.applied{display:grid;grid-template-columns:repeat(auto-fit,minmax(88px,1fr));gap:12px;align-items:end}
.applied figure{margin:0}.applied svg,.applied img{width:100%;height:auto;display:block;border:1px solid var(--line)}
.applied figcaption{font-size:14px;color:var(--muted);margin-top:6px}
.type{background:var(--ground);padding:24px;overflow:hidden;overflow-wrap:break-word}
.type .hd{line-height:1.1;margin-bottom:16px;text-wrap:balance}.type .bd{font-size:17px;line-height:1.5;margin-bottom:16px}
.type .fg{font-size:28px;line-height:1.2;font-variant-numeric:tabular-nums;margin-bottom:12px}.type .abc{font-size:15px;color:var(--muted)}
.lack{font-size:14px;font-weight:600;color:#B3261E}
.picks{margin-top:32px;padding:20px 24px;border:2px solid var(--primary);background:var(--card)}
.picks ul{margin-top:10px;padding-left:20px;display:grid;gap:6px;font-size:15px}
footer{padding-top:24px;color:var(--muted);font-size:14px}
"""


def esc(s):
    return html.escape(str(s or ''))


def cmd_render(a):
    base = os.path.dirname(os.path.abspath(a.directions))
    d = json.load(open(a.directions, encoding='utf-8'))
    out_dir = os.path.dirname(os.path.abspath(a.out))
    rel = lambda p: os.path.relpath(os.path.join(base, p), out_dir)
    b = d['brand']
    c = b['colors']
    words = d.get('labels') or {}
    t_ = lambda x: words.get(x, x)  # the board speaks the language of the person who picks
    var = {'ground': c.get('ground', '#FFFFFF'), 'ink': c.get('ink', '#111111'), 'primary': c['primary'],
           'on-primary': c.get('onPrimary', '#FFFFFF'), 'muted': c.get('muted', '#5C5C5C'),
           'line': c.get('line', '#D9D9D9'), 'card': c.get('card', '#FFFFFF'),
           'font': b.get('font', 'system-ui, -apple-system, "Segoe UI", sans-serif')}
    root = ':root{' + ';'.join(f'--{k}:{v}' for k, v in var.items()) + '}'
    traits = ''.join(f'<span class="chip">{esc(k)} <b>{esc(v)}</b></span>' for k, v in b.get('traits', {}).items())
    traits += ''.join(f'<span class="chip"><span class="sw" style="background:{v}"></span>{esc(k)} {esc(v)}</span>'
                      for k, v in b.get('palette', {}).items())

    def card(o, inner, meta=''):
        rec = ' rec' if o.get('recommended') else ''
        tag = f'<span class="tag">{esc(t_("Fits best"))}</span>' if o.get('recommended') else ''
        return (f'<div class="card{rec}">{tag}<div class="id">{esc(t_("Option"))} {esc(o["id"])}</div><h3>{esc(o["title"])}</h3>'
                f'{inner}<p class="reason">{esc(o["reason"])}</p>' + (f'<p class="own"><b>{esc(t_("Only this brand, because"))}:</b> {esc(o["own"])}</p>' if o.get('own') else '')
                + (f'<div class="meta">{meta}</div>' if meta else '') + '</div>')

    def art(path):
        p = os.path.join(base, path)
        return open(p, encoding='utf-8').read() if p.endswith('.svg') else f'<img src="{esc(rel(path))}" alt="">'

    def own_check(area, key, needed):
        opts = (d.get(key) or {}).get('options') or []
        said = [str(o.get('own') or '').strip().lower() for o in opts]
        if needed and opts and not all(said):
            print(f'! {area}: option {", ".join(o["id"] for o, x in zip(opts, said) if not x)} does not say why it is this brand\'s own ("own"). If another company in the field could take it as it is, it is not ready to be shown')
        for x in {x for x in said if x and said.count(x) > 1}:
            print(f'! {area}: two options give the same reason for being this brand\'s own. Then they are one idea in two drawings')
        if needed and opts and not (d.get(key) or {}).get('expected'):
            print(f'! {area}: nothing under "expected". Write down first what anybody would propose for this brief, then compare')

    rows, faces = [], []
    own_check('visual language', 'language', True)
    own_check('typography', 'typography', True)
    for k in ('iconography', 'illustration', 'photography'):
        own_check(k, k, False)
    if d.get('category'):
        cat = json.load(open(os.path.join(base, d['category']), encoding='utf-8'))
        where = os.path.dirname(d['category'])
        ok = [x for x in cat['sites'] if 'notRead' not in x]
        say = t_('{count} of {of}: {what}, {value}')  # one phrase, so a language can put its words in its own order
        most = ['<li>' + esc(say.format(count=x['count'], of=x['of'], what=t_(x['what']), value=t_(str(x['value'])))) + '</li>' for x in cat.get('common') or []]
        most += [f'<li>{esc(x if isinstance(x, str) else x.get("text"))}</li>' for x in cat.get('seen') or []]
        near = [f'<li>{esc(x.get("name") or x.get("face"))}: {esc(t_("close to"))} {esc(", ".join(x["near"]))}</li>' for x in cat.get('near') or [] if x.get('near')]
        shots = ''.join(f'<figure><img src="{esc(rel(os.path.join(where, x["screen"])))}" alt=""><figcaption><b>{esc(x["name"])}</b><span class="sw" style="background:{x["ground"]}"></span>'
                        f'<span class="sw" style="background:{x.get("main") or "none"}"></span>{esc(x.get("headFace", ""))}</figcaption></figure>' for x in ok)
        rows.append((t_('What the field looks like'), t_('Read from the first screen of each site on') + f' {ok[0]["read"] if ok else ""}. ' + t_('A direction that repeats this list will not be told apart.'),
                     [f'<ul class="most">{"".join(most + near)}</ul><div class="sites">{shots}</div>'], 'whole', ''))
    exp = lambda key: (d.get(key) or {}).get('expected') or ''
    la = d.get('language')
    if la:
        used = [tuple(x['name'] for x in o.get('applied') or []) for o in la['options']]
        if len(set(used)) > 1:
            print('! the visual language options are shown on different surfaces: ' + '; '.join(', '.join(u) or 'none' for u in used) + '. Use the same ones, or the person compares surfaces and not ideas')
        cards = []
        for o in la['options']:
            shown = ''.join(f'<figure>{art(x["file"])}<figcaption>{esc(x["name"])}</figcaption></figure>' for x in o.get('applied') or [])
            inner = (f'<div class="main">{art(o["sample"])}</div>' if o.get('sample') else '') + (f'<div class="applied">{shown}</div>' if shown else '')
            inner += f'<p class="reason"><b>{esc(t_("What it stands for"))}:</b> {esc(o["meaning"])}</p>' if o.get('meaning') else ''
            cards.append(card(o, inner, esc(o.get('meta', ''))))
        rows.append((t_('Visual language'), la.get('question', t_('One idea per option, on the same surfaces.')), cards, '', exp('language')))
    ty = d.get('typography')
    if ty:
        smp = {'headline': 'A headline of two lines, in the words the brand uses', 'body': 'Running text at reading size. Read it, do not only look at it.', 'figures': '0123456789', **(ty.get('sample') or {})}
        cards = []
        for o in ty['options']:
            fam = {}
            for part in ('display', 'text'):
                x = o.get(part) or o.get('display') or {}
                fam[part] = f'"{x.get("family", "")}", {x.get("fallback", "sans-serif")}'
                if x.get('file'):
                    faces.append(f'@font-face{{font-family:"{x["family"]}";src:url("{rel(x["file"])}");font-weight:{x.get("range", "100 900")}}}')
            dp = o.get('display') or {}
            tx = o.get('text') or {'family': dp.get('family', '')}  # one family for both: running text still at its own weight
            inner = (f'<div class="type" data-type="{esc(o["id"])}" data-families="{esc(json.dumps(sorted({dp.get("family", ""), tx.get("family", "")})))}">'
                     f'<p class="hd" style=\'font-family:{fam["display"]};font-weight:{dp.get("weight", 600)};font-size:{dp.get("size", 40)}px;letter-spacing:{dp.get("tracking", "normal")}\'>{esc(smp["headline"])}</p>'
                     f'<p class="bd" style=\'font-family:{fam["text"]};font-weight:{tx.get("weight", 400)}\'>{esc(smp["body"])}</p>'
                     f'<p class="fg" style=\'font-family:{fam["display"]};font-weight:{dp.get("weight", 600)}\'>{esc(smp["figures"])}</p>'
                     f'<p class="abc" style=\'font-family:{fam["text"]}\'>{esc(ty.get("letters", ""))}</p></div><p class="lack" data-lack hidden></p>')
            meta = ', '.join(esc(x) for x in dict.fromkeys([dp.get('family', ''), tx.get('family', '')]) if x) + ', ' + (f'{esc(t_("license"))} {esc(o["license"])}' if o.get('license') else esc(t_('license not recorded')))
            cards.append(card(o, inner, meta))
        rows.append((t_('Typography'), ty.get('question', t_('The same words in each face, at the same sizes.')), cards, '', exp('typography')))
    ic = d.get('iconography')
    if ic:
        icon_dir = os.path.join(base, ic['icons'])
        sets = json.load(open(os.path.join(icon_dir, 'sets.json')))
        cards = []
        for o in ic['options']:
            key = o['set'].replace(':', '-')
            m = sets['sets'][key]
            color = o.get('color', c['primary'])
            stroke = m.get('stroke')
            grid = ''.join(inline_svg(os.path.join(icon_dir, key, f'{n}.svg'), 40, stroke) for n in sets['icons'] if n in m['files'])
            dark = ''.join(inline_svg(os.path.join(icon_dir, key, f'{n}.svg'), 32, stroke) for n in sets['icons'][:5] if n in m['files'])
            first = next(iter(m['files']))
            inline = inline_svg(os.path.join(icon_dir, key, f'{o.get("inlineIcon", first)}.svg'), 20, stroke)
            inner = (f'<div class="icons" style="color:{color}">{grid}</div>'
                     f'<div class="icons dark" style="color:{c.get("onInk", var["ground"])};grid-template-columns:repeat(5,1fr)">{dark}</div>'
                     f'<div class="inline" style="color:{var["ink"]}"><span style="color:{color};display:flex">{inline}</span>{esc(o.get("inlineText", "Next step"))}</div>')
            variant = f', {m["weight"]}' if m.get('weight') else (f', stroke {stroke}' if stroke else '')
            meta = (f'{esc(m["package"])}@{esc(m["version"])}{esc(variant)}, license {esc(m["license"])}'
                    f', <span data-measure="{key}">stroke</span>')
            cards.append(f'<div data-set="{key}">' + card(o, inner, meta) + '</div>')
        rows.append((t_('Iconography'), ic.get('question', t_('The same ten icons from each set, in the brand colors.')), cards, '', exp('iconography')))
    il = d.get('illustration')
    if il:
        cards = []
        for o in il['options']:
            if o.get('sample'):
                p = os.path.join(base, o['sample'])
                art = open(p, encoding='utf-8').read() if p.endswith('.svg') else '<img src="%s">' % esc(rel(o['sample']))
                inner = f'<div class="sample">{art}</div>'
            else:
                inner = f'<div class="sample"><div class="none">{esc(o.get("instead", "No illustration."))}</div></div>'
            cards.append(card(o, inner, esc(o.get('meta', ''))))
        rows.append((t_('Illustration'), il.get('question', t_('Small samples drawn from the logo geometry and palette.')), cards, '', exp('illustration')))
    ph = d.get('photography')
    if ph:
        cards = []
        for o in ph['options']:
            img = ''
            if o.get('image'):
                img = (f'<div class="sample"><img src="{esc(rel(o["image"]))}"></div>'
                       f'<div class="label">{esc(o.get("imageLabel", "Generated example"))}</div>')
            grade = ''.join(f'<span style="background:{g}"></span>' for g in o.get('gradeSwatches', []))
            inner = (img + '<dl>' + ''.join(f'<dt>{esc(t_(k))}</dt><dd>{esc(o.get(f))}</dd>' for k, f in
                     (('Light', 'light'), ('Framing', 'framing'), ('Subject', 'subject'), ('Color grade', 'grade'))) +
                     '</dl>' + (f'<div class="grade">{grade}</div>' if grade else ''))
            cards.append(card(o, inner))
        rows.append((t_('Photography'), ph.get('question', t_('Each direction as light, framing, subject and color grade.')), cards, '', exp('photography')))

    logo = f'<img src="{esc(rel(b["logo"]))}" alt="">' if b.get('logo') else ''
    picks = ''
    if d.get('unattended'):
        items = []
        for t, key in ((t_('Visual language'), 'language'), (t_('Typography'), 'typography'), (t_('Iconography'), 'iconography'),
                       (t_('Illustration'), 'illustration'), (t_('Photography'), 'photography')):
            for o in (d.get(key) or {}).get('options', []):
                if o.get('recommended'):
                    items.append(f'<li><b>{esc(t)}: {esc(t_("Option"))} {esc(o["id"])}, {esc(o["title"])}.</b> {esc(o["reason"])}</li>')
        picks = ('<div class="picks"><div class="id">' + esc(t_('Picked without an answer, the person can change any of these')) + '</div>'
                 f'<ul>{"".join(items)}</ul></div>')
    body = ''.join(f'<section><div><h2>{t}</h2><p class="q">{esc(q)}</p>' + (f'<p class="exp"><b>{esc(t_("What anybody would propose here"))}</b>{esc(e)}</p>' if e else '')
                   + (f'</div><div>{"".join(cs)}</div></section>' if kind else f'</div><div class="opts" style="--n:{max(2, len(cs))}">{"".join(cs)}</div></section>') for t, q, cs, kind, e in rows)
    doc = (f'<!DOCTYPE html><html lang="{esc(d.get("lang", "en"))}"><head><meta charset="utf-8"><title>{esc(b["name"])} · {esc(t_("Direction options"))}</title>'
           f'<style>{"".join(faces)}{root}{CSS}</style></head><body><header><div>{logo}<h1>{esc(t_("Direction options"))}</h1>'
           f'<p>{esc(d.get("intro", "Pick one option in each row. Each reason points to a measured trait of the logo or to the stated audience."))}</p></div>'
           f'<div class="traits">{traits}</div></header>{picks}{body}<footer>{esc(d.get("footer", ""))}</footer>'
           f'<script>{MEASURE_JS}</script></body></html>')
    open(a.out, 'w', encoding='utf-8').write(doc)
    print('wrote', a.out)
    if a.png:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch()
            pg = br.new_page(viewport={'width': 1920, 'height': 1200}, device_scale_factor=1)
            pg.goto('file://' + os.path.abspath(a.out))
            pg.wait_for_function('window.__measured === true', timeout=30000)
            measured = pg.evaluate('window.__strokes')
            types = pg.evaluate(TYPE_JS, ty.get('letters', '') if ty else '')
            for o in types:
                if o['missing']:
                    print(f'! option {o["id"]}: {", ".join(o["missing"])} did not load, the board shows another face. Give the font file, or install it')
                if o['lack']:
                    print(f'! option {o["id"]}: no glyph for {" ".join(o["lack"])}')
            pg.screenshot(path=a.png, full_page=True)
            br.close()
        print('wrote', a.png)
        for k, v in measured.items():
            print(f'  {k}: stroke {v}% of the icon box')


# A family that is there gives one width whatever stands behind it; one that is missing takes the width of its
# fallback. The same test for each letter finds the ones a face lacks.
TYPE_JS = r"""
async letters => {
  await document.fonts.ready;
  const cx = document.createElement('canvas').getContext('2d');
  const wide = (fam, back, t) => { cx.font = `400 60px "${fam}", ${back}`; return cx.measureText(t).width; };
  const has = (fam, t) => Math.abs(wide(fam, 'monospace', t) - wide(fam, 'serif', t)) < .01;
  return [...document.querySelectorAll('[data-type]')].map(el => {
    const fams = JSON.parse(el.dataset.families).filter(Boolean);
    const missing = fams.filter(f => !has(f, 'Handgloves 0123'));
    const lack = [...new Set(fams.filter(f => !missing.includes(f)).flatMap(f => [...letters].filter(c => c.trim() && !has(f, c))))];
    const note = el.parentElement.querySelector('[data-lack]');
    if (lack.length || missing.length) { note.hidden = false; note.textContent = missing.length ? '\u00d7 ' + missing.join(', ') : '\u00d7 ' + lack.join(' '); }
    return {id: el.dataset.type, missing, lack};
  });
}
"""

# Stroke of each set, measured on the rendered icons: 2 x ink area / ink boundary,
# as a share of the icon box, median over the set's icons.
MEASURE_JS = r"""
(async () => {
  const out = {};
  for (const card of document.querySelectorAll('[data-set]')) {
    const key = card.dataset.set, vals = [];
    for (const svg of card.querySelectorAll('.icons:not(.dark) svg')) {
      const S = 240, cl = svg.cloneNode(true);
      cl.setAttribute('width', S); cl.setAttribute('height', S); cl.removeAttribute('style');
      cl.setAttribute('color', '#000');
      if (svg.dataset.stroke) cl.querySelectorAll('*').forEach(e => e.setAttribute('stroke-width', svg.dataset.stroke));
      cl.setAttribute('stroke-width', svg.dataset.stroke || cl.getAttribute('stroke-width') || '');
      const url = URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(cl)], {type: 'image/svg+xml'}));
      const img = new Image(); img.src = url; await img.decode();
      const cv = document.createElement('canvas'); cv.width = cv.height = S;
      const cx = cv.getContext('2d'); cx.drawImage(img, 0, 0, S, S);
      const a = cx.getImageData(0, 0, S, S).data, ink = i => a[i * 4 + 3] > 128;
      let A = 0, P = 0;
      for (let y = 1; y < S - 1; y++) for (let x = 1; x < S - 1; x++) {
        const i = y * S + x; if (!ink(i)) continue; A++;
        if (!ink(i - 1) || !ink(i + 1) || !ink(i - S) || !ink(i + S)) P++;
      }
      if (P) vals.push(2 * A / P / S * 100);
    }
    vals.sort((p, q) => p - q);
    const med = vals.length ? vals[Math.floor(vals.length / 2)] : 0;
    out[key] = Math.round(med * 10) / 10;
    card.querySelector('[data-measure]').textContent = 'stroke ' + out[key] + '% of the box';
  }
  window.__strokes = out; window.__measured = true;
})();
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    i = sub.add_parser('icons')
    i.add_argument('--out', required=True)
    i.add_argument('--sets', nargs='+', default=['lucide', 'phosphor', 'tabler'])
    i.add_argument('--icons', nargs='+', default=CONCEPTS)
    i.add_argument('--map')
    r = sub.add_parser('render')
    r.add_argument('directions')
    r.add_argument('--out', required=True)
    r.add_argument('--png')
    a = ap.parse_args()
    cmd_icons(a) if a.cmd == 'icons' else cmd_render(a)


if __name__ == '__main__':
    main()
