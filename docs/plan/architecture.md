# Architecture — Boxbridge

## Current state (pilot MVP, `app/`)

```
Browser (static SPA, hash routing)
  ├── Dashboard           #/                     → shipments list, KPIs, pilot totals, CSV export
  ├── New Shipment        #/new                  → form + HS rule preview
  ├── Shipment Detail     #/shipment/<id>        → stepper, docs, issues, audit, pilot, magic link, review link, events
  ├── Factory Upload      #/upload/<token>       → login-free checklist upload (nav hidden)
  ├── Audit Report        #/report/<share_token> → printable report, UI read-only (nav hidden)
  └── Broker Review       #/review/<review_token>→ review findings: confirm/dismiss/override (nav hidden)
        │  JSON API (same-origin) + raw file POST (X-Filename)
        ▼
server.py — Python stdlib ThreadingHTTPServer + SQLite
  ├── Compliance rules     HS_RULES (12 examples) + BASE_DOCS + PERMIT_DOCS
  ├── Pre-check            _issues(), _detail() → readiness, issues
  ├── Audit v2             _extract_text() → _parse_doc() → _audit()
  ├── Capability tokens    token (upload) · share_token (report) · review_token (review)
  ├── Broker review        _review_detail(), _save_review()
  └── SQLite boxbridge.db  shipments · docs · events · hs_rules · finding_reviews · rule_verifications (CLIs)
```

Auxiliary processes: `rule_admin.py` and `import_rules.py` import `server.py` (for `DB_PATH`, `init_db()`) and open the same SQLite file. `make_seed_assets.py` generates the demo scan asset offline.

### HTTP API

Full request/response tables are in [api-reference.md](api-reference.md). Summary:

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/meta` | stages, HS rules with verification metadata, stats |
| GET | `/api/shipments` | shipments list (without events) |
| POST | `/api/shipments` | create shipment + pre-check + 3 tokens |
| GET | `/api/shipments/<id>` | owner detail (docs, issues, audit, events, pilot) |
| POST | `/api/shipments/<id>/advance` | advance one stage (gated) |
| POST | `/api/shipments/<id>/dispatch` | Clean Dispatch (gated) |
| POST | `/api/shipments/<id>/upload/<doc_key>` | buyer-side upload |
| POST | `/api/shipments/<id>/pilot` | save pilot evidence |
| GET | `/api/upload/<token>` | factory upload page data (no login) |
| POST | `/api/upload/<token>/<doc_key>` | factory upload (raw body, `X-Filename`) |
| GET | `/api/report/<share_token>` | report detail (`review_token` stripped; `token`/`share_token` still present — S-1) |
| GET | `/api/review/<review_token>` | review detail + existing reviews |
| POST | `/api/review/<review_token>/review` | upsert one finding review |
| GET | `/api/export/pilot.csv` | pilot metrics CSV (UTF-8 BOM) |

Static SPA files are served from `static/`; unknown non-API paths fall back to `index.html`.

### Audit v2 (deterministic + local OCR)

- **Extraction** (`_extract_text`):
  - PDF: PyMuPDF text layer first; optional `pypdf` fallback; if text is under 30 characters (`OCR_MIN_TEXT`), rasterize up to 3 pages (`OCR_MAX_PAGES`) at 160 DPI (`OCR_DPI`) and run local RapidOCR (`_ocr_pdf` → `_ocr_png_bytes`).
  - Text files `.txt/.csv/.md/.json`: decode as `utf-8-sig` then `gb18030` (Mandarin), status `ok`.
  - Images `.png/.jpg/.jpeg/.bmp/.tif/.tiff/.webp`: OCR directly, status `ocr`.
  - Statuses stored in `docs.extract_status`: `ok`, `ocr`, `scanned` (below threshold / unreadable), `failed`, `unsupported`, `missing` (file absent); `pending` appears in audit output before extraction. Text is capped at 20,000 characters.
- **Parsing** (`_parse_doc`): deterministic regex over English/Indonesian/Mandarin labels producing `invoice_no`, `consignee`, `seller`, `hs_codes[]` (up to 12), `total` + `currency` (`$`/`US$`→USD, `¥`/`￥`/`RMB`→CNY), `qty` + `qty_unit`, `gross_weight_kg`, `packages`, `net_weight_kg`, `port_of_loading`, `port_of_discharge`, `vessel`, `incoterm` (FOB/CIF/FCA/EXW/DDP). HS codes require the dotted 8-digit form unless a label marks a 6-digit prefix, so amounts like `9000.00` are not misread.
- **Checks** (`_audit`):
  - HS code on each document vs shipment HS (6/8-digit prefix compatible) → `error`;
  - invoice total vs `qty × unit_value`: USD tolerance 2% → `warn`; non-USD → `info` (manual check);
  - qty on invoice/packing list vs shipment qty (comparable units, tolerance 0.5) → `warn`;
  - consignee vs buyer name tokens → `warn`;
  - invoice qty ↔ packing list qty → `warn`;
  - packing list gross weight ↔ B/L gross weight (>2%) → `warn`;
  - packing list packages ↔ B/L packages → `warn` (package mismatch);
  - B/L port of loading vs shipment `origin`, port of discharge vs `destination` (token matching with port stop words, CJK bigrams) → `warn` (port mismatch);
  - B/L shipper vs invoice seller (token matching with company stop words) → `warn` (shipper vs seller mismatch);
  - invoice number seen on another shipment's invoice → `warn` (duplicate `invoice_no`);
  - documents with status `scanned`/`unsupported`/`failed` → `info` "perlu OCR / review manual".
- **Finding shape:** `{level: "error"|"warn"|"info", doc_key, text}`. Pre-check issues: `{level, text}` from `_issues` (unknown HS `error`, missing required doc `warn`, empty incoterm `warn`).
- **Execution:** on upload (`_extract_doc` called from `_upload`) and lazily when detail is read for received docs with empty `extract_status`. Results are stored in `docs.extract_json`, `docs.extract_at`, `docs.extract_status`.
- **Gates:** Clean Dispatch and `_advance` for stages 0/1 call `_clean_dispatch_detail`, which requires all required docs received and no `error` level audit finding. Warnings/info never block.
- **Rule provenance:** `hs_rules` has `verification_status` (`unverified`/`broker-verified`), `verified_by`, `verified_at`, `source`. `/api/meta` and shipment detail expose them; the UI shows badges.

### Broker review flow

1. Creating a shipment generates three independent `secrets.token_urlsafe(9)` capabilities: `token` (factory upload), `share_token` (report link), `review_token` (broker review).
2. Owner opens Shipment Detail → review-link card → shares `#/review/<review_token>`.
3. `GET /api/review/<token>` resolves the shipment by `review_token`, returns `_detail` plus `reviews`, and strips `token` and `share_token` from the response so reviewers cannot upload or read via the upload token.
4. The page renders every current pre-check issue and audit finding with its level, existing decision badge, decision select, reviewer input, note input, and save button.
5. `POST /api/review/<token>/review` validates:
   - reviewer non-empty and ≤80 chars;
   - `decision` ∈ `confirm`, `dismiss`, `override`;
   - `finding_text` must exactly match a current pre-check issue or audit finding of this shipment.
