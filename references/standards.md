# Standards

The reference standard for both modes: in Build, the book is made to meet it; in Audit, the delivered book is compared against it. Each standard names the failure it prevents, so it can be adapted to a brand without losing its point.

Contents: 1 Logo sizes · 2 Header standard · 3 Composition rules · 4 Wrong-use template · 5 Tables · 6 Contrast · 7 Motion tokens and rules · 8 Separators · 9 Claims · 10 Stock and generated imagery · 11 Language, spelling and punctuation · 12 Where a rule comes from · 13 Charts · 14 Icons · 15 Slides and exported decks · 16 When to use what · 17 Templates people fill in · 18 Other companies' logos and permissions · 19 Film · 20 Looks nobody decided

---

## 1. Logo sizes

- **Whole pixels only.** Every screen size the book states is a whole pixel value. Use `scripts/logo_inspect.py --heights` to get the whole pixel width for each whole pixel height.
- **One minimum,** the same on every ground, tested on letters and outline strokes (decorative fine detail is not expected to resolve). State it in px for screen and in mm for print. `scripts/logo_sizes.py` draws every form at its true size and enlarges it without smoothing; the number is chosen from that picture, and the picture goes on the page beside the number.
- **The profile picture is checked in a circle.** Most networks cut it round. The file for it holds the mark at a size whose corners stay inside; the same script says how large that is.
- **Sizes on real surfaces are stated, not implied:** header (top of page and after scrolling), favicon, app icon, social avatar, presentation cover, document header.
- **Failure it prevents:** a minimum that differs by ground makes dark and light versions of the same layout differ; decimals cannot be applied; a minimum tested on decorative detail comes out absurdly large and pushes every layout to oversize the logo.

## 2. Header standard

The website header is where the logo is seen most. Specify it completely:

| State | Bar height | Logo height | Ground | Hairline |
|---|---|---|---|---|
| Top of page | stated, whole px | maximum header logo size | transparent over the hero, or solid | as designed |
| After scrolling past a stated distance | stated, whole px | minimum header logo size | solid | as designed |
| Below a stated breakpoint | stated | one size, no change on scroll | solid | as designed |

- The same logo file in both states and both modes; identical sizes in dark and light.
- Navigation labels, status and switches keep their size; only the bar and the logo change.
- The change animates with a motion token.
- **The space left under the bar.** A link inside the page brings its title to the top edge of the window, and a bar that stays there covers it. State the space the page keeps free: the height of the bar after scrolling plus one step of the spacing scale, in whole pixels, and again below the breakpoint when the bar has another height there. It goes into the site as `scroll-padding-top` on the page and into `brand.json` as `logo.header.scrolled.anchorPx`. It also helps a reader who moves through the page with the keyboard: WCAG 2.2, 2.4.11 (level AA) asks that the part in focus is not hidden completely, and the W3C lists scroll-padding as a way to meet it (technique C43). `motion_read.py page <address>` jumps to every linked title and names the ones the bar covers.

**Failure it prevents:** a contents list where every click seems to land one paragraph too far.

## 3. Composition rules

Apply to every page of the book, and check them with `scripts/layout_check.py`.

1. **One idea per page.** One title, one lead paragraph (a stated maximum number of lines; eight is a workable ceiling for a guideline), one primary figure. Split pages that need more than six callouts, or two figures plus a table.
2. **The figure fills its zone.** Centered in its zone, or aligned to the grid with the legend in the remaining column. No zone more than one third empty; no content against one side with the other side blank.
3. **Callouts touch what they name.** A numbered badge sits on or directly beside its target, with a leader no longer than 80 px. Badges never float in a row above the figure. Leaders never cross and never converge on one point.
4. **The legend sits next to the figure,** numbered in reading order (left to right, then down), never column by column. Items share one gap and one text width.
5. **One spacing scale on every page.** For example 16 px from a label to its figure, 24 px from a figure to its caption, 48 px between blocks. No other gaps.
6. **An embedded interface is shown whole.** It scales to fit the frame's width and the frame hugs it: no blank band inside the frame, nothing cut at any edge. "Full view" may only label a figure that passes this.
7. **A ground effect (glow, gradient) never ends on a hard edge.** It sits inside a framed figure or fades out before the edge.
8. **A page that says "live" plays without a hidden gesture:** on its own, in a loop, with a visible Replay control. A page that only shows stills is not titled as motion.

