# OCR Benchmark — Synthetic Scanned Documents (2026-12-27)

Reproducible local benchmark of the Boxbridge document extractor on synthetic printed
documents rasterized to image-only PDFs and PNGs. The goal is to measure OCR speed and
field-level extraction accuracy honestly on generated samples, with an exact match
rubric. **These results come from clean synthetic documents and are not a real-world
accuracy claim for customer scans.**

## Headline results

- **6 samples** (2 EN invoices, 2 Mandarin invoices, 2 EN packing lists), **34 ground-truth fields**.
- **Field accuracy: 33/34 = 97.1%** (exact strings/codes, numeric exact).
- **Full-field matches: 5/6 samples.**
- All 6 extractions returned status `ocr`.
- **Primary OCR time** (one pass per sample, first sample includes one-time model load):
  **27.09 s total**, mean **4.51 s**, min **3.58 s**, max **7.48 s**.
- **Warm timing rerun** (second pass per sample, same process): **17.47 s total**, mean **2.91 s**,
  min **2.76 s**, max **3.16 s**.
- Reruns produced identical OCR text and identical parsed fields on **6/6** samples.
- Single miss: at 110 dpi the consignee `PT Sumber Makmur Abadi` was OCR'd as
  `PT SumberMakmur Abadi` (one space lost); exact string match failed.

## What was measured

- Extractor: `app/server.py`, imported via `sys.path`; timed call is `_extract_text(path)`,
  field extraction is `_parse_doc(text, doc_key)`.
- OCR path in the extractor:
  - For PDF: PyMuPDF text layer, then `pypdf` fallback, then `_ocr_pdf` (renders pages at
    `OCR_DPI=160`, up to `OCR_MAX_PAGES=3`, and runs RapidOCR on each page image).
  - For PNG/JPG: `_ocr_file` feeds the image bytes directly to RapidOCR.
- Parsing was only run when the extraction status was `ok` or `ocr`.
- Scored ground-truth fields: `invoice_no`, `hs_codes`, `total`, `qty`, `consignee`,
  `gross_weight_kg`. Only fields actually present on a document were scored (packing
  lists have no `total`).

## Machine and versions

| Item | Value |
|---|---|
| Date | 2026-12-27 |
| OS | Windows-11-10.0.26300-SP0 |
| CPU | Intel(R) Core(TM) Ultra 7 255HX |
| Logical CPUs | 20 |
| Architecture | AMD64 |
| Python | 3.13.15 |
| rapidocr-onnxruntime | 1.2.3 |
| onnxruntime | 1.32.0 |
| pymupdf | 2.2 |
| pypdf | 7.2.0 (optional text-layer fallback) |
| CJK font used for Mandarin samples | `C:/Windows/Fonts/msyh.ttc` |
| Extractor | `app/server.py` — `_extract_text`, `_parse_doc` (`OCR_DPI=160`, `OCR_MAX_PAGES=3`, `OCR_MIN_TEXT=30`) |

## Methodology

### Synthetic document generation

- Documents are built with PyMuPDF on A4 pages (595 × 842 pt), title 18 pt, body 12 pt,
  left margin 50 pt, single column.
- English samples use the built-in `helv` font. Mandarin samples use Microsoft YaHei
  (`msyh.ttc`); if that file is absent, the benchmark script falls back to PyMuPDF's
  built-in `china-s` CJK font.
- Each page is rasterized to grayscale at the target dpi (150 or 110).
  - **Scanned PDF**: the rasterized PNG is embedded as the full-page content of a new
    PDF page; the PDF has no text layer.
  - **PNG**: the rasterized PNG is written directly.
- Generated files live in a temporary directory and are removed after the run
  (`--keep-temp` retains them in the system temp directory). Nothing is written into the
  repository.

Generation detail that affects interpretation: the scanned PDFs are embedded at their
target raster dpi, but the extractor's `_ocr_pdf` re-renders the page at `OCR_DPI=160`
before OCR. PNG samples are passed to RapidOCR at their native raster dpi. In this sample
set, **150 dpi samples are always scanned PDFs and 110 dpi samples are always PNGs**, so
dpi and file format are confounded.

### Timing protocol

- One extraction per sample (`_extract_text`) was timed with `time.perf_counter` and
  rounded to 0.01 s in the tables. `_parse_doc` is excluded from the timing.
- Primary pass runs each sample once, in listed order, in one process. The first sample
  therefore includes RapidOCR's one-time engine/model initialisation.
- `--timing-rerun` runs a second extraction for each sample after the primary pass
  (warm engine). Rerun text and parsed fields were compared with the primary results for
  determinism.
- A second primary-only run on the same machine produced a total of 29.25 s
  (mean 4.88 s), illustrating run-to-run variance; the table below reports the single
  timed run that also included the rerun.

