#!/usr/bin/env python3
"""Check the composition rules on rendered guideline pages (Playwright, Chromium).

  layout_check.py guidelines.html [--widths 1280 1440 1920] [--brand brand.json] [--json out.json]

Reads the data attributes the page template uses:
  data-page        one page (rules are checked per page)
  data-lead        the lead paragraph            rule 1: at most N lines (brand.json layout.leadMaxLines, default 8)
  data-zone        an area that holds a figure   rule 2: no more than 1/3 of the zone left empty
  data-figure      the figure inside a zone
  data-callout="n" a numbered badge              rule 3: within 80 px of [data-target="n"]
  data-target="n"  what the badge points at
  data-stage       an embedded interface         rule 6: nothing cut, no blank band over 8 px inside its frame
Also: any element overflowing its page horizontally, and text overflowing its box.

Install: pip install playwright && python -m playwright install chromium
"""
import argparse, json, os, sys

JS = r"""
(cfg) => {
  const out = [];
  const pages = [...document.querySelectorAll('[data-page]')];
  const r = el => el.getBoundingClientRect();
  const dist = (a, b) => {
    const dx = Math.max(b.left - a.right, a.left - b.right, 0);
    const dy = Math.max(b.top - a.bottom, a.top - b.bottom, 0);
    return Math.hypot(dx, dy);
  };
  pages.forEach((page, i) => {
    const id = page.getAttribute('data-page') || String(i + 1);
    const pr = r(page);
    const fail = (rule, msg) => out.push({page: id, rule, msg});
    // rule 1: lead length
    page.querySelectorAll('[data-lead]').forEach(el => {
      const lh = parseFloat(getComputedStyle(el).lineHeight) || parseFloat(getComputedStyle(el).fontSize) * 1.4;
      const lines = Math.round(r(el).height / lh);
      if (lines > cfg.leadMax) fail(1, `lead runs ${lines} lines (max ${cfg.leadMax})`);
    });
    // rule 2: figure fills its zone
    page.querySelectorAll('[data-zone]').forEach(zone => {
      const z = r(zone);
      const figs = [...zone.querySelectorAll('[data-figure]')];
      if (!figs.length || z.width * z.height === 0) return;
      const area = figs.reduce((s, f) => { const b = r(f); return s + b.width * b.height; }, 0);
      const empty = 1 - area / (z.width * z.height);
      if (empty > 1 / 3 + 0.01) fail(2, `zone ${zone.getAttribute('data-zone') || ''} is ${Math.round(empty * 100)}% empty`);
    });
    // rule 3: callouts on target
    page.querySelectorAll('[data-callout]').forEach(c => {
      const n = c.getAttribute('data-callout');
      const t = page.querySelector(`[data-target="${n}"]`);
      if (!t) { fail(3, `callout ${n} has no data-target`); return; }
      const d = dist(r(c), r(t));
      if (d > 80) fail(3, `callout ${n} is ${Math.round(d)} px from its target (max 80)`);
    });
    // rule 6: embedded interface shown whole
    page.querySelectorAll('[data-stage]').forEach(st => {
      const frame = st.parentElement, s = r(st), f = r(frame);
      if (s.right > f.right + 1 || s.bottom > f.bottom + 1 || s.left < f.left - 1 || s.top < f.top - 1)
        fail(6, 'embedded interface is cut by its frame');
      const band = Math.max(f.bottom - s.bottom, s.top - f.top, f.right - s.right, s.left - f.left);
      if (band > 8) fail(6, `blank band of ${Math.round(band)} px inside the interface frame`);
    });
    // horizontal overflow of the page
    page.querySelectorAll('*').forEach(el => {
      const b = r(el);
      if (b.width && b.right > pr.right + 1 && getComputedStyle(el).position !== 'fixed')
        fail('overflow', `<${el.tagName.toLowerCase()}${el.className ? '.' + String(el.className).split(' ')[0] : ''}> runs ${Math.round(b.right - pr.right)} px past the page`);
    });
    // text overflowing its box
    page.querySelectorAll('h1,h2,h3,p,li,figcaption,td,th,span,a,button,label').forEach(el => {
      if (el.scrollWidth > el.clientWidth + 1 && getComputedStyle(el).overflow !== 'visible')
        fail('text', `text cut in <${el.tagName.toLowerCase()}>: "${el.textContent.trim().slice(0, 40)}"`);
    });
  });
  return {pages: pages.length, failures: out};
}
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('html')
    ap.add_argument('--widths', nargs='*', type=int, default=[1280, 1440, 1920])
    ap.add_argument('--brand')
    ap.add_argument('--json')
    a = ap.parse_args()
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        sys.exit('playwright is not installed: pip install playwright && python -m playwright install chromium')
    lead_max = 8
    if a.brand:
        lead_max = json.load(open(a.brand, encoding='utf-8')).get('layout', {}).get('leadMaxLines', 8)
    url = 'file://' + os.path.abspath(a.html)
    report, total = {}, 0
    with sync_playwright() as p:
        b = p.chromium.launch()
        for w in a.widths:
            pg = b.new_page(viewport={'width': w, 'height': 900})
            pg.goto(url, wait_until='networkidle')
            pg.evaluate('document.fonts && document.fonts.ready')
            res = pg.evaluate(JS, {'leadMax': lead_max})
            report[w] = res
            total += len(res['failures'])
            print(f"\n{w} px: {res['pages']} pages, {len(res['failures'])} failures")
            for f in res['failures']:
                print(f"  page {f['page']:<6} rule {f['rule']:<8} {f['msg']}")
            pg.close()
        b.close()
    if a.json:
        json.dump(report, open(a.json, 'w', encoding='utf-8'), indent=1)
    sys.exit(1 if total else 0)


if __name__ == '__main__':
    main()
