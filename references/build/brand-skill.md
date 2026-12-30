# The brand's own skill

People read the book. More and more of the work is made by agents, and an agent asked for "a post for the new customer" does not read the whole book first. It needs the same decisions in another form: which file to start from, which rules apply to a post, and why each one is there.

Offer this once the book is approved. Do not build it from a draft: every later change would have to be made twice.

## What goes in

| Part | Comes from | Written by |
|---|---|---|
| Rules per surface, each with its basis and reason | `rules` in `brand.json` | `brand_skill.py` |
| The book's text by chapter | `guidelines.html` | `brand_skill.py` |
| Values, a rule finder, a check for finished pieces | `brand.json`, `assets/brand-skill/` | `brand_skill.py` |
| The table of jobs: what people ask for, and the file to start from | `skill.templates` in `brand.json` | you, from the approved templates |
| How the brand looks | the approved work | you, by hand |
| What was tried and turned down | the decisions of the project | you, by hand |

The last two are what makes the difference. Rules tell an agent what is allowed; they do not tell it what the brand looks like, and an agent that does not know the rejected directions proposes them again in the first hour.

## Steps

1. **Give every rule its surfaces** (`rules[].surfaces`): social, deck, document, web, product, print, motion, photography, or the names the brand uses. A rule without surfaces counts as common and is read for every job, so keep that list short.
2. **Fill `skill` in `brand.json`:** the name, a description that names the jobs and the words people use for them, the templates (job, file, surface), and the assets to pack (logo folder, icons, fonts whose license allows it, two or three approved examples as pictures).
3. **Build:**
   ```bash
   python scripts/brand_skill.py build brand.json --out <brand>-brand --book guidelines.html --tokens tokens.css
   ```
4. **Write the slots.** Every `[WRITE: ...]` in `SKILL.md` is yours. Look at the approved work while you write "How the brand looks", and write in the language of the book. For labels in that language set `skill.labels` (`decided`, `measured`, `standard`, `principle`, `source`, `why`, `page`, `common`).
5. **Check:** `python scripts/brand_skill.py check <brand>-brand --brand brand.json`.
6. **Try it.** Give a fresh agent three real jobs with only this skill: one that has a template, one that has none, and one that asks for something the brand turned down. Look at the results next to the approved work. What it got wrong is missing from the skill, or is said too late in it.
7. **When the book changes,** change `brand.json` and build again. A `SKILL.md` that is already there is kept; the data around it is renewed.

## What stays out

- Proposals, open items, conflicts between sources, and who said what in the project. `build` leaves them out of `brand.json`; keep them out of what you write as well.
- A figure or a quote that is not published.
- Fonts whose license does not allow passing them on. Name where to get them instead.
- Photographs of people and logos of other companies without written permission. A skill is copied from hand to hand, further than a PDF.

Color stops of gradients and any other color an approved piece uses go under `color.tints`; `scripts/check.py` in the skill reports every color `brand.json` does not hold.