### Match rules

- `invoice_no`, `consignee`: exact string equality (case- and whitespace-sensitive).
- `hs_codes`: exact list equality, including order (deduplicated by the extractor in
  document order).
- `total`, `qty`, `gross_weight_kg`: exact numeric equality (|detected − expected| ≤ 1e-9).
- **Field accuracy** = correct fields / evaluated fields for that sample.
- **Full-field match** = every ground-truth field on that sample matched.

### Samples and ground truth

| Sample | Doc | File type | DPI | Description | Ground-truth fields |
|---|---|---|---:|---|---|
| `en_invoice_150dpi_scanned_pdf` | invoice | Scanned PDF | 150 | EN commercial invoice, 2 HS codes, 150 dpi scanned PDF | invoice_no, hs_codes, total, qty, consignee, gross_weight_kg |
| `en_invoice_110dpi_png` | invoice | PNG | 110 | EN commercial invoice, 1 HS code, 110 dpi PNG | invoice_no, hs_codes, total, qty, consignee, gross_weight_kg |
| `zh_invoice_150dpi_scanned_pdf` | invoice | Scanned PDF | 150 | Mandarin commercial invoice, 2 HS codes, 150 dpi scanned PDF | invoice_no, hs_codes, total, qty, consignee, gross_weight_kg |
| `zh_invoice_110dpi_png` | invoice | PNG | 110 | Mandarin commercial invoice, 2 HS codes, 110 dpi PNG | invoice_no, hs_codes, total, qty, consignee, gross_weight_kg |
| `packing_list_150dpi_scanned_pdf` | packing_list | Scanned PDF | 150 | EN packing list, 150 dpi scanned PDF | invoice_no, hs_codes, qty, consignee, gross_weight_kg |
| `packing_list_110dpi_png` | packing_list | PNG | 110 | EN packing list, 110 dpi PNG | invoice_no, hs_codes, qty, consignee, gross_weight_kg |

The packing-list PDF and PNG use the same source content (invoice `INV-ENG-2026-0142`).
The two EN invoices and two Mandarin invoices use distinct invoice numbers.

## Results

### Per-sample timing and accuracy (primary run + warm timing rerun)

| Sample | Doc | File type | DPI | Status | OCR s | Rerun s | Fields correct | Field accuracy | Full-field match |
|---|---|---|---:|---|---:|---:|---:|---:|---|
| `en_invoice_150dpi_scanned_pdf` | invoice | Scanned PDF | 150 | ocr | 7.48 | 2.93 | 6/6 | 100.0% | YES |
| `en_invoice_110dpi_png` | invoice | PNG | 110 | ocr | 4.47 | 2.87 | 5/6 | 83.3% | NO |
| `zh_invoice_150dpi_scanned_pdf` | invoice | Scanned PDF | 150 | ocr | 3.61 | 2.94 | 6/6 | 100.0% | YES |
| `zh_invoice_110dpi_png` | invoice | PNG | 110 | ocr | 3.58 | 2.80 | 6/6 | 100.0% | YES |
| `packing_list_150dpi_scanned_pdf` | packing_list | Scanned PDF | 150 | ocr | 4.07 | 3.16 | 5/5 | 100.0% | YES |
| `packing_list_110dpi_png` | packing_list | PNG | 110 | ocr | 3.89 | 2.76 | 5/5 | 100.0% | YES |
| **Total** | — | — | — | — | **27.09** | **17.47** | **33/34** | **97.1%** | **5/6** |

Primary OCR time: mean 4.51 s, min 3.58 s, max 7.48 s.
Warm rerun: mean 2.91 s, min 2.76 s, max 3.16 s.
Rerun determinism: OCR text identical on 6/6 samples; parsed fields identical on 6/6 samples.

### Accuracy by field

| Field | Matches | Evaluated | Accuracy |
|---|---:|---:|---:|
| `invoice_no` | 6 | 6 | 100.0% |
| `hs_codes` | 6 | 6 | 100.0% |
| `total` | 4 | 4 | 100.0% |
| `qty` | 6 | 6 | 100.0% |
| `consignee` | 5 | 6 | 83.3% |
| `gross_weight_kg` | 6 | 6 | 100.0% |
| **All fields** | **33** | **34** | **97.1%** |

### Detected values vs ground truth

