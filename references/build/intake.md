# Intake: collect and measure before designing

Most guideline problems start here: a book is designed around assumptions about the logo that the files do not support (a gap that is tighter than it looks, a green that fails contrast on white, a mark that cannot survive at favicon size). Measure first.

## 1. Collect

Ask for all of these in one message, listing only what the person has not already given (see "Start with one intake question round" in SKILL.md), in this order of importance:

| Input | Why | If missing |
|---|---|---|
| Final logo files, vector (SVG preferred, AI or EPS accepted) for every form that exists: full lockup, mark alone, wordmark alone, one-color versions, light and dark ground versions | They are the source of truth for every logo rule | Stop. Raster-only logos cannot carry a guideline; ask for the vectors or for the designer's contact |
| Any brand strategy document (positioning, values, tone), or at least three adjectives the brand uses about itself | Chapter 01 and the Voice chapter quote it; the adjectives decide how the brand moves (`motion.md`) | Write those chapters as short, marked drafts and list them as open items |
| The live website URL | Claims, current colors and type in use, the header and hero that the In use chapter will specify | Skip the "changes to the site" list |
| Fonts in use, with license | The Typography chapter specifies them | Propose open-license faces (for example from Google Fonts) and record the choice as a decision |
| Existing colors, if any were defined | Kept unless they fail contrast | Derive the palette from the logo files |
| Product photography, renders, team portraits | The Image world chapter shows real examples | Write the rules, mark examples as "to be shot", produce a shot list |
| The language the book is written in, and who reads it aloud before delivery | The language standard (`../standards.md`, section 11) needs a native speaker | Write in the language of the request; say in the delivery message that nobody has read it aloud |
| What the organization announces in a normal year, and how often; whose logos it shows | The templates of chapter 13 start from the occasions, not from formats | Propose a list of occasions and mark it as a proposal |
| Where the brand really appears, marked on the list below | Chapter 13 shows these and no others (`../standards.md`, section 22) | Take what the site and the files show, mark each as "seen" or "not known", and list the open ones |
| What has a name of its own: products, services, programs, companies, and how each is written today | Names and sub-brands are decided once (`../standards.md`, section 21) | Collect every spelling from the live site and show them side by side |
| Six to ten names the brand's customers compare it with, and who the owner looks at | A direction can only be shown to differ from something (section 4) | Take the names from the strategy and the site, say which ones you added |
| Anything the person wants it to look like: pictures, sites, books, with what they like about each | A reference is used for its idea and never rebuilt (`../standards.md`, section 25) | Work without; do not guess what they might admire |
| Whether the brand makes films, for what and where they run | `film.md` | Leave film out and say so on the Contents page |
| Who decides what (brand owner, legal, product) | Claims and decisions need an owner | Ask once; record "owner unknown" next to anything that needs one |

**Where the brand appears.** Put this list into the same message, as boxes to tick: used, not used, planned. Ask for a rough number where the answer is yes; it decides what gets a template and what gets one sentence.

- **On screens:** website; app or customer portal; e-mails a product sends by itself; browser tab and app icon; social profiles and posts; ads; films.
- **Between people:** presentation; report; proposal; letter; invoice; contract; e-mail signature; business card.
- **At work and outside:** name badge; clothing; sign on the building; meeting rooms; screen in a room; stand at a fair; banner; vehicle.
- **On things:** packaging; label; gift; sticker; stamp.

Add what belongs to the brand's own trade: a menu, a ticket, a uniform, a receipt, a shop window. Record it in `brand.json` under `application.surfaces`.

## 2. Measure the logo

Run `python scripts/logo_inspect.py <logo-folder> --measure --json brand-logo.json` and read the result. It reports, for every SVG:

- viewBox, rendered bounding box and aspect ratio;
- every fill and stroke color used, with how often it appears;
- whether the file contains raster images, text elements or transforms that suggest the logo was not outlined;
- the whole pixel widths that correspond to a list of whole pixel heights (so the book never states a decimal).

