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
Ekstraksi PDF digital + OCR lokal PDF scan/gambar memakai `pymupdf` + `rapidocr-onnxruntime` (`pip install pymupdf rapidocr-onnxruntime`); cek `pypdf` opsional sebagai fallback. Tanpa paket tersebut aplikasi tetap jalan, tetapi PDF scan/gambar berstatus perlu OCR manual.

Uji: `python test_smoke.py`

## Alur yang sudah jalan

1. **Pre-Check** — input HS code, produk, qty, nilai, incoterm. Sistem mencocokkan HS code dengan aturan izin (BPOM-NA, BPOM-ML, Kemenkes Alkes, SNI, Halal, Karantina, LARTAS) dan membangkitkan checklist dokumen wajib + temuan otomatis.
2. **Magic Link pabrik** — link unik tanpa login (`/#/upload/<token>`) agar supplier mengunggah dokumen; file benar-benar tersimpan di `uploads/<token>/`, dashboard buyer ikut ter-update.
3. **Clean Dispatch** — tombol kirim ke broker hanya lolos bila semua dokumen wajib sudah diterima dan tidak ada temuan audit level error (mis. HS di invoice bentrok dengan HS shipment); jika belum, alasannya ditampilkan.
4. **Tracker** — 6 tahap clearance (Documents Verified → Permits Filed → In Transit → Customs & Duties → Released) plus Pre-Check, berikut riwayat aktivitas. Tahap 0 ke 1 dan 1 ke 2 hanya maju bila dokumen wajib lengkap dan tidak ada error audit (gate sama dengan Clean Dispatch).
5. **Dashboard** — total shipment, released, in transit/clearance, dokumen kurang, kesiapan per shipment.
6. **Audit Dokumen Otomatis** — saat file diunggah, dokumen dibaca dengan:
   - PDF digital / file teks: PyMuPDF (fallback pypdf), decode UTF-8 lalu GB18030 (dokumen Mandarin);
   - PDF scan & gambar (JPG/PNG/dll): OCR lokal `rapidocr-onnxruntime`, maksimal 3 halaman per dokumen, status `ocr`;
   - label Inggris / Indonesia / Mandarin (发票号码, 收货人, 海关编码, 数量, 毛重, ¥/CNY, dll) diekstrak dengan regex deterministik;
   - rekonsiliasi: HS dokumen vs HS shipment, total invoice vs qty × unit value (USD; non-USD ditandai perlu cek manual), qty invoice/packing list vs shipment, qty invoice ↔ packing list, berat packing list ↔ B/L, nama consignee vs buyer;
   - PDF scan kosong/tak terbaca tetap ditandai "perlu OCR", bukan ditebak.
   
   Semua temuan tampil di kartu **Audit Dokumen Otomatis** pada halaman shipment. Parser ini deterministik (regex) dan wajib direview manusia. Setiap aturan HS juga membawa **status verifikasi** (`unverified` / `broker-verified`) + sumber yang tampil sebagai badge di UI.
7. **Laporan Audit PDF** — halaman cetak read-only lewat `#/report/<share_token>` (token terpisah dari token upload pabrik) berisi ringkasan shipment, checklist dokumen, temuan pre-check + audit, dan disclaimer; tombol "Print / Simpan PDF" memakai dialog print browser (CSS `@media print`). Ada tombol **Kirim via WhatsApp** untuk link laporan.
8. **Efisiensi operasional** — tombol **Kirim link via WhatsApp** ke pabrik, **Export Metrik Pilot (CSV)** di dashboard (`GET /api/export/pilot.csv`), kartu bukti (dokumen diterima, terbaca otomatis, selisih tertangkap), dan mode LAN untuk demo lintas perangkat: `$env:BOXBRIDGE_HOST='0.0.0.0'; python server.py`. CI GitHub Actions menjalankan `test_smoke.py` di setiap push/PR.

## Batasan prototipe (jujur untuk juri)

- Basis aturan HS code berisi 12 contoh referensi; **bukan pengganti keputusan broker** (status default `unverified`, tampil di UI). Perlu verifikasi ke broker LARTAS/PPJK sebelum dipakai komersial.
- **Belum ada:** LLM extraction untuk format dokumen tak lazim, benchmark akurasi OCR pada dokumen nyata (tes saat ini memakai dokumen sintetis/tercetak), login/role, rate limiting, pembayaran, dan integrasi AIS/vendor tracking. OCR terbatas pada teks tercetak ≤3 halaman/dokumen.
- Single-tenant lokal (SQLite), belum multi-user. Jalur lanjut: Supabase (auth + storage) + LLM extraction (opsional) + integrasi broker.

## Struktur

- `server.py` — API + aturan kepatuhan + SQLite (stdlib)
- `static/` — UI (dashboard, form pre-check, detail shipment, halaman upload pabrik)
- `test_smoke.py` — tes end-to-end HTTP (pre-check, upload, dispatch, advance, validasi error)
