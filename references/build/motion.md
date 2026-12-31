# Motion: from the brand's character to values

Every brand book used to get the same four durations. Then a brand that calls itself calm and a brand that calls itself playful open a panel in the same way, and the Motion chapter says nothing about either. This step starts from the words the brand uses about itself and ends in values a script can check.

Do it before chapter 08 is written, after the principles of chapter 01 are agreed.

## 0. Measure what already moves

If the brand has a site or an app, read it first. A brand that has moved one way for years has already taught its users something, and the owner should know it before picking.

```bash
python scripts/motion_read.py page https://example.com --json options/site-motion.json
python scripts/motion_read.py page https://example.com --reduced
python scripts/motion_read.py video recording.mp4 --brand brand.json
```

- `page` lists the durations and curves in use and how often, what moves on its own, and what makes the browser lay the page out again on every frame. Then it scrolls through the page and names what scrolling moves, whether the site takes the wheel, and which titles end up under the header when a link jumps to them. Show the person the first line of that list next to the options: "your site uses 300 ms with the browser's own curve, 140 times".
- `video` is for a movement you can see and not read: an app, a film, a reference the person sends. Record at 60 frames per second and cut to one movement. The script says how sure it is; at 25 or 30 frames per second trust the time and not the curve.
- A reference somebody else made is measured, not copied: take the time, the curve and the distance as numbers, name the source in the project notes, and put them on the board as one of the options.

## 1. Take the brand's own words

Collect the adjectives from the strategy, from chapter 01 and from the intake. Use the ones the owner wrote or agreed to. If there are none, ask for three in the intake round; do not make them up.

## 2. Show two or three characters, moving

```bash
python scripts/motion_curve.py propose --words calm trustworthy precise --json options/motion.json
python scripts/motion_curve.py board options/motion.json --brand brand.json --out options/motion.html --png options/motion.png
```

A character is two measured things: **overshoot** (how far a movement goes past its end before it settles) and **arrival** (when 90% of the way is covered). The board moves the same dot and the same panel with each character, side by side, with the curve, its frames and what the character costs.

- Send the live board, not only its picture. Nobody can pick a movement from a still.
- Write the board in the person's language: put `"labels"` into `options/motion.json` with the board's words translated (`{"How the brand moves": "...", "Play again": "...", "Option": "..."}`).
- The words the script does not know are named in its output. Decide with the person which character is closest; add the pair to `CHARACTERS` when it will come up again.
- The word lists, the overshoot limits and the choice of steps are this skill's proposal. The durations are steps of Material 3's published scale and the curves without overshoot are its easing tokens, so the proposal starts from something people already know. Say this when you show it.
- No answer (an unattended run): take the best match, list it under Assumptions, and record `by` as `assumed`.

## 3. Record the pick

```json
"motion": {
  "character": {"id": "calm", "words": ["calm", "trustworthy"], "overshootMax": 0, "range": [150, 600],
                "why": "The brand handles other people's money. A movement that bounces reads as play.",
                "by": "Brand owner", "date": "2026-12-30"},
  "tokens": {"--fast": "150ms", "--base": "400ms", "--slow": "600ms",
             "--enter": "cubic-bezier(.2, 0, 0, 1)", "--settle": "cubic-bezier(.2, 0, 0, 1)"},
  "scroll": {"page": "native", "drives": [],
             "why": "People come to read figures. The page answers their hand and nothing else moves.",
             "by": "Brand owner", "date": "2026-12-30"}
}
```

A character of the brand's own is fine: give it any `id`, an `overshootMax` in percent and a `range` in ms. A token that is outside the range by decision (an endless line, a pulse) goes in `character.exempt`. `scroll` is the answer to the two questions in section 5, When the page scrolls.

## 4. Check it

```bash
python scripts/motion_curve.py check --brand brand.json          # the tokens fit the character
python scripts/system_check.py guidelines.html --brand brand.json --tokens tokens.css   # the pages use only the tokens
python scripts/motion_read.py page https://example.com --brand brand.json   # the site scrolls as the owner decided
```

`system_check.py` reads the speed curve of every transition and animation beside its duration. The most common finding is `ease`: the browser's own curve, on an element whose author gave a duration and forgot the curve.

## 5. Decide what moves, before how

The tokens say how fast. Two questions come first, and the chapter answers them in a table.

**How often does one person see it?** The more often, the less it may move. A flourish is a pleasure once and a delay the fortieth time that day.

| Seen | Examples | How much |
|---|---|---|
| All day, dozens of times | hover, tab, menu, toggle, keyboard shortcut | color and opacity on `--fast`; the control answers on the frame of the press |
| A few times a day | dialog, panel, accordion, message | one movement on `--base` or `--slow`; closing is never slower than opening |
| Once in a while | first screen of a site, a success, a film, a campaign page | its own rhythm; the only place for a long movement |

