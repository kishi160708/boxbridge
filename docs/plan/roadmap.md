# Roadmap & Status Boxbridge

Update: 26 Des 2026.

## Status sekarang

- [x] Pitch deck 13 halaman diekstrak & diarsipkan (`docs/competition/deck-extract.md`).
- [x] Info kompetisi + Track 3 + rubrik + jadwal dikumpulkan (`docs/competition/`).
- [x] Riset pesaing (JARVIS, Fr8co, DeltaSoft, Trademo, Zonos, dll) & tools 2026 (`docs/research/`).
- [x] MVP berjalan: pre-check HS → checklist izin/dokumen → magic link pabrik → upload file nyata → Clean Dispatch → tracker 6 tahap → event log (`app/`).
- [x] Smoke test end-to-end lulus; UI diverifikasi di Chrome (0 console error).
- [x] Repo GitHub publik dengan aturan kolaborasi semi-private + skill proyek terpasang.
- [x] Audit dokumen v1 (27 Des 2026): OCR lokal untuk PDF scan & gambar, parsing teks Mandarin (GB18030), rekonsiliasi lintas dokumen (qty invoice↔packing list, berat packing list↔B/L), status verifikasi aturan + sumber di UI/API.
- [x] Kit pilot (27 Des 2026): template outreach ID/EN/ZH, panduan wawancara broker, LOI, lead tracker, peta bukti rubrik (`docs/plan/pilot-kit/`) + `action-plan.md`.
- [x] Verifikasi ulang situs lomba 27 Des 2026 (`docs/competition/site-verification-2026-12-27.md`).

## Sedang dikerjakan / berikutnya

| Prioritas | Item | Output | Status |
|---|---|---|---|
| P0 | Konfirmasi eligibility & deadline ke panitia `cnhiyep@163.com` / WhatsApp | Bukti tertulis (email/chat) | **Belum** — penghambat utama |
| P0 | Bentuk tim minimal 3 orang dengan ≥1 mahasiswa internasional (verifikasi syarat) | Daftar tim + peran | **Belum** |
| P0 | Registrasi di Applicant Panel | Akun + submission deck | **Belum** |
| P1 | Validasi 12 aturan HS + dokumen ke broker/PPJK nyata | Aturan berstatus `broker-verified` + sumber peraturan | **Belum** |
| P1 | 2–3 broker partner (LOI/WA) + 1 supplier pilot | Surat/kesediaan + 2–3 shipment pilot di aplikasi | **Belum** |
| P1 | Business plan 10–12 hal + model finansial | `docs/plan/business-plan.md` + `docs/plan/model.py`/`model.json` | **Draft v0.1** (26 Des 2026): angka dari model 3 skenario; tim & data pilot belum diisi |
| P1 | Update pitch deck: tim, kompetisi, traction, roadmap, ask | PDF deck v2 | **Belum** |
| P2 | **Pilot kit**: Laporan Audit PDF read-only (share_token terpisah dari token upload) + pilot offer + tabel metrik | `#/report/<share_token>`, `docs/plan/pilot-offer.md`, `pilot-metrics.csv` | **Selesai** |
| P2 | **Efisiensi**: WA share link pabrik & laporan, export CSV metrik pilot + kartu bukti, host LAN (`BOXBRIDGE_HOST`), CI GitHub Actions, SOP (`docs/plan/workflow.md`) | endpoint `/api/export/pilot.csv`, UI, `.github/workflows/ci.yml` | **Selesai** |
| P2 | Audit dokumen v1: OCR PDF scan/gambar (RapidOCR lokal) + teks Mandarin + lintas dokumen + badge status aturan | `_extract_text`, `_parse_doc`, `_audit` di `app/server.py` + UI | **Selesai** (27 Des 2026; `SMOKE OK`, `DEMO SEED OK`, `OCR IMAGE OK`) |
| P2 | LLM extraction untuk format dokumen tak lazim (opsional) + benchmark akurasi OCR pada 10–20 dokumen nyata | Hasil benchmark field-level | **Belum** — butuh dokumen nyata dari broker |
| P2 | Dataset BTKI 2022 lengkap / API HS (apiindonesia.id dsb.) | `hs_rules` ≥ 11.545 kode + tarif | **Belum** |
| P2 | Migrasi produksi Next.js + Supabase (auth, storage, RLS) | App multi-user online | **Belum** |
| P3 | Integrasi broker/CEISA via partner; tracking kapal | Integrasi | **Belum** |

## Keputusan yang sudah diambil

1. **Wedge:** pre-shipment compliance audit untuk niche audit-mandatory (kosmetik dulu), koridor China → Indonesia; bukan marketplace, bukan escrow.
2. **Model harga:** flat fee per shipment audit ($150–$400 — uji willingness-to-pay lewat pilot).
3. **Broker sebagai partner, bukan target disrupsi** (beda dengan JARVIS/Fr8co yang menjual ke broker).
4. **MVP stdlib dulu, migrasi Next.js+Supabase setelah validasi** (lihat `architecture.md`).
5. **Data aturan tidak boleh dikarang**; semua rule perlu sumber + verifikasi broker.

## Risiko terbuka

- **Deadline:** situs acara bilang awal Jan 2027, tetapi beberapa sumber bilang tutup 15 Des 2026 — segera hubungi panitia.
- **Eligibility:** acara menyasar mahasiswa internasional yang kuliah di China (lulusan ≤10 tahun); konfirmasi posisi user.
- **Ukuran tim:** sumber berbeda (1–10 vs 3–10), minimal wajib ada mahasiswa internasional.
- **Data aturan:** regulasi LARTAS/BPOM/Halal berubah (Permendag 16/2025, Permendag 20/2025, aturan pakan Mei 2026); butuh pembaruan berkala.
- **Kompetisi:** JARVIS & Fr8co sudah dalam & berpelanggan; Boxbridge harus buktikan wedge buyer-side + niche.
