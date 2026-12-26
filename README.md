# Boxbridge

Pre-shipment compliance dan live clearance tracker untuk importir barang teregulasi dari China ke Indonesia.

Masuk ke **Track 3 — Cross-border Innovation Main Track** pada HIYEP *Sail From Hangzhou 2026 Global Youth Cross-Border E-Commerce Entrepreneurship and Innovation Competition*.

> **Status:** prototipe. Aturan HS di repo ini adalah contoh referensi, bukan nasihat hukum. Semua aturan final wajib diverifikasi broker/PPJK.

## Isi repo

```
app/                        MVP berjalan (Python stdlib + SQLite + SPA statis)
docs/competition/           Info lomba: ringkasan, Track 3, rubrik, jadwal, ekstrak deck
  Boxbridge-Pitch-Deck.pdf
docs/research/              Pesaing, regulasi impor Indonesia, riset tools & stack 2026
docs/plan/                  Arsitektur, roadmap, status
.opencode/skills/           Skill kerja untuk agent di repo ini (humanizer, unslop, dll)
```

## Jalankan MVP

```powershell
cd app
python server.py
# buka http://127.0.0.1:8791   (ganti port: set BOXBRIDGE_PORT=xxxx)
```

Tes end-to-end:

```powershell
cd app
python -X utf8 test_smoke.py
# SMOKE OK: {"total": 4, "released": 0, "in_transit": 1, "missing_docs": 9, ...}
```

Alur yang sudah jalan: pre-check HS → checklist izin & dokumen (BPOM, SNI, Halal, Kemenkes, Karantina, LARTAS) → magic link pabrik untuk upload tanpa login → **audit dokumen otomatis v0** (ekstraksi teks PDF/file teks + cek selisih HS, total, qty, consignee) → Clean Dispatch (hanya lolos kalau dokumen wajib lengkap dan tidak ada temuan level error audit) → tracker 6 tahap → riwayat aktivitas → **Laporan Audit PDF** read-only (`#/report/<share_token>`, tombol Print/Simpan PDF).

**Bahasa:** UI dan laporan bisa diganti 3 bahasa (Indonesia / English / 简体中文) lewat tombol `ID · EN · 中文` di header; pilihan tersimpan di browser. Pesan temuan audit & error dari server diterjemahkan di sisi tampilan.

**Bukti pilot:** di halaman shipment ada form **Bukti Pilot** (partner, waktu audit manual vs Boxbridge, sumber baseline, kesediaan bayar, status partner, catatan). Dashboard menampilkan total *Menit hemat dari pilot*; CSV export (`/api/export/pilot.csv`) menyertakan kolom `partner`, `baseline_minutes`, `boxbridge_minutes`, `minutes_saved`, `willingness_to_pay_usd`, `partner_interest`; laporan cetak menampilkan bagian Pilot Evidence bila data terisi. Seed demo berisi contoh data pilot (ditandai demo).

## Dokumen kunci

- [Info lomba & kontradiksi jadwal](docs/competition/overview.md) — **baca ini dulu sebelum daftar**
- [Track 3](docs/competition/track-3.md)
- [Rubrik & rencana bukti](docs/competition/rubric-and-schedule.md)
- [Ekstrak pitch deck](docs/competition/deck-extract.md)
- [Pesaing: JARVIS, Fr8co, DeltaSoft, Trademo, Zonos, dll](docs/research/competitors.md)
- [Regulasi impor Indonesia](docs/research/indonesia-import-compliance.md)
- [Tools, AI ekstraksi dokumen, tech stack](docs/research/tools-and-stack.md)
- [Business plan draft (English, 26 Des 2026)](docs/plan/business-plan.md) + [model finansial 3 skenario](docs/plan/model.py) (jalankan: `python docs/plan/model.py`)
- [Arsitektur](docs/plan/architecture.md)
- [Pilot offer 1 halaman (untuk broker/importir)](docs/plan/pilot-offer.md)
- [SOP alur kerja efisien](docs/plan/workflow.md)
- [Roadmap & status](docs/plan/roadmap.md)

## Aturan kolaborasi (repo publik semi-private)

Repo ini publik supaya orang yang dikirimi link bisa membaca, tetapi:

- Hanya owner dan kolaborator yang diundang yang bisa push.
- Branch `main` dilindungi: perubahan dari kolaborator masuk lewat Pull Request + review owner.
- Jangan tulis kredensial, kunci API, data pribadi, atau dokumen klien nyata di repo ini.
- Jangan tambahkan deskripsi/topik repo agar tidak muncul di pencarian GitHub (tidak bisa 100% mencegah indeks mesin pencari; jangan taruh hal yang benar-benar rahasia).

Untuk memberi akses tulis: owner mengundang username GitHub sebagai collaborator dengan permission `Write` lewat Settings → Collaborators, atau:

```powershell
gh api -X PUT repos/kishi160708/boxbridge/collaborators/<username> -f permission=push
```

## Lisensi

Belum ada lisensi open source. Semua hak dipegang owner proyek; jangan mendistribusikan ulang tanpa izin.
