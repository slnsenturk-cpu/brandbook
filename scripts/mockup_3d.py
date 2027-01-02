#!/usr/bin/env python3
"""A mockup from real 3D objects: a box, a mug, a stack of cards, each with the logo from its own file.

  mockup_3d.py --box logo/mark-white.svg@#14532D --mug logo/mark.svg@#FFFFFF --cards logo/lockup.svg@#FFFFFF \\
               --out in-use/things.png [--size 1600x1000] [--ground "#E9E9E7"] [--quick] [--keep scene.blend]

place_logo.py lays a logo on a flat surface of a generated picture. That works for a poster and fails on a
mug, because the picture's curve, light and reflection are not known. Here the object is modeled, the logo lies
on it, and perspective, curve, light and shadow are computed. No image model is involved, nothing is sent
anywhere and no credits are spent.

Each object takes one logo file and the color of the object, written file@#color; leave out what the brand
does not use. Objects are about as large as in life, in relation to each other (mug 95 mm high, card 85 x 55 mm).
The logo keeps its drawing, its colors and its proportions. The script measures in the finished picture how
many pixels wide each logo is and how much of it can be seen, and fails when one is covered or cut.

It needs Blender, which is free and large, and nothing else in this skill does: ask the person first. Any
one of these is enough, and the script finds the first two by itself:
  the Blender program, from blender.org
  the Python package bpy in the Python that runs this script (pip install bpy; each version is made for one
    Python version only, so this often needs an environment of its own)
  --blender PATH    the Blender program, or a Python that has bpy, somewhere else
A picture takes minutes on a computer without a graphics card; --quick draws it small and rough to judge the
arrangement first.

Beside the picture a .json records each logo file with its SHA-256, and the label for the page: "Mockup, 3D scene".
Exit 1 when a logo is covered or cut. Exit 2 when Blender is not there or nothing was drawn.

Install: pip install playwright opencv-python numpy && python -m playwright install chromium; Blender as above
"""
import argparse, glob, hashlib, importlib.util, json, math, os, shutil, subprocess, sys, tempfile

OBJECTS = ('box', 'mug', 'cards')


# ---------------------------------------------------------------- inside Blender

