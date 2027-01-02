#!/usr/bin/env python3
"""Turn a finished book into a skill for the brand, so an agent can produce new work with it.

  brand_skill.py build brand.json --out <folder> [--book guidelines.html] [--pages "[data-page]"] [--tokens tokens.css]
  brand_skill.py check <folder> --brand brand.json

A book is read by people. An agent that is asked for "a post for the new customer" needs the same
decisions in another form: which file to start from, which rules apply to a post, and why. build writes
that form from the record the book was built from:

  SKILL.md                      how to work, a table of jobs, the values; slots marked [WRITE: ...] for the
                                parts only the person building the book can write (how the brand looks, what
                                was turned down). An existing SKILL.md is kept: only the data around it is renewed
  references/rules/common.md    the rules that apply everywhere, then one file per surface (rules[].surfaces),
                                each rule with its basis and its reason
  references/parts.md           every part and template with what it is for, what it is not for and what to take instead
                                (parts and application.templates in brand.json)
  references/chapters/          the book's own text (with --book), one file per chapter: the part of data-page before the
                                point (02.4), or data-chapter; pages numbered 1, 2, 3 are cut into files of 15
  assets/                       brand.json without its open items and other working notes, rules.json, tokens.css,
                                and the files brand.json lists under skill.assets and skill.templates
  scripts/rules.py, check.py    find a rule; check a finished piece

Proposals are left out: a skill repeats what it holds as fact.

check fails when a slot is still unwritten, when a part says what it is for and not what it is not for, when a rule of the record is missing from the skill or a proposal
got in, when SKILL.md names a file that is not there, when the name or the description breaks the format
skills need, and when a font is packed whose license brand.json does not record. It prints what to look at by hand: photographs of
people and other companies' logos need permission before the skill is passed on.
Exit 0: passes. Exit 1: failures.
"""
import argparse, json, os, re, shutil, sys
from html.parser import HTMLParser

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.join(os.path.dirname(HERE), 'assets', 'brand-skill')
LABELS = {'decided': 'Brand decision', 'measured': 'Measured', 'standard': 'Standard', 'principle': 'Principle', 'source': 'Source',
          'why': 'Reason', 'page': 'page', 'common': 'Everywhere', 'parts': 'When to use what', 'useFor': 'Use it for', 'notFor': 'Not for',
          'instead': 'Take instead', 'supplied': 'You need', 'limits': 'Limits'}
# working notes: they belong to the project, not to everyone who uses the brand
PRIVATE = ('openItems', 'conflicts', 'directions', 'skill', 'rules', 'category', 'looks', 'references')
PAGES_PER_FILE = 15
MAX_FILES = 200  # more than this and the Claude app does not take the upload
FONT_EXT = ('.woff', '.woff2', '.ttf', '.otf')


def slug(t):
    t = str(t).translate(str.maketrans('\u0130I\u0131\u015e\u015f\u011e\u011f\u00dc\u00fc\u00d6\u00f6\u00c7\u00e7\u00c4\u00e4\u00df', 'iiissgguuooccaas'))
    return re.sub(r'[^a-z0-9]+', '-', t.lower()).strip('-')


