# Production: how the book is built and delivered

## Files

```
<brand>-brand/
├── brand.json          single source of every value; pages and checks read it
├── tokens.css          written from brand.json by tokens_export.py --book: colors, faces, lines, motion
├── logo/source/        the logo files as delivered, never edited (checksums in logo/CHECKSUMS.txt)
├── pages/              one HTML file per page, built from assets/template/
├── guidelines.html     all pages in order, with navigation; the live version
├── guidelines.pdf      the print version, one page per page
└── check/              reports from every check, one file per check
```

Keep the logo source folder read-only in spirit: anything derived from the logo (a favicon, a resized PNG, a corrected gap approved by the person) goes into its own folder, and superseded originals go to `logo/source/_superseded/`.

## Pages

- Page size 1200 × 675 pt (16:9), the same for HTML and PDF. Start every page from `assets/template/page.html` and `assets/template/page.css`.
- The template marks the parts of a page with data attributes that `scripts/layout_check.py` reads: `data-page`, `data-zone`, `data-figure`, `data-lead`, `data-stage` (an embedded interface), `data-callout` and `data-target`. Keep them on every page you build; the checks depend on them. A rule is an element with `data-rule`, its reason a `class="why"` element inside it or right after it.
- Read every value from `brand.json` through `tokens.css`. A literal hex value or pixel size in a page is a bug. Write that file before the first page and again after every change of the record:

  ```bash
  python scripts/tokens_export.py brand.json --book tokens.css
  ```

  The template has no look of its own. It is black, white and the system's face until this file is there, and the script names what the record does not hold yet.
- Then make the pages the brand's: how the figure and the text divide the page, how large a title is, what a separator does. The two-column page is a start. A brand of long lists and a brand of large pictures do not get the same one.
- Embed what the HTML needs (fonts, images as data URIs or relative files in the same folder) so that `guidelines.html` works when opened from disk. Hover and motion examples must work from disk too.

## PDF

- Export with a Chromium-based browser (Playwright or Puppeteer) at the page size, with backgrounds printed.
- Some PDF viewers do not draw CSS gradients, blend modes or masks correctly. For those areas, render the area to an image at 3x and place the image in the PDF; keep text and logos as vectors.
- Large raster images (a product render, a photo) are placed once and referenced, so the PDF stays a reasonable size.
- Motion pages show their start and end states in the PDF and say so in a small label.

## The check loop

Run after every chapter and before showing any work:

```bash
python scripts/checksums.py verify logo/source
python scripts/logo_sizes.py <every form>@<its ground> --brand brand.json --out check/logo-sizes.png
python scripts/contrast.py --matrix-from brand.json
python scripts/chart_palette.py check --brand brand.json --mode light --md check/chart-palette.md
python scripts/chart_palette.py check --brand brand.json --mode dark --md check/chart-palette.md
python scripts/banned_words.py --brand brand.json guidelines.html
python scripts/layout_check.py guidelines.html --widths 1280 1440 1920 --brand brand.json
python scripts/system_check.py guidelines.html --tokens tokens.css --brand brand.json
python scripts/claims_check.py guidelines.html --brand brand.json
python scripts/rules_check.py brand.json guidelines.html --tokens tokens.css --why --md check/rules.md
python scripts/look_check.py guidelines.html --brand brand.json --md check/look.md
python scripts/motion_curve.py check --brand brand.json
python scripts/motion_read.py page guidelines.html --reduced
python scripts/template_check.py templates/ --brand brand.json --sheet check/templates.png --md check/templates.md
python scripts/book_text.py sheet guidelines.html --out check/text.md
python scripts/text_contrast.py guidelines.html --brand brand.json --md check/contrast.md
python scripts/hover_contrast.py guidelines.html --brand brand.json --strips check/hover --md check/hover.md
python scripts/chart_check.py guidelines.html --brand brand.json --md check/charts.md
python scripts/icon_check.py icons/ --md check/icons.md
python scripts/illustration_check.py illustrations/ --brand brand.json --sheet check/illustrations.png --md check/illustrations.md   # when there are drawings
python scripts/reference_check.py brand.json guidelines.html --sheet check/references.png --md check/references.md   # when somebody showed references; --final before delivery
python scripts/film_check.py check film.mp4 --brand brand.json --captions film.vtt   # when there is a film
```

`look_check.py` asks and does not grade: every look it lists is taken out, or gets its reason in `looks` in `brand.json`.

Mark example copy in the book's pages with `data-copy` so `claims_check.py` reads it; it reads every embedded mockup whole, menus and hidden panels included. With nothing marked and nothing embedded it exits 2: the figures were not checked. Copy that is knowingly not yet published carries `data-placeholder` and a visible "Placeholder" label. A value used outside the system on purpose (a wrong-use demo, a reproduced third-party page) sits inside `data-off-system`. A component measure kept outside the spacing scale is a named token in `tokens.css` (or listed in `brand.json` `spacing.componentTokens`); `system_check.py` lists those apart instead of failing them. It also fails when the cover, footers and separators state more than one version (`--version-in` names where else to read), and when a custom property name is declared as two kinds of value. Both rendering checks read each embedded page (an iframe with a local src) once at its own size. `text_contrast.py` measures every rendered text over its real ground against `color.contrast` and `color.never`; text over an image or a gradient is listed as not measured, never guessed. `hover_contrast.py` steps every hover and focus transition from 0% to 100%, one step per display frame at 60 Hz, and measures each character from pixels, so a label that breaks up between two passing end states fails; look at the strip it writes for each failure. A change drawn by a script or landing at once has no steps: it is listed, so look at those by hand. Run it again with `--reduced` when the book states a reduced-motion rule. `rules_check.py` fails when a page prints a recorded rule with an addition the record lacks, or when a stylesheet declares a recorded token at the root with another value. A chart color decided outside the slots is recorded in `color.chart.<ground>.exceptions` with a name and a hex; `chart_check.py` then passes it and notes each use.

