"""Tests for the script fixes in v1.4.1, v1.4.2, v1.4.3, v1.5, v1.6, v1.7 and v1.8, for setup_check.py, hover_contrast.py, motion_curve.py,
motion_read.py, brand_skill.py, tokens_export.py, single_file.py, book_text.py, template_check.py, logo_sizes.py and design_md.py. Run from the repository root:

  python -m unittest discover tests

The tests that render pages need Playwright with Chromium; they are skipped without it.
The audit PDF test also needs the markdown package (pip install markdown).
"""
import contextlib, hashlib, io, json, os, shutil, subprocess, sys, tempfile, unittest, unittest.mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, 'scripts')
FIX = os.path.join(ROOT, 'tests', 'fixtures')
sys.path.insert(0, SCRIPTS)

try:
    from playwright.sync_api import sync_playwright  # noqa: F401
    HAVE_PW = True
except ImportError:
    HAVE_PW = False
try:
    import numpy, PIL  # noqa: F401,E401
    HAVE_PIXELS = True
except ImportError:
    HAVE_PIXELS = False
try:
    import markdown  # noqa: F401
    HAVE_MD = True
except ImportError:
    HAVE_MD = False


def run(script, *args):
    return subprocess.run([sys.executable, os.path.join(SCRIPTS, script), *args],
                          capture_output=True, text=True, timeout=180)


class Checksums(unittest.TestCase):
    def test_dot_slash_paths_match(self):
        r = run('checksums.py', 'verify', os.path.join(FIX, 'checksums'),
                '--file', os.path.join(FIX, 'checksums-dot-slash.txt'))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('2 of 2 files unchanged', r.stdout)
        self.assertNotIn('NEW', r.stdout)
        self.assertNotIn('MISSING', r.stdout)

    def test_superseded_entries_are_skipped(self):
        r = run('checksums.py', 'verify', os.path.join(FIX, 'checksums'),
                '--file', os.path.join(FIX, 'checksums-superseded.txt'))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('2 of 2 files unchanged; 1 recorded entries under _superseded/ skipped', r.stdout)
        self.assertNotIn('MISSING', r.stdout)

    def test_change_is_still_found(self):
        tmp = tempfile.mkdtemp()
        try:
            folder = os.path.join(tmp, 'logo')
            shutil.copytree(os.path.join(FIX, 'checksums'), folder)
            with open(os.path.join(folder, 'sub', 'lockup.svg'), 'a') as fh:
                fh.write('changed\n')
            r = run('checksums.py', 'verify', folder, '--file', os.path.join(FIX, 'checksums-dot-slash.txt'))
            self.assertEqual(r.returncode, 1)
            self.assertIn('CHANGED  sub/lockup.svg', r.stdout)
        finally:
            shutil.rmtree(tmp)

    def test_empty_list_is_not_a_pass(self):
        tmp = tempfile.mkdtemp()
        try:
            empty = os.path.join(tmp, 'empty.txt')
            open(empty, 'w').close()
            r = run('checksums.py', 'verify', os.path.join(FIX, 'checksums'), '--file', empty)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn('nothing was verified', r.stderr)
        finally:
            shutil.rmtree(tmp)


class SetupCheck(unittest.TestCase):
    def test_missing_package_and_tool_are_found(self):
        import setup_check
        self.assertEqual(setup_check.missing_packages([('json', 'json', ''), ('no_such_module_bb', 'nope', '')]),
                         [('no_such_module_bb', 'nope', '')])
        self.assertEqual(setup_check.missing_tools([('no-such-tool-bb', '')]), [('no-such-tool-bb', '')])

    def test_requirements_file_lists_every_package(self):
        import setup_check
        with open(os.path.join(ROOT, 'requirements.txt')) as fh:
            listed = {line.strip().lower() for line in fh if line.strip() and not line.startswith('#')}
        self.assertEqual(listed, {p[1] for p in setup_check.PACKAGES})

    def test_package_lists_match_the_imports(self):
        """Every package a script imports is listed for that script, and no list names a script that does not import it."""
        import ast, importlib.util, sysconfig
        import setup_check
        std = sysconfig.get_paths()['stdlib']

        def is_std(m):
            if m in sys.builtin_module_names:
                return True
            spec = importlib.util.find_spec(m)
            return bool(spec and spec.origin and (spec.origin in ('built-in', 'frozen') or
                                                  (spec.origin.startswith(std) and 'site-packages' not in spec.origin)))

        local = {f[:-3] for f in os.listdir(SCRIPTS) if f.endswith('.py')}
        listed = {imp: {x.strip() for x in used.split(',')} for imp, _, used in setup_check.PACKAGES}
        for f in sorted(os.listdir(SCRIPTS)):
            name = f[:-3]
            if not f.endswith('.py') or name == 'setup_check':
                continue
            with open(os.path.join(SCRIPTS, f), encoding='utf-8') as fh:
                tree = ast.parse(fh.read())
            mods = set()
            for n in ast.walk(tree):
                if isinstance(n, ast.Import):
                    mods |= {x.name.split('.')[0] for x in n.names}
                elif isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
                    mods.add(n.module.split('.')[0])
            imported = {m for m in mods if m not in local and not is_std(m)}
            if name == 'mockup_3d':  # these come with Blender, not from pip
                imported -= set(setup_check.INSIDE_BLENDER)
            for m in imported:
                self.assertIn(m, listed, f'{f} imports {m}, which setup_check.PACKAGES does not name')
                self.assertIn(name, listed[m], f'{f} imports {m}, but the {m} entry does not list {name}')
            for m, users in listed.items():
                if name in users:
                    self.assertIn(m, imported, f'the {m} entry lists {name}, which does not import it')

    def test_missing_poppler_fails_with_install_command(self):
        tmp = tempfile.mkdtemp()  # an empty folder as PATH: no pdftoppm on it
        try:
            out = os.path.join(tmp, 'setup.json')
            r = subprocess.run([sys.executable, os.path.join(SCRIPTS, 'setup_check.py'), '--json', out],
                               capture_output=True, text=True, timeout=180, env={**os.environ, 'PATH': tmp})
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn('MISSING  pdftoppm from poppler', r.stdout)
            self.assertIn('To install what is missing, run:', r.stdout)
            with open(out) as fh:
                self.assertEqual(json.load(fh)['missing_tools'], ['pdftoppm'])
        finally:
            shutil.rmtree(tmp)


class Contrast(unittest.TestCase):
    def test_colour_key(self):
        r = run('contrast.py', '--matrix-from', os.path.join(FIX, 'brand-colour.json'), '--json')
        self.assertEqual(r.returncode, 0, r.stderr)
        rows = json.loads(r.stdout)
        self.assertEqual({(x['fg'], x['bg']) for x in rows}, {('Ink', 'Paper'), ('Paper', 'Ink')})


class ChartCheck(unittest.TestCase):
    def test_untagged_svg_is_not_run(self):
        r = run('chart_check.py', os.path.join(FIX, 'charts-untagged.html'))
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn('NOT RUN', r.stderr)
        self.assertIn('none carries data-chart', r.stderr)

    def test_wrong_use_chart_is_skipped(self):
        r = run('chart_check.py', os.path.join(FIX, 'charts-wrong-use.html'))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('1 charts read; 1 wrong-use or off-system charts skipped', r.stdout)

    def test_palette_from_colour_key(self):
        r = run('chart_check.py', os.path.join(FIX, 'charts-wrong-use.html'), '--brand', os.path.join(FIX, 'brand-chart-slots.json'))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn('NOT CHECKED', r.stdout)

    def test_palette_not_checked_is_said(self):
        r = run('chart_check.py', os.path.join(FIX, 'charts-wrong-use.html'), '--brand', os.path.join(FIX, 'brand-colour.json'))
        self.assertIn('NOT CHECKED: palette on dark', r.stdout)

    def test_tagged_chart_is_read(self):
        r = run('chart_check.py', os.path.join(FIX, 'charts-tagged.html'))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('1 charts read', r.stdout)

    def test_recorded_exception_passes(self):
        r = run('chart_check.py', os.path.join(FIX, 'charts-exception.html'), '--brand', os.path.join(FIX, 'brand-chart-exceptions.json'))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('Exception used: Orange #CC7722 (sample, page 7)', r.stdout)
        self.assertIn('0 failures', r.stdout)

    def test_unrecorded_color_still_fails(self):
        r = run('chart_check.py', os.path.join(FIX, 'charts-exception.html'), '--brand', os.path.join(FIX, 'brand-chart-slots.json'))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('entity: series "total" is drawn in 2 colors', r.stdout)
        self.assertNotIn('Exception used', r.stdout)


@unittest.skipUnless(HAVE_PW, 'playwright is not installed')
class LayoutCheck(unittest.TestCase):
    def test_no_page_is_not_run(self):
        r = run('layout_check.py', os.path.join(FIX, 'pages-section.html'), '--widths', '1280')
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn('NOT RUN', r.stdout)
        self.assertIn("'[data-page]'", r.stderr)
        self.assertNotIn('0 failures', r.stdout)

    def test_pages_option(self):
        r = run('layout_check.py', os.path.join(FIX, 'pages-section.html'), '--widths', '1280', '--pages', 'section.page')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('2 pages, 0 failures', r.stdout)
        self.assertIn('1 data-lead', r.stdout)
        self.assertIn('rule 2 not checked', r.stdout)


    def test_clipped_elements_are_not_overflow(self):
        r = run('layout_check.py', os.path.join(FIX, 'layout-clipped.html'), '--widths', '1280')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('1 pages, 0 failures', r.stdout)

    def test_caption_row_is_not_a_blank_band(self):
        r = run('layout_check.py', os.path.join(FIX, 'layout-stage-caption.html'), '--widths', '1280')
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertNotIn('page 1 ', r.stdout)
        self.assertIn('blank band of 40 px at the bottom', r.stdout)
        self.assertIn('1 failures', r.stdout)

    def test_stage_with_its_own_frame_has_no_band(self):
        r = run('layout_check.py', os.path.join(FIX, 'layout-stage-own-frame.html'), '--widths', '1280')
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertNotIn('page 1 ', r.stdout)
        self.assertIn('page 2 ', r.stdout)
        self.assertIn('2 failures', r.stdout)

    def test_svg_named_by_its_class(self):
        r = run('layout_check.py', os.path.join(FIX, 'layout-overflow-svg.html'), '--widths', '1280')
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('<svg.chart> runs', r.stdout)
        self.assertNotIn('[object', r.stdout)


@unittest.skipUnless(HAVE_PW, 'playwright is not installed')
class SystemCheck(unittest.TestCase):
    def test_no_size_tokens_says_not_checked(self):
        r = run('system_check.py', os.path.join(FIX, 'system-no-sizes.html'),
                '--tokens', os.path.join(FIX, 'tokens-no-sizes.css'))
        self.assertIn('NOT CHECKED: font sizes against a scale', r.stdout)
        self.assertIn('0 sizes', r.stdout)

    def test_wrong_use_tile_is_skipped(self):
        r = run('system_check.py', os.path.join(FIX, 'system-wrong-use.html'),
                '--brand', os.path.join(FIX, 'brand-colour.json'))
        self.assertIn('inside wrong-use tiles or data-off-system skipped', r.stdout)
        self.assertNotIn('255, 0, 255', r.stdout)

    def test_component_token_is_not_failed(self):
        r = run('system_check.py', os.path.join(FIX, 'system-component.html'), '--tokens', os.path.join(FIX, 'tokens-component.css'),
                '--brand', os.path.join(FIX, 'brand-component.json'))
        self.assertIn('2 values match a component token (not failed)', r.stdout)
        self.assertIn('20px  --tile-inset', r.stdout)
        self.assertIn('10px  --chip-gap', r.stdout)
        self.assertIn('spacing not on the scale: 1 values', r.stdout)
        self.assertIn('13px', r.stdout)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_two_versions_fail(self):
        r = run('system_check.py', os.path.join(FIX, 'system-versions.html'), '--tokens', os.path.join(FIX, 'tokens-component.css'))
        self.assertIn('version: the book states 2 versions; most pages say 2.0 (3 pages)', r.stdout)
        self.assertIn('1.9        pages 4', r.stdout)
        self.assertNotIn('0.9', r.stdout)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_no_version_says_not_checked(self):
        r = run('system_check.py', os.path.join(FIX, 'system-no-sizes.html'), '--tokens', os.path.join(FIX, 'tokens-no-sizes.css'))
        self.assertIn('NOT CHECKED: version', r.stdout)

    def test_custom_property_collision_fails(self):
        r = run('system_check.py', os.path.join(FIX, 'system-collision.html'), '--tokens', os.path.join(FIX, 'tokens-collision.css'))
        self.assertIn('custom properties declared with two kinds: 1', r.stdout)
        self.assertIn('--marker: color and length', r.stdout)
        self.assertIn('tokens-collision.css:2', r.stdout)
        self.assertIn('system-collision.html <style>:5', r.stdout)
        self.assertNotIn('--gap-x', r.stdout)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)


