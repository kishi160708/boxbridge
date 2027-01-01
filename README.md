# Boxbridge

Pre-shipment compliance and live clearance tracker for regulated goods imported from China into Indonesia.

Entered in **Track 3 — Cross-border Innovation Main Track** at HIYEP *Sail From Hangzhou 2026 Global Youth Cross-Border E-Commerce Entrepreneurship and Innovation Competition*.

> **Status:** prototype. The HS rules in this repository are reference examples, not legal advice. Every rule must be verified by a broker/PPJK before production use.

## Repository contents

```
app/                        Working MVP (Python stdlib + SQLite + static SPA)
  server.py                 JSON API, audit v2, broker review, SQLite
  rule_admin.py             CLI: verify/unverify/list/show HS rule provenance
  import_rules.py           CLI: validated, atomic CSV import of HS rules
  make_seed_assets.py       Regenerates the scanned demo invoice PDF
  seed_assets/              invoice_scan_demo.pdf (image-only OCR demo asset)
  test_smoke.py             End-to-end HTTP + OCR + demo seed + review tests
  test_rules.py             Rule-admin / CSV-import tests on an isolated DB
docs/competition/           Competition info: overview, Track 3, rubric, schedule, deck extract
  Boxbridge-Pitch-Deck.pdf
docs/research/              Competitors, Indonesian import regulation, tools & stack, OCR benchmark
docs/plan/                  Architecture, API reference, deployment, security, roadmap, workflow, action plan, business plan, pilot kit
docs/plan/pilot-kit/        Outreach, broker interview, LOI, evidence map, lead tracker
docs/submission/            Submission pack: business plan v0.2, pitch deck v2, scripts, Q&A, one-pagers, ROI calculator, screenshots
tools/                      Reproducible local OCR benchmark script
.opencode/skills/           Project skills for agents
```

## Features implemented

- Public website pages (About, Help, Privacy, Terms, Contact) and authenticated profile, roles/team, global search, notifications, and partners pages; trilingual ID/EN/ZH; account menu + logout and 404 page.
- Dedicated login page (`#/login`), public package tracker with route map (`#/track`, `/api/track`), rules catalog (`#/rules`), 24 HS rules, conditional cargo insurance and lithium-battery UN38.3/MSDS rules.
- Hardened web shell: CSP-safe vendored Leaflet map, favicon/robots/meta/OG, skip link, `aria-current`, demo-mode banner, async navigation race guard, sanitized public tracking events, 404 for missing static assets.

- **Pre-check** — HS code, product, qty, value, origin/destination, incoterm. The 12 reference rules map HS codes to permit types (BPOM-NA, BPOM-ML, Kemenkes Alkes, SNI, Halal, Karantina, LARTAS) and generate the required-document checklist plus automatic issues. Unknown HS codes are flagged, never guessed. Every rule carries `verification_status` (`unverified` / `broker-verified`), `verified_by`, `verified_at`, and `source`, shown as a badge in the UI.
- **Factory magic link** — login-free upload page (`#/upload/<token>`) stores real files under `uploads/<token>/` and updates the buyer dashboard. File names are sanitized, uploads are capped at 10 MB, and path traversal is blocked.
- **Audit v2 (deterministic parser + local OCR)** — on upload and lazily on detail read:
  - Text extraction: PyMuPDF (optional `pypdf` fallback) for digital PDFs; text/CSV/MD/JSON decode as UTF-8 then GB18030 for Mandarin; image-only PDFs and images (PNG/JPG/BMP/TIFF/WebP) use local RapidOCR (max 3 pages, 160 DPI). Statuses: `ok`, `ocr`, `scanned`, `failed`, `unsupported`.
  - Parsed fields (English/Indonesian/Mandarin labels): `invoice_no`, `consignee`, `seller`, `hs_codes[]`, `total` + `currency`, `qty` + `qty_unit`, `gross_weight_kg`, `packages`, `net_weight_kg`, `port_of_loading`, `port_of_discharge`, `vessel`, `incoterm` (FOB/CIF/FCA/EXW/DDP).
  - Checks: HS code mismatch (`error`), invoice total vs qty × unit value in USD (`warn`, 2% tolerance; non-USD `info` manual check), document qty vs shipment qty (`warn`), consignee vs buyer (`warn`), invoice qty ↔ packing list qty (`warn`), packing list ↔ B/L gross weight (`warn`, 2%), packing list ↔ B/L package count (`warn`), B/L port of loading vs origin and port of discharge vs destination (`warn`), B/L shipper vs invoice seller (`warn`), duplicate `invoice_no` across shipments (`warn`), unreadable documents (`info` "perlu OCR"). Unreadable docs are marked, never guessed.
