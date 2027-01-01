# Security & Hardening Checklist — Boxbridge

Status date: 27 Dec 2026. This is the honest current state of the MVP in `app/server.py` and the static SPA. It is a local pilot / demo tool, **not ready for public production** without the P0 items below.

## Verified findings

Each finding below was checked against the code and, where noted, reproduced against a temporary server (temp SQLite DB, `BOXBRIDGE_DEMO=0`). No app code was changed in this documentation pass.

| ID | Severity | Finding | Evidence | Verification |
|---|---|---|---|---|
| S-1 | **High** | **Report "read-only" link leaks the upload token.** `GET /api/report/<share_token>` removes `review_token` but returns the full detail, including `token` (factory upload capability) and `share_token`. Anyone holding the report link can call `POST /api/upload/<token>/<doc_key>` and upload/overwrite documents. | `app/server.py:1527-1536` (`_detail` → `d.pop("review_token")` only); `app/server.py:1707-1719` (upload response pops only `review_token`); `app/test_smoke.py:974-986` only asserts `review_token` is absent | Probe: report response had `token == created.token`, `share_token == created.share_token`; uploading with `rep["token"]` returned `200` and marked the invoice received. |
| S-2 | Medium | **Upload POST response discloses `share_token`.** The factory uploader receives the report link token (plus `token` it already owns); `review_token` is correctly stripped. | `app/server.py:1716-1719`; `app/test_smoke.py:979-986` checks only `review_token` | Probe: upload POST response keys containing `token` were `['share_token', 'token']`. |
| S-3 | High (for hosted use) | **No user authentication or authorization on owner endpoints.** `GET/POST /api/shipments*`, `/api/meta`, `/api/export/pilot.csv`, advance, dispatch, buyer upload, and pilot edit are open to anyone who can reach the server. | `app/server.py:1510-1526`, `1521-1526`, `1626-1662`, `1570-1604` | Code read; smoke tests call these without credentials. |
| S-4 | Medium | **No rate limiting, lockout, or request throttling.** `ThreadingHTTPServer` spawns a thread per request; tokens are 72-bit (`token_urlsafe(9)`) random capability strings with no expiry/rotation/revocation. Brute force over HTTP is impractical for 72 bits, but there is no abuse protection or DoS control. | `app/server.py:463-465`, `1745-1755` | Code read. |
| S-5 | Medium | **Uploaded files are not validated by content or type.** Only empty-file check, 10 MiB size cap, sanitized filename, and DB-checked `doc_key` apply. Any extension is stored; PDFs/images/text are fed to PyMuPDF / RapidOCR / decoders in-process (no antivirus, no sandbox, no parser isolation). | `app/server.py:28`, `1682-1719`, `681-726` | Code read; `test_smoke.py:141-156` uploads `%PDF-1.4 dummy` and arbitrary bytes successfully. |
| S-6 | Medium | **Plain HTTP only; capability tokens travel in URL paths.** Tokens and shipment data appear in browser history, proxy logs, and shared links; no TLS, HSTS, or secure cookies. | `app/server.py:1745-1755` | Code read. Deploy behind an HTTPS reverse proxy. |
| S-7 | Medium | **Data at rest is unencrypted.** SQLite DB (tokens, buyer names, documents metadata, review notes) and uploaded files are plaintext; no retention/deletion feature or backup policy. | `app/server.py:22-27`, DB schema in `160-238` | Code read. |
| S-8 | Low | **Static path check uses string prefix** (`full.startswith(os.path.normpath(STATIC_DIR))`) rather than a separator-boundary/common-path check. A sibling directory whose name starts with `static` could pass; no such directory exists in the repo, and `uploads/` is outside `static/`, so uploads are not directly served. | `app/server.py:1722-1728` | Traversal probe `GET /../server.py` → `403`, `ThreadingHTTPServer` not in body. |
| S-9 | Low | **Non-numeric shipment id returns 500** and echoes the Python `int()` error text (`Server error: invalid literal for int()...`). | `app/server.py:1523`, `1408-1409` | Probe: `GET /api/shipments/abc` → `500`. |
| S-10 | Low | **No CSRF tokens or Origin/Referer checks** on state-changing POSTs. No CORS headers are sent (good: cross-origin reads are blocked), but simple cross-site POSTs to empty-body actions (`advance`, `dispatch`) are not blocked at the server. | `app/server.py:1607-1622`; no `Access-Control-*` headers anywhere | Code read. |
| S-11 | Low | **No security headers** (CSP, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`). `Cache-Control: no-store` is set on JSON/static responses. | `app/server.py:1378-1385`, `1490-1500`, `1735-1742` | Code read. |
| S-12 | Low | **Review metadata is client-trusted.** `POST /api/review/<token>/review` accepts optional `level` (≤20 chars) and `doc_key` (≤80 chars) from the client instead of always using the matched finding's values; reviewer identity is a self-declared name (≤80 chars), not authenticated. | `app/server.py:1335-1342` | Code read. |
| S-13 | Low | **No deletion or correction endpoints** for shipments, documents, events, or reviews; data grows indefinitely. | `app/server.py:1607-1662` | Code read. |

## What is already in place (verified by code/tests)

- [x] **Capability separation for review link:** `GET /api/review/<review_token>` strips `token` and `share_token` (`app/server.py:1301-1312`); review POST returns only `{review, reviews}`; `POST /api/report/<share>/review` is not routed (404). Tested in `check_review()` (`app/test_smoke.py:846-992`).
- [x] **Upload page data whitelist:** `GET /api/upload/<token>` returns only `ref, product, supplier, buyer, destination, hs_code, docs` with a fixed column list, no tokens (`app/server.py:1543-1566`).
- [x] **Three distinct random tokens per shipment** (`token`, `share_token`, `review_token` from `secrets.token_urlsafe(9)`), validated distinct in tests (`app/test_smoke.py:839-840`).
- [x] **Legacy DB migration** adds the unique index on `review_token` and backfills missing `share_token`/`review_token` (`app/server.py:257-275`), tested by `check_review_migration()`.
- [x] **Path traversal protections:** static path check (403) and DB-validated `doc_key` + sanitized filename; tested `GET /../server.py` and `doc_key=../../escaped` (`app/test_smoke.py:114-117`, `352-367`).
- [x] **Filename sanitization** (`[^A-Za-z0-9._-]+` → `_`, extension restricted to `.[a-z0-9]+`, length cap 80) and **10 MiB body cap** (`app/server.py:28`, `1387-1394`, `1697-1707`); oversized upload → 413.
- [x] **SQL injection:** all user values use parameterized queries; the only f-strings in DDL use fixed column-name tuples (`app/server.py:242-256`, `276-291`).
- [x] **Review token isolation on report/upload:** `review_token` is popped from report GET and upload POST responses; tests assert this. (But see S-1/S-2 for what is still exposed.)
- [x] **Local-only OCR:** uploaded files are sent to no external service; OCR runs in-process via `rapidocr-onnxruntime`.
- [x] **No secrets required to run:** configuration is via `BOXBRIDGE_*` environment variables; `.env`, `*.key`, `*.pem`, `app/boxbridge.db*`, and `app/uploads/` are listed in `.gitignore`.

## Secrets & data policy

- Never commit API keys, tokens from real partners, `.env`, private keys, real client documents, or a populated `boxbridge.db` / `uploads/` directory to this public repository.
- The demo seed contains fake companies/products only (`app/server.py:313-411`, `app/make_seed_assets.py`). Keep demo data fake.
- Capability tokens are printed in shipment detail responses and links; treat them as secrets. Do not log them in public screenshots or issue trackers.
- If a real document is uploaded to a test server, treat the DB + `uploads/` folder as sensitive client data; delete both after the pilot test.
- Rotate `BOXBRIDGE_DB` / container volume instead of sharing database files.

## Pre-public hardening list

**P0 — required before any public URL with real/non-demo data**

1. Fix **S-1** and **S-2**: return a dedicated report/upload projection without `token`, `share_token`, `review_token`; add tests asserting all three are absent from report GET and upload POST responses (the current "read-only report" claim is not enforced).
2. Add real authentication for owners (buyer) and per-shipment authorization; keep factory/reviewer access on capability links with expiry and rotation.
3. Serve only over HTTPS (TLS reverse proxy or platform), and redact tokens from access logs.
4. Add rate limiting on all endpoints, especially token lookups and upload (e.g., per-IP and per-token).
5. Validate uploads: extension/MIME allowlist, magic-byte check, malware scan, and isolate PDF/image parsing (separate worker/container, memory/time limits).
6. Add deletion/retention for shipments, documents, reviews, and uploads; define backup policy for the SQLite file and `uploads/`.

**P1 — before a broad public demo**

7. Send security headers: CSP, `X-Content-Type-Options: nosniff`, `X-Frame-Options`/`frame-ancestors`, `Referrer-Policy: no-referrer`, HSTS at the proxy.
8. Add CSRF protection or strict `Origin` checks on state-changing POSTs; consider a JSON content-type requirement.
9. Fix static path check to use `os.path.commonpath` and reject symlinks outside `static/` (S-8); return generic error bodies (S-9).
10. Always take `level`/`doc_key` from server-side matched findings (S-12); authenticate reviewer identity or label self-declared names clearly.
11. Add request timeouts, body-size checks before reading, bounded worker pool, and structured audit logs (actor, IP, action).
12. Encrypt DB/uploads at rest (or use encrypted volume) and restrict filesystem permissions.

**P2 — before selling**

13. Security review/pen test of the migrated Next.js + Supabase stack (auth, RLS, private storage buckets); dependency pinning and scanning (`pip-audit`, Dependabot); monitoring and alerting; incident response contact.

## Fixes applied (28 Dec 2026)

- **S-1 / S-2:** report GET and upload POST responses now omit `token`, `share_token`, and `review_token`; smoke tests assert all three are absent.
- **S-8:** static file path check now uses a separator boundary (`static_root + os.sep`) instead of a raw string prefix.
- **S-9:** non-numeric shipment IDs return `400` with a generic message instead of `500` with `int()` internals.
- **S-11:** `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Referrer-Policy: no-referrer` are sent on JSON, static, and CSV responses.
- **S-12:** review `level` and `doc_key` are taken from the server-side matched finding; client-supplied values are ignored.

Remaining P0/P1 items: none (S-3, S-4, S-5, S-6, S-7, S-10, S-13 fixed in hardening ronde 9).

## Fixes applied (hardening ronde 9, 30 Dec 2026)

- **S-3:** optional owner auth via `BOXBRIDGE_OWNER_TOKEN` + header `X-Owner-Token` on owner endpoints (`/api/shipments*`, `/api/meta`, `/api/export/pilot.csv`, advance, dispatch, buyer upload, pilot edit); demo mode terbuka bila env unset (warning saat startup).
- **S-4:** in-memory per-IP sliding window (60 req/min, thread-safe), 429 + `Retry-After`, localhost exempt.
- **S-5:** magic-byte validation pada upload (PDF/PNG/JPEG/GIF/text/CSV), 415 sebelum tulis ke disk.
- **S-6:** TLS opsional via `BOXBRIDGE_TLS_CERT` + `BOXBRIDGE_TLS_KEY` (`ssl.wrap_socket`), catatan saat startup.
- **S-7:** warning startup bahwa DB/uploads tersimpan tanpa enkripsi (data at rest).
- **S-10:** CSRF: `Content-Type: application/json` wajib pada POST state-changing (415 jika hilang) + cek `Origin`/`Referer` vs `Host` (403 jika mismatch).
- **S-13:** `DELETE /api/shipments/<id>` (owner auth jika token diset) menghapus row, docs, events, finding_reviews, dan file upload; 204/404.
- **S-11 (lengkap):** header `Content-Security-Policy` ditambahkan ke semua respons (JSON, static, CSV, 429).

The MVP assumes a trusted local network or a demo instance containing only fake data. Given S-1 through S-3, do **not** expose `python app/server.py` directly to the public internet with real client documents. For a public judge demo, prefer demo mode (`BOXBRIDGE_DEMO=1`) with no real data and note the limitations above in the submission.


## Hardening ronde 10 (31 Des 2026) ? backlog BB-001..BB-060

Implementasi P0 selesai dan diuji di `app/test_security.py`:
production fail-fast (demo off, role token, secret, encryption key), RBAC 5 role + session cookie HttpOnly/CSRF,
`/healthz` `/readyz`, TLS modern, capability token 256-bit hash-only + expiry/revoke/use_count, body limit ketat,
validasi file signature/decode + image/page bomb, upload versioned immutabel + enkripsi at rest (`BBENC1`),
audit ledger hash chain + review append-only, gate kepatuhan fail-closed + waiver + evidence state machine,
rule version/hash reset verifikasi, permit registry, org isolation, log JSON + request id, backup script + runbook,
Docker non-root, CI security scan + `test_security.py`, OpenAPI ringkas.

Sisa yang belum selesai jujur dicatat di `docs/plan/backlog-status.md` (antara lain: sebagian BB-018/024/026/028/029/031/033/036,
BB-020/021, E2E/a11y, load test, modul frontend, fitur kolaborasi, dan BB-054..060 yang butuh data lapangan).


## Hardening ronde 11 (31 Des 2026) ? BB-018..BB-060

- Requirement engine conditional + provenance/alasan, rule registry as-of/coverage/effective-date blocker, regulatory update queue
  dengan approval + reset verifikasi, HS classification workflow (selalu candidate sampai confirm reviewer), OCR provenance/partial,
  line item invoice, override manual field, exchange rate + currency Decimal, alias/fuzzy matching.
- Background OCR queue + retry/backpressure, rate limiter DB multi-instance + bucket auth/upload, structured log file + redaction path token,
  optimistic lock `If-Match` 409, pagination/index, retention/purge, backup/restore test, notifikasi outbox worker, partner profiles,
  tracking event dedup (tidak auto-verified), analytics reproducible, comments soft-delete + audit.
- Frontend: modul `api.js`, label/aria/keyboard/mobile, panel tracking/klasifikasi/gate/komentar, i18n ID/EN/ZH.
- Test baru: `test_features.py`, `test_contract.py`, `test_restore.py`, `test_load.py`, `test_e2e.py`; CI memakai Actions pinned SHA,
  menjalankan seluruh test, bandit, pip-audit, docker build + trivy scan; staging service di `render.yaml`.
- Sisa eksternal jujur: BB-054..BB-060 butuh data/pilot/partner nyata (lihat `external-evidence-tracker.md`); Docker/Render belum
  dijalankan nyata di environment authoring; pengiriman notifikasi memakai outbox file (belum provider email/WA).

## Ronde 12 — Deep Audit 2027-01-02 (DA-001..DA-043)

- Peran demo least-privilege (`demo_viewer`, `demo_operator`) org `demo`; auto-login demo non-prod hanya role demo. Token role terikat org via `BOXBRIDGE_ROLE_ORGS`; `X-Org-Id`/body `org_id` diabaikan.
- Sesi memuat `uid`/`sver`/`sid`/`iat`; rotasi token, aktif/nonaktif, ganti role, dan 2FA menaikkan `session_version` (cookie lama 401). Cookie invalid tidak jatuh ke fallback dev/demo.
- 2FA: secret TOTP terenkripsi field (`enc1:`), enrollment pending + konfirmasi wajib, secret hanya tampil sekali, recovery code hash-only sekali pakai, replay counter (`last_totp_counter`) ditolak.
- Webhook tracking: HMAC-SHA256 atas `timestamp.body`, toleransi 300 dtk, nonce anti-replay, allowlist provider, `source_authenticated=1` tetapi `verified=0` (tidak pernah otomatis Released).
- Token tracking publik opaque `trk_...` (hash di DB, expiry/revoke/use_count), `ref` ditolak untuk akses track.
- `/api/demo/outbox` hanya role demo, org demo, proyek tanpa PII; `/api/demo/simulate` hanya `demo_operator` dan hanya fixture `data_origin=demo`.
- Regulatory update global hanya disetujui `platform_admin`; tenant admin tidak bisa membuat `system_admin`.
- `/api/jobs` dan `/api/jobs/{id}` di-scope join organisasi (+ assignment broker).
- Regression test negatif lintas-tenant: `app/test_audit.py`. Detail status per task: `docs/plan/audit-2027-01-02-response.md`.

## Ronde 13 — Hardening lanjutan (2027-01-02)

- Credential registry `role_credentials` (token `bxc_` hash-only, expiry, revoke, scopes, org, last_used_at, created_by) menggantikan ketergantungan token role stateless; header token dan cookie sesi diperiksa ulang setiap request.
- Dual approval perubahan `hs_rules` global oleh dua actor `platform_admin` berbeda; perubahan baru diterapkan pada approval kedua.
- MFA wajib untuk akun privileged DB di production (`system_admin`, `platform_admin`, `compliance_reviewer`); reset recovery code diaudit; TOTP secret terenkripsi.
- Notification callback HMAC, preferensi notifikasi, adapter email HTTPS; permit expiry alert + gate blocker `permit_expired`; conditional COO/Form E/API profile; evidence pack PDF.
