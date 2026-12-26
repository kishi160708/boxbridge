# Pilot Offer — Boxbridge × PPJK/Importir (1 halaman)

Dokumen ini untuk dikirim ke calon partner broker/PPJK atau importir. Tujuannya mendapat **2–3 shipment nyata** untuk diuji dan dicatat metriknya (bukti untuk Stage 2–3 lomba).

## Tawaran

Uji coba **gratis** pre-shipment compliance audit untuk 2–3 shipment impor China → Indonesia (prioritas: kosmetik/skincare).

**Yang Boxbridge kerjakan (sebelum kargo berangkat):**
1. Cocokkan HS code produk dengan daftar izin/dokumen yang berlaku (BPOM, SNI, Halal, Kemenkes, Karantina, LARTAS — saat ini contoh referensi; partner broker memverifikasi).
2. Buat checklist dokumen + magic link agar pabrik bisa upload dokumen tanpa login.
3. Audit otomatis dokumen yang diunggah (PDF digital, PDF scan/gambar via OCR lokal, teks Inggris/Indonesia/Mandarin): nomor invoice, HS code, qty, total, consignee, berat; cek selisih dengan data shipment dan antar dokumen (qty invoice↔packing list, berat packing list↔B/L). Status aturan HS ditampilkan apa adanya (`unverified` sampai broker memverifikasi).
4. Terbitkan **Laporan Audit PDF** (read-only link) + tracker 5 tahap clearance yang bisa dibuka tim buyer/broker.

**Yang Boxbridge TIDAK lakukan (di pilot):**
- Tidak submit PIB/PEB ke CEISA — submit tetap oleh broker/PPJK berlisensi.
- Tidak memegang uang, tidak escrow, tidak membayar pabean.
- Tidak memberi nasihat hukum; semua temuan wajib direview manusia.

**Yang diminta dari partner:**
- 1 narahubung (broker/PPJK) untuk verifikasi aturan & review temuan.
- Akses/kirim 2–3 set dokumen shipment nyata (boleh dianonimkan) + izin mencatat metrik agregat.
- Umpan balik 15 menit setelah tiap shipment.

## Metrik yang dicatat per shipment (untuk slide traction)

| Metrik | Cara ukur |
|---|---|
| Jumlah dokumen diperiksa | hitungan sistem |
| Selisih/error tertangkap sebelum kirim | temuan pre-check + audit (HS, qty, total, consignee) |
| Waktu audit per shipment | stopwatch: manual vs Boxbridge |
| Hari lebih cepat vs proses biasa | tanggal dokumen lengkap vs baseline broker |
| Estimasi demurrage dihindari | USD per kasus tertangkap (pakai asumsi konservatif + sumber) |
| Minat lanjut | kesediaan bayar flat fee $150–$400/shipment atau LOI |

Template tabel: `docs/plan/pilot-metrics.csv` (salin per shipment, jangan masukkan data pribadi/dokumen asli ke repo).

## Script singkat menghubungi broker/importir

> Selamat pagi/siang, saya [nama], tim Boxbridge (peserta HIYEP 2026 Track 3). Kami membuat alat audit dokumen pra-kirim untuk impor China→Indonesia, fokus kosmetik: HS code + izin BPOM/Halal, checklist dokumen, dan cek selisih invoice/packing list sebelum barang berangkat. Kami cari 1 broker partner untuk uji coba gratis 2–3 shipment. Kami tidak menyentuh submit CEISA/pembayaran — submit tetap di broker. Apakah boleh kirim 1 halaman contoh laporan audit untuk dilihat?

## Kriteria sukses pilot (minimum untuk lanjut)

- ≥2 shipment nyata diproses lewat aplikasi, ≥1 temuan selisih nyata tertangkap (atau bukti tidak ada selisih dalam waktu < manual).
- ≥1 broker/importir bersedia jadi partner (chat/email/LOI).
- Umpan balik: fitur paling berguna, fitur yang belum perlu, kesediaan bayar.

## Yang belum boleh diklaim

- Angka "74% / $6.5B / $2,478" dari deck belum diverifikasi ulang ke sumber primer.
- "AI 99%" — belum; audit berbasis regex + PyMuPDF + OCR lokal (rapidocr-onnxruntime), LLM belum ada; akurasi pada dokumen nyata belum diukur.
- Aturan HS/izin di aplikasi masih 12 contoh berstatus `unverified`; jangan dijual sebagai database legal.

**Template lengkap & kit pilot:** [pilot-kit/](pilot-kit/README.md).