def draw(job_path):
    import bpy  # first: bmesh and mathutils come with it
    import bmesh
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector

    job = json.load(open(job_path, encoding='utf-8'))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    def linear(h):
        v = [int(h.lstrip('#')[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in v)

    def material(name, color, rough, logo=None):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nodes, links = m.node_tree.nodes, m.node_tree.links
        b = nodes['Principled BSDF']
        b.inputs['Base Color'].default_value = (*color, 1)
        b.inputs['Roughness'].default_value = rough
        if logo:  # printed on: where the logo file is empty, the object underneath is seen
            t = nodes.new('ShaderNodeTexImage')
            t.image = bpy.data.images.load(logo)
            t.extension = 'CLIP'
            links.new(t.outputs['Color'], b.inputs['Base Color'])
            clear, mix = nodes.new('ShaderNodeBsdfTransparent'), nodes.new('ShaderNodeMixShader')
            links.new(t.outputs['Alpha'], mix.inputs[0])
            links.new(clear.outputs[0], mix.inputs[1])
            links.new(b.outputs[0], mix.inputs[2])
            links.new(mix.outputs[0], nodes['Material Output'].inputs['Surface'])
        return m

    def smooth(o):
        for p in o.data.polygons:
            p.use_smooth = True

    def add(name, bm, mat, parent=None):
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        o = bpy.data.objects.new(name, me)
        scene.collection.objects.link(o)
        o.data.materials.append(mat)
        o.parent = parent
        return o

    def block(name, size, loc, turn, mat, edge, parent=None):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1)
        bmesh.ops.scale(bm, vec=size, verts=bm.verts)
        o = add(name, bm, mat, parent)
        o.location, o.rotation_euler = loc, (0, 0, math.radians(turn))
        m = o.modifiers.new('edge', 'BEVEL')
        m.width, m.segments = edge, 4
        smooth(o)
        return o

    def fit(logo, w, h):
        k = min(w / logo['w'], h / logo['h'])
        return logo['w'] * k, logo['h'] * k

    def flat_logo(name, size, loc, tilt, mat, parent):
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5, calc_uvs=True)
        uv = bm.loops.layers.uv.verify()
        for f in bm.faces:
            for l in f.loops:
                l[uv].uv = (l.vert.co.x + 0.5, l.vert.co.y + 0.5)
        bmesh.ops.scale(bm, vec=(size[0], size[1], 1), verts=bm.verts)
        o = add(name, bm, mat, parent)
        o.location, o.rotation_euler = loc, (tilt, 0, 0)
        return o

    # the ground runs up into the background without an edge
    bm = bmesh.new()
    line = [(-30, 0)] + [(3.5 + 3 * math.sin(t * math.pi / 32), 3 - 3 * math.cos(t * math.pi / 32)) for t in range(17)] + [(6.5, 20)]
    rows = [[bm.verts.new((x, y, z)) for x in (-30, 30)] for y, z in line]
    for a, b in zip(rows, rows[1:]):
        bm.faces.new((a[0], a[1], b[1], b[0])).smooth = True
    add('ground', bm, material('ground', linear(job['ground']), 0.9))

    solids, logos = [], {}
    alone = len(job['objects']) == 1
    place = {'box': (-0.9, 0.6), 'mug': (1.25, -0.25), 'cards': (0.25, -1.15)}
    if alone:
        place = {k: (0, 0) for k in place}
    elif 'box' not in job['objects']:
        place = {'mug': (0.5, 0.1), 'cards': (-0.5, -0.75)}
    elif 'mug' not in job['objects']:
        place = {'box': (-0.25, 0.6), 'cards': (0.7, -0.85)}
    for what, d in job['objects'].items():
        paint, (x, y) = linear(d['color']), place[what]
        if what == 'box':
            m = material('box', paint, 0.55)
            o = block('box', (2.2, 1.3, 1.5), (x, y, 0.75), 18, m, 0.02)
            lid = block('lid', (2.24, 1.34, 0.34), (0, 0, 0.62), 0, m, 0.02, o)
            solids += [o, lid]
            logos[what] = flat_logo('logo box', fit(d, 1.3, 0.62), (0, -0.6512, -0.13), math.pi / 2, material('logo box', paint, 0.5, d['png']), o)
        elif what == 'mug':
            r, top = 0.46, 1.0
            m = material('mug', paint, 0.18)
            bm = bmesh.new()
            bmesh.ops.create_cone(bm, cap_ends=False, segments=128, radius1=r, radius2=r, depth=top)
            bmesh.ops.contextual_create(bm, geom=[e for e in bm.edges if all(v.co.z < 0 for v in e.verts)])
            o = add('mug', bm, m)
            o.location = (x, y, top / 2)
            s = o.modifiers.new('wall', 'SOLIDIFY')
            s.thickness, s.offset = 0.035, -1
            s = o.modifiers.new('edge', 'BEVEL')
            s.width, s.segments, s.limit_method = 0.012, 4, 'ANGLE'
            smooth(o)
            # the handle starts and ends inside the wall
            bm, rings, n = bmesh.new(), [], 40
            for i in range(n + 1):
                t = math.radians(-95 + 190 * i / n)
                cx, cz = r + 0.28 * math.cos(t), 0.30 * math.sin(t)
                rings.append([bm.verts.new((cx + 0.055 * math.cos(u) * math.cos(t), 0.07 * math.sin(u), cz + 0.055 * math.cos(u) * math.sin(t)))
                              for u in (2 * math.pi * k / 24 for k in range(24))])
            for p, q in zip(rings, rings[1:]):
                for k in range(24):
                    bm.faces.new((p[k], p[(k + 1) % 24], q[(k + 1) % 24], q[k])).smooth = True
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            h = add('handle', bm, m, o)
            h.rotation_euler = (0, 0, math.radians(24))
            bm = bmesh.new()
            bmesh.ops.create_circle(bm, cap_ends=True, segments=96, radius=r - 0.034)
            c = add('coffee', bm, material('coffee', linear('#2B1710'), 0.12), o)
            c.location = (0, 0, 0.37)
            solids += [o, h]
            # the logo is laid around the curve: its width is measured along the wall, so it is not squeezed
            w, hh = fit(d, 0.78, 0.5)
            bm, n, rr, mid = bmesh.new(), 64, r + 0.0006, math.radians(-85 if alone else -92)
            uv = bm.loops.layers.uv.verify()
            col = [[bm.verts.new((rr * math.cos(mid + (i / n - 0.5) * w / rr), rr * math.sin(mid + (i / n - 0.5) * w / rr), (j - 0.5) * hh)) for j in (0, 1)] for i in range(n + 1)]
            for i in range(n):
                f = bm.faces.new((col[i][0], col[i + 1][0], col[i + 1][1], col[i][1]))
                f.smooth = True
                for l, c_ in zip(f.loops, ((i / n, 0), ((i + 1) / n, 0), ((i + 1) / n, 1), (i / n, 1))):
                    l[uv].uv = c_
            logos[what] = add('logo mug', bm, material('logo mug', paint, 0.18, d['png']), o)
        else:
            m = material('cards', paint, 0.5)
            for i in range(10):
                o = block(f'card {i}', (0.895, 0.579, 0.006), (x + 0.005 * i, y + 0.004 * i, 0.003 + 0.0085 * i), -14 + 0.9 * i, m, 0.001)
                solids.append(o)
            logos[what] = flat_logo('logo cards', fit(d, 0.5, 0.26), (0, 0, 0.0034), 0, material('logo cards', paint, 0.5, d['png']), o)

    def light(loc, power, size):
        o = bpy.data.objects.new('light', bpy.data.lights.new('light', 'AREA'))
        scene.collection.objects.link(o)
        o.data.energy, o.data.size, o.location = power, size, loc
        o.rotation_euler = (Vector((0, 0, 0.5)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    light((-4, -3.2, 5), 300, 2.6)
    light((5, -4, 3), 60, 4)
    world = bpy.data.worlds.new('world')
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes['Background'].inputs[0].default_value = (1, 1, 1, 1)
    world.node_tree.nodes['Background'].inputs[1].default_value = 0.35

    # the camera looks from a little above and goes as near as the objects allow
    W, H = job['size']
    cam = bpy.data.objects.new('camera', bpy.data.cameras.new('camera'))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.lens = 64
    scene.render.resolution_x, scene.render.resolution_y = W, H
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    pts = [o.matrix_world @ Vector(c) for o in solids for c in o.bound_box]
    center = sum(pts, Vector()) / len(pts)
    cam.location = center + Vector((1.0, -8.35, 3.0 if not alone else 3.4))
    cam.rotation_euler = (center - cam.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.view_layer.update()
    near, _ = cam.camera_fit_coords(deps, [v for p in pts for v in p])
    back = cam.matrix_world.to_quaternion() @ Vector((0, 0, 1))
    cam.location = Vector(near) + back * (center - Vector(near)).length * 0.22
    bpy.context.view_layer.update()

    scene.render.engine = 'CYCLES'
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = 'Standard'
    scene.render.image_settings.file_format = 'PNG'

    # a small first picture sets the brightness, so that a white object does not burn out and a dark set is not lost
    small = os.path.join(os.path.dirname(job_path), 'light.png')
    scene.cycles.samples, scene.render.resolution_percentage, scene.render.filepath = 8, max(5, round(16000 / W)), small
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(small)
    px = list(im.pixels)
    lum = sorted(0.2126 * px[i] + 0.7152 * px[i + 1] + 0.0722 * px[i + 2] for i in range(0, len(px), 4))
    bright = lum[int(len(lum) * 0.99)]  # as displayed, 0 to 1
    dec = lambda v: ((v + 0.055) / 1.055) ** 2.4
    scene.view_settings.exposure = max(-1.2, min(1.2, math.log2(dec(0.95) / max(dec(bright), 0.01))))

    scene.cycles.samples, scene.render.resolution_percentage = job['samples'], job['percent']
    scene.render.filepath = job['out']
    if job.get('keep'):
        bpy.ops.wm.save_as_mainfile(filepath=job['keep'])
    bpy.ops.render.render(write_still=True)

    # how large each logo came out, and how much of it can be seen
    k, seen = job['percent'] / 100, {}
    deps = bpy.context.evaluated_depsgraph_get()
    for what, o in logos.items():
        vs = [o.matrix_world @ v.co for v in o.data.vertices]
        if what == 'mug':
            grid = [a.lerp(b, t) for a, b in zip(vs[0::2], vs[1::2]) for t in (0.02, 0.25, 0.5, 0.75, 0.98)]
        else:
            a, b, c, d = sorted(vs, key=lambda v: ((o.matrix_world.inverted() @ v).y, (o.matrix_world.inverted() @ v).x))
            ts = (0.01, 0.2, 0.4, 0.6, 0.8, 0.99)
            grid = [a.lerp(b, s).lerp(c.lerp(d, s), t) for s in ts for t in ts]
        px_, ok = [], 0
        for v in grid:
            c = world_to_camera_view(scene, cam, v)
            px_.append((c.x * W * k, c.y * H * k))
            ray = v - cam.location
            hit, _, _, _, obj, _ = scene.ray_cast(deps, cam.location, ray.normalized(), distance=ray.length * 0.9985)
            if 0 <= c.x <= 1 and 0 <= c.y <= 1 and (not hit or obj.name == o.name):
                ok += 1
        xs, ys = [p[0] for p in px_], [p[1] for p in px_]
        seen[what] = {'width': round(max(xs) - min(xs)), 'height': round(max(ys) - min(ys)), 'visible': round(ok / len(grid), 3)}
    json.dump({'blender': bpy.app.version_string, 'seen': seen}, open(job['report'], 'w', encoding='utf-8'))


# ---------------------------------------------------------------- outside Blender

def engine(given):
    """The command that runs this file inside Blender, or None."""
    me = os.path.abspath(__file__)
    places = [given] if given else [shutil.which('blender'), '/Applications/Blender.app/Contents/MacOS/Blender',
                                    *sorted(glob.glob(r'C:\Program Files\Blender Foundation\Blender*\blender.exe'), reverse=True)]
    for p in places:
        if p and os.path.isfile(p):
            if os.path.basename(p).lower().startswith('blender'):
                return [p, '--background', '--factory-startup', '--python-exit-code', '3', '--python', me, '--']
            return [p, me]
    if not given and importlib.util.find_spec('bpy'):
        return [sys.executable, me]
    return None


def split(v):
    f, _, c = v.rpartition('@')
    h = c.lstrip('#')
    if len(h) == 3:
        h = ''.join(x * 2 for x in h)
    if not f or len(h) != 6 or any(x not in '0123456789abcdefABCDEF' for x in h):
        sys.exit(f'{v}: write the logo file and the color of the object, e.g. logo/mark.svg@#FFFFFF')
    if not os.path.isfile(f):
        sys.exit(f'{f}: no such file')
    return f, '#' + h.upper()


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    if argv[:1] == ['render-job']:
        draw(argv[1])
        return
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for o in OBJECTS:
        ap.add_argument('--' + o, metavar='LOGO@#COLOR')
    ap.add_argument('--out', required=True)
    ap.add_argument('--size', default='1600x1000')
    ap.add_argument('--ground', default='#E9E9E7')
    ap.add_argument('--samples', type=int, default=64, help='more is smoother and slower')
    ap.add_argument('--quick', action='store_true', help='half the size and rough, to judge the arrangement')
    ap.add_argument('--keep', help='also save the scene as a .blend file')
    ap.add_argument('--blender', help='the Blender program, or a Python that has bpy')
    a = ap.parse_args()
    want = {o: split(getattr(a, o)) for o in OBJECTS if getattr(a, o)}
    if not want:
        sys.exit('nothing to draw: give at least one of --box, --mug, --cards')
    cmd = engine(a.blender)
    if not cmd:
        sys.stderr.write(('mockup_3d: there is no Blender at ' + a.blender if a.blender else 'mockup_3d: Blender is not on this computer') + '.\n'
                         'It is free and takes several hundred megabytes, so ask the person first. Then either\n'
                         '  install the program from https://www.blender.org/download/, or\n'
                         f'  {sys.executable} -m pip install bpy   (made for one Python version each; this one is {sys.version_info[0]}.{sys.version_info[1]})\n'
                         'Without it, use a generated empty scene and place_logo.py for flat surfaces (references/build/imagery.md).\n')
        sys.exit(2)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import cv2
    from place_logo import load_logo
    w, h = (int(v) for v in a.size.lower().split('x'))
    out = os.path.abspath(a.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        objects = {}
        for o, (f, color) in want.items():
            png = os.path.join(tmp, o + '.png')
            img = load_logo(f)
            cv2.imwrite(png, img)
            objects[o] = {'png': png, 'w': img.shape[1], 'h': img.shape[0], 'color': color}
        drawn, report, job = os.path.join(tmp, 'drawn.png'), os.path.join(tmp, 'report.json'), os.path.join(tmp, 'job.json')
        json.dump({'objects': objects, 'size': [w, h], 'ground': a.ground, 'samples': 16 if a.quick else a.samples, 'percent': 50 if a.quick else 100,
                   'out': drawn, 'report': report, 'keep': os.path.abspath(a.keep) if a.keep else None}, open(job, 'w', encoding='utf-8'))
        r = subprocess.run(cmd + ['render-job', job], capture_output=True, text=True)
        if r.returncode or not os.path.isfile(report) or not os.path.isfile(drawn):
            sys.stderr.write('mockup_3d: Blender stopped before the picture was finished. Its last lines:\n' + '\n'.join((r.stdout + r.stderr).strip().splitlines()[-12:]) + '\n')
            sys.exit(2)
        rep = json.load(open(report, encoding='utf-8'))
        shutil.move(drawn, out)
    meta = {'label': 'Mockup, 3D scene', 'made': f'Blender {rep["blender"]}, mockup_3d.py', 'objects': {}}
    bad = 0
    for o, (f, color) in want.items():
        s = rep['seen'][o]
        meta['objects'][o] = {'logo': f, 'logo_sha256': hashlib.sha256(open(f, 'rb').read()).hexdigest(), 'color': color, **s}
        note = '' if s['visible'] >= 0.99 else '  COVERED OR CUT'
        bad += bool(note)
        print(f'{o:<6} logo {s["width"]} x {s["height"]} px, {s["visible"]:.0%} of it can be seen{note}')
    json.dump(meta, open(os.path.splitext(out)[0] + '.json', 'w', encoding='utf-8'), indent=1)
    print(f'wrote {a.out}' + (' (quick: small and rough)' if a.quick else ''))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
