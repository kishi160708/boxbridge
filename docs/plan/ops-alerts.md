# Operational Alerts & Readiness (DA-032)

`GET /readyz` mengembalikan `status` (`ready` hanya bila storage bisa ditulis + migrasi `v13-hardening` lengkap) dan `checks` informasional: `db_latency_ms`, `schema_migrations_ok`, `storage_writable`, `storage_free_mb`, `encryption_key_configured`, `ocr_worker_expected`, `notify_inprocess_enabled`, `notify_channel`, ringkasan `notifications`, `rule_registry`.

`GET /api/ops/alerts` (auth read, org-scoped untuk izin) mengembalikan `overall` (`ok`/`warning`/`critical`) dan daftar alert:
- `critical`: `audit_chain_invalid`, `storage_low` (<100 MB), `permit_expired`.
- `warning`: `storage_low` (<500 MB), `ocr_backlog` (>50 job), `notify_worker_inactive`, `notify_dead_letter`, `rule_unverified`, `permit_expiring_soon`.
- `informational`: `all_clear`.

Endpoint alert siap dipakai dashboard/uptime monitor; halaman UI khusus belum dibuat.