class SystemGuards(unittest.TestCase):
    """The parts of the two guards that need no browser."""

    def test_kinds(self):
        import system_check as sc
        self.assertEqual(sc.kind_of('6px'), 'length')
        self.assertEqual(sc.kind_of('#3366998C'), 'color')
        self.assertEqual(sc.kind_of('rgba(0, 0, 0, .5)'), 'color')
        self.assertEqual(sc.kind_of('240ms'), 'duration')
        self.assertEqual(sc.kind_of('1.5'), 'number')
        self.assertIsNone(sc.kind_of('var(--a)'))
        self.assertIsNone(sc.kind_of('calc(var(--a) / 2)'))

    def test_collisions_from_sources(self):
        import system_check as sc
        found = sc.prop_collisions([('a.css', ':root{--x:4px;--y:#fff}', 1), ('b.css', '.k{--x:red;--y:#000}', 1)])
        self.assertEqual([c['name'] for c in found], ['--x'])

    def test_version_minority(self):
        import system_check as sc
        hits = [{'page': p, 'version': v} for p, v in (('1', '3.1'), ('2', '3.1'), ('3', '3.0'), ('4', '3.1'))]
        _, main, minor = sc.version_report(hits)
        self.assertEqual(main, '3.1')
        self.assertEqual(minor, {'3.0': ['3']})


@unittest.skipUnless(HAVE_PW, 'playwright is not installed')
class EmbeddedPages(unittest.TestCase):
    def test_system_check_reads_embedded_page_once(self):
        r = run('system_check.py', os.path.join(FIX, 'embed-defect.html'), '--tokens', os.path.join(FIX, 'tokens-embed.css'))
        self.assertIn('1 embedded pages read, each once (embedded 2 times in all), 1 inside wrong-use examples or data-off-system skipped', r.stdout)
        self.assertIn('13px', r.stdout)
        self.assertIn('pages 3, 4 > embed/specimen-low.html', r.stdout)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_system_check_clean_embedded_page(self):
        r = run('system_check.py', os.path.join(FIX, 'embed-clean.html'), '--tokens', os.path.join(FIX, 'tokens-embed.css'))
        self.assertIn('1 embedded pages read', r.stdout)
        self.assertIn('all values are in the system', r.stdout)

    def test_contrast_reads_embedded_page(self):
        r = run('text_contrast.py', os.path.join(FIX, 'embed-defect.html'))
        self.assertIn('page 3, 4 > embed/specimen-low.html: floor: #111111 at 25% on #FAFAFA', r.stdout)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_contrast_clean_embedded_page(self):
        r = run('text_contrast.py', os.path.join(FIX, 'embed-clean.html'))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('1 embedded pages read', r.stdout)


@unittest.skipUnless(HAVE_PW, 'playwright is not installed')
class TextContrast(unittest.TestCase):
    def test_defects_are_found(self):
        r = run('text_contrast.py', os.path.join(FIX, 'contrast-defect.html'), '--brand', os.path.join(FIX, 'brand-contrast.json'))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('floor: #111111 at 40% on #FAFAFA (body): 2.60:1', r.stdout)
        self.assertIn('never: #2A9D8F on #FAFAFA', r.stdout)
        self.assertIn('page 1: gradient: 1 text', r.stdout)
        self.assertIn('1 inside wrong-use examples or data-off-system skipped', r.stdout)
        self.assertNotIn('#EEEEEE', r.stdout)

    def test_clean_page_passes(self):
        r = run('text_contrast.py', os.path.join(FIX, 'contrast-clean.html'), '--brand', os.path.join(FIX, 'brand-contrast.json'))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('2 texts read, 2 measured', r.stdout)

    def test_no_text_is_not_run(self):
        r = run('text_contrast.py', os.path.join(FIX, 'contrast-empty.html'))
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn('NOT RUN: no rendered text read', r.stderr)


