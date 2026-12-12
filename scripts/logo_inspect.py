#!/usr/bin/env python3
"""Inspect logo SVG files without changing them.

For every .svg in a folder (or a single file) reports: viewBox, aspect ratio,
fill and stroke colors used, and warnings that matter for a brand book:
embedded raster images, live <text> (fonts not outlined), transforms on the
root group, strokes that will scale, and missing viewBox.

  logo_inspect.py <folder-or-file> [--json out.json] [--heights 16 24 32 40 48 60 72] [--measure]

--measure also reports the typical stroke weight of the mark and of the
letters, each as a share of its own height (2 x ink area / ink boundary), for
the direction options to compare icon sets against.

--heights prints, for each whole-pixel height, the width the logo renders at
and the nearest whole-pixel height whose width is also a whole pixel, so the
book can state sizes in whole pixels only.
"""
import argparse, json, os, re, sys
import xml.etree.ElementTree as ET

HEX = re.compile(r'#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b')


def local(tag):
    return tag.split('}', 1)[-1]


def colors(root):
    found = set()
    for el in root.iter():
        for attr in ('fill', 'stroke', 'stop-color'):
            v = el.get(attr)
            if v:
                found.update(m.upper() for m in HEX.findall(v))
        style = el.get('style')
        if style:
            found.update(m.upper() for m in HEX.findall(style))
        if local(el.tag) == 'style' and el.text:
            found.update(m.upper() for m in HEX.findall(el.text))
    return sorted(found)


def inspect(path, heights):
    out = {'file': path, 'warnings': []}
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as e:
        out['warnings'].append(f'not well-formed XML: {e}')
        return out
    vb = root.get('viewBox')
    if vb:
        x, y, w, h = (float(v) for v in re.split(r'[\s,]+', vb.strip()))
        out['viewBox'] = [x, y, w, h]
        out['aspect'] = round(w / h, 5) if h else None
    else:
        out['warnings'].append('no viewBox: the logo will not scale predictably')
        w = h = None
    out['colors'] = colors(root)
    tags = [local(e.tag) for e in root.iter()]
    if 'image' in tags:
        out['warnings'].append('contains an embedded raster <image>: deliver a pure vector file')
    if 'text' in tags:
        out['warnings'].append('contains live <text>: outline the letters so the font is not needed')
    if any(e.get('stroke') not in (None, 'none') for e in root.iter()):
        out['warnings'].append('uses strokes: check they scale with the logo (vector-effect, or expand strokes)')
    for child in list(root):
        if child.get('transform'):
            out['warnings'].append('top-level transform present: fine, but measure from the rendered box, not the path data')
            break
    if w and h and heights:
        rows = []
        for ph in heights:
            pw = ph * w / h
            rows.append({'height_px': ph, 'width_px': round(pw, 3), 'whole': abs(pw - round(pw)) < 0.001})
        out['sizes'] = rows
        whole = [hh for hh in range(8, 401) if abs(hh * w / h - round(hh * w / h)) < 0.001]
        out['whole_pixel_heights'] = whole[:40]
    return out


def render_alpha(path, height=600):
    from playwright.sync_api import sync_playwright
    import numpy as np, io
    from PIL import Image
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={'width': 6000, 'height': height + 20})
        import tempfile
        tmp = tempfile.NamedTemporaryFile('w', suffix='.html', delete=False)
        tmp.write(f'<html><body style="margin:0;background:transparent"><img id="l" src="file://{os.path.abspath(path)}" style="height:{height}px;width:auto;display:block"></body></html>')
        tmp.close()
        pg.goto('file://' + tmp.name)
        pg.wait_for_function('document.getElementById("l").complete && document.getElementById("l").naturalWidth > 0')
        png = pg.locator('#l').screenshot(omit_background=True)
        b.close()
        os.unlink(tmp.name)
    im = Image.open(io.BytesIO(png)).convert('RGBA')
    return np.array(im)[:, :, 3] > 40


def runs(profile):
    """(start, end) of consecutive True runs."""
    out, start = [], None
    for i, v in enumerate(list(profile) + [False]):
        if v and start is None:
            start = i
        elif not v and start is not None:
            out.append((start, i))
            start = None
    return out


def stroke(m):
    """Typical stroke width in px: 2 x ink area / ink boundary."""
    import numpy as np
    if not m.any():
        return 0
    pad = np.pad(m, 1)
    inner = pad[1:-1, 1:-1] & pad[:-2, 1:-1] & pad[2:, 1:-1] & pad[1:-1, :-2] & pad[1:-1, 2:]
    edge = int((m & ~inner).sum())
    return 2 * int(m.sum()) / edge if edge else 0


