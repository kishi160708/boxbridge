# Riset Regulasi Impor Indonesia (ringkas, untuk basis aturan Boxbridge)

> **Disclaimer:** ini catatan produk, bukan nasihat hukum. Aturan impor cepat berubah; setiap aturan final untuk klien wajib diverifikasi broker/PPJK LARTAS. Jangan pernah hard-code aturan tanpa sumber & tanggal berlaku.

Diakses 26 Des 2026.

## Alur & syarat dasar importer

- **NIB + API** — setiap importir butuh Business Identification Number yang terdaftar sebagai importer (API-U untuk trading, API-P untuk pemakaian sendiri). Sumber: [eisenholding.com guide 2026](https://www.eisenholding.com/insights/indonesia-import-export-permits/), [complyseek Indonesia](https://complyseek.com/en/country/id).
- **LARTAS (Larangan/Pembatasan)** — daftar barang terbatas yang butuh persetujuan impor dari kementerian/lembaga; diatur Kementerian Perdagangan dan dicek via **INSW**. Sumber: [trade.gov Indonesia — Prohibited and Restricted Imports](https://www.trade.gov/country-commercial-guides/indonesia-prohibited-and-restricted-imports), [emerhub glossary INSW](https://emerhub.com/glossaries/insw/).
- **Permendag No. 16 Tahun 2025** disebut memperbarui pengaturan LARTAS impor (sumber sekunder: [incorp.id post](https://www.facebook.com/incorp.id/posts/1648910479814784/)). Perlu verifikasi teks asli di [peraturan.go.id / kemendag.go.id] sebelum dipakai di database.
- **Permendag No. 20 Tahun 2025** mengatur impor bahan kimia, B3, dan mineral tertentu (sumber: [gpcgateway.com](https://gpcgateway.com/news/detail/indonesia-tightens-import-controls-on-chemicals-new-trade-ministry-regulation-resets-permitting-reporting-and-zone-treatment/MjA5OA%253D%253D)).
- **INSW & CEISA 4.0** — Indonesia National Single Window ([insw.go.id](https://insw.go.id/)) mengintegrasikan perizinan lintas kementerian; CEISA 4.0 adalah sistem Bea Cukai untuk PIB/PEB dll. Integrasi resmi host-to-host tersedia untuk mitra terdaftar; vendor seperti Fr8co/JARVIS melakukan integrasi via NDA & akses broker. ([tfadatabase.org](https://tfadatabase.org/members/indonesia/article-10-4-3), [mandiribahariteknologi.com](https://mandiribahariteknologi.com/en/services/system-integration)).
- **BTKI 2022** — Buku Tarif Kepabeanan Indonesia (AHTN 2022); 11.545 kode HS 8 digit + tarif MFN menurut [apiindonesia.id](https://apiindonesia.id/en/produk/hs) (data 11 Nov 2026), 11.702 baris menurut [EximPedia.pro](https://eximpedia.pro/en). Sumber resmi: [beacukai.go.id/btki-dan-tarif](https://beacukai.go.id/btki-dan-tarif). **Aksi:** impor dataset ini ke `hs_rules` atau integrasikan API-nya; catat versi & tanggal.

## Izin khusus per niche (hipotesis awal untuk validasi)

| Niche | Izin/dokumen kunci | Sumber awal |
|---|---|---|
| Kosmetik & skincare | **Notifikasi BPOM per SKU (NA)**, label Bahasa Indonesia, **Halal** (wajib bertahap; BPJPH) | [halalfoundation.org guide](https://halalfoundation.org/import-laws-regulations-restrictions-indonesia/), pengalaman industri |
| Pangan olahan | **Izin edar BPOM (ML)**, **Halal**, **Karantina**, label gizi | [BPOM Reg. 27/2022 via chemlinked](https://food.chemlinked.com/foodpedia/indonesia-food-regulation) |
| Alat kesehatan | **Izin edar alkes Kemenkes**, kelas risiko | Trade.gov country guide |
| Elektronik/baja/panel surya | **SNI wajib** (Permenperin), **LARTAS/PI** | [WTO trade concerns ID 728](https://tradeconcerns.wto.org/en/stcs?searchParameterSubjectMembers=C360) |
| Makanan/pertanian impor | Izin impor per komoditas (contoh: Pertanian Peru 2026 untuk 57 bahan pakan, efektif 8 Mei 2026) | [USDA GAIN ID2026-0022](https://apps.fas.usda.gov/newgainapi/api/Report/DownloadReportByFileName?fileName=Indonesia+Adds+Import+Licensing+Requirements+for+Feed+Ingredients+of+Plant+Origin+_Jakarta+Indonesia_ID2026-0022.pdf) |

> Aturan di `app/server.py` (12 HS code contoh: BPOM-NA, BPOM-ML, Kemenkes, SNI, Halal, Karantina, LARTAS) adalah **placeholder produk** untuk demo; jangan pernah ditampilkan ke klien sebagai nasihat final.

## Kebutuhan data jangka menengah

1. **HS & tarif**: BTKI 2022 lengkap (11.5k baris) + pembaruan AHTN 2027 bila terbit.
2. **LARTAS**: data barang terbatas + kewajiban izin per HS, dengan sitasi peraturan & tanggal berlaku.
3. **Izin per SKU**: BPOM NA/ML registry check (bila API/resmi tersedia), SNI, Kemenkes, Halal.
4. **Perhitungan bea**: BM MFN, PPN 11%/12% (cek tarif berlaku), PPh impor, PPnBM — model tarif dihitung, bukan ditebak.
5. **Broker-in-the-loop**: setiap rule berstatus `draft → broker-verified` dengan nama verifikator & tanggal.

## Celah regulasi yang harus ditanyakan ke broker partner

- Apakah importir bisa mengajukan sendiri atau harus PPJK? Peran PPJK dalam submit CEISA 4.0.
- Format & proses upload dokumen via INSW untuk izin BPOM/SNI/Halal.
- Kewajiban halal untuk kosmetik impor: tanggal efektif & SKU yang dikecualikan.
- Update LARTAS terakhir (Permendag 2025) untuk bahan baku yang dipakai supplier target.
