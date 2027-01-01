# Boxbridge Master Task Backlog — Status Implementasi (2026-12-31, ronde 2)

Sumber: `C:\Users\andre\Downloads\BOXBRIDGE_MASTER_TASK_BACKLOG.md` (BB-001..BB-060).
Status jujur: **DONE** = diimplementasi + diuji; **PARTIAL** = sebagian + disebut sisanya;
**BLOCKED/EXTERNAL** = butuh manusia/data lapangan, tidak boleh dipalsukan.

## P0 — Part A (BB-001..BB-017): DONE semua

| ID | Status | Bukti singkat |
|---|---|---|
| BB-001 demo/prod separation | DONE | `APP_ENV/IS_PROD/IS_HARDENED/DEMO_ENABLED/SEED_DEMO/ALLOW_DEMO_RESET`; default demo off; prod/staging fail-fast; `data_origin/pilot_id/org_id`; stats/list/export filter origin; test_security/smoke. |
| BB-002 owner auth + RBAC | DONE | 5 role, `BOXBRIDGE_ROLE_TOKENS`/per-role/legacy owner, 401/403, audit actor; prod fail tanpa auth. |
| BB-003 frontend auth | DONE | Cookie HttpOnly SameSite=Lax Secure(prod/https), CSRF header, login/logout/me, 401→form login, test_e2e login prod + wrong token alert. |
| BB-004 health/readiness | DONE | `/healthz` (liveness) & `/readyz` (DB+upload writable) publik; `/api/meta` tetap auth; Render healthCheckPath `/healthz`. |
| BB-005 TLS modern | DONE | `SSLContext(PROTOCOL_TLS_SERVER)`, min TLS1.2, `load_cert_chain`; cookie Secure hanya https/prod. |
| BB-006 token lifecycle | DONE | 256-bit, hash-only DB, expiry/revoke/use_count/scope, migrasi token lama, raw sekali kirim, revoke via maintenance, test expiry. |
| BB-007 body limits | DONE | Content-Length hilang 411/non-digit/negatif 400, Transfer-Encoding 400, 413 batas, timeout socket, upload temp cleanup. |
| BB-008 file validation | DONE | Signature+decode PDF/PNG/JPEG/GIF/WEBP/BMP/TIFF, page bomb 100, image bomb 40MP, extension mismatch, text decode; test_security. |
| BB-009 versioned transactional upload | DONE | document_versions + sha256 + version + uploader + timestamp, temp→fsync→rename, no overwrite, cleanup; test v1/v2. |
| BB-010 encryption at rest | DONE | `BBENC1` HMAC-SHA256 stream + encrypt-then-MAC; prod/staging wajib key; file upload terenkripsi diuji; backup + restore test; rotasi key di runbook. |
| BB-011 append-only audit | DONE | `audit_log` hash chain, `audit_append` semua aksi sensitif (before/after/actor/role/reason), finding_reviews append-only + `review_history`, `/api/audit/verify` deteksi tamper. |
| BB-012 fail-closed gate | DONE | `_compliance_gate` blocker terstruktur (unknown HS, rule unverified/provenance/effective, missing/unreadable doc, open finding, low OCR confidence, classification pending, evidence), waiver role/reason/expiry/evidence, semua stage route via gate. |
| BB-013 evidence state machine | DONE | advance/dispatch target gate; evidence in_transit/customs/clearance; Released butuh clearance evidence + role system_admin/compliance_reviewer; evidence punya actor/source/ref/timestamp/verified; test_security. |
| BB-014 rule version/hash reset | DONE | content_hash/version/rule_history, materi berubah reset broker-verified, import identik idempotent, rollback old history preserved; test_rules. |
| BB-015 permit registry | DONE | `PERMIT_REGISTRY`, unknown permit ditolak, test_security; setiap permit di checklist + source/version rule. |
| BB-016 broker auth tied | DONE | Prod POST review wajib role broker_reviewer/system_admin + CSRF, org check, reviewer dari identitas login, audit; `/api/shipments/{id}/assign` + enforcement broker hanya shipment ditugaskan (list/detail/review), re-review/classification pending memblokir gate; UI assign belum ada. |
| BB-017 org isolation/RBAC | DONE | org_id di shipment/token/session/partner/comments/export/list; lintas org 403; read_only mutasi 403; test_security. |

