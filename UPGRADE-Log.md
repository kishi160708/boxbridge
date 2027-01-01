# UPGRADE-Log — Boxbridge

Log append-only ronde upgrade-loop. Format: `[ronde N] prioritas | item | file:baris | bukti`.

[ronde 1] P0 security | Path traversal `doc_key` di upload magic link menulis file di luar folder shipment | app/server.py:_upload (validasi doc_key milik shipment sebelum tulis file) | RED sebelum fix: `python -X utf8 app/test_smoke.py` → AssertionError `escaped__x.pdf` tertulis di temp root (exit 1); GREEN sesudah fix: request 404, 0 file bocor, `SMOKE OK` exit 0.
[ronde 1] P1 logic | Clean Dispatch lolos walau audit dokumen punya temuan level error (HS invoice bentrok) | app/server.py:_dispatch + app/static/app.js (tombol disabled saat ada error audit) | test regresi baru: 7/7 dokumen diterima + 1 error audit → dispatch 400 `Error audit: ...`, stage tetap 0; `python -X utf8 app/test_smoke.py` exit 0.
[ronde 2] P1 logic | `advance` bisa melompati tahap tanpa dokumen lengkap / walau ada error audit | app/server.py:_clean_dispatch_detail + _advance (gate tahap <2 sama dengan Clean Dispatch) | test: advance dgn dokumen kurang → 400 `belum diterima`; dgn 1 error audit → 400 `Error audit`; jalur sukses 0→1→2→3 lolos; `SMOKE OK` exit 0.
[ronde 2] P2 demo credibility | Seed demo menandai 4 dokumen diterima tanpa file → audit status `missing`, demo pertama terlihat rusak | app/server.py:_seed_demo + _demo_doc_text (tulis 7 dokumen contoh `.txt` nyata utk shipment panel surya) | `check_demo_seed()` di test_smoke: seed readiness 100, stage 1, `audit.summary {parsed:7, need_ocr:0, findings:0}`, `DEMO SEED OK` exit 0.
[ronde 3] P1 deliverable lomba | Business plan + model finansial 3 skenario belum ada padahal wajib Stage 2 / rubrik financing | `docs/plan/business-plan.md`, `docs/plan/model.py`, `docs/plan/model.json` | `python -X utf8 docs/plan/model.py --check` exit 0 → tabel konservatif/base/stretch, assert use-of-funds = $50,000, `PLAN FIGURES OK`; draft jujur menandai 0 pelanggan berbayar & klaim deck belum terverifikasi.
[ronde 4] P1 fitur pasar ID–CN | App hanya berbahasa Indonesia; perlu 3 bahasa (Indonesia, English, 简体中文) untuk pengguna China–Indonesia | `app/static/i18n.js` (baru), `app/static/app.js`, `app/static/index.html`, `app/static/style.css`, `app/test_smoke.py` | `node --check` 2 file exit 0; 114 kunci UI lengkap di 3 bahasa (skrip Node: 0 missing); smoke test memuat `/i18n.js` lulus exit 0; Chrome: dashboard/detail/upload/report/new berubah ID↔EN↔ZH, pesan audit & label dokumen ikut diterjemahkan.
[ronde 5] P1 bukti traction (rubrik Actual Data 30) | Metrik pilot manual vs Boxbridge hanya ada di CSV terpisah; tidak tercatat di app / laporan | `app/server.py` (kolom+b migrasi shipments, `_set_pilot`, `POST /api/shipments/<id>/pilot`, kolom CSV, stats `pilot_shipments`/`minutes_saved`, seed demo), `app/static/app.js`, `app/static/i18n.js`, `app/test_smoke.py` | `SMOKE OK` + `DEMO SEED OK` exit 0 (validasi negatif/NaN/status liar → 400; stats pilot 1 & hemat 33 menit); 135 kunci UI × 3 bahasa 0 missing; Chrome ZH: simpan 60→15 menit → ringkasan 45 menit (75%), dashboard 78 menit, laporan ZH/EN memuat Pilot Evidence.
[ronde 6] P1 AI/akurasi | Hanya PDF digital/teks; PDF scan & gambar tak terbaca, dokumen Mandarin gagal diparse, tak ada cek lintas dokumen | app/server.py:495 (IMAGE_EXTS), :536 `_ocr_png_bytes`, :563 `_ocr_pdf`, :581 `_decode_text`, :590 `_extract_text`, :638 `_parse_doc`, :732/:807 `_audit` (lintas dokumen), :500 `_doc_parsed`, :457 `HS_LABEL_RE` (fix false positive: total 9000.00 tidak lagi dianggap HS); app/test_smoke.py:475 `check_ocr_image`; app/static/app.js:213 (badge OCR); app/static/i18n.js:64,152,240 (3 bahasa) | `python -X utf8 app/test_smoke.py` exit 0: `SMOKE OK {docs_received:19, docs_parsed:5, discrepancies_caught:6}`, `DEMO SEED OK`, `OCR IMAGE OK`; PDF scan → status `ocr`; teks Mandarin GB18030 → invoice_no FP-2026-88/qty 10 件/seller 广州美妆实验室; qty invoice 12 vs packing list 10 → 1 temuan baru; regresi 9000.00 → hs_codes tetap `["3304.99.00"]`, live scan bersih 0 temuan + badge "OCR lokal" (Chrome).
[ronde 6] P1 trust/provenance | 12 aturan HS contoh tanpa status verifikasi/sumber → UI bisa disalahartikan sudah divalidasi broker | app/server.py:169, :254, :1057 `_rule_public`; app/static/app.js:176, :315; app/static/i18n.js:65,153,241 | `SMOKE OK` (rule.verification_status == "unverified", source "belum diverifikasi"); badge tampil di preview HS & detail shipment; terjemahan 3 bahasa lolos (node vm).
[ronde 6] P1 deliverable lomba | Belum ada bukti kutipan situs (batas upload 5 MB, aturan tim), belum ada kit pilot & rencana aksi | docs/competition/site-verification-2026-12-27.md, docs/plan/pilot-kit/*, docs/plan/action-plan.md, README.md, docs/plan/roadmap.md | dokumen dibuat; situs diverifikasi 27 Des 2026 dari bundle JS 1.095.583 byte; aturan tim 1–10 + wajib mahasiswa internasional + upload 5 MB tercatat; `git status` bersih setelah commit.
[ronde 7] P0 audit akhir | Semua gerbang uji pra-commit harus hijau tanpa ubah kode | app/test_smoke.py:648, :689, :779, :993; app/test_rules.py:403; docs/plan/model.py:134 | `python -X utf8 app/test_smoke.py` exit 0 (`SMOKE OK`, `DEMO SEED OK`, `OCR IMAGE OK`, `REVIEW OK`, `REVIEW MIGRATION OK`); `python -X utf8 app/test_rules.py` exit 0 (`RULES TESTS OK`); `python -X utf8 docs/plan/model.py --check` exit 0 (`PLAN FIGURES OK`); `node --check app/static/app.js` dan `node --check app/static/i18n.js` exit 0.
[ronde 7] P0 deliverable lomba | Kelengkapan docs/submission diverifikasi (PDF, ukuran, halaman, one-pager, aset) | docs/submission/README.md:5, :15, :18, :28 | Pitch Deck 14 hlm 1,28 MiB; Business Plan 23 hlm 895 KiB; one-pager.en.pdf 116 KiB & one-pager.zh.pdf 355 KiB (<5 MB); 9 berkas wajib ada; 8/8 PNG >10 KB; semua ambang lolos.
[ronde 7] P1 klaim | Angka deck lama dan '99%' tidak boleh muncul sebagai klaim; placeholder tim harus terlihat | docs/submission/Boxbridge-Business-Plan-v0.2.md:84, :430, :434, :560-563; docs/submission/qa-bank.md:4, :12, :60; docs/submission/Boxbridge-Pitch-Deck-v2.html:974, :1026; docs/submission/README.md:5, :71 | grep 74%/6.5B/2,478/17.4% hanya di pernyataan "not used"/Appendix B; teks PDF 99% = 0; placeholder `[...]` eksplisit; 0 nama orang/LOI/pelanggan berbayar dikarang; TODO owner tercantum di README submisi.
[ronde 7] P1 hygiene | Artefak runtime dan secret tidak boleh ikut ter-commit; scratch `.work/` belum tercakup | .gitignore:28 | `git status --short` hanya berisi berkas yang direncanakan; `git status --ignored` → `app/boxbridge.db`, `app/uploads/`, `app/__pycache__/` terabaikan; 0 gambar liar di luar assets; grep `sk-`/`ghp_`/`AKIA`/private key = 0 secret (hanya id HTML `sk-and-use-of-funds`); 0 `.env`/`.pem`/`.key`.
## [ronde 4] 2027-01-01 | login page + map tracker + rules lengkap
- login page: app/static/app.js renderLogin + /api/auth/me env/demo_enabled + CSS; E2E PROD LOGIN OK.
- tracker: app/server.py /api/track + _tracking_route + seed demo tracking events; app/static/pages.js viewTrack/fallbackMapSvg/live map; test_website + E2E DEV OK.
- rules: HS_RULES 12 -> 24 + SDPPI + conditional v2 (insurance CIF/CIP, un383 battery); test_rules RULES TESTS OK, test_smoke SMOKE OK.

## [ronde 5] 2027-01-01 | audit kualitas web: CSP peta, aset hilang, a11y, race navigasi, encoding
- CSP + vendor Leaflet lokal + tile OSM allowlist; test_website + E2E live-map OK.
- static 404 aset hilang + favicon/robots/meta + HSTS/Permissions-Policy; test_website OK.
- nav sequence guard mencegah view async menimpa halaman baru; E2E DEV OK.
- /api/track sanitasi event + case-insensitive; test_website OK.
- fix encoding Mandarin di i18n.js/pages.js + E2E cek bahasa zh.

## [ronde 6] 2027-01-02 | demo center, user management, tracker webhook, SEO statis, notifikasi channel
- app/server.py: tabel app_users + TOTP + login DB/OTP + /api/users*; /api/demo/status|outbox|simulate; /api/tracking/webhook; static clean URLs (/about,/help,/privacy,/terms,/contact) + sitemap.xml.
- app/static/admin_demo.js: halaman #/demo simulator + #/team user management; app/static/app.js login OTP; app/static/api.js login(token,otp); CSS sim/token.
- app/notify_worker.py: channel outbox|email|whatsapp|auto (SMTP env + WhatsApp Cloud API env); default outbox tetap.
- app/static/{about,help,privacy,terms,contact,sitemap}.html + robots.txt Sitemap.
- test_demo.py + CI test_demo + node check; E2E test_demo_flow.
- Bukti: DEMO TESTS OK; WEBSITE TESTS OK; E2E DEV/a11y OK + E2E PROD LOGIN OK + E2E DEMO FLOW OK; smoke/rules/security/features/contract/restore/load/simulation PASS; py_compile OK.

## 2027-01-02 — Deep audit response

- P0: lease/role demo least-privilege, isolasi tenant, session versioning, TOTP terenkripsi + recovery/replay, webhook HMAC+nonce+allowlist, token tracking publik opaque, outbox demo redacted, regulatory global hanya platform_admin, jobs scoped, test multi-tenant.
- P1 sebagian: readyz detail, evidence pack ZIP, registry izin + expiry, classification relabel, worker lease/backoff/dead_letter/in-process, Graph version.
- CI: bandit report artifact, pip-audit requirements.lock, Trivy exit-code 1 + artifact.

## 2027-01-02 — Tahap 2-6 (instruksi lanjutan)

- Worker outbox in-process diaktifkan di Render live (env dashboard, redeploy).
- DA-007 credential registry, DA-011 dual approval, DA-016 MFA prod, DA-019 preferences, DA-020 callbacks, DA-022 HTTPS email, DA-024/025 conditional COO/Form E/API profile, DA-030 PDF evidence pack, DA-031 permit alerts + gate, DA-032 ops alerts, WhatsApp v26.0.
- Test baru `test_hardening.py`; total suite lama tetap lulus.
