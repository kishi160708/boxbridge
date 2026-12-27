# Boxbridge MVP

Prototype **pre-shipment compliance + 6-stage clearance tracker** for the China → Indonesia corridor.
Built for Track 3 (Cross-border Innovation) — HIYEP 2026.

## Run

```powershell
pip install pymupdf rapidocr-onnxruntime
cd app
python server.py
# open http://127.0.0.1:8791   (change port: set BOXBRIDGE_PORT=xxxx)
```

From the repository root: `python -X utf8 app/server.py`.

No mandatory third-party dependency: Python 3 (tested on 3.12/3.13) + SQLite + static HTML/CSS/JS. `boxbridge.db` and `uploads/` are created on first start. PDF text extraction and local OCR use `pymupdf` + `rapidocr-onnxruntime` (`pypdf` is an optional fallback for PDF text layers). Without those packages the app still runs, but scanned PDFs and images are marked as needing manual OCR.

Environment variables:

| Variable | Default | Purpose |
|---|---|---|
| `BOXBRIDGE_HOST` | `127.0.0.1` | Bind address (`0.0.0.0` for LAN/containers) |
| `BOXBRIDGE_PORT` | `8791` | HTTP port |
| `BOXBRIDGE_DB` | `app/boxbridge.db` | SQLite database path |
| `BOXBRIDGE_UPLOADS` | `app/uploads` | Upload root directory |
| `BOXBRIDGE_DEMO` | `1` | Seed demo shipments when the DB is empty (`0` disables) |

## Implemented flows

1. **Pre-Check** — input HS code, product, qty, value, origin/destination, incoterm. HS codes are matched against the 12 reference rules (BPOM-NA, BPOM-ML, Kemenkes Alkes, SNI, Halal, Karantina, LARTAS) to build the required-document checklist and pre-check issues. Unknown HS codes produce an error-level issue.
2. **Factory magic link** — unique login-free link (`/#/upload/<token>`). Files are stored in `uploads/<token>/<doc_key>__<safe_filename>`, and the buyer dashboard updates.
3. **Clean Dispatch and stage gates** — dispatch and advances from stage 0/1 are allowed only when every required document is received and no audit finding has level `error`. Otherwise the API returns 400 with the blocking reasons. Warnings and info findings do not block.
4. **Tracker** — 6 stages (Pre-Check → Documents Verified → Permits Filed → In Transit → Customs & Duties → Released) plus an activity event log.
5. **Dashboard** — totals, released, in transit/clearance, missing-document counts, readiness per shipment, pilot minutes saved, and CSV export.
6. **Audit v2 (deterministic parser + local OCR)** — on every upload and lazily when a detail is first read:
   - PDF digital/text: PyMuPDF (fallback `pypdf`); `.txt/.csv/.md/.json`: UTF-8 then GB18030 (Mandarin documents);
   - scanned PDFs and images (`.png/.jpg/.jpeg/.bmp/.tif/.tiff/.webp`): local RapidOCR, max 3 pages per document, 160 DPI, status `ocr`; text under 30 characters is `scanned`;
   - labels in English, Indonesian, and Mandarin (发票号码, 收货人, 卖方, 海关编码, 数量, 毛重, 净重, 箱数, 起运港, 目的港, 船名, 贸易术语, ¥/CNY, etc.) parsed with deterministic regex;
   - fields: `invoice_no`, `consignee`, `seller`, `hs_codes`, `total` + `currency`, `qty` + `qty_unit`, `gross_weight_kg`, `packages`, `net_weight_kg`, `port_of_loading`, `port_of_discharge`, `vessel`, `incoterm`;
   - checks: HS mismatch (`error`); invoice total vs shipment value USD 2% (`warn`) or non-USD (`info`); document qty vs shipment qty (`warn`); consignee vs buyer (`warn`); invoice qty ↔ packing list qty (`warn`); packing list ↔ B/L gross weight 2% (`warn`); packing list ↔ B/L package count (`warn`); B/L loading port vs shipment origin and discharge port vs destination (`warn`); B/L shipper vs invoice seller (`warn`); duplicate `invoice_no` across other shipments (`warn`); unreadable documents (`info`, need OCR/manual review).
   - unreadable/empty scans stay marked "perlu OCR" and are never guessed.
   - Every HS rule carries `verification_status` (`unverified` / `broker-verified`) plus verifier, timestamp, and source, shown as a UI badge and returned by the API.