## Part B — BB-018..BB-029

| ID | Status | Bukti / catatan |
|---|---|---|
| BB-018 conditional requirement engine | DONE (inti) | `_evaluate_requirements` deterministik (base+permit+conditional kayu/fumigasi, DDP/DAP/PIB), provenance source/effective_date/rule_version, status required/conditional/not_applicable/unknown, alasan tampil di UI docs, PATCH shipment memicu re-evaluasi; test_features. |
| BB-019 rule registry | DONE | version/content_hash/effective dates/source/verifier check (provenance blocker), history as-of endpoint `/api/rules/{hs}/as-of`, coverage gap endpoint, rule kedaluwarsa/belum berlaku memblokir; test_features. |
| BB-020 HS classification workflow | DONE (inti) | `hs_classifications` history append; attributes+evidence wajib; confidence <0.85 → manual_review, selalu candidate sampai confirm reviewer; confirm mengubah HS + re-evaluasi requirement; riwayat di detail/UI; test_features. |
| BB-021 regulatory update queue | DONE | `regulatory_updates` pending/rejected/approved, diff lama-baru, affected_shipments count, approve hanya compliance_reviewer/system_admin, aktivasi via `_apply_rule_change` (version+history+reset verifikasi), old rule as-of tetap tersedia; test_features. |
| BB-022 OCR provenance | DONE (inti) | `_provenance` per field (page, confidence, bbox, extractor), confidence tersimpan di extract_meta; low confidence <0.60 memblokir gate sampai override; override manual simpan original+actor di `field_overrides`; bbox highlight renderer UI sudah ada (modal preview PDF/gambar + overlay box dari metadata provenance; endpoint GET `/api/shipments/{id}/docs/{doc_key}/preview`). |
| BB-023 OCR partial | DONE | 3/10 pages → status `partial`, pages_processed/pages_total/partial di extract_meta, gate memblokir partial, badge UI, error OCR tidak dipalsukan sukses; test_smoke/features. |
| BB-024 hybrid extraction + human validation | DONE (inti) | `_parse_line_items` invoice multi-item, provenance per field, konflik antar dokumen = finding, override manual + approval gate (model/OCR tidak auto-verify), `_provenance`/`_extraction`; accuracy per field diukur di benchmark & test (dashboard menampilkan tabel `field_metrics` dari `/api/analytics`: extracted, overrides, override_rate, avg_confidence, low_confidence_rate, accuracy_proxy=1-override_rate; proxy bukan ground truth). |
| BB-025 Decimal/currency | DONE | Decimal untuk total/compare, currency eksplisit shipment & invoice, tidak ada asumsi USD, raw vs normalized disimpan, `exchange_rates` table/endpoint dengan source+effective_at dan dipakai rekonsiliasi; test_features. |
| BB-026 locale parsing | DONE (inti) | `_raw` string asli dipertahankan, `_parser.number_locale` intl/id, format ambigu → finding warn + blokir gate; test format ambigu. |
| BB-027 strict qty/value | DONE | `_strict_positive_int` tolak 0/negatif/desimal/NaN/bool, `_strict_money` tolak NaN/Inf/negatif/format invalid dengan pesan field; test_smoke/fitur. |
| BB-028 readiness terpisah | DONE | `readiness_detail` collection/extraction/validation/approval; upload tidak otomatis menaikkan validation/approval; partial/failed/pending tidak dihitung clear; requirement engine menentukan gate; test_security/smoke. |
| BB-029 name/port matching | DONE | exact/canonical vs approved alias (`entity_aliases` + endpoint) vs fuzzy candidate (Jaccard score+alasan jadi warning review), bukan auto-pass token overlap; test_features. |

