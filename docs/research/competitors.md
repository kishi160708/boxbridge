# Riset Pesaing & Prior Art — Trade Compliance / Customs AI

Diambil 26 Des 2026 dari halaman publik masing-masing vendor & direktori pihak ketiga. Klaim angka adalah klaim vendor, belum diuji independen.

## 1. Pemain langsung di Indonesia (broker-side)

| Pemain | Fokus & fitur | Klaim / harga | Implikasi untuk Boxbridge |
|---|---|---|---|
| **JARVIS** — PT Jarvis Teknologi Cerdas, Jakarta ([jar-vis.com/en](https://jar-vis.com/en)) | AI dokumen kepabeanan untuk **PPJK**: baca invoice, AWB, packing list; draft PIB/PEB otomatis; klasifikasi dokumen BC 2.3; validasi HS & LARTAS; hitung BM/PPN/PPh; submit ke **CEISA 4.0**; export Excel; audit log; ERP forwarder; container/vessel/air/truck tracking. | Klaim: 3 orang tangani 120 → 1.200 filing/bulan; free trial 7 hari / 10 AJU / 5 manifest; go-live <24 jam setelah NDA & akses CEISA. Terdaftar Kominfo PSE. | Menjual ke **broker/forwarder** untuk penyusunan PIB pasca-transaksi. Boxbridge di **hulu** (buyer/importir sebelum kirim). Peluang partner: integration/whitelabel atau fokus ke buyer yang tidak mau ganti broker. |
| **Fr8co** — PT Freightco Technology Innovation ([fr8co.ai](https://fr8co.ai)) | Platform AI PPJK: baca dokumen (OCR+LLM hybrid), klasifikasi HS + alasan, tarif BM/PPN/PPnBM, validasi LARTAS, host-to-host **CEISA & INSW**, notifikasi WhatsApp/email, modul **TPS Online** (PLP, gate in/out, inventory; 17–20 API CEISA), multi-bahasa. | Klaim: 99,4% akurasi pengisian field, 30+ forwarder, 10.000+ dokumen/bulan, ISO 27001:2022; TPS Online "wajib CEISA 4.0 per Oktober 2026". | Fitur jauh lebih dalam di kepabeanan; tetap posisi broker-side. **Tidak ada** penawaran buyer-side audit pra-kirim dengan magic link pabrik. Ancaman: ekspansi ke sisi importir. |
| **DeltaSoft** ([deltasoft.id](https://deltasoft.id/solusi/ppjk-customs-broker)) | Software operasional PPJK: job order, data shipment, dokumen, biaya talangan, vendor, penagihan, akuntansi. | Tidak disebut harga. | ERP/billing broker; bukan compliance engine. Kandidat integrasi/partner. |
| **bzone.id** ([bzone.id/en/bzone-engine](https://bzone.id/en/bzone-engine)) | Lapisan kepabeanan yang menghubungkan ERP (SAP, Oracle, Odoo) ke CEISA 4.0/INSW. | — | Integrasi sisi enterprise; tidak menyasar UMKM impor. |
| **API Indonesia** ([apiindonesia.id/produk/hs](https://apiindonesia.id/en/produk/hs)) | API 11.545 kode HS 8 digit BTKI 2022 + tarif bea masuk MFN; data per 11 Nov 2026. | Produk data berbayar (harga cek situs). | Sumber data HS untuk melengkapi basis aturan Boxbridge. |
| **EximPedia.pro** ([eximpedia.pro](https://eximpedia.pro/en)) | Platform intelijen perdagangan & kepabeanan: BTKI AHTN 2022 (klaim 11.702 baris 8 digit), tarif MFN. | — | Sumber data/referensi tambahan. |

## 2. Pemain global (adjacent / bisa masuk Indonesia)

| Pemain | Fokus | Catatan |
|---|---|---|
| **Trademo** ([trademo.com](https://trademo.com/global-trade-management)) | Global Trade Management: klasifikasi HS/HTS/ECCN 140+ negara, trade compliance, supply chain. | Enterprise/global; Indonesia bukan wedge utamanya. |
| **Zonos** | Landed cost & duty/tax untuk e-commerce lintas batas; guaranteed landed cost. | Model harga per order + % duties (panduan pihak ketiga: $2/order + 10% duties/fees; verifikasi ulang). Fokus B2C checkout, bukan izin BPOM/LARTAS. |
| **Avalara Cross-Border** | Perhitungan pajak & bea lintas batas. | Pajak/landed cost; bukan audit dokumen pra-kirim. |
| **Descartes / CargoWise Customs** | Customs & compliance suite untuk forwarder/broker besar. | Berat, enterprise. |
| **SAP GTM / Oracle GTM / E2open (Amber Road)** | GTM enterprise. | Terlalu besar untuk SME importer. |
| **Trackera, KYG Trade, Freehand** | Klasifikasi HS berbasis AI, audit broker, duty recovery. | Fokus ekspor/impor AS; belum menyentuh regulasi Indonesia. |

Direktori pembanding pihak ketiga: [supplychaindesk.com](https://www.supplychaindesk.com/blog/trade-compliance-software/), [gingercontrol.com buyer's guide](https://gingercontrol.com/blog/trade-compliance-software-buyers-guide-2026), [tradecomplianceworkbench.com](https://tradecomplianceworkbench.com/best-trade-compliance-software/), [freehand.ai comparison](https://www.freehand.ai/articles/best-trade-compliance-software).

## 3. Kesimpulan positioning

**Yang sudah ramai:** software AI untuk **PPJK/broker** menyusun PIB/PEB dan submit ke CEISA/INSW (JARVIS, Fr8co), plus ERP/billing broker (DeltaSoft), plus GTM global (Trademo, Zonos, Avalara, Descartes).

**Celah yang diambil Boxbridge:**

1. **Sisi buyer/importir, sebelum kargo berangkat** — bukan pengganti broker. Fokus: mencegah dokumen/izin salah sejak awal sehingga tidak ditahan di pelabuhan.
2. **Niche audit-mandatory** (kosmetik/skincare dulu; lalu pangan olahan, alkes) — regulasi BPOM/SNI/Halal/Karantina/LARTAS per SKU, yang tidak ditangani GTM global.
3. **Magic link pabrik tanpa login** — mengurangi friksi supplier China; belum terlihat di JARVIS/Fr8co (mereka upload dari sisi broker).
4. **Zero-custody, flat fee per shipment** — tidak butuh lisensi escrow/pembayaran; pembayaran langsung buyer→pabrik & broker.

**Ancaman & mitigasi:**

- JARVIS/Fr8co bisa menambah fitur buyer-side → mitigasi: bangun data playbook niche + jaringan broker partner + bukti audit (Audit Vault), bukan sekadar OCR.
- Vendor bisa mengklaim "AI 99%" → jangan ikut perang klaim; diferensiasi di workflow pre-shipment & akurasi aturan Indonesia.
- Integrasi CEISA/INSW resmi butuh akses broker/NDA → mulai sebagai layer di atas broker (kolaborasi), bukan menggantikan submit.

**Sumber:** semua URL di atas diakses 26 Des 2026.
