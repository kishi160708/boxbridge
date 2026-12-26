# Rencana Aksi & Prioritas Berikutnya — Boxbridge

Update: 27 Des 2026. Status owner: **sudah mendaftar lomba** (Track 3). Fokus bergeser dari "mencari ide" ke **mengumpulkan bukti & melengkapi submission**.

## Sudah selesai & terverifikasi (27 Des 2026)

- MVP jalan (`app/`): pre-check HS → checklist izin/dokumen → magic link pabrik → Clean Dispatch → tracker 6 tahap → laporan PDF → 3 bahasa → Bukti Pilot + CSV.
- **Baru (ronde 6):**
  - OCR lokal `rapidocr-onnxruntime` untuk PDF scan & gambar (status `ocr`), terbukti di tes: PDF scan 1 halaman + gambar PNG terbaca dan teraudit.
  - Parsing teks Mandarin (label 发票号码/收货人/海关编码/数量/毛重, angka ¥/CNY) + decode GB18030 untuk file teks.
  - Rekonsiliasi lintas dokumen: qty invoice ↔ packing list; gross weight packing list ↔ B/L; catatan info untuk total non-USD.
  - Status verifikasi aturan (`unverified` vs `broker-verified`) + sumber di API/UI badge — jujur bahwa 12 aturan masih contoh.
  - Tes: `python -X utf8 app/test_smoke.py` → `SMOKE OK`, `DEMO SEED OK`, `OCR IMAGE OK` (exit 0).
- Verifikasi situs lomba: [site-verification-2026-12-27.md](../competition/site-verification-2026-12-27.md).
- Kit pilot siap pakai: [pilot-kit/](pilot-kit/README.md) (template outreach ID/EN/ZH, wawancara broker, LOI, lead tracker, peta bukti rubrik).

## Prioritas 0 — hanya owner (tidak bisa dikerjakan agent)

| # | Aksi | Kenapa | Bukti yang disimpan |
|---|---|---|---|
| P0-1 | Cek **status submission** di Applicant Panel `https://www.hiyep.cn/#/competition` (bukan hanya akun) — pastikan track = Track 3, tim 1–10, ada anggota mahasiswa internasional | Syarat situs: "Each team must include international students" | screenshot status + nomor Team ID (`SFH...`) disimpan di luar repo bila sensitif |
| P0-2 | Kirim pesan ke panitia `cnhiyep@163.com` / WA `+86 17816890686` untuk konfirmasi deadline (situs memuat dua versi: 15 Des 2026 vs early Jan 2027) & kelengkapan berkas | Hindari gugur administrasi | salinan email/chat |
| P0-3 | Lengkapi roster tim (1–10) + CV/role; rekrut minimal 1 mahasiswa internasional/berlatar China bila belum | Rubrik Team 25 + Cross-border 10 | roster di Applicant Panel |
| P0-4 | Hubungi 10 prospek (5 PPJK, 5 importir kosmetik) memakai `pilot-kit/`; target 2–3 shipment pilot nyata | Rubrik Actual Data 30 — satu-satunya yang tidak bisa dibuat-buat | entri shipment + Bukti Pilot + CSV + LOI/chat |

## Prioritas 1 — bisa dibangun agent setelah data masuk

| # | Item | Syarat mulai | Ukuran selesai |
|---|---|---|---|
| P1-1 | Deck v2 (tim, kompetisi, traction pilot, roadmap, ask) | roster tim + minimal 1 hasil pilot | PDF ≤5 MB siap upload Applicant Panel |
| P1-2 | Script pitch 5 menit + bank Q&A juri (10 pertanyaan sulit: data, moat, biaya, aturan) | deck v2 | dokumen + latihan |
| P1-3 | Verifikasi 12 aturan HS ke broker → ubah `verification_status='broker-verified'`, isi `verified_by`/`verified_at`/`source` | broker partner | minimal 3 HS code niche kosmetik terverifikasi + catatan broker |
| P1-4 | Benchmark akurasi OCR pada 10–20 dokumen nyata (field-level precision/recall) | dokumen pilot (anonim) | laporan benchmark; ganti klaim "terbukti" dengan angka nyata |
| P1-5 | Halaman demo publik / video demo 2–3 menit | hosting/kredensial owner | URL demo atau video + QR di deck |

## Prioritas 2 — penguatan produk (setelah P1)

| # | Item | Alasan / catatan |
|---|---|---|
| P2-1 | Import dataset BTKI 2022 lengkap (11.545 kode) dengan kolom sumber & status verifikasi | Masih 12 HS contoh; jangan tampilkan sebagai nasihat final sebelum broker review |
| P2-2 | LLM extraction opsional (provider-agnostic, env var) untuk format dokumen tak lazim + sitasi halaman | Saat ini deterministik OCR+regex; LLM belum ada, jangan diklaim |
| P2-3 | Auth/role + Supabase storage (multi-user) | Baru perlu setelah ada pilot nyata yang menuntut multi-user; MVP lokal cukup untuk demo |
| P2-4 | Integrasi broker/CEISA (via partner, NDA) & tracking kapal | Non-goal sampai ada partner; jangan tanggung sendiri submit kepabeanan |
| P2-5 | Hardening upload (validasi isi file, retensi, rate limit) sebelum online publik | Lihat `docs/plan/architecture.md` bagian keamanan |

## Pertanyaan yang harus dijawab sebelum membangun fitur baru

1. Apakah sudah ada 2–3 shipment nyata yang tercatat? Kalau belum, **fitur baru tidak menambah skor** dibanding pilot nyata.
2. Apakah aturan HS sudah diverifikasi minimal oleh 1 broker? Kalau belum, badge UI tetap "contoh — belum diverifikasi broker".
3. Apakah kelengkapan submission (business plan, deck, CV, dokumen pendukung ≤5 MB) sudah diunggah? Cek dulu sebelum polish produk.

## Metrik gerbang sebelum "selesai"

- 2–3 shipment pilot diproses end-to-end; ≥1 temuan selisih nyata (atau waktu audit turun terukur).
- ≥1 broker menyatakan minat/LOI; ≥1 kesediaan bayar dilaporkan (angka apa adanya).
- Semua klaim di deck/plan punya sumber atau label "target/asumsi".
