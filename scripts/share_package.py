#!/usr/bin/env python3
"""Package an HTML guideline so it opens anywhere, then prove it.

  share_package.py guidelines.html --out guidelines-share.zip [--name brand-guidelines] [--no-verify]

An HTML book loads its images, fonts, logos and embedded pages from folders beside
it. Sent alone, it opens with every picture missing. This script:

1. follows every reference from the page: src, href, poster, srcset, CSS url(),
   and any file name written in HTML, CSS or JS (so pages that build paths in a
   script are covered), recursively through embedded pages and stylesheets;
   Names that only appear in visible text (a caption that names brand.json) are not
   loads and are left out.
2. copies only those files, with their relative paths, into one folder, plus a
   README.txt; build scripts (.mjs), the PDF and original downloads (reference/source/) stay out;
3. zips it, unzips the zip somewhere else, opens the page in Chromium, scrolls
   it, and reports every file that failed to load, in the page and in each
   embedded page. Exit 1 if anything is missing.
"""
import argparse, os, re, shutil, sys, tempfile, zipfile

ATTR = re.compile(r'''(?:src|href|poster|data-src)\s*=\s*["']([^"'#?]+)|url\(\s*["']?([^"')#?]+)''')
SRCSET = re.compile(r'srcset\s*=\s*["\']([^"\']+)')
TOKEN = re.compile(r'[\w./@%-]+\.(?:png|jpe?g|webp|gif|svg|mp4|webm|mp3|woff2?|ttf|otf|css|js|html|json)\b')
TEXT = ('.html', '.htm', '.css', '.js', '.svg')
SKIP_EXT = ('.mjs', '.pdf', '.zip', '.psd', '.ai', '.sketch', '.fig')
SKIP_DIRS = ('reference/source/', '_superseded/', 'check/', 'node_modules/', '.git/')


def collect(entry):
    root = os.path.dirname(os.path.abspath(entry))
    start = os.path.relpath(os.path.abspath(entry), root)
    seen, queue = set(), [start]
    while queue:
        f = queue.pop()
        if f in seen:
            continue
        seen.add(f)
        if not f.lower().endswith(TEXT):
            continue
        s = open(os.path.join(root, f), encoding='utf-8', errors='replace').read()
        refs = [m.group(1) or m.group(2) for m in ATTR.finditer(s)]
        for m in SRCSET.finditer(s):
            refs += [part.strip().split(' ')[0] for part in m.group(1).split(',')]
        # file names written in code: a .js file, or the <script> blocks of a page.
        # Names in visible text (a caption naming brand.json) are not loads.
        code = s if f.lower().endswith('.js') else ' '.join(re.findall(r'<script[^>]*>(.*?)</script>', s, re.S))
        refs += TOKEN.findall(code)
        base = os.path.dirname(f)
        for r in refs:
            if not r or r.startswith(('http:', 'https:', 'data:', 'mailto:', '//', 'javascript:', 'blob:')) or '${' in r:
                continue
            p = os.path.normpath(os.path.join(base, r))
            if p.startswith('..') or p.lower().endswith(SKIP_EXT) or any(d in p + '/' for d in SKIP_DIRS):
                continue
            if os.path.isfile(os.path.join(root, p)) and p not in seen:
                queue.append(p)
    return root, start, sorted(seen)


def verify(folder, page):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print('not verified: playwright is not installed (pip install playwright && python -m playwright install chromium)')
        return None
    failed, broken = set(), 0
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={'width': 1440, 'height': 900})
        pg.on('requestfailed', lambda r: failed.add(r.url.split(folder)[-1]))
        pg.goto('file://' + os.path.join(folder, page), wait_until='load', timeout=180000)
        h = pg.evaluate('document.body.scrollHeight')
        for y in range(0, h, 800):
            pg.evaluate(f'window.scrollTo(0,{y})')
            pg.wait_for_timeout(30)
        pg.wait_for_timeout(2000)
        js = '[...document.images].filter(i=>i.complete&&i.naturalWidth===0).length'
        broken = pg.evaluate(js)
        frames = pg.frames[1:]
        for fr in frames:
            try:
                broken += fr.evaluate(js)
            except Exception:
                pass
        b.close()
    print(f'verified: {len(frames)} embedded pages, {broken} broken images, {len(failed)} failed loads')
    for u in sorted(failed):
        print(f'  missing {u}')
    return not failed and not broken


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('page')
    ap.add_argument('--out', default='guidelines-share.zip')
    ap.add_argument('--name', default='brand-guidelines')
    ap.add_argument('--no-verify', action='store_true')
    a = ap.parse_args()
    root, start, files = collect(a.page)
    work = tempfile.mkdtemp()
    dest = os.path.join(work, a.name)
    for f in files:
        os.makedirs(os.path.join(dest, os.path.dirname(f)), exist_ok=True)
        shutil.copy2(os.path.join(root, f), os.path.join(dest, f))
    with open(os.path.join(dest, 'README.txt'), 'w') as fh:
        fh.write(f'Unzip, then open {start} in Chrome or Safari.\n'
                 f'Keep the folders next to {start}: the images and motion examples load from them.\n')
    size = sum(os.path.getsize(os.path.join(dest, f)) for f in files)
    with zipfile.ZipFile(a.out, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for r, _, fs in os.walk(dest):
            for f in fs:
                full = os.path.join(r, f)
                z.write(full, os.path.relpath(full, work))
    shutil.rmtree(work)
    print(f'{len(files)} files, {size / 1e6:.1f} MB unpacked, {os.path.getsize(a.out) / 1e6:.1f} MB zip: {a.out}')
    if a.no_verify:
        print('not verified (--no-verify)')
        return
    check = tempfile.mkdtemp()
    zipfile.ZipFile(a.out).extractall(check)
    ok = verify(os.path.join(check, a.name), start)
    shutil.rmtree(check)
    sys.exit(0 if ok in (True, None) else 1)


if __name__ == '__main__':
    main()
