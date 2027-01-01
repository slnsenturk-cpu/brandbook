# brandbook

A Claude Code skill for brand guidelines that hold up when someone actually uses them.

It does two jobs, and a third when the book is done:

1. **Build.** You have a logo. The skill measures it, agrees the decisions with you, and builds a full brand guideline around it: 14 chapters in four parts, as a live HTML book and a PDF, with every rule stated as a number or a named file.
2. **Audit.** An agency delivered your guideline. The skill reads every page, checks the book against the files it came with and against its own rules, and gives you one PDF holding three things: a scored report in plain language, every finding shown on the page it is about, and a polite revision list you can send to the agency. When the book's source was delivered, a fourth: one fix prompt an agent can carry out on the book.
3. **Hand over.** Once a book is approved, it can become the brand's own skill: the rules sorted by what is being made, each with its reason, the values, the approved files to start from and a check for finished pieces. An agent asked for a post or a deck then works from the brand's decisions.

Both modes share one set of standards, and Build ends by auditing its own book, so what it delivers has already passed the audit a client would run.

It can also generate the book's imagery: example photos for the image rules, real examples of the imagery the brand never uses, and mockup scenes. The logo is never generated; it is placed from its source files in perspective, and every generated image is labeled as generated.

## Why

Most brand guidelines look finished and fail on first use. A minimum logo size that differs between dark and light. Clear space described as "generous". A logo in the book that does not match the delivered file. A wrong-use page with empty boxes. Contrast nobody measured. A "live" motion page that never moves.

None of these are matters of taste. They can be measured, so the skill measures them.

## What is inside

```
brandbook/
├── SKILL.md                     the workflow for both modes
├── requirements.txt             the Python packages the scripts need
├── references/
│   ├── standards.md             the shared standard: logo sizes, header, composition rules,
│   │                            wrong use, tables, contrast, motion, claims, imagery, language,
│   │                            where a rule comes from, charts, icons, slides and exported decks,
│   │                            when to use what, templates, other companies' logos and permissions,
│   │                            film, looks nobody decided, names of products, where the brand appears, after the book
│   ├── build/intake.md          what to collect and measure before building, the brand's field included
│   ├── build/chapters.md        the 14 chapters, each with what it must contain and how it is accepted
│   ├── build/imagery.md         would another company get the same answer; direction options from visual language
│   │                            to photography; generated examples,
│   │                            wrong-use images and mockups, with the real logo placed
│   ├── build/motion.md          from the brand's adjectives to durations and curves, as options shown moving; how much
│   │                            moves, by how often it is seen; readers who asked for less motion
│   ├── build/film.md            formats and safe areas, title, name, caption and end cards, people and music
│   ├── build/brand-skill.md     the approved book as a skill for agents
│   ├── build/production.md      files, page template, PDF export, the check loop
│   ├── audit/process.md         how to read and measure a delivered book
│   ├── audit/fresh-eyes.md      somebody who did not make the book reads it: who, what they get, what they answer
│   ├── audit/rubric.md          nine scored areas, 0 to 4, weighted to 100
│   └── audit/outputs.md         templates for the report, findings, revision request and fix prompt
├── scripts/
│   ├── setup_check.py           what the other scripts need and is not installed, with the commands to install it
│   ├── contrast.py              WCAG ratio and APCA Lc, for a pair or a whole palette
│   ├── chart_palette.py         derives chart colors from the brand tokens; checks contrast and color blindness
│   ├── logo_inspect.py          viewBox, colors, live text, raster inside, whole-pixel sizes; --measure: gap and mark size, dark vs light
│   ├── logo_sizes.py            the logo at its true small sizes, enlarged pixel by pixel; the smallest that holds; what a round frame cuts off
│   ├── checksums.py             proves the logo files were never edited
│   ├── banned_words.py          words the brand never uses, product names spelled wrong, and em dashes
│   ├── layout_check.py          the composition rules on rendered pages, and text printed on text (Playwright)
│   ├── pdf_pages.py             splits a delivered PDF into page images and text
│   ├── system_check.py          every rendered size, weight, spacing, duration, easing curve and color against the tokens; one version; one kind per custom property
│   ├── claims_check.py          every figure and status in example copy and mockups against what is published
│   ├── rules_check.py           every ban and limit the book prints has an owner and a reason; proposals are shown as proposals; every place the brand uses has a page
│   ├── text_contrast.py         every rendered text against the ground it sits on, embedded pages included; never-text pairs
│   ├── hover_contrast.py        every frame of every hover and focus change keeps its label at the contrast floor; a PNG strip per failure
│   ├── chart_check.py           every chart draws data and nothing that only looks like data; legends match the marks; recorded palette exceptions
│   ├── icon_check.py            the icon folder is one family: canvas, stroke, angles, radii, joints
│   ├── deck_compare.py          an exported .pptx against the approved slides: text, fonts, render, sizes in points
│   ├── audit_pdf.py             the audit as one PDF: every finding beside its page, every place it names outlined
│   ├── motion_curve.py          motion from the brand's character: options shown moving, curves drawn with frames, tokens checked
│   ├── motion_read.py           reads how a page moves, also while it is scrolled, or a recording; what still moves for a reader who asked for less motion
│   ├── category_scan.py         photographs and measures the first screens of the brand's field; what most share, what the brand is near
│   ├── look_check.py            the looks a tool brings and nobody decided: spaced capitals, monospace labels, one card for everything
│   ├── film_check.py            a reference film cut into its shots; a finished film: size, captions, loudness, flashes, safe area
│   ├── template_check.py        size, reading floor, edge, logo, colors and longest text of every template; all of them on one picture
│   ├── book_text.py             every sentence on a sheet to read aloud, habits of generated text named; what differs between the
│   │                            published book and its source, figures and strictness first
│   ├── tokens_export.py         the brand's values for the book's own pages (--book), and for a site or an app: CSS, Tailwind, shadcn/ui, Design Tokens
│   ├── design_md.py             the book's decisions as one DESIGN.md for the agents that build the site or the app
│   ├── single_file.py           the book as one HTML file, opened alone with the network off and compared with the original
│   ├── brand_skill.py           builds the brand's own skill from brand.json and the book, and checks it
│   ├── share_package.py         zips the HTML book with every file it uses, then opens it to prove nothing is missing
│   ├── direction_board.py       options boards: visual language on the same surfaces, typefaces on the same words, icons from open sets, illustration, photography
│   ├── image_gen.py             generates images with OpenAI or Gemini, or writes the prompts
│   └── place_logo.py            places the real logo file on a mockup scene, in perspective
├── assets/
│   ├── template/                page.html and page.css with the data attributes the checks read; film/: the four cards of a film
│   ├── brand-skill/             the template and the two small scripts a brand's own skill starts with
│   └── brand.schema.json        the shape of brand.json, the single source of every value
└── tests/                       a generic fixture and test per script fix (repository only, not in the release zip)
```