6. The review is upserted on `(shipment_id, finding_text)` in `finding_reviews`; `shipments.reviewed_by` / `reviewed_at` are updated to the latest submitter/time; an event with actor `broker` (`Review broker: <decision> - <finding_text[:80]>`) is appended.
7. Response: `{review, reviews}`. `POST /api/report/<share>/review` returns 404; reviews are not exposed on the report page.

Token isolation rules verified by `test_smoke.py`: owner detail (`GET /api/shipments/<id>`, `POST /api/shipments`) includes `review_token`; report GET strips `review_token`; review GET strips `token` and `share_token`; upload GET returns a fixed field whitelist without any token; upload POST strips `review_token`.

**Known gap (do not lose):** report GET still returns `token` and `share_token` (it serializes full `_detail` after popping only `review_token`), and uploading with the `token` taken from the report response succeeds; upload POST still returns `token` and `share_token`. So the report link is only "read-only" in the UI, not at the API level. See [security.md](security.md) findings S-1 and S-2; the report doc type should be replaced by an explicit projection that omits all three tokens.

### Rule verification CLIs

- `app/rule_admin.py`
  - `list [--json]`, `show --hs <code>` (JSON with rule + verification history), `verify --hs <code> --by <name> [--source TEXT] [--note TEXT]`, `unverify --hs <code> --reason TEXT`.
  - Creates `rule_verifications(id, hs_code, action CHECK('verified','unverified'), actor, note, ts)` on demand, updates `hs_rules`, and appends one audit row per action in the same transaction.
  - `verify` sets `verification_status='broker-verified'`, `verified_by`, `verified_at`, and `source` (provided `--source` or the existing source); `unverify` resets status/verifier/timestamp but keeps the source.
- `app/import_rules.py`
  - `--csv <path> --source <text> [--status unverified|reference] [--json]`.
  - Expected CSV header exactly `hs_code,description,category,permits,notes`; `permits` is semicolon-separated uppercase codes.
  - All rows are validated in memory first (header, column count, HS `1234.56.78`, non-empty description/category/permits, permit pattern `[A-Z0-9_-]+`, duplicate HS), then applied in a single `BEGIN IMMEDIATE` transaction (rollback on any error).
  - Never inserts or updates a row to `broker-verified`. On conflict with an existing `broker-verified` row, description/category/permits/notes are updated but status, verifier, timestamp, and source are preserved. Non-verified rows take `--status` or keep their current status and get `source=--source`.

### Demo seed and asset

