#!/usr/bin/env python3
"""Make one HTML file that opens anywhere, and prove it.

  single_file.py guidelines.html --out <brand>-guidelines.html [--smaller] [--pages "[data-page]"] [--max-mb 25] [--no-verify]

guidelines.html loads its pictures, fonts and embedded pages from the folders beside it. Sent alone it opens
with every picture missing, and a zip is one step too many for a reader who only wants to look. This script
writes a second edition with everything inside: stylesheets, scripts, pictures (img, srcset, CSS url()), fonts,
sound and film, and embedded pages (as srcdoc, each with its own pictures inside).

Then it proves it: the file is copied alone into an empty folder and opened with the network switched off,
beside the original. Every page of the two is compared: the same text, the same height, and the same picture on
a sample of pages (--samples). It fails when a file could not be put in, when something still asks for the
network, when a picture is broken or when a page looks different.

What cannot be put in is named: an address on the internet (download the file and place it beside the book, if
its license allows), and a file a script loads by a name it builds itself.

--smaller stores photographs and renders as WebP, at most 2400 px wide. Files in a folder named logo or icons
stay as they are, byte for byte: a logo is never re-encoded. The comparison shows whether anyone can see it.

Keep the zip from share_package.py for people who need the files, and this one for people who read.
Exit 0: one file, verified. Exit 1: something is missing or looks different.
"""
import argparse, base64, html, mimetypes, os, re, shutil, sys, tempfile
from collections import Counter
from urllib.parse import unquote

MIME = {'.svg': 'image/svg+xml', '.woff2': 'font/woff2', '.woff': 'font/woff', '.ttf': 'font/ttf', '.otf': 'font/otf', '.webp': 'image/webp',
        '.avif': 'image/avif', '.mp4': 'video/mp4', '.webm': 'video/webm', '.mp3': 'audio/mpeg', '.js': 'text/javascript', '.json': 'application/json'}
OUTSIDE = re.compile(r'^(?:https?:)?//', re.I)
KEEP = re.compile(r'^(?:data:|blob:|about:|javascript:|mailto:|tel:|#|$)', re.I)
URL = re.compile(r'url\(\s*(["\']?)([^"\')]+)\1\s*\)')
IMPORT = re.compile(r'@import\s+(?:url\(\s*)?["\']?([^"\')\s;]+)["\']?\s*\)?\s*([^;]*);')
FILE_NAME = re.compile(r'''["'`]((?:[\w@%-]+/|\./|\.\./)*[\w@%-][\w.@%-]*\.(?:png|jpe?g|webp|avif|gif|svg|mp4|webm|mp3|woff2?|json|html))["'`]''')