- **Clean Dispatch + stage gates** — Clean Dispatch and the first two stage advances are blocked unless every required document is received and audit findings contain no `error` level; warnings and info do not block.
- **Tracker and activity log** — 6 stages (`Pre-Check → Documents Verified → Permits Filed → In Transit → Customs & Duties → Released`) plus event history.
- **Board review workflow (`#/review/<review_token>`)** — a dedicated broker/PPJK link with its own token, distinct from the upload token and report share token. Reviewers see shipment summary, pre-check issues and audit findings, then record `confirm` / `dismiss` / `override` with reviewer name and optional note per finding. Reviews are upserted in `finding_reviews`, logged as `broker` events, and update `reviewed_by` / `reviewed_at`. The shipment detail page shows a review-link card (copy/open) and last review metadata. Legacy SQLite databases are migrated automatically (new columns, unique index, token backfill, `finding_reviews` table).
- **Printable audit report** — `#/report/<share_token>` (token separate from upload token) renders shipment summary, checklist, pre-check + audit findings, pilot evidence when present, and Print / Save PDF via browser print CSS, plus WhatsApp share. The page has no upload control, but the report API response currently still includes the upload `token` (see [security.md](docs/plan/security.md), finding S-1); do not treat the report link as read-only at the API level until fixed.
- **Pilot evidence and metrics** — pilot form per shipment (partner, manual vs Boxbridge minutes, source, willingness to pay, partner status, notes), dashboard totals, and `GET /api/export/pilot.csv` with `minutes_saved` and pilot columns.
- **Rule provenance administration** — `app/rule_admin.py` (`list`, `show`, `verify`, `unverify`) keeps an append-only `rule_verifications` audit trail; `app/import_rules.py` validates a whole CSV before touching the DB, imports atomically, never writes `broker-verified`, and preserves existing broker verification metadata on conflict.
- **Demo seed with scanned OCR invoice** — on an empty database with `BOXBRIDGE_DEMO=1` (default), the server seeds one clean shipment (7/7 docs, stage 1, demo pilot data) and one cosmetics shipment whose invoice is an image-only scanned PDF (`app/seed_assets/invoice_scan_demo.pdf`) read by local OCR, producing two quantity discrepancies while five required documents stay missing.
- **Trilingual UI** — Indonesian / English / Simplified Chinese (`ID · EN · 中文`) including review screens and server messages.
- **CI** — GitHub Actions runs `test_smoke.py` and `test_rules.py` on Python 3.12 after installing `pymupdf` and `rapidocr-onnxruntime==1.2.3` plus `libgl1`.

## Run the MVP

```powershell
pip install pymupdf rapidocr-onnxruntime
cd app
python server.py
# open http://127.0.0.1:8791   (change port: set BOXBRIDGE_PORT=xxxx)
```

Run from the repository root instead: `python -X utf8 app/server.py`.

End-to-end tests (from the repository root):

```powershell
pip install pymupdf rapidocr-onnxruntime
python -X utf8 app/test_smoke.py
# SMOKE OK ... / DEMO SEED OK / OCR IMAGE OK / REVIEW OK / REVIEW MIGRATION OK
python -X utf8 app/test_rules.py
# RULES TESTS OK
```

`test_smoke.py` starts isolated servers on temp DBs; `test_rules.py` runs the two CLIs against a temporary database.

## Documentation index

**Product and MVP**

- [MVP README: usage, endpoints, CLIs, tests, limitations](app/README.md)
- [Architecture](docs/plan/architecture.md) — current design, audit v2, review flow, rule verification, demo seed, target architecture
- [API reference](docs/plan/api-reference.md) — every HTTP endpoint, bodies, responses, errors, tokens
- [Deployment guide](docs/plan/deployment.md) — local, LAN/demo, Docker, Render, Procfile
- [Security checklist and limitations](docs/plan/security.md) — what exists today, what is missing, pre-public hardening list
- [Workflow SOP](docs/plan/workflow.md)
- [Roadmap and status](docs/plan/roadmap.md)
- [Action plan and next priorities](docs/plan/action-plan.md)

**Competition**

- [Competition overview and schedule contradictions](docs/competition/overview.md) — **read this before registering**
- [Competition site verification, 27 Dec 2026](docs/competition/site-verification-2026-12-27.md)
- [Track 3](docs/competition/track-3.md)
- [Rubric and evidence plan](docs/competition/rubric-and-schedule.md)
- [Pitch deck extract](docs/competition/deck-extract.md)