## Part B — BB-030..BB-045

| ID | Status | Bukti / catatan |
|---|---|---|
| BB-030 background OCR queue | DONE (sync fallback dev) | Tabel `ocr_jobs`, worker thread, status queued/running/done/failed, retry max 3, dedup job queued, backpressure MAX_OCR_QUEUE 503, upload tidak menunggu di production (`SYNC_EXTRACT=0`), monitor `/api/jobs` & `/api/shipments/{id}/jobs`, test async poll di test_features. |
| BB-031 migration/backup/scale | DONE | `schema_migrations`, migrasi idempoten init_db, `app/backup_db.py` online backup+integrity, `app/test_restore.py`, threshold PostgreSQL di runbook. |
| BB-032 rate limiter multi-instance | DONE (DB-backed) | Tabel `rate_limit_events`, limit per bucket auth/upload/write, trusted proxy `X-Forwarded-For` hanya dari proxy tepercaya, monitoring blocked di `/api/metrics`; test_load 429 terkendali. Redis untuk skala besar dicatat di runbook. |
| BB-033 structured logging/error | DONE | JSON log ke file (`BOXBRIDGE_LOG_FILE` default boxbridge.log), redaksi field sensitif & path token `<redacted>`, X-Request-Id, error 500 generik+request_id, latency/error metrics `/api/metrics`; test_security/logic. |
| BB-034 API contract | DONE | `docs/plan/openapi.yaml` lengkap endpoint baru, `app/test_contract.py` di CI, error schema `{error}`, pagination konsisten, list tanpa token; test_contract. |
| BB-035 transaction/concurrency | DONE | optimistic lock `version` + `If-Match` 409, update stage WHERE stage, upload transaksi+cleanup, idempotency key create, audit event transaksional; test_features PATCH 409; import BEGIN IMMEDIATE. |
| BB-036 pagination/filter/perf | DONE | limit max 200 default 100, offset, total, filter data_origin tenant-scoped, index shipments/audit/reviews/comments/ocr; stable order id desc; test_contract/test_load. |
| BB-037 retention/deletion/export/privacy | DONE (proses) | delete shipment role+audit, soft delete comment, export role/tenant-scoped, `/api/maintenance/purge` expired token/demo, runbook retensi & backup expiry; test_features purge; scheduler retensi otomatis belum ada (cron didokumentasikan). |
| BB-038 Docker hardening | DONE (belum build lokal) | non-root uid 10001, `requirements.lock`, demo off, CI docker build + trivy scan; build lokal tidak tersedia (Docker tidak terpasang) — jujur. |
| BB-039 Render prod/staging | DONE (config) | `render.yaml` production + staging, demo off, `/healthz`, secrets sync:false, disk persisten; belum deploy nyata (tidak ada akses Render). |
| BB-040 CI security | DONE | test lengkap (smoke/rules/security/features/contract/restore/load/e2e), bandit, pip-audit, docker+trivy, Actions pinned SHA, permissions read, bot workflow pinned + scope minimal. |
| BB-041 security regression suite | DONE | `app/test_security.py` semua P0 finding + expiry/tamper/CSRF/RBAC/upload/gate; CI failure menghentikan merge. |
| BB-042 browser E2E/a11y | DONE | `app/test_e2e.py` Playwright (Edge lokal/Chromium CI): create shipment, upload, comment, keyboard row Enter, mobile overflow, label check, prod login error alert; CI job e2e. |
| BB-043 load test/resource limit | DONE (ringan) | `app/test_load.py`: 80 request paralel 8 worker, latency, rate limit bucket 429, server tetap responsif, metrics; memory growth jangka panjang belum diuji (catat). |
| BB-044 secret management/rotation | DONE (proses+uji) | tidak ada secret di repo, runbook rotasi, test_restore memverifikasi cookie lama invalid setelah rotasi `SECRET_KEY`; KMS/HSM eksternal belum. |
| BB-045 backup/restore/DR runbook | DONE | `docs/plan/runbook.md` (jadwal backup, RPO/RTO, restore langkah, rotasi), `app/test_restore.py` lulus; cron aktual belum diaktifkan di host (butuh deploy). |

