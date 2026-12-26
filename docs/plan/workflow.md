# Alur Kerja Efisien (SOP Pilot Boxbridge)

Target: satu shipment selesai diaudit dan siap dikirim ke broker dalam **< 15 menit kerja aktif** (di luar waktu tunggu dokumen pabrik).

## Peran

| Peran | Siapa | Tugas |
|---|---|---|
| Operator | kamu | buat shipment, kirim magic link ke pabrik, review temuan, kabari broker, catat feedback |
| Pabrik/supplier | supplier China | upload dokumen lewat magic link (tanpa login) |
| Reviewer broker/PPJK | partner | verifikasi aturan izin & temuan; submit CEISA tetap di broker |

## Langkah per shipment

1. **Buat shipment** (`#/new`): buyer, supplier, produk, HS code, qty, nilai, incoterm. Sistem langsung menampilkan izin/dokumen yang dianggap wajib dan temuan pre-check.
2. **Kirim magic link** ke pabrik via tombol **"Kirim link via WhatsApp"** (atau copy link). Minta dalam satu pesan: invoice, packing list, B/L/AWB, COO/Form E, API-U, izin khusus (BPOM/Halal/SNI/dll).
3. **Pantau dashboard**: makin banyak dokumen diterima, makin tinggi kesiapan. Tidak perlu balas-balasan WhatsApp untuk minta file satu per satu.
4. **Buka detail → Audit Dokumen Otomatis**: lihat field yang terbaca (HS, qty, total, consignee, berat) dan temuan selisih. PDF scan/gambar dibaca dengan OCR lokal (badge "OCR lokal"); dokumen blank/tak terbaca ditandai "perlu OCR" untuk review manual. Cek juga badge status aturan HS ("Aturan contoh — belum diverifikasi broker") sebelum mengirim ke broker.
5. **Kirim ke Broker (Clean Dispatch)** hanya aktif setelah dokumen wajib lengkap. Sebelum itu, tombol akan menolak dan menyebut dokumen yang kurang.
6. **Bagikan Laporan Audit** (`#/report/<share_token>`) via WhatsApp/PDF. Token ini read-only — broker tidak bisa upload.
7. **Update tahap** (`Lanjut tahap`) setelah broker mengonfirmasi; semua tercatat di riwayat.
8. **Tidak ada data di HP sendiri**: semua tersimpan di `boxbridge.db` lokal + folder `uploads/`. Backup folder `app/` sebelum pindah mesin.

## Yang dicatat untuk bukti lomba

- Unduh **Export Metrik Pilot (CSV)** di dashboard (atau `GET /api/export/pilot.csv`) → kolom: docs diterima, docs terbaca, selisih tertangkap, kesiapan.
- Salin angka yang relevan ke `docs/plan/pilot-metrics.csv`; tambahkan metrik manual: menit audit manual vs Boxbridge, hari dihemat, minat bayar.
- Simpan screenshot/PDF laporan dan pesan partner (tanpa data pribadi sensitif) untuk slide traction.

## Yang jangan dilakukan (hemat waktu)

- Jangan ketik ulang data invoice ke Excel; upload dokumennya.
- Jangan kirim dokumen klien lewat repo publik/GitHub.
- Jangan buka-tutup database SQLite; pakai CSV export.
- Jangan menganggap OCR/aturan lolos validasi hanya dari tes sintetis; minta broker review 10–20 dokumen nyata sebelum menjual sebagai akurasi terukur.
- Jangan pakai HS code tanpa validasi broker: 12 aturan sekarang statusnya contoh.

## Kalau pabrik/broker beda perangkat (demo di kampus)

1. Jalankan `$env:BOXBRIDGE_HOST='0.0.0.0'; python app/server.py` (PowerShell).
2. Buka `http://<IP-LAN-komputer>:8791` dari HP/laptop lain di jaringan yang sama.
3. Link magic/laporan yang dibuat otomatis memakai IP yang kamu buka di browser — jadi kirim link dari browser yang alamatnya IP LAN, bukan `127.0.0.1`.
4. Kalau beda jaringan → perlu deploy publik (belum dilakukan; butuh hosting milikmu).