@unittest.skipUnless(HAVE_PW and HAVE_PIXELS, 'needs Playwright, numpy and pillow')
class HoverContrast(unittest.TestCase):
    def check(self, name, *args):
        """Run the script on a fixture: (process, JSON report, names of the strips written)."""
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        out, strips = os.path.join(tmp, 'out.json'), os.path.join(tmp, 'strips')
        r = run('hover_contrast.py', os.path.join(FIX, name), '--json', out, '--strips', strips, *args)
        self.assertTrue(os.path.exists(out), r.stdout + r.stderr)
        with open(out) as fh:
            data = json.load(fh)
        return r, data, sorted(os.listdir(strips)) if os.path.isdir(strips) else []

    def test_still_label_passes(self):
        r, data, strips = self.check('hover-fill.html')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        res, = data['results']
        self.assertEqual(len(res['steps']), 19)   # 300 ms at 60 Hz
        self.assertEqual(res['text'], 'Request a quote')
        self.assertFalse(any(s['fail'] for s in res['steps']))
        self.assertAlmostEqual(res['steps'][0]['ratio'], 8.61, delta=0.1)   # #FFFFFF on #2B4C7E
        self.assertEqual(max(s['lost'] for s in res['steps']), 0)
        self.assertEqual(strips, [])

    def test_crossfade_fails_in_the_middle_only(self):
        r, data, strips = self.check('hover-crossfade.html')
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        res, = data['results']
        fails = [s['fail'] for s in res['steps']]
        self.assertFalse(fails[0] or fails[-1])
        self.assertAlmostEqual(res['steps'][0]['ratio'], 15.91, delta=0.1)   # #FFFFFF on #222222
        self.assertAlmostEqual(res['steps'][-1]['ratio'], 15.91, delta=0.1)
        self.assertTrue(fails[len(fails) // 2])
        self.assertEqual(res['worst']['at'], 0.5)
        self.assertLess(res['worst']['ratio'], 1.1)
        self.assertEqual(len(strips), 1)
        self.assertTrue(strips[0].endswith('.png'))

    def test_sweep_breaks_the_letters(self):
        r, data, strips = self.check('hover-sweep.html')
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        res, = data['results']
        self.assertFalse(res['steps'][0]['fail'] or res['steps'][-1]['fail'])
        self.assertGreater(res['worst']['lost'], 0.25)
        self.assertEqual(len(strips), 1)

    def test_no_transition_is_skipped(self):
        r, data, strips = self.check('hover-none.html')
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertEqual(data['results'], [])
        self.assertIn('1 elements that do not change', r.stdout)
        self.assertIn('NOT RUN', r.stderr)

    def test_fast_edge_is_caught_by_default(self):
        r, data, strips = self.check('hover-fast-edge.html')
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        res, = data['results']
        self.assertEqual(res['stepCount'], 29)   # 460 ms at 60 Hz
        self.assertIn('(460 ms, 29 steps)', r.stdout)
        self.assertEqual(len(strips), 1)
        r, _, strips = self.check('hover-fast-edge.html', '--steps', '9')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(strips, [])

    def test_step_count_and_strip_choice(self):
        import hover_contrast as hc
        self.assertEqual(hc.step_count(50), (9, False))
        self.assertEqual(hc.step_count(460), (29, False))
        self.assertEqual(hc.step_count(2000), (121, False))
        self.assertEqual(hc.step_count(5000), (121, True))
        self.assertEqual(hc.step_count(5000, 9), (9, False))
        steps = [{'fails': [1] if 10 <= i <= 12 else []} for i in range(29)]
        shown = hc.pick(steps, 11)
        self.assertEqual(len(shown), 9)
        self.assertTrue({0, 10, 11, 12, 28} <= set(shown))
        many = hc.pick([{'fails': [1]}] * 29, 20)
        self.assertEqual(len(many), 9)
        self.assertTrue({0, 20, 28} <= set(many))

    def test_page_script_does_not_disturb_the_measurement(self):
        """From the hover on, a script swaps the ground every 40 ms; every state of it is legible."""
        r, data, _ = self.check('hover-timer.html')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(max(s['lost'] for s in data['results'][0]['steps']), 0)

    def test_name_is_read_when_measured(self):
        """The link sits in a menu that is closed at load and opens when the button before it is hovered."""
        r, data, _ = self.check('hover-menu.html', '--steps', '3')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual({x['element']: x['text'] for x in data['results'] + data['notes']},
                         {'button#open': 'Menu', 'a#item': 'About Who we are', 'a#icon': 'Search', 'a#basket': 'Basket'})

    def test_options(self):
        r, data, _ = self.check('hover-crossfade.html', '--steps', '3')
        self.assertEqual([s['at'] for s in data['results'][0]['steps']], [0, 0.5, 1])
        r, data, _ = self.check('hover-crossfade.html', '--reduced')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual([s['at'] for s in data['results'][0]['steps']], [1])
        self.assertNotIn('with reduced motion (', r.stdout)  # a change of color may stay
        r, _, _ = self.check('hover-lift.html', '--reduced')
        self.assertIn('still moves with reduced motion (transform, 300 ms)', r.stdout)


class RulesRecord(unittest.TestCase):
    def test_page_says_more_and_token_differs(self):
        r = run('rules_check.py', os.path.join(FIX, 'brand-record.json'), os.path.join(FIX, 'record-defect.html'))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('type.caps: the page says more than the record (page 2). Record: "Headlines are never set in capitals." '
                      'Page: "Headlines are never set in capitals, except in the masthead."', r.stdout)
        self.assertIn('--quick: the record says 150ms (motion.tokens[0]), the book declares 200ms (record-defect.html <style>:3)', r.stdout)
        self.assertNotIn('--gutter', r.stdout.split('## Proposals')[0])  # the @media override is not compared
        self.assertNotIn('logo.min: the page says more', r.stdout)  # a second sentence is not an addition

    def test_clean_record(self):
        r = run('rules_check.py', os.path.join(FIX, 'brand-record.json'), os.path.join(FIX, 'record-clean.html'))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('tokens: 3 recorded with a value, 3 root declarations of them in the book compared', r.stdout)

    def test_mapping(self):
        import rules_check as rc
        rec = rc.recorded_tokens({'tokens': {'--a': '1px'}, 'x': [{'name': '--b', 'hex': '#ABC'}, {'token': 'palette.c', 'hex': '#000000'},
                                                                   {'name': '--d', 'value': 8}, {'name': '--e', 'px': 4}]})
        self.assertEqual(sorted(rec), ['--a', '--b', '--e'])
        self.assertEqual(rec['--e'][0], '4px')
        self.assertEqual(rc.norm_value('#ABC'), '#aabbcc')
        self.assertEqual([d[0] for d in rc.root_declarations(':root{--a:1px}.k{--a:2px}@media print{:root{--a:3px}}html{--b:0}')], ['--a', '--b'])


@unittest.skipUnless(HAVE_PW and HAVE_MD, 'playwright or markdown is not installed')
class AuditPdfHighlight(unittest.TestCase):
    """The red box dims the page image around it; it must not dim the card's text."""

    def test_text_stays_black(self):
        import audit_pdf
        from playwright.sync_api import sync_playwright
        tmp = tempfile.mkdtemp()
        try:
            pages = os.path.join(tmp, 'pages')
            os.makedirs(pages)
            with sync_playwright() as p:
                b = p.chromium.launch()
                pg = b.new_page(viewport={'width': 800, 'height': 500})
                pg.set_content('<body style="margin:0;background:#3a6ea5"></body>')
                pg.screenshot(path=os.path.join(pages, 'p001.png'))
                with open(os.path.join(FIX, 'audit', 'audit-findings.md'), encoding='utf-8') as fh:
                    findings = audit_pdf.parse_findings(fh.read())
                cards = ''.join(audit_pdf.card(f, pages) for f in findings)
                pg.set_viewport_size({'width': 700, 'height': 2400})
                pg.set_content(f'<style>{audit_pdf.CSS}</style>{cards}')
                for i in range(len(findings)):
                    shot = pg.locator('.shot').nth(i)
                    self.assertEqual(shot.evaluate('e => getComputedStyle(e).overflow'), 'hidden')
                    # the evidence and fix text under the image: its darkest pixel must be near black
                    label = pg.locator('.card').nth(i).locator('.lab').first
                    png = label.screenshot()
                    self.assertLess(darkest(png), 120, f'card {i + 1}: label text is washed out')
                    fix = pg.locator('.card').nth(i).locator('p').last
                    self.assertLess(darkest(fix.screenshot()), 40, f'card {i + 1}: fix text is washed out')
                b.close()
        finally:
            shutil.rmtree(tmp)


class AuditPdfOutputs(unittest.TestCase):
    """Every place a finding names is outlined, the fix prompt comes last, and the report is checked for plain language."""

    def test_regions_parse_several_boxes_and_pages(self):
        import audit_pdf
        self.assertEqual(audit_pdf.parse_regions('0.1,0.2,0.3,0.1; 0.1,0.6,0.3,0.1', '4'),
                         {4: [(0.1, 0.2, 0.3, 0.1), (0.1, 0.6, 0.3, 0.1)]})
        self.assertEqual(audit_pdf.parse_regions('0.1,0.1,0.2,0.2; 7: 0.5,0.5,0.2,0.2', '4, 7'),
                         {4: [(0.1, 0.1, 0.2, 0.2)], 7: [(0.5, 0.5, 0.2, 0.2)]})
        self.assertEqual(audit_pdf.parse_regions('', '4'), {})

    def test_every_named_place_is_outlined_and_clear(self):
        import audit_pdf
        from playwright.sync_api import sync_playwright
        tmp = tempfile.mkdtemp()
        try:
            pages = os.path.join(tmp, 'pages')
            os.makedirs(pages)
            with sync_playwright() as p:
                b = p.chromium.launch()
                pg = b.new_page(viewport={'width': 800, 'height': 500})
                for n in (1, 2):
                    pg.set_content('<body style="margin:0;background:#3a6ea5"></body>')
                    pg.screenshot(path=os.path.join(pages, f'p{n:03d}.png'))
                with open(os.path.join(FIX, 'audit', 'audit-findings.md'), encoding='utf-8') as fh:
                    findings = {f['id']: f for f in audit_pdf.parse_findings(fh.read())}
                pg.set_viewport_size({'width': 700, 'height': 1600})
                # two values on one page: two boxes, both outside the dimming
                pg.set_content(f'<style>{audit_pdf.CSS}body{{margin:0}}</style>{audit_pdf.card(findings["F-02"], pages)}')
                self.assertEqual(pg.locator('.box').count(), 2)
                shot = pg.locator('.shot').bounding_box()
                for top in (0.39, 0.69):
                    inside = pg.screenshot(clip={'x': shot['x'] + shot['width'] * 0.70, 'y': shot['y'] + shot['height'] * (top + 0.02), 'width': 4, 'height': 2})
                    self.assertTrue(near(pixel(inside), (0x3a, 0x6e, 0xa5)), f'box at {top} is dimmed: {pixel(inside)}')
                outside = pg.screenshot(clip={'x': shot['x'] + shot['width'] * 0.20, 'y': shot['y'] + shot['height'] * 0.55, 'width': 4, 'height': 2})
                self.assertFalse(near(pixel(outside), (0x3a, 0x6e, 0xa5)), 'the page around the boxes is not dimmed')
                # a box on the finding's second page: the card shows that page as well
                pg.set_content(f'<style>{audit_pdf.CSS}</style>{audit_pdf.card(findings["F-04"], pages)}')
                self.assertEqual(pg.locator('.shot').count(), 2)
                self.assertEqual(pg.locator('.shot').nth(1).locator('.box').count(), 1)
                self.assertEqual(pg.locator('.shot').nth(0).locator('.box').count(), 0)
                b.close()
        finally:
            shutil.rmtree(tmp)

    def test_fix_prompt_is_the_last_section(self):
        import audit_pdf
        doc, info = audit_pdf.build_html(os.path.join(FIX, 'audit'))
        self.assertTrue(info['fix_prompt'])
        self.assertLess(doc.index('id="revision-request"'), doc.index('id="fix-prompt"'))
        self.assertEqual(doc.rindex('<section'), doc.index('<section class="part" id="fix-prompt"'))
        tmp = tempfile.mkdtemp()
        try:
            for n in ('audit-report.md', 'audit-findings.md', 'revision-request.md'):
                shutil.copy(os.path.join(FIX, 'audit', n), tmp)
            doc, info = audit_pdf.build_html(tmp)
            self.assertFalse(info['fix_prompt'])
            self.assertNotIn('id="fix-prompt"', doc)
        finally:
            shutil.rmtree(tmp)

    def test_plain_language_notes(self):
        import audit_pdf
        with open(os.path.join(FIX, 'audit', 'audit-report.md'), encoding='utf-8') as fh:
            self.assertEqual(audit_pdf.plain_language_notes(fh.read()), [])
        notes = audit_pdf.plain_language_notes(
            '## Verdict\nRevise and resubmit, 61/100. The rubric caps it.\n\n## Scores\n'
            '| Area | Weight | Score | Points | Why |\n|---|---|---|---|---|\n'
            '| Applicability | 10 | 2 | 5.0 | F-07: the rubric caps this at 2 |\n'
            '| **Total** | 100 | | 61 | |\n')
        self.assertEqual(len(notes), 4, notes)
        self.assertTrue(any('no one-line meaning' in n for n in notes))
        self.assertTrue(any('opens with finding numbers' in n for n in notes))
        self.assertTrue(any(n.startswith('verdict') for n in notes))


class ClaimsFigures(unittest.TestCase):
    """What reads as a claim, without a browser."""
    def kinds(self, text, copy=True):
        import claims_check as c
        return [(f['value'], f['kind']) for f in c.figures(text, copy)[0]]

    def test_any_trade_and_any_language(self):
        for text in ('99.99% uptime', '30% less energy', '%99,99 eri\u015filebilirlik', '300+ stores', "300'den fazla \u015fube", '40 branches',
                     '28 ki\u015filik ekip', '2,487 milyar TL tasarruf', '$2M saved', '3 million transactions', '10,000 teams', '3x faster', '50 kW per rack',
                     '120 rooms in Lisbon', 'ISO 14001', 'SOC 2', 'since 2019', 'Uptime: 99.9%'):
            self.assertTrue(self.kinds(text), text)

    def test_what_is_not_a_claim(self):
        for text in ('Logo 24 px', '1920 \u00d7 1080', '16:9', 'contrast 4.5:1', '01 Logo', '#0B0C0C', 'v1.2', '14 January', '14 Ocak', '2 of 4', '4,5 mm'):
            self.assertEqual(self.kinds(text), [], text)

    def test_figure_and_unit_in_two_elements(self):
        self.assertEqual(self.kinds('2,487 \u2022 milyar TL', copy=False), [('2,487 milyar TL', 'try billion')])
        self.assertEqual(self.kinds('% \u2022 85', copy=False), [('% 85', 'percent')])
        self.assertTrue(self.kinds('500 \u2022 stores'))

    def test_unjudged_is_listed(self):
        import claims_check as c
        self.assertEqual(c.figures('Your cart: 129,00 \u20ac'), ([], ['129,00 \u20ac']))

    def test_mockup_needs_a_known_noun(self):
        self.assertEqual(self.kinds('7 \u015fube', copy=False), [])
        self.assertTrue(self.kinds('7 stores', copy=False))


@unittest.skipUnless(HAVE_PW, 'playwright is not installed')
class ClaimsCheck(unittest.TestCase):
    def check(self, name):
        return run('claims_check.py', os.path.join(FIX, name), '--brand', os.path.join(FIX, 'brand-claims.json'))

    def test_published_in_any_spelling(self):
        r = self.check('claims-clean.html')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('every statement read is published', r.stdout)
        self.assertIn('7 data-copy blocks', r.stdout)

    def test_unpublished_is_found(self):
        r = self.check('claims-defect.html')
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        for v in ('99.9%', '30%', '40 ', '2,487 milyon TL', '300 ', '$2M', 'ISO 9001', '\u0130zmir \u00b7 yay\u0131nda'):
            self.assertIn(v, r.stdout)
        self.assertIn('8 statements not in voice.publishedClaims', r.stdout)
        self.assertIn('read these yourself: 129,00 \u20ac (p1)', r.stdout)

    def test_nothing_marked_is_not_a_pass(self):
        r = self.check('claims-unmarked.html')
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn('NOT CHECKED: figures', r.stdout)
        self.assertIn('40%', r.stdout)
        self.assertNotIn('is published', r.stdout)


@unittest.skipUnless(HAVE_PW, 'playwright is not installed')
class TextOnText(unittest.TestCase):
    def test_only_the_fault_a_reader_sees(self):
        r = run('layout_check.py', os.path.join(FIX, 'layout-text-overlap.html'), '--widths', '1280')
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('4 pages, 1 failures', r.stdout)
        self.assertIn('page 1      rule overlap', r.stdout)
        self.assertIn('"A caption under a picture" and "The first column of a table"', r.stdout)


@unittest.skipUnless(HAVE_PW, 'playwright is not installed')
class Easing(unittest.TestCase):
    def check(self, *args):
        return run('system_check.py', os.path.join(FIX, 'system-easing.html'), *args)

    def test_curve_that_is_no_token_fails(self):
        for args in (('--tokens', os.path.join(FIX, 'tokens-easing.css')), ('--brand', os.path.join(FIX, 'brand-easing.json'))):
            r = self.check(*args)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn('2 durations, 2 easings', r.stdout)
            self.assertIn('easing not a motion token: 3 values', r.stdout)
            part = r.stdout.split('easing not a motion token')[1]
            self.assertIn('  ease  ', part)
            self.assertIn('cubic-bezier(0.4, 0, 1, 1)', part)
            self.assertRegex(part, r'linear +1 uses')  # once, not the loop

    def test_no_curve_token_says_not_checked(self):
        r = self.check('--tokens', os.path.join(FIX, 'tokens-component.css'))
        self.assertIn('NOT CHECKED: easing', r.stdout)


class MotionCurve(unittest.TestCase):
    def test_curve_against_a_reference(self):
        # progress at 10, 25, 50, 75 and 90% of the time, from bezier-easing (github.com/gre/bezier-easing)
        import motion_curve as m
        for p, want in (((.2, 0, 0, 1), (.15625, .60722, .87783, .97548, .99646)), ((.34, 1.56, .64, 1), (.40393, .81629, 1.0874, 1.05965, 1.01262)),
                        ((0, 0, 1, .5), (None, None, .3125, None, None))):
            f = m.bezier(p)
            for x, y in zip((.1, .25, .5, .75, .9), want):
                if y is not None:
                    self.assertAlmostEqual(f(x), y, 4)

    def test_each_character_keeps_its_own_limit(self):
        import motion_curve as m
        for c in m.CHARACTERS:
            b = {'motion': {'character': {'id': c['id'], 'by': 'x', 'date': '2026-01-10'}, 'tokens': c['tokens']}}
            self.assertEqual(m.check(b)[0], [], c['id'])

    def test_words_find_their_character(self):
        import motion_curve as m
        opts, unknown = m.propose(['Calm', 'g\u00fcvenilir', 'purple'])
        self.assertEqual((opts[0]['id'], opts[0]['recommended'], unknown), ('calm', True, ['purple']))
        self.assertGreaterEqual(len(opts), 2)
        self.assertFalse(m.propose(['purple'])[0][0]['recommended'])

    def test_a_bounce_in_a_calm_brand_fails(self):
        tmp = tempfile.mkdtemp()
        try:
            f = os.path.join(tmp, 'brand.json')
            b = {'motion': {'character': {'id': 'calm', 'by': 'Brand owner', 'date': '2026-01-10', 'exempt': ['--line']},
                            'tokens': {'--fast': '150ms', '--line': '4s', '--long': '900ms', '--enter': 'cubic-bezier(.34, 1.56, .64, 1)'}}}
            json.dump(b, open(f, 'w'))
            r = run('motion_curve.py', 'check', '--brand', f)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn('--enter: cubic-bezier(.34, 1.56, .64, 1) goes 9.8% past its end, the calm character allows 0%', r.stdout)
            self.assertIn('--long: 900ms is outside the calm range of 150 to 600 ms', r.stdout)
            self.assertIn('2 failures', r.stdout)
            json.dump({'motion': {}}, open(f, 'w'))
            self.assertEqual(run('motion_curve.py', 'check', '--brand', f).returncode, 2)
        finally:
            shutil.rmtree(tmp)

    def test_drawing_is_valid_svg(self):
        import motion_curve as m
        import xml.dom.minidom as x
        d = x.parseString(m.svg('cubic-bezier(.34, 1.56, .64, 1)', 300, frames=5))
        self.assertEqual(len(d.getElementsByTagName('rect')), 5)


@unittest.skipUnless(HAVE_PW and HAVE_PIXELS, 'playwright, numpy or pillow is not installed')
class MotionRead(unittest.TestCase):
    def page(self, name, *more):
        return run('motion_read.py', 'page', os.path.join(FIX, name), *more)

    def test_page_is_read(self):
        r = self.page('motion-page.html')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('MOVES ON ITS OWN  span', r.stdout)
        self.assertIn('height (1)', r.stdout)
        self.assertNotIn('ease-in', r.stdout)  # the wrong-use tile

    def test_less_motion(self):
        r = self.page('motion-page.html', '--reduced')
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('STILL MOVES  div.card: transform', r.stdout)
        self.assertNotIn('div.card: opacity', r.stdout)
        r = self.page('motion-page-reduced.html', '--reduced')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('1 change of color or opacity stays', r.stdout)

    def test_movement_no_stylesheet_names_is_found(self):
        tmp = tempfile.mkdtemp()
        try:
            f = os.path.join(tmp, 'script.html')
            open(f, 'w').write('<body><div id=a style="position:absolute;width:200px;height:200px;background:#000"></div>'
                               '<script>let x=0;setInterval(()=>{x+=40;a.style.left=x%900+"px"},100)</script></body>')
            r = run('motion_read.py', 'page', f, '--reduced')
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn('no stylesheet names', r.stdout)
        finally:
            shutil.rmtree(tmp)

    def test_nothing_to_read_is_not_a_pass(self):
        self.assertEqual(self.page('claims-clean.html').returncode, 2)

    PAGE = ('<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Example</title><style>body{margin:0;font:16px/1.5 sans-serif}'
            'section{height:900px;padding:40px;box-sizing:border-box}%s</style></head><body>%s' +
            ''.join('<section id="s%d"><h2>Part %d</h2><p>Text of the part</p></section>' % (i, i) for i in range(1, 6)) + '<script>%s</script></body></html>')
    TURNS = "addEventListener('scroll',()=>a.style.transform=`translateX(${scrollY/4}px) rotate(${scrollY/20}deg)`)"
    BOX = '#a{position:fixed;left:80px;top:300px;width:120px;height:120px;background:#ccc}'

    def scrolled(self, css='', body='', script='', *more, **brand):
        """Runs the script on a page of five screens; brand=... is written to a brand.json beside it."""
        tmp = tempfile.mkdtemp()
        try:
            f = os.path.join(tmp, 'page.html')
            with open(f, 'w', encoding='utf-8') as h:
                h.write(self.PAGE % (css, body, script))
            if brand:
                with open(os.path.join(tmp, 'brand.json'), 'w', encoding='utf-8') as h:
                    json.dump(brand, h)
                more += ('--brand', os.path.join(tmp, 'brand.json'))
            return run('motion_read.py', 'page', f, *more)
        finally:
            shutil.rmtree(tmp)

    def test_what_a_script_moves_while_the_page_is_scrolled(self):
        r = self.scrolled(self.BOX, '<div id="a"></div>', self.TURNS, '--reduced')
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertRegex(r.stdout, r'STILL MOVES  div#a: 25 px sideways and 5 degrees for every 100 px')
        r = self.scrolled(self.BOX, '<div id="a"></div>', self.TURNS)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('MOVES WITH THE PAGE  div#a', r.stdout)
        self.assertNotIn('NOT READ', r.stdout)

    def test_what_a_scroll_timeline_moves(self):
        css = self.BOX + '#a{animation:go linear both;animation-timeline:scroll()}@keyframes go{to{transform:translateX(900px)}}'
        r = self.scrolled(css, '<div id="a"></div>', '', '--reduced')
        if 'fits its screen' in r.stdout or 'a: ' not in r.stdout:
            self.skipTest('this Chromium has no scroll timeline')
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('STILL MOVES  div#a', r.stdout)

    def test_a_part_that_goes_by_at_another_speed(self):
        r = self.scrolled('#a{width:300px;height:200px;background:#ccc}', '<section><div id="a"></div></section>',
                          "addEventListener('scroll',()=>a.style.transform=`translateY(${scrollY*.4}px)`)", '--reduced')
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("40 px beside the page's own speed", r.stdout)

    def test_what_stands_still_or_changes_once_is_not_a_movement(self):
        css = ('header{position:fixed;top:0;left:0;right:0;height:80px;background:#fff}header.small{height:56px}html{scroll-padding-top:72px}'
               '.side{position:sticky;top:100px;width:200px;height:120px;background:#ccc}p{opacity:.2;transition:opacity 200ms linear}p.on{opacity:1}')
        r = self.scrolled(css, '<header id="h"><a href="#s3">Part 3</a></header><section style="height:1800px"><div class="side">Stays</div></section>',
                          "addEventListener('scroll',()=>{h.classList.toggle('small',scrollY>100);document.querySelectorAll('p').forEach(p=>p.classList.toggle('on',p.getBoundingClientRect().top<700))})",
                          '--reduced')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('nothing in it moves on top of that', r.stdout)
        self.assertNotIn('UNDER THE HEADER', r.stdout)

    def test_an_exception_needs_its_reason(self):
        bar = '<div id="a" style="position:fixed;top:0;left:0;height:4px;width:0;background:#000" data-scroll-ok="%s"></div>'
        move = "addEventListener('scroll',()=>a.style.width=scrollY/40+'%')"
        r = self.scrolled('', bar % 'shows how far one has read', move, '--reduced')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('kept on purpose  div#a', r.stdout)
        self.assertEqual(self.scrolled('', bar % '', move, '--reduced').returncode, 1)

    def test_a_page_that_takes_the_wheel(self):
        own = ("let t=0,y=0;addEventListener('wheel',e=>{e.preventDefault();t=Math.min(3000,t+e.deltaY)},{passive:false});"
               "(function k(){y+=(t-y)*.08;if(Math.abs(t-y)>.5)scrollTo(0,y);requestAnimationFrame(k)})()")
        r = self.scrolled('', '', own, motion={'scroll': {'page': 'native', 'drives': []}})
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('TAKES THE WHEEL', r.stdout)
        self.assertIn('NOT AS DECIDED', r.stdout)

    def test_a_page_that_draws_its_own_scrolling_is_not_a_pass(self):
        r = self.scrolled('html,body{height:100%;overflow:hidden}', '', "addEventListener('wheel',e=>{e.preventDefault();document.body.style.marginTop=-e.deltaY+'px'},{passive:false})", '--reduced')
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn('not a pass', r.stdout)

    def test_the_owner_decided_that_scrolling_moves_nothing(self):
        args = (self.BOX, '<div id="a"></div>', self.TURNS)
        r = self.scrolled(*args, motion={'scroll': {'page': 'native', 'drives': []}})
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('scrolling moves nothing, and it moves div#a', r.stdout)
        r = self.scrolled(*args, motion={'scroll': {'page': 'native', 'drives': [{'what': 'the box', 'tells': 'a place'}]}})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_a_title_under_the_header(self):
        css = 'header{position:fixed;top:0;left:0;right:0;height:72px;background:#fff}section{padding-top:8px}'
        head = '<header><a href="#s3">Part 3</a></header>'
        r = self.scrolled(css, head)
        self.assertIn('UNDER THE HEADER  a link to #s3', r.stdout)
        self.assertIn('at least 72 px', r.stdout)
        r = self.scrolled(css, head, logo={'header': {'scrolled': {'barPx': 72, 'anchorPx': 88}}})
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('NOT AS DECIDED', r.stdout)
        self.assertNotIn('UNDER THE HEADER', self.scrolled(css + 'html{scroll-padding-top:88px}', head).stdout)

    def test_a_recording_gives_back_the_movement_it_shows(self):
        try:
            import cv2
        except ImportError:
            self.skipTest('opencv is not installed')
        import numpy as np
        import motion_curve as mc
        tmp = tempfile.mkdtemp()
        try:
            for curve, ms, over in (('cubic-bezier(.2, 0, 0, 1)', 400, 0), ('cubic-bezier(.34, 1.56, .64, 1)', 500, 9.8)):
                f, path = mc.bezier(mc.parse(curve)), os.path.join(tmp, f'{ms}.mp4')
                w = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*'mp4v'), 60, (640, 160))
                if not w.isOpened():
                    self.skipTest('this opencv cannot write a recording')
                for i in range(66):
                    im = np.full((640, 2560, 3), 255, np.uint8)
                    x = int(round((40 + f(min(1, max(0, (i / 60 - .3) / (ms / 1000)))) * 480) * 4))
                    cv2.rectangle(im, (x, 200), (x + 192, 392), (90, 60, 20), -1)
                    w.write(cv2.resize(im, (640, 160), interpolation=cv2.INTER_AREA))
                w.release()
                out = os.path.join(tmp, 'out.json')
                r = run('motion_read.py', 'video', path, '--json', out)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                d = json.load(open(out))
                self.assertAlmostEqual(d['ms'], ms, delta=20)
                self.assertAlmostEqual(d['overshoot'], over, delta=.6)
                self.assertEqual(mc.parse(d['curve']), mc.parse(curve))
        finally:
            shutil.rmtree(tmp)


