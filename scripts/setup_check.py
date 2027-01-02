#!/usr/bin/env python3
"""Check that everything the other scripts need is installed, before the first run.

  setup_check.py [--json out.json]

Looks for the Python packages in requirements.txt, the Chromium build Playwright drives,
pdftoppm from poppler, ffmpeg and Blender. Prints one line per requirement (OK or MISSING, with the
scripts that need it), then the commands that install whatever is missing. Exit 0 when
nothing is missing, 1 otherwise. ffmpeg is only needed for films and Blender only for
mockups of real objects; neither fails the check.

Installing a skill with `npx skills add` copies its files only: it never runs pip,
so a fresh install fails here until the commands it prints have been run.
"""
import argparse, importlib.util, json, os, shutil, sys

# (import name, pip name, scripts that import it). tests/test_scripts.py fails when a script imports a
# package that is not listed here, or when a list names a script that does not import it.
PACKAGES = [
    ('playwright', 'playwright', 'layout_check, system_check, text_contrast, hover_contrast, claims_check, '
                                 'direction_board, logo_inspect, place_logo, audit_pdf, share_package, motion_curve, motion_read, '
                                 'single_file, book_text, template_check, look_check, category_scan, logo_sizes, illustration_check, reference_check'),
    ('cv2', 'opencv-python', 'place_logo, audit_pdf, motion_read, logo_sizes, mockup_3d'),
    ('numpy', 'numpy', 'logo_inspect, place_logo, hover_contrast, motion_read, single_file, film_check, logo_sizes, illustration_check, reference_check'),
    ('PIL', 'pillow', 'logo_inspect, deck_compare, hover_contrast, motion_read, single_file, book_text, category_scan, film_check, logo_sizes, illustration_check, reference_check'),
    ('markdown', 'markdown', 'audit_pdf'),
]
# (command, the package it comes in, scripts that need it)
TOOLS = [
    ('pdftoppm', 'poppler', 'pdf_pages, deck_compare'),
]
# needed for one kind of job only: named, and no reason to stop
OPTIONAL = [
    ('ffmpeg', 'ffmpeg', 'film_check: only for a brand that makes films'),
]
# modules that come with Blender, for mockup_3d only: it is large, so it is named and never asked for here
INSIDE_BLENDER = ('bpy', 'bmesh', 'bpy_extras', 'mathutils')


def missing_packages(packages):
    return [p for p in packages if importlib.util.find_spec(p[0]) is None]


def missing_tools(tools):
    return [t for t in tools if shutil.which(t[0]) is None]


def chromium_installed():
    """True when Playwright's own Chromium is on disk; None when Playwright itself is missing."""
    if importlib.util.find_spec('playwright') is None:
        return None
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            return os.path.exists(p.chromium.executable_path)
    except Exception:
        return False


def tool_command(package):
    if sys.platform == 'darwin':
        return f'brew install {package}'
    if sys.platform.startswith('linux'):
        return f'sudo apt-get install {"poppler-utils" if package == "poppler" else package}   # or your distribution\'s {package} package'
    return f'conda install -c conda-forge {package}   # or add a {package} build\'s bin folder to PATH'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--json', help='also write the result to this file')
    a = ap.parse_args()

    pk = missing_packages(PACKAGES)
    tl = missing_tools(TOOLS)
    chromium = chromium_installed()

    for name, pip, used in PACKAGES:
        state = 'MISSING' if any(p[0] == name for p in pk) else 'OK     '
        print(f'{state}  python package {pip}  (used by {used})')
    if chromium is not None:
        print(f'{"OK     " if chromium else "MISSING"}  Chromium for Playwright  (used by the scripts that need playwright)')
    for cmd, package, used in TOOLS:
        state = 'MISSING' if any(t[0] == cmd for t in tl) else 'OK     '
        print(f'{state}  {cmd} from {package}  (used by {used})')
    for cmd, package, used in OPTIONAL:
        print(f'{"OK     " if shutil.which(cmd) else "MISSING"}  {cmd}  (used by {used})' + ('' if shutil.which(cmd) else f'. When it is needed: {tool_command(package)}'))

    import mockup_3d
    blender = mockup_3d.engine(None)
    print(f'{"OK     " if blender else "MISSING"}  Blender  (used by mockup_3d: only for a mockup of a box, a mug or a card)'
          + ('' if blender else '. When it is needed: https://www.blender.org/download/, free, several hundred megabytes'))

    commands = []
    if pk:
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        commands.append(f'{sys.executable} -m pip install -r "{os.path.join(here, "requirements.txt")}"')
    if chromium is not True:
        commands.append(f'{sys.executable} -m playwright install chromium')
    commands += [tool_command(t[1]) for t in tl]

    if commands:
        print('\nTo install what is missing, run:')
        for c in commands:
            print(f'  {c}')
    else:
        print('\nEverything the scripts need is installed.')

    if a.json:
        with open(a.json, 'w') as fh:
            json.dump({'missing_packages': [p[1] for p in pk],
                       'chromium': chromium,
                       'missing_tools': [t[0] for t in tl],
                       'commands': commands}, fh, indent=2)
    sys.exit(1 if commands else 0)


if __name__ == '__main__':
    main()
