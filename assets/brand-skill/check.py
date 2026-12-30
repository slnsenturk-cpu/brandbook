#!/usr/bin/env python3
"""Check a finished piece against the brand's values: colors, fonts, words and motion.

  check.py page.html style.css post.svg text.md

Reads what is written in the file (HTML, CSS, SVG, Markdown, plain text) and names what is not in
assets/brand.json, with its line. It does not render: sizes, spacing, contrast and the layout itself
are yours to look at, and pictures, .pptx, .docx and .pdf files are not read. Needs nothing installed.
Exit 0: nothing found. Exit 1: something to fix. Exit 2: no file it can read.
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
B = json.load(open(os.path.join(HERE, '..', 'assets', 'brand.json'), encoding='utf-8'))
TEXT = ('.html', '.htm', '.css', '.svg', '.md', '.txt', '.js', '.jsx', '.ts', '.tsx', '.vue')
GENERIC = {'serif', 'sans-serif', 'monospace', 'system-ui', 'ui-monospace', 'ui-sans-serif', 'inherit', 'initial', 'unset', '-apple-system',
           'segoe ui', 'arial', 'helvetica', 'roboto', 'menlo', 'consolas', 'blinkmacsystemfont', 'helvetica neue'}
EASE = {'ease': '.25,.1,.25,1', 'ease-in': '.42,0,1,1', 'ease-out': '0,0,.58,1', 'ease-in-out': '.42,0,.58,1'}


def hexes(x):
    return {h.upper() for h in re.findall(r'#[0-9A-Fa-f]{6}\b', json.dumps(x))}


def long_hex(h):
    return ('#' + ''.join(c * 2 for c in h[1:]) if len(h) == 4 else h).upper()


def curve(v):
    v = EASE.get(v, v.replace('cubic-bezier(', '').rstrip(')'))
    try:
        return tuple(round(float(n), 3) for n in v.split(','))
    except ValueError:
        return None


def motion():
    t = (B.get('motion') or {}).get('tokens') or {}
    v = [str(x) for x in t.values()] if isinstance(t, dict) else [str(x.get('value', '')) for x in t if isinstance(x, dict)]
    ms = {float(n) * (1 if u == 'ms' else 1000) for s in v for n, u in re.findall(r'^\s*([\d.]+)(ms|s)\s*$', s)}
    return ms, {curve(s.replace(' ', '')) for s in v if 'bezier' in s or s in EASE}


def main():
    files = [f for f in sys.argv[1:] if f.lower().endswith(TEXT)]
    if '-h' in sys.argv or '--help' in sys.argv:
        print(__doc__)
        return
    if not files:
        print('no file this script can read: ' + ', '.join(TEXT))
        sys.exit(2)
    colors = hexes(B.get('color', {})) | {'#FFFFFF', '#000000'}
    faces = {str(f.get('name', '')).lower() for f in (B.get('type') or {}).get('faces', []) if f.get('name')}
    never = [(w if isinstance(w, str) else w.get('word', ''), '' if isinstance(w, str) else w.get('why', ''))
             for w in ((B.get('voice') or {}).get('words') or {}).get('never', [])]
    ms, curves = motion()
    n = 0
    for path in files:
        code = not path.lower().endswith(('.md', '.txt'))
        for i, line in enumerate(open(path, encoding='utf-8', errors='replace').read().split('\n'), 1):
            out = []
            if len(colors) > 2:
                out += [f'color {h} is not in the palette' for h in dict.fromkeys(re.findall(r'(?<![\w&/])#(?:[0-9A-Fa-f]{6}|[0-9A-Fa-f]{3})\b(?![\w-])', line))
                        if code and long_hex(h) not in colors]
            for m in re.finditer(r'font-family\s*[:=]\s*["\']?([^;"\'}>]+)', line) if faces else []:
                first = m.group(1).split(',')[0].strip(' "\'').lower()
                if first and first not in GENERIC and not first.startswith('var(') and first not in faces and not any(first.startswith(f) for f in faces):
                    out.append(f'font "{first}" is not a brand font')
            for w, why in never:
                if w and re.search(r'(?<![\w-])' + re.escape(w), re.sub(r'<[^>]*>', ' ', line), re.I):
                    out.append(f'"{w}" is a word the brand never uses' + (f': {why}' if why else ''))
            if re.search(r'transition|animation', line):
                out += [f'duration {a}{u} is not a motion value' for a, u in re.findall(r'(?<![\w.#-])([\d.]+)(ms|s)\b', line)
                        if ms and float(a) and float(a) * (1 if u == 'ms' else 1000) not in ms]
                out += [f'{c} is not a motion curve of the brand' for c in re.findall(r'cubic-bezier\([^)]*\)|(?<![\w-])ease(?:-in-out|-in|-out)?(?![\w-])', line)
                        if curves and curve(c.replace(' ', '')) not in curves]
            for o in out:
                n += 1
                print(f'{path}:{i}  {o}')
    print(f'{n} to fix' if n else 'nothing found', f'in {len(files)} files. Now render the work and look at it.')
    sys.exit(1 if n else 0)


if __name__ == '__main__':
    main()
