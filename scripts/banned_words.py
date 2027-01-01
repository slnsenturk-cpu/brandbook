#!/usr/bin/env python3
"""Find words and phrases the brand never uses, in HTML, Markdown or text files.

  banned_words.py --brand brand.json <files...>
  banned_words.py --words "revolutionary" "game-changing" --dash <files...>

Reads voice.words.never from brand.json (strings, or {"word": ..., "why": ...}).
Approved wording is never flagged: any phrase in voice.publishedClaims, voice.lines,
voice.tagline, voice.signatures or voice.approvedLines is masked before matching,
so a never-word such as "zero water" does not catch an approved "Zero water waste".
Also reads names from brand.json: the spellings in "not" of each product or sub-brand, matched with their
capitals, and never inside the right spelling.
--dash also flags em dashes. Matches are ignored inside elements marked as
allowed quotations: any element with data-allow-banned (the never list itself,
wrong-use captions, conflict entries). Exit 1 when anything is found.
"""
import argparse, html, json, re, sys
from html.parser import HTMLParser

EM_DASH = '\u2014'


class Visible(HTMLParser):
    """Collect visible text with line numbers, skipping script/style and data-allow-banned subtrees."""
    VOID = {'br', 'img', 'hr', 'meta', 'link', 'input', 'source', 'area', 'col', 'embed', 'wbr', 'base', 'track', 'param'}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.chunks = [], []

    def handle_starttag(self, tag, attrs):
        if tag in self.VOID:
            return
        skip = tag in ('script', 'style') or any(k == 'data-allow-banned' for k, _ in attrs)
        self.stack.append(skip or (self.stack[-1] if self.stack else False))

    def handle_endtag(self, tag):
        if tag not in self.VOID and self.stack:
            self.stack.pop()

    def handle_data(self, data):
        if not (self.stack and self.stack[-1]):
            self.chunks.append((self.getpos()[0], data))


def strings(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for v in x.values():
            yield from strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from strings(v)


def approved_from_brand(path):
    v = json.load(open(path, encoding='utf-8')).get('voice', {})
    phrases = set()
    for k in ('publishedClaims', 'lines', 'tagline', 'supporting', 'signatures', 'approvedLines', 'water'):
        for s in strings(v.get(k)):
            for part in re.split(r'[.\u201c\u201d"]+', s):
                part = part.strip()
                if 3 <= len(part.split()) <= 12:
                    phrases.add(part)
    return sorted(phrases, key=len, reverse=True)


def words_from_brand(path):
    d = json.load(open(path, encoding='utf-8'))
    never = d.get('voice', {}).get('words', {}).get('never', [])
    return [w['word'] if isinstance(w, dict) else w for w in never]


def names_from_brand(path):
    """(wrong spellings, right spellings) of products and sub-brands."""
    n = [x for x in json.load(open(path, encoding='utf-8')).get('names') or [] if isinstance(x, dict)]
    return [w for x in n for w in x.get('not') or []], sorted({x.get(k) for x in n for k in ('name', 'written') if x.get(k)}, key=len, reverse=True)


def scan(path, words, dash, approved=(), names=((), ())):
    text = open(path, encoding='utf-8', errors='replace').read()
    if path.lower().endswith(('.html', '.htm')):
        p = Visible()
        p.feed(text)
        chunks = p.chunks
    else:
        chunks = [(i + 1, line) for i, line in enumerate(text.splitlines())]
    hits = []
    pats = [(w, re.compile(r'(?<![\w-])' + re.escape(w) + r'(?![\w-])', re.I)) for w in words]
    pats += [(w, re.compile(r'(?<![\w-])' + re.escape(w) + r'(?![\w-])')) for w in names[0]]
    masks = [re.compile(re.escape(a), re.I) for a in approved] + [re.compile(re.escape(n)) for n in names[1]]
    for line, chunk in chunks:
        for rx in masks:
            chunk = rx.sub(lambda m: '\u2591' * len(m.group()), chunk)
        for w, rx in pats:
            for m in rx.finditer(chunk):
                ctx = chunk[max(0, m.start() - 30):m.end() + 30].replace('\n', ' ').strip()
                hits.append((path, line, w, ctx))
        if dash and EM_DASH in chunk:
            i = chunk.index(EM_DASH)
            hits.append((path, line, 'em dash', chunk[max(0, i - 30):i + 30].replace('\n', ' ').strip()))
    return hits


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('files', nargs='+')
    ap.add_argument('--brand')
    ap.add_argument('--words', nargs='*', default=[])
    ap.add_argument('--dash', action='store_true')
    a = ap.parse_args()
    words = list(a.words) + (words_from_brand(a.brand) if a.brand else [])
    names = names_from_brand(a.brand) if a.brand else ([], [])
    if not words and not names[0] and not a.dash:
        ap.error('no words given: use --brand brand.json, --words or --dash')
    approved = approved_from_brand(a.brand) if a.brand else []
    hits = [h for f in a.files for h in scan(f, words, a.dash, approved, names)]
    for f, line, w, ctx in hits:
        print(f'{f}:{line}  "{w}"  ...{html.unescape(ctx)}...')
    print(f'{len(hits)} found in {len(a.files)} files')
    sys.exit(1 if hits else 0)


if __name__ == '__main__':
    main()
