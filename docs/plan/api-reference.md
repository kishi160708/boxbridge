# API Reference — Boxbridge MVP

Grounded in `app/server.py` (routing in `Handler.do_GET` / `do_POST`). Base URL locally: `http://127.0.0.1:8791` (override with `BOXBRIDGE_HOST` / `BOXBRIDGE_PORT`).

## Conventions

- All API responses are JSON UTF-8 (`Content-Type: application/json; charset=utf-8`) except `GET /api/export/pilot.csv` (`text/csv; charset=utf-8`, UTF-8 BOM, `Content-Disposition: attachment; filename="boxbridge-pilot-metrics.csv"`).
- Every response sends `Cache-Control: no-store`.
- Error envelope: `{"error": "<message>"}`. Messages are Indonesian strings, translated client-side for display.
- **No authentication headers, sessions, or cookies.** Access control is by unguessable capability token in the URL path (`token`, `share_token`, `review_token`, each `secrets.token_urlsafe(9)`). Owner endpoints (`/api/shipments*`, `/api/meta`, `/api/export/*`) have no token and no auth.
- Request bodies:
  - JSON endpoints: JSON object body. JSON parse failure → 400 `{"error":"Body JSON tidak valid"}`. Body limit is 10 MiB (`MAX_UPLOAD`), applied via `Content-Length`; larger → 413 `{"error":"File terlalu besar (maks 10 MB)."}`. `Content-Type` is not enforced.
  - Upload endpoints: raw bytes in the body (not multipart). File name goes in the `X-Filename` header, URL-encoded; default `dokumen.pdf`.
- Status codes used: `200` OK, `201` Created, `400` validation/business error, `403` static path forbidden, `404` unknown route/shipment/token, `413` body too large, `500` unexpected error (`{"error":"Server error: ..."}`), `501` for unsupported methods (e.g. `PUT`/`DELETE`, default `BaseHTTPRequestHandler` HTML response).
- No CORS headers are sent (same-origin).

## Endpoint table

