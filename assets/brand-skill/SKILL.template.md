---
name: {{name}}
description: {{description}}
---

# {{brand}} brand

[WRITE: two sentences. What {{brand}} does, and what this package is for: new work that looks as if it came from the same hand as the approved work.]

## How to work

1. **Look first.** Open the approved example closest to the job before you read a rule. The look is easier to see than to describe.
2. **Start from what exists.** The table below names a file for each job. Take the approved layout and change its content; its sizes and spacing are already right.
3. **Read the rules of the job:** `references/rules/common.md` first, then the file named in the table. The whole book is in `references/chapters/`.{{parts}}
4. **Place, never draw.** The logo and the icons come from `assets/`. They are not redrawn, recolored or typed.
5. **Check.** Run `python3 scripts/check.py <file>`, fix what it names, then render the work and look at it. The script reads colors, fonts, words and motion values. It cannot see a layout.
6. **Do not invent.** A figure, a date, a quote or a photo you were not given stays in brackets, `[date]`, and you list every one of them when you hand the work over.
7. **When someone asks why,** quote the reason under the rule. If a rule has no reason, say that none is recorded.

## Where to start

{{jobs}}

`python3 scripts/rules.py --find "logo"` finds a rule by word; `python3 scripts/rules.py <surface>` lists the rules of one surface.

## How {{brand}} looks

[WRITE: five to eight short paragraphs, each opening with its point in bold. The one visual idea and what it means; what every piece has in common; how a headline is set; the grounds; the light; the one thing that makes a piece look wrong at once. Write from the approved work, not from the rules.]

## What was tried and turned down

[WRITE: the directions the brand's owner rejected, one line each with the reason they gave. An agent that does not know them proposes them again. Leave out names and private remarks.]

## Values

{{values}}

## Where a rule comes from

Every rule names its basis: a decision of the brand, a measurement, a published standard, an established principle or a document. When a new case needs a value the book does not hold, look for it in that order, starting with the published standard, and call it a proposal until the brand's owner agrees.
