# Jalur Production Readiness (Tahap 8)

Live saat ini **tetap demo publik** di Render Free: `BOXBRIDGE_ENV=development`, `BOXBRIDGE_DEMO=1`, `BOXBRIDGE_SEED_DEMO=1`, data `/tmp` ephemeral, auto-login `demo_operator` org `demo`. Jangan pindahkan ke production sebelum checklist ini lulus.

## Pilihan arsitektur
1. **Pilot terbatas**: Render paid (starter) + SQLite + persistent disk `/data` (satu instance). Disk melekat satu service; backup harian + uji restore wajib.
2. **Multi-user/worker terpisah**: Render + managed PostgreSQL (encryption at rest) + object storage untuk upload; worker notifikasi terpisah.

## Checklist sebelum production
- [ ] `BOXBRIDGE_ENV=production`, `BOXBRIDGE_DEMO=0`, `BOXBRIDGE_SEED_DEMO=0`.
- [ ] `BOXBRIDGE_ROLE_TOKENS` / kredensial registry `bxc_` dengan org/scope/expiry benar (prefer registry, bukan token env stateless).
- [ ] `BOXBRIDGE_SECRET_KEY` unik ≥32 char dan `BOXBRIDGE_ENCRYPTION_KEY` tersimpan aman; jangan rotasi tanpa re-enkripsi.
- [ ] MFA aktif untuk semua akun privileged DB (enforced 403 di production).
- [ ] Dual approval platform_admin aktif dan diuji.
- [ ] Backup & restore diuji (`app/test_restore.py`), audit chain `/api/audit/verify` ok.
- [ ] Test lintas-tenant (`test_audit.py`) lulus; tidak ada data demo bercampur pilot (`data_origin` terfilter).
- [ ] Worker notifikasi aktif + kanal HTTPS email (bukan SMTP di Render Free) atau outbox; callback secret diset.
- [ ] Trusted proxy/XFF Render diverifikasi; rate limit per klien nyata.
- [ ] `render.yaml` adalah blueprint berbayar; jangan diterapkan langsung ke service live Free tanpa review.

## Catatan live demo
- Env worker aktif di dashboard: `BOXBRIDGE_NOTIFY_INPROCESS=1`, `BOXBRIDGE_NOTIFY_CHANNEL=outbox`, `BOXBRIDGE_NOTIFY_INTERVAL=30`, `BOXBRIDGE_OUTBOX_FILE=/tmp/notifications.outbox.jsonl`. Outbox `/tmp` sementara—bukan arsip permanen.
- Jangan mengisi SMTP/WhatsApp di Render Free; gunakan HTTPS email API bila perlu.
- WhatsApp Graph default dinaikkan ke `v26.0`; uji di staging sebelum live.
