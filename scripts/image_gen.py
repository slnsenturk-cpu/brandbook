#!/usr/bin/env python3
"""Generate images for the brand book with an image model, or write the prompts only.

  image_gen.py plan   jobs.json                       show what would run, how many images, which service
  image_gen.py run    jobs.json --out imagery/gen --yes   generate (spends the person's API credits)
  image_gen.py prompts jobs.json --out imagery/prompts.md  no service: write the prompts for the person to run

jobs.json is a list of jobs:
  [{"id": "world-material-01", "use": "image-world", "prompt": "...", "size": "1536x1024", "n": 1}, ...]
  use is one of: image-world, wrong-use, mockup-scene

With --brand brand.json an image-world job can name a scene and leave the prompt to the record:
  {"id": "world-hands-01", "use": "image-world", "scene": {"task": "tying a parcel", "place": "a back room"}}
The prompt is then everything in imagery.constants, word for word, and the scene. Every entry of imagery.varies
is filled in, and no two jobs show the same scene. This way one person's tenth picture and another person's
first one have the same light, and still show two different things.

Service, picked from the environment (first match):
  OPENAI_API_KEY  -> OpenAI Image API   model: BRANDBOOK_OPENAI_MODEL (default gpt-image-2)
  GEMINI_API_KEY  -> Gemini API         model: BRANDBOOK_GEMINI_MODEL (default gemini-3.1-flash-image)
Force one with --service openai|gemini. With neither key, use `prompts`.

Every image is written with a sidecar .json (service, model, prompt, date, use) so the
book can label it as generated and the source record stays complete. The API key is never
written anywhere. Without --yes, `run` stops after the plan.
"""
import argparse, base64, datetime, json, os, sys, urllib.request, urllib.error

USES = {'image-world', 'wrong-use', 'mockup-scene'}


def pick_service(forced):
    if forced:
        key = {'openai': 'OPENAI_API_KEY', 'gemini': 'GEMINI_API_KEY'}[forced]
        if not os.environ.get(key):
            sys.exit(f'{key} is not set')
        return forced
    if os.environ.get('OPENAI_API_KEY'):
        return 'openai'
    if os.environ.get('GEMINI_API_KEY'):
        return 'gemini'
    return None


def post(url, body, headers):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={'Content-Type': 'application/json', **headers})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors='replace')[:600]
        raise RuntimeError(f'HTTP {e.code}: {detail}')


def gen_openai(prompt, size, n):
    model = os.environ.get('BRANDBOOK_OPENAI_MODEL', 'gpt-image-2')
    body = {'model': model, 'prompt': prompt, 'size': size or '1536x1024', 'n': n}
    q = os.environ.get('BRANDBOOK_OPENAI_QUALITY')
    if q:
        body['quality'] = q
    d = post('https://api.openai.com/v1/images/generations', body,
             {'Authorization': 'Bearer ' + os.environ['OPENAI_API_KEY']})
    return model, [base64.b64decode(x['b64_json']) for x in d.get('data', []) if x.get('b64_json')]


def gen_gemini(prompt, size, n):
    model = os.environ.get('BRANDBOOK_GEMINI_MODEL', 'gemini-3.1-flash-image')
    url = f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent'
    shape = ''
    if size and 'x' in size:
        w, h = (int(v) for v in size.split('x'))
        shape = f' Landscape {w}:{h} frame.' if w > h else (f' Portrait {w}:{h} frame.' if h > w else ' Square frame.')
    out = []
    for _ in range(n):
        d = post(url, {'contents': [{'parts': [{'text': prompt + shape}]}],
                       'generationConfig': {'responseModalities': ['TEXT', 'IMAGE']}},
                 {'x-goog-api-key': os.environ['GEMINI_API_KEY']})
        for c in d.get('candidates', []):
            for p in c.get('content', {}).get('parts', []):
                data = (p.get('inlineData') or p.get('inline_data') or {}).get('data')
                if data:
                    out.append(base64.b64decode(data))
    return model, out


PLAIN = 'No text, no lettering, no logos, no signage.'


