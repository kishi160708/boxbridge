# Simulasi Boxbridge — Impor Barang dari Hangzhou ke Indonesia

Semua data di simulasi ini **fiktif tetapi realistis**: nama PT importir, supplier Hangzhou, nomor invoice,
kapal, dan nilai transaksi dibuat-buat. HS code dan izin mengikuti basis aturan demo aplikasi (bukan nasihat
kepabeanan). Tujuannya agar Anda bisa mencoba seluruh alur Boxbridge dari awal tanpa barang/company asli.

## 1. Skenario simulasi (6 shipment)

| Kode | Importir (fiktif) | Supplier Hangzhou (fiktif) | Barang | HS | Nilai simulasi | Stage awal | Yang bisa dicoba |
|---|---|---|---|---|---|---|---|
| A | PT Surya Nusantara Energi | Hangzhou Sunlink New Energy Technology Co., Ltd. | Panel Surya Monokristalin 550Wp, 120 pcs | 8541.43.00 | USD 17.100 | Released | Contoh selesai: dokumen, evidence customs/clearance, pilot metrik, komentar, report |
| B | PT Kosmetika Ayu Nusantara | Hangzhou Meili Cosmetics Co., Ltd. | Vitamin C Brightening Serum 30ml, 2.400 pcs | 3304.99.00 | USD 9.120 | In Transit | Invoice hasil scan OCR, confidence, tombol **Lihat kotak** (bbox), tracking event, komentar |
| C | PT Elektronika Jaya Mandiri | Hangzhou Zhineng Power Technology Co., Ltd. | Battery Pack Li-ion 48V 20Ah, 300 pcs | 8507.60.90 | USD 6.600 | Permits Filed | Klik **Lanjut Tahap** ke In Transit, lalu evidence customs |
| D | PT Rasa Timur Nusantara | Hangzhou Chaxiang Food Co., Ltd. | Instant Matcha Latte Premix 1kg, 500 carton | 2106.90.99 | USD 9.000 | Documents Verified | Klik **Clean Dispatch** ke Permits Filed |
| E | PT Merah Putih Medika | Hangzhou Aopu Medical Instrument Co., Ltd. | Portable Nebulizer Medis, 250 unit | 9018.90.90 | USD 7.125 | Pre-Check (blocked) | Fail-closed: rule belum verified, dokumen izin kurang, temuan qty invoice 240 vs shipment 250; latihan review broker |
| F | PT Langkah Nyaman | Hangzhou Kangfu Footwear Co., Ltd. | Sandal EVA Ringan, 1.200 pasang | 6403.99.90 | USD 5.100 | Pre-Check | Latihan upload dokumen yang belum ada lewat UI/link magic |

Semua shipment memakai rute **Hangzhou (supplier) → Pelabuhan Ningbo, CN → Tanjung Priok, ID**.
Nilai, izin, dan tahap di atas hanya untuk demo.

## 2. Siapkan simulasi dari awal (PowerShell, Windows)

Jalankan dari root repo:

```powershell
cd "D:\Projects\Boxbridge Startup Competition"

# Isolasi data simulasi supaya DB asli tidak tersentuh
$env:BOXBRIDGE_DB = "$PWD\sim\hangzhou.db"
$env:BOXBRIDGE_UPLOADS = "$PWD\sim\uploads"

# Buat ulang DB + uploads + manifest dari nol
python -X utf8 app\simulate_hangzhou.py --reset
```

Output yang diharapkan:

```text
SIMULASI HANGZHOU SIAP
- A [Released] 8541.43.00 Panel Surya Monokristalin 550Wp (120 pcs) | allow []
- B [In Transit] 3304.99.00 Vitamin C Brightening Serum 30ml (2.400 pcs) | allow []
- C [Permits Filed] 8507.60.90 Battery Pack Li-ion 48V 20Ah (300 pcs) | allow []
- D [Documents Verified] 2106.90.99 Instant Matcha Latte Premix 1kg (500 cartons) | allow []
- E [Pre-Check] 9018.90.90 Portable Nebulizer Medis (250 units) | block ['rule_unverified', 'missing_doc', 'open_finding', 'open_finding']
- F [Pre-Check] 6403.99.90 Sandal EVA Ringan (1.200 pasang) | block ['missing_doc', ...]
```

