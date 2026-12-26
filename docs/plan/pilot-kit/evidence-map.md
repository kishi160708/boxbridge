# Peta Bukti Rubrik HIYEP 100 Poin → Artefak Boxbridge

| Kriteria (bobot) | Bukti yang dicari juri | Artefak yang sudah ada | Yang masih harus dikumpulkan | Lokasi simpan |
|---|---|---|---|---|
| Actual Data and Results (30) | Data keras: transaksi, order, views, penjualan | Aplikasi mencatat dokumen diterima/terbaca, temuan audit, menit manual vs Boxbridge, kesediaan bayar, status partner (`/api/export/pilot.csv`, form Bukti Pilot) | **2–3 shipment pilot nyata** + minimal 1 broker partner (LOI/chat) + 1 temuan selisih nyata; angka agregat tanpa data pribadi | `docs/plan/pilot-metrics.csv` (salin ringkasan) + screenshot/PDF report |
| Team's Resources and Abilities (25) | Komposisi tim, channel, supply chain, funding, kemampuan | Riset koridor China→Indonesia, UI 3 bahasa, SOP workflow, model finansial | Nama/rol/CV tim (1–10, wajib ada mahasiswa internasional), advisor/broker partner, akses supplier | Slide tim di deck v2 + `docs/competition/` |
| Text and Competition Performance (20) | Logika bisnis, positioning, PPT, presentasi & Q&A | `docs/plan/business-plan.md`, model 3 skenario, `docs/research/competitors.md`, `docs/competition/track-3.md` | Deck v2 (tim, traction, roadmap, ask), script pitch 5 menit, bank Q&A, file PDF ≤5 MB | `docs/plan/` + folder submission |
| Creative Expression (15) | Keunikan, inovasi desain, kemajuan AI, kebaruan model | MVP jalan: pre-check HS, magic link pabrik, audit otomatis (PDF digital, OCR lokal, teks Mandarin GB18030, rekonsiliasi lintas dokumen), laporan PDF, UI 3 bahasa, badge status verifikasi aturan | Demo video/screen recording publik, benchmark akurasi OCR pada 10–20 dokumen nyata | Repo + demo video |
| Cross-border Incorporation (10) | Pemanfaatan bahasa ibu & latar budaya mahasiswa internasional; kecocokan kebiasaan pengguna luar negeri | UI ID/EN/ZH, template WhatsApp, dukungan teks Mandarin, narasi jembatan China–Indonesia | Anggota tim lintas budaya + bukti penggunaan di kedua sisi (pabrik China & importir Indonesia) | Deck v2 + pilot log |

## Status bukti (per 27 Des 2026)

- **Sudah:** prototipe berjalan + smoke test (termasuk OCR & Mandarin), business plan draft, model finansial, riset pesaing/regulasi, repo publik semi-private.
- **Belum:** pilot nyata, LOI partner, verifikasi aturan oleh broker, roster tim, deck v2, akurasi OCR pada dokumen nyata.

## Aturan kejujuran

- Jangan tulis angka traction yang belum terjadi. Semua forecast di business plan adalah target.
- Semua klaim AI harus menyebut batasan: OCR lokal rapidocr-onnxruntime 1.2.3, parser regex deterministik, belum LLM, wajib review manusia.
- Jangan tampilkan data klien nyata di repo publik atau layar presentasi.
