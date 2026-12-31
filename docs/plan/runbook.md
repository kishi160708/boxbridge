# Runbook Operasional — Boxbridge

## Konfigurasi production (wajib, fail-fast saat start)

| Env | Isi |
|---|---|
| `BOXBRIDGE_ENV=production` | mengaktifkan validasi production |
| `BOXBRIDGE_DEMO=0`, `BOXBRIDGE_SEED_DEMO=0` | demo dilarang di production |
| `BOXBRIDGE_ROLE_TOKENS` | JSON `{"system_admin":"...","ops_operator":"...","compliance_reviewer":"...","broker_reviewer":"...","read_only":"..."}` (atau `BOXBRIDGE_<ROLE>_TOKEN`) |
| `BOXBRIDGE_SECRET_KEY` | ≥32 char, untuk HMAC session/CSRF |
| `BOXBRIDGE_ENCRYPTION_KEY` | kunci enkripsi upload at rest (stream HMAC-SHA256 encrypt-then-MAC) |
| `BOXBRIDGE_TRUSTED_PROXIES` | daftar IP proxy untuk `X-Forwarded-For` (default loopback) |

Tanpa salah satu di atas server menolak start (kecuali `BOXBRIDGE_ENV` bukan production).

## Backup

```powershell
python -X utf8 app/backup_db.py --out backup/boxbridge-$(Get-Date -Format yyyyMMddTHHmmssZ).db
```
Script memakai `sqlite3.Connection.backup` (online, aman saat server jalan) dan `PRAGMA integrity_check`.
Uji restore di direktori terpisah: salin backup ke `BOXBRIDGE_DB`, jalankan server, cek `/readyz`.

## Restore / DR

1. Hentikan proses server.
2. Simpan DB lama + folder `uploads` sebagai arsip.
3. Salin file backup ke `BOXBRIDGE_DB`; salin `uploads` dari backup storage yang sama.
4. Jalankan `python -X utf8 app/backup_db.py`-style check atau `sqlite3 db "PRAGMA integrity_check;"`.
5. Start server production, cek `/healthz`, `/readyz`, login, `/api/audit/verify` (hash chain).
6. Catat insiden di audit/agent-brain. RTO target: <30 menit untuk 1 VM kecil.

## Rotasi secret/token

- Role token: ganti nilai di `BOXBRIDGE_ROLE_TOKENS`, restart server; sesi cookie lama otomatis invalid
  karena `BOXBRIDGE_SECRET_KEY` bisa sekalian dirotasi. Minta user login ulang.
- `BOXBRIDGE_ENCRYPTION_KEY`: JANGAN ganti tanpa re-enkripsi file lama (file `BBENC1` lama tidak bisa dibaca).
  Prosedur: backup → tulis script re-enkripsi (baca dengan key lama, tulis dengan key baru) → verifikasi → baru ganti key.
- Link capability: cabut dengan `UPDATE capability_tokens SET revoked_at=... WHERE token_hash=...` atau buat
  token baru via rotasi (belum ada UI; endpoint internal/store).

## Retention & penghapusan

- `DELETE /api/shipments/{id}` (role `system_admin`, CSRF): hapus shipment + dokumen + versi + token; entri
  `audit_log` tetap ada (append-only) sebagai jejak.
- Belum ada scheduler retensi otomatis; rekomendasi: hapus data `data_origin='demo'` sebelum go-live,
  simpan hanya data pilot dengan persetujuan.

## Insiden umum

- 401 semua request production: cek `BOXBRIDGE_ROLE_TOKENS` dan cookie Secure (butuh HTTPS di depan).
- 403 CSRF: frontend harus mengirim `X-CSRF-Token` dari `/api/auth/me` atau respons login.
- 503 `/readyz`: cek permission tulis `BOXBRIDGE_UPLOADS` dan integritas DB.
- `audit/verify` false: jangan lanjut transaksi; restore dari backup dan selidiki akses DB.


## Jadwal backup, RPO/RTO, retensi (BB-031/BB-037/BB-045)

- **Backup otomatis**: cron harian 02:00 WIB/UTC+7 (mis. `0 19 * * *` UTC) menjalankan
  `python -X utf8 app/backup_db.py --out /backup/boxbridge-$(date +%Y%m%d).db` + backup folder uploads
  (rsync/volume snapshot). Simpan minimal 14 hari backup; file backup >30 hari dihapus otomatis.
- **RPO** ? 24 jam (backup harian) atau ? 15 menit bila snapshot volume tiap 15 menit.
- **RTO** ? 30 menit untuk 1 VM kecil (restore DB + uploads + start server + cek `/readyz` & `/api/audit/verify`).
- **Retensi data**: shipment production/pilot disimpan selama relationship + 2 tahun; `data_origin='demo'` dihapus
  sebelum go-live atau via `POST /api/maintenance/purge {"kind":"demo"}` (non-production); token kedaluwarsa
  di-revoke via `{"kind":"expired_tokens"}`; `audit_log` & `rule_history` dipertahankan permanen untuk audit.
- **Export**: `/api/shipments/{id}/export` dan `/api/export/pilot.csv` dibatasi role + org; data demo tidak tercampur default.

## Threshold pindah PostgreSQL (BB-031)

Pindah dari SQLite bila salah satu tercapai: >20.000 shipment aktif, >50 write/detik p95, butuh >2 instance
server menulis bersamaan, DB >5 GB, atau kebutuhan point-in-time recovery. Skema sudah kompatibel PostgreSQL
(kecuali beberapa `AUTOINCREMENT`/`INSERT OR IGNORE` yang perlu adapter). Rate limiter sudah di DB (tabel
`rate_limit_events`) sehingga multi-instance konsisten selama memakai DB yang sama; pindah ke Redis saat >3 instance.

## Rotasi secret & uji (BB-044)

- Ganti `BOXBRIDGE_ROLE_TOKENS` + `BOXBRIDGE_SECRET_KEY` (?32 char) ? restart ? semua cookie lama invalid
  (diuji di `app/test_restore.py`: cookie ditandatangani key lama ditolak setelah key berubah). Minta login ulang.
- `BOXBRIDGE_ENCRYPTION_KEY`: jangan ganti tanpa re-enkripsi; prosedur: backup ? jalankan re-enkripsi file `BBENC1`
  dengan key lama ke key baru ? verifikasi ? baru ganti env.
- Kebocoran secret: revoke role token, ganti secret, `maintenance/purge expired_tokens`, rotate encryption key,
  cek `/api/audit/verify`, catat insiden S1.