class Md(HTMLParser):
    """The text of each page as Markdown: headings, paragraphs, lists, table rows; the reason of a rule on its own line."""
    SKIP = {'script', 'style', 'svg', 'noscript', 'template', 'iframe'}
    BLOCK = {'p', 'div', 'section', 'article', 'figure', 'figcaption', 'blockquote', 'tr', 'ul', 'ol', 'dl', 'dt', 'dd', 'table', 'main', 'aside'}

    def __init__(self, sel):
        super().__init__(convert_charrefs=True)
        self.sel, self.pages, self.skip, self.stack = sel, [], 0, []
        self.edge, self.cells, self.rows = False, 0, 0

    def is_page(self, tag, a):
        cls = (a.get('class') or '').split()
        return any((s == '[data-page]' and 'data-page' in a) or (s.startswith('.') and s[1:] in cls) or
                   ('.' in s and not s.startswith('.') and tag == s.split('.')[0] and s.split('.')[1] in cls)
                   for s in (x.strip() for x in self.sel.split(',')))

    def put(self, t):
        if self.pages:
            self.pages[-1]['md'] += t

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.edge = True
        if tag in self.SKIP or tag in ('header', 'footer') and self.pages:
            self.skip += 1
        self.stack.append(tag)
        if self.is_page(tag, a):
            self.pages.append({'page': a.get('data-page') or a.get('id') or str(len(self.pages) + 1), 'chapter': a.get('data-chapter'), 'md': ''})
        if re.fullmatch('h[1-6]', tag):
            self.put('\n\n## ')
        elif tag == 'li':
            self.put('\n- ')
        elif tag in ('td', 'th'):
            self.cells += 1
            self.put(' | ' if self.cells > 1 else '| ')
        elif 'why' in (a.get('class') or '').split() or 'data-why' in a:
            self.put('\n  ')
        elif tag == 'br':
            self.put(' ')
            self.stack.pop()
        elif tag in ('img', 'input', 'hr', 'meta', 'link', 'source', 'col', 'wbr'):
            self.stack.pop()
        elif tag in self.BLOCK and not (tag in ('p', 'div') and 'li' in self.stack):
            self.put('\n\n' if tag != 'tr' else '\n')
        if tag == 'table':
            self.rows = 0
        elif tag == 'tr':
            self.cells = 0

    def handle_endtag(self, tag):
        self.edge = True
        if tag == 'tr' and self.cells:
            self.rows += 1
            self.put(' |' + ('\n' + '|---' * self.cells + '|' if self.rows == 1 else ''))
        if tag in self.SKIP or tag in ('header', 'footer') and self.pages:
            self.skip = max(0, self.skip - 1)
        while self.stack:
            if self.stack.pop() == tag:
                break
        if tag in ('p', 'li', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6'):
            self.put('\n' if tag != 'li' else '')

    def handle_data(self, data):
        if self.skip or not self.pages:
            return
        t = re.sub(r'\s+', ' ', data)
        # two words that only a style keeps apart (<b>Reason</b>Because) stay two words
        if self.edge and t[:1].isalnum() and self.pages[-1]['md'][-1:].isalnum():
            t = ' ' + t
        self.edge = False
        self.put(t)


def pages_md(path, sel):
    p = Md(sel)
    p.feed(open(path, encoding='utf-8').read())
    for x in p.pages:
        t = '\n'.join(re.sub(r'(?<!^) {2,}', ' ', l).rstrip() for l in x['md'].split('\n'))
        x['md'] = re.sub(r'\n{3,}', '\n\n', re.sub(r'(?m)^ (?=\S)', '', t)).strip()
        m = re.search(r'(?m)^## (.+)$', x['md'])
        x['title'] = m.group(1).strip() if m else ''
    return [x for x in p.pages if x['md']]


def rule_records(b, labels):
    out = []
    for r in b.get('rules') or []:
        if r.get('source') == 'proposed' or not r.get('rule'):
            continue
        e = {'id': r.get('id'), 'rule': r['rule'], 'basis': labels.get(r.get('source'), r.get('source')),
             'surfaces': r.get('surfaces') or ['common'], 'whyLabel': r.get('whyLabel') or labels['why']}
        for k in ('chapter', 'page', 'title', 'why', 'evidence', 'url'):
            if r.get(k) and not (k == 'evidence' and r.get('source') == 'measured'):  # a report's path means nothing outside the project
                e[k] = r[k]
        out.append(e)
    return out


def rules_md(title, recs, labels):
    o, last = [f'# {title}', ''], object()
    for r in recs:
        head = r.get('title') or (f'Chapter {r["chapter"]}' if r.get('chapter') else '')
        if head != last:
            last = head
            if head:
                o += ['', f'## {head}' + (f' ({labels["page"]} {r["page"]})' if r.get('page') and r.get('title') else ''), '']
        o.append(f'- {r["rule"]} ({r["basis"]}{": " + r["evidence"] if r.get("evidence") else ""})')
        if r.get('why'):
            o.append(f'  {r["whyLabel"]}: {r["why"]}')
    return re.sub(r'\n{3,}', '\n\n', '\n'.join(o)) + '\n'


def values_md(b):
    o = []
    pal = [c for c in (b.get('color') or {}).get('palette', []) if isinstance(c, dict) and c.get('hex')]
    if pal:
        o += ['| Color | Value | For |', '|---|---|---|'] + [f'| {c.get("name", "")} | `{c["hex"]}` | {c.get("role", "")} |' for c in pal] + ['']
    faces = (b.get('type') or {}).get('faces') or []
    if faces:
        o += ['**Fonts:** ' + ', '.join(f'{f.get("name")} ({f.get("role", "text")})' for f in faces) + '.', '']
    toks = (b.get('motion') or {}).get('tokens') or {}
    toks = list(toks.items()) if isinstance(toks, dict) else [(t.get('name'), t.get('value')) for t in toks if isinstance(t, dict)]
    if toks:
        ch = (b.get('motion') or {}).get('character') or {}
        o += ['**Motion:** ' + (f'{ch["id"]}. ' if ch.get('id') else '') + ', '.join(f'`{k}` {v}' for k, v in toks) + '.', '']
    return '\n'.join(o).strip() or 'See `assets/brand.json`.'


def templates_of(b):
    """The files to start from: those listed for the skill, then the book's own templates."""
    t = list((b.get('skill') or {}).get('templates') or [])
    have = {x.get('file') for x in t}
    return t + [{'job': x.get('useFor') or x.get('occasion', ''), 'file': x['file'], 'surface': x.get('surface', 'social'), 'notFor': x.get('notFor')}
                for x in (b.get('application') or {}).get('templates') or [] if x.get('file') and x['file'] not in have]


def cases(v):
    """notFor as pairs of (case, what to take instead); a plain sentence counts as one case."""
    v = [v] if isinstance(v, (str, dict)) else v or []
    return [(x, '') if isinstance(x, str) else (x.get('case', ''), x.get('instead', '')) for x in v]


def parts_md(b, labels):
    parts = [p for p in b.get('parts') or [] if p.get('name')]
    parts += [{'name': t.get('occasion') or os.path.basename(t['file']), **{k: t.get(k) for k in ('useFor', 'notFor', 'supplied', 'limits')}}
              for t in (b.get('application') or {}).get('templates') or [] if t.get('file') and (t.get('useFor') or t.get('notFor'))]
    o = [f'# {labels["parts"]}', '']
    for p in parts:
        o += [f'## {p["name"]}', '', f'- {labels["useFor"]}: {p.get("useFor") or "?"}']
        o += [f'- {labels["notFor"]}: {c}' + (f'. {labels["instead"]}: {i}' if i else '') for c, i in cases(p.get('notFor'))]
        o += [f'- {labels[k]}: {p[k]}' for k in ('supplied', 'limits') if p.get(k)] + ['']
    return '\n'.join(o) if parts else ''


def jobs_md(b, surfaces):
    t = templates_of(b)
    rows = ['| Job | Start from | Rules |', '|---|---|---|']
    done = set()
    for x in t:
        s = x.get('surface')
        done.add(s)
        rows.append(f'| {x.get("job", "")}' + ''.join(f'. Not for: {c}' + (f' ({i})' if i else '') for c, i in cases(x.get('notFor'))) + f' | `assets/{os.path.basename(x["file"].rstrip("/"))}` | ' + (f'`references/rules/{slug(s)}.md`' if s in surfaces else '`references/rules/common.md`') + ' |')
    rows += [f'| [WRITE: what people ask for on the surface "{s}", and in the next column the approved file to start from] | none yet | `references/rules/{slug(s)}.md` |'
             for s in surfaces if s not in done and s != 'common']
    return '\n'.join(rows)


def build(a):
    b = json.load(open(a.brand, encoding='utf-8'))
    base = os.path.dirname(os.path.abspath(a.brand))
    sk = b.get('skill') or {}
    labels = {**LABELS, **(sk.get('labels') or {})}
    info = b.get('brand') if isinstance(b.get('brand'), dict) else {}
    brand = info.get('name') or b.get('name') or 'Brand'
    recs = rule_records(b, labels)
    if not recs:
        sys.exit(f'no rules in {a.brand}: a brand skill without recorded rules would only guess')
    out = a.out
    for d in ('references/rules', 'references/chapters', 'assets', 'scripts'):
        os.makedirs(os.path.join(out, d), exist_ok=True)
    surfaces = ['common'] + sorted({s for r in recs for s in r['surfaces']} - {'common'})
    for s in surfaces:
        mine = [r for r in recs if s in r['surfaces']]
        if mine or s == 'common':
            open(os.path.join(out, 'references', 'rules', slug(s) + '.md'), 'w', encoding='utf-8').write(
                rules_md(labels['common'] if s == 'common' else s[:1].upper() + s[1:], mine, labels))
    pm = parts_md(b, labels)
    if pm:
        open(os.path.join(out, 'references', 'parts.md'), 'w', encoding='utf-8').write(pm)
    chapters = 0
    if a.book:
        groups, ps_all = {}, pages_md(a.book, a.pages)
        for p in ps_all:
            groups.setdefault(p['chapter'] or str(p['page']).split('.')[0], []).append(p)
        if len(groups) == len(ps_all) and len(groups) > PAGES_PER_FILE:
            # pages numbered 1, 2, 3 say no chapter: files of a size an agent can read
            groups = {f'pages-{ps_all[i]["page"]}-to-{ps_all[min(i + PAGES_PER_FILE, len(ps_all)) - 1]["page"]}': ps_all[i:i + PAGES_PER_FILE]
                      for i in range(0, len(ps_all), PAGES_PER_FILE)}
        for g, ps in groups.items():
            name = slug(g) if g.startswith('pages-') else slug(f'{g}-{ps[0]["title"]}')[:60].strip('-') or slug(g)
            open(os.path.join(out, 'references', 'chapters', name + '.md'), 'w', encoding='utf-8').write(
                '\n\n'.join(f'{p["md"]}\n\n({labels["page"]} {p["page"]})' for p in ps) + '\n')
            chapters += 1
    pub = {k: v for k, v in b.items() if k not in PRIVATE}
    if isinstance(pub.get('brand'), dict):
        pub['brand'] = {k: v for k, v in pub['brand'].items() if k != 'decisionOwners'}
    for part in ('application', 'film'):  # where a permission is kept is nobody's business outside the project
        if not isinstance(pub.get(part), dict):
            continue
        pub[part] = {k: [{x: y for x, y in r.items() if x != 'proof'} if isinstance(r, dict) else r for r in v] if isinstance(v, list) else v
                     for k, v in pub[part].items()}
    json.dump(pub, open(os.path.join(out, 'assets', 'brand.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    json.dump(recs, open(os.path.join(out, 'assets', 'rules.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    if a.tokens:
        shutil.copy2(a.tokens, os.path.join(out, 'assets', 'tokens.css'))
    missing = []
    for f in list(sk.get('assets') or []) + [t['file'] for t in templates_of(b) if t.get('file')]:
        src, dst = os.path.join(base, f), os.path.join(out, 'assets', os.path.basename(f.rstrip('/')))
        if os.path.isdir(src):
            shutil.copytree(src, dst, dirs_exist_ok=True, ignore=shutil.ignore_patterns('_superseded', '.*', 'CHECKSUMS.txt'))
        elif os.path.isfile(src):
            shutil.copy2(src, dst)
        else:
            missing.append(f)
    for f in ('rules.py', 'check.py'):
        shutil.copy2(os.path.join(KIT, f), os.path.join(out, 'scripts', f))
    md = os.path.join(out, 'SKILL.md')
    kept = os.path.exists(md)
    if not kept:
        t = open(os.path.join(KIT, 'SKILL.template.md'), encoding='utf-8').read()
        desc = sk.get('description') or f'[WRITE: when to use it. Name the jobs people ask for ({brand} posts, decks, pages, documents) and the words they use, so it is read before any {brand} work starts]'
        for k, v in (('name', sk.get('name') or slug(brand) + '-brand'), ('description', desc), ('brand', brand),
                     ('jobs', jobs_md(b, surfaces)), ('values', values_md(b)),
                     ('parts', ' `references/parts.md` says what each part is not for, and what to take instead.' if pm else '')):
            t = t.replace('{{' + k + '}}', v)
        open(md, 'w', encoding='utf-8').write(t)
    left = len(re.findall(r'\[WRITE:', open(md, encoding='utf-8').read()))
    prop = sum(1 for r in b.get('rules') or [] if r.get('source') == 'proposed')
    print(f'{len(recs)} rules on {len(surfaces)} surfaces, {chapters} chapter files, {sum(1 for r in recs if r.get("why"))} rules with a reason'
          + (f'; {prop} proposals left out' if prop else ''))
    print('SKILL.md kept as it is' if kept else f'SKILL.md written, {left} slots to write by hand')
    for f in missing:
        print(f'MISSING  {f}: listed in brand.json skill, not found')
    sys.exit(1 if missing else 0)


def check(a):
    d, fails, notes = a.folder, [], []
    b = json.load(open(a.brand, encoding='utf-8'))
    md_path = os.path.join(d, 'SKILL.md')
    if not os.path.isfile(md_path):
        sys.exit(f'{d} has no SKILL.md: run build first')
    md = open(md_path, encoding='utf-8').read()
    m = re.match(r'---\n(.*?)\n---\n', md, re.S)
    head = dict(re.findall(r'(?m)^(name|description):\s*(.+)$', m.group(1))) if m else {}
    name, desc = head.get('name', '').strip('"\' '), head.get('description', '').strip('"\' ')
    if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', name) or len(name) > 64 or 'claude' in name or 'anthropic' in name:
        fails.append(f'name "{name}": lower-case words joined by hyphens, at most 64 characters, without "claude" or "anthropic"')
    if not desc or len(desc) > 1024 or '<' in desc or '>' in desc:
        fails.append(f'description: needed, at most 1024 characters, no angle brackets (it has {len(desc)})')
    slots = re.findall(r'\[WRITE:\s*([^\]]{0,60})', md)
    fails += [f'SKILL.md: not written yet: {s}...' for s in slots]
    if md.count('\n') > 500:
        fails.append(f'SKILL.md has {md.count(chr(10))} lines; move detail into references (500 at most)')
    files = [os.path.relpath(os.path.join(r, f), d) for r, ds, fs in os.walk(d) for f in fs if '__pycache__' not in r]
    if len(files) > MAX_FILES:
        fails.append(f'{len(files)} files; {MAX_FILES} at most for an upload to the Claude app')
    for ref in sorted(set(re.findall(r'`((?:references|assets|scripts)/[^`\s*<>]+)`', md))):
        if not os.path.exists(os.path.join(d, ref.rstrip('.,'))):
            fails.append(f'SKILL.md names {ref}, which is not in the folder')
    text = '\n'.join(open(os.path.join(d, f), encoding='utf-8').read() for f in files if f.startswith(os.path.join('references', 'rules')))
    recs = b.get('rules') or []
    lost = [r.get('id') for r in recs if r.get('source') != 'proposed' and r.get('rule') and f'- {r["rule"]} (' not in text]
    fails += [f'rule {i} is in the record and not in references/rules: build again' for i in lost[:20]]
    if len(lost) > 20:
        fails.append(f'and {len(lost) - 20} more rules')
    fails += [f'{r.get("id")} is a proposal and reads as a rule in the skill' for r in recs if r.get('source') == 'proposed' and r.get('rule') and f'- {r["rule"]} (' in text]
    for p in (b.get('parts') or []) + ((b.get('application') or {}).get('templates') or []):
        n = p.get('name') or p.get('occasion') or p.get('file')
        if bool(p.get('useFor')) != bool(p.get('notFor')):
            fails.append(f'{n}: says ' + ('what it is for, not what it is not for' if p.get('useFor') else 'what it is not for, not what it is for') + '. An agent takes the nearest part for every new case')
        elif p.get('notFor') and not any(i for _, i in cases(p['notFor'])):
            notes.append(f'{n}: says what it is not for, not what to take instead')
    why = [r for r in recs if r.get('source') != 'proposed' and r.get('why')]
    fails += [f'rule {r.get("id")}: its reason in the skill is not the one on record' for r in why if r['why'] not in text][:20]
    fonts = [f for f in files if f.lower().endswith(FONT_EXT)]
    if fonts and not all(f.get('license') for f in (b.get('type') or {}).get('faces') or [{}]):
        fails.append(f'{len(fonts)} font files are packed, and brand.json does not record a license for every face')
    elif fonts:
        notes.append(f'{len(fonts)} font files are packed: ' + '; '.join(f'{f.get("name")}: {f.get("license")}' for f in b['type']['faces']) + '. Read whether the license allows passing them on')
    pics = [f for f in files if f.lower().endswith(('.jpg', '.jpeg', '.png', '.webp', '.pptx', '.docx', '.pdf'))]
    if pics:
        notes.append(f'{len(pics)} pictures and documents are packed. Look through them: photographs of people and other companies\' logos need permission before the skill is passed on')
    n_rules = sum(1 for r in recs if r.get('source') != 'proposed')
    if len(why) < n_rules:
        notes.append(f'{n_rules - len(why)} of {n_rules} rules carry no reason')
    for x in notes:
        print('  ' + x)
    for x in fails:
        print('FAIL  ' + x)
    print(f'{len(files)} files, {n_rules} rules read, {len(fails)} failures. Then try it: give a fresh agent three real jobs with only this skill, and look at what comes back.')
    sys.exit(1 if fails else 0)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('build')
    p.add_argument('brand')
    p.add_argument('--out', required=True)
    p.add_argument('--book')
    p.add_argument('--pages', default='[data-page]', help='what one page is: [data-page], .class or tag.class, comma separated')
    p.add_argument('--tokens')
    p = sub.add_parser('check')
    p.add_argument('folder')
    p.add_argument('--brand', required=True)
    a = ap.parse_args()
    (build if a.cmd == 'build' else check)(a)


if __name__ == '__main__':
    main()