class TokensExport(unittest.TestCase):
    def export(self, name, *more):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        r = run('tokens_export.py', os.path.join(FIX, name), '--out', tmp, *more)
        return r, lambda f: open(os.path.join(tmp, f), encoding='utf-8').read()

    def test_light_and_dark(self):
        r, read = self.export('brand-modes.json')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        light, dark = read('tokens.css').split('.dark, [data-theme="dark"]')
        self.assertIn('--brand-color-text: #101418;', light)
        self.assertIn('--brand-color-text: #FAFAF7;', dark)
        self.assertNotIn('--spacing-8:', read('tailwind.css'))  # would change what Tailwind's own p-8 means
        self.assertIn('--spacing-space-8: var(--brand-space-8);', read('tailwind.css'))
        self.assertIn(':root, .dark, [data-theme="dark"] {', read('shadcn.css'))  # a dark section inside a light page
        self.assertIn('--primary-foreground: var(--brand-color-on-primary);', read('shadcn.css'))
        d = json.loads(read('tokens.tokens.json'))
        self.assertEqual(d['color']['dark']['text']['$value']['hex'], '#fafaf7')
        self.assertEqual(d['easing']['settle']['$value'], [.2, 0, 0, 1])
        self.assertEqual(d['duration']['fast']['$value'], {'value': 150.0, 'unit': 'ms'})

    def test_a_role_without_its_dark_value_is_not_sent(self):
        r, _ = self.export('brand-modes-defect.json')
        self.assertEqual(r.returncode, 1)
        self.assertIn('muted: a value for light, none for dark', r.stdout)
        self.assertIn('dark: text on ground 2.86:1, needs 4.5:1 (WCAG 2.2, 1.4.3)', r.stdout)
        self.assertEqual(r.stdout.count('line'), 1)

    def test_no_modes_is_not_a_pass(self):
        self.assertEqual(self.export('brand-record.json')[0].returncode, 2)


