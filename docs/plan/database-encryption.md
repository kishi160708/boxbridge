# Rancangan Enkripsi Database Penuh (DA-033)

Kondisi saat ini:
- Upload dokumen: terenkripsi `BBENC1` (stream HMAC-SHA256 + encrypt-then-MAC) bila `BOXBRIDGE_ENCRYPTION_KEY` diset.
- Secret TOTP: field-encrypted `enc1:` dengan key yang sama.
- Database SQLite utama, backup, dan field PII lain **belum** dienkripsi penuh.

Rekomendasi produksi (jangan membuat algoritma DB sendiri):
1. Pindah ke **managed PostgreSQL** dengan encryption at rest dari provider (disk/volume + backup terenkripsi), koneksi TLS wajib, kredensial di secret manager.
2. Enkripsi aplikasi untuk field sangat sensitif (email/telepon/NIB bila diperlukan) memakai library standar (mis. AES-GCM / Fernet) dengan **key version** dan kunci di KMS/secret manager; bukan `BOXBRIDGE_ENCRYPTION_KEY` mentah di env selamanya.
3. Backup: snapshot terenkripsi + `app/backup_db.py`; uji restore terjadwal (`app/test_restore.py`) dan rotasi key dengan re-enkripsi bertahap (jangan ganti `BOXBRIDGE_ENCRYPTION_KEY` sebelum dokumen lama dire-enkripsi).
4. Data map: `shipments` (buyer/supplier/product), `docs` (file+metadata), `app_users` (email, token_hash, twofa_secret), `tracking_events`, `notifications`, `audit_log`, `role_credentials` (hash saja), backup.
5. Pilot awal: Render paid + SQLite + persistent disk masih dapat diterima untuk satu instance bila disk terenkripsi provider + backup diuji; migrasi ke PostgreSQL + object storage saat multi-organisasi/worker terpisah.

Status: rancangan; implementasi bergantung keputusan owner/ops.