## Part B — BB-046..BB-053

| ID | Status | Bukti / catatan |
|---|---|---|
| BB-046 aksesibilitas/konsistensi form | DONE (inti) | label terhubung (`for`/id + `associateLabels`), login/new/detail/review/upload, keyboard row Enter/Space, toast error role alert, mobile viewport test e2e, textarea komentar label. Audit kontras/ARIA lanjutan belum menyeluruh. |
| BB-047 modularisasi frontend | DONE (inti) | `static/api.js` modul API/CSRF/auth terpisah, `app.js` views, `i18n.js`; tidak rewrite framework; test e2e+node check; views masih satu file app.js (pemecahan view lebih lanjut belum). |
| BB-048 exception/remediation | DONE | `remediation_tasks` assignee/status/due, resolve wajib evidence+reason, auto reopen bila data berubah (version berubah), SLA overdue endpoint, test_features. |
| BB-049 deadline/notifications | DONE (outbox) | `workflow_deadlines` per org/stage, `shipment_deadlines`, notifikasi dedup_key UNIQUE, status pending/sent/failed, retry, worker `app/notify_worker.py` outbox tanpa token/dokumen, test_features; pengiriman email/WA nyata belum (outbox file). |
| BB-050 partner profiles | DONE | `partners` org-scoped kind/name/canonical/attrs/verified provenance, duplicate detection tanpa auto-merge, verify role+source, CRUD/update, audit; test_features. |
| BB-051 external tracking | DONE (ingest) | `tracking_events` dedup_hash duplicate tidak menggandakan, provider+external_id, verified=0 (tidak auto clearance), `tracking_provider_errors` + tampil di detail/UI, test_features; koneksi API provider nyata belum ada (ingest webhook/manual). |
| BB-052 analytics verified-only | DONE | `/api/analytics?data_origin=` reproducible + definitions metrics-v1, demo excluded default, `verified_evidence`, `docs/plan/metrics.md`, test_features. |
| BB-053 comments collaboration | DONE | `comments` org-scoped shipment, create/edit/soft delete, audit before/after, tanpa upload attachment (tidak ada bypass validasi file), UI komentar + test_features/e2e. |

## P2/P3 — BB-054..BB-060 (BLOCKED/EXTERNAL, tidak difake)

| ID | Status | Catatan |
|---|---|---|
| BB-054 pilot shipment nyata | BLOCKED/EXTERNAL | Butuh pilot agreement + shipment + evidence nyata; lihat `docs/plan/external-evidence-tracker.md`. |
| BB-055 validasi OCR corpus nyata | BLOCKED/EXTERNAL | Butuh labeled corpus teranonimkan; tracker tersedia. |
| BB-056 wawancara pengguna | BLOCKED/EXTERNAL | Butuh catatan wawancara nyata; tracker tersedia. |
| BB-057 broker partner/LOI/rule | BLOCKED/EXTERNAL | Butuh partner nyata + verifikasi rule; tracker tersedia. |
| BB-058 unit economics | BLOCKED/EXTERNAL | Butuh data biaya/revenue; tracker tersedia. |
| BB-059 submission evidence | IN PROGRESS (dokumen teknis) | `docs/submission/README.md` sudah menyatakan status jujur + synthetic demo; placeholder tim tetap butuh owner. |
| BB-060 product metrics/release/support | PARTIAL (proses siap) | `docs/plan/metrics.md`, `docs/plan/release-criteria.md`, `docs/plan/external-evidence-tracker.md`; bukti pilot eksternal belum. |