@unittest.skipUnless(HAVE_PW and HAVE_PIXELS, 'playwright, numpy or pillow is not installed')
class SingleFile(unittest.TestCase):
    def make(self, name, *more):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        out = os.path.join(tmp, 'one.html')
        r = run('single_file.py', os.path.join(FIX, 'single', name), '--out', out, *more)
        return r, open(out, encoding='utf-8').read()

    def test_everything_is_inside_and_looks_the_same(self):
        r, s = self.make('book.html')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('Read: 3 pages, 1 embedded. Compared as pictures: 3', r.stdout)
        self.assertIn('srcdoc=', s)
        self.assertIn('<code>src="photo.png"</code>', s)  # an example of code stays an example
        self.assertIn('Written by a script', s)

    def test_smaller_leaves_the_logo_alone(self):
        import base64
        r, s = self.make('book.html', '--smaller')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        logo = open(os.path.join(FIX, 'single', 'logo', 'mark.svg'), 'rb').read()
        self.assertIn(base64.b64encode(logo).decode(), s)

    def test_what_is_missing_is_named(self):
        r, _ = self.make('book-defect.html')
        self.assertEqual(r.returncode, 1)
        self.assertIn('not found: css/gone.css', r.stdout)
        self.assertIn('on the internet, not put in: https://example.com/x.png', r.stdout)


class Sentences(unittest.TestCase):
    def test_cut(self):
        import book_text as t
        self.assertEqual(t.sentences('Use 3.5 mm. Not less, e.g. on a pen. \u201cWhy?\u201d Because.'), ['Use 3.5 mm.', 'Not less, e.g. on a pen.', '\u201cWhy?\u201d', 'Because.'])
        self.assertEqual(t.sentences('Logo, renk vb. \u00f6\u011feler. \u0130kinci c\u00fcmle.'), ['Logo, renk vb. \u00f6\u011feler.', '\u0130kinci c\u00fcmle.'])