7. **Broker/PPJK review link** — `#/review/<review_token>` with a token separate from the upload token and report share token. The page shows shipment summary and every current pre-check issue and audit finding; each finding has a decision select (`confirm` / `dismiss` / `override`), reviewer name (required, ≤80 chars), optional note (≤500 chars), and save button. Existing decisions show as badges. `POST /api/review/<token>/review` upserts one row per `(shipment_id, finding_text)` in `finding_reviews`, updates `shipments.reviewed_by` / `reviewed_at`, and logs a `broker` event. The shipment detail page shows a review-link card with copy/open buttons and last review metadata.
8. **Printable audit report** — printable page at `#/report/<share_token>` (separate token; the UI has no upload control) with summary, checklist, pre-check + audit findings, pilot evidence when present, and Print / Save PDF through browser print CSS. Includes WhatsApp share. **API caveat:** `GET /api/report/<share_token>` currently also returns `token` (upload) and `share_token`, so the upload endpoint can be called with it; see [security.md](../docs/plan/security.md) finding S-1.
9. **Operational efficiency** — WhatsApp share buttons for the factory link and report, `GET /api/export/pilot.csv`, evidence cards, LAN mode, and GitHub Actions CI (`.github/workflows/ci.yml`).
10. **Rule provenance CLIs** — `rule_admin.py` and `import_rules.py` (see below).
11. **Demo seed** — with `BOXBRIDGE_DEMO=1` on an empty database, seeds one clean solar-panel shipment (7/7 docs, stage 1, demo pilot metrics) and one cosmetics shipment whose invoice is the image-only scanned PDF `seed_assets/invoice_scan_demo.pdf` (OCR yields `INV-DEMO-COSM-002`, qty 1800, total USD 9000 vs shipment qty 2000, plus packing-list qty 2000 → two warning findings; five other required documents remain missing).

## HTTP endpoints (summary)

Full request/response details, errors, and schemas are in [docs/plan/api-reference.md](../docs/plan/api-reference.md).

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/meta` | Stages, rules with verification metadata, dashboard stats |
| GET | `/api/shipments` | List shipments (without events) |
| POST | `/api/shipments` | Create shipment + pre-check + three tokens |
| GET | `/api/shipments/<id>` | Owner detail (includes `token`, `share_token`, `review_token`, events, pilot fields) |
| POST | `/api/shipments/<id>/advance` | Advance one stage (gated at stages 0/1) |
| POST | `/api/shipments/<id>/dispatch` | Clean Dispatch to stage 2 (gated) |
| POST | `/api/shipments/<id>/upload/<doc_key>` | Buyer-side upload |
| POST | `/api/shipments/<id>/pilot` | Save pilot evidence |
| GET | `/api/upload/<token>` | Factory upload page data (no login) |
| POST | `/api/upload/<token>/<doc_key>` | Factory upload (raw body, `X-Filename`) |
| GET | `/api/report/<share_token>` | Printable report data (`review_token` stripped; still returns `token`/`share_token` — see S-1) |
| GET | `/api/review/<review_token>` | Review detail with `reviews` (`token` and `share_token` stripped) |
| POST | `/api/review/<review_token>/review` | Save/upsert one finding review |
| GET | `/api/export/pilot.csv` | Pilot metrics CSV (UTF-8 BOM) |

`POST /api/report/<share>/review` is intentionally not routed: it returns 404. Tests assert the three tokens are distinct and that `review_token` never appears in report GET, upload GET, upload POST, or upload data.

## CLIs

Run from the repository root (both use `BOXBRIDGE_DB` via `server.py`):

```powershell
# Admin verification of HS rules (append-only audit trail in rule_verifications)
python -X utf8 app/rule_admin.py list
python -X utf8 app/rule_admin.py list --json
python -X utf8 app/rule_admin.py show --hs 3304.10.00
python -X utf8 app/rule_admin.py verify --hs 3304.10.00 --by "Broker Name" --source "Consult note 2026-12" --note "checked SKU"
python -X utf8 app/rule_admin.py unverify --hs 3304.10.00 --reason "Broker withdrew verification"

