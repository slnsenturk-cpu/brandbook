#!/usr/bin/env python3
"""Measure a film: a reference somebody admires, or a finished one before it goes out.

  film_check.py beats reference.mp4 --out film/reference
  film_check.py check film.mp4 --brand brand.json [--format reels] [--captions film.vtt] [--out check/film]

beats   cuts a reference into its shots and writes beats.md (each shot with its start and length, how the rhythm runs,
        how loud it is) and beats.png (one frame of every shot). It measures an edit so that it can be talked about in
        numbers. It is measured, not copied: take the rhythm, never the pictures, the words or the music.
check   compares a finished film with film in brand.json, or with the defaults named below when the record is silent:
  size       the picture has the size of its format, and the film is not longer than the format allows
  captions   a film with sound has a caption file (.srt or .vtt; WCAG 2.2, 1.2.2). At most 2 lines of 42 characters,
             17 characters a second, each on screen for 5/6 s to 7 s (Netflix Timed Text Style Guide, general and
             language pages; other languages have other numbers). --no-speech for a film with music only
  loudness   integrated loudness and true peak against film.loudness (measured as EBU R 128 describes). With no target
             on record it is reported, not judged: broadcasters and platforms each ask for their own
  flashes    more than three flashes in a second over a ninth of the picture (WCAG 2.2, 2.3.1, its general flash and
             area; an approximation, no replacement for the test a broadcaster asks for)
  first      the first half second is not black or empty: in a feed it is all most people see
  sheet.png  frames in order, the first and the last among them, with the format's safe area drawn in. Look at it:
             text and logo inside the line, nothing cut, nothing on a face, the end card long enough to read
Not measured: what the film says, whether the captions match the words spoken, text that is too small. The cards
(title, name, end) are templates: check their text with template_check.py before they are filmed.
Needs ffmpeg. Exit 0: no failures. Exit 1: failures. Exit 2: the file could not be read.
"""
import argparse, json, os, re, shutil, subprocess, sys

CAPTIONS = {'maxLines': 2, 'maxChars': 42, 'maxPerSecond': 17, 'minSeconds': .833, 'maxSeconds': 7}


def probe(f):
    r = subprocess.run(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', f], capture_output=True, text=True)
    if r.returncode:
        print(f'NOT READ  {f}: {r.stderr.strip().splitlines()[-1] if r.stderr.strip() else "no film"}')
        sys.exit(2)
    d = json.loads(r.stdout)
    v = next((s for s in d['streams'] if s['codec_type'] == 'video' and not (s.get('disposition') or {}).get('attached_pic')), None)
    if not v:
        print(f'NOT READ  {f}: there is no picture in it')
        sys.exit(2)
    n, q = (int(x) for x in v['avg_frame_rate'].split('/'))
    turned = any(abs(int(x.get('rotation', 0))) in (90, 270) for x in v.get('side_data_list') or [])
    w, h = (v['height'], v['width']) if turned else (v['width'], v['height'])
    return {'w': w, 'h': h, 'fps': n / q if q else 0, 'sec': float(d['format'].get('duration') or v.get('duration') or 0),
            'audio': any(s['codec_type'] == 'audio' for s in d['streams']), 'subs': any(s['codec_type'] == 'subtitle' for s in d['streams'])}


def small(f, w=32, h=32, fps=None):
    """Every frame as a small gray picture (0 to 1, as shown), and its time."""
    import numpy as np
    vf = (f'fps={fps:g},' if fps else '') + f'scale={w}:{h}:flags=area,format=gray'
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-vf', vf, '-f', 'rawvideo', '-'], capture_output=True)
    return np.frombuffer(r.stdout, np.uint8).reshape(-1, h, w).astype(float) / 255


def cuts(F, fps):
    """Where the picture changes from one frame to the next far more than around it."""
    import numpy as np
    d = np.abs(np.diff(F, axis=0)).mean(axis=(1, 2))
    out = []
    for i, x in enumerate(d):
        near = np.concatenate([d[max(0, i - 8):i], d[i + 1:i + 9]])
        if x > .045 and x > 3 * (np.median(near) if len(near) else 0) + .02 and (not out or i + 1 - out[-1] > .2 * fps):
            out.append(i + 1)
    return out


def loudness(f):
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', f, '-vn', '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True)
    s = r.stderr.split('Summary:')[-1]
    g = lambda p: next((float(m) for m in re.findall(p, s)), None)
    return g(r'I:\s+(-?[\d.]+) LUFS'), g(r'Peak:\s+(-?[\d.]+) dBFS')


