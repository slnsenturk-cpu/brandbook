#!/usr/bin/env python3
"""Record and verify SHA-256 checksums of source files (normally the logo folder).

  checksums.py create <folder> [--out FILE]   write FILE (default <folder>/CHECKSUMS.txt)
  checksums.py verify <folder> [--file FILE]  compare; exit 1 if anything changed, was added or removed

Files inside a folder named _superseded and the checksum file itself are ignored.
"""
import argparse, hashlib, os, sys


def walk(folder, skip):
    for root, dirs, files in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if d != '_superseded' and not d.startswith('.'))
        for f in sorted(files):
            p = os.path.join(root, f)
            if f.startswith('.') or os.path.abspath(p) == os.path.abspath(skip):
                continue
            yield os.path.relpath(p, folder), p


def digest(p):
    h = hashlib.sha256()
    with open(p, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b''):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('mode', choices=['create', 'verify'])
    ap.add_argument('folder')
    ap.add_argument('--out')
    ap.add_argument('--file')
    a = ap.parse_args()
    path = a.out or a.file or os.path.join(a.folder, 'CHECKSUMS.txt')

    current = {rel: digest(p) for rel, p in walk(a.folder, path)}
    if a.mode == 'create':
        with open(path, 'w', encoding='utf-8') as fh:
            for rel, d in current.items():
                fh.write(f'{d}  {rel}\n')
        print(f'{len(current)} files recorded in {path}')
        return

    recorded = {}
    for line in open(path, encoding='utf-8'):
        if line.strip():
            d, rel = line.rstrip('\n').split('  ', 1)
            recorded[rel] = d
    changed = [r for r in recorded if r in current and current[r] != recorded[r]]
    missing = [r for r in recorded if r not in current]
    added = [r for r in current if r not in recorded]
    ok = len(recorded) - len(changed) - len(missing)
    print(f'{ok} of {len(recorded)} files unchanged')
    for label, items in (('CHANGED', changed), ('MISSING', missing), ('NEW', added)):
        for r in items:
            print(f'{label}  {r}')
    sys.exit(1 if changed or missing else 0)


if __name__ == '__main__':
    main()
