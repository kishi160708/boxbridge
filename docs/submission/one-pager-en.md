# Boxbridge — Pre-shipment compliance audit for regulated imports

**China → Indonesia · HIYEP *Sail From Hangzhou 2026* · Track 3 — Cross-border Innovation Main Track**

> **Broker tools file. Boxbridge cleans the file before it reaches the broker.**

`Working local MVP` · `0 paying customers` · `0 completed pilots` · `0 LOIs` · `12 HS rules are unverified examples`

## The problem

Regulated imports break on paperwork before cargo moves. A cosmetics or skincare shipment needs an invoice, packing list, bill of lading, import licence, BPOM notification, and often halal or other permits. Factories send these as PDFs, scans and photos in English, Mandarin or Bahasa Indonesia. The buyer cross-checks HS code, consignee, quantity, weight and invoice total by hand; mistakes surface late, at the broker or customs, and rework delays the shipment.

## What Boxbridge does

- **HS pre-check** — the buyer enters the HS code and shipment details; the app maps them to permit types and a required-document checklist. Unknown HS codes are flagged, never guessed. **All 12 current rules are reference examples, not legal advice, and stay `unverified` until a broker signs off.**
- **Factory magic link** — the supplier uploads documents through a login-free link for that shipment; the buyer dashboard updates. Files are capped at 10 MB and filenames are sanitised.
- **Deterministic audit + local OCR** — digital PDF text extraction, local RapidOCR for scanned PDFs and images, UTF-8 then GB18030 decoding for Mandarin text, and cross-document checks: HS mismatch, invoice total, quantity, consignee, weight, package count, ports, shipper/seller and duplicate invoice number. Unreadable files are flagged for manual review, never guessed.
- **Broker review, gate, tracker and report** — a separate review token lets a PPJK broker confirm, dismiss or override each finding with a reviewer name and note. Clean Dispatch is blocked while required documents are missing or an error-level finding remains. A six-stage tracker runs from Pre-Check to Released, and a share-token report prints or saves to PDF.

**First niche:** cosmetics and skincare on the China → Indonesia corridor. **Who pays:** the importer or brand. **Who files:** the licensed PPJK broker — Boxbridge does not submit PIB/PEB, takes no custody of goods or funds and replaces no broker.

## Proof it runs today

1. **Automated tests pass** — `app/test_smoke.py` (HTTP, OCR, Mandarin, demo seed, review flow, migration) and `app/test_rules.py` (rule provenance, CSV import) exited 0 on 27 Dec 2026; the CI workflow runs both.
2. **Synthetic OCR benchmark** — 6 clean generated EN/ZH documents, 34 scored fields: 33 exact (97.1%), 5/6 full-field matches, warm mean 2.91 s/sample. This is **not** real-document accuracy; stamps, handwriting, tables, skew and real scans are untested.
3. **Trilingual product** — UI in Indonesian, English and Simplified Chinese (`ID · EN · 中文`); Mandarin text decoding is covered by tests.

## Honest status (27 Dec 2026)

**0 paying customers · 0 completed pilots · 0 real shipments · 0 signed LOIs · $0 revenue · 0 of 12 HS rules broker-verified.** The demo seed, eight screenshots and OCR benchmark are synthetic; demo rows such as “45 → 12 minutes” or “$200 WTP” are fixtures, not traction. The MVP is local-demo only: it has no authentication or roles, the report API still exposes the upload token (S-1), and the upload response exposes the share token (S-2). Security hardening and a written data-handling procedure come before real client documents. Team roles are placeholders; eligibility, team size and the competition's international-student requirement are not yet confirmed in writing by the organiser.

## Pilot offer

**Free audit on 2–3 real shipments** (cosmetics/skincare first; anonymised or controlled documents) in exchange for baseline manual audit minutes, discrepancy feedback, a 15-minute interview and written willingness to pay. The goal is measured evidence on manual vs Boxbridge minutes and real discrepancies caught — not demo activity.

## Contact

**Email:** `[to be completed by owner]` · **WhatsApp:** `[to be completed by owner]`

*Prepared for HIYEP Sail From Hangzhou 2026 — Track 3. This is a prototype description, not an offer of legal, tax or customs advice. No customer names, testimonials, awards, revenue or verified real-document accuracy are claimed. Evidence: `README.md`, `docs/plan/business-plan.md`, `docs/research/ocr-benchmark-2026-12-27.md`, `docs/plan/security.md`, `docs/competition/site-verification-2026-12-27.md`.*
