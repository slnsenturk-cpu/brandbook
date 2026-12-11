#!/usr/bin/env python3
"""Split a guideline PDF into one PNG and one text file per page, plus pages.json.

  pdf_pages.py guideline.pdf --out audit/pages [--dpi 110] [--first 1 --last 40]

Needs poppler (pdftoppm, pdftotext, pdfinfo) on PATH.
pages.json lists each page with its image, text file, word count and the
first line of text, so the auditor can read every page in order and cite it.
"""
import argparse, glob, json, os, shutil, subprocess, sys


def need(tool):
    if not shutil.which(tool):
        sys.exit(f'{tool} not found: install poppler (macOS: brew install poppler; Debian: apt install poppler-utils)')


def page_count(pdf):
    out = subprocess.run(['pdfinfo', pdf], capture_output=True, text=True, check=True).stdout
    for line in out.splitlines():
        if line.startswith('Pages:'):
            return int(line.split()[1])
    sys.exit('could not read page count')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('pdf')
    ap.add_argument('--out', required=True)
    ap.add_argument('--dpi', type=int, default=110)
    ap.add_argument('--first', type=int, default=1)
    ap.add_argument('--last', type=int)
    a = ap.parse_args()
    for t in ('pdftoppm', 'pdftotext', 'pdfinfo'):
        need(t)
    os.makedirs(a.out, exist_ok=True)
    n = page_count(a.pdf)
    last = min(a.last or n, n)
    subprocess.run(['pdftoppm', '-r', str(a.dpi), '-f', str(a.first), '-l', str(last), '-png',
                    a.pdf, os.path.join(a.out, 'page')], check=True)
    pngs = sorted(glob.glob(os.path.join(a.out, 'page-*.png')))
    pages = []
    for i in range(a.first, last + 1):
        txt = os.path.join(a.out, f'page-{i:03d}.txt')
        subprocess.run(['pdftotext', '-layout', '-f', str(i), '-l', str(i), a.pdf, txt], check=True)
        body = open(txt, encoding='utf-8', errors='replace').read()
        first = next((l.strip() for l in body.splitlines() if l.strip()), '')
        img = next((p for p in pngs if p.endswith(f'-{i}.png') or p.endswith(f'-{i:02d}.png') or p.endswith(f'-{i:03d}.png')), None)
        pages.append({'page': i, 'image': img, 'text': txt, 'words': len(body.split()), 'first_line': first[:120]})
    json.dump({'pdf': a.pdf, 'pages_total': n, 'pages': pages}, open(os.path.join(a.out, 'pages.json'), 'w'), indent=1)
    empty = [p['page'] for p in pages if p['words'] == 0]
    print(f'{len(pages)} pages written to {a.out} ({n} in the PDF)')
    if empty:
        print(f'pages with no extractable text (image-only or outlined): {empty}')


if __name__ == '__main__':
    main()