Then run `python scripts/checksums.py create <logo-folder>` to record a checksum of every source file. The build verifies these at the end of every round.

Look at the files yourself as well, rendered at several sizes on dark and light grounds. Write down, in `brand.json` under `logo.findings`:

- **Gap between mark and wordmark** in the lockups, expressed as a fraction of the wordmark's cap height. If it is visibly tight, show the person the measurement and options. Changing the gap is a change to the logo files and only the person (or the logo's designer) can approve it; if approved, keep the originals in a `_superseded/` folder.
- **Smallest size at which the letters and outline strokes still resolve.** Fine decorative detail (dot patterns, gradients) is not expected to resolve; the letters are. Draw every form at its true size on its own ground and look at the picture:

  ```bash
  python scripts/logo_sizes.py mark.svg@#FFFFFF mark-white.svg@#101418 avatar.svg --out options/logo-sizes.png
  ```

  The script names the height from which lines and spaces stay apart; the letters decide, not the finest decoration. This becomes the single minimum. It also says what a round profile picture cuts off a square file, and the thinnest line and narrowest gap for print and stitching.
- **Colors that fail on the ground they are meant for.** Measure each logo color against the ground it sits on with `scripts/contrast.py`. A logo color below 3:1 on its ground is a finding for the logo designer, not something the guideline can fix by redrawing.
- **Forms that exist and forms that are missing** (for example no small-size mark for favicons, no one-color version). Missing forms become open items, never improvised redraws.

## 3. Read the live site

If there is a live site, open it and record in `brand.json`:

- `voice.publishedClaims`: every factual claim, quoted word for word, with the page it is on and the date you read it.
- Colors and fonts actually in use (from the rendered page, not from guesses).
- The header and hero as they are today.
- How it moves: `python scripts/motion_read.py page <address>` lists the durations and curves in use, what moves on its own, what scrolling moves, whether the site takes the wheel, which titles end up under the header, and with `--reduced` what a reader who asked for less motion still sees moving. It goes on the motion board beside the options (`motion.md`).

If a draft content document disagrees with the live site, the live site's published claim is the usable one; record the disagreement under `conflicts` with both quotes and where each comes from.

## 4. Look at the field

Ask three people to design for the same kind of company and they come back with the same three ideas: the category has already had them. Nobody notices while looking at one brand. So look at the others first.

```bash
python scripts/category_scan.py read options/names.json --out options/category
python scripts/category_scan.py compare options/category/category.json --brand brand.json
```

- **The names come from the person.** Six to ten: the ones customers compare them with, then the ones everybody in the field knows. Add one or two from outside the field that solve the same problem, when there are any.
- `read` measures the first screen of each site: ground, main color, faces, corners, how much of it is picture, with the address and the date. `sheet.png` shows them side by side. A site that does not answer is listed as not read; look at it by hand or leave it out, and never fill in what it probably looks like.
- **Then look yourself** and write into `seen` what no script measures: what the pictures show, what the headlines promise, which shape comes back. One sentence each, with the names it is true for.
- `compare` says what most of them share and which of them the brand's own colors and faces come close to. A near color is no fault. The brand had it first, or it is in the logo; then something else has to tell the two apart, and the options board says what.
- Read the page itself and not a summary of it, and write down the day. A site changes, and next year somebody will ask.
- It is a picture of today, made to find room in. It is not a ranking, and the book never prints it: the photographs show other companies' work.

Record in `brand.json` under `category` where the file is and, once the direction is picked, what makes this brand different from that list, in one sentence.

## 5. Write `brand.json` before any page

`brand.json` is the single source of every value the book states. Start it now with what you measured and collected; every page reads from it, and every check reads from it. See `assets/brand.schema.json` for the structure. Record each decision with its date and who made it; record each open question under `openItems` with an owner.

## 6. Agree the scope

Show the person, in one short message: what you measured, what most of the field has in common, what is missing, which chapters you can build fully, which will be drafts, and the first decisions you need from them. Wait for their answer before building.