| Sample | Field | Kind | Expected | Detected | Match |
|---|---|---|---|---|---|
| `en_invoice_150dpi_scanned_pdf` | invoice_no | exact string | INV-ENG-2026-0142 | INV-ENG-2026-0142 | YES |
| `en_invoice_150dpi_scanned_pdf` | hs_codes | code list | ["3304.99.00", "3401.30.00"] | ["3304.99.00", "3401.30.00"] | YES |
| `en_invoice_150dpi_scanned_pdf` | total | number | 18450.75 | 18450.75 | YES |
| `en_invoice_150dpi_scanned_pdf` | qty | number | 1200.0 | 1200.0 | YES |
| `en_invoice_150dpi_scanned_pdf` | consignee | exact string | PT Nusantara Jaya Import | PT Nusantara Jaya Import | YES |
| `en_invoice_150dpi_scanned_pdf` | gross_weight_kg | number | 860.5 | 860.5 | YES |
| `en_invoice_110dpi_png` | invoice_no | exact string | INV-ENG-2026-0151 | INV-ENG-2026-0151 | YES |
| `en_invoice_110dpi_png` | hs_codes | code list | ["3401.30.00"] | ["3401.30.00"] | YES |
| `en_invoice_110dpi_png` | total | number | 4725.5 | 4725.5 | YES |
| `en_invoice_110dpi_png` | qty | number | 900.0 | 900.0 | YES |
| `en_invoice_110dpi_png` | consignee | exact string | PT Sumber Makmur Abadi | PT SumberMakmur Abadi | NO |
| `en_invoice_110dpi_png` | gross_weight_kg | number | 412.25 | 412.25 | YES |
| `zh_invoice_150dpi_scanned_pdf` | invoice_no | exact string | FP-2026-0088 | FP-2026-0088 | YES |
| `zh_invoice_150dpi_scanned_pdf` | hs_codes | code list | ["3304.99.00", "3401.30.00"] | ["3304.99.00", "3401.30.00"] | YES |
| `zh_invoice_150dpi_scanned_pdf` | total | number | 88800.0 | 88800.0 | YES |
| `zh_invoice_150dpi_scanned_pdf` | qty | number | 2400.0 | 2400.0 | YES |
| `zh_invoice_150dpi_scanned_pdf` | consignee | exact string | 宁波海曙进出口有限公司 | 宁波海曙进出口有限公司 | YES |
| `zh_invoice_150dpi_scanned_pdf` | gross_weight_kg | number | 1250.0 | 1250.0 | YES |
| `zh_invoice_110dpi_png` | invoice_no | exact string | FP-2026-0091 | FP-2026-0091 | YES |
| `zh_invoice_110dpi_png` | hs_codes | code list | ["3304.99.00", "3401.30.00"] | ["3304.99.00", "3401.30.00"] | YES |
| `zh_invoice_110dpi_png` | total | number | 88800.0 | 88800.0 | YES |
| `zh_invoice_110dpi_png` | qty | number | 2400.0 | 2400.0 | YES |
| `zh_invoice_110dpi_png` | consignee | exact string | 宁波海曙进出口有限公司 | 宁波海曙进出口有限公司 | YES |
| `zh_invoice_110dpi_png` | gross_weight_kg | number | 1250.0 | 1250.0 | YES |
| `packing_list_150dpi_scanned_pdf` | invoice_no | exact string | INV-ENG-2026-0142 | INV-ENG-2026-0142 | YES |
| `packing_list_150dpi_scanned_pdf` | hs_codes | code list | ["3304.99.00"] | ["3304.99.00"] | YES |
| `packing_list_150dpi_scanned_pdf` | qty | number | 1200.0 | 1200.0 | YES |
| `packing_list_150dpi_scanned_pdf` | consignee | exact string | PT Nusantara Jaya Import | PT Nusantara Jaya Import | YES |
| `packing_list_150dpi_scanned_pdf` | gross_weight_kg | number | 860.5 | 860.5 | YES |
| `packing_list_110dpi_png` | invoice_no | exact string | INV-ENG-2026-0142 | INV-ENG-2026-0142 | YES |
| `packing_list_110dpi_png` | hs_codes | code list | ["3304.99.00"] | ["3304.99.00"] | YES |
| `packing_list_110dpi_png` | qty | number | 1200.0 | 1200.0 | YES |
| `packing_list_110dpi_png` | consignee | exact string | PT Nusantara Jaya Import | PT Nusantara Jaya Import | YES |
| `packing_list_110dpi_png` | gross_weight_kg | number | 860.5 | 860.5 | YES |

### Mismatches

| Sample | Field | Expected | Detected |
|---|---|---|---|
| `en_invoice_110dpi_png` | consignee | PT Sumber Makmur Abadi | PT SumberMakmur Abadi |

The only mismatch is whitespace: OCR merged the second and third words of the consignee
at 110 dpi. The same 110 dpi packing list preserved `PT Nusantara Jaya Import` exactly,
so this is a sample-specific OCR spacing loss rather than a systematic failure of the
extractor. Under the exact-match rubric it counts as a field miss; a whitespace-insensitive
comparison would have scored 34/34. We keep the stricter number.

