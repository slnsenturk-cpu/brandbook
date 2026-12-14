# Audit outputs

Three files, each for a different reader, a fourth when an agent can edit the book (the fix prompt), and one PDF that carries them all for people who will not open Markdown. The PDF is the deliverable the person opens first.

## Write for someone who has never seen the rubric

The report is read by people who will apply the book, not by auditors. Every score, verdict and finding headline says what goes wrong for the person using the book, in everyday words, before any evidence. The evidence stays exact (page, value, file, measured ratio); the sentence in front of it is plain.

- **Area names** carry a one-line meaning under them in the scores table (see the template below). A reader does not know what "Applicability" or "Internal consistency" covers.
- **Each "Why" cell** starts with one sentence on what the score means for someone applying the book, then the finding numbers. Never rubric shorthand on its own: not "the rubric caps this at 2", not "anchor 3", not "Coverage: 09 absent". Say what the limit means: "There is no chapter on charts and slides, so the first person to make a deck will invent them; that alone holds this area at 2 of 4."
- **The verdict paragraph** says what happens if the book is used as it is, then the main strength.
- **Finding headlines** (the Finding column) say what goes wrong for the user of the book: "A designer who follows page 12 prints the logo in a different green from the files", not "Lockup fill mismatch".

Before and after, one row of the scores table:

```markdown
| Applicability | 10 | 2 | 5.0 | Rubric caps this at 2: 09 absent, 3 of 8 checks. F-07, F-11 |
```

```markdown
| **Applicability**<br>whether a designer can apply each rule without asking | 10 | 2 | 5.0 | Someone building the first deck or report will have to invent the cards, chart colors and slide layouts, because the book does not show them; a book with no chart and slide chapter cannot score above 2 here. F-07, F-11 |
```

## The visual PDF (`audit.pdf`), always

Every finding is shown, not only described: the reader sees the page the finding is about, with the problem outlined. Build it last:

```bash
python scripts/audit_pdf.py <audit-folder> --out audit.pdf
```

It lays out the report, then one card per finding (blockers first) with the page image, then the revision request, then the fix prompt when there is one. For the outline, add an eighth column `Region` to the findings table: the problem's box on the page image as `x,y,w,h` fractions of the page (for example `0.52,0.10,0.40,0.35`), read off the rendered page. **Outline every place the finding names, not only the first:** a finding about two values on one page has two boxes, separated by `;` (`0.10,0.20,0.30,0.08; 0.10,0.62,0.30,0.08`). A box on another page of the finding starts with that page (`14: 0.52,0.10,0.40,0.35`), and the card shows that page too. Fill it for every finding that points at something visible; leave it empty for findings about files or missing content. Open the PDF and look at three cards before handing it over: the box must sit on the problem. Write them in the client's language; write the revision list in the language the client uses with the agency.

## 1. Scored report (`audit-report.md`), for the client's decision maker

```markdown
# Brand guideline audit: [Brand], [Agency], [date]

## Assumptions
[Only if an input was missing: each missing input, the default used, what would change. Omit the section otherwise.]

## Verdict
[Accept / Accept after the listed revisions / Revise and resubmit / Rework], [total]/100.
[Two plain sentences: what goes wrong for someone who uses the book as it is, then its main strength.]

## Scores
| Area | Weight | Score (0 to 4) | Points | Why |
|---|---|---|---|---|
| **Coverage**<br>whether the book has a chapter for everything the brand will need | 10 | | | |
| **Logo integrity**<br>whether the logo shown in the book matches the logo files, with sizes and spacing you can measure | 20 | | | |
| **Color and accessibility**<br>whether the colors are fully specified and text in them can be read | 15 | | | |
| **Typography**<br>whether the fonts, sizes and weights are named and used as stated | 10 | | | |
| **Internal consistency**<br>whether the book's own pages follow the rules the book states | 15 | | | |
| **Applicability**<br>whether a designer can apply each rule without asking | 10 | | | |
| **Claims and voice**<br>whether the example copy and facts match what the organization says publicly | 5 | | | |
| **Delivered files**<br>the logo, font, color and template files handed over with the book | 10 | | | |
| **Page craft**<br>whether the book's own pages are laid out with care | 5 | | | |
| **Total** | 100 | | | |

Each Why cell: one plain sentence on what the score means for someone applying the book, then the finding numbers.

## Blockers
[Each blocker in one line, with page.]

## What the book does well
[Three to five specific strengths, with pages. Real ones; this is not padding.]

## What was checked and how
[The checks that ran, the tools, and anything that could not be checked and why. For a book delivered as PDF only, one line: "The book was delivered as PDF only, so no agent can edit it; the revision request is the handoff."]
```

