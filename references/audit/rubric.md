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
Which of the 14 chapters in `../build/chapters.md` exist, in substance (a chapter that is one decorative page counts as missing).
- 4: all chapters the brand needs, or a stated reason for each absent one.
- 2: Foundation complete, System or Application thin.
- Data, diagrams and components (09) is needed by any brand that makes presentations, reports or dashboards, which is nearly every brand. Absent without a stated reason, Coverage scores 2 at most. A brief that excluded it is the only exemption.
- 0: Foundation incomplete (logo, color or type missing).

### 2. Logo integrity · weight 20
The book against the delivered logo files.
- Do the files exist for every form the book shows, in vector? Do they match what the book shows (shape, color, gap)?
- Clear space and construction stated as measurable values? A single, tested minimum? Whole pixel sizes?
- A "which form, when" rule? Sizes for header, favicon, avatar?
- A slide logo rule by deck type: the full lockup on cover and closing slides only, a compact logo or the logotype alone on inner slides, at one whole pixel size and position, from existing files only. Missing: 3 at most. A lockup cropped, masked or retyped to make a form the files do not contain is a blocker and scores 0, like any redrawn logo.
- 0 if the book shows a form or color that the files do not contain, or if the logo appears redrawn.

### 3. Color and accessibility · weight 15
- Values given in all needed formats? Roles stated? Proportions?
- Every text and control pairing the book uses: measure WCAG ratio and APCA Lc with `scripts/contrast.py`. Count the failures.
- When HTML source was delivered: every hover and focus change that `scripts/hover_contrast.py` fails counts as an accessibility failure here, also when both end states pass.
- Logo colors measured against their own grounds.
- Charts: a categorical palette in a fixed slot order, derived from the brand tokens (tints of existing colors where the brand has one accent), each slot measured against its ground and every pair checked for color blindness (`scripts/chart_palette.py`). Charts in the book in colors outside the palette, or no chart palette at all: 2 at most.
- 0 if body text pairings fail WCAG 4.5:1 and the book recommends them.

### 4. Typography · weight 10
Faces, roles, licenses, a named scale with sizes, line heights and weights, minimum sizes; the book's own pages using that scale.

### 5. Internal consistency · weight 15
Does the book follow its own rules? Measure the book's own pages against the rules it states: clear space around its own logos, its own type scale, its own spacing, its own colors. Each contradiction is a finding. This includes the book's own charts, diagrams and slides (in In use, in the deck templates delivered with it): a template slide with two filled highlights, a chart in an off-palette color or a deck with the full lockup on every slide contradicts its own chapter.

### 6. Applicability · weight 10
Could a designer apply it without asking? Rules stated as values, not adjectives; correct examples and wrong-use examples for each rule; real surfaces shown whole (header, social, presentation).

The parts other people build decks and reports from are where an unclear book shows first. Check each, and record a finding for each one missing or stated only in adjectives:

| Check | Looks for |
|---|---|
| Card variants | Each variant with its job, form and limit; a hierarchy; frames only on units read as peers, never on a table or a single chart; at most one active unit and one filled highlight per slide; a comparison as one table whose rows run across all options |
| List marker | One marker style; numbers only where order matters; no list markers inside components |
| Which chart, which job | A table of jobs against chart types, with what not to use |
| Chart rules | One highlighted series; a message as the title; every value labeled; actual against plan with a divider, labels and dashed outlines; years in full on the axis; negatives below a strong zero line with a minus sign |
| Diagrams | Flows, process steps, timelines and layers with stated line weights, connectors and direction marks; a timeline that sets own milestones against outside events in separate lanes, with a today line that never collides with labels |
| Org charts | Portraits of one size and one crop, unframed; hierarchy from position and connectors with dots at splits; a receding initials tile for anyone without an approved portrait |
| Slide layouts | A grid in whole pixels and the layouts shown as whole slides |
| Wrong use | One wrong-use page each for cards, lists, charts, diagrams and slides |
| When to use what | Parts a designer chooses between say what they are for, what they are not for and what to take instead (`../standards.md` section 16) |

- 4: all nine checks met, with the book's own slides and charts following them.
- 2: no Data, diagrams and components chapter, or half the checks missing: a designer building the first deck will invent the cards, the chart colors and the slide logo.
- 0: no chart, diagram or slide guidance at all, and the book's own examples contradict each other.

### 7. Claims and voice · weight 5
Example copy and stated facts match what the organization publishes; figures carry their boundary; no invented statistics; one spelling convention; a never list if the voice needs one.
- Sample data in charts is labeled as sample data; a chart that shows invented figures as real is a finding.
- 0 if a team page or org chart shows a generated face, or a stock photo, as a named person.

### 8. Delivered files · weight 10
- Logo in vector and raster for every form, light and dark, one-color; favicon and app icon sizes; fonts or font licenses; color files; templates if promised.
- Templates promised in the brief: by occasion, at real size, with the longest text each field takes; checked with `scripts/template_check.py` when they are HTML.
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