**What does it tell?** One word: an answer (this was pressed), a place (this came from there), a state (this is on now), or the same thing moved. If no word fits, it does not move.

Then, for each part that moves:

- **It starts where it comes from.** A menu grows from its button, a panel from its edge, a dialog from its center. A thing that appears from nowhere has to be found again.
- **One movement at a time in one area.** Two things that move side by side are two things nobody follows.
- **Nothing else jumps.** A line that appears, a number that grows, a button that shows a spinner keep their space, so the words around them stay still. Figures that change are tabular.
- **Hover is a bonus.** Touch screens have none: whatever a hover shows can be reached without it, and hover styles sit inside `@media (hover: hover) and (pointer: fine)`.
- **The focus ring appears at once.** It is not animated, not clipped by a moving box, and stays with reduced motion.

This table is this skill's proposal, built on a rule interface designers have used for years. Record what the person agrees to in `rules`.

### When the page scrolls

Scrolling is the one movement the reader makes with their own hand, and the one they make most. Ask the owner two questions about it in the round where the character is picked, on a page they can scroll: a picture shows neither.

**1. Who scrolls the page, the browser or the site?** The proposal is the browser. A site that takes the wheel and moves the page in its own time feels heavier or softer, which can suit a brand. The price is that what the browser did by itself is now the site's job to keep working. If the owner wants it, record why, and try each of these before it goes out: the keyboard (space, arrows, Page Down), touch, a link inside the page, searching in the page, a dialog or a long menu that scrolls on its own, and a reader who asked for less motion, for whom the browser scrolls again.

**2. Does scrolling move anything, where, and to tell what?** The proposal is nothing. The same test applies as for every other movement: one word, or it does not move. A part that turns while the page goes by, because it can, tells nothing. Steps that change beside a product that stays in view can tell a place: this step belongs here. A header that changes its size once is a change of state and not meant here. When something does move:

- It moves in the places the owner named, and nowhere else. A page where every section arrives has no moment left.
- What stays in view stays with `position: sticky`. No script holds the page still.
- Only transform and opacity change, so the page keeps up with the hand.
- It stands at every point. A reader may stop anywhere, and what is on the screen there can be read. Scrolling back plays it back.
- Text that has to be read does not move while it is being read.
- A reader who asked for less motion sees the finished state in its place, with no empty stretch left where the movement was.

Record both answers in `motion.scroll`, and the sentence the book prints in `rules`. `page` is `native` or `smoothed`. `drives` lists each part with `what`, `tells` and `reduced` (what a reader who asked for less motion sees instead); an empty list is an answer too and means that scrolling moves nothing:

```json
"drives": [{"what": "the three steps on the product page", "tells": "a place: which part of the product the step is about",
            "reduced": "the three steps one under the other, each with its picture"}]
```

`motion_read.py page <address>` finds what scrolling moves, whatever moves it (a script or the browser's own scroll timeline). With `--brand` it says where a page differs from the decision. A part that must move to say what it says, such as a line that shows how far one has read, carries `data-scroll-ok="why"`.

## 6. For readers who asked for less motion

`prefers-reduced-motion` means less, not nothing. What travels, grows, turns, blurs or draws itself is gone. What changes color or opacity stays, because it is how a reader sees that a message arrived. WCAG 2.2 draws the same line: 2.3.3 (level AAA) asks that movement started by an interaction can be switched off, and does not count color and opacity as movement. Scrolling is such an interaction: the page going by is what the reader asked for, anything that moves on top of it is not.

- A loop stops on a frame that still says what it said. A number that counts up shows its value. A spinner keeps saying "working" with a slow change of opacity.
- An element that enters with an animation is visible without it. Otherwise switching the animation off hides it.
- The template's `page.css` holds the rule for the book's own pages. `python scripts/motion_read.py page guidelines.html --reduced` opens a page as such a reader and fails when something still moves, scripts and films included, also when it moves only while the page is scrolled.

**What moves on its own** for more than five seconds, beside other content, needs a way to pause, stop or hide it (WCAG 2.2, 2.2.2, level A): a logo wall, a background film, an endless drawing. `motion_read.py page` names each one. A brand that decides against a visible control decides against a level A criterion: say so, let the owner decide, and record it.

## 7. In the book

- Open chapter 08 with the character in one sentence, the words it comes from and the reason, then the tokens.
- Draw every curve with `motion_curve.py draw "<curve>" --ms <duration> --out curve.svg`. The drawing carries the movement as frames at equal times, so the PDF shows how it moves and not only a line. The HTML shows it live.
- Say what happens when the page scrolls in two sentences: who scrolls it, and what scrolling moves. "The browser scrolls the page. Scrolling moves nothing" is a complete answer.
- State what the character forbids as rules with their reason: "Nothing goes past its end. A movement that bounces reads as play, and the brand handles payments."