**Submission pack (HIYEP Track 3)**

- [Submission pack index: readiness, upload checklist, rubric map, placeholders, 7-day sequence](docs/submission/README.md)
- [Business plan v0.2 PDF](docs/submission/Boxbridge-Business-Plan-v0.2.pdf) (23 pages, 895.4 KiB; team roster placeholders) + [Markdown source](docs/submission/Boxbridge-Business-Plan-v0.2.md)
- [Pitch deck v2 PDF](docs/submission/Boxbridge-Pitch-Deck-v2.pdf) (14 slides, 1.28 MiB; team slide placeholders)
- [5-minute pitch script](docs/submission/pitch-script-5min.md) · [Judge Q&A bank, 15 questions](docs/submission/qa-bank.md) · [Demo video script](docs/submission/demo-video-script.md) (video not recorded)
- One-pagers: [English PDF](docs/submission/one-pager.en.pdf) · [中文 PDF](docs/submission/one-pager.zh.pdf) · [bilingual HTML](docs/submission/one-pager.html) — contact fields need owner input
- [ROI / payback calculator (bilingual HTML, self-contained)](docs/submission/roi-calculator.html)
- [Screenshot index and captions](docs/submission/assets/README.txt) — 8 PNGs from the synthetic demo seed: [dashboard](docs/submission/assets/01-dashboard.png), [clean shipment](docs/submission/assets/02-shipment-clean.png), [OCR findings](docs/submission/assets/03-shipment-ocr-findings.png), [factory upload](docs/submission/assets/04-factory-upload.png), [broker review](docs/submission/assets/05-broker-review.png), [audit report](docs/submission/assets/06-audit-report.png), [new pre-check](docs/submission/assets/07-new-precheck.png), [trilingual ZH](docs/submission/assets/08-trilingual-zh.png)

Every upload file in `docs/submission/` is under the Applicant Panel's 5 MB per-file limit; team and contact placeholders must be filled before final submission.

**Research**

- [Competitors: JARVIS, Fr8co, DeltaSoft, Trademo, Zonos, and others](docs/research/competitors.md)
- [Indonesian import compliance](docs/research/indonesia-import-compliance.md)
- [Tools, document AI extraction, tech stack](docs/research/tools-and-stack.md)
- [OCR benchmark on synthetic documents, 27 Dec 2026](docs/research/ocr-benchmark-2026-12-27.md) — synthetic samples only; not a real-document accuracy claim; reproducible via `tools/benchmark_ocr.py`

**Business and pilot**

- [Business plan v0.2 (English, 27 Dec 2026)](docs/plan/business-plan.md) + [three-scenario financial model](docs/plan/model.py) (run: `python docs/plan/model.py`)
- [Pilot offer, one page](docs/plan/pilot-offer.md)
- [Pilot kit: outreach, broker interview, LOI, lead tracker, evidence map](docs/plan/pilot-kit/README.md)

**Submission assets that exist now**

- [ROI / payback calculator (bilingual HTML, self-contained)](docs/submission/roi-calculator.html)
- [Screenshot index and captions](docs/submission/assets/README.txt)
- Screenshots: [dashboard](docs/submission/assets/01-dashboard.png), [clean shipment](docs/submission/assets/02-shipment-clean.png), [OCR findings](docs/submission/assets/03-shipment-ocr-findings.png), [factory upload](docs/submission/assets/04-factory-upload.png), [broker review](docs/submission/assets/05-broker-review.png), [audit report](docs/submission/assets/06-audit-report.png), [new pre-check](docs/submission/assets/07-new-precheck.png), [trilingual ZH](docs/submission/assets/08-trilingual-zh.png)

Still not present in this repository: a recorded demo video (only the [script](docs/submission/demo-video-script.md) exists), real pilot data, a broker LOI, CVs or broker-verified rules. Do not link them until they exist.

## Aturan kolaborasi (repo publik semi-private)

Repo ini publik supaya orang yang dikirimi link bisa membaca, tetapi:

- Hanya owner dan kolaborator yang diundang yang bisa push.
- Branch `main` dilindungi: perubahan dari kolaborator masuk lewat Pull Request + review owner.
- Jangan tulis kredensial, kunci API, data pribadi, atau dokumen klien nyata di repo ini.
- Jangan tambahkan deskripsi/topik repo agar tidak muncul di pencarian GitHub (tidak bisa 100% mencegah indeks mesin pencari; jangan taruh hal yang benar-benar rahasia).