def from_scene(jobs, brand):
    """Write the prompt of every job that names a scene, from imagery.constants and imagery.varies."""
    im = (json.load(open(brand, encoding='utf-8')).get('imagery') or {}) if brand else {}
    same, vary = im.get('constants') or [], [v['what'] if isinstance(v, dict) else v for v in im.get('varies') or []]
    had, made, bad = {}, 0, []
    for j in jobs:
        sc = j.get('scene')
        if not sc:
            if same and j.get('use') == 'image-world':
                lost = [c for c in same if c.lower().rstrip('. ') not in (j.get('prompt') or '').lower()]
                if lost:
                    print(f"  {j.get('id')}: its prompt does not say what every picture of the brand has in common: {'; '.join(lost)}")
            continue
        if not same or not vary:
            sys.exit(f"job {j.get('id')}: a scene needs imagery.constants and imagery.varies in brand.json (--brand)")
        gone, extra = [v for v in vary if not str(sc.get(v) or '').strip()], [k for k in sc if k not in vary]
        if gone:
            bad.append(f"{j.get('id')}: not said: {', '.join(gone)}")
        if extra:
            bad.append(f"{j.get('id')}: not in imagery.varies: {', '.join(extra)}. What every picture has in common is not changed in one job")
        key = tuple(str(sc.get(v) or '').strip().lower() for v in vary)
        if key in had:
            bad.append(f"{j.get('id')}: the same scene as {had[key]}")
        had.setdefault(key, j.get('id'))
        dot = lambda t: t.strip().rstrip('.') + '.'
        j['prompt'] = ' '.join([dot(f'{v[:1].upper()}{v[1:]}: {sc.get(v)}') for v in vary] + [dot(c) for c in same] + [PLAIN])
        made += 1
    if bad:
        sys.exit('\n'.join(bad))
    if made:
        print(f'{made} prompts written from the scene and {len(same)} constants of the brand')


def load(path, brand=None):
    jobs = json.load(open(path, encoding='utf-8'))
    from_scene(jobs, brand)
    for j in jobs:
        if j.get('use') not in USES:
            sys.exit(f"job {j.get('id')}: use must be one of {sorted(USES)}")
        if not j.get('id') or not j.get('prompt'):
            sys.exit('every job needs id and prompt, or a scene with --brand')
    return jobs


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('mode', choices=['plan', 'run', 'prompts'])
    ap.add_argument('jobs')
    ap.add_argument('--out')
    ap.add_argument('--service', choices=['openai', 'gemini'])
    ap.add_argument('--brand', help='brand.json: writes the prompt of every job that names a scene')
    ap.add_argument('--yes', action='store_true', help='confirm that the person agreed to spend credits')
    a = ap.parse_args()
    jobs = load(a.jobs, a.brand)
    total = sum(int(j.get('n', 1)) for j in jobs)
    service = pick_service(a.service) if a.mode != 'prompts' else None

    if a.mode == 'prompts':
        out = a.out or 'imagery/prompts.md'
        os.makedirs(os.path.dirname(out) or '.', exist_ok=True)
        with open(out, 'w', encoding='utf-8') as fh:
            fh.write('# Image prompts\n\nRun each prompt in an image tool, save the result under the id, and keep the prompt with it.\n')
            for j in jobs:
                fh.write(f"\n## {j['id']}  ({j['use']}, {j.get('size', '1536x1024')}, {j.get('n', 1)} image)\n\n{j['prompt']}\n")
        print(f'{len(jobs)} prompts written to {out}')
        return

    by_use = {}
    for j in jobs:
        by_use[j['use']] = by_use.get(j['use'], 0) + int(j.get('n', 1))
    print(f"{total} images in {len(jobs)} jobs: " + ', '.join(f'{v} {k}' for k, v in by_use.items()))
    print(f"service: {service or 'none (no OPENAI_API_KEY or GEMINI_API_KEY): use the prompts mode'}")
    if a.mode == 'plan' or not service:
        return
    if not a.yes:
        print('Stopped: generation spends the person\'s API credits. Ask them, then run again with --yes.')
        return
    if not a.out:
        sys.exit('--out is required for run')
    os.makedirs(a.out, exist_ok=True)
    fn = gen_openai if service == 'openai' else gen_gemini
    made, failed = 0, []
    for j in jobs:
        try:
            model, imgs = fn(j['prompt'], j.get('size'), int(j.get('n', 1)))
        except RuntimeError as e:
            failed.append((j['id'], str(e)))
            print(f"  {j['id']}: failed, {e}")
            continue
        if not imgs:
            failed.append((j['id'], 'no image returned'))
            print(f"  {j['id']}: no image returned")
            continue
        for i, data in enumerate(imgs, 1):
            name = j['id'] if len(imgs) == 1 else f"{j['id']}-{i}"
            open(os.path.join(a.out, name + '.png'), 'wb').write(data)
            meta = {'id': name, 'use': j['use'], 'service': service, 'model': model, 'prompt': j['prompt'],
                    'date': datetime.date.today().isoformat(), 'label': 'Generated example' if j['use'] == 'image-world' else 'Generated, wrong use' if j['use'] == 'wrong-use' else 'Mockup, generated scene'}
            json.dump(meta, open(os.path.join(a.out, name + '.json'), 'w', encoding='utf-8'), indent=1)
            made += 1
            print(f'  {name}.png')
    print(f'{made} images written to {a.out}; {len(failed)} jobs failed')
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