## 2. Page-by-page findings (`audit-findings.md`), for whoever manages the revision

```markdown
# Findings by page

| # | Page | Area | Severity | Finding | Evidence | Suggested fix | Region |
|---|---|---|---|---|---|---|---|
| F-01 | 12 | Logo integrity | Blocker | A designer who copies the logo from page 12 prints it in a different green from the logo files | Book: #2E8B57; SVG fill: #2A7A4F (logo.json) | Match the book to the files, or deliver corrected files | 0.55,0.30,0.35,0.20 |

## Preferences (not scored)
[Each labeled as a preference.]
```

Every row has a page number and evidence a reader can check. Group by page, in page order. The Finding column says what goes wrong for the person using the book; the Evidence column carries the exact values.

## 3. Revision list for the agency (`revision-request.md`)

Collegial and precise: the agency did real work, and the list should make the revisions easy to deliver, not score points.

- Open with one sentence that acknowledges the work and states the purpose of the list.
- List blockers first, then majors. Leave minors to a short grouped paragraph at the end, or out entirely if the client prefers.
- Each item: page, what we see, what we need, written as a request ("Could you state the minimum logo size in whole pixels, tested on the wordmark?"), never as a judgment of the agency.
- No scores and no verdict in this file; those are the client's internal business.
- Close with what the client needs back (corrected PDF and which files) and by when, if the client gave a date.

When the intake gives no client relationship (the decision is "none", or the audit is a demonstration), the revision request is a **template**: no greeting to the agency by name, no signature, and placeholders left for whoever sends it (`Hi [name at the agency],`, `[your name]`). The body is the same.

Template:

```markdown
Subject: [Brand] brand guideline, revision requests

Hi [name],

Thank you for the guideline; [one specific, true sentence about what works]. Below are the revisions we need before we can roll it out, in order of priority.

**Needed before roll-out**

1. Page [n], [topic]: [what we see]. Could you [what we need]?

**Also needed**

2. ...

**Smaller points**

[grouped, one paragraph]

Could you send the revised PDF together with [files]? [Date, if given.]

Thanks,
[name]
```

## 4. Fix prompt (`fix-prompt.md`), for an agent that will edit the book

Write it only when an agent can edit the book: the HTML source or a `brand.json` was delivered. For a book delivered as PDF only, do not write it; say in one line under "What was checked and how" that the revision request is the handoff.

One combined prompt for the whole book, never one per finding. It is pasted into a coding agent that has the book's source open, so it names files and values, not scores.

- Open with two sentences: what the book is, where its source is, and that the agent changes only what is listed.
- **Corrections, by page:** plain instructions the agent can carry out without a decision, grouped by page in page order, each with the finding number and the exact value to set.
- **Questions, not instructions:** every finding that needs a decision by the brand owner or the agency (which of two values is right, whether a rule is wanted) is listed as a question, and the agent is told not to change those places.
- **What this prompt cannot fix:** named at the end: files to be delivered (logo files, fonts, color files), print values (CMYK, Pantone), anything outside the book's source.
- `audit_pdf.py` puts it last in the visual PDF.

Template:

```markdown
# Fix prompt: [Brand] brand guideline

You are editing the source of the [Brand] brand guideline ([path or file names]). Make the corrections below and nothing else; after each page, rebuild the book and check the page.

## Corrections, by page

Page [n]

- F-[nn]: [what to change, with the exact value]. ([file or selector, if known])

## Questions for the brand owner (do not change these places)
- F-[nn], page [n]: [the question, with both options].

## What this prompt cannot fix
- [Files to be delivered, print values, anything outside the source.]
```