def measure(path):
    import numpy as np
    a = render_alpha(path)
    ys, xs = np.where(a)
    if not len(xs):
        return None
    a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h, w = a.shape
    horizontal = w > h * 1.6
    prof = a.any(axis=0) if horizontal else a.any(axis=1)
    parts = runs(prof)
    if len(parts) < 2:
        return {'form': 'single', 'w_h': round(w / h, 3), 'stroke_over_height': round(float(stroke(a) / h), 3)}
    gaps = [(parts[i + 1][0] - parts[i][1], i) for i in range(len(parts) - 1)]
    g, i = max(gaps)
    first = a[:, :parts[i][1]] if horizontal else a[:parts[i][1], :]
    second = a[:, parts[i + 1][0]:] if horizontal else a[parts[i + 1][0]:, :]
    def ink_h(m):
        r = np.where(m.any(axis=1))[0]
        return (r.max() - r.min() + 1) if len(r) else 0
    letters = ink_h(second) if horizontal else ink_h(second)
    mark = ink_h(first)
    return {'form': 'horizontal' if horizontal else 'stacked', 'w_h': round(w / h, 3),
            'gap_over_letters': round(float(g / letters), 3) if letters else None,
            'mark_over_letters': round(float(mark / letters), 3) if letters else None,
            'mark_stroke_over_mark': round(float(stroke(first) / mark), 3) if mark else None,
            'letter_stroke_over_letters': round(float(stroke(second) / letters), 3) if letters else None}


def compare(measured):
    import collections
    groups = collections.defaultdict(list)
    for f, m in measured.items():
        if m and m.get('form') != 'single':
            key = re.sub(r'(?i)[-_ ]?(dark|white|whte|light|black)[-_ ]?(bg)?', '', os.path.basename(f))
            groups[key].append((f, m))
    warnings = []
    for key, items in groups.items():
        for field in ('gap_over_letters', 'mark_over_letters', 'w_h'):
            vals = [m[field] for _, m in items if m.get(field)]
            if len(vals) > 1 and (max(vals) - min(vals)) / max(vals) > 0.03:
                warnings.append(f'{key}: {field} differs across grounds: ' + ', '.join(f'{os.path.basename(f)} {m[field]}' for f, m in items))
    return warnings


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('target')
    ap.add_argument('--json')
    ap.add_argument('--heights', nargs='*', type=int, default=[16, 24, 32, 40, 48, 60, 72])
    ap.add_argument('--measure', action='store_true', help='render and measure gap and mark size; compare grounds')
    a = ap.parse_args()
    files = []
    if os.path.isdir(a.target):
        for r, d, fs in os.walk(a.target):
            d[:] = [x for x in d if x != '_superseded']
            files += [os.path.join(r, f) for f in sorted(fs) if f.lower().endswith('.svg')]
    else:
        files = [a.target]
    if not files:
        sys.exit('no .svg files found')
    others = []
    if os.path.isdir(a.target):
        for r, d, fs in os.walk(a.target):
            others += [f for f in fs if f.lower().endswith(('.png', '.jpg', '.jpeg', '.pdf', '.eps', '.ai'))]
    results = [inspect(f, a.heights) for f in files]
    report = {'svg_files': results, 'other_files': sorted(others)}
    if a.measure:
        measured = {r['file']: measure(r['file']) for r in results}
        for r in results:
            r['measured'] = measured[r['file']]
        report['ground_mismatches'] = compare(measured)
    if a.json:
        json.dump(report, open(a.json, 'w', encoding='utf-8'), indent=1)
    for r in results:
        print(f"\n{r['file']}")
        if 'viewBox' in r:
            print(f"  viewBox {r['viewBox']}  aspect {r['aspect']}")
        print(f"  colors {', '.join(r.get('colors', [])) or 'none found (currentColor or default black)'}")
        for s in r.get('sizes', []):
            print(f"  {s['height_px']:>4} px high -> {s['width_px']:>9} px wide{'' if s['whole'] else '   (not whole)'}")
        if r.get('whole_pixel_heights'):
            print(f"  heights with whole-pixel widths: {r['whole_pixel_heights'][:12]}")
        if r.get('measured'):
            print(f"  measured {r['measured']}")
        for w in r['warnings']:
            print(f"  ! {w}")
    print(f"\n{len(results)} SVG files; {len(others)} other logo files")
    for w in report.get('ground_mismatches', []):
        print(f"! {w}")


if __name__ == '__main__':
    main()
