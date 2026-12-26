# Pilot Kit — Boxbridge

Tujuan: mendapatkan **2–3 shipment pilot nyata** (prioritas kosmetik/skincare China → Indonesia) dan **bukti metrik** untuk rubrik *Actual Data and Results* (30 poin) HIYEP Track 3.

> **Aturan aman:** repo ini **publik**. Jangan pernah menulis nama orang, nomor telepon/email pribadi, nomor dokumen klien, atau isi dokumen asli ke repo. Simpan kontak asli di luar repo (spreadsheet pribadi); di repo cukup kode/alias (mis. `PPJK-01`).

## Isi kit

| File | Untuk apa | Siapa yang pakai |
|---|---|---|
| [outreach-messages.md](outreach-messages.md) | Template pesan WhatsApp/email ke broker/PPJK, importir, supplier (ID/EN/ZH) + follow-up | Owner/operator |
| [broker-interview.md](broker-interview.md) | 10 pertanyaan validasi aturan + baseline (menit manual) + kesediaan bayar | Owner saat call/chat |
| [loi-template.md](loi-template.md) | Surat minat non-binding (EN/ID) untuk partner pilot | Owner ↔ broker |
| [lead-tracker.csv](lead-tracker.csv) | Pelacak prospek (unduh/salin ke spreadsheet pribadi) | Owner |
| [evidence-map.md](evidence-map.md) | Peta rubrik 100 poin → bukti konkret yang harus dikumpulkan | Owner/operator |

## Alur 7 hari (ringkas)

1. **Hari 1** — pilih 10 target: 5 PPJK/forwarder kecil-menengah (Jakarta/Surabaya/Batam), 5 importir brand kosmetik/skincare yang aktif dari China (marketplace/Instagram/LinkedIn). Catat di lead tracker pribadi.
2. **Hari 2–3** — kirim pesan pembuka (lihat `outreach-messages.md`). Tawarkan: gratis, 2–3 shipment, tidak menggantikan broker, submit CEISA tetap di broker.
3. **Hari 3–5** — saat ada yang merespons, jalankan call 15 menit dengan `broker-interview.md`; minta 1 set dokumen contoh (boleh dianonimkan) dan izin mencatat metrik.
4. **Hari 5–7** — buat shipment di aplikasi Boxbridge, kirim magic link ke pabrik/supplier, unggah dokumen nyata, simpan "Bukti Pilot" (menit manual vs Boxbridge, kesediaan bayar, status partner), ekspor CSV dan bagikan laporan PDF.
5. **Hari 7** — kumpulkan bukti: minimal 1 broker partner (chat/email/LOI) + 2 shipment diproses + 1 temuan selisih nyata (atau waktu hemat terukur).

## Metrik minimum yang harus tercatat per shipment

- Dokumen wajib vs diterima vs terbaca otomatis (termasuk OCR).
- Jumlah temuan error/warn yang ditangkap sebelum kirim (HS, qty, total, consignee, lintas dokumen).
- Menit audit manual (baseline) vs menit Boxbridge, plus sumber cara mengukurnya (stopwatch/estimasi broker).
- Kesediaan bayar (USD/shipment) dan status partner (`lead/pilot/paid/loi/churn`).
- Catatan kualitatif: fitur paling berguna, fitur yang belum perlu, hambatan.

## Jangan lakukan

- Jangan janjikan "akurasi 99%" atau "menggantikan broker"; aturan HS di aplikasi masih **contoh belum diverifikasi broker** (UI sudah menampilkan badge status).
- Jangan minta kredensial akun broker/CEISA atau akses pembayaran.
- Jangan unggah dokumen asli klien ke repo/issue GitHub.
- Jangan paksakan pilot bila broker menganggap Boxbridge pesaing; cari broker yang melihatnya sebagai alat bantu pra-kirim.