Untuk memberi akses tulis: owner mengundang username GitHub sebagai collaborator dengan permission `Write` lewat Settings → Collaborators, atau:

```powershell
gh api -X PUT repos/kishi160708/boxbridge/collaborators/<username> -f permission=push
```

## Lisensi

Belum ada lisensi open source. Semua hak dipegang owner proyek; jangan mendistribusikan ulang tanpa izin.

## Demo center, user management & integrations (2027-01-02)

- **Demo Center `#/demo`**: status mode demo/penyimpanan, penghitung data, channel notifikasi, simulator shipment (advance / complete / track_event / notify) yang menulis event tracker + notifikasi, daftar gap dan keputusan lanjut, serta penampil outbox notifikasi (`GET /api/demo/outbox`).
- **User management `#/team`**: admin (`system_admin`) bisa membuat user aplikasi (token sekali tampil, disimpan hash), rotasi token, aktif/nonaktif, dan mengaktifkan 2FA TOTP (secret + otpauth URI). Login memeriksa token env lalu user DB; 2FA wajib saat aktif. Tabel `app_users`, endpoint `/api/users`, `/api/users/<id>/rotate|2fa|active`; login menerima `otp`.
- **Tracker webhook**: `POST /api/tracking/webhook` (header `X-Boxbridge-Secret` atau Bearer, env `BOXBRIDGE_TRACKING_WEBHOOK_SECRET`; 503 bila belum diset) untuk event kurir/GPS nyata, dedup, `verified=1`. Tracker demo memakai provider `demo-sim`.
- **Notifikasi**: `app/notify_worker.py --channel outbox|email|whatsapp|auto`; SMTP (`BOXBRIDGE_SMTP_*`) dan WhatsApp Cloud API (`BOXBRIDGE_WHATSAPP_TOKEN/PHONE_ID`) opsional; default tetap outbox JSONL.
- **SEO halaman publik**: halaman statis `/about`, `/help`, `/privacy`, `/terms`, `/contact` + `/sitemap.xml` dan `robots.txt` dengan Sitemap.
- **Keputusan yang masih butuh owner**: Render free tidak punya persistent disk dan service live sengaja mode demo publik (auto-login system_admin, data `/tmp` hilang saat redeploy). Untuk produksi: upgrade plan Render + disk persisten atau DB eksternal, set `BOXBRIDGE_ENV=production`, `BOXBRIDGE_DEMO=0`, `BOXBRIDGE_ROLE_TOKENS`, `BOXBRIDGE_SECRET_KEY`, `BOXBRIDGE_ENCRYPTION_KEY`, lalu set secret webhook/SMTP/WhatsApp bila dipakai.

### Deep audit hardening (2027-01-02)

- Demo publik sekarang berjalan sebagai `demo_operator` (org `demo`, data `data_origin=demo`), bukan `system_admin`; aksi admin butuh token `system_admin`/`platform_admin`.
- Sesi tervalidasi versi (revoke on rotate/deactivate/2FA), 2FA TOTP terenkripsi + recovery codes, token tracking publik opaque (tombol **Lacak** di detail membuat token `trk_...`), webhook tracking HMAC+timestamp+nonce, outbox demo bebas PII.
- Endpoint baru: `POST /api/shipments/{id}/tracking-token`, `GET /api/shipments/{id}/evidence-pack` (ZIP), `GET/POST /api/permits`, `POST /api/users/{id}/role`, `POST /api/users/{id}/2fa/confirm`; `/readyz` kini detail check.
- Worker notifikasi: lease atomik, backoff+jitter, `dead_letter`, in-process via `BOXBRIDGE_NOTIFY_INPROCESS=1`; WhatsApp Graph version/template opsional.
- Test baru: `python -X utf8 app/test_audit.py`; status lengkap: `docs/plan/audit-2027-01-02-response.md`.

### Hardening lanjutan (2027-01-02)

- Kredensial role registry (`bxc_...`, expiry/revoke/scopes/org), dual approval platform_admin untuk perubahan rule global, MFA wajib akun privileged di production, preferensi notifikasi, callback status provider, adapter email HTTPS, watchdog WhatsApp v26.0.
- Requirement kondisional: `coo` umum, `form_e` hanya untuk klaim preferensi ACFTA, `api` mengikuti profil importer (`/api/org-profile`).
- Evidence pack kini ZIP `Boxbridge_Evidence_Pack/` berisi PDF ringkasan + ZIP dokumen + manifest + audit_history + README; permit alerts + remediation; `/api/ops/alerts`; `/readyz` detail.
- Test baru: `python -X utf8 app/test_hardening.py`.