- Enabled when `BOXBRIDGE_DEMO` is not `"0"`; runs only when `shipments` is empty.
- Shipment 1: PT Sinar Nusantara / Shenzhen Solartech Co., solar panels, HS `8541.43.00`, 100 × USD 180 CIF. All 7 required docs written as `.txt` demo files, advanced to stage 1, pilot data attached (partner `PPJK Contoh (demo)`, 45 → 12 minutes, WTP USD 200, interest `pilot`). Audit summary: 7 parsed, 0 findings.
- Shipment 2: PT Sinar Nusantara / Guangzhou Beauty Lab, Vitamin C Serum 30ml, HS `3304.99.00`, 2000 × USD 4.50 FOB. Invoice is a copy of `app/seed_assets/invoice_scan_demo.pdf` (image-only PDF, no text layer) stored as `invoice__invoice_demo_scan.pdf`; packing list `.txt` has qty 2000 and gross weight 420 KG. There is no B/L — packing list vs B/L checks are skipped, and the quantity findings confirm the detector. With OCR installed the invoice parses as `INV-DEMO-COSM-002`, qty 1800, total USD 9000, HS `3304.99.00`, producing two warnings: invoice qty 1800 vs shipment qty 2000, and invoice qty 1800 vs packing list 2000. Without OCR the invoice stays `scanned` and an info finding marks it as needing OCR. Five other required documents remain missing; stage stays 0 and pilot fields stay empty.
- `app/make_seed_assets.py` regenerates the PDF deterministically with PyMuPDF (439×330 pt, text rendered to a 180 DPI grayscale PNG embedded in a new PDF with fixed metadata).

### Security today and its limits

- Blocked/limited: static path traversal check (403), sanitized filenames, 10 MB upload cap, unguessable random tokens, review token stripped from report/upload responses, review responses omit upload/share tokens.
- Missing: user auth/roles, per-shipment authorization on owner endpoints, rate limiting, at-rest encryption, antivirus/content validation, file retention, HTTPS (terminate at a reverse proxy).
- See [security.md](security.md) for the full checklist and pre-public hardening list.

### Functional limitations (honest)

- 12 HS examples are an initial reference, not legal advice; no full LARTAS/BTKI validation.
- Uploads validate only name, sanitized extension, and size (10 MB); content is not inspected. OCR runs locally; files are not sent to external services.
- No LLM extraction; regex parser covers common printed labels only. Real-document OCR accuracy is unbenchmarked (synthetic benchmark only: `docs/research/ocr-benchmark-2026-12-27.md`).
- Single tenant; no email/WhatsApp notifications from the server (share buttons open `wa.me` in the browser).

## Target architecture (after pilot validation)

```
Next.js 16 (Vercel) — buyer UI · broker review · factory page (signed link)
        │
Supabase — Auth (buyer/broker) · Postgres + RLS · Storage (private bucket)
        │
Edge/API — pre-check rules engine · magic-link tokens · audit log
        │
Document AI pipeline — invoice/packing list/B/L extraction → JSON schema
        │            → deterministic reconciliation → status "needs review"
        ▼
Rules data — BTKI 2022 (11,545 codes) + LARTAS + BPOM/SNI/Halal permits
        └── each rule has source, effective date, broker verification status
```

### Non-goals (do not build yet)

- Marketplace/escrow, in-platform payments (zero custody).
- Direct CEISA submission (via broker partner only).
- Paid AIS/tracking integrations (manual milestone first).
- Multi-country; validate China → Indonesia and one niche (cosmetics) first.

## Current data model

- `hs_rules(hs_code PK, description, category, permits JSON, notes, verification_status DEFAULT 'unverified', verified_by, verified_at, source)`
- `rule_verifications(id PK, hs_code, action CHECK IN ('verified','unverified'), actor, note, ts)` — created by the CLIs
- `shipments(id PK, ref UNIQUE, buyer, supplier, product, hs_code, qty, unit_value, origin, destination, incoterm, stage, token UNIQUE, share_token, review_token UNIQUE, reviewed_by, reviewed_at, partner, baseline_minutes, boxbridge_minutes, baseline_source, willingness_to_pay_usd, partner_interest, pilot_notes, created_at, updated_at)`
- `docs(shipment_id FK, doc_key, label, required, received, filename, size, uploaded_at, extract_status, extract_json, extract_at, PK(shipment_id, doc_key))`
- `events(id PK, shipment_id FK, ts, actor, message)`
- `finding_reviews(id PK, shipment_id FK, finding_text, level, doc_key, decision CHECK IN ('confirm','dismiss','override'), note, reviewer, ts, UNIQUE(shipment_id, finding_text))`

`init_db()` also migrates older databases: adds missing `docs` extraction columns, `shipments` token/review/pilot columns, creates the unique index on `review_token`, and backfills NULL/empty `share_token` and `review_token` with `secrets.token_urlsafe(9)`.

Stages: `Pre-Check → Documents Verified → Permits Filed → In Transit → Customs & Duties → Released`.
