# Boxbridge MVP

Prototipe sistem **pre-shipment compliance + 6 tahap clearance tracker** untuk koridor China → Indonesia.
Dibuat untuk Track 3 (Cross-border Innovation) — HIYEP 2026.

## Jalankan

```powershell
cd "D:\Projects\Boxbridge Startup Competition\app"
python server.py
# buka http://127.0.0.1:8791  (ganti port: set BOXBRIDGE_PORT=xxxx)
```

Tanpa dependensi wajib (Python 3 + SQLite + HTML/CSS/JS statis). Database `boxbridge.db` dan folder `uploads/` dibuat otomatis saat pertama jalan.
Ekstraksi teks PDF memakai `pymupdf` (fallback `pypdf`) bila terpasang — `pip install pymupdf`; tanpa itu dokumen berstatus perlu review manual, aplikasi tetap jalan.

Uji: `python test_smoke.py`

## Alur yang sudah jalan

1. **Pre-Check** — input HS code, produk, qty, nilai, incoterm. Sistem mencocokkan HS code dengan aturan izin (BPOM-NA, BPOM-ML, Kemenkes Alkes, SNI, Halal, Karantina, LARTAS) dan membangkitkan checklist dokumen wajib + temuan otomatis.
2. **Magic Link pabrik** — link unik tanpa login (`/#/upload/<token>`) agar supplier mengunggah dokumen; file benar-benar tersimpan di `uploads/<token>/`, dashboard buyer ikut ter-update.
3. **Clean Dispatch** — tombol kirim ke broker hanya lolos bila semua dokumen wajib sudah diterima dan tidak ada temuan audit level error (mis. HS di invoice bentrok dengan HS shipment); jika belum, alasannya ditampilkan.
4. **Tracker** — 6 tahap clearance (Documents Verified → Permits Filed → In Transit → Customs & Duties → Released) plus Pre-Check, berikut riwayat aktivitas. Tahap 0 ke 1 dan 1 ke 2 hanya maju bila dokumen wajib lengkap dan tidak ada error audit (gate sama dengan Clean Dispatch).
5. **Dashboard** — total shipment, released, in transit/clearance, dokumen kurang, kesiapan per shipment.
6. **Audit Dokumen Otomatis (v0)** — saat file diunggah, teks PDF digital / file teks diekstrak (PyMuPDF, fallback pypdf) lalu dicocokkan otomatis:
   - HS code pada dokumen vs HS shipment
   - Total invoice vs qty × unit value
   - Qty invoice/packing list vs qty shipment
   - Consignee/buyer pada dokumen vs buyer shipment
   - PDF scan (tanpa teks) ditandai "perlu OCR", bukan ditebak
   
   Semua temuan tampil di kartu **Audit Dokumen Otomatis** pada halaman shipment. Parser ini deterministik (regex) dan wajib direview manusia.
7. **Laporan Audit PDF** — halaman cetak read-only lewat `#/report/<share_token>` (token terpisah dari token upload pabrik) berisi ringkasan shipment, checklist dokumen, temuan pre-check + audit, dan disclaimer; tombol "Print / Simpan PDF" memakai dialog print browser (CSS `@media print`). Ada tombol **Kirim via WhatsApp** untuk link laporan.
8. **Efisiensi operasional** — tombol **Kirim link via WhatsApp** ke pabrik, **Export Metrik Pilot (CSV)** di dashboard (`GET /api/export/pilot.csv`), kartu bukti (dokumen diterima, terbaca otomatis, selisih tertangkap), dan mode LAN untuk demo lintas perangkat: `$env:BOXBRIDGE_HOST='0.0.0.0'; python server.py`. CI GitHub Actions menjalankan `test_smoke.py` di setiap push/PR.

## Batasan prototipe (jujur untuk juri)

- Basis aturan HS code berisi 12 contoh referensi; **bukan pengganti keputusan broker**. Perlu verifikasi ke broker LARTAS/PPJK sebelum dipakai komersial.
- **Belum ada:** OCR untuk PDF scan/gambar, LLM extraction multi-bahasa, validasi silang packing list vs B/L (berat/kemasan), login/role, rate limiting, pembayaran, dan integrasi AIS/vendor tracking.
- Single-tenant lokal (SQLite), belum multi-user. Jalur lanjut: Supabase (auth + storage) + OCR/LLM extraction + integrasi broker.

## Struktur

- `server.py` — API + aturan kepatuhan + SQLite (stdlib)
- `static/` — UI (dashboard, form pre-check, detail shipment, halaman upload pabrik)
- `test_smoke.py` — tes end-to-end HTTP (pre-check, upload, dispatch, advance, validasi error)