## Observations

- For these clean, single-column documents, OCR status was `ocr` and all numeric fields
  (`total`, `qty`, `gross_weight_kg`) and HS code lists matched exactly on every sample,
  at both 150 dpi and 110 dpi, in English and Mandarin.
- Mandarin extraction was exact on all 6 fields for both samples using `msyh.ttc`
  (150 dpi scanned PDF and 110 dpi PNG).
- Timings: the first sample is slowest (7.48 s) because it pays the one-time RapidOCR
  model/engine initialisation. Warm reruns cluster at 2.76–3.16 s per page-sized image on
  this CPU. Scanned-PDF reruns (2.93–3.16 s) are slightly slower than PNG reruns
  (2.76–2.87 s), consistent with the extra PDF render and text-layer checks, though the
  difference is small and was not isolated experimentally.
- Reruns were deterministic in this run: both the OCR text and the parsed fields were
  identical on all 6 samples.

### Setup note (outside the scored run)

During prototyping, rendering the Mandarin sample with PyMuPDF's built-in `china-s` font
produced OCR text with spaced-out digits (for example `2 4 0 0`), and the parsed `qty` and
`gross_weight_kg` were wrong. Microsoft YaHei (`msyh.ttc`, present on this Windows machine)
produced clean text and was used for all scored Mandarin samples. This is an artefact of
that synthetic font/render path, not evidence about real scanned Chinese documents. On
machines without `msyh.ttc`, the script falls back to `china-s`; expect that path to be
less reliable.

## Honest limitations

- **Synthetic clean documents only.** All samples are programmatically generated printed
  pages: single column, 12 pt body text, plain black-on-white grayscale, no tables,
  borders, logos, or background patterns. They are not real customer scans.
- **Not exercised:** handwriting, signatures, stamps, seals, skew/rotation, blur,
  JPEG artefacts, shadows, uneven lighting, low contrast, paper noise, creases, staple
  holes, multi-column layouts, line-item tables, multi-page documents, mixed
  English/Mandarin pages, other languages, other fonts, and very low DPI.
- **Small sample.** 6 documents, 34 evaluated fields, 3 source templates (two invoice
  variants and one packing-list template), 2 DPIs, 2 fonts. The 97.1% figure is a
  descriptive result for these samples, not a population estimate; no confidence
  intervals were computed.
- **Narrow field set.** Only `invoice_no`, `hs_codes`, `total`, `qty`, `consignee`, and
  `gross_weight_kg` were scored. Other fields the extractor can return (seller, currency,
  net weight, packages, incoterm, ports, vessel) were not evaluated.
- **Exact matching is strict.** A single missing or extra space in a string fails an
  exact-string field. The one miss here is exactly that case.
- **DPI and file format are confounded.** 150 dpi samples are scanned PDFs; 110 dpi
  samples are PNGs. Scanned PDFs are re-rendered at `OCR_DPI=160` inside `_ocr_pdf`, so
  the OCR engine does not see the 150 dpi raster at its original resolution. This design
  cannot separate the effect of dpi from the effect of format.
- **Timing is single-run and machine-specific.** One CPU (Intel Core Ultra 7 255HX),
  one Python/ONNX Runtime setup, one process, no CPU-load control, one timing rerun per
  sample. The primary total differed between two identical runs (27.09 s vs 29.25 s).
  Treat timings as indicative, not as a latency SLA.
- **No real-world accuracy claim.** Do not cite these numbers as expected accuracy on
  real invoices, packing lists, or scans. They only show that the extractor and local
  RapidOCR handle these clean synthetic printed layouts.

## Reproduce

From the repository root:

```bash
python tools/benchmark_ocr.py --timing-rerun
```

Other modes:

```bash
python tools/benchmark_ocr.py                 # primary pass only
python tools/benchmark_ocr.py --json          # full structured report as JSON
python tools/benchmark_ocr.py --keep-temp     # keep generated samples in system temp
```

Requirements used here: Python 3.13.15, `pymupdf` 2.2, `rapidocr-onnxruntime` 1.2.3,
`onnxruntime` 1.32.0, and optionally `pypdf` 7.2.0. The script imports `app/server.py`
from the repository, creates samples in a temporary directory, prints the report, cleans
up, and exits 0 when the benchmark runs to completion. Accuracy depends only on the
extractor and deterministic synthetic inputs; wall-clock timings vary by run.

## Files

- `tools/benchmark_ocr.py` — benchmark generator, runner, scorer, and Markdown/JSON reporter.
- `docs/research/ocr-benchmark-2026-12-27.md` — this report.