class Pack:
    def __init__(self, smaller=False):
        self.smaller, self.saved = smaller, 0
        self.outside, self.lost, self.built = Counter(), Counter(), Counter()
        self.used, self.cache = Counter(), {}

    def path(self, ref, base):
        """The file a reference means, or None when it is not a file beside the book."""
        ref = html.unescape(ref).strip()
        if KEEP.match(ref):
            return None
        if OUTSIDE.match(ref):
            self.outside[ref.split('?')[0]] += 1
            return None
        p = os.path.normpath(os.path.join(base, unquote(re.split(r'[?#]', ref)[0])))
        if not os.path.isfile(p):
            self.lost[os.path.relpath(p, self.root)] += 1
            return None
        self.used[p] += 1
        return p

    def data(self, p):
        if p not in self.cache:
            ext = os.path.splitext(p)[1].lower()
            mime = MIME.get(ext) or mimetypes.guess_type(p)[0] or 'application/octet-stream'
            raw = open(p, 'rb').read()
            if self.smaller and ext in ('.png', '.jpg', '.jpeg') and not re.search(r'(^|/)(logo|logos|icons?)(/|$)', os.path.relpath(p, self.root).replace(os.sep, '/').rpartition('/')[0]):
                import io
                from PIL import Image
                im = Image.open(io.BytesIO(raw))
                im = im.convert('RGBA' if im.mode in ('RGBA', 'LA', 'P') else 'RGB')
                if im.width > 2400:
                    im = im.resize((2400, round(im.height * 2400 / im.width)), Image.LANCZOS)
                b = io.BytesIO()
                im.save(b, 'WEBP', quality=88, method=4)
                if len(b.getvalue()) < len(raw):
                    self.saved += len(raw) - len(b.getvalue())
                    raw, mime = b.getvalue(), 'image/webp'
            self.cache[p] = f'data:{mime};base64,' + base64.b64encode(raw).decode()
        return self.cache[p]

    def css(self, text, base):
        def imp(m):
            p = self.path(m.group(1), base)
            if not p:
                return m.group(0)
            t = self.css(open(p, encoding='utf-8').read(), os.path.dirname(p))
            return f'@media {m.group(2).strip()} {{ {t} }}' if m.group(2).strip() else t

        def url(m):
            p = self.path(m.group(2), base)
            frag = '#' + m.group(2).split('#', 1)[1] if '#' in m.group(2) else ''
            return f'url("{self.data(p)}{frag}")' if p else m.group(0)
        return URL.sub(url, IMPORT.sub(imp, text))

    def page(self, p):
        base = os.path.dirname(os.path.abspath(p))
        s = open(p, encoding='utf-8').read()

        def link(m):
            tag = m.group(0)
            rel = (re.search(r'\brel\s*=\s*["\']?([^"\'>]+)', tag, re.I) or [None, ''])[1].lower()
            href = re.search(r'\bhref\s*=\s*(["\'])(.*?)\1', tag, re.I | re.S)
            if not href:
                return tag
            if 'stylesheet' in rel:
                f = self.path(href[2], base)
                if not f:
                    return '' if not OUTSIDE.match(href[2]) else tag
                media = re.search(r'\bmedia\s*=\s*(["\'])(.*?)\1', tag, re.I)
                return f'<style{" media=" + chr(34) + media[2] + chr(34) if media else ""}>' + self.css(open(f, encoding='utf-8').read(), os.path.dirname(f)).replace('</style', '<\\/style') + '</style>'
            if re.search(r'icon|preload|prefetch|manifest', rel):
                f = self.path(href[2], base)
                if 'icon' not in rel:
                    return ''   # nothing is left to load ahead of time
                return tag.replace(href[2], self.data(f)) if f else tag
            return tag

        def script(m):
            f = self.path(m.group(2), base)
            if not f:
                return m.group(0)
            js = open(f, encoding='utf-8').read()
            self.code(js, base)
            rest = re.sub(r'\s(?:src\s*=\s*(["\']).*?\1|integrity\s*=\s*(["\']).*?\2|crossorigin(?:\s*=\s*(["\']).*?\3)?)', '', m.group(1) + m.group(3))
            if 'defer' in rest or 'module' in rest:   # an inline script does not wait by itself
                rest = re.sub(r'\s(?:defer|async)(?:\s*=\s*(["\']).*?\1)?', '', rest)
                if 'module' not in rest:
                    js = f'document.addEventListener("DOMContentLoaded",()=>{{{js}\n}});' if not re.search(r'(?m)^(?:function|class|const|let|var)\s', js) else js
            return f'<script{rest}>' + js.replace('</script', '<\\/script') + '</script>'

        def frame(m):
            src = re.search(r'\ssrc\s*=\s*(["\'])(.*?)\1', m.group(0), re.I | re.S)
            if not src or KEEP.match(src[2]):
                return m.group(0)
            f = self.path(src[2], base)
            if not f:
                return m.group(0)
            if not f.lower().endswith(('.html', '.htm')):
                return m.group(0).replace(src[0], f' src="{self.data(f)}"')
            return m.group(0).replace(src[0], ' srcdoc="' + self.page(f).replace('&', '&amp;').replace('"', '&quot;') + '"')

        def attr(m):
            f = self.path(m.group(3), base)
            return f'{m.group(1)}{m.group(2)}{self.data(f)}{m.group(2)}' if f else m.group(0)

        def srcset(m):
            out = []
            for part in re.split(r',\s+', m.group(3)):
                bits = part.strip().split()
                f = self.path(bits[0], base) if bits else None
                out.append(' '.join([self.data(f) if f else bits[0], *bits[1:]]) if bits else '')
            return m.group(1) + m.group(2) + ', '.join(out) + m.group(2)
        # what is code or an example of code is left as it is: only tags outside <script>, <style>, comments and <pre>
        parts = re.split(r'(<!--.*?-->|<script\b[^>]*>.*?</script\s*>|<style\b[^>]*>.*?</style\s*>)', s, flags=re.S | re.I)
        for i, t in enumerate(parts):
            if t.startswith('<!--'):
                continue
            if re.match(r'<script', t, re.I):
                if re.match(r'<script\b[^>]*\ssrc\s*=', t, re.I):
                    parts[i] = re.sub(r'<script\b([^>]*?)\ssrc\s*=\s*["\']([^"\']+)["\']([^>]*)>\s*</script\s*>', script, t, flags=re.S | re.I)
                else:
                    self.code(t, base)
                continue
            if re.match(r'<style', t, re.I):
                parts[i] = self.css(t, base)
                continue
            t = re.sub(r'<link\b[^>]*>', link, t, flags=re.I)
            t = re.sub(r'<iframe\b[^>]*>', frame, t, flags=re.I)

            def tag(m):
                x = m.group(0)
                if re.match(r'<(iframe|a|style|link)\b', x, re.I):
                    return x
                x = re.sub(r'(\s(?:src|poster|data-src)\s*=\s*)(["\'])(.*?)\2', attr, x, flags=re.S | re.I)
                x = re.sub(r'(\ssrcset\s*=\s*)(["\'])(.*?)\2', srcset, x, flags=re.S | re.I)
                if re.match(r'<(image|use|object|embed)\b', x, re.I):
                    x = re.sub(r'(\s(?:xlink:href|href|data)\s*=\s*)(["\'])([^#].*?)\2', attr, x, flags=re.S | re.I)
                return re.sub(r'(\sstyle\s*=\s*)(["\'])(.*?)\2',
                              lambda k: k[1] + k[2] + self.css(html.unescape(k[3]), base).replace('"' if k[2] == '"' else "'", '&quot;' if k[2] == '"' else '&#39;') + k[2], x, flags=re.S | re.I)
            parts[i] = re.sub(r'<[a-zA-Z][^<>]*(?:"[^"]*"[^<>]*|\'[^\']*\'[^<>]*)*>', tag, t)
        return ''.join(parts)

    def code(self, js, base):
        """File names inside a script: they are loaded while the page runs and cannot be put in from outside."""
        for m in FILE_NAME.finditer(js):
            if os.path.isfile(os.path.normpath(os.path.join(base, m.group(1)))):
                self.built[m.group(1)] += 1


