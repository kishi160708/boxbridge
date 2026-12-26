---
name: business-plan-document
description: Use when writing a business plan or investor document.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags:
      - business-plan
      - investor
      - docx
      - pdf
      - financial-model
    related_skills:
      - ppt-master
      - 3-statement-model
      - docx
---

# Business plan document

## When to Use

Load this skill when the deliverable is a **long-form formal document** rather than a
deck, spreadsheet or memo: a business plan, an investor memorandum, a feasibility or
viability study, a funding proposal, or a report that must carry a financial model,
market sizing, pricing, an org chart with salaries, and a funding ask.

Triggers: "business plan", "BP", "proposal investor", "rencana bisnis",
"laporan kelayakan", "investor memo", "feasibility study", "deck + dokumen",
"business plan + deck".

Do **not** load it when the deliverable is a pitch deck (`ppt-master`), an Excel
financial workbook (`3-statement-model`), or a short one-page summary.

A business plan is not prose with numbers in it. It is **one model**, rendered twice:
as tables inside a document, and as charts. Every number in the text is a lookup into
that model. The moment a figure is typed by hand, the document starts contradicting
itself and the contradiction is what an investor finds.

## Non-negotiable build shape

Four files in the project directory, run in this order, every time:

```
model.py     -> data/model.json     single source of truth for every figure
charts.py    -> charts/*.png        reads model.json only, never hardcodes
sections_*.py                       docx builders, read model.json via a shared kit
build.py     -> .docx + .pdf        two-pass build, then page-number verification
```

`model.py` prints a summary table to stdout on every run. Read that table before
touching the document: if the model is incoherent, no amount of layout work saves it.

Rebuild is always the full chain: `py model.py && py charts.py && py build.py`.

## Always-on rules (this user)

- **Language**: write the document in English unless told otherwise, even when the
  request arrives in Indonesian. Indonesian is for the chat message around the file,
  not for the document body. Code identifiers, product names and error strings stay
  verbatim.
- **Currency**: model and report in CNY; convert to US$ in parentheses and state the
  FX rate with its source and access date in a footnote or the document-control page.
- **No page limit unless stated.** When the user says "very detailed, no maximum",
  deliver 40–55 pages. A 12-page plan reads as unfinished to this user.
- **Every number gets a reason.** Pricing, salary band, funding amount, marketing
  budget: each carries a short paragraph or table column explaining why that figure
  and not a neighbouring one. "Why not less / why not more" is the format that works.
- **Cover page is mandatory**, and it carries the ask: product name, one-line
  description, round size in CNY with the US$ equivalent and the FX date,
  instrument, dilution target, confidentiality notice, version and date.
  - **Date consistency**: cover date, document-control date, and FX-rate date
    must all match. Change one, change all; verify after any date edit.
  - **Brand mark containment**: keep every graphical element inside the frame
    or bbox — elements at the edge clip silently, and micro-labels under the
    mark become illegible at render size. Verify with vision at render resolution.
- **Derive, do not type.** Any figure that appears in prose is an f-string over
  `model.json`. See `references/docx-pdf-pipeline.md` for the section-builder pattern.
- **Label what is a target.** Forecasts, milestones and delivery dates are "targets
  set by the team", never commitments. Say it once in the document-control page and
  carry it in the chart captions.

## Procedure

### 1. Collect real data before writing a word

Do not invent repository, traction or customer facts. Pull them:

```bash
gh api repos/<owner>/<repo>                      # stars, forks, size, licence, dates
gh api "repos/<owner>/<repo>/commits?per_page=1" -i | grep -i '^link:'   # total commits
gh api "repos/<owner>/<repo>/tags?per_page=100"
gh api "repos/<owner>/<repo>/releases?per_page=100"   # per-asset download counts
gh api repos/<owner>/<repo>/languages
```

**Commit total**: the last page number in the `Link` header is the count. Do not
sum a sample of pages and extrapolate.

**Contributor names**: attribute from `commit.author.name` / `.email` across all
commits, not from `/contributors`. The contributor graph merges identities — the
same agent or tool shows up under several display names and the split you publish
will be wrong. For a small repo, page through `commits?per_page=100&page=N` and
`Counter()` the authors, then assert the sum equals the commit total.

**Download counts**: GitHub's release-asset counter is per-asset and starts at zero
on each release, so it undercounts cumulative installs. If a management-reported
figure and the API figure disagree, publish both, name what each one measures, and
say explicitly that the plan does not use either as a growth input. See
`references/data-provenance.md`.