9. **No text is printed on other text.** `layout_check.py` compares every line on a page with every other one. It happens when a rule or a caption grows after the page was laid out, so run the check again after every change of text.

**Failure they prevent:** pages that are individually "fine" but read as cramped in one place and empty in another; badges whose target the reader has to guess; interfaces cropped so that the reader cannot see what is being specified; "live" pages that look static.

## 4. Wrong-use template

One template for every wrong-use page in the book:

- The page title names the subject and says "wrong use" in one form for the whole book, for example "Logo: wrong use". One term only, never "Never", "Don't" or "Before".
- One guidelines-only marker color (a red that is not in the brand palette) used for the tag, the tile frames and the × badges. It never appears outside wrong-use pages.
- Equal tiles, at most ten per page, each showing a real example (the logo misused, a real photo of the banned subject), never an empty labeled box.
- A two-line caption under each tile: "× what is wrong" and "Instead: what to do".
- No correct example on the wrong-use page; the correct use is on the page before it.

**Failure it prevents:** wrong-use pages in different styles across chapters, captions that only describe the error without the fix, and pages the reader cannot learn from.

## 5. Tables

- One joined frame around the table; row hairlines only, no column lines, no fills.
- Labels in the brand's label style, values in the text face.
- A stated value is a filled dot in the active color; "not stated" is an open ring.
- At most one live (pulsing) status dot per view; dark and light count as separate views.

## 6. Contrast

- Measure every pairing with `scripts/contrast.py`: WCAG 2 ratio and APCA Lc.
- Text: WCAG 4.5:1 for body text, 3:1 for large text, measured on the rendered page over the real ground (`scripts/text_contrast.py`), opacity included. APCA: about Lc 60 for medium-weight interface labels around 16 px, Lc 75 for body text.
- Every frame of a hover keeps the label at its contrast floor, not only the two end states (`scripts/hover_contrast.py`); the same goes for a focus change. A crossfade that swaps the text and fill colors passes through a point where both are the same, and a sweep or mask edge over the letters breaks them: keep the label color still, or keep the moving edge off the label.
- Controls and boundaries: WCAG 3:1 against the ground, by fill or by edge.
- Logo colors against their intended ground: 3:1 is the floor; below it is a finding for the logo designer (`scripts/logo_sizes.py` measures it for every form on the ground given with it).
- Report both metrics. When they disagree (WCAG passes, APCA does not), show the person the pairing and let them decide; do not change a brand color on your own.

## 7. Motion tokens and rules

Name a small set of tokens and use nothing else. The values follow the brand's character: `build/motion.md` turns the brand's own words into two or three sets, shown moving, and the person picks one. When there is no strategy and no answer, this set is the fallback. It is a proposal like any other default here (section 12): 150 and 300 ms and the curve are Material 3 tokens, 460 and 2400 ms are this skill's own.

| Token | Value | For |
|---|---|---|
| `--fast` | 150 ms | color and opacity changes, small state changes |
| `--base` | 300 ms | most movement: a row opening, an underline drawing |
| `--slow` | 460 ms | large movement: a panel, the header changing size |
| `--live` | 2400 ms | one repeating pulse for a live status |
| `--settle` | cubic-bezier(.2, 0, 0, 1) | the default easing: starts at once, settles slowly |

Duration and curve are checked together: `system_check.py` reads both on every element, `motion_curve.py check` compares the tokens with the character on record.

Rules worth stating, each a proposal until the person agrees (`build/motion.md`, sections 5 and 6, has the reasons):

- motion confirms an action or shows a change of state, never decorates; what a person sees all day moves least;
- one movement at a time in one area, and nothing around it changes place;
- nothing moves on its own except a live status; what does so for more than five seconds beside other content can be paused, stopped or hidden (a standard: WCAG 2.2, 2.2.2);
- the browser scrolls the page, and scrolling moves nothing but the page; an exception names its place and what it tells (`motion.scroll`);
- with `prefers-reduced-motion` nothing travels, grows, turns or blurs; color and opacity still change. `motion_read.py page <page> --reduced` checks it;
- the focus ring appears at once; no motion above `--slow` in the interface.

