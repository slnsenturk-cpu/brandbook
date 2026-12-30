#!/usr/bin/env python3
"""List the brand's rules by surface or by word.

  rules.py                     the surfaces and how many rules each has
  rules.py social              every rule for one surface, and the rules that apply everywhere
  rules.py --find "logo"       every rule that holds a word
"""
import collections, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
R = json.load(open(os.path.join(HERE, '..', 'assets', 'rules.json'), encoding='utf-8'))
low = lambda t: str(t).replace('\u0130', 'i').casefold()


def show(r):
    basis = r['basis'] + (f': {r["evidence"]}' if r.get('evidence') else '')
    print(f'- {r["rule"]}  ({basis})')
    if r.get('why'):
        print(f'  {r["whyLabel"]}: {r["why"]}')


def main():
    a = sys.argv[1:]
    if not a:
        for k, n in collections.Counter(s for r in R for s in r['surfaces']).most_common():
            print(f'{n:4d}  {k}')
        return
    if a[0] in ('-h', '--help'):
        print(__doc__)
        return
    if a[0] == '--find':
        if len(a) < 2:
            sys.exit('--find needs a word')
        hits = [r for r in R if low(a[1]) in low(r['rule'] + ' ' + r.get('why', '') + ' ' + r.get('title', ''))]
    else:
        hits = [r for r in R if a[0] in r['surfaces'] or 'common' in r['surfaces']]
        if not any(a[0] in r['surfaces'] for r in R):
            sys.exit(f'no surface is called {a[0]}. Run the script without a word to see the names.')
    if not hits:
        sys.exit('no rule holds that word')
    last = None
    for r in hits:
        if r.get('title') != last:
            last = r.get('title')
            print(f'\n{last or r.get("chapter") or ""}' + (f' (page {r["page"]})' if r.get('page') else ''))
        show(r)


if __name__ == '__main__':
    main()