def flashes(F, fps):
    """The second with the most flashes over a ninth of the picture: (count, start). A flash is a pair of opposite
    changes of a tenth of full luminance, the darker side under 0.8."""
    import numpy as np
    L = np.where(F <= .04045, F / 12.92, ((F + .055) / 1.055) ** 2.4)
    T, h, w = L.shape
    ext, way = L[0].copy(), np.zeros((h, w), int)     # the last turning point of each spot, and where it is heading
    turns = np.zeros((T, h, w), bool)
    for t in range(1, T):
        x = L[t]
        up = (x - ext >= .1) & (ext < .8) & (way <= 0)
        dn = (ext - x >= .1) & (x < .8) & (way >= 0)
        turns[t] = up | dn
        way = np.where(up, 1, np.where(dn, -1, way))
        ext = np.where(up | dn, x, np.where(way > 0, np.maximum(ext, x), np.where(way < 0, np.minimum(ext, x), ext)))
    n, best = max(1, round(fps)), (0, 0)
    run = np.cumsum(turns, axis=0)
    for t in range(T):
        c = run[t] - (run[t - n] if t >= n else 0)
        k = int(np.sort(c.ravel())[-max(1, h * w // 9)]) / 2   # what a ninth of the picture reaches
        if k > best[0]:
            best = (k, max(0, t - n) / fps)
    return best


def read_captions(path):
    t = open(path, encoding='utf-8-sig').read().replace('\r', '')
    sec = lambda s: sum(float(x.replace(',', '.')) * 60 ** i for i, x in enumerate(reversed(s.split(':'))))
    out = []
    for block in re.split(r'\n\s*\n', t):
        m = re.search(r'((?:\d+:)?\d+:\d+[.,]\d+)\s*-->\s*((?:\d+:)?\d+:\d+[.,]\d+)[^\n]*\n(.+)', block, re.S)
        if m:
            out.append((sec(m[1]), sec(m[2]), [re.sub(r'<[^>]+>', '', x).strip() for x in m[3].strip().split('\n')]))
    return out


def clock(s):
    return f'{int(s // 60)}:{s % 60:04.1f}'


def frame_at(f, t, width, out):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{max(0, t):.3f}', '-i', f, '-frames:v', '1', '-vf', f'scale={width}:-2', out], capture_output=True)
    return os.path.exists(out)


def sheet(f, times, names, path, info, safe=None):
    """Frames side by side with their time; the safe area as a line."""
    from PIL import Image, ImageDraw, ImageFont
    wide = info['w'] > info['h']
    W = 420 if wide else 260
    H = round(W * info['h'] / info['w'])
    n = 4 if wide else 6
    rows = (len(times) + n - 1) // n
    im = Image.new('RGB', (n * (W + 24) + 24, rows * (H + 56) + 24), '#E6E6E6')
    dr = ImageDraw.Draw(im)
    font = ImageFont.load_default(18)
    tmp = path + '.frame.png'
    for i, (t, name) in enumerate(zip(times, names)):
        x, y = 24 + i % n * (W + 24), 24 + i // n * (H + 56)
        if os.path.exists(tmp):
            os.remove(tmp)
        if frame_at(f, t, W, tmp):
            im.paste(Image.open(tmp).convert('RGB').resize((W, H)), (x, y))
        if safe:
            t_, r_, b_, l_ = (safe.get(k, 0) / 100 for k in ('top', 'right', 'bottom', 'left'))
            box = (x + l_ * W, y + t_ * H, x + W - r_ * W, y + H - b_ * H)
            dr.rectangle(box, outline='#000000', width=3)
            dr.rectangle(box, outline='#FFFFFF', width=1)
        dr.text((x, y + H + 10), name, fill='#222222', font=font)
    if os.path.exists(tmp):
        os.remove(tmp)
    im.save(path)


def beats(a):
    import numpy as np
    i = probe(a.film)
    F = small(a.film)
    fps = len(F) / i['sec'] if i['sec'] else i['fps']
    at = [0] + cuts(F, fps)
    ends = at[1:] + [len(F)]
    shots = [(s / fps, (e - s) / fps) for s, e in zip(at, ends)]
    L = sorted(x for _, x in shots)
    lou = loudness(a.film) if i['audio'] else (None, None)
    third = [[d for s, d in shots if k * i['sec'] / 3 <= s < (k + 1) * i['sec'] / 3] for k in range(3)]
    o = [f'# {os.path.basename(a.film)}: its edit in numbers', '', f'- {i["w"]} x {i["h"]} px, {i["fps"]:g} frames a second, {clock(i["sec"])}',
         f'- {len(shots)} shots, half of them shorter than {np.median(L):.1f} s; the shortest {L[0]:.1f} s, the longest {L[-1]:.1f} s',
         f'- first cut after {shots[0][1]:.1f} s',
         '- shots in the first, second and last third: ' + ', '.join(str(len(x)) for x in third),
         (f'- loudness {lou[0]:g} LUFS, highest peak {lou[1]:g} dBTP' if lou[0] is not None else '- no sound'), '',
         '| Shot | Starts | Lasts | What happens | Words on screen | Sound |', '|---|---|---|---|---|---|']
    o += [f'| {k + 1} | {clock(s)} | {d:.1f} s |  |  |  |' for k, (s, d) in enumerate(shots)]
    o += ['', 'The last three columns are filled in by watching it. Then name the three to five moves that make this edit what it is, and which of them fits the brand\'s own character.',
          'A cut that is a slow fade is not found here.']
    os.makedirs(a.out, exist_ok=True)
    open(os.path.join(a.out, 'beats.md'), 'w', encoding='utf-8').write('\n'.join(o) + '\n')
    show = shots[:60]
    sheet(a.film, [s + d / 2 for s, d in show], [f'{k + 1}   {clock(s)}   {d:.1f} s' for k, (s, d) in enumerate(show)], os.path.join(a.out, 'beats.png'), i)
    print('\n'.join(x for x in o[2:7]))
    print(f'wrote beats.md and beats.png to {a.out}' + (f' (the first 60 of {len(shots)} shots)' if len(shots) > 60 else ''))


def check(a):
    b = json.load(open(a.brand, encoding='utf-8')) if a.brand else {}
    film = b.get('film') or {}
    i = probe(a.film)
    fails, notes = [], []
    forms = film.get('formats') or []
    size = lambda x: tuple(int(v) for v in re.findall(r'\d+', x.get('size') or '')[:2])
    form = next((x for x in forms if x.get('name', '').lower() == (a.format or '').lower()), None) if a.format else next((x for x in forms if size(x) == (i['w'], i['h'])), None)
    if a.format and not form:
        print(f'NOT CHECKED: brand.json film.formats has no "{a.format}"; it has {", ".join(x.get("name", "?") for x in forms) or "none"}')
        sys.exit(2)
    if form:
        if size(form) and size(form) != (i['w'], i['h']):
            fails.append(f'size: {i["w"]} x {i["h"]} px, {form["name"]} is {form["size"]}')
        if form.get('maxSeconds') and i['sec'] > form['maxSeconds'] + .1:
            fails.append(f'size: {i["sec"]:.1f} s long, {form["name"]} takes {form["maxSeconds"]:g} s at most')
    elif forms:
        fails.append(f'size: {i["w"]} x {i["h"]} px is none of the brand\'s formats ({", ".join(x.get("size", "?") for x in forms)})')
    else:
        notes.append(f'size: {i["w"]} x {i["h"]} px, {i["sec"]:.1f} s, {i["fps"]:g} frames a second. No formats on record to compare with')
    lim = {**CAPTIONS, **{k: v for k, v in (film.get('captions') or {}).items() if k in CAPTIONS}}
    speech = not (a.no_speech or film.get('speech') is False)
    if a.captions:
        C = read_captions(a.captions)
        if not C:
            fails.append(f'captions: no caption could be read from {os.path.basename(a.captions)}')
        for k, (s, e, lines) in enumerate(C):
            n, d, where = sum(len(x) for x in lines) + len(lines) - 1, e - s, f'captions: {clock(s)} "{lines[0][:32]}"'
            if len(lines) > lim['maxLines']:
                fails.append(f'{where} has {len(lines)} lines, {lim["maxLines"]} is the most')
            if max(len(x) for x in lines) > lim['maxChars']:
                fails.append(f'{where} has a line of {max(len(x) for x in lines)} characters, {lim["maxChars"]} is the most')
            if d > 0 and n / d > lim['maxPerSecond'] + .5:
                fails.append(f'{where} asks for {n / d:.0f} characters a second, {lim["maxPerSecond"]} is the most')
            if d < lim['minSeconds'] - .02 or d > lim['maxSeconds'] + .02:
                fails.append(f'{where} stands for {d:.2f} s, between {lim["minSeconds"]:.2f} and {lim["maxSeconds"]:g} s is asked')
            if k and s < C[k - 1][1] - .01:
                fails.append(f'{where} starts before the one before it has gone')
            if e > i['sec'] + .1:
                fails.append(f'{where} ends after the film does')
        if C:
            notes.append(f'captions: {len(C)}, on screen for {sum(e - s for s, e, _ in C) / i["sec"] * 100:.0f}% of the film. Whether they say what is said, somebody has to hear')
    elif i['audio'] and speech and not i['subs']:
        fails.append('captions: the film has sound and no caption file. Give it with --captions, or --no-speech when nobody speaks (WCAG 2.2, 1.2.2)')
    elif i['audio'] and speech:
        notes.append('captions: a track inside the film, not measured. Export it as .srt or .vtt to have it read')
    if i['audio']:
        I, pk = loudness(a.film)
        want = film.get('loudness') or {}
        if I is not None:
            said = f'{I:g} LUFS, highest peak {pk:g} dBTP' if pk is not None else f'{I:g} LUFS'
            if want.get('target') is not None and abs(I - want['target']) > want.get('tolerance', 1):
                fails.append(f'loudness: {I:g} LUFS, {want["target"]:g} is asked (within {want.get("tolerance", 1):g})')
            if want.get('truePeak') is not None and pk is not None and pk > want['truePeak'] + .1:
                fails.append(f'loudness: peak {pk:g} dBTP, {want["truePeak"]:g} is the most')
            notes.append('loudness: ' + said + ('' if want.get('target') is not None else '. No target on record: ask where it will run'))
    F = small(a.film)
    fps = len(F) / i['sec'] if i['sec'] else i['fps']
    n, t = flashes(F, fps)
    if n > 3:
        fails.append(f'flashes: {n:g} in the second after {clock(t)}, 3 is the most (WCAG 2.2, 2.3.1). It can set off a seizure')
    head = F[:max(1, round(fps / 2))]
    if head.max() - head.min() < .06 and head.mean() < .08:
        fails.append('first: the film opens on black. In a feed that is the picture people pass')
    os.makedirs(a.out, exist_ok=True)
    k = min(24, max(6, round(i['sec'] / 2)))
    times = [min(i['sec'] - .1, .05 + j * (i['sec'] - .15) / (k - 1)) for j in range(k)]
    safe = (form or {}).get('safe')
    sheet(a.film, times, [clock(x) for x in times], os.path.join(a.out, 'sheet.png'), i, safe)
    if form and not safe:
        notes.append(f'no safe area on record for {form["name"]}: the platform\'s own buttons may lie on the text')
    out = [f'FAIL  {x}' for x in fails] + [f'      {x}' for x in notes]
    print('\n'.join(out))
    print(f'{os.path.basename(a.film)}{" as " + form["name"] if form else ""}: {len(fails)} failures. Look at {os.path.join(a.out, "sheet.png")}' + (', the line is the safe area' if safe else ''))
    open(os.path.join(a.out, 'film.md'), 'w', encoding='utf-8').write(f'# {os.path.basename(a.film)}\n\n' + '\n'.join('- ' + x.strip() for x in out) + '\n')
    sys.exit(1 if fails else 0)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('beats')
    q = sub.add_parser('check')
    q.add_argument('--brand')
    q.add_argument('--format')
    q.add_argument('--captions')
    q.add_argument('--no-speech', action='store_true')
    for x, d in ((p, 'film/reference'), (q, 'check/film')):
        x.add_argument('film')
        x.add_argument('--out', default=d)
    a = ap.parse_args()
    if not shutil.which('ffmpeg') or not shutil.which('ffprobe'):
        print('NOT READ: ffmpeg is not installed (scripts/setup_check.py has the command)')
        sys.exit(2)
    (beats if a.cmd == 'beats' else check)(a)


if __name__ == '__main__':
    main()
