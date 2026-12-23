"""Tests for the script fixes in v1.4.1, v1.4.2 and v1.4.3, for setup_check.py and for hover_contrast.py. Run from the repository root:

  python -m unittest discover tests

The tests that render pages need Playwright with Chromium; they are skipped without it.
The audit PDF test also needs the markdown package (pip install markdown).
"""
import json, os, shutil, subprocess, sys, tempfile, unittest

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
        self.assertIn('still animates with reduced motion', r.stdout)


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


if __name__ == '__main__':
    unittest.main()
