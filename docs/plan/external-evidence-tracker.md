# External Evidence Tracker — BB-054..BB-060

Item ini **tidak boleh difake**. Status: BLOCKED/EXTERNAL sampai bukti nyata tersedia.
Owner kolom diisi manusia yang ditunjuk (default owner proyek).

| ID | Item | Status | Owner | Bukti yang wajib dikumpulkan | Blocker saat ini |
|---|---|---|---|---|---|
| BB-054 | Pilot shipment nyata | BLOCKED/EXTERNAL | Owner + ops | Pilot agreement/permission bertanda tangan, 1 shipment nyata + evidence dokumen, baseline vs hasil, daftar temuan dengan severity + evidence, otorisasi manusia untuk release | Belum ada shipment/partner nyata |
| BB-055 | Validasi OCR corpus nyata | BLOCKED/EXTERNAL | Owner + reviewer | Labeled test set teranonimkan + versi dataset, accuracy per field, daftar partial/missing, versi parser/model, threshold human review dari data | Belum ada korpus berlabel |
| BB-056 | Wawancara pengguna target | BLOCKED/EXTERNAL | Owner | Catatan wawancara disetujui, pain point dipisah asumsi vs bukti, validasi workflow ≥2 stakeholder, backlog terupdate | Belum ada wawancara |
| BB-057 | Broker/PPJK partner + rule governance | BLOCKED/EXTERNAL | Owner | Minimal 1 partner teridentifikasi + validasi, rule pilot broker-verified dengan source, responsibility matrix, keputusan broker lewat login | Belum ada LOI/partner |
| BB-058 | Unit economics & revenue | BLOCKED/EXTERNAL | Owner + finance | Model biaya dengan usage aktual/asumsi berlabel, uji revenue via interview/LOI/pilot berbayar, sensitivity analysis, tanpa klaim traction dari demo | Belum ada data biaya/revenue nyata |
| BB-059 | Bukti submission kompetisi | IN PROGRESS (dokumen teknis siap; bukti eksternal belum) | Owner | Cek placeholder kritis, traction metric berbukti, label synthetic pada demo, milestone terukur | Metrik traction nyata belum ada |
| BB-060 | Product metrics/release/support | PARTIAL (proses siap, bukti pilot belum) | Owner + ops | `docs/plan/metrics.md`, `docs/plan/release-criteria.md`, feedback pilot terhubung task ID | Belum ada feedback pilot nyata |

## Template feedback pilot → task

| Tanggal | Sumber | Pain point | Evidence | Severity | Task ID | Status |
|---|---|---|---|---|---|---|
| YYYY-MM-DD | Nama/kanal | deskripsi | link/file | S1-S4 | PILOT-001 | open |

## Catatan demo synthetic
Semua data seed demo memakai `data_origin='demo'` dan hanya aktif dengan `BOXBRIDGE_DEMO=1` (dilarang di production).
Dashboard default production tidak mencampur demo. Untuk submission, pastikan setiap screenshot/data demo diberi label "synthetic/demo".