@unittest.skipUnless(HAVE_PW, 'playwright is not installed')
class BookText(unittest.TestCase):
    def compare(self, a, b):
        return run('book_text.py', 'compare', os.path.join(FIX, a), os.path.join(FIX, b))

    def test_the_same_book(self):
        r = self.compare('text-source.html', 'text-source.html')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_an_added_page_does_not_change_the_others(self):
        r = self.compare('text-published.html', 'text-source.html')
        self.assertEqual(r.returncode, 1)
        self.assertIn('pages with other text: 1 (places with another figure: 1, stricter or looser: 0); with other pictures: 0; only published: 1; only in the source: 0', r.stdout)
        self.assertIn('published: Keep 32 px on every side.', r.stdout)
        self.assertIn('source: Keep 24 px on every side.', r.stdout)
        self.assertIn('Only in the published edition: 2 \u00b7 A page a colleague added', r.stdout)

    def test_sheet(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        out = os.path.join(tmp, 'text.md')
        r = run('book_text.py', 'sheet', os.path.join(FIX, 'text-source.html'), '--out', out)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('1 longer than 25 words, 1 runs of very short sentences, 1 printed on more than one page', r.stdout)
        s = open(out, encoding='utf-8').read()
        self.assertIn('- Reason Closer than this, the logo reads as part of what stands beside it.', s)  # kept apart by a margin only


@unittest.skipUnless(HAVE_PW, 'playwright is not installed')
class TemplateCheck(unittest.TestCase):
    def check(self, folder, *more):
        d = os.path.join(FIX, 'templates')
        return run('template_check.py', os.path.join(d, folder), '--brand', os.path.join(d, 'brand.json'), *more)

    def test_good(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        r = self.check('good', '--sheet', os.path.join(tmp, 's.png'))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertGreater(os.path.getsize(os.path.join(tmp, 's.png')), 1000)

    def test_every_fault_once(self):
        r = self.check('bad')
        self.assertEqual(r.returncode, 1)
        for w in ('size: 1080 x 1300 px', '"library.example" is 20 px from the edge', '"Cut off" is cut off', 'reaches the eye at 7.9 px', 'logo: none found', '#C71585', 'text runs out of h1'):
            self.assertEqual(r.stdout.count(w), 1, w + '\n' + r.stdout)
        self.assertNotIn('Meant to leave', r.stdout)


@unittest.skipUnless(HAVE_PW, 'playwright is not installed')
class DirectionBoard(unittest.TestCase):
    def test_language_and_typography(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        mark = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 4 4"><rect width="4" height="4"/></svg>'
        open(os.path.join(tmp, 'a.svg'), 'w').write(mark)
        opt = lambda i, *s: {'id': i, 'title': f'Idea {i}', 'reason': 'From its own data.', 'meaning': 'One bar is one shelf.', 'sample': 'a.svg', 'applied': [{'name': n, 'file': 'a.svg'} for n in s]}
        d = {'brand': {'name': 'Example', 'colors': {'primary': '#0F5C4A'}}, 'lang': 'tr', 'labels': {'Option': 'Se\u00e7enek'},
             'language': {'options': [opt('A', 'Post', 'Poster'), opt('B', 'Post')]},
             'typography': {'letters': '\u011f\u0131', 'options': [{'id': 'A', 'title': 'Not there', 'reason': 'x', 'display': {'family': 'No Such Face 123'}}]}}
        json.dump(d, open(os.path.join(tmp, 'd.json'), 'w'))
        r = run('direction_board.py', 'render', os.path.join(tmp, 'd.json'), '--out', os.path.join(tmp, 'b.html'), '--png', os.path.join(tmp, 'b.png'))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('different surfaces: Post, Poster; Post', r.stdout)
        self.assertIn('option A: No Such Face 123 did not load', r.stdout)
        s = open(os.path.join(tmp, 'b.html'), encoding='utf-8').read()
        self.assertIn('Se\u00e7enek B', s)
        self.assertIn('license not recorded', s)


class RuleReasons(unittest.TestCase):
    def test_reason_is_asked_for_and_must_be_printed(self):
        a = (os.path.join(FIX, 'brand-why.json'), os.path.join(FIX, 'record-why.html'))
        r = run('rules_check.py', *a, '--why')
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('b: its reason is recorded but not printed under it (page 3)', r.stdout)
        self.assertIn('c: standard, but no evidence (the standard and its clause) is recorded', r.stdout)
        self.assertIn('d: no reason (why) is recorded', r.stdout)
        self.assertNotIn('- a: ', r.stdout.split('## Proposals')[0])  # rule and reason in one paragraph is as recorded
        self.assertIn('3 failures', r.stdout)

    def test_without_the_flag_it_is_a_note(self):
        r = run('rules_check.py', os.path.join(FIX, 'brand-record.json'), os.path.join(FIX, 'record-clean.html'))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('2 of 2 rules have no reason (why) recorded', r.stdout)


class BrandSkill(unittest.TestCase):
    REC = os.path.join(FIX, 'brand-skill-record.json')

    def test_build_write_check_and_use(self):
        tmp = tempfile.mkdtemp()
        try:
            out = os.path.join(tmp, 'ornek-is-brand')
            r = run('brand_skill.py', 'build', self.REC, '--out', out, '--book', os.path.join(FIX, 'record-clean.html'))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn('3 rules on 3 surfaces', r.stdout)
            self.assertIn('1 proposals left out', r.stdout)
            read = lambda *p: open(os.path.join(out, *p), encoding='utf-8').read()
            self.assertIn('- Body text has a contrast of at least 4.5:1. (Standard: WCAG 2.2, 1.4.3)\n  Reason: People with low vision', read('references', 'rules', 'social.md'))
            self.assertNotIn('never shows a photo', read('references', 'rules', 'social.md'))
            self.assertNotIn('nobody outside', read('assets', 'brand.json'))
            self.assertNotIn('Example owner', read('assets', 'brand.json'))
            self.assertNotIn('check/logo.md', read('assets', 'rules.json'))
            self.assertIn('name: ornek-is-brand', read('SKILL.md'))
            self.assertIn('Not for: a holiday. Take instead: The greeting card', read('references', 'parts.md'))
            self.assertIn('references/parts.md', read('SKILL.md'))
            self.assertNotIn('folder-of-letters', read('assets', 'brand.json'))
            r = run('brand_skill.py', 'check', out, '--brand', self.REC)
            self.assertEqual(r.returncode, 1)
            self.assertIn('not written yet', r.stdout)
            # the slots written by hand
            import re
            md = re.sub(r'\[WRITE:[^\]]*\]', 'Written by hand', read('SKILL.md'))
            open(os.path.join(out, 'SKILL.md'), 'w', encoding='utf-8').write(md)
            r = run('brand_skill.py', 'check', out, '--brand', self.REC)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            # a second build keeps what was written
            r = run('brand_skill.py', 'build', self.REC, '--out', out)
            self.assertIn('SKILL.md kept as it is', r.stdout)
            self.assertEqual(read('SKILL.md'), md)
            # the two scripts of the skill, on their own
            py = lambda *a: subprocess.run([sys.executable, *a], capture_output=True, text=True, timeout=60)
            r = py(os.path.join(out, 'scripts', 'rules.py'), '--find', 'CONTRAST')
            self.assertIn('4.5:1', r.stdout)
            bad = os.path.join(tmp, 'bad.html')
            open(bad, 'w').write('<style>p{color:#FF00FF;font-family:"Comic Sans";transition:color 150ms ease}</style>\n<p>A revolutionary post, &#8364;5</p>')
            r = py(os.path.join(out, 'scripts', 'check.py'), bad)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            for w in ('#FF00FF', 'comic sans', 'ease is not', 'revolutionary', 'says nothing'):
                self.assertIn(w, r.stdout)
            self.assertIn('4 to fix', r.stdout)
            # a rule taken out by hand is missed
            f = os.path.join(out, 'references', 'rules', 'common.md')
            open(f, 'w').write('# Everywhere\n')
            self.assertIn('rule logo.min is in the record', run('brand_skill.py', 'check', out, '--brand', self.REC).stdout)
        finally:
            shutil.rmtree(tmp)

    def test_book_text(self):
        import brand_skill as s
        tmp = tempfile.mkdtemp()
        try:
            f = os.path.join(tmp, 'b.html')
            open(f, 'w', encoding='utf-8').write('<section class="page" data-page="02.1"><header>Head</header><h1><span>Clear</span> <b>space</b></h1>'
                                                 '<p>One <i>line</i>.</p><ul><li>A rule.<span class="why"><b>Reason</b>Because.</span></li></ul>'
                                                 '<table><tr><th>A</th><th>B</th></tr><tr><td>1</td><td>2</td></tr></table><script>x()</script></section>')
            p = s.pages_md(f, '[data-page]')
            self.assertEqual([p[0]['page'], p[0]['title']], ['02.1', 'Clear space'])
            for want in ('## Clear space', 'One line.', '- A rule.\n  Reason Because.', '| A | B |\n|---|---|\n| 1 | 2 |'):
                self.assertIn(want, p[0]['md'])
            self.assertNotIn('Head', p[0]['md'])
            self.assertNotIn('x()', p[0]['md'])
        finally:
            shutil.rmtree(tmp)


class Schema(unittest.TestCase):
    def test_every_rule_source_is_in_the_schema(self):
        import rules_check as r
        s = json.load(open(os.path.join(ROOT, 'assets', 'brand.schema.json'), encoding='utf-8'))
        self.assertEqual(sorted(s['properties']['rules']['items']['properties']['source']['enum']), sorted(r.SOURCES))


def pdf_pages(path):
    """Number of pages in a PDF Chromium wrote."""
    import re
    with open(path, 'rb') as fh:
        return len(re.findall(rb'/Type\s*/Page\b(?!s)', fh.read()))


class AuditPdfLayout(unittest.TestCase):
    """A card stays on one PDF page with tall portrait pages; cells and lists render as written."""

    def test_each_card_fits_one_page(self):
        import audit_pdf
        folder = os.path.join(FIX, 'audit')
        tmp = tempfile.mkdtemp()
        try:
            doc, info = audit_pdf.build_html(folder)
            pages_dir = os.path.join(folder, 'pages')
            for f in info['findings']:
                # a card printed alone is one page: its header, image(s), evidence and fix are together
                out = os.path.join(tmp, f['id'] + '.pdf')
                audit_pdf.write_pdf(f'<!doctype html><html><head><meta charset="utf-8"><style>{audit_pdf.CSS}</style>'
                                    f'</head><body>{audit_pdf.card(f, pages_dir)}</body></html>', out)
                self.assertEqual(pdf_pages(out), 1, f'{f["id"]} breaks across pages')
            # the whole sample: report (2 pages), one page per card at most, revision request, fix prompt
            out = os.path.join(tmp, 'audit.pdf')
            audit_pdf.write_pdf(doc, out)
            self.assertLessEqual(pdf_pages(out), 2 + len(info['findings']) + 2)
            # a finding on two portrait pages shows them side by side, in one row
            from playwright.sync_api import sync_playwright
            two = next(f for f in info['findings'] if f['id'] == 'F-04')
            with sync_playwright() as p:
                b = p.chromium.launch()
                pg = b.new_page(viewport={'width': 700, 'height': 1000})
                pg.set_content(f'<style>{audit_pdf.CSS}</style>{audit_pdf.card(two, pages_dir)}')
                tops = [pg.locator('.shot').nth(i).bounding_box()['y'] for i in range(2)]
                self.assertAlmostEqual(tops[0], tops[1], delta=1)
                b.close()
        finally:
            shutil.rmtree(tmp)

    def test_cell_starting_like_markdown_stays_text(self):
        import audit_pdf
        self.assertEqual(audit_pdf.cell('#9A9A9A on #FAFAFA: 2.7:1, floor 4.5:1'), '#9A9A9A on #FAFAFA: 2.7:1, floor 4.5:1')
        for text in ('# not a title', '1. not a list', '- not a list', '> not a quote'):
            html_out = audit_pdf.cell(text)
            self.assertNotRegex(html_out, r'<(h\d|ol|ul|li|blockquote)\b', text)
        f = {'id': 'F-09', 'page': '1', 'area': 'Color', 'sev': 'Minor', 'finding': '#111 text',
             'evidence': '#9A9A9A on #FAFAFA', 'fix': '1. Use #5F6368', 'region': ''}
        self.assertNotRegex(audit_pdf.card(f, tempfile.gettempdir()), r'<(h\d|ol|ul)\b')

    def test_lists_with_or_without_a_blank_line(self):
        import audit_pdf
        tight = audit_pdf.md('**Needed before roll-out**\n1. One\n\n**Also needed**\n2. Two\n3. Three\n\nPage 1\n- F-01: a\n- F-03: b')
        self.assertEqual(tight.count('<ol'), 2)
        self.assertIn('<ol start="2">', tight)
        self.assertEqual(tight.count('<li>'), 5)
        self.assertEqual(tight.count('<ul>'), 1)
        self.assertEqual(audit_pdf.md('```\nPage 1\n- inside code\n```').count('<li>'), 0)
        doc, _ = audit_pdf.build_html(os.path.join(FIX, 'audit'))
        rev = doc[doc.index('id="revision-request"'):doc.index('id="fix-prompt"')]
        fix = doc[doc.index('id="fix-prompt"'):]
        self.assertEqual(rev.count('<li>'), 3)
        self.assertEqual(fix.count('<li>'), 5)


def near(rgb, want, tolerance=3):
    """Colors match within a few levels per channel (renderers round differently)."""
    return all(abs(a - b) <= tolerance for a, b in zip(rgb, want))


def pixel(png_bytes):
    """The first pixel of a PNG as (r, g, b)."""
    import struct, zlib
    data, pos, idat = png_bytes, 8, b''
    while pos < len(data):
        n, kind = struct.unpack('>I4s', data[pos:pos + 8])
        chunk = data[pos + 8:pos + 8 + n]
        if kind == b'IHDR':
            ctype = chunk[9]
        elif kind == b'IDAT':
            idat += chunk
        pos += 12 + n
    raw = zlib.decompress(idat)
    return tuple(raw[1:4])  # filter byte 0 or 1 leaves the first pixel as stored


def darkest(png_bytes):
    """Lowest channel value in a PNG, decoded with the standard library only."""
    import struct, zlib
    data, pos, idat, w = png_bytes, 8, b'', 0
    while pos < len(data):
        n, kind = struct.unpack('>I4s', data[pos:pos + 8])
        chunk = data[pos + 8:pos + 8 + n]
        if kind == b'IHDR':
            w, h, depth, ctype = struct.unpack('>IIBB', chunk[:10])
            bpp = {2: 3, 6: 4}[ctype]
        elif kind == b'IDAT':
            idat += chunk
        pos += 12 + n
    raw, stride, prev, low = zlib.decompress(idat), w * bpp, None, 255
    for y in range(h):
        f, line = raw[y * (stride + 1)], bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for x in range(stride):
            a = line[x - bpp] if x >= bpp else 0
            up = prev[x] if prev else 0
            c = prev[x - bpp] if prev and x >= bpp else 0
            if f == 1:
                line[x] = (line[x] + a) & 255
            elif f == 2:
                line[x] = (line[x] + up) & 255
            elif f == 3:
                line[x] = (line[x] + (a + up) // 2) & 255
            elif f == 4:
                pa, pb, pc = abs(up - c), abs(a - c), abs(a + up - 2 * c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else up if pb <= pc else c)) & 255
        prev = line
        for x in range(0, stride, bpp):
            low = min(low, line[x], line[x + 1], line[x + 2])
    return low


def write(folder, name, text):
    path = os.path.join(folder, name)
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write(text)
    return path


class OldPython(unittest.TestCase):
    def test_every_script_starts(self):
        """v1.5 shipped a line that Python before 3.12 refuses; run this suite with the oldest Python in use."""
        for name in sorted(n for n in os.listdir(SCRIPTS) if n.endswith('.py')):
            with self.subTest(script=name), open(os.path.join(SCRIPTS, name), encoding='utf-8') as fh:
                compile(fh.read(), name, 'exec')


@unittest.skipUnless(HAVE_PW, 'needs playwright')
class LookCheck(unittest.TestCase):
    page = os.path.join(FIX, 'look-default.html')

    def test_looks_nobody_decided_are_named(self):
        r = run('look_check.py', self.page)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        for look in ('caps', 'mono', 'off-black', 'gradient', 'stock-face'):
            self.assertIn(f'{look}:', r.stdout)

    def test_a_recorded_look_is_not_reported(self):
        with tempfile.TemporaryDirectory() as d:
            brand = write(d, 'brand.json', json.dumps({'looks': [{'id': 'caps', 'why': 'x', 'by': 'x', 'date': '2026-01-01'}]}))
            r = run('look_check.py', self.page, '--brand', brand)
        self.assertRegex(r.stdout, r'decided +caps:')
        self.assertRegex(r.stdout, r'DECIDE +mono:')


@unittest.skipUnless(HAVE_PW and HAVE_PIXELS, 'needs playwright, numpy and pillow')
class CategoryScan(unittest.TestCase):
    def test_reads_sites_and_lists_the_one_that_fails(self):
        import functools, http.server, threading

        class Quiet(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *a):
                pass
        with tempfile.TemporaryDirectory() as d:
            for n in 'ab':
                write(d, n + '.html', '<body style="background:#fff;font-family:Georgia"><h1>Company</h1><p>What the company sells, for whom, and where it can be bought.</p>'
                      '<button style="background:#0F5C4A;color:#fff;border:0;padding:14px 30px">Start</button></body>')
            srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=d))
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            try:
                at = f'http://127.0.0.1:{srv.server_port}/'
                r = run('category_scan.py', 'read', at + 'a.html', at + 'b.html', at + 'gone.html', '--out', os.path.join(d, 'out'))
            finally:
                srv.shutdown()
                srv.server_close()
            self.assertTrue(os.path.exists(os.path.join(d, 'out', 'category.json')))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('main #0F5C4A', r.stdout)
        self.assertIn('answered 404', r.stdout)
        self.assertIn('2 of 3 sites read', r.stdout)


@unittest.skipUnless(HAVE_PIXELS and shutil.which('ffmpeg') and shutil.which('ffprobe'), 'needs ffmpeg, numpy and pillow')
class FilmCheck(unittest.TestCase):
    def film(self, d, picture):
        path = os.path.join(d, 'film.mp4')
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', picture, '-f', 'lavfi', '-i', 'sine=440:d=3', '-shortest',
                        '-pix_fmt', 'yuv420p', path], check=True)
        return path

    def check(self, d, film, *more):
        brand = write(d, 'brand.json', json.dumps({'film': {'formats': [{'name': 'Reels', 'size': '270x480', 'maxSeconds': 90}]}}))
        return run('film_check.py', 'check', film, '--brand', brand, '--out', os.path.join(d, 'out'), *more)

    def test_clean_film_passes(self):
        with tempfile.TemporaryDirectory() as d:
            srt = write(d, 'film.srt', '1\n00:00:00,500 --> 00:00:02,500\nA short caption here\n')
            r = self.check(d, self.film(d, 'color=c=0x336699:s=270x480:d=3:r=24'), '--captions', srt)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_flashes_black_start_and_no_captions_fail(self):
        with tempfile.TemporaryDirectory() as d:
            r = self.check(d, self.film(d, "color=c=black:s=270x480:d=3:r=24,geq=lum='if(gt(T\\,1)*lt(mod(N\\,4)\\,2)\\,235\\,16)':cb=128:cr=128"))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        for kind in ('captions', 'flashes', 'first'):
            self.assertIn(f'FAIL  {kind}:', r.stdout)


class BookTokens(unittest.TestCase):
    def test_what_the_record_lacks_is_named(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, 'tokens.css')
            r = run('tokens_export.py', os.path.join(FIX, 'brand-record.json'), '--book', out)
            self.assertTrue(os.path.exists(out))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('NOT SET  --ink', r.stdout)