**Failure it prevents:** a tool that is pleasant in the demo and slow on the tenth use of the day; a page that makes a reader with a balance disorder ill; a page that answers that reader by switching off every sign that something happened.

## 8. Separators

- Each part opens with a full-bleed separator page on the darkest ground: part number, part name, and the list of chapters in it with page numbers.
- Separator and Contents lists are generated from the chapter list at build time.

## 9. Claims

- **A claim published on the organization's live site today is usable.** Draft documents are drafts: where they hold back a claim the live site publishes, the live site wins; where they make a claim the site does not, it is not usable yet.
- Record every published claim word for word in `voice.publishedClaims`, with the page and the date read.
- A figure that has a boundary (what it measures, where, under which conditions) is never shown without its boundary sentence. If a surface cannot hold the sentence, it cannot hold the figure.
- Banned wording goes in `voice.words.never`; `scripts/banned_words.py` enforces it and allows only quoted passages (the never list itself, wrong-use captions, conflict entries). Approved wording always wins: a never-word that is part of an approved or published line (for example "zero water" inside "Zero water waste") is not flagged in that line.
- **The check knows what it did not read.** `claims_check.py` reads elements marked `data-copy` and embedded pages. In example copy every percentage, multiple, amount with a scale word, year, certification and counted thing is a claim, in any language. Words of the brand's trade that make a bare number a claim in a mockup go in `voice.claimNouns`, status words of the book's language in `voice.statusWords`. A book with nothing marked exits 2: not checked, which is not a pass.
- A status (a site "active", a product "available", a date "live") is a claim like a figure. Status labels, pulsing live dots and mockup panels follow the same rule: published today, or marked as a placeholder. `scripts/claims_check.py` checks them.
- Every value the book states about the logo (gap, clear space, mark size, minimums) is measured from the files with `scripts/logo_inspect.py --measure`, and files of one form drawn differently on dark and light ground are a finding for the logo designer, listed in chapter 14.

## 10. Stock and generated imagery

Stock or AI-generated imagery is never used as found. It becomes usable only when a designer composes it to meet all five conditions:

1. framed by the Image world rules;
2. in black and white, or in the brand's color grade;
3. carrying a system element on it (a frame, a label in the label face, the brand world element);
4. shown together with a real brand element, never alone as the subject;
5. its source and license recorded.

Never used, however it is transformed, unless the brand states otherwise: flowing code, streams of 0s and 1s, glowing circuit boards, blue holograms, robot hands, a brain inside a network, neon server corridors, handshakes over a globe.

Generated motion starts only from the brand's own product render or photo, shows the product, and invents nothing that contradicts the real object.

**Generated images inside the book** are allowed for three uses only, each labeled on the page: image-world examples ("Generated example", standing in until real photography exists), wrong-use examples of the banned imagery ("Generated, wrong use"), and mockup scenes with the real logo placed on them ("Mockup, generated scene"). A generated image never shows the logo, lettering, the organization's own product, site or people, or a real person. The logo is always placed from the source files with `scripts/place_logo.py`. A box, a mug or a card does not need a generated scene at all: `scripts/mockup_3d.py` models it, lays the logo file on it and computes the light ("Mockup, 3D scene"). Workflow and prompts: `build/imagery.md`. Examples not generated come from openly licensed sources (CC0 or public domain) with their source recorded.

**What stays and what changes.** Two lists, side by side on one page of chapter 11: four to six things every picture has in common (light, medium, distance, how many things stand out, how the colors relate), and the things that are different each time (who does what, product, place, season). Whoever needs a new picture fills in the second list and leaves the first alone. Recorded in `imagery.constants` and `imagery.varies`; `scripts/image_gen.py --brand` writes prompts from the two. How many stay is this skill's proposal. Failure it prevents: fifty correct photographs that do not belong together, or one photograph taken fifty times.

## 11. Language, spelling and punctuation

The book is read by people who were not in the room. Its language is checked like its colors.