| Method | Path | Token / auth | Request body | Success response | Errors |
|---|---|---|---|---|---|
| GET | `/api/meta` | none | — | 200 `{stages[], rules[], stats{}}` | 500 |
| GET | `/api/shipments` | none | — | 200 `{shipments: [detail without events]}` | 500 |
| POST | `/api/shipments` | none | JSON: buyer, product, hs_code, qty, unit_value, supplier, origin, destination, incoterm | 201 shipment detail | 400, 413, 500 |
| GET | `/api/shipments/<id>` | none | — | 200 shipment detail (with events, tokens, pilot fields) | 404, 500 (non-numeric id → 500) |
| POST | `/api/shipments/<id>/advance` | none | empty | 200 updated detail | 400, 404, 413, 500 |
| POST | `/api/shipments/<id>/dispatch` | none | empty | 200 updated detail | 400, 404, 500 |
| POST | `/api/shipments/<id>/upload/<doc_key>` | none (uses shipment's upload token internally) | raw bytes + `X-Filename` | 200 detail minus `review_token` | 400, 404, 413 |
| POST | `/api/shipments/<id>/pilot` | none | JSON: partner, baseline_minutes, boxbridge_minutes, baseline_source, willingness_to_pay_usd, partner_interest, pilot_notes | 200 updated detail | 400, 404, 413, 500 |
| GET | `/api/upload/<token>` | upload token | — | 200 `{ref, product, supplier, buyer, destination, hs_code, docs[]}` | 404, 500 |
| POST | `/api/upload/<token>/<doc_key>` | upload token | raw bytes + `X-Filename` | 200 detail minus `review_token` (still includes `token` and `share_token`) | 400, 404, 413 |
| GET | `/api/report/<share_token>` | share token | — | 200 detail minus `review_token` (still includes `token` and `share_token` — see warning) | 404, 500 |
| GET | `/api/review/<review_token>` | review token | — | 200 detail minus `token`, `share_token`; plus `reviews[]` | 404, 500 |
| POST | `/api/review/<review_token>/review` | review token | JSON: finding_text, decision, reviewer, level, doc_key, note | 200 `{review{}, reviews[]}` | 400, 404, 413 |
| GET | `/api/export/pilot.csv` | none | — | 200 CSV attachment | 500 |

No route exists for `POST /api/report/<share>/review`; it falls through to 404 `{"error":"Endpoint tidak ditemukan"}` (verified by `test_smoke.py`). Unknown `POST /api/shipments/<id>/<action>` returns 404 `{"error":"Aksi tidak dikenal"}`.

> **Security warning (verified behavior):** `GET /api/report/<share_token>` removes `review_token` but still returns the shipment's upload `token` and `share_token` because it serializes the full detail object. `GET /api/report/<share_token>` followed by `POST /api/upload/<token>/<doc_key>` with that token succeeds (probe returned 200 and stored the file). The printable UI does not expose an upload control, but the API is not read-only. Do not share report links with parties who must not be able to upload until this is fixed. See [security.md](security.md).

## Shipment detail object

Returned by `POST /api/shipments` (201), `GET /api/shipments/<id>`, action endpoints, and (minus fields noted) list/upload/report/review endpoints.

| Field | Type | Notes |
|---|---|---|
| `id`, `ref` | int, string | `ref` format `BX-<5 digits>-ID` |
| `buyer`, `supplier`, `product`, `origin`, `destination`, `incoterm` | string | `incoterm` uppercased on create |
| `hs_code` | string | `1234.56.78` |
| `qty`, `unit_value`, `total_value` | int, float, float | `total_value = round(qty * unit_value, 2)` |
| `stage`, `stage_name`, `stage_max` | int, string, int | `stage_max = 5`; stages list below |
| `token` | string | Factory upload capability. Present in owner endpoints, upload POST response, and report response. |
| `share_token` | string | Report capability. Present in owner endpoints, upload POST response, report response. |
| `review_token` | string | Broker review capability. Present in owner endpoints and review GET response; stripped from report GET and upload POST. |
| `reviewed_by`, `reviewed_at` | string | Latest review submitter (name ≤80 chars) and UTC ISO timestamp; empty until first review |
| `partner`, `baseline_minutes`, `boxbridge_minutes`, `baseline_source`, `willingness_to_pay_usd`, `partner_interest`, `pilot_notes` | string / number | Pilot fields; unset numbers are `null` |
| `created_at`, `updated_at` | string | UTC ISO `YYYY-MM-DDTHH:MM:SSZ` |
| `rule` | object \| null | `hs_code`, `description`, `category`, `permits[]`, `notes`, `verification_status` (`unverified`/`broker-verified`), `verified_by`, `verified_at`, `source`, `docs[{key,label}]` |
| `docs[]` | array | `{shipment_id, doc_key, label, required(0/1), received(0/1), filename, size, uploaded_at, extract_status, extract_json (JSON string or null), extract_at}` |
| `issues[]` | array | Pre-check issues `{level, text}` |
| `audit` | object | `{fields{}, findings[], statuses{}, summary{parsed, need_ocr, findings}}` |
| `readiness` | int | Percentage of required docs received (capped at 60 if HS rule unknown) |
| `events[]` | array | Only on `GET /api/shipments/<id>` and create POST response; newest first, limit 30: `{ts, actor, message}` |
| `reviews[]` | array | Only on `GET /api/review/<review_token>` and review POST response |

Stages: `["Pre-Check", "Documents Verified", "Permits Filed", "In Transit", "Customs & Duties", "Released"]`.

### Audit object

- `statuses`: map `doc_key → status`. Possible values: `ok`, `ocr`, `scanned`, `unsupported`, `failed`, `missing`, or `pending` (received but not yet extracted). Stored statuses: `ok`, `ocr`, `scanned`, `unsupported`, `failed`, `missing`.
- `fields`: map `doc_key → parsed field object` for `ok`/`ocr` documents. Fields (all optional, omitted when not found):
  - `doc_type` (echoes `doc_key`), `invoice_no`, `consignee`, `seller`, `hs_codes[]` (max 12), `total`, `currency` (`USD`/`CNY`/`IDR`/`EUR`; `$`→USD, `¥`/`￥`/`RMB`→CNY), `qty`, `qty_unit`, `gross_weight_kg`, `packages`, `net_weight_kg`, `port_of_loading`, `port_of_discharge`, `vessel`, `incoterm` (`FOB`/`CIF`/`FCA`/`EXW`/`DDP`).
- `findings[]`: `{level: "error"|"warn"|"info", doc_key, text}`. Check list:

| Check | Level | Condition |
|---|---|---|
| HS code in document vs shipment HS | error | any parsed HS not equal/prefix-compatible (6 or 8 digits) |
| Invoice total vs `qty × unit_value` | warn | USD and relative diff > 2% |
| Invoice total in non-USD | info | always (manual verification) |
| Document qty vs shipment qty | warn | `invoice`/`packing_list`, comparable unit, abs diff > 0.5 |
| Consignee vs buyer | warn | ASCII name tokens present and no overlap |
| Invoice qty ↔ packing list qty | warn | comparable units, abs diff > 0.5 |
| Packing list ↔ B/L gross weight | warn | relative diff > 2% of max |
| Packing list ↔ B/L package count | warn | abs diff > 0.5 |
| B/L port of loading vs shipment `origin` | warn | token sets present and no overlap (port stop words, CJK bigrams) |
| B/L port of discharge vs shipment `destination` | warn | same token logic |
| B/L shipper vs invoice seller | warn | token sets present and no overlap (company stop words) |
| Duplicate invoice number | warn | same `invoice_no` in another shipment's extracted invoice |
| Unreadable document | info | status `scanned`/`unsupported`/`failed` |

- `summary`: `{parsed, need_ocr, findings}` counts.
- Pre-check `issues[]` (from `_issues`): unknown HS rule (`error`), each missing required document (`warn`, `"Dokumen wajib belum diterima: <label>"`), empty incoterm when rule exists (`warn`).
- Clean Dispatch / stage 0–1 advance gate: all required docs received and zero `error`-level audit findings.

## Endpoint details

### `GET /api/meta`

Response 200:

```json
{
  "stages": ["Pre-Check", "Documents Verified", "Permits Filed", "In Transit", "Customs & Duties", "Released"],
  "rules": [
    {"hs_code": "3304.10.00", "description": "Lip make-up preparations", "category": "Kosmetik",
     "permits": ["BPOM-NA", "HALAL"], "notes": "...", "verification_status": "unverified",
     "verified_by": "", "verified_at": "", "source": "docs/research/indonesia-import-compliance.md - ...",
     "docs": [{"key": "invoice", "label": "Commercial Invoice"}, "..."]}
  ],
  "stats": {"total": 2, "released": 0, "in_transit": 0, "missing_docs": 5,
            "docs_received": 2, "docs_parsed": 1, "discrepancies_caught": 2,
            "pilot_shipments": 1, "minutes_saved": 33.0}
}
```

`stats.missing_docs` counts missing-required-doc issues; `docs_parsed` counts received docs with status `ok`/`ocr`; `discrepancies_caught` counts audit findings of level `error`/`warn`; `minutes_saved` sums `baseline_minutes − boxbridge_minutes` over pilot shipments.

### `GET /api/shipments` and `GET /api/shipments/<id>`

- List: 200 `{"shipments": [detail, ...]}` ordered `id DESC`; each item has `events` removed. Items still include all three tokens.
- Detail: 200 detail object; 404 `{"error":"Shipment tidak ditemukan"}`. A non-integer `<id>` raises `ValueError` inside `_api_get` and returns 500 `{"error":"Server error: invalid literal for int() ..."}` (observed).
- Reading detail lazily runs extraction for received docs whose `extract_status` is empty.

### `POST /api/shipments`

Request fields:

| Field | Required | Validation |
|---|---|---|
| `buyer` | yes | non-empty after strip (`"Buyer dan produk wajib diisi."`) |
| `product` | yes | non-empty after strip |
| `hs_code` | yes | whitespace stripped, must match `\d{4}\.\d{2}\.\d{2}` (`"Format HS code harus 8 digit: 1234.56.78"`) |
| `qty` | no | int, default 1, clamped to ≥1; invalid → `"Qty / nilai unit tidak valid."` |
| `unit_value` | no | float, default 0, clamped to ≥0; invalid → same message |
| `supplier`, `origin`, `destination` | no | stripped strings |
| `incoterm` | no | stripped, uppercased |

Behavior: creates shipment (stage 0), three distinct random tokens, required docs from rule `permits`, an event (`Shipment dibuat · pre-check HS <hs>: <n> temuan · izin: <permits>`), then returns 201 with the detail (including `events`). Unknown HS creates the shipment with an error-level issue (`HS ... belum ada di basis data`) and caps readiness at 60. Failure 400 for invalid JSON or validation messages; 413 body too large.

### `POST /api/shipments/<id>/advance`

Empty body. Success 200 with updated detail. Errors: 404 `"Shipment tidak ditemukan"`; 400 `"Shipment sudah di tahap akhir (Released)."`; when `stage < 2`, the Clean Dispatch gate returns 400 with `"Dokumen wajib belum diterima: <label>; ..."` or `"Error audit: <finding>; ..."`. Logs event `Tahap maju: <from> -> <to>`.

### `POST /api/shipments/<id>/dispatch`

Empty body. If `stage < 2`, applies the gate, sets `stage=2`, logs `Clean Dispatch: berkas terverifikasi dikirim ke broker untuk pengajuan izin.`, returns 200 detail. If already at stage ≥2 it is a no-op returning 200 detail. Errors: 400 gate messages, 404 `"Shipment tidak ditemukan"`.

### Upload endpoints

`POST /api/upload/<token>/<doc_key>` (factory) and `POST /api/shipments/<id>/upload/<doc_key>` (buyer, resolves the shipment's upload token first).

- Headers: `X-Filename` URL-encoded (default `dokumen.pdf`). Extension is lowercased and limited to `.` + alphanumerics (otherwise `.bin`); the base name is sanitized with `[^A-Za-z0-9._-]+` → `_`, truncated to 80 chars, and forced to end with the extension. Stored at `uploads/<token>/<doc_key>__<safe_name>`.
- Body: raw bytes, 1 byte to 10 MiB.
- `<doc_key>` must already exist in `docs` for that shipment.
- Behavior: overwrites any previous file for that `(shipment, doc_key)`, marks `received=1`, resets extraction columns, logs `Dokumen diunggah: <label> (<filename>)`, immediately runs `_extract_doc`, and returns the full detail **minus `review_token`**.
- Errors: 404 `"Link upload tidak valid"`, 404 `"Dokumen tidak dikenal untuk shipment ini"`, 404 `"Shipment tidak ditemukan"` (buyer route), 400 `"File kosong."`, 413 `"File terlalu besar (maks 10 MB)."`.
- Response field note: the upload POST response still includes `token` and `share_token` (only `review_token` is popped). The factory already knows `token`; `share_token` is disclosed to the uploader.

### `GET /api/upload/<token>`

Unauthenticated factory page data. 200:

```json
{"ref": "BX-12345-ID", "product": "...", "supplier": "...", "buyer": "...",
 "destination": "...", "hs_code": "3304.99.00",
 "docs": [{"doc_key": "invoice", "label": "Commercial Invoice", "required": 1, "received": 0,
           "filename": null, "size": null, "uploaded_at": null}]}
```

404 `{"error":"Link upload tidak valid"}`.

### `POST /api/shipments/<id>/pilot`

JSON request fields:

| Field | Validation |
|---|---|
| `partner` | stripped, max 120 chars |
| `baseline_minutes`, `boxbridge_minutes` | optional; empty/null → `null`; finite number ≥0 (`"Menit baseline tidak valid."` / `"Menit Boxbridge tidak valid."`) |
| `baseline_source` | stripped, max 200 chars |
| `willingness_to_pay_usd` | optional; finite number ≥0 (`"Kesediaan bayar tidak valid."`) |
| `partner_interest` | one of `""`, `lead`, `pilot`, `paid`, `loi`, `churn` (`"Status minat partner tidak valid."`) |
| `pilot_notes` | stripped, max 500 chars |

Success 200 updated detail; logs `Data pilot disimpan: <baseline> -> <boxbridge> menit · minat <interest>`. Errors 400 validation/`"Body JSON tidak valid"`, 404 `"Shipment tidak ditemukan"`.

### `GET /api/report/<share_token>`

Resolves shipment by `share_token`. 200 full detail with `review_token` removed. Note: `token` (upload capability) and `share_token` remain in the response; see the security warning above. 404 `{"error":"Link laporan tidak valid"}`.

### `GET /api/review/<review_token>`

Resolves shipment by `review_token`. 200 detail with `token` and `share_token` removed, plus `reviews[]` (sorted by `ts, id`). The shipment's own `review_token` remains in the payload. 404 `{"error":"Link review tidak valid"}`.

### `POST /api/review/<review_token>/review`

Request JSON:

| Field | Required | Validation / behavior |
|---|---|---|
| `finding_text` | yes | must exactly match a current pre-check issue text or audit finding text for this shipment; otherwise 400 `"Temuan tidak ditemukan pada shipment ini"` |
| `decision` | yes | `confirm` \| `dismiss` \| `override`; otherwise 400 `"Keputusan review harus confirm, dismiss, atau override."` |
| `reviewer` | yes | non-empty after strip, ≤80 chars; otherwise 400 `"Nama reviewer wajib diisi (maks 80 karakter)."` |
| `level` | no | optional override, truncated to 20 chars; defaults to matched finding level or `info` |
| `doc_key` | no | optional override, truncated to 80 chars; defaults to matched finding `doc_key` or `""` |
| `note` | no | optional, stripped, truncated to 500 chars |

Behavior: validates token first (404 `"Link review tidak valid"`); validates body is a JSON object (`"Body JSON tidak valid"`); builds current findings from `issues + audit.findings`; upserts `finding_reviews` on `(shipment_id, finding_text)` (existing row id is kept; `level`, `doc_key`, `decision`, `note`, `reviewer`, `ts` updated); sets `shipments.reviewed_by = reviewer` and `reviewed_at = ts`; inserts event `actor='broker'`, message `Review broker: <decision> - <finding_text[:80]>`; returns 200:

```json
{"review": {"id": 1, "shipment_id": 1, "finding_text": "...", "level": "warn", "doc_key": "invoice",
            "decision": "confirm", "note": "Sesuai dokumen", "reviewer": "Budi PPJK",
            "ts": "2026-12-27T10:00:00Z"},
 "reviews": [ ... all reviews for the shipment ... ]}
```

Errors: 400 validation/JSON, 404 invalid token, 413 body too large.

### `GET /api/export/pilot.csv`

CSV with UTF-8 BOM, one row per shipment ordered by `id`, header columns in this order:

`ref, buyer, product, hs_code, niche, stage, readiness, docs_required, docs_received, docs_parsed, discrepancies_caught, missing_docs, created_at, updated_at, partner, baseline_minutes, boxbridge_minutes, minutes_saved, willingness_to_pay_usd, partner_interest, baseline_source, pilot_notes`

- `niche` = rule category or empty; `stage` = stage name; `docs_received` = all received docs; `docs_parsed` = received docs with status `ok`/`ocr`; `discrepancies_caught` = count of `error`/`warn` audit findings; `missing_docs` = count of `Dokumen wajib belum` issues; `minutes_saved = baseline_minutes − boxbridge_minutes` (empty when either is null); unset numbers are empty cells.

## Static files and UI routes

- `GET /` → `static/index.html`; `GET /<path>` serves files under `static/` after path normalization; a normalized path outside `static/` → 403 `{"error":"Forbidden"}`; unknown non-API paths fall back to `index.html` with 200.
- UI hash routes: `#/` dashboard, `#/new`, `#/shipment/<id>`, `#/upload/<token>` (nav hidden), `#/report/<share_token>` (nav hidden), `#/review/<review_token>` (nav hidden). All UI state is client-side; the SPA calls the API endpoints above.
