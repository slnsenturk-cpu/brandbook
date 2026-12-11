# Audit rubric

Nine areas, each scored 0 to 4, weighted to a total out of 100. Every point lost must be traceable to at least one finding with a page number and evidence. A preference is never a finding and never costs points.

## Scale

| Score | Meaning |
|---|---|
| 4 | Complete, measurable, consistent with the files and with itself. A designer could apply it without asking. |
| 3 | Complete and usable; minor gaps or inconsistencies that would not change a designer's result. |
| 2 | Usable with questions; important values missing or vague, or the book contradicts itself in places. |
| 1 | Present but unreliable; a designer would have to guess or would get different results from the same rule. |
| 0 | Missing, or wrong in a way that would cause visible errors if followed. |

Score = (score / 4) × weight. Round the total to a whole number.

## Areas

### 1. Coverage · weight 10
Which of the 13 chapters in `../build/chapters.md` exist, in substance (a chapter that is one decorative page counts as missing).
- 4: all chapters the brand needs, or a stated reason for each absent one.
- 2: Foundation complete, System or Application thin.
- 0: Foundation incomplete (logo, color or type missing).

### 2. Logo integrity · weight 20
The book against the delivered logo files.
- Do the files exist for every form the book shows, in vector? Do they match what the book shows (shape, color, gap)?
- Clear space and construction stated as measurable values? A single, tested minimum? Whole pixel sizes?
- A "which form, when" rule? Sizes for header, favicon, avatar?
- 0 if the book shows a form or color that the files do not contain, or if the logo appears redrawn.

### 3. Color and accessibility · weight 15
- Values given in all needed formats? Roles stated? Proportions?
- Every text and control pairing the book uses: measure WCAG ratio and APCA Lc with `scripts/contrast.py`. Count the failures.
- Logo colors measured against their own grounds.
- 0 if body text pairings fail WCAG 4.5:1 and the book recommends them.

### 4. Typography · weight 10
Faces, roles, licenses, a named scale with sizes, line heights and weights, minimum sizes; the book's own pages using that scale.

### 5. Internal consistency · weight 15
Does the book follow its own rules? Measure the book's own pages against the rules it states: clear space around its own logos, its own type scale, its own spacing, its own colors. Each contradiction is a finding.

### 6. Applicability · weight 10
Could a designer apply it without asking? Rules stated as values, not adjectives; correct examples and wrong-use examples for each rule; real surfaces shown whole (header, social, presentation).

### 7. Claims and voice · weight 5
Example copy and stated facts match what the organization publishes; figures carry their boundary; no invented statistics; one spelling convention; a never list if the voice needs one.

### 8. Delivered files · weight 10
- Logo in vector and raster for every form, light and dark, one-color; favicon and app icon sizes; fonts or font licenses; color files; templates if promised.
- Files named consistently; no raster-only logos; no text left unoutlined in logo files (`scripts/logo_inspect.py` reports this).

### 9. Page craft · weight 5
The composition rules in `../standards.md` §3 applied to the book itself: figures fill their zones, callouts touch their targets, interfaces shown whole, consistent spacing.

## Verdict

| Total | Verdict |
|---|---|
| 85 and above | Accept |
| 70 to 84 | Accept after the listed revisions |
| 50 to 69 | Revise and resubmit |
| below 50 | Rework: the foundation is not reliable |

Any area scored 0 caps the verdict at "Revise and resubmit", whatever the total.
