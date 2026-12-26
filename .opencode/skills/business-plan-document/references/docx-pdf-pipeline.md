# DOCX + PDF pipeline

python-docx for authoring, matplotlib for charts and the cover, LibreOffice for
conversion, PyMuPDF (`fitz`) for inspection and page arithmetic.

## Interpreter

On this host `python` may resolve to a Hermes venv without `docx`/`matplotlib`.
Check with `py -c "import docx, matplotlib; print('ok')"` and use **`py`** for the
build chain if that is the interpreter that has them. Do not `pip install` into an
unrelated venv to work around it.

```bash
py model.py && py charts.py && py build.py
```

## Shared toolkit module

One `bpkit.py` imported by every `sections_*.py`. It owns:

- `new_doc()` — Normal style (body font, 10.5pt, 1.32 line spacing), Heading 1/2/3
  with `keep_with_next` and an explicit `w:rFonts` override for eastAsia.
- `table(doc, headers, rows, widths, font, align, ...)` — dark header row, zebra
  body, right-aligned numeric columns, optional bold total row, caption above.
- `figure(doc, filename, caption)` — centred picture plus italic grey caption.
- `kpi_strip(doc, items)` — label / big number / note, one row of shaded cells.
- `callout(doc, title, body)` — single-cell shaded table used for the pull quotes
  an investor actually reads.
- `h1/h2/h3/p/bullets/numbered/source_note`
- `cny/num/pct/usd` formatters — one place, so 8,087,366 always reads "CNY 8.1M".

Inline `**bold**` inside body text: split on `**` and alternate the bold flag. Do not
reach for a markdown renderer.

## Page setup

A4: `page_width = Cm(21.0)`, margins 2.2 cm, usable width 16.6 cm. Every table's
`widths` list must sum to about that; a wider sum silently overflows the right
margin and vision review is the only thing that catches it.

## The cover page

Rendered by matplotlib as a full-bleed A4 figure, then inserted as the only content
of page 1 of a **separate single-page PDF**, which is merged in front of the body.
Do not try to lay out the cover in python-docx: the header/footer of the body section
will print over it, and zero-margin sections render the image inset with white bands.

```python
w_pt, h_pt = 595.303955078125, 841.8897705078125   # A4 in PostScript points
d = fitz.open(); page = d.new_page(width=w_pt, height=h_pt)
page.insert_image(fitz.Rect(0, 0, w_pt, h_pt), filename=cover_png)
```

**Escape `$` in matplotlib text.** A literal `US$ 1,197,641 at CNY 6.6798 per US$`
is parsed as mathtext: the dollar signs vanish and every space between them is
swallowed, rendering `US1,197,641atCNY6.6798perUS`. Write `r"US\$ 1,197,641"` in
every matplotlib string, including chart titles, or avoid the symbol entirely.

## Two-pass build for page numbers

Contents page numbers cannot be known before rendering.

1. Build with `pages=None`, convert, merge cover, read page numbers from the PDF.
2. Rebuild with the real numbers, convert, merge again, re-read to confirm.

Match headings by **anchor sentence**, not by heading text — the heading string also
appears on the contents page and in cross-references, so a plain text search finds
the contents page first and every entry gets page 3.

```python
ANCHORS = {"Executive Summary": "Silica is a native notes application that opens", ...}
for i in range(1, len(texts)):      # skip the document-control page
    if anchor in texts[i]: pages[title] = i + 1; break
```

Page numbering: the cover is unnumbered, the body's first page prints as "2". Set
`w:pgNumType w:start="2"` on the body section, then printed number == merged index.
Verify every entry afterwards and print the table — off-by-one in a contents page is
invisible in text extraction and obvious to a reader.

## Page breaks

Use `paragraph_format.page_break_before = True` on the Heading 1 paragraph, **not**
`doc.add_page_break()`. The latter inserts an empty paragraph, and when the previous
section already ends at a page boundary you get a blank page. A blank page in a
53-page deliverable is a defect the user notices.

Detect them cheaply:

```python
for i in range(doc.page_count):
    if len(doc[i].get_text().strip()) < 150: print("SPARSE", i + 1)
```

The only acceptable hit is page 1 (the cover image has no text layer).

## Table pagination

- Header row repeats: append `w:tblHeader` to `trPr` of row 0. Without it, a table
  continuing on page 2 is unreadable.
- Row does not split mid-cell: append `w:cantSplit` to `trPr` of every body row.
  Without it, a tall cell breaks across the boundary and the text is clipped
  mid-sentence at the page edge.
- Short tables (6 rows or fewer) look broken when split: set `keep_with_next` on
  every cell paragraph except the last row, so the table stays on one page.

```python
trPr = hdr._tr.get_or_add_trPr(); trPr.append(OxmlElement("w:tblHeader"))
_tr._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
```

## Charts

matplotlib, Agg backend, `dpi=200`, `bbox_inches="tight"`. Fixed palette, one
accent colour reserved for the single number the chart is arguing. Grid on the
value axis only, `set_axisbelow(True)`, no top/right spines.

Pitfalls that cost real time:

- **Do not use a log axis for a funnel.** The visual difference between 600,000 and
  46,640 disappears and the chart stops arguing anything. Use proportional bars as a
  share of the first stage, with the count and the percentage printed at the bar end.
- **Annotation placed at `max(y) * 0.55` collides with the title** on a line chart
  that starts high. Anchor annotations to `min(y)` and set an explicit `ylim` with
  headroom.
- Verify every chart by vision after generation. Axis labels clipping, an annotation
  over a bar, and a legend hiding the 2031 column are all invisible to `print`.

## Conversion and inspection

```bash
"C:/Program Files/LibreOffice/program/soffice.exe" --headless --convert-to pdf --outdir <dir> <file.docx>
```

```python
import fitz
d = fitz.open(pdf)
d[i].get_pixmap(dpi=88).save(f"charts/_p{i+1}.png")   # then vision-review
```

`fitz` emits a deprecation warning on import; it is noise, not a failure. Reading PDF
text with `read_file` can fail outright on PDFs whose pages need OCR — go through
`fitz` or the section builders instead.

## Figure audit

At the end, assert both directions against the model:

```python
flat = re.sub(r"\s+", " ", "\n".join(p.get_text() for p in d))
missing = [t for t in want if t not in flat]        # figures that should be cited
stale   = [t for t in forbid if t in flat]          # figures the model no longer makes
```

Stale figures hide in prose for the whole session after the table that produced them
changes. Run the sweep after every rebuild, not once at the end.
