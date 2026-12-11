# Audit outputs

Three files, each for a different reader. Write them in the client's language; write the revision list in the language the client uses with the agency.

## 1. Scored report (`audit-report.md`), for the client's decision maker

```markdown
# Brand guideline audit: [Brand], [Agency], [date]

## Verdict
[Accept / Accept after the listed revisions / Revise and resubmit / Rework], [total]/100.
[Two sentences: the main strength, and the main reason for the verdict.]

## Scores
| Area | Weight | Score (0 to 4) | Points | Why |
|---|---|---|---|---|
| Coverage | 10 | | | |
| Logo integrity | 20 | | | |
| Color and accessibility | 15 | | | |
| Typography | 10 | | | |
| Internal consistency | 15 | | | |
| Applicability | 10 | | | |
| Claims and voice | 5 | | | |
| Delivered files | 10 | | | |
| Page craft | 5 | | | |
| **Total** | 100 | | | |

## Blockers
[Each blocker in one line, with page.]

## What the book does well
[Three to five specific strengths, with pages. Real ones; this is not padding.]

## What was checked and how
[The checks that ran, the tools, and anything that could not be checked and why.]
```

## 2. Page-by-page findings (`audit-findings.md`), for whoever manages the revision

```markdown
# Findings by page

| Page | Area | Severity | Finding | Evidence | Suggested fix |
|---|---|---|---|---|---|
| 12 | Logo integrity | Blocker | The green in the lockup is #2BB673; the SVG uses #1BC28A | logo.json, fill colors | Match the book to the files, or deliver corrected files |

## Preferences (not scored)
[Each labeled as a preference.]
```

Every row has a page number and evidence a reader can check. Group by page, in page order.

## 3. Revision list for the agency (`revision-request.md`)

Collegial and precise: the agency did real work, and the list should make the revisions easy to deliver, not score points.

- Open with one sentence that acknowledges the work and states the purpose of the list.
- List blockers first, then majors. Leave minors to a short grouped paragraph at the end, or out entirely if the client prefers.
- Each item: page, what we see, what we need, written as a request ("Could you state the minimum logo size in whole pixels, tested on the wordmark?"), never as a judgment of the agency.
- No scores and no verdict in this file; those are the client's internal business.
- Close with what the client needs back (corrected PDF and which files) and by when, if the client gave a date.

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
