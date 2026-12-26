# Arsitektur — Boxbridge

## Kondisi sekarang (MVP pilot, `app/`)

```
Browser (static SPA, hash routing)
  ├── Dashboard           #/                → daftar shipment + statistik
  ├── Shipment Baru       #/new             → form + preview aturan HS
  ├── Detail Shipment     #/shipment/<id>   → stepper, docs, isu, magic link, event log
  └── Upload Pabrik       #/upload/<token>  → checklist upload tanpa login
        │  JSON API (same-origin) + raw file POST (X-Filename)
        ▼
server.py — Python stdlib ThreadingHTTPServer
  ├── Aturan kepatuhan     HS_RULES (12 contoh) + BASE_DOCS + PERMIT_DOCS
  ├── Pre-check            _issues(), _detail() → readiness, temuan
  ├── Magic link           token acak per shipment, upload file ke uploads/<token>/
  └── SQLite boxbridge.db  shipments · docs · events · hs_rules
```

### API

| Method | Path | Fungsi |
|---|---|---|
| GET | `/api/meta` | daftar tahap, aturan HS, statistik |
| GET | `/api/shipments` | daftar shipment + ringkasan |
| POST | `/api/shipments` | buat shipment + pre-check + magic token |
| GET | `/api/shipments/<id>` | detail (docs, isu, readiness, event) |
| POST | `/api/shipments/<id>/advance` | maju satu tahap |
| POST | `/api/shipments/<id>/dispatch` | Clean Dispatch (tolak bila dokumen wajib kurang) |
| POST | `/api/shipments/<id>/upload/<doc_key>` | upload oleh buyer (menu UI) |
| GET | `/api/upload/<token>` | data untuk halaman pabrik (tanpa login) |
| POST | `/api/upload/<token>/<doc_key>` | upload oleh pabrik (raw body, `X-Filename`) |

### Keamanan saat ini & batasnya

- Path traversal diblokir (n static path dinormalisasi harus di dalam `static/`); nama file disanitasi; ukuran upload maks 10 MB; token acak `secrets.token_urlsafe(9)`.
- **Belum ada:** autentikasi pengguna, otorisasi per-shipment, rate limiting, enkripsi at rest, antivirus scan, retensi file, HTTPS (di belakang reverse proxy saat deploy).
- Untuk pilot lokal ini cukup; **sebelum online publik wajib** pindah ke auth + storage aman (Supabase) atau tambah sesi/role.

### Batasan fungsional (jujur)

- 12 HS contoh adalah referensi awal, bukan nasihat hukum; belum ada validasi ke data LARTAS/BTKI penuh.
- Upload belum memvalidasi isi/tipe file (hanya nama & ukuran); belum ada OCR.
- Satu tenant; belum ada role broker; belum ada notifikasi email/WhatsApp.

## Target arsitektur (setelah validasi pilot)

```
Next.js 16 (Vercel) — UI buyer · broker review · halaman pabrik (signed link)
        │
Supabase — Auth (buyer/broker) · Postgres + RLS · Storage (dokumen, private bucket)
        │
Edge/API — pre-check rules engine · magic-link tokens · audit log
        │
Document AI pipeline — ekstraksi invoice/packing list/BL → schema JSON
        │            → reconciliation deterministik → status "perlu review"
        ▼
Data aturan — BTKI 2022 (11.545 kode) + LARTAS + izin BPOM/SNI/Halal
        └── setiap aturan punya sumber, tanggal berlaku, status verifikasi broker
```

### Non-goals (jangan dibangun dulu)

- Marketplace/escrow, pembayaran dalam platform (zero custody).
- Submit langsung ke CEISA (via broker partner).
- Integrasi AIS/tracking kapal berbayar (milestone manual dulu).
- Multi-negara; validasi 1 koridor China → Indonesia dan 1 niche (kosmetik) dulu.

## Data model saat ini

- `hs_rules(hs_code PK, description, category, permits JSON, notes)`
- `shipments(id PK, ref, buyer, supplier, product, hs_code, qty, unit_value, origin, destination, incoterm, stage, token UNIQUE, created_at, updated_at)`
- `docs(shipment_id, doc_key, label, required, received, filename, size, uploaded_at)`
- `events(id, shipment_id, ts, actor, message)`

Tahap: `Pre-Check → Documents Verified → Permits Filed → In Transit → Customs & Duties → Released`.