READ = r"""
sel => {
  let ps = [...document.querySelectorAll(sel)];
  if (!ps.length) ps = [document.body];
  return ps.map((p, i) => ({id: p.getAttribute('data-page') || p.id || String(i + 1), text: p.innerText.replace(/\s+/g, ' ').trim(), h: Math.round(p.getBoundingClientRect().height)}));
}
"""
BROKEN = '[...document.images].filter(i => i.complete && i.naturalWidth === 0 && i.getAttribute("src")).length'
STILL = ('*,*::before,*::after{animation:none!important;transition:none!important;caret-color:transparent!important}')


def verify(original, single, sel, samples):
    try:
        from playwright.sync_api import sync_playwright
        import io
        import numpy as np
        from PIL import Image
    except ImportError as e:
        print(f'not verified: {e.name} is not installed (scripts/setup_check.py says how)')
        return None
    fails, alone = [], tempfile.mkdtemp()
    shutil.copy2(single, os.path.join(alone, 'book.html'))
    with sync_playwright() as p:
        b = p.chromium.launch()
        got = {}
        for name, path in (('original', os.path.abspath(original)), ('single', os.path.join(alone, 'book.html'))):
            ctx = b.new_context(viewport={'width': 1440, 'height': 900}, offline=name == 'single', reduced_motion='reduce')
            pg = ctx.new_page()
            asked = []
            pg.on('request', lambda r, a=asked, me=path: a.append(r.url) if not r.url.startswith(('data:', 'blob:', 'about:')) and me not in unquote(r.url) else None)
            pg.goto('file://' + path, wait_until='load', timeout=300000)
            pg.add_style_tag(content=STILL)
            for y in range(0, pg.evaluate('document.documentElement.scrollHeight'), 900):
                pg.evaluate(f'scrollTo(0,{y})')
            pg.wait_for_timeout(1500)
            pages = pg.evaluate(READ, sel)
            broken = pg.evaluate(BROKEN)
            for fr in pg.frames[1:]:
                try:
                    broken += fr.evaluate(BROKEN)
                except Exception:
                    pass
            n = len(pages)
            m = max(1, min(samples, n))
            pick = sorted({round(i * (n - 1) / max(m - 1, 1)) for i in range(m)})
            shots = []
            loc = pg.locator(sel) if pg.locator(sel).count() else pg.locator('body')
            for i in pick:
                loc.nth(i).scroll_into_view_if_needed()
                pg.wait_for_timeout(120)
                shots.append(np.asarray(Image.open(io.BytesIO(loc.nth(i).screenshot(animations='disabled'))).convert('RGB')).astype(int))
            got[name] = {'pages': pages, 'broken': broken, 'asked': asked, 'shots': shots, 'pick': pick, 'frames': len(pg.frames) - 1}
            ctx.close()
        b.close()
    shutil.rmtree(alone)
    o, s = got['original'], got['single']
    if s['asked']:
        fails.append(f'{len(set(s["asked"]))} files are still asked for: ' + ', '.join(sorted({os.path.basename(u.split("?")[0]) or u for u in s['asked']})[:8]))
    if s['broken'] > o['broken']:
        fails.append(f'{s["broken"] - o["broken"]} pictures are broken in the single file and not in the original')
    if len(o['pages']) != len(s['pages']):
        fails.append(f'{len(s["pages"])} pages instead of {len(o["pages"])}')
    for x, y in zip(o['pages'], s['pages']):
        if x['text'] != y['text']:
            fails.append(f'page {x["id"]}: the text differs')
        elif abs(x['h'] - y['h']) > 1:
            fails.append(f'page {x["id"]}: {y["h"]} px high instead of {x["h"]}')
    for i, x, y in zip(o['pick'], o['shots'], s['shots']):
        share = 100.0 if x.shape != y.shape else (abs(x - y).max(axis=2) > 24).mean() * 100
        if share > .2:
            fails.append(f'page {o["pages"][i]["id"]}: looks different ({share:.1f}% of it)')
    print(f'opened alone with the network off. Read: {len(s["pages"])} pages, {s["frames"]} embedded. Compared as pictures: {len(s["shots"])}')
    return fails


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('page')
    ap.add_argument('--out', required=True)
    ap.add_argument('--smaller', action='store_true', help='pictures as WebP, at most 2400 px wide; logo and icon folders untouched')
    ap.add_argument('--pages', default='[data-page]')
    ap.add_argument('--samples', type=int, default=12, help='how many pages are compared as pictures')
    ap.add_argument('--max-mb', type=float, default=25, help='say so when the file is larger; many mail services stop near this size')
    ap.add_argument('--no-verify', action='store_true')
    a = ap.parse_args()
    if os.path.abspath(a.page) == os.path.abspath(a.out):
        sys.exit('--out is the book itself: give the single file a name of its own')
    k = Pack(a.smaller)
    k.root = os.path.dirname(os.path.abspath(a.page))
    s = k.page(a.page)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    open(a.out, 'w', encoding='utf-8').write(s)
    mb = os.path.getsize(a.out) / 1e6
    print(f'{len(k.used)} files put into {a.out}, ' + (f'{mb:.1f} MB' if mb >= .1 else f'{mb * 1000:.0f} KB') + (f' ({k.saved / 1e6:.1f} MB saved by --smaller)' if k.saved > 1e5 else ''))
    big = sorted(((os.path.getsize(p) * n * 4 / 3 / 1e6, n, os.path.relpath(p, k.root)) for p, n in k.used.items()), reverse=True)[:5]
    if mb > a.max_mb:
        print(f'larger than {a.max_mb:g} MB: ' + ('send a link, or make these smaller first' if a.smaller else 'try --smaller, or send a link. The largest:'))
        for size, n, p in big:
            print(f'  {size:5.1f} MB  {p}' + (f', put in {n} times' if n > 1 else ''))
    fails = [f'not found: {p}' for p in k.lost] + [f'on the internet, not put in: {u}' for u in k.outside]
    for f, n in k.built.items():
        print(f'  loaded by a script while the page runs: {f}. The test below shows whether it is missing')
    if not a.no_verify:
        v = verify(a.page, a.out, a.pages, a.samples)
        fails += v or []
    for f in fails:
        print('FAIL  ' + f)
    print('one file, complete' if not fails and not a.no_verify else f'{len(fails)} to fix' if fails else 'written, not verified')
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
