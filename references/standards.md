# Standards

The reference standard for both modes: in Build, the book is made to meet it; in Audit, the delivered book is compared against it. Each standard names the failure it prevents, so it can be adapted to a brand without losing its point.

Contents: 1 Logo sizes · 2 Header standard · 3 Composition rules · 4 Wrong-use template · 5 Tables · 6 Contrast · 7 Motion tokens and rules · 8 Separators · 9 Claims · 10 Stock and generated imagery · 11 Spelling and punctuation

---

## 1. Logo sizes

- **Whole pixels only.** Every screen size the book states is a whole pixel value. Use `scripts/logo_inspect.py --heights` to get the whole pixel width for each whole pixel height.
- **One minimum,** the same on every ground, tested on letters and outline strokes (decorative fine detail is not expected to resolve). State it in px for screen and in mm for print.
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

**Failure they prevent:** pages that are individually "fine" but read as cramped in one place and empty in another; badges whose target the reader has to guess; interfaces cropped so that the reader cannot see what is being specified; "live" pages that look static.

## 4. Wrong-use template

One template for every wrong-use page in the book:

- The page title reads "[Subject] · wrong use". One term only ("Wrong use"), never "Never", "Don't" or "Before".
- One guidelines-only marker color (a red that is not in the brand palette) used for the tag, the tile frames and the × badges. It never appears outside wrong-use pages.
- Equal tiles, at most ten per page, each showing a real example (the logo misused, a real photo of the banned subject), never an empty labeled box.
- A two-line caption under each tile: "× what is wrong" and "Instead: what to do".
- No correct example on the wrong-use page; the correct use is on the page before it.

**Failure it prevents:** wrong-use pages in different styles across chapters, captions that only describe the error without the fix, and pages the reader cannot learn from.

## 5. Tables

- One joined frame around the table; row hairlines only, no column lines, no fills.
- Labels in the label face (often a monospace), values in the text face.
- A stated value is a filled dot in the active color; "not stated" is an open ring.
- At most one live (pulsing) status dot per view; dark and light count as separate views.

## 6. Contrast

- Measure every pairing with `scripts/contrast.py`: WCAG 2 ratio and APCA Lc.
- Text: WCAG 4.5:1 for body text, 3:1 for large text. APCA: about Lc 60 for medium-weight interface labels around 16 px, Lc 75 for body text.
- Controls and boundaries: WCAG 3:1 against the ground, by fill or by edge.
- Logo colors against their intended ground: 3:1 is the floor; below it is a finding for the logo designer.
- Report both metrics. When they disagree (WCAG passes, APCA does not), show the person the pairing and let them decide; do not change a brand color on your own.

## 7. Motion tokens and rules

Name a small set of tokens and use nothing else. A workable starting set:

| Token | Value | For |
|---|---|---|
| `--fast` | 150 ms | color and opacity changes, small state changes |
| `--base` | 300 ms | most movement: a row opening, an underline drawing |
| `--slow` | 460 ms | large movement: a panel, the header changing size |
| `--live` | 2400 ms | one repeating pulse for a live status |
| `--settle` | cubic-bezier(.2, 0, 0, 1) | the default easing: starts at once, settles slowly |

Rules worth stating: motion confirms an action or shows a change of state, never decorates; nothing moves on its own except a live status; with `prefers-reduced-motion` everything changes at once; no motion above `--slow` in the interface.

## 8. Separators

- Each part opens with a full-bleed separator page on the darkest ground: part number, part name, and the list of chapters in it with page numbers.
- Separator and Contents lists are generated from the chapter list at build time.

## 9. Claims

- **A claim published on the organization's live site today is usable.** Draft documents are drafts: where they hold back a claim the live site publishes, the live site wins; where they make a claim the site does not, it is not usable yet.
- Record every published claim word for word in `voice.publishedClaims`, with the page and the date read.
- A figure that has a boundary (what it measures, where, under which conditions) is never shown without its boundary sentence. If a surface cannot hold the sentence, it cannot hold the figure.
- Banned wording goes in `voice.words.never`; `scripts/banned_words.py` enforces it and allows only quoted passages (the never list itself, wrong-use captions, conflict entries). Approved wording always wins: a never-word that is part of an approved or published line (for example "zero water" inside "Zero water waste") is not flagged in that line.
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

**Generated images inside the book** are allowed for three uses only, each labeled on the page: image-world examples (`GENERATED · EXAMPLE`, standing in until real photography exists), wrong-use examples of the banned imagery (`GENERATED · WRONG USE`), and mockup scenes with the real logo placed on them (`MOCKUP · GENERATED SCENE`). A generated image never shows the logo, lettering, the organization's own product, site or people, or a real person. The logo is always placed from the source files with `scripts/place_logo.py`. Workflow and prompts: `build/imagery.md`. Examples not generated come from openly licensed sources (CC0 or public domain) with their source recorded.

## 11. Spelling and punctuation

- One spelling convention for the whole book (for example American English), stated in the Voice chapter.
- No em dashes in the book's copy unless the brand's voice uses them; prefer a period, a colon or a comma.
- Typographic quotes and apostrophes in display copy; straight quotes in code.