`layout_check.py` loads pictures that wait for the reader to scroll before it measures, and names a picture that does not load. It measures letters at the size they are drawn, so a book that shows its pages scaled down is read correctly.

Before delivery, have the book read by somebody who did not make it (`../audit/fresh-eyes.md`), then audit the finished book with Mode 2 and build the audit PDF. Deliver only when no blocker or major is left open without the person's decision.

Write each report to `check/`. A failing check is fixed before showing work, unless the fix would change wording or a brand decision; then stop and ask, and list it in the report as open.

Also look at the pages yourself: render each changed page to PNG and view it. Checks measure geometry; they do not see that a crop reads as an accident or that a caption contradicts its figure.

## A deck exported from the book

When the person asks for a deck built with the book, design it on the canvas first (HTML slides at the slide size the book states), get it approved, then export. After every export:

```bash
python scripts/deck_compare.py deck.pptx --canvas canvas/ --texts texts.json --out check/deck \
    --min-pt 12 --label-pt 10 --label-font "<label face>" --allow-pt <source and footer sizes> --exempt <slides exempt by decision>
```

`canvas/` holds one image per approved slide; `texts.json` one list of paragraphs per slide. Read the report, then open the side-by-side images of the slides that differ most. Three things to settle before sending: every font the file needs is delivered with it (as installable files whose internal names match the names the file asks for); every picture-only slide is intended; the share of text under the floor is what the person decided. Say in the delivery message which program drew the comparison and whether the file was opened in PowerPoint.

When the person edits the exported file and sends it back, read what they changed (sizes, positions, widths) from the file itself before changing anything: their edits are directions.

## Before a published book is published again

A book that lives at a link gets edited there: a colleague corrects a word, a rule is rewritten in the hosted page. The next build knows nothing of it and writes over it. Before every new edition of a published book:

```bash
python scripts/book_text.py compare <the published page: a file or its address> guidelines.html --md check/published.md
```

It names every page whose words, figures or pictures differ, matches pages by their text (so an added page does not make all later ones look new), and exits 1 when something differs. Read the list with the person, carry what should stay into the source and into `brand.json`, build, and compare again. Never publish over a difference nobody looked at.

## The site and the app get the same values

When a team builds a site or an app from the book, hand over the values as files, not as pages to copy from:

```bash
python scripts/tokens_export.py brand.json --out site-tokens/
```

It writes the brand's roles (`color.modes`: what is the ground, the text, the line, in light and in dark), sizes, spacing and motion as plain CSS, as a Tailwind CSS 4 theme, under shadcn/ui's names, and in the Design Tokens Format for other tools. It stops at the two faults that show up on the first dark page: a role with a value in one mode only, and text or a focus ring under its contrast. Offer it when the person mentions a site or an app; write the files again whenever `brand.json` changes.

When the site is built with the help of an agent, give it one more file:

```bash
python scripts/design_md.py brand.json --out DESIGN.md
```

DESIGN.md is an open format that coding and design agents read before they build a screen. The file lies in the root of the project and carries the same values, the logo's files and sizes, how names are written, and every decided rule for web and app with its reason. What the brand has not decided stands in it as not decided, so that an agent asks instead of inventing. Proposals, names of people and open items stay out. A `DESIGN.md` that is already there and was written by somebody else is never overwritten: read it, and settle the differences with the team first. The format is young (version alpha); its own checker is `npx @google/design.md lint DESIGN.md`.

## The brand's own skill

Once the book is approved, offer to turn it into a skill that produces new work with it: `brand-skill.md`.

## Rounds and reporting

Work in rounds. A round ends with a short report to the person:

1. What changed, page by page.
2. Check results: what ran, what passed, what failed, what could not run.
3. Decisions needed, each with the options (shown visually where it is a visual decision).

Stop after the report. Do not start the next round until the person answers.

## Delivery

An HTML book loads its images, logos, fonts and embedded pages from the folders beside it, so `guidelines.html` sent on its own opens with every picture missing. Never hand over that file alone. There are two ways, for two readers.

**For people who read:** one file that holds everything.

```bash
python scripts/single_file.py guidelines.html --out <brand>-guidelines.html --smaller
```

It puts every picture, font, style and embedded page inside, then opens the file alone with the network off and compares it with the original, page by page. `--smaller` stores photographs as WebP and leaves the logo and icon folders untouched. Tell the person the size: above about 25 MB many mail services refuse it, so send a link.

**For people who work with it:** the share package.

```bash
python scripts/share_package.py guidelines.html --out <brand>-guidelines-share.zip --name <brand>-guidelines
```

It collects only the files the page and its embedded pages use, adds a README, zips them, then unzips the zip elsewhere and opens it in a browser to prove nothing is missing. Fix and rerun until it reports 0 failed loads. Tell the person the zip size, and that the reader unzips it and opens `guidelines.html`. For a link instead of a file, publish the same folder as a hosted page where the person's tools allow it; say who will be able to open it before publishing anything that shows real people.

Deliver the whole folder. Point the person to `guidelines.html` (the live version with working motion) and `guidelines.pdf` (for sharing and print), and to `check/` for the evidence. List open items from chapter 14 in the delivery message.