## Verifikasi dijalankan (ronde 2)

- `python -X utf8 app/test_smoke.py` → SMOKE OK / DEMO SEED OK / OCR IMAGE OK / REVIEW OK / REVIEW MIGRATION OK
- `python -X utf8 app/test_rules.py` → RULES TESTS OK
- `python -X utf8 app/test_security.py` → SECURITY TESTS OK
- `python -X utf8 app/test_features.py` → FEATURES TESTS OK (termasuk async OCR queue + notify worker)
- `python -X utf8 app/test_contract.py` → CONTRACT TESTS OK
- `python -X utf8 app/test_restore.py` → RESTORE OK (backup/restore + rotasi secret)
- `python -X utf8 app/test_load.py` → LOAD TESTS OK
- `python -X utf8 app/test_e2e.py` → E2E DEV/a11y OK / E2E PROD LOGIN OK
- `node --check app/static/api.js` + `app.js` → OK


## Ronde 3 ? Kelengkapan website publik & halaman akun (2026-12-31)

- Halaman publik tanpa login: `#/about`, `#/help`, `#/privacy`, `#/terms`, `#/contact` (trilingual ID/EN/ZH, konten di `app/static/pages.js`); root produksi tetap menampilkan login (`test_e2e`).
- Halaman terautentikasi: `#/profile` (profil+preferensi, API `GET/PUT /api/profile`, tabel `user_profiles`), `#/team` (`GET /api/roles` matriks RBAC), `#/search` (`GET /api/search?q=`, shipment+partner+aturan HS, wildcard `%`/`_` di-escape), `#/notifications` (outbox + retry), `#/partners` (tambah/verifikasi/duplikat), dan halaman 404.
- Header: menu Partners/Notifikasi/Bantuan, akun+logout (cookie dibersihkan, CSRF di-reset), nav wrap mobile (overflow 390px = 0). Footer legal links. Semua label baru diterjemahkan ID/EN/ZH.
- Bukti: `python -X utf8 app/test_website.py` ? WEBSITE TESTS OK; `python -X utf8 app/test_e2e.py` ? E2E DEV/a11y OK + E2E PROD LOGIN OK; seluruh suite lama PASS.


## Ronde 4 ? Login page, map tracker, aturan lebih lengkap (2027-01-01)

- Halaman login `#/login` yang dedikasi (form token + toggle tampil token, demo notice, signed-in notice, link publik) dan `/api/auth/me` mengembalikan `env`/`demo_enabled`/`via`; login tetap via cookie HttpOnly + CSRF.
- Map tracker publik `#/track`: cari berdasarkan nomor ref, endpoint publik `GET /api/track?ref=` (hanya ref, rute, stage, event; tanpa buyer/supplier/token/PII), peta rute SVG inline (fallback offline) + tombol peta interaktif OpenStreetMap/Leaflet yang dimuat on-demand, timeline tracking event atau fallback tahap shipment. Tombol "Lacak Paket" ditambahkan di detail shipment; seed demo punya tracking event contoh.
- Aturan HS diperluas dari 12 -> 24 kode (tekstil, mainan, elektronik/SDPPI, plastik, keramik, kopi/teh/minuman, beras) + permit `SDPPI`; requirement kondisional v2: asuransi kargo untuk CIF/CIP dan UN38.3/MSDS untuk baterai lithium. Halaman `#/rules` menampilkan katalog aturan, izin, dokumen wajib, catatan, status verifikasi, bisa difilter.
- Demo seed s1 (CIF) kini mengunggah dokumen kondisional asuransi; `test_smoke` parsed 8. Bukti: `test_website.py` WEBSITE TESTS OK, `test_rules.py` RULES TESTS OK, `test_smoke.py` PASS, `test_e2e.py` E2E DEV/a11y + PROD LOGIN OK, seluruh suite lain PASS.


## Ronde 5 — Audit kualitas web & perbaikan temuan (2027-01-01)

