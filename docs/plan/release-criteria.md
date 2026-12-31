# Release Criteria, Incident & Support (BB-060)

## Release checklist (wajib sebelum deploy production)

- [ ] `python -X utf8 app/test_smoke.py` → SMOKE/DEMO/OCR/REVIEW OK
- [ ] `python -X utf8 app/test_rules.py` → RULES TESTS OK
- [ ] `python -X utf8 app/test_security.py` → SECURITY TESTS OK
- [ ] `python -X utf8 app/test_features.py` → FEATURES TESTS OK
- [ ] `python -X utf8 app/test_contract.py` → CONTRACT TESTS OK
- [ ] `python -X utf8 app/test_restore.py` → RESTORE OK
- [ ] `python -X utf8 app/test_load.py` → LOAD TESTS OK
- [ ] `python -X utf8 app/test_e2e.py` → E2E OK (browser)
- [ ] `node --check app/static/api.js && node --check app/static/app.js`
- [ ] Env production lengkap: `BOXBRIDGE_ENV=production`, demo OFF, role tokens, secret ≥32, encryption key; backup terbaru ada.
- [ ] Approval: owner/system_admin (catat di audit/agent-brain).

## Incident severity & response owner

| Sev | Contoh | Owner respons | Target respons | Target mitigasi |
|---|---|---|---|---|
| S1 | Kebocoran token/data, audit chain rusak, data loss | system_admin + owner | 15 menit | 2 jam (revoke/rotate/restore) |
| S2 | Production down, login gagal total, upload gagal total | ops_operator + system_admin | 30 menit | 4 jam |
| S3 | Rule salah/kedaluwarsa memblokir banyak shipment | compliance_reviewer | 4 jam | 1 hari kerja |
| S4 | Bug minor/UI, pekerjaan manual tertunda | ops_operator | 1 hari kerja | rilis berikutnya |

Langkah S1: revoke capability token (`maintenance/purge` atau update `revoked_at`), rotasi `BOXBRIDGE_ROLE_TOKENS` + `BOXBRIDGE_SECRET_KEY`, restart, cabut sesi, cek `/api/audit/verify`, restore backup bila perlu (runbook).

## Proses support pelanggan/pilot
- Kanal: email/WhatsApp owner tercatat di `docs/plan/pilot-kit/README.md`; semua keluhan masuk tracker dengan ID task `PILOT-<n>` dan severity.
- Feedback pilot → task backlog: template di `docs/plan/external-evidence-tracker.md` (kolom: tanggal, sumber, pain, evidence, severity, task ID, status).
- SLA: S1 15 menit respons, S2 30 menit, S3 4 jam, S4 1 hari kerja; status diumumkan ke stakeholder pilot.

## Product metrics
Lihat `docs/plan/metrics.md`. Release gate minimal: semua test CI hijau, tidak ada blocker P0 terbuka, audit chain valid, backup & restore test lulus.