- **Written in the book's language, not translated into it.** Draft each page directly in that language. A sentence built on the pattern of another one is grammatical and still sounds foreign, and a reader who stumbles over the sentence doubts the rule.
- **A rule is a whole sentence that says who does what.** "The logo keeps its distance: one mark height on every side." Not "Clear space: 1x", and not a string of nouns. Captions, labels and table cells may be short; running text is not made of fragments.
- **Plain word order, one thought per sentence.** No slogan in place of an instruction, no row of three-word sentences, no sentence that is only there for its sound.
- **The words the team uses.** A technical term stays in the form people say at work, whichever language it comes from; a translation nobody says is harder than the original. One thing has one name in the whole book: record the pairs in `voice.terms` (`say`, `not`).
- **Nothing from the workshop.** No "option B", no "the old rule", no "as decided last week". The book states what holds now.
- **Read aloud by somebody who speaks it.** `python scripts/book_text.py sheet guidelines.html --out check/text.md` puts every sentence on a line of its own, without the layout, and names the ones worth reading twice. That is a list to read, not a pass. When no native speaker has read it, say so in the delivery message.
- **An edit of the wording changes the wording.** Figures, quotes, names, claims and how strict a rule is stay as they are. "Must" does not become "should" because it reads more kindly. `book_text.py compare` against the version before the edit names both.
- **Habits of generated text** are listed by the same sheet: a contrast nobody asked for, an opening that only announces, a verdict at the end that repeats the paragraph, sentences that all begin alike, always three examples. In a rule book most contrasts are real ("the logo is placed, not redrawn"). Read each, and never replace them by a search.
- **Failure it prevents:** a book that is right in every value and that its own team finds tiring, unclear or foreign, and therefore does not open.

- One spelling convention for the whole book (for example American English), stated in the Voice chapter.
- No em dashes in the book's copy unless the brand's voice uses them; prefer a period, a colon or a comma.
- Typographic quotes and apostrophes in display copy; straight quotes in code.

## 12. Where a rule comes from

Every restriction the book prints is recorded in `brand.json` under `rules`, with one of six sources. Look for one in the order of the table: a published standard first, a decision last.

