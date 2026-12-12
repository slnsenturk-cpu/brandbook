#!/usr/bin/env python3
"""Place the real logo file onto a generated mockup scene. The logo is never generated.

  place_logo.py scene.png logo.svg --corners "x1,y1 x2,y2 x3,y3 x4,y4" --out mockup.png
                [--fit contain|fill] [--margin 0.1] [--blend normal|multiply] [--opacity 1]

corners: the four corners of the surface in the scene (top-left, top-right,
bottom-right, bottom-left), in scene pixels. Look at the scene and read them off.
The logo keeps its proportions (contain, default) and sits centered inside the
surface with a margin; only a perspective transform is applied, so the drawing,
colors and letterforms of the logo are unchanged.

SVG logos are rendered with Playwright (Chromium) at high resolution; PNG logos
are used as they are. A sidecar .json records the scene, the logo file and its
SHA-256, so the book can show the logo came from the source files.
"""
import argparse, hashlib, json, os, sys, tempfile
import cv2
import numpy as np


def render_svg(path, height=1600):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        sys.exit('playwright is needed for SVG logos: pip install playwright && python -m playwright install chromium')
    svg = open(path, encoding='utf-8').read()
    html = ('<html><body style="margin:0;background:transparent">'
            f'<img id="l" src="file://{os.path.abspath(path)}" style="height:{height}px;width:auto;display:block"></body></html>')
    tmp = tempfile.NamedTemporaryFile('w', suffix='.html', delete=False)
    tmp.write(html)
    tmp.close()
    out = tmp.name + '.png'
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={'width': 4000, 'height': height})
        pg.goto('file://' + tmp.name)
        pg.wait_for_function('document.getElementById("l").complete')
        pg.locator('#l').screenshot(path=out, omit_background=True)
        b.close()
    os.unlink(tmp.name)
    img = cv2.imread(out, cv2.IMREAD_UNCHANGED)
    os.unlink(out)
    return img


def load_logo(path):
    if path.lower().endswith('.svg'):
        img = render_svg(path)
    else:
        img = cv2.imread(path, cv2.IMREAD_UNCHANGED)
    if img is None:
        sys.exit(f'cannot read {path}')
    if img.ndim == 2:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    if img.shape[2] == 3:  # fully opaque image saved without alpha
        img = np.dstack([img, np.full(img.shape[:2], 255, np.uint8)])
    return img


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('scene')
    ap.add_argument('logo')
    ap.add_argument('--corners', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--fit', choices=['contain', 'fill'], default='contain')
    ap.add_argument('--margin', type=float, default=0.12, help='fraction of the surface kept clear on each side')
    ap.add_argument('--blend', choices=['normal', 'multiply'], default='normal')
    ap.add_argument('--opacity', type=float, default=1.0)
    a = ap.parse_args()

    scene = cv2.imread(a.scene, cv2.IMREAD_COLOR)
    if scene is None:
        sys.exit(f'cannot read {a.scene}')
    dst = np.array([[float(v) for v in pt.split(',')] for pt in a.corners.split()], np.float32)
    if dst.shape != (4, 2):
        sys.exit('give four corners: "x1,y1 x2,y2 x3,y3 x4,y4" (top-left, top-right, bottom-right, bottom-left)')
    logo = load_logo(a.logo)
    lh, lw = logo.shape[:2]

    # the surface as a flat rectangle, sized from its average edge lengths
    sw = int((np.linalg.norm(dst[1] - dst[0]) + np.linalg.norm(dst[2] - dst[3])) / 2 * 4)
    sh = int((np.linalg.norm(dst[3] - dst[0]) + np.linalg.norm(dst[2] - dst[1])) / 2 * 4)
    flat = np.zeros((sh, sw, 4), np.uint8)
    mx, my = int(sw * a.margin), int(sh * a.margin)
    bw, bh = sw - 2 * mx, sh - 2 * my
    if a.fit == 'contain':
        s = min(bw / lw, bh / lh)
        nw, nh = max(1, int(lw * s)), max(1, int(lh * s))
    else:
        nw, nh = bw, bh
    resized = cv2.resize(logo, (nw, nh), interpolation=cv2.INTER_AREA)
    x0, y0 = (sw - nw) // 2, (sh - nh) // 2
    flat[y0:y0 + nh, x0:x0 + nw] = resized

    src = np.array([[0, 0], [sw, 0], [sw, sh], [0, sh]], np.float32)
    M = cv2.getPerspectiveTransform(src, dst)
    H, W = scene.shape[:2]
    warped = cv2.warpPerspective(flat, M, (W, H), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0, 0))
    alpha = (warped[:, :, 3:4].astype(np.float32) / 255.0) * a.opacity
    fg = warped[:, :, :3].astype(np.float32)
    bg = scene.astype(np.float32)
    if a.blend == 'multiply':
        fg = fg * bg / 255.0
    out = (fg * alpha + bg * (1 - alpha)).clip(0, 255).astype(np.uint8)
    cv2.imwrite(a.out, out)

    meta = {'scene': a.scene, 'logo': a.logo, 'logo_sha256': hashlib.sha256(open(a.logo, 'rb').read()).hexdigest(),
            'corners': dst.tolist(), 'fit': a.fit, 'blend': a.blend, 'label': 'MOCKUP · GENERATED SCENE'}
    json.dump(meta, open(os.path.splitext(a.out)[0] + '.json', 'w', encoding='utf-8'), indent=1)
    print(f'wrote {a.out}')


if __name__ == '__main__':
    main()