def svg(d, name, path):
    return write(d, name, f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><path fill="#101418" fill-rule="evenodd" d="{path}"/></svg>')


@unittest.skipUnless(HAVE_PW and HAVE_PIXELS, 'needs playwright, numpy and pillow')
class LogoSizes(unittest.TestCase):
    RING = 'M12 12h40v40H12zM22 22v20h20V22z'
    STRIPES = 'M0 0h64v6H0zM0 9h64v6H0zM0 18h64v6H0zM0 27h64v6H0zM0 36h64v6H0zM0 58h64v6H0z'

    def sizes(self, d, file, px, *more):
        out, js = os.path.join(d, 'sizes.png'), os.path.join(d, 'sizes.json')
        brand = write(d, 'brand.json', json.dumps({'logo': {'minimum': {'px': px}}}))
        r = run('logo_sizes.py', file, '--out', out, '--json', js, '--brand', brand, *more)
        return r, out, json.load(open(js, encoding='utf-8')) if os.path.exists(js) else None

    def test_open_mark_holds_and_the_picture_is_written(self):
        with tempfile.TemporaryDirectory() as d:
            r, out, res = self.sizes(d, svg(d, 'ring.svg', self.RING), 16)
            with open(out, 'rb') as f:
                self.assertEqual(f.read(4), b'\x89PNG')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(set(res[0]['at'].values()), {'holds'})
        self.assertAlmostEqual(res[0]['thinnest_line'], 10 / 64, delta=.01)
        self.assertIn('a round frame cuts nothing off', r.stdout)
        self.assertIn('every file holds there', r.stdout)

    def test_fine_lines_need_more_than_the_recorded_minimum(self):
        with tempfile.TemporaryDirectory() as d:
            r, _, res = self.sizes(d, svg(d, 'stripes.svg', self.STRIPES), 16)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertNotEqual(res[0]['at']['16'], 'holds')
        self.assertEqual(res[0]['at']['48'], 'holds')
        self.assertGreater(res[0]['smallest_px'], 16)
        self.assertIn('NOT AS RECORDED  logo.minimum.px is 16', r.stdout)

    def test_round_frame_cuts_the_corners(self):
        with tempfile.TemporaryDirectory() as d:
            r, _, res = self.sizes(d, svg(d, 'corners.svg', 'M4 4h56v56H4zM16 16v32h32V16z'), 96)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('CUT  a round frame', r.stdout)
        self.assertNotIn('NOT AS RECORDED', r.stdout)
        self.assertAlmostEqual(res[0]['circle']['fits'], .71, delta=.02)

    def test_a_file_that_shows_nothing_is_not_read(self):
        with tempfile.TemporaryDirectory() as d:
            r, out, res = self.sizes(d, svg(d, 'empty.svg', ''), 16)
            self.assertFalse(os.path.exists(out))
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn('NOT READ', r.stdout)
        self.assertIsNone(res)

    def test_the_ground_given_with_a_file_is_recorded(self):
        with tempfile.TemporaryDirectory() as d:
            _, _, res = self.sizes(d, svg(d, 'ring.svg', self.RING) + '@#FAFAF7', 16)
        self.assertEqual(res[0]['ground'], '#FAFAF7')

    def painted(self, d, name, body, ground=''):
        f = write(d, name, f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">{body}</svg>')
        return self.sizes(d, f + ground, 16)

    def test_white_on_white_is_not_seen(self):
        white = f'<path fill="#FFFFFF" fill-rule="evenodd" d="{self.RING}"/>'
        with tempfile.TemporaryDirectory() as d:
            r, out, res = self.painted(d, 'white.svg', white)
            self.assertTrue(os.path.exists(out))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('NOT SEEN  the drawing reaches 1.00:1', r.stdout)
        self.assertNotIn('holds there', r.stdout)
        self.assertEqual((res[0]['seen'], res[0]['contrast']), (False, 1.0))
        with tempfile.TemporaryDirectory() as d:
            r, _, res = self.painted(d, 'white.svg', white, '@#101418')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(res[0]['seen'])

    def test_the_floor_is_three_to_one(self):
        for color, seen in (('#959595', False), ('#949494', True)):      # 2.99:1 and 3.03:1 on white
            with self.subTest(color), tempfile.TemporaryDirectory() as d:
                r, _, res = self.painted(d, 'gray.svg', f'<path fill="{color}" fill-rule="evenodd" d="{self.RING}"/>')
                self.assertEqual(r.returncode, 0 if seen else 1, r.stdout + r.stderr)
                self.assertEqual(res[0]['seen'], seen)

    def test_a_file_with_its_own_ground_is_measured_against_that_one(self):
        for mark, seen in (('#FFFFFF', True), ('#14181C', False)):
            with self.subTest(mark), tempfile.TemporaryDirectory() as d:
                r, _, res = self.painted(d, 'tile.svg', f'<path fill="#101418" d="M0 0h64v64H0z"/><path fill="{mark}" fill-rule="evenodd" d="{self.RING}"/>')
                self.assertEqual(r.returncode, 0 if seen else 1, r.stdout + r.stderr)
                self.assertEqual(res[0]['seen'], seen)

    def test_a_part_that_is_lost_is_named_and_an_enclosed_one_is_not(self):
        dark = '<path fill="#101418" d="M12 12h18v40H12z"/>'
        with tempfile.TemporaryDirectory() as d:
            r, _, res = self.painted(d, 'half.svg', dark + '<path fill="#FFFFFF" d="M34 12h18v40H34z"/>')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('of the drawing is under 3:1 against its ground and lies open to it', r.stdout)
        self.assertAlmostEqual(res[0]['lost'], .5, delta=.02)
        with tempfile.TemporaryDirectory() as d:
            r, _, res = self.painted(d, 'eye.svg', '<path fill="#101418" d="M12 12h40v40H12z"/><path fill="#FFFFFF" d="M22 22h20v20H22z"/>')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn('lies open to it', r.stdout)
        self.assertEqual(res[0]['lost'], 0)

    def test_nothing_it_uses_from_pillow_is_going_away(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, 'sizes.png')
            r = subprocess.run([sys.executable, '-W', 'error::DeprecationWarning:__main__', os.path.join(SCRIPTS, 'logo_sizes.py'),
                                svg(d, 'ring.svg', self.RING), '--out', out], capture_output=True, text=True, timeout=180)
            self.assertTrue(os.path.exists(out), r.stderr)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class DesignMd(unittest.TestCase):
    def design(self, d, change=None, *more):
        with open(os.path.join(FIX, 'brand-modes.json'), encoding='utf-8') as f:
            b = json.load(f)
        b.update(change or {})
        out = os.path.join(d, 'DESIGN.md')
        r = run('design_md.py', write(d, 'brand.json', json.dumps(b)), '--out', out, *more)
        with open(out, encoding='utf-8') as f:
            return r, f.read()

    def test_complete_record_gives_light_and_dark_values(self):
        with tempfile.TemporaryDirectory() as d:
            r, text = self.design(d)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        light, dark = text.split('  light:')[1].split('  dark:')
        self.assertIn('text: "#101418"', light)
        self.assertIn('text: "#FAFAF7"', dark)
        for value in ('fontSize: 40px', '"control": 8px', '"16": 16px', 'duration: 150ms'):
            self.assertIn(value, text)
        self.assertNotIn('## Not decided', text)

    def test_what_is_not_decided_is_named_and_not_invented(self):
        with tempfile.TemporaryDirectory() as d:
            r, text = self.design(d, {'shape': {}})
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('NOT DECIDED  the corners (shape.radius)', r.stdout)
        self.assertIn('the corners (shape.radius)', text.split('## Not decided')[1])
        self.assertNotIn('\nrounded:', text)

    def test_only_decided_rules_for_the_surface_go_in(self):
        rules = [{'id': 'a', 'rule': 'Buttons name the action.', 'source': 'decided', 'why': 'People scan.'},
                 {'id': 'b', 'rule': 'Posters use one picture.', 'source': 'decided', 'surfaces': ['print']},
                 {'id': 'c', 'rule': 'Cards have no shadow.', 'source': 'proposed', 'by': 'Jane Example'}]
        with tempfile.TemporaryDirectory() as d:
            r, text = self.design(d, {'rules': rules, 'names': [{'name': 'ExampleFlow', 'not': ['Example Flow']}]})
            _, printed = self.design(d, {'rules': rules}, '--surfaces', 'print')
        self.assertIn('- Buttons name the action. People scan. (decided by the brand)', text)
        self.assertNotIn('Posters', text)
        self.assertIn('Posters', printed)
        self.assertNotIn('shadow', text)
        self.assertNotIn('Jane', text)
        self.assertIn('1 proposal left out', r.stdout)
        self.assertIn('Write **ExampleFlow**, never "Example Flow".', text)

    def test_low_contrast_fails(self):
        with open(os.path.join(FIX, 'brand-modes.json'), encoding='utf-8') as f:
            color = json.load(f)['color']
        color['modes']['light']['text'] = '#C8C8C8'
        with tempfile.TemporaryDirectory() as d:
            r, _ = self.design(d, {'color': color})
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('FAIL  ', r.stdout)

    def test_a_file_from_somebody_else_is_kept_and_its_own_is_replaced(self):
        with tempfile.TemporaryDirectory() as d:
            write(d, 'DESIGN.md', 'Our own notes')
            r, text = self.design(d)
            self.assertEqual((r.returncode, text), (2, 'Our own notes'))
            os.remove(os.path.join(d, 'DESIGN.md'))
            self.design(d)
            r, text = self.design(d, {'spacing': {'steps': [12]}})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('"12": 12px', text)

    def test_record_without_colors_writes_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, 'DESIGN.md')
            r = run('design_md.py', write(d, 'brand.json', '{"name": "Example"}'), '--out', out)
            self.assertFalse(os.path.exists(out))
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)


class ProductNames(unittest.TestCase):
    def words(self, text):
        names = [{'name': 'ExampleFlow', 'not': ['Example Flow', 'Exampleflow', 'Flow']}, {'name': 'Example Core Plus', 'not': ['Example Core']}]
        with tempfile.TemporaryDirectory() as d:
            return run('banned_words.py', write(d, 'page.html', text), '--brand', write(d, 'brand.json', json.dumps({'names': names})))

    def test_wrong_spelling_and_wrong_capitals_are_found(self):
        r = self.words('<p>Example Flow is here.</p>\n<p>Try Exampleflow today.</p>')
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('page.html:1  "Example Flow"', r.stdout)
        self.assertIn('page.html:2  "Exampleflow"', r.stdout)

    def test_right_spelling_and_other_words_pass(self):
        r = self.words('<p>ExampleFlow keeps the flow of a workflow.</p>')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_wrong_spelling_inside_the_right_one_is_not_a_finding(self):
        r = self.words('<p>Example Core Plus is here.</p>\n<p>Example Core is not.</p>')
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertNotIn('page.html:1', r.stdout)
        self.assertIn('page.html:2  "Example Core"', r.stdout)


class Surfaces(unittest.TestCase):
    def places(self, *places, book=True):
        with open(os.path.join(FIX, 'brand-record.json'), encoding='utf-8') as f:
            b = json.load(f)
        b['application'] = dict(b.get('application') or {}, surfaces=list(places))
        with tempfile.TemporaryDirectory() as d:
            return run('rules_check.py', write(d, 'brand.json', json.dumps(b)), *([os.path.join(FIX, 'record-clean.html')] if book else []))

    def test_used_place_with_a_page_passes(self):
        r = self.places({'name': 'Invoice', 'used': 'yes', 'page': '2'}, {'name': 'Van', 'used': 'no'}, {'name': 'Stand', 'used': 'planned'},
                        {'name': 'Badge', 'used': 'yes', 'open': 'waits for the supplier'})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('places: 2 used, 1 not used, 1 planned', r.stdout)

    def test_used_place_without_a_page_fails(self):
        r = self.places({'name': 'Invoice', 'used': 'yes', 'howOften': 'daily'}, book=False)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('Invoice: the brand uses it (daily) and no page shows it', r.stdout)

    def test_page_the_book_does_not_have_fails(self):
        r = self.places({'name': 'Invoice', 'used': 'yes', 'page': '999'})
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('Invoice: page 999 is recorded for it and the book has no such page', r.stdout)

    def test_unknown_answer_fails(self):
        r = self.places({'name': 'Invoice', 'used': 'maybe'})
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('"used" must be yes, no or planned', r.stdout)