| Source | Meaning | Needs |
|---|---|---|
| `standard` | A published standard, an official guideline or a law asks for it (WCAG, ISO, Material, a data law) | the standard with its clause |
| `principle` | An established design principle or a published study supports it (proximity, visibility of system status) | the principle and who named it, or the study |
| `measured` | A check or a measurement forces it (two colors that cannot be told apart, a size under the minimum) | the report or file |
| `source` | A document the brand supplied states it (the strategy, the logo designer's sheet) | the document and page |
| `decided` | The person who owns the brand said so | who, and the date |
| `proposed` | This skill's default, or your own suggestion | nothing; it is not a rule yet |

- A `proposed` entry is printed only inside an element marked `data-proposed`, under a visible "Proposal" label, or not at all. It never appears as a wrong-use tile.
- Every wrong-use tile carries `data-rule="<id>"` pointing at an entry that is not `proposed`.
- **Every rule has a reason, printed directly under it** (`why` in the record, `class="why"` on the page): one sentence on what breaks when the rule is not followed. Label it by what it is: Standard, Research or Reason. Not on a page of its own at the end of the chapter, where nobody looks while applying the rule. "Because it looks better" is not a reason; "at this size the counter of the e closes" is.
- **Taste is called taste.** A decision with no standard behind it is recorded as `decided` and says so. Its reason is what the brand wants to be, not an invented principle.
- **A study is cited for what it found as a whole.** When only one of its examples supports the rule and its general result points the other way, it does not support the rule: record the rule as a decision.
- **The numbers in this file are held to the same test.** Those that name a published source are standards. The others (the 80 px leader, one third of a zone, eight lines, word limits, card counts) are this skill's defaults: `proposed` until the person agrees.
- The tables of defaults in `build/chapters.md` (which chart for which job, where the logo sits on a slide, how many series) are starting proposals. Show them, let the person strike or change rows, and record what is left.
- `scripts/rules_check.py brand.json guidelines.html --why` checks all of this; `--why` also fails a rule without a reason, and a reason that is recorded but not printed under its rule.
- **Failure it prevents:** a rule nobody can defend when it is questioned, and a book that forbids something its owner wants (a donut chart, a legend, a logo at the top of a slide). The owner overrules the page, and from then on every other rule in the book is read as an opinion.

## 13. Charts

The style of a chart is the brand's decision. That it can be read is not negotiable. Both are required; neither is traded for the other.

- **Which forms the brand uses** (bars, lines, a 100% bar, a donut, a pie) is decided by showing each candidate in the brand's style with the same sample data, never by a general rule. Where two forms can show the same data, both keep the same entity colors and the same order of parts.
- **Color means data.** One series, one color; the same entity keeps its color on every chart of a page or deck; a filter never repaints the series that remain.
- **A fill may not look like more data.** A gradient inside a mark stays within a small lightness range (state it; `chart_check.py` measures it), so one bar is never read as several segments. A highlight, glow or cap on a mark that could be read as another series or a target line is removed or drawn so it cannot be.
- **Separations are stated.** Whether segments are divided by a gap, by a line in the ground color or by nothing is one decision for the whole book, recorded once. No strokes appear that the decision does not name.
- **A legend the reader can match.** With two or more series there is a legend beside the plot, its swatches in the marks' own fills and in the marks' order. Two series whose colors are close for normal or color-deficient vision never sit side by side: `chart_palette.py` gives the distance, and the chart takes fewer series or different slots.
- **Readable values.** Either every value is labeled, or the plot carries horizontal gridlines and a labeled axis. A styled chart with neither is decoration.
- **Marks carry their attributes in the SVG** (`data-chart`, `data-mark`, `data-legend-for`, `data-grid`, `data-decor`), so `scripts/chart_check.py guidelines.html --brand brand.json` can check fills, entity colors, legends, palette membership and decoration. A color allowed outside the slots on one ground is recorded as an exception (`color.chart.<ground>.exceptions`, with its name, hex and who decided it); the check passes it and prints each use.
- **Failure it prevents:** a chart that looks designed and cannot be read, and its opposite, a chart that reads and looks like a spreadsheet default.

## 14. Icons

An icon set is a family when a few numbers draw every icon. The book states those numbers, and `scripts/icon_check.py` reads them back out of the files.

- One canvas, one stroke width, one cap and join, a stated set of angles, a stated set of corner radii.
- Where strokes meet, one rule: fully joined, or a clear gap of a stated size. Where a joint is cut out with a mask, the cut's radius is stated too.
- Inner and outer corners follow one stated rule (the same radius, or inner equals outer minus the stroke).
- A new icon is checked together with the existing ones before it is shown; official icon files are checked as delivered and never redrawn. A difference found in the official files is a finding for their designer, listed under open items.
- An icon's size beside text is stated as a rule in the text's own terms (for example the height of the lines it sits beside, rounded to an even pixel, with a floor), not as one fixed number.
- **Failure it prevents:** an icon that is "close" (a slightly rounder corner, a thinner stroke, a joint that almost closes), which the owner sees at once and a reviewer who only looks cannot name.

## 15. Slides and exported decks

- **Type is set in points at the slide's real size.** State the slide size in inches and pixels and the conversion between them. State the reading floor (for running text and for labels), and list every role under it with who decided it. A scale drawn only in pixels is not a slide scale.
- **The layout follows the content.** The book's layouts are a starting set. Content of a new kind gets its own layout, shown to the person before it is used; it is never forced into the nearest existing one, and nothing is added to a slide that its source does not say.
- **An image and the text beside it share their top and bottom edges;** text columns stay narrow and grow downward.
- **The logo on slides** (which form, where, on which slides) is a table the person decides per deck type; see `build/chapters.md`.
- **An approved example is used as approved.** The cover the book shows is the cover a deck gets.
- **Export is checked, not assumed.** After exporting to PowerPoint run `scripts/deck_compare.py deck.pptx --canvas <images of the approved slides> --texts <paragraphs> --min-pt <floor>`. It fails on missing text, on slides that are one picture, on slides that differ from the design, and on text under the floor outside the slides exempt by decision. Report which fonts the file needs and whether they are installed, and say that the comparison render is LibreOffice's unless the file was opened in PowerPoint.
- Things PowerPoint does differently and the book should say: it cannot switch on tabular figures, so columns of figures are right-aligned, not left-aligned to a tab; a slide number is a field (4, not 04); text with letter spacing and transparency can be clipped by other renderers, so near-opaque text is written opaque.
- **Failure it prevents:** a deck whose text was sized on a web canvas and reads as footnotes in the room; an export nobody compared, with a wrapped header or a clipped label on slide 16.

## 16. When to use what

A system with six card types, three grounds and ten templates raises one question every day: which one? A book that shows each part at its best and stops there leaves it to taste.

- Every part people choose between (a card, a chart form, a ground, an icon size, a photo treatment, a template) states three things beside its picture: **what it is for, what it is not for, and what to take instead.** Record them in `parts` in `brand.json`; `brand_skill.py` carries them into the brand's skill.
- "Not for" names a real case somebody will bring: "Not for a single new book. Take the book of the week." A sentence such as "not for unsuitable content" says nothing.
- Every "not for" that limits people is a rule like any other: it has a source and a reason (section 12).
- **Failure it prevents:** the most beautiful part is used for everything. The highlight card carries every sentence, the award template announces a holiday, and after a month nothing stands out.

## 17. Templates people fill in

A fault in a template is a fault in every piece made with it, and the people who fill it in never read the book.

- **Start from the occasions, not from formats.** Ask what the organization announces in a normal year and how often: a new customer, a product change, a report, an award, an event, an open position, an article, a person, a public holiday, a planned interruption. List the occasions with the person, then draw.
- **The occasion that comes most often gets two templates or more.** One mould for thirty posts a year reads as one post. Two occasions never share a mould with only the words changed.
- **The picture says what happened.** Cover the words: does the picture still belong to this occasion? If it would fit any other post, it is decoration.
- **Every template is a file at its real size,** with its fields marked, the longest real text each field takes, what the person has to have before starting (a photo, a logo, a permission), and what it is not for.
- **Sizes are read where the piece is seen.** A post 1080 px wide is seen about 390 px wide on a phone, so 32 px on the canvas reaches the eye as 11.6 px. State the floor in those terms.
- `python scripts/template_check.py templates/ --brand brand.json --sheet check/templates.png` checks size, reading floor, edge distance, the logo, the colors and the longest text, and draws all templates on one picture. Look at that picture for two things no script sees: do they belong to one brand, and is any of them the same idea twice?
- Sample content is marked as sample. A template never carries an invented customer, quote or figure as if it were real.
- **Failure it prevents:** a set that looked good with the designer's three words and breaks with a real job title; a feed of one repeated post.

## 18. Other companies' logos and permissions

The brand shows other logos (customers, partners, sponsors), and others show the brand's. Both sides need rules, and both need permission.

**Showing another company's logo**

- The file comes from that company: its brand page, or a person there. Not from a search, not redrawn, not recolored. A one-color version is used only when the company offers one.
- In a row, logos are matched by the area they cover, not by their height: a height of `k / √(width ÷ height)` with one `k` for the whole row is the start, then each is adjusted by eye. Equal heights make wide logos shout and square ones vanish.
- The order is stated and says nothing by accident: by alphabet, by date, or by a rule the partners know.
- Beside the brand's own logo, the two are kept apart by at least the larger of the two clear spaces. Whose announcement it is decides which one leads.
- Each one is recorded in `application.partnerLogos` with the file's source, the permission and its end. "They are a customer" is not a permission.

**Letting others show the brand's logo**

- One page that can be sent on its own: which file on which ground, the minimum size, the clear space, how the brand's name is written in a sentence, what may not be said (for example "official partner of"), and where to send a draft.
- For a sponsored event: the form for the event's own colors, the size on a backdrop seen from the back of the room, and who approves before it is printed.

**What is asked before a piece goes out**

- A table with one row per kind of piece: who approves it inside (a role), whose permission it needs outside (the customer who is named, the person in the photo, the photographer), and where that is kept. Record it in `application.permissions`.
- A photo of a person needs that person's written consent for this use. A quote is shown to the person who said it, in the form it will be printed.
- An agreement that ends takes its logos and quotes down with it: somebody owns that list.
- This is practice, not legal advice. The organization's own lawyers decide what consent has to say in its country; name the open questions in chapter 14.

**Failure it prevents:** a logo wall with a customer who left last year; a portrait used in an advertisement its owner agreed to for the team page.

## 19. Film

Only for a brand that makes films. The whole of it is in `build/film.md`; this is what a reviewer looks for.

- **Formats are stated with their safe area,** and each safe area with who asks for it and the day it was read.
- **Four cards, as templates:** title, name, captions, end. Checked with `template_check.py` like every template.
- **Captions whenever somebody speaks** (WCAG 2.2, 1.2.2), on a solid ground, also as a file; lines, characters and speed stated with their source.
- **The logo is placed from its file on the end card.** No letters are drawn by an image or video model.
- **No more than three flashes in a second** (WCAG 2.2, 2.3.1).
- **People, voices and music have a permission** that covers the place and the time.
- `python scripts/film_check.py check film.mp4 --brand brand.json` measures a finished film and draws its frames with the safe area.
- **Failure it prevents:** a name hidden under a button, a film nobody understands with the sound off, a music claim a week after it went out.

## 20. Looks nobody decided

Tools and templates bring a look of their own: labels in spaced capitals, a monospace face for every caption, words joined by middle dots, a black that is almost black, the same soft card around everything. A book made with this skill had them too, whatever the brand was, until version 1.6.

- **The template holds the structure, the brand holds the look.** `python scripts/tokens_export.py brand.json --book tokens.css` gives the pages the brand's colors, faces and lines. Where the record is silent the page stays plain black on white, so that a gap is seen as a gap.
- **Labels are words,** in sentence case and in the brand's label style. Capitals, spacing and a second face are used when the brand has decided on them, with a reason.
- **Lines, frames and numbers carry meaning or go.** A line separates two things that would be mistaken for one. A number stands before a step or a rank.
- `python scripts/look_check.py guidelines.html --brand brand.json` lists what it finds of these. Each one is taken out, or recorded in `looks` with the reason it is this brand's own. The list is this skill's reading of what is common today and it will age; it is a question and never a grade. In an audit, a finding from it is a preference and costs no points.
- **Failure it prevents:** two brands whose books cannot be told apart with the logos covered.

## 21. Names of products and sub-brands

An organization that grows gives names to things, and each name arrives with a wish for a logo of its own. Without a decision the brand has six small logos after three years, and its customers know none of them.

- **Ask first what has a name today:** products, services, programs, events, teams, companies that belong to it. Write the list as people really write them, all spellings included.
- **Does it need a name?** A name has to be learned, and somebody has to teach it. Where a plain word says what the thing is ("the mobile app"), the plain word is the better name.
- **Then four decisions for each, made by the owner:**

  | Question | The common answers |
  |---|---|
  | How is it written? | with the brand's name before it, or alone; its capitals; how an ending is attached in a language that has endings |
  | Does it have a logo? | none, the name is set in the brand's typeface; the brand's logo with the name beside it; a mark of its own |
  | Which comes first when both are there? | the order, which one is larger, the distance between them |
  | What replaces an old name? | the old name, the new one, and the date |

- **Show it, do not describe it.** Three arrangements (the brand alone with the product as text, both side by side, each on its own) with the real logo file, the longest and the shortest name, in a site header, on an app icon and on a slide. One pick for all products is easier to keep than one for each; an exception gets its reason.
- A name beside the logo is a new file, made once and approved like any other form. It is never typed beside the logo by the person who needs it.
- Record each under `names` in `brand.json`. `python scripts/banned_words.py --brand brand.json guidelines.html` then finds every wrong spelling, capitals included, and `design_md.py` passes the right one to the people who build the product.
- When there is one name only, that is an answer too. Say it in one line in chapter 02: "The brand has one name. Products are called by what they do."
- **Failure it prevents:** a product page that spells its own product three ways; a partner who does not know which of two logos is the company.

## 22. Where the brand appears

- **The list comes from the person, in the intake round** (`build/intake.md`, section 2), and is recorded under `application.surfaces`: each place with yes, no or planned, how often, and the page that shows it. The book covers what is used and is silent on the rest, and it says so: one table at the start of chapter 13 names both.
- **A place that is used has a page,** or a line in chapter 14 with who makes it and when. `scripts/rules_check.py` compares the list with the book.
- **Each place asks its own question,** and the page answers that one: from how far is it read (sign, stand, vehicle, screen in a room); what can the material hold (stitching, engraving, a stamp, one-color print: thinnest line and narrowest gap from `scripts/logo_sizes.py`); who fills it in and in which program (letter, invoice, name badge, signature); who cuts or covers it (a round profile picture, a phone's status bar).
- A number the brand cannot know is the supplier's: the smallest line a printer holds, the size of a stand. Name who has to be asked instead of printing a number from memory.
- **Failure it prevents:** twelve pages on vehicles for a company without a car, and nothing on the invoice it sends four hundred times a month.

## 23. After the book

A book is right on the day it is approved. What decides whether it is used is what happens in the months after.

- **What changes first.** List what carries the old look and put it in an order with the owner: what most people see and what costs nothing comes first (site, profile pictures, signatures, templates), what costs money when it wears out (signs, vehicles, printed stock). Nothing is thrown away for the book alone, unless the owner says so.
- **Who looks after it.** One role that answers questions, decides exceptions and holds the files. A book without one is answered by whoever is asked.
- **When it is looked at again.** A date, and what is done on it: take the last ten pieces that went out, lay them beside the book and count which rule was broken how often. A rule that one person broke needs a word with that person. A rule that everybody breaks is unknown or wrong: change the place where it is written, or change the rule.
- Questions that came twice are missing pages. Write them down when they come, and bring them on that day.
- Record all three under `upkeep`. They stand on one page in chapter 14, and the same page names the book's version and where the newest one is.
- The order and the rhythm are this skill's proposal until the owner agrees.
- **Failure it prevents:** two looks side by side for years; a book nobody opens after the launch because its first exception was never answered.

## 24. Illustrations

"Friendly line drawings with a lot of air" describes a hundred styles, and the second illustrator draws one of the other ninety-nine. What a style can be held to is a handful of numbers.

- **The picked sample is measured, then recorded.** `python scripts/illustration_check.py <sample.svg> --measure` reads the line weights and how lines end, every color with the part of the picture it covers, corner radii, gradients, transparency, effects. The person strikes, widens or rounds what it found. What is left stands in `brand.json` under `illustration` and on the page, in the same numbers.
- **All drawings are made at one scale.** A line of 8 is a line of 8 in the small drawing and in the wide one, so the two can stand on one page. When a drawing is needed larger, more is drawn; the lines do not grow.
- **What numbers do not hold** goes into `never`, in the owner's words: what the drawings do not show, how people are not drawn, which jokes are not made. The check prints that list to go through by eye.
- **Every new drawing is compared before it is shown:** `python scripts/illustration_check.py illustrations/ --brand brand.json --sheet check/illustrations.png`. Then look at the sheet, all of them beside each other. A drawing can have every number right and still be a poor one.
- A style that was measured on one drawing is a guess about the second. Draw the second and third before the numbers are printed.
- **Failure it prevents:** a set that drifts. Each new drawing is close to the one before it, and the twentieth no longer belongs to the first.

## 25. References

People say what they want by showing something somebody else made. That is useful, and it is the moment in which a book starts to belong to another company.

- **Two lists, at the moment the picture is opened.** What is taken as an idea, in words that fit any brand ("one large object on an empty ground"). What is left where it is, by name: its subject, its arrangement, its lettering, its words, the one detail everybody remembers. Recorded in `references`, with who showed it, the day and where it comes from.
- A taken idea that can only be explained by pointing at the picture is not an idea yet. Say it without the picture, or leave it.
- **Another color is not another idea.** A piece that keeps the arrangement and changes the palette is still that piece.
- **Before delivery the two are laid side by side:** `python scripts/reference_check.py brand.json guidelines.html --sheet check/references.png --final`. It finds the reference's own picture and words in the book. Whether a page is too close is decided by somebody who looks at the sheet, and is recorded under `compared`.
- The references themselves are not printed in the book, and the brand's own skill does not carry them. A photograph that chapter 11 borrows to explain a rule is another case: it stands inside `data-reference`, under the label "Reference, not [brand]".
- This is about being recognizable as oneself. It is no legal opinion; when somebody asks for one, say that a lawyer gives it.
- **Failure it prevents:** a launch on which the first comment is a link to the original.
