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
├── CHANGELOG.md                what changed in earlier versions
├── references/
│   ├── standards.md             the shared standard: logo sizes, header, composition rules,
│   │                            wrong use, tables, contrast, motion, claims, imagery, language,
│   │                            where a rule comes from, charts, icons, slides and exported decks,
│   │                            when to use what, templates, other companies' logos and permissions,
│   │                            film, looks nobody decided, names of products, where the brand appears, after the book,
│   │                            illustrations, references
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
│   ├── logo_sizes.py            the logo at its true small sizes, enlarged pixel by pixel; the smallest that holds; what a round frame cuts off; whether it is seen on its ground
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
│   ├── illustration_check.py    the illustration style in numbers, read from the picked sample; every drawing held against it
│   ├── reference_check.py       what was taken from a reference and what was left; its picture and words are not in the book; both side by side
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
│   ├── place_logo.py            places the real logo file on a mockup scene, in perspective
│   └── mockup_3d.py             a box, a mug, a stack of cards modeled in Blender, with the real logo file on them (optional)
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

**Optional: 3D mockups.** A box, a mug or a card with your logo on it is drawn in
[Blender](https://www.blender.org/download/), which is free. Claude asks before installing it.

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
python scripts/illustration_check.py options/illustration-b.svg --measure
python scripts/illustration_check.py illustrations/ --brand brand.json --sheet check/illustrations.png
python scripts/reference_check.py brand.json guidelines.html --sheet check/references.png --final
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
python scripts/mockup_3d.py --box mark-white.svg@#14532D --mug mark.svg@#FFFFFF --cards lockup.svg@#FFFFFF --quick --out things.png
```

## What changed in v1.9

Four additions about pictures and drawings, and two checks that passed what they should not. Existing books are not affected until they use them.

**Fixed**

- **`layout_check.py` measured pages before their pictures were there.** A picture marked `loading="lazy"` loads when a reader scrolls to it and pushes what is under it; the check never scrolled and passed a page on which two texts lie on each other. Now every picture is loaded first, and one that does not load is named. **Expect new findings on a book that passed before.**
- **It read a scaled page as if it were full size.** In a book that shows its pages smaller than they were designed, every heading in two lines was reported as text printed on text. On a real book of 193 pages that made 170 false findings; now there are none, and two texts that do lie on each other are still found.
- **`logo_sizes.py` passed a logo nobody can see.** It measured whether the lines stay apart and never looked at the ground: a white logo on white held at every size. Now a file of which nothing reaches 3:1 against its ground fails, and a part that gets lost is named. It also no longer uses a setting that Pillow is about to drop. **Expect a new finding where a form was given with the wrong ground, or with none.**

**Added**

- **An illustration style in numbers.** `illustration_check.py` (new) reads the line weights, colors, corners and effects from the sample the person picked and writes them down as the record. Every later drawing is held against it, and a sheet shows all of them beside each other (`illustration`, standard 24).
- **Mockups from real 3D objects.** `mockup_3d.py` (new) models a box, a mug or a stack of cards, lays the logo file on it and computes perspective, curve, light and shadow. No image model and no credits. It measures how large each logo came out and fails when one is covered. It needs Blender, which is free and large: optional, and the person is asked first.
- **References stay references.** What is taken from an example as an idea and what is left where it is, written down when the picture is opened. `reference_check.py` (new) finds the reference's own picture and words in the book and lays the two side by side before delivery (`references`, standard 25).
- **What stays the same in every picture, and what changes.** Two lists in chapter 11 (`imagery.constants`, `imagery.varies`). `image_gen.py --brand` writes the prompts from them, so each job names only its scene.

Ideas, with thanks: measuring a drawn style, auditing a work against its references, and holding some things constant while others change are also how [Meng To's skills](https://github.com/MengTo/Skills) work; Blender driven by short scripts that check their own camera is how [blender-skills](https://github.com/EL4CTEO/blender-skills) goes about it. The words, values and code here are this repository's own; nothing is copied from them.

Earlier versions are in [CHANGELOG.md](CHANGELOG.md).

## What it does not do

It does not design a logo, ask an image model to draw one, judge a brand strategy, invent claims, or print general design advice as a brand's rule. When something cannot be verified, it says so.

## License

MIT