Manifest `sim\hangzhou-simulation.json` berisi daftar shipment + link capability (upload/report/review) untuk
dipakai saat simulasi. File `sim\` masuk `.gitignore` (data lokal, jangan di-commit).

## 3. Jalankan web

Mode development + demo (data `data_origin=demo`):

```powershell
$env:BOXBRIDGE_DEMO = "1"
python -X utf8 app\server.py
```

Buka **http://127.0.0.1:8791** di browser. Alternatif satu perintah (seed + server sekaligus):

```powershell
python -X utf8 app\simulate_hangzhou.py --reset --serve --port 8791
```

Di mode development tidak perlu login. Di production simulasi ini TIDAK dipakai (production wajib auth,
`BOXBRIDGE_DEMO=0`, dan DB terpisah).

## 4. Simulasi langkah demi langkah

### 4.1 Dashboard
- KPI menampilkan 6 shipment simulasi: 1 Released, 1 In Transit, 2 blocked, dll.
- Di bawah tabel shipment ada tabel **Akurasi field (proxy)** (`field_metrics`) untuk data `demo`:
  extracted, override, override %, rata-rata confidence, low-confidence %, accuracy proxy (`1 - override_rate`).
- Export CSV: tombol **Export CSV** (`/api/export/pilot.csv?data_origin=demo`).

### 4.2 Skenario A — shipment selesai (Released)
1. Klik baris **BX-HZ-A-001** (PT Surya Nusantara Energi).
2. Periksa dokumen 7/7 diterima, audit bersih, riwayat tahap sampai **Released**, evidence customs & clearance.
3. Lihat kartu **Data pilot**: partner PPJK simulasi, baseline 50 menit → Boxbridge 14 menit (hemat 36 menit,
   72%), willingness to pay USD 250.
4. Scroll ke **Komentar**, tambah komentar baru untuk melihat kolaborasi.
5. Klik **Laporan (PDF/print)** atau salin link laporan read-only dari manifest (`report_url`).

### 4.3 Skenario B — OCR + bbox preview (In Transit)
1. Klik **BX-HZ-B-001** (PT Kosmetika Ayu Nusantara).
2. Di kartu **Audit Dokumen**, invoice berstatus **OCR** (dari PDF scan). Ada info confidence dan tombol
   **Lihat kotak: total** (bbox field).
3. Klik tombol tersebut → modal menampilkan render halaman PDF + kotak hijau di area field yang terbaca.
   Tekan **Esc** atau klik luar modal untuk menutup.
4. Lihat kartu **Tracking**: event kapal simulasi muncul dengan label belum terverifikasi.
5. Tambah komentar; coba juga buka `review_url` dari manifest untuk melihat halaman review broker.

### 4.4 Skenario C — lanjut tahap + evidence (Permits Filed → In Transit → Customs → Released)
1. Buka **BX-HZ-C-001** (PT Elektronika Jaya Mandiri), klik **Lanjut Tahap** → stage 3 (In Transit).
2. Klik **Lanjut Tahap** lagi → akan ditolak 400 karena gate butuh evidence customs. Ini perilaku fail-closed.
3. Catat evidence customs lewat terminal (mode dev tidak perlu token):

```powershell
$body = @{ kind = "customs"; note = "SPPB simulasi terverifikasi"; evidence_ref = "SPPB-SIM-C" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8791/api/shipments/3/evidence" `
  -ContentType "application/json" -Body $body | Out-Null
```

4. Reload halaman detail → klik **Lanjut Tahap** → stage 4 (Customs & Duties). Lalu catat evidence clearance
   dan lanjut stage 5 (Released hanya bisa oleh role system_admin/compliance_reviewer; di dev Anda system_admin):

```powershell
$body = @{ kind = "clearance"; note = "Dokumen pelepasan simulasi"; evidence_ref = "REL-SIM-C" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8791/api/shipments/3/evidence" `
  -ContentType "application/json" -Body $body | Out-Null
```

### 4.5 Skenario D — Clean Dispatch (Documents Verified → Permits Filed)
1. Buka **BX-HZ-D-001** (PT Rasa Timur Nusantara), klik **Clean Dispatch**.
2. Stage naik ke 2 (Permits Filed) karena semua dokumen (base + izin BPOM-ML/HALAL/KARANTINA) lengkap dan
   aturan sudah terverifikasi.

### 4.6 Skenario E — blocked: perbaiki 3 masalah (latihan lengkap)
Buka **BX-HZ-E-001** (PT Merah Putih Medika). Gate menampilkan 3 jenis blocker:
`rule_unverified`, `missing_doc` (izin Kemenkes), `open_finding` (qty invoice 240 vs shipment 250).

1. **Verifikasi rule HS 9018.90.90** (di DB simulasi yang sama):

```powershell
$env:BOXBRIDGE_DB = "$PWD\sim\hangzhou.db"
python -X utf8 app\rule_admin.py verify --hs 9018.90.90 --by "Broker Simulasi" `
  --source "Simulasi internal - bukan broker nyata" --note "verifikasi simulasi"
```

2. **Upload dokumen izin yang kurang**: di detail shipment klik tombol **Upload** pada
   *Izin Edar Alkes (Kemenkes)*; buat file teks misal `permit_kemenkes_ak.txt` isinya
   `CERTIFICATE KEMENKES-AK` lalu pilih file itu. (Upload menerima PDF/gambar valid atau teks.)
3. **Review temuan qty**: di detail shipment buka link review (`review_token` ada di manifest / kotak review),
   isi nama reviewer `Budi PPJK (simulasi)`, pilih **Dismiss** atau **Override** untuk dua temuan qty
   (catatan: **Confirm** tetap membiarkan temuan terbuka sebagai blocker), kirim.
4. Kembali ke detail → reload. Gate harus `allow` (0 blocker). Klik **Lanjut Tahap** / **Clean Dispatch**
   sesuai keinginan untuk melihat alur lanjut.

### 4.7 Skenario F — upload dokumen sendiri (Pre-Check)
Buka **BX-HZ-F-001** (PT Langkah Nyaman). Invoice & packing list sudah ada; dokumen yang belum:
B/L, COO, API-U, Sertifikat SNI. Klik tombol **Upload** pada masing-masing dokumen dan pilih file teks/PDF
sederhana (misal file `bl.txt`, `coo.txt`, `api.txt`, `sni.txt`). Setelah lengkap, gate jadi `allow`,
lalu klik **Lanjut Tahap** / **Clean Dispatch**.

## 5. Reset / ulangi simulasi

```powershell
$env:BOXBRIDGE_DB = "$PWD\sim\hangzhou.db"
$env:BOXBRIDGE_UPLOADS = "$PWD\sim\uploads"
python -X utf8 app\simulate_hangzhou.py --reset
```

Hentikan server (Ctrl+C) sebelum reset jika perlu; DB/uploads simulasi akan dibuat ulang bersih.

## 6. Verifikasi otomatis simulasi

```powershell
python -X utf8 app\test_simulation.py
```

Test memeriksa: 6 shipment tersedia via HTTP, stage A..F benar, A Released + pilot, B OCR provenance +
preview PNG, E blocker fail-closed, F dokumen belum lengkap, analytics demo `field_metrics`, dan link
share/review manifest tetap valid.
