# Sumber Regulasi Resmi & Rule Governance

Status: kajian sumber; **belum ada rule yang diklaim final tanpa verifikasi broker/PPJK**.

## Sumber resmi

- JDIH Kementerian Perdagangan: https://jdih.kemendag.go.id/ — acuan Permendag, termasuk **Permendag No. 18 Tahun 2026** (perubahan kedua Permendag No. 16 Tahun 2025, berlaku 4 Juni 2026) yang menyentuh perizinan impor, perpanjangan PI, Laporan Surveyor, dokumen PIB, laporan realisasi impor, dan sanksi administratif.
- Bea Cukai — BTKI & Tarif: https://www.beacukai.go.id/btki-dan-tarif — referensi BTKI 2022 (PMK 26/2022 sebagaimana diubah PMK 10/2024). Jangan mengklaim BTKI 2027 tanpa publikasi resmi.
- Indonesia National Single Window: https://insw.go.id/

## Governance fields (`hs_rules`)

`hs_code`, `jurisdiction`, `regulation_number`, `article_or_attachment`, `official_source_url`, `source`, `content_hash`, `effective_from`, `effective_to`, `product_scope`, `business_condition`, `permits`, `notes`, `broker_verifier` (`verified_by`), `verified_at`, `verification_status`, `version`.

Aturan tanpa sumber resmi atau verifikasi manusia tetap `unverified` dan memblokir gate sampai direview/waiver.

## Target pilot

Pilih **3–5 HS code dalam satu niche**, minta PPJK/broker memeriksa tiap persyaratan dan mencatat nomor pasal/lampiran + URL sumber + tanggal berlaku. Lebih baik 5 rule terverifikasi daripada 11.000 rule tanpa verifikasi.

Perubahan rule global melalui `POST /api/regulatory-updates` dan wajib **dual approval** dua akun `platform_admin` berbeda; tenant `compliance_reviewer` tidak dapat mengubah master global.
