# Boxbridge MVP

Prototipe sistem **pre-shipment compliance + 5 tahap clearance tracker** untuk koridor China → Indonesia.
Dibuat untuk Track 3 (Cross-border Innovation) — HIYEP 2026.

## Jalankan

```powershell
cd "D:\Projects\Boxbridge Startup Competition\app"
python server.py
# buka http://127.0.0.1:8791  (ganti port: set BOXBRIDGE_PORT=xxxx)
```

Tanpa dependensi eksternal (Python 3 + SQLite + HTML/CSS/JS statis). Database `boxbridge.db` dan folder `uploads/` dibuat otomatis saat pertama jalan.

Uji: `python test_smoke.py`

## Alur yang sudah jalan

1. **Pre-Check** — input HS code, produk, qty, nilai, incoterm. Sistem mencocokkan HS code dengan aturan izin (BPOM-NA, BPOM-ML, Kemenkes Alkes, SNI, Halal, Karantina, LARTAS) dan membangkitkan checklist dokumen wajib + temuan otomatis.
2. **Magic Link pabrik** — link unik tanpa login (`/#/upload/<token>`) agar supplier mengunggah dokumen; file benar-benar tersimpan di `uploads/<token>/`, dashboard buyer ikut ter-update.
3. **Clean Dispatch** — tombol kirim ke broker hanya lolos bila semua dokumen wajib sudah diterima; jika belum, daftar dokumen yang kurang ditampilkan.
4. **Tracker** — 5 tahap clearance (Documents Verified → Permits Filed → In Transit → Customs & Duties → Released) plus Pre-Check, berikut riwayat aktivitas.
5. **Dashboard** — total shipment, released, in transit/clearance, dokumen kurang, kesiapan per shipment.

## Batasan prototipe (jujur untuk juri)

- Basis aturan HS code berisi 12 contoh referensi; **bukan pengganti keputusan broker**. Perlu verifikasi ke broker LARTAS/PPJK sebelum dipakai komersial.
- Upload masih menerima file tanpa OCR/validasi isi; belum ada login/role, pembayaran, dan integrasi AIS/vendor tracking.
- Single-tenant lokal (SQLite), belum multi-user. Jalur lanjut: Supabase (auth + storage) + OCR/LLM extraction + integrasi broker.

## Struktur

- `server.py` — API + aturan kepatuhan + SQLite (stdlib)
- `static/` — UI (dashboard, form pre-check, detail shipment, halaman upload pabrik)
- `test_smoke.py` — tes end-to-end HTTP (pre-check, upload, dispatch, advance, validasi error)