# Validate and import HS rules from CSV (exact header: hs_code,description,category,permits,notes)
python -X utf8 app/import_rules.py --csv rules.csv --source "Broker doc 2026-12" [--status unverified|reference] [--json]
```

- `rule_admin.py`: HS code must match `1234.56.78`; `--by` and `--reason` must be non-empty; errors go to stderr as `Error: ...` with exit code 1. `verify` sets `verification_status='broker-verified'`, `verified_by`, `verified_at`, and source; `unverify` resets status/verifier/timestamp while keeping the existing source. Each action appends a `rule_verifications` row.
- `import_rules.py`: validates header, row width, HS format, non-empty description/category/permits, uppercase permit codes (`A-Z0-9_-`), and duplicate HS codes in the file before touching the database. Applies all rows in one `BEGIN IMMEDIATE` transaction. It never sets `broker-verified`; existing `broker-verified` rows keep their status, verifier, timestamp, and source while description/category/permits/notes are updated.
- `make_seed_assets.py`: regenerates `seed_assets/invoice_scan_demo.pdf` (requires `pymupdf`): `python -X utf8 app/make_seed_assets.py`.

## Tests

```powershell
pip install pymupdf rapidocr-onnxruntime
python -X utf8 app/test_smoke.py   # SMOKE OK ... / DEMO SEED OK / OCR IMAGE OK / REVIEW OK / REVIEW MIGRATION OK
python -X utf8 app/test_rules.py   # RULES TESTS OK
```

- `test_smoke.py`: end-to-end HTTP (pre-check, upload, gating, dispatch, advance, pilot, report, CSV), OCR on scanned PDFs and PNG images, Mandarin GB18030 parsing, audit v2 fields and findings (package count, ports, shipper/seller, duplicate invoice number), demo seed (clean + scanned invoice), broker review validation/persistence/upsert/token isolation, and legacy DB migration/backfill.
- `test_rules.py`: rule-admin list/show/verify/unverify, invalid/unknown inputs, append-only audit history, CSV import idempotency, preservation of broker verification on conflict, and atomic failure for invalid CSV files.
- CI workflow: `.github/workflows/ci.yml` runs both on Python 3.12 with `libgl1`, `pymupdf`, and `rapidocr-onnxruntime==1.2.3`.

## Prototype limitations (honest)

- Rule base has 12 referenced example HS rules; **not a substitute for a broker decision** (default status `unverified`, shown in UI). All 12 rules remain unverified until a broker/PPJK signs off via `rule_admin.py` or `import_rules.py`.
- **No LLM extraction** for unusual document layouts. Parsing is regex-based and covers common printed labels only.
- **OCR accuracy on real documents is not benchmarked.** Current tests use synthetic/printed documents; the synthetic OCR benchmark in `docs/research/ocr-benchmark-2026-12-27.md` is not a real-world claim. OCR is limited to printed text, max 3 pages/document. Need 10–20 real broker documents before claiming field-level accuracy.
- **Not implemented:** user login/roles, per-shipment authorization, rate limiting, antivirus scanning, content-type allowlist for uploads, payments, AIS/vendor tracking, email/WhatsApp notifications, and multi-user/multi-tenant support.
- Single-tenant local SQLite; capability links (upload/report/review tokens) are the only access control. The review link strips upload/share tokens, but the report GET response still exposes the upload `token`, and upload POST responses still include `share_token` — see [security.md](../docs/plan/security.md) findings S-1 and S-2.
- Packaging for containers/PaaS (Dockerfile, render.yaml, Procfile) is provided but was not built or run in this environment (Docker unavailable). Verify on a host with Docker before relying on it.

## Structure

- `server.py` — HTTP API, compliance rules, audit v2, broker review, SQLite (stdlib)
- `rule_admin.py`, `import_rules.py` — rule provenance and CSV import CLIs
- `static/` — SPA: dashboard, pre-check form, shipment detail, factory upload, report, broker review
- `seed_assets/` — scanned demo invoice PDF for demo mode
- `make_seed_assets.py` — regenerates the demo scan asset
- `test_smoke.py` — end-to-end HTTP/OCR/demo/review tests
- `test_rules.py` — rule-admin and CSV-import tests