@unittest.skipUnless(HAVE_PW and HAVE_PIXELS, 'needs playwright, numpy and pillow')
class IllustrationCheck(unittest.TestCase):
    GOOD = ('<rect width="480" height="320" fill="#F4F1EA"/><g fill="none" stroke="#14532D" stroke-width="8">'
            '<path d="M60 240H420"/><rect x="120" y="100" width="120" height="140"/></g>')

    def drawing(self, d, name, body, box='0 0 480 320'):
        return write(d, name, f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{box}">{body}</svg>')

    def record(self, d):
        r = run('illustration_check.py', self.drawing(d, 'sample.svg', self.GOOD), '--measure')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        rec = json.loads(r.stdout)
        return rec['illustration'], write(d, 'brand.json', json.dumps(rec))

    def test_the_record_is_read_from_the_sample(self):
        with tempfile.TemporaryDirectory() as d:
            rec, _ = self.record(d)
        self.assertEqual(rec['canvas'], ['480 320'])
        self.assertEqual(rec['lines']['widths'], [8])
        self.assertEqual({c['hex'] for c in rec['colors']}, {'#F4F1EA', '#14532D'})
        self.assertFalse(rec['gradients'])

    def test_a_drawing_in_the_style_passes(self):
        with tempfile.TemporaryDirectory() as d:
            _, brand = self.record(d)
            r = run('illustration_check.py', self.drawing(d, 'next.svg', self.GOOD.replace('M60 240H420', 'M40 270H440')), '--brand', brand)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('0 differ from the record', r.stdout)

    def test_every_departure_is_named(self):
        fade = '<defs><linearGradient id="g"><stop stop-color="#F4F1EA"/><stop offset="1" stop-color="#14532D"/></linearGradient></defs>'
        cases = (('1 line at 3, recorded: 8', self.GOOD + '<path fill="none" stroke="#14532D" stroke-width="3" d="M10 10H90"/>', '0 0 480 320'),
                 ('1 color not recorded: #FF0000', self.GOOD + '<circle cx="340" cy="120" r="50" fill="#FF0000"/>', '0 0 480 320'),
                 ('1 color gradient, recorded: none', fade + self.GOOD + '<circle cx="340" cy="120" r="50" fill="url(#g)"/>', '0 0 480 320'),
                 ('canvas 240 160, recorded: 480 320', self.GOOD, '0 0 240 160'))
        with tempfile.TemporaryDirectory() as d:
            _, brand = self.record(d)
            for said, body, box in cases:
                with self.subTest(said):
                    r = run('illustration_check.py', self.drawing(d, 'next.svg', body, box), '--brand', brand)
                    self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                    self.assertIn(said, r.stdout)

    def test_a_line_is_read_at_the_size_it_is_drawn(self):
        with tempfile.TemporaryDirectory() as d:
            _, brand = self.record(d)
            r = run('illustration_check.py', self.drawing(d, 'next.svg', self.GOOD + '<g transform="scale(2)"><path stroke="#14532D" stroke-width="4" d="M10 10H90"/></g>'), '--brand', brand)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_without_a_record_nothing_is_passed(self):
        with tempfile.TemporaryDirectory() as d:
            r = run('illustration_check.py', self.drawing(d, 'next.svg', self.GOOD), '--brand', write(d, 'brand.json', '{}'))
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)


@unittest.skipUnless(HAVE_PW and HAVE_PIXELS, 'needs playwright, numpy and pillow')
class ReferenceCheck(unittest.TestCase):
    def check(self, d, body, *more, **change):
        from PIL import Image, ImageDraw, ImageOps
        im = Image.new('RGB', (600, 800), '#E8DCC0')
        g = ImageDraw.Draw(im)
        g.polygon([(80, 700), (300, 120), (520, 700)], fill='#803020')
        g.ellipse((380, 60, 520, 200), fill='#F0A000')
        im.save(os.path.join(d, 'poster.png'))
        ImageOps.mirror(im).resize((300, 400)).convert('L').save(os.path.join(d, 'copy.png'))
        own = Image.new('RGB', (600, 800), '#103040')
        g = ImageDraw.Draw(own)
        g.ellipse((50, 300, 350, 600), fill='#FFFFFF')
        g.rectangle((400, 0, 600, 300), fill='#A0C0A0')
        own.save(os.path.join(d, 'own.png'))
        ref = {'name': 'Poster', 'file': 'poster.png', 'from': 'the owner', 'date': '2026-01-01', 'took': ['one large object'],
               'left': ['the mountain'], 'words': ['The fast way north'], 'pages': ['2'], **change}
        brand = write(d, 'refs.json', json.dumps({'references': [ref]}))
        book = write(d, 'book.html', f'<!doctype html><div data-page="1">One</div><div data-page="2">{body}</div>')
        return run('reference_check.py', brand, book, *more)

    def test_a_page_of_its_own_passes_and_waits_for_a_person(self):
        with tempfile.TemporaryDirectory() as d:
            r = self.check(d, '<p>Our own line</p><img src="own.png">')
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn('Still to compare before delivery', r.stdout)
            r = self.check(d, '<img src="own.png">', '--final')
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn('nobody has laid it beside the finished pages', r.stdout)
            r = self.check(d, '<img src="own.png">', '--final', compared={'by': 'A. Person', 'date': '2026-01-02', 'result': 'different'})
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_its_picture_is_found_mirrored_small_and_gray(self):
        with tempfile.TemporaryDirectory() as d:
            r = self.check(d, '<img src="copy.png">')
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn('its own picture is in the book (page 2)', r.stdout)
            r = self.check(d, '<figure data-reference><img src="copy.png"></figure>')
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_its_words_are_found(self):
        with tempfile.TemporaryDirectory() as d:
            r = self.check(d, '<p>THE FAST WAY, north!</p>')
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('its words "The fast way north" stand in the book (page 2)', r.stdout)

    def test_a_page_that_is_not_there_and_an_empty_list(self):
        with tempfile.TemporaryDirectory() as d:
            r = self.check(d, '', pages=['9'])
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn('the book has no page 9', r.stdout)
            r = self.check(d, '', left=[])
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_nothing_recorded_is_not_a_pass(self):
        with tempfile.TemporaryDirectory() as d:
            r = run('reference_check.py', write(d, 'refs.json', '{}'))
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)


@unittest.skipUnless(HAVE_PW and HAVE_PIXELS, 'needs playwright, numpy and pillow')
class LayoutPictures(unittest.TestCase):
    def check(self, d, body):
        from PIL import Image
        Image.new('RGB', (400, 300), '#204060').save(os.path.join(d, 'pic.png'))
        page = write(d, 'book.html', '<!doctype html><style>*{margin:0}[data-page]{width:1200px;height:900px;position:relative}</style>' + body)
        return run('layout_check.py', page, '--widths', '1280')

    def test_a_picture_that_loads_late_is_loaded_before_measuring(self):
        with tempfile.TemporaryDirectory() as d:
            r = self.check(d, '<div data-page="0" style="height:9000px">x</div><div data-page="1"><img loading="lazy" src="pic.png" style="display:block">'
                              '<p>This text is pushed down</p><p style="position:absolute;left:0;top:304px">This one stays in place</p></div>')
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('"This text is pushed down" and "This one stays in place" are printed on each other', r.stdout)
        self.assertIn('1 of them loaded before anybody scrolled', r.stdout)

    def test_a_picture_that_does_not_load_is_named(self):
        with tempfile.TemporaryDirectory() as d:
            r = self.check(d, '<div data-page="1"><img src="gone.png"></div>')
        self.assertIn('did not load, measured without them: gone.png', r.stdout)

    def test_a_page_shown_smaller_is_read_at_its_drawn_size(self):
        head = '<h1 style="font:60px/57px sans-serif;width:500px">A heading <span>that</span> runs <b>in two lines</b> here</h1>'
        for how in ('transform:scale(.5);transform-origin:0 0', 'scale:.5;transform-origin:0 0', 'zoom:.5'):
            with self.subTest(how), tempfile.TemporaryDirectory() as d:
                r = self.check(d, f'<div data-page="1"><div style="{how}">{head}</div></div>')
                self.assertNotIn('printed on each other', r.stdout)
                r = self.check(d, f'<div data-page="1"><div style="position:relative;{how}">{head}<p style="position:absolute;left:0;top:6px;font:60px/57px sans-serif">Other words</p></div></div>')
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertIn('printed on each other', r.stdout)


class ImageScenes(unittest.TestCase):
    BRAND = {'imagery': {'constants': ['Low side light', 'Muted greens'], 'varies': ['task', 'place']}}

    def prompts(self, d, *scenes, brand=True):
        jobs = write(d, 'jobs.json', json.dumps([{'id': f'w{i}', 'use': 'image-world', 'scene': s} for i, s in enumerate(scenes)]))
        more = ['--brand', write(d, 'brand.json', json.dumps(self.BRAND))] if brand else []
        r = subprocess.run([sys.executable, os.path.join(SCRIPTS, 'image_gen.py'), 'prompts', jobs, '--out', os.path.join(d, 'prompts.md'), *more],
                           capture_output=True, text=True, timeout=60, cwd=d)
        made = [os.path.join(b, f) for b, _, fs in os.walk(d) for f in fs if f == 'prompts.md']
        return r, open(made[0], encoding='utf-8').read() if made else ''

    def test_the_prompt_holds_the_scene_and_every_constant(self):
        with tempfile.TemporaryDirectory() as d:
            r, text = self.prompts(d, {'task': 'tying a parcel', 'place': 'a back room'}, {'task': 'sorting mail', 'place': 'a yard'})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('Task: tying a parcel. Place: a back room. Low side light. Muted greens. No text', text)
        self.assertEqual(text.count('Low side light.'), 2)

    def test_scenes_that_do_not_fit_are_refused(self):
        one = {'task': 'tying a parcel', 'place': 'a back room'}
        for said, scenes in (('w1: the same scene as w0', [one, one]), ('not said: place', [{'task': 'tying a parcel'}]),
                             ('not in imagery.varies: light', [dict(one, light='hard')])):
            with self.subTest(said), tempfile.TemporaryDirectory() as d:
                r, text = self.prompts(d, *scenes)
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertIn(said, r.stderr)
                self.assertEqual(text, '')

    def test_a_scene_needs_the_record(self):
        with tempfile.TemporaryDirectory() as d:
            r, _ = self.prompts(d, {'task': 'a', 'place': 'b'}, brand=False)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('needs imagery.constants and imagery.varies', r.stderr)


@unittest.skipUnless(HAVE_PW and HAVE_PIXELS, 'needs playwright, numpy and pillow')
class Mockup3d(unittest.TestCase):
    """What stands around Blender. The drawing itself is not tested: a stand-in takes the job and says what it was told to."""
    STAND_IN = """import json, sys
job = json.load(open(sys.argv[-1], encoding='utf-8'))
open(job['out'], 'wb').write(b'picture')
json.dump({'blender': '0.0', 'seen': {o: {'width': 200, 'height': 100, 'visible': %r} for o in job['objects']}}, open(job['report'], 'w'))
if %r == 'stops':
    sys.exit('out of memory')
"""

    def mock(self, d, how, visible=1.0):
        import importlib
        sys.path.insert(0, SCRIPTS)
        m = importlib.import_module('mockup_3d')
        fake = write(d, 'stand_in.py', self.STAND_IN % (visible, how))
        logo, out = svg(d, 'mark.svg', LogoSizes.RING), os.path.join(d, 'out', 'box.png')
        say, err = io.StringIO(), io.StringIO()
        with unittest.mock.patch.object(m, 'engine', lambda given: [sys.executable, fake]), \
                unittest.mock.patch.object(sys, 'argv', ['mockup_3d.py', '--box', logo + '@#14532D', '--out', out]), \
                contextlib.redirect_stdout(say), contextlib.redirect_stderr(err), self.assertRaises(SystemExit) as stop:
            m.main()
        return stop.exception.code, say.getvalue() + err.getvalue(), logo, out

    def test_the_logo_file_is_recorded_beside_the_picture(self):
        with tempfile.TemporaryDirectory() as d:
            code, said, logo, out = self.mock(d, 'draws')
            self.assertEqual(code, 0, said)
            self.assertTrue(os.path.exists(out))
            with open(out[:-4] + '.json', encoding='utf-8') as f:
                meta = json.load(f)
            with open(logo, 'rb') as f:
                self.assertEqual(meta['objects']['box']['logo_sha256'], hashlib.sha256(f.read()).hexdigest())
        self.assertEqual(meta['label'], 'Mockup, 3D scene')

    def test_a_covered_logo_fails(self):
        with tempfile.TemporaryDirectory() as d:
            code, said, _, _ = self.mock(d, 'draws', .8)
        self.assertEqual(code, 1, said)
        self.assertIn('COVERED OR CUT', said)

    def test_a_blender_that_stops_is_not_a_picture(self):
        with tempfile.TemporaryDirectory() as d:
            code, said, _, out = self.mock(d, 'stops')
            self.assertFalse(os.path.exists(out))
        self.assertEqual(code, 2, said)
        self.assertIn('out of memory', said)

    def test_without_blender_it_says_so(self):
        with tempfile.TemporaryDirectory() as d:
            r = run('mockup_3d.py', '--box', svg(d, 'mark.svg', LogoSizes.RING) + '@#14532D', '--out', os.path.join(d, 'box.png'),
                    '--blender', os.path.join(d, 'nowhere'))
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn('there is no Blender at', r.stderr)


if __name__ == '__main__':
    unittest.main()
