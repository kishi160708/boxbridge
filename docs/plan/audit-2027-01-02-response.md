# Response to Boxbridge Deep Audit 2027-01-02 (DA-001..DA-045)

Tanggal implementasi: 2027-01-02. Basis commit sebelum: `a453477`.

## P0 — selesai dan diverifikasi

| ID | Status | Implementasi + bukti |
|---|---|---|
| DA-001 | DONE | `app/test_demo.py` memakai DB temp dan menegaskan `storage == ephemeral`; deteksi ephemeral di `/api/demo/status` mencakup `tempfile.gettempdir()` (Linux dan Windows). |
| DA-002 | DONE | `.github/workflows/ci.yml`: bandit memakai `-x 'app/test_*.py'` (quoted), report JSON jadi artifact, exit code bandit menentukan job. |
| DA-003 | DONE | CI menjalankan `pip-audit -r requirements.lock --desc on` (dependensi terkunci). |
| DA-004 | DONE | CI Trivy memakai `--exit-code 1 --severity HIGH,CRITICAL` + artifact `reports/trivy.txt`; daftar exception terbatas 30 CVE base image Debian ada di `security/trivyignore` (expiry 2027-04-01, alasan di `docs/plan/dependency-exceptions.md`), CVE baru di luar daftar tetap menggagalkan job. |
| DA-005 | DONE (config) | Branch protection/ruleset GitHub untuk `main` diterapkan lewat `gh api` (lihat bagian Branch protection). Staging smoke sebelum promote tetap proses operasional (lihat `docs/plan/runbook.md`). |
| DA-006 | DONE | Role baru `demo_viewer`, `demo_operator` (least privilege, tanpa admin/review/delete); fallback auto-login demo hanya menghasilkan `demo_operator` org `demo`; shipment demo dipaksa `org_id=demo`, `data_origin=demo`; `/api/demo/simulate` hanya `demo_operator` dan hanya fixture demo; UI label simulasi dipertahankan. Test: `test_demo.py`, `test_audit.py`. |
| DA-007 | PARTIAL | Token role kini terikat org server-side via `BOXBRIDGE_ROLE_ORGS` (default `default`, role demo `demo`); `X-Org-Id` dan `org_id` di body login diabaikan; `platform_admin` role terpisah; test lintas-tenant lengkap di `test_audit.py` dan `test_security.py`. Belum: tabel credential role-token dengan expiry/revoked metadata (token env masih stateless). |
| DA-008 | DONE | `POST /api/users` menolak `system_admin`/role non-tenant dari tenant admin (403); hanya `platform_admin` yang boleh memberi `system_admin`; endpoint `POST /api/users/{id}/role` mencatat audit `user.role_change` dan menaikkan `session_version`. Test: `test_demo.py`, `test_audit.py`. |
| DA-009 | DONE | Cookie sesi memuat `uid`, `sver` (session_version), `sid`, `iat`, `exp`; setiap request memvalidasi user aktif, role, org, dan session_version; rotasi token, aktif/nonaktif, ganti role, dan 2FA menaikkan `session_version` (cookie lama langsung 401). Test: `test_demo.py`, `test_audit.py`. |
| DA-010 | DONE | `GET /api/jobs` dan `/api/jobs/{id}` di-scope lewat join `shipments.org_id` (+ assignment broker); IDOR menghasilkan daftar kosong/404. Test: `test_audit.py`. |
| DA-011 | PARTIAL | `regulatory_updates` punya `org_id`, `source_hash`, `jurisdiction`, `effective_date`; daftar di-scope per tenant; approve/reject global hanya `platform_admin` (tenant `system_admin`/`compliance_reviewer` 403). Belum: dual approval dua akun platform_admin. Test: `test_audit.py`. |
| DA-012 | DONE | `/api/demo/outbox` 404 di luar demo, 403 untuk non-role demo, hanya shipment org demo, entri diproyeksikan tanpa `recipient`/`subject`/`body` (PII teredaksi). Test: `test_demo.py`, `test_audit.py`. |
| DA-013 | DONE | `POST /api/tracking/webhook`: HMAC-SHA256 `X-Boxbridge-Signature: sha256=HMAC(secret, timestamp + "." + raw_body)`, header `X-Boxbridge-Timestamp` (toleransi 300 dtk), `X-Boxbridge-Nonce` (replay → 409, tabel `webhook_nonces`), allowlist provider `BOXBRIDGE_TRACKING_PROVIDERS`, simpan `source_authenticated=1`, `verified=0`, `raw_sha256`; bukan lagi secret header lama. Test: `test_demo.py`. |
| DA-014 | DONE | Simulasi demo hanya mengubah shipment `data_origin='demo'` org demo; role demo tidak bisa menyentuh pilot/production; event simulasi `verified=0` dan tidak masuk KPI verified. Test: `test_audit.py`. |
| DA-015 | DONE | `/api/track` hanya menerima `token=` opaque (`trk_...`, 256-bit, disimpan hash di `tracking_tokens`, expiry default 30 hari maks 90, revoke, use_count); lookup `ref` ditolak 400; rate limit read tetap berlaku; respons tanpa PII/payload. Endpoint terbit: `POST /api/shipments/{id}/tracking-token`; UI tombol Lacak membuat token dulu. Test: `test_demo.py`, `test_website.py`, `test_audit.py`, `test_e2e.py`. |
| DA-043 | DONE | `app/test_audit.py`: negatif lintas-tenant untuk GET/PATCH/POST advance/dispatch/comments/assign/tracking/export/evidence-pack/token/delete, search, jobs, notifications, permits, regulatory, demo endpoints, expiry token lacak. |

