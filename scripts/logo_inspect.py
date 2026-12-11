#!/usr/bin/env python3
"""Inspect logo SVG files without changing them.

For every .svg in a folder (or a single file) reports: viewBox, aspect ratio,
fill and stroke colors used, and warnings that matter for a brand book:
embedded raster images, live <text> (fonts not outlined), transforms on the
root group, strokes that will scale, and missing viewBox.

  logo_inspect.py <folder-or-file> [--json out.json] [--heights 16 24 32 40 48 60 72]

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


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('target')
    ap.add_argument('--json')
    ap.add_argument('--heights', nargs='*', type=int, default=[16, 24, 32, 40, 48, 60, 72])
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
        for w in r['warnings']:
            print(f"  ! {w}")
    print(f"\n{len(results)} SVG files; {len(others)} other logo files")


if __name__ == '__main__':
    main()