### 2. Build and calibrate the model

Read `references/financial-model-discipline.md` before writing `model.py`. The short
version: a driver table (installs, conversion, attach, churn, seats) drives revenue;
cost is payroll plus four named opex lines; the raise must sum exactly to the ask.

Calibrate until the model is defensible, then stop. Do not publish the first pass:
the first pass of a five-year software model routinely has payroll above revenue and
no break-even year at all. Iterate the drivers, not the conclusion.

### 3. Draw the charts from the model

`charts.py` imports nothing from `model.py` except `data/model.json`. Every chart
names the year or the driver it plots in its title, so a reader can check it against
the table without hunting.

Charts that carry their weight in this document class: commits per day, cumulative
commits, revenue by line, revenue vs EBITDA, cash curve, funnel, TAM/SAM/SOM, use of
funds, headcount and payroll, sensitivity heatmap, scenarios, language mix, price
comparison against the incumbent.

### 4. Write the sections

The structure that satisfies an investor and a university rubric at the same time:

document control → contents → executive summary → company overview and mission →
market analysis → product and technology → business model and pricing → competitive
analysis → marketing and sales plan → management team and organisation → operations
plan → financial projections → funding requirement and use of funds → risk analysis
→ conclusion → appendices (model output, repository and contributor data, data
reconciliation and known gaps).

Three sections do the work that gets a plan funded, and they are the three most
often skipped:

- **Executive summary** ends with "what must be true" — the four or five assumptions
  the whole model hangs on, each with the number that falsifies it.
- **Funding requirement** argues the raise size four independent ways (runway test,
  milestone test, peer test, dilution test), then argues every line of the use of
  funds against an alternative: why not less, why not more.
- **Appendix: data reconciliation** lists every number that disagrees with another
  number, and every claim that is not measured. Include it unprompted. A plan that
  hides its soft spots is worth less than one that prices them.

For the honesty and disclosure rules specific to investor-facing material (what may
be claimed, what must be printed as UNAVAILABLE), the discipline in
`references/data-provenance.md` applies to documents as well as decks.

### 5. Build, render, and actually look at it

Build the DOCX, convert with LibreOffice, then **render pages to PNG and inspect
them**. Text extraction cannot see a cell clipped at the page boundary, a table row
split mid-sentence, or a legend sitting on top of a bar. Vision review of the
rendered pages is the only check that catches those.

**Matplotlib text escaping**: bare `$` in matplotlib text is stripped — math mode
interprets `$...$` as math delimiters. Escape as `\$` or use raw strings before
saving cover or chart figures.

**Page-break before tables**: python-docx tables split across pages mid-row with no
warning. Add a paragraph with `page_break_before = True` before any table that must
stay on one page, then verify the rendered page.

Full recipe and every rendering pitfall: `references/docx-pdf-pipeline.md`.

### 6. Audit the figures, then report

After the final rebuild, extract the PDF text and assert both directions:

- every figure the document is supposed to cite is **present**;
- every figure the model no longer produces is **absent**.

Stale numbers survive in prose long after the table that produced them is rebuilt.
Run this as a script, not by eye, and paste the result. Then check that the contents
page numbers match the actual pages (two-pass build handles this; verify anyway).

## Completion checklist

- [ ] `model.py` runs clean and its stdout table is coherent (break-even in the
      stated year, gross margin flat and plausible, no line above revenue)
- [ ] use of funds sums exactly to the ask (asserted in code, not checked by hand)
- [ ] contributor commit counts sum to the repository total
- [ ] every chart generated by `charts.py` from `model.json`
- [ ] cover page carries the ask, the FX rate and the date
- [ ] contents page numbers verified against the rendered PDF
- [ ] rendered pages inspected visually, not just text-extracted
- [ ] stale-figure sweep run and clean
- [ ] both `.docx` (editable) and `.pdf` (deliverable) handed over

## Related

- `references/financial-model-discipline.md` — driver table, unit economics, CAC vs
  CPI definitions, sensitivity, use-of-funds construction
- `references/docx-pdf-pipeline.md` — python-docx toolkit, matplotlib, LibreOffice,
  PyMuPDF, and the rendering pitfalls that cost the most time
- `references/data-provenance.md` — repository facts, attribution, download
  reconciliation, what must be printed as UNAVAILABLE
- `ppt-master` — when the deliverable is a pitch **deck** rather than a document
- `3-statement-model` — when the deliverable is an Excel financial workbook