## P1 — sebagian selesai

| ID | Status | Catatan |
|---|---|---|
| DA-016 | PARTIAL | Secret TOTP kini disimpan terenkripsi (`enc1:` field encryption via `BOXBRIDGE_ENCRYPTION_KEY`), enrollment pending hanya tampil sekali, wajib konfirmasi OTP sebelum aktif, tidak pernah dikembalikan lagi setelah aktif; recovery code 8 buah hash-only sekali pakai; `last_totp_counter` mencegah replay OTP. Belum: key versioning/KMS, kewajiban MFA untuk semua role privileged di production. |
| DA-017 | DONE | Replay OTP ditolak (counter harus naik), recovery code sekali pakai. Test: `test_demo.py`. |
| DA-018 | PARTIAL | Worker notifikasi bisa berjalan in-process via `BOXBRIDGE_NOTIFY_INPROCESS=1` (thread di `serve()`), sudah dicontohkan di `render.yaml`. Service Render yang sedang live masih mode demo free dan belum diubah env-nya (butuh keputusan/akses dashboard). |
| DA-019 | PARTIAL | Recipient resolver `_notification_recipient` memilih email user aktif / profil / fallback `unassigned@<org>.invalid`; label role (`ops_operator`) tidak lagi dipakai. Belum: consent/preferences per kanal. |
| DA-020 | PARTIAL | Graph API version via `BOXBRIDGE_META_GRAPH_VERSION` (default v21.0), template opsional `BOXBRIDGE_WHATSAPP_TEMPLATE`/`..._LANG`, opt-in flag `BOXBRIDGE_WHATSAPP_OPT_IN`, message id disimpan ke `provider_message_id`. Belum: webhook status delivered/read/failed. |
| DA-021 | DONE | `notify_worker.py`: klaim lease atomik (`BEGIN IMMEDIATE`, `processing`, `locked_until`, `worker_id`), backoff eksponensial + jitter, `max-attempts` → `dead_letter`, simpan respons provider & status. Test outbox: `test_demo.py`/`test_features.py`. |
| DA-022 | DOCUMENTED | Render Free memblokir outbound SMTP 25/465/587; gunakan HTTPS API provider atau worker di host yang mengizinkan SMTP. Belum ada adapter HTTPS email provider. |
| DA-023 | PARTIAL | 24 rule tetap sampel eksplisit; coverage endpoint + provenance sudah ada. Rebuild dari BTKI/JDIH resmi butuh sumber & reviewer manusia (eksternal). |
| DA-024 | NOT DONE | Form E/COO dan API masih dokumen dasar universal di `BASE_DOCS`; desain kondisional ada di catatan backlog. |
| DA-025 | NOT DONE | Profil API-U/API-P per importir belum dimodelkan. |
| DA-026 | EXTERNAL | Refresh dataset Permendag 18/2026 perlu riset JDIH dan verifikasi broker. |
| DA-027 | DONE (API) | Response klasifikasi kini `method=human_assisted_client_supplied`, `ai_generated=false`, `review_required=true`, `disclaimer`; UI copy belum seluruhnya diperbarui. |
| DA-028 | EXTERNAL/DOC | Benchmark OCR nyata butuh 10–20 dokumen anonim + ground truth; `field_accuracy_proxy` tetap proxy. |
| DA-029 | DONE (data) | `/api/track` menambah `route_quality.type=schematic_stage_based`, `is_gps=false`, dan tiap event `source_authenticated`, `trust_level` (`carrier_confirmed`/`source_authenticated`/`manual_or_simulated`). |
| DA-030 | PARTIAL | `GET /api/shipments/{id}/evidence-pack` mengembalikan ZIP berisi `manifest.json` (metadata shipment, rule, dokumen + SHA-256, provenance, requirements, audit, compliance, review history, waivers, evidence, overrides, tracking, hasil verifikasi audit chain, disclaimer) + `DISCLAIMER.txt` + `README.txt`. Belum: render PDF. |
| DA-031 | PARTIAL | Registry `import_permits` + `GET/POST /api/permits` dengan status `valid`/`expired` berdasarkan `valid_until`; belum ada alert otomatis. |
| DA-032 | DONE | `/readyz` mengembalikan `checks`: DB latency, schema migration (`v12-audit`), storage writable/free MB, encryption key bool, OCR worker expected, notify in-process/channel, ringkasan notifikasi & rule registry. Alerting belum. |
| DA-033 | PARTIAL | Peta enkripsi: upload blob `BBENC1` + secret TOTP (`enc1:`); DB utama/backup belum dienkripsi penuh. Dokumen ini + runbook. |
| DA-034 | TODO | Verifikasi live XFF/trusted proxy Render memakai request nyata multi-klien (dokumentasi + cek proxy). |
| DA-035..042, DA-045 | EXTERNAL/BACKLOG | Monitor regulasi, AI copilot, landed cost, portal supplier multibahasa, broker workspace SLA, integrasi carrier, privacy controls lanjutan, submission evidence, callback provider — belum dikerjakan. |
| DATA-001/002/003 | PARTIAL | Ref bukan lagi kunci akses tracker (token opaque). Hapus shipment kini membersihkan tracking_tokens, tracking_events, field_overrides, remediation, deadlines, notifications, comments, ocr_jobs, evidence, waivers, reviews, events, document_versions, docs, capability_tokens + folder. Retensi/legal hold belum. |
| OPS/REG/UX/API | PARTIAL | Test kontrak lama tetap lulus; openapi belum memuat semua endpoint baru; UI evidence pack/permits belum ditautkan. |

## Keputusan yang masih butuh owner (eksternal)

1. Live Render tetap demo publik free (ephemeral) atau upgrade ke persistent disk + mode production auth (butuh secret/token/encryption key).
2. Aktivasi worker notifikasi di service live (env `BOXBRIDGE_NOTIFY_INPROCESS=1`) dan kanal email/WhatsApp nyata (kredensial + kebijakan outbound).
3. Sumber aturan resmi BTKI/Permendag + broker verifier + dual approval.
4. Data pilot nyata, korpus OCR ber-ground-truth, LOI broker, video/roster submission.

## Skill yang dipakai
`security-and-hardening` (least privilege, sesi, webhook HMAC, multi-tenant test) dan `verification-before-completion` (menjalankan ulang seluruh suite sebelum commit).