- CSP sebelumnya memblokir peta interaktif (Leaflet CDN + tile OSM). Leaflet 1.9.4 sekarang di-vendor di `app/static/vendor/`, CSP diperluas hanya untuk tile OpenStreetMap, ditambah `base-uri`, `form-action`, `Permissions-Policy`, dan HSTS saat HTTPS. E2E mengklik muat peta dan memverifikasi `.leaflet-container`.
- Aset publik: `favicon.svg` (plus fallback `/favicon.ico`), `robots.txt`, meta description/OG/theme-color; static server mengembalikan 404 untuk aset berekstensi yang hilang (sebelumnya `/favicon.ico` dan file hilang dibalas 200 HTML). Tipe konten `.txt/.json/.webmanifest/.png/.jpg/.webp/.woff2` ditambahkan.
- UI/a11y: skip link, `aria-current` pada nav aktif, demo banner di dalam aplikasi, heading login tidak lagi ganda (h1+h1), perbaikan encoding karakter Mandarin yang sebelumnya rusak menjadi `?` pada UI tambahan.
- Race navigasi: router memakai sequence token; view async lama tidak lagi menimpa halaman baru setelah navigasi cepat (dibuktikan E2E detail -> halaman publik).
- Privasi tracker: `/api/track` sekarang case-insensitive dan tidak lagi mengembalikan `payload_json` mentah; hanya `location/port` yang sudah disanitasi.
- Katalog aturan menampilkan 4 aturan kondisional otomatis. Semua test PASS (smoke/rules/security/features/contract/restore/load/website/simulation/e2e) + node check + py_compile.


## Ronde 6 — Demo center, user management, tracker webhook, SEO statis, notifikasi channel (2027-01-02)

- Halaman `#/demo` (Pusat Demo & Simulasi): status demo + storage (ephemeral/persistent), counts, channels, simulator `advance/complete/track_event/notify` via `POST /api/demo/simulate` (hanya `BOXBRIDGE_DEMO=1`), outbox viewer `GET /api/demo/outbox`, tabel gap dan panduan langkah.
- User management UI di `#/team`: list/create user, rotasi token, toggle 2FA TOTP, aktif/nonaktif; backend `app_users`, `/api/users*`, login OTP. Non-admin hanya lihat matriks peran + catatan admin.
- Tracker: endpoint webhook publik `POST /api/tracking/webhook` dengan shared secret + dedup + `verified=1`, didokumentasikan untuk integrasi API kurir/GPS nyata. Simulasi lokal tetap tersedia.
- Notifikasi: `notify_worker.py` mendukung channel email SMTP dan WhatsApp Cloud API selain outbox JSONL.
- SEO: halaman statis `/about`, `/help`, `/privacy`, `/terms`, `/contact`, `/sitemap.xml`, `robots.txt` Sitemap; hash route tetap untuk aplikasi.
- Keputusan owner yang belum diambil: persistence data Render free (butuh disk berbayar / DB eksternal) dan enforcement login di live (butuh production env + token). Tetap demo publik sampai owner memutuskan.
- Bukti: `python -X utf8 app/test_demo.py` → DEMO TESTS OK; `app/test_website.py` → WEBSITE TESTS OK; E2E `test_demo_flow` → E2E DEMO FLOW OK; suite lama PASS; CI menambahkan test_demo + node check admin_demo.js.

## Ronde 7 — Deep Audit 2027-01-02

Implementasi P0 (DA-001..DA-015, DA-043) dan sebagian P1 (DA-016..DA-022, DA-027, DA-029..DA-033) selesai; status per item dan sisa eksternal ada di `docs/plan/audit-2027-01-02-response.md`. Test baru `app/test_audit.py` masuk CI. Yang masih butuh owner: persistent disk/production auth Render, kredensial kanal notifikasi, sumber regulasi resmi + reviewer, data pilot/OCR nyata.