## Get started

You need your logo files (SVG if you have them) and, if you have one, your website link.
To audit, you need the guideline the agency sent you (PDF or link) and their logo files.

### Option 1: Claude app, no terminal
1. Download `brandbook.zip` from [Releases](https://github.com/slnsenturk-cpu/brandbook/releases).
2. In Claude, open Plugins in the left sidebar, choose Add > Upload plugin and pick the zip.
3. Start a new chat and attach your logo files. Then see What to write below.

**For a Claude Team or Enterprise organization:** an owner can add it for everyone
in Organization settings > Library > Plugins > Add plugins > Upload a file.

### Option 2: Claude Code
1. Install [Claude Code](https://docs.claude.com/en/docs/claude-code/overview).
2. Open Claude Code and paste:
   "Install the brandbook skill from https://github.com/slnsenturk-cpu/brandbook and everything it needs."
3. Put your logo files in a folder and open Claude Code in that folder. Then see What to write below.

**Or with the [skills](https://skills.sh) CLI,** for Claude Code, Cursor and the other coding agents the skills CLI supports:

    npx skills add slnsenturk-cpu/brandbook -g

`-g` installs the skill for your user, so it works in every folder you open; without it the
skill is installed only into the folder you run the command in. The CLI copies the skill's
files only. At the start of a job the agent runs `scripts/setup_check.py` and asks
before it installs the Python packages, Chromium and poppler the checks need.

### What to write

One sentence is enough. Claude asks for everything else it needs in one message.

Build, in the Claude app: start a new chat, attach your logo files and write
"Build a brand guideline from these logos."

Build, in Claude Code: make an empty folder, put your logo files in it, open Claude Code
in that folder and write "Build a brand guideline from the logo files in this folder."

Audit: attach the guideline PDF, and the agency's logo files if you have them, and write
"Audit this brand guideline and list what it gets wrong, leaves out or contradicts."

### What happens next

Build: Claude looks at the companies you are compared with, then shows two or three directions for each area that is still open, first the visual
language and the typeface, then icons, illustration and photography, and says what each one costs.
You pick, and the book is built chapter by chapter. How the brand moves is picked the same way, from options that play side by side. Claude stops for your review after every round.

Audit: you get a scored report, a page-by-page list of findings, a revision list for the
agency, and one PDF that shows each finding beside its page. With the PDF alone and no logo
files, the audit reads the book and says what it could not check.

**Optional: generated images.** To have example images generated, add an OpenAI or
Gemini API key. Claude always asks before spending credits.

<details>
<summary>Manual install (for developers)</summary>

    git clone https://github.com/slnsenturk-cpu/brandbook ~/.claude/skills/brandbook
    pip install -r ~/.claude/skills/brandbook/requirements.txt && python -m playwright install chromium
    brew install poppler
    python ~/.claude/skills/brandbook/scripts/setup_check.py   # lists anything still missing
    export OPENAI_API_KEY=...   # or GEMINI_API_KEY, optional
</details>

## Run the checks yourself

```bash
python scripts/contrast.py "#0B0C0C" "#1F6FEB"
python scripts/contrast.py --matrix-from brand.json
python scripts/logo_inspect.py logo/source --heights 24 32 40 48
python scripts/logo_sizes.py mark.svg@#FFFFFF mark-white.svg@#101418 --out check/logo-sizes.png
python scripts/checksums.py create logo/source
python scripts/checksums.py verify logo/source
python scripts/banned_words.py --brand brand.json --dash guidelines.html
python scripts/layout_check.py guidelines.html --widths 1280 1440 1920 --pages "[data-page]"
python scripts/pdf_pages.py guideline.pdf --out audit/pages
python scripts/system_check.py guidelines.html --tokens tokens.css --brand brand.json
python scripts/claims_check.py guidelines.html --brand brand.json
python scripts/rules_check.py brand.json guidelines.html --why
python scripts/motion_curve.py propose --words calm precise --json options/motion.json
python scripts/motion_curve.py board options/motion.json --out options/motion.html
python scripts/motion_curve.py check --brand brand.json
python scripts/motion_read.py page https://example.com --brand brand.json
python scripts/motion_read.py page guidelines.html --reduced
python scripts/motion_read.py video recording.mp4 --brand brand.json
python scripts/template_check.py templates/ --brand brand.json --sheet check/templates.png
python scripts/book_text.py sheet guidelines.html --out check/text.md
python scripts/book_text.py compare published.html guidelines.html --md check/published.md
python scripts/tokens_export.py brand.json --out site-tokens/
python scripts/design_md.py brand.json --out DESIGN.md
python scripts/single_file.py guidelines.html --out example-guidelines.html --smaller
python scripts/brand_skill.py build brand.json --out example-brand --book guidelines.html --tokens tokens.css
python scripts/brand_skill.py check example-brand --brand brand.json
python scripts/chart_check.py guidelines.html --brand brand.json
python scripts/text_contrast.py guidelines.html --brand brand.json --md check/contrast.md
python scripts/hover_contrast.py guidelines.html --brand brand.json --strips check/hover --md check/hover.md
python scripts/icon_check.py icons/ --canvas 24 --stroke 2 --angles 0 45 90
python scripts/deck_compare.py deck.pptx --canvas canvas/ --texts texts.json --min-pt 12 --label-pt 10 --label-font "<label face>"
python scripts/audit_pdf.py audit/ --out audit.pdf
python scripts/share_package.py guidelines.html --out guidelines-share.zip
python scripts/tokens_export.py brand.json --book tokens.css
python scripts/look_check.py guidelines.html --brand brand.json
python scripts/category_scan.py read names.json --out options/category
python scripts/category_scan.py compare options/category/category.json --brand brand.json
python scripts/film_check.py beats reference.mp4 --out film/reference
python scripts/film_check.py check film.mp4 --brand brand.json --captions film.vtt
python scripts/direction_board.py icons --out options/icons --sets lucide phosphor:bold tabler:1.5
python scripts/direction_board.py render options/directions.json --out options/board.html --png options/board.png
python scripts/image_gen.py plan imagery/jobs.json
python scripts/image_gen.py run imagery/jobs.json --out imagery/generated --yes
python scripts/place_logo.py scene.png logo/source/lockup.svg --corners "x1,y1 x2,y2 x3,y3 x4,y4" --out mockup.png
```

## What changed in v1.8

What happens around the book: how small the logo really gets, where the brand really appears, who reads the book before it goes out, and what the team does with it afterwards. Six additions. Existing books are not affected until they use them.

- **The logo at its real sizes.** `logo_sizes.py` (new) draws every form at 16, 24, 32 and 48 px, enlarges it without smoothing and names the height from which lines and spaces stay apart. Until now the guide said to try smaller sizes and look; now there is a picture to choose from, and it goes into the book beside the number. It also shows what a round profile picture cuts off a square file and how large the mark may be there, and gives the thinnest line and narrowest gap for print and stitching.
- **DESIGN.md.** `design_md.py` (new) writes the book's decisions as one file that coding and design agents read before they build a screen, in the open [DESIGN.md format](https://github.com/google-labs-code/design.md): values for light and dark, the logo's files and sizes, names, and every decided rule for web and app with its reason. What is not decided stands in it as not decided. Proposals, names of people and open items stay out, and a file somebody else wrote is never overwritten.
- **Where the brand appears.** The intake round now has a list to tick, from the invoice to the vehicle. Chapter 13 starts with it, covers what is used and names what is not. `rules_check.py` fails a place that is used and has no page (`application.surfaces`, standard 22).
- **Names of products and sub-brands.** How each is written, whether it has a logo, how the two stand together, what replaces an old name (`names`, standard 21). `banned_words.py` finds the wrong spellings, capitals included.
- **Fresh eyes.** Before the audit, somebody who did not make the book reads it and does three small jobs with it. `references/audit/fresh-eyes.md` holds who that can be, what they get and the text for them: one word first, then at most eight findings.
- **After the book.** What changes first and what when it wears out, who looks after the book, and the day it is laid beside the last ten pieces that went out (`upkeep`, standard 23).

Ideas, with thanks: testing a mark at true pixel size, sub-brands, and a plan for the time after the launch are also part of [logo-design-skill](https://github.com/kaankiziltug/logo-design-skill); the long list of places a brand appears comes up in [ui-ux-pro-max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill); a reviewer without the history who answers with one word first is how [Hallmark](https://github.com/Nutlope/hallmark) closes a build; [awesome-design-md](https://github.com/VoltAgent/awesome-design-md) and [Impeccable](https://github.com/pbakaus/impeccable) showed how widely DESIGN.md is read. The words, values and code here are this repository's own; nothing is copied from them.

## What changed in v1.7

The motion check never scrolled. A page where things travel and turn while one scrolls passed as still, also for a reader who had asked for less motion. One fault fixed and two decisions added, all three about scrolling.

- **`motion_read.py page` scrolls through the page.** It names what scrolling moves (whatever moves it: a script or the browser's own scroll timeline), what a script moves when it is reached or all the time, a site that takes the wheel, and a page that draws its own scrolling and cannot be read. With `--reduced` any of it that still moves fails. Pinned and sticky parts, a header that changes once, and changes of color and opacity are not findings. **Expect new findings on a page that passed before.** A part that must move to say what it says carries `data-scroll-ok="why"`. Reading takes about a second for each screen of the page, at most 40 places on a long one (`--screens`).
- **Two questions for the brand owner.** Does the browser scroll the page or does the site? Does scrolling move anything, where and to tell what? The answers go into `motion.scroll`, chapter 08 prints them, and `motion_read.py page <address> --brand brand.json` says where a site differs from them. The proposal is that the browser scrolls and scrolling moves nothing. Books without `motion.scroll` are not affected.
- **The space under the header.** The header standard now also states how much room is left under the bar, so that a title is not hidden when a link jumps to it (`logo.header.scrolled.anchorPx`, `scroll-padding-top`). The same script jumps to every linked title and names the ones the bar covers.

Ideas, with thanks: respecting the reader's setting, `sticky` instead of a script that holds the page, and leaving touch, keyboard and nested scrolling to the browser are also advice in the documentation of [Lenis](https://github.com/darkroomengineering/lenis), a library that smooths scrolling. The words, values and code here are this repository's own; nothing is copied from it.

## What changed in v1.6

A book made with this skill could look like the skill. Four additions, each from one question: is this the brand's, or did it come with the tool?

- **The page template has no look of its own.** Until now every book started with spaced capitals over the title, a monospace face for labels and an almost-black, whatever the brand was. The template now holds structure only. `tokens_export.py --book tokens.css` gives it the brand's colors, faces, lines and motion from `brand.json`; what the record does not hold stays plain black on white and is named. **A book already built keeps its look:** the change is in the template, not in your pages. To take it over, write `tokens.css` anew and replace `page.css`.
- **`look_check.py` (new)** lists the looks a tool brings and nobody decided, thirteen of them, on the book, a board, a template or a page on the web. Each is taken out or recorded in `looks` with the reason it is this brand's own. It asks and does not grade, and in an audit its findings are preferences.
- **Would another company get the same answer?** Every visual language and typeface on the options board now says why it would be wrong for a competitor (`own`), beside what anybody would have proposed (`expected`), and the script names an option that does not.
- **The field is looked at first.** `category_scan.py` (new) opens the first screen of six to ten companies the brand is compared with, records ground, main color, faces, corners and picture share with address and date, says what most of them share and what the brand comes close to. The options board shows it above the options. A site that does not answer is listed as not read, never guessed.
- **Film.** `references/build/film.md` (new): formats with safe areas and who asks for them, the title, name, caption and end cards as templates (`assets/template/film/`), captions, people, voices, music. `film_check.py` (new) cuts a reference into its shots to talk about it in numbers, and measures a finished film: size, length, captions, loudness, flashes, first picture, and a sheet of frames with the safe area drawn in. It needs ffmpeg, which `setup_check.py` names and never insists on.
- **Text that sounds generated.** `book_text.py sheet` names its habits (a contrast nobody asked for, an opening that only announces, a verdict that repeats the paragraph, sentences that begin alike, always three examples) in English and Turkish. They are places to look: on a real book of 193 pages most of the contrasts it found were right. `book_text.py compare` now also says when an edit made a rule stricter or looser.
- **Smaller:** `template_check.py` reads a safe area with four different sides (`data-safe`) and a card that carries no logo on purpose (`data-no-logo`). Labels in the guides are words now ("Generated example", not capitals with a dot). `brand.schema.json` documents `looks`, `category`, `film`, `shape.line` and font files.

Ideas, with thanks: naming the default looks and asking whether a similar brief would give the same answer come from Anthropic's [frontend-design](https://github.com/anthropics/skills) skill; reading a reference edit as a beat sheet, looking at contact sheets and keeping the project beside the film from Corey Haines' [video](https://github.com/coreyhaines31/marketingskills) skill; reading sources in full before concluding from ByteDance's [deep-research](https://github.com/bytedance/deer-flow) skill; protecting figures, quotes and strength while editing, and several habits of generated text, from [humanizer](https://github.com/blader/humanizer). The words, values and code here are this repository's own; nothing is copied from them.

## What changed in v1.5.1

**`claims_check.py` runs on Python before 3.12 again.** In v1.5 one line of it used an f-string form that older versions refuse, so the script stopped with a SyntaxError, also on the Python 3.9 that comes with the macOS developer tools. What it checks is unchanged.

## What changed in v1.5

Four faults fixed and twelve things added. They come from using the skill on a real book in a language other than English, and from reading four open-source motion and interface libraries. Nothing of any brand is in this repository.

**Fixed**

- **`claims_check.py` missed most claims.** It looked for the words of one trade in one language, and it never saw a percentage followed by a space ("99.99% uptime"). With nothing marked `data-copy` it printed "every statement is published". Now every percentage, multiple, amount with a scale word, `500+`, year, certification and counted thing in example copy is a claim, in any language; `2,487` and `2.487` are the same number; numbers it cannot judge are listed instead of passed; and a book with nothing marked exits 2. `--json` now holds `found`, `read` and `unjudged`. **Expect new findings on a book that passed before.** The brand's own words go in `voice.claimNouns` and `voice.statusWords`.
- **`layout_check.py` did not see text printed on text.** It now compares every line on a page with every other one, and leaves out what a reader does not see as a fault: text a solid element covers, faded text, a shadow copy, wrong-use tiles, `data-overlap-ok`.
- **`system_check.py` read durations and not curves.** It now reads the easing of every transition and animation, and finds the browser's own `ease` where nobody chose a curve. It also reads `motion.tokens` written as a map, as the schema has always described it.
- **Less motion switched everything off.** For readers who ask for less motion, the page template and the standard removed every change. Now what travels, grows, turns or blurs is gone, and color and opacity still change, so a reader sees that something appeared. `hover_contrast.py --reduced` lists only what still moves.

**Added: for the brand's decisions**

- **Every rule carries its reason.** `rules[]` gains `why`, and two sources beside `decided`, `measured` and `source`: `standard` (a published standard, guideline or law) and `principle` (an established principle or study). The reason is printed directly under the rule. `rules_check.py --why` fails a rule without one, and a reason that is recorded but not printed. The same test applies to this skill: its own unsourced numbers are named as proposals.
- **Motion from the brand's character.** `motion_curve.py` turns the brand's adjectives into two or three characters, plays them side by side on a board, draws each curve with its frames so a PDF can show it, and checks the tokens against the pick. Guide: `references/build/motion.md`. Existing books without `motion.character` are not affected.
- **How much moves.** The motion guide now starts one step earlier: how often a person sees a movement decides how much of it there is, and each one has to say what it tells. It also covers where a movement starts, one movement at a time, and what moves on its own (WCAG 2.2, 2.2.2).
- **Visual language and typography on the options board.** The two decisions every other one depends on had no board. Each visual idea is shown at work on the same surfaces, with what it stands for and what it costs; each typeface on the brand's own words, with its license, and with the letters of the brand's language it lacks. Both boards can be written in the person's language (`labels`).
- **When to use what.** Every part people choose between says what it is for, what it is not for and what to take instead (`parts` in `brand.json`, standard 16).
- **Templates, other companies' logos, permissions.** Chapter 13 grows from single examples to the occasions an organization announces, with templates people fill in, the rules for logos of customers and partners, the page partners get, and who has to be asked before a piece goes out (standards 17 and 18). `template_check.py` checks each template with its longest real text, at the size a phone shows it, and draws all of them on one picture.
- **A language standard.** The book is written in its own language and not translated into it, in whole sentences that say who does what, with the terms its team uses, and read aloud by somebody who speaks it (standard 11). `book_text.py sheet` prepares the reading.

**Added: for the work after the book**

- **One file that opens anywhere.** `single_file.py` puts every picture, font and embedded page inside, opens the file alone with the network off and compares it with the original page by page. `--smaller` made a 193-page book 20 MB instead of 65.
- **Published against source.** `book_text.py compare` finds what somebody changed in the published book since the last build, before the next edition writes over it.
- **Values for the site.** `tokens_export.py` writes the brand's roles for light and dark as CSS, a Tailwind CSS 4 theme, shadcn/ui names and the Design Tokens Format, and stops at a role with no dark value or a text under its contrast.
- **Measured motion.** `motion_read.py` lists how a site moves today, measures the duration, overshoot and curve of a movement in a recording, and finds what still moves for a reader who asked for less.
- **The brand's own skill.** `brand_skill.py build` writes a skill from `brand.json` and the approved book: rules by surface (`rules[].surfaces`), values, templates, a rule finder and a check for finished pieces. Proposals and working notes stay out. `check` fails an unwritten slot, a missing rule, a named file that is not there and a font without a recorded license. Guide: `references/build/brand-skill.md`.

Ideas, with thanks: reading a feeling word as speed and overshoot, letting frequency decide how much moves, and measuring a reference from its frames come from the [Animate UI](https://github.com/imskyleen/animate-ui) skill, which takes part of them from [Emil Kowalski's](https://github.com/emilkowalski/skill). Saying when not to use a part, and a dark value for every light one, come from [affectUI](https://github.com/flohoeller/affectui). Keeping content visible with less motion is also a rule of [Magic UI](https://github.com/magicuidesign/magicui). The curve maths is checked against [bezier-easing](https://github.com/gre/bezier-easing). The words, values and code here are this repository's own; nothing is copied from them.

## What changed in v1.4.5

One new check: a hover can pass at both ends while its label fades or breaks up in the frames between.

- **`hover_contrast.py` (new) measures every frame of a hover.** It hovers every link, button, switch and `[tabindex]` element, pauses what that starts, and steps it from 0% to 100%, one step per display frame at 60 Hz (`--steps N` forces a fixed number; a change over 2 seconds is capped at 121 steps and says so). At each step it measures every character of the label from pixels: its contrast on the ground under it, and the share of the letter that can no longer be told from that ground. An element fails when any step puts a character under the floor in `brand.json` `color.contrast` or loses more than 25% of it (`--lost`). Each failure comes with a PNG strip of up to 9 steps, the worst one always among them. Focus from the keyboard is checked the same way; `--reduced` is a separate pass for reduced motion.
- **What it cannot step, it lists:** a change that lands at once or is drawn by a script, a label filled with a background, and a word that is there at one end only.
- **The rule is in the standards:** every frame of a hover keeps the label at its contrast floor, not only the two end states. The Build check loop runs the script; the Audit runs it when the delivery includes HTML source, and the rubric counts a failure under accessibility.

## What changed in v1.4.4

The audit outputs are written for the person who will use the book, and one more output hands the fixes to an agent.

- **Plain language.** In the scores table every area name carries a one-line meaning ("Delivered files: the logo, font, color and template files handed over with the book"). Each Why cell starts with what the score means for someone applying the book, then the finding numbers; the verdict and the finding headlines say what goes wrong for the person using the book. Evidence stays exact. `references/audit/outputs.md` has the rule and a before and after example; `audit_pdf.py` prints a note for an area without its meaning, a Why cell that opens with finding numbers, and rubric shorthand.
- **Fix prompt (`fix-prompt.md`).** One combined prompt for an agent that edits the book, written only when the HTML source or a `brand.json` was delivered: corrections grouped by page, findings that need a decision as questions (never as instructions), and what a prompt cannot fix (files to be delivered, print values) at the end. It is the last section of the visual PDF. For a PDF-only book the report says in one line that the revision request is the handoff.
- **Revision request as a template** when the intake names no client relationship (decision "none", or a demonstration): no greeting to the agency by name, no signature.
- **Every place outlined.** A finding card outlines every place the finding names: several boxes separated by `;`, and a box on another page of the finding (`14: x,y,w,h`) adds that page to the card. The dimming leaves every box clear.
- **A card stays on one PDF page.** The page image is capped at 150 mm high and a finding's pages sit side by side, so header, image, evidence and fix print together, also with tall portrait pages. A cell that starts like Markdown (`#9A9A9A on #FAFAFA`) stays text, and a list written right under a line of text is still a list, with its numbering kept.

Also in this release, from [PR #1](https://github.com/slnsenturk-cpu/brandbook/pull/1) by akgoze unless marked:

- **`scripts/setup_check.py`** lists what the other scripts need and is not installed (Python packages, Playwright's Chromium, poppler), with the scripts each item blocks and the commands that install it. A test keeps its lists in line with what each script imports.
- **`requirements.txt`** names the Python packages the scripts need.
- **"Check the setup first"** in SKILL.md: the agent runs `setup_check.py` at the start of a job and installs nothing without asking.
- **Install with the skills CLI:** `npx skills add slnsenturk-cpu/brandbook -g`.
- **README** (not from the PR): "What to write" and "What happens next" in Get started: the one sentence to start a build or an audit, and what comes back.

## What changed in v1.4.3

Three additions. Each would have caught a defect that was found by hand in a real book.

- **Embedded pages are read.** A book embeds other pages (iframes with a local `src`: live specimens, tiles). `system_check.py` and `text_contrast.py` now read each embedded page once, at its own size (the iframe's layout size), and label what they find there "<embedding pages> > <file>". Iframes inside a wrong-use example or `data-off-system` stay skipped. One level deep: an iframe inside an embedded page is not followed. The shared code is `scripts/embedded.py`.
- **`text_contrast.py` (new) measures rendered text.** Every text in the book and in its embedded pages is measured against its effective ground: the text color composed with the opacity of the element and every ancestor, over the layers under it down to the nearest opaque background. It fails under the floor in `brand.json` `color.contrast.text` and `color.contrast.largeText` (default 4.5:1 and 3:1; large is 24 px, or 18.66 px at weight 700), and when a pair in `color.never` (`{fg, bg, why}`) appears as text on that ground. Over an image, a gradient, a video or canvas, a background-clipped text or a blend mode it does not guess: the text is listed as "ground not measured". It is its own script and not part of `system_check.py`: system_check asks whether each value belongs to the token set, this asks whether two rendered values together can be read, with its own floor, its own grouping and its own "not measured" outcome, and it can be run alone after a color change.
- **`rules_check.py` compares the record with the book.** (a) A recorded rule with a `page` whose text appears there only as the start of a longer sentence is reported as "the page says more than the record", with both sentences. (b) A token `brand.json` records with a value (a top-level `tokens` map, or any object whose `name` or `token` is a custom property name and holds `value`, `hex` or `px`) that a stylesheet of the book declares at the root with another value is reported with both values and both places. Nothing else is mapped: a palette `token` that is not a custom property name, a bare number without a unit, and declarations on other selectors or inside `@media` (scoped overrides such as a light mode) are skipped. `--tokens` adds tokens.css to the stylesheets read.
- **Schema:** `brand.schema.json` documents `color.contrast`, `color.never`, the top-level `tokens` map and a rule's `page`.

## What changed in v1.4.2

Two fixes and two guards. Each guard catches a defect found in a real book.

- **`system_check.py` reads component measures.** A spacing value off the scale that equals a named component token is no longer a failure: it is listed on its own line, "N values match a component token", with the token names and pages. A component token is a custom property in `tokens.css` outside `--space-*` whose value is one px length, or a name in `brand.json` `spacing.componentTokens` (a token name, or `{name, value}`). A value that matches neither still fails. This fits a book whose rule is "layout takes the steps, components keep their own measures as named tokens". The match is by value, so any spacing that equals a component measure passes, wherever it is used.
- **`chart_check.py` reads recorded palette exceptions.** `color.chart.<ground>.exceptions` (or `colour.chart`) lists colors allowed on that ground outside the slots, each with a name and a hex. A mark in an exception color passes the palette rule. When it carries the same `data-mark` as its series' own marks, it is part of that series: not a second series for the fill rule, not a second color for the entity rule. Each exception used is printed as a note with its chart and page.
- **Guard: one version.** `system_check.py` reads version strings (`v1.2`, `Version 1.2`) from the first page, footers, headers and separator pages, and fails when the book states more than one, listing the pages of the minority. `--version-in <selector>` sets where it reads besides the cover. It sits in `system_check.py` because that script already reads every page of the book for the values the book must keep the same everywhere; the version is one more such value. `claims_check.py` compares statements with what the organization publishes, a different source.
- **Guard: one name, one kind.** `system_check.py` fails when a custom property is declared with values of different kinds (a length in `tokens.css`, a color elsewhere) in `tokens.css`, the stylesheets the book links or its `<style>` blocks. It lists the name, and each file, line and value. Where both declarations apply, the later one wins: an element sized with a length token that a color declaration overrides is drawn at 0 px.
- **Schema:** `brand.schema.json` documents `spacing.steps`, `spacing.componentTokens` and `color.chart.<ground>.exceptions`.

## What changed in v1.4.1

A check that reads nothing now says so, instead of reporting a pass.

- **`layout_check.py`** takes `--pages <selector>` (like `system_check.py`) for a book whose pages are not marked `data-page`. When the selector finds no page it names the selector and exits 2; it prints how many leads, zones, callouts and stages it read, and which rules went unchecked. The overflow rule measures what is visible: an element cropped by an ancestor inside the page (overflow hidden or clip) is not reported. SVG elements are named by their class. It waits for the page's load event, not network idle, so a book with live embeds no longer times out.
- **`chart_check.py`** exits 2 with the reason when it reads no chart: how many `<svg>` elements the file holds without `data-chart`, or that there is no inline svg at all.
- **Wrong-use examples are not checked as if they were rules:** `chart_check.py` and `system_check.py` skip what sits inside a wrong-use tile (`.tile.wrong`, `[data-wrong]`), as they skip `data-off-system`, and say how much they skipped. `chart_check.py` reads `colour.chart` as well as `color.chart`, and prints NOT CHECKED for the palette when brand.json has no slots for a chart's ground. `layout_check.py` rule 6 measures no blank band around a stage that draws its own frame (a border or an outline).
- **`checksums.py verify`** compares paths in one form on both sides, so a list written as `./logo.svg` (sha256sum, shasum) or with backslashes matches its files; recorded entries under `_superseded/` are skipped and counted, as on disk; an empty list is an error, not a pass.
- **`contrast.py --matrix-from`** reads `colour.palette` as well as `color.palette`.
- **`system_check.py`** prints NOT CHECKED for every kind it has no values for (font sizes, weights, spacing, durations, colors), with what `brand.json` or `tokens.css` lacks.
- **`audit_pdf.py`**: the highlight's dimming stays on the page image; the card's text is no longer washed out.
- **Audit process:** a check that read nothing is reported as not run, with what the markup or `brand.json` lacks (`references/audit/process.md`, step 5).
- **Tests:** `python -m unittest discover tests` runs a generic fixture for each fix (the page tests need Playwright). They live in the repository and are not part of the release zip.

## What changed in v1.4

The skill's own defaults used to be printed as rules. Now a restriction is a rule only when it has an owner.

- **Rules have a source.** Every ban and limit is recorded in `brand.json` under `rules` as decided, measured, from a source, or proposed. Proposals are shown as options; only the rest are printed as rules or wrong-use tiles. No form is banned by default (a donut or a pie included): the person picks from drawn candidates.
- **Charts are checked for what a reader would misread:** a gradient that looks like segments, a highlight that looks like another series, a legend that cannot be matched, colors too close to tell apart.
- **Icons are checked as a family:** one canvas, stroke, angle set, radius set and joint rule, read from the files.
- **Slide type is set in points** at the slide's real size, with a reading floor and recorded exceptions.
- **An exported deck is compared** with the approved slides: text, fonts, render differences, and text under the floor.

## What it does not do

It does not design a logo, ask an image model to draw one, judge a brand strategy, invent claims, or print general design advice as a brand's rule. When something cannot be verified, it says so.

## License

MIT
