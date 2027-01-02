# Audit process

## 1. Intake

Ask in one message (see "Start with one intake question round" in SKILL.md) for everything the agency delivered, not just the PDF: the guideline itself, the logo files, fonts, color files, templates, and the brief or contract scope if the client has it (it tells you what was promised). Ask what the client is deciding: accept, request revisions, or compare two agencies. That decision shapes the verdict. When there is no client relationship (the decision is "none", or the audit is a demonstration), the revision request becomes a template. Score Coverage against the scope the brief gives (a Phase I book that promised logo, color and type is complete with those three). Without an answer, use the full 14 chapters and state that assumption at the top of the report.

Confirm who the readers are: the revision list goes to the agency, the report to the client's decision maker.

## 2. Extract

```bash
python scripts/pdf_pages.py guideline.pdf --out audit/pages --dpi 110
python scripts/logo_inspect.py delivered/logo --json audit/logo.json
python scripts/checksums.py create delivered/logo --out audit/CHECKSUMS.txt
```

`pdf_pages.py` writes one PNG and one text file per page and a `pages.json` index. For an HTML guideline, render it with Playwright at 1440 px and treat each section as a page. For a Figma export, ask for a PDF.

## 3. Read every page

Look at every rendered page image, in order. Do not audit from extracted text alone: most craft findings (a crop, an empty zone, a badge without a target, a cut-off interface) are only visible in the image.

For each page, note:
- what the page claims to specify;
- whether the rule is measurable, and what the value is;
- whether the page follows the book's own rules;
- any mismatch with the delivered files.

Keep findings in a working list as you go, one line each: page, rubric area, severity, what is wrong, evidence, suggested fix.

## 4. Measure

- **Contrast:** collect every color pairing the book recommends or shows for text and controls; run `python scripts/contrast.py <fg> <bg>` for each, or build a matrix from the palette with `--matrix`.
- **Hover (only when the delivery includes HTML source):** run `python scripts/hover_contrast.py <file.html> --brand brand.json --strips audit/hover --md audit/hover.md` on each delivered page (leave out `--brand` when there is none). Every frame of a hover keeps the label at its contrast floor, not only the two end states. Look at each strip before writing the finding, and name the element, the worst step and the ratio or the share of the letter lost. What it lists as not stepped (drawn by a script, or changed at once) goes under "Not checked" unless you measured it by hand. For a PDF-only delivery the check does not apply; say so.
- **Motion (only when the delivery includes HTML source, or for the live site):** `python scripts/motion_read.py page <file or address>` against the durations and curves the book states, and again with `--reduced`. What moves on its own for more than five seconds beside other content without a way to pause it is an accessibility finding (WCAG 2.2, 2.2.2). What scrolling still moves with `--reduced` is a defect when the book promises less motion and a recommendation when it does not (2.3.3 is level AAA). A title that ends up under the header is a finding on the header standard (`../standards.md`, section 2).
- **Illustrations (only when the drawings were delivered as SVG):** `python scripts/illustration_check.py <folder> --measure` says which line weights, colors and effects they really have. Compare that with what the book states. A style described in adjectives only is a finding in Applicability; a drawing outside the book's own numbers is one in Internal consistency.
- **Templates:** `python scripts/template_check.py <folder> --brand brand.json --sheet audit/templates.png` on HTML templates. For templates in another format, export one image each and look at them side by side: text size as seen on a phone, the longest real text, the same idea twice. A set with no occasions named, or no "not for", is a Major finding in Applicability.
- **Other companies' logos and people's photographs:** ask where the permission is. "Not stated" is a finding for the client, not for the agency's design.
- **Logo:** compare stated clear space, minimum and gap with the files. Render the files at the stated minimum and look at the result.
- **Consistency:** measure the book's own pages against its rules (for example render a page and measure the clear space around its own logo).
- **Claims:** if the organization has a live site, compare stated facts with it.
- **Charts and slides:** run `python scripts/chart_palette.py` on the chart colors the book shows, per ground; count the charts without a message title, a source line or labeled values, and the slides whose logo breaks the book's own deck-type rule (or, with no rule, uses the full lockup on every slide).

## 5. A check that read nothing has not run

When a script reads nothing (0 pages, 0 charts, no `rules` list, 0 size tokens, an empty checksum list), report that check under "Not checked" as not run, never as passed, and name what the book's markup or `brand.json` lacks (for example "no element matches `[data-page]`" or "tokens.css has no font-size token"). `layout_check.py`, `chart_check.py`, `claims_check.py`, `motion_curve.py check`, `motion_read.py`, `template_check.py`, `tokens_export.py`, `book_text.py`, `illustration_check.py`, `reference_check.py` and `hover_contrast.py` exit 2 in that case and `rules_check.py` stops with a message; `system_check.py` goes on and prints what it read ("0 sizes" means sizes were not checked). Read the counts, not only the exit code.

## 6. Severity

| Severity | Meaning | Example |
|---|---|---|
| Blocker | Following the book produces a visible error or a false claim | Logo color in the book differs from the files; body text pairing fails contrast |
| Major | A designer cannot apply the rule without asking, or gets different results | Minimum size missing; clear space described in words; two different header sizes |
| Minor | Polish; does not change a designer's result | Inconsistent caption style; uneven spacing on one page |

A preference ("I would use a warmer gray") is recorded separately, labeled as a preference, and costs nothing.

## 7. Score

Score each area from the findings, using the anchors in `rubric.md`. Write one sentence per area explaining the score, naming the findings that cost points.

## 8. Write the outputs

See `outputs.md`: the report, the findings, the revision request, and the fix prompt when the HTML source or a `brand.json` was delivered. Write every score, verdict and headline for a reader who has never seen the rubric. When the intake names no client relationship (decision "none", or a demonstration), the revision request is a template without a name or signature. Check that every finding in the revision list is in the page-by-page list, and that every point lost in the report traces to a finding.
