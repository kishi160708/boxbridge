# Riset Tools, AI, & Tech Stack (2026)

Diakses 26 Des 2026. Ini catatan keputusan, bukan daftar semua produk.

## 1. Stack rekomendasi untuk produksi

Rekomendasi industri 2026 konsisten: **Next.js (App Router) + TypeScript + Tailwind CSS + shadcn/ui + Supabase (Postgres, Auth, Storage, RLS) + TanStack Query**, deploy Vercel. Sumber: [makerkit.dev SaaS stack 2026](https://makerkit.dev/blog/saas/saas-stack-2026), [adeptdev.io best SaaS stack 2026](https://www.adeptdev.io/blogs/the-best-saas-tech-stack-in-2026), [craxinno.com](https://craxinno.com/blogs/best-tech-stack-saas-startup-2026), [shiptemplates.com starter kits](https://shiptemplates.com/blog/best-nextjs-saas-boilerplates).

- **Frontend/Fullstack:** Next.js 16 / React 19 / TypeScript / Tailwind v4 / shadcn/ui.
- **Data & auth:** Supabase (Postgres + Auth + Storage + Row Level Security) — cocok karena buyer, pabrik (magic link), dan broker butuh akses berbeda.
- **Data fetching:** TanStack Query; validasi Zod.
- **AI/OCR:** lihat bagian 2.
- **Observability:** Sentry (error) + PostHog (produk); email Resend.
- **CI:** GitHub Actions (smoke test + lint + build).
- **Bayar (fase lanjut):** Stripe / Xendit untuk flat fee; tetapi model awal "zero custody — direct bank pay" tidak butuh payment gateway di MVP.

**Keputusan sekarang (lean):**

- **MVP pilot tetap `app/`** (Python stdlib + SQLite + HTML/CSS/JS, tanpa dependensi). Alasan: sudah terbukti jalan (smoke test + browser), bisa dipakai demo/pilot besok, tanpa kredensial cloud.
- **Migrasi ke Next.js + Supabase** dilakukan setelah ada 2–3 pilot yang membuktikan alur & butuh multi-user (buyer login, role broker, storage aman). Jangan migrasi hanya demi gengsi stack.
- Kontrak API & skema data di `app/server.py` dipertahankan agar migrasi tidak mengubah alur.

## 2. Ekstraksi dokumen (invoice, packing list, B/L) — kandidat tools

| Tool | Jenis | Catatan (dari sumber 2026) |
|---|---|---|
| **Docling** (IBM) | Open-source, lokal | Parsing layout + OCR; cocok untuk mulai tanpa biaya API; kualitas tergantung kualitas scan |
| **PaddleOCR** | Open-source, lokal | OCR multilingual (Inggris, Mandarin, Indonesia); butuh pipeline field extraction sendiri |
| **Google Document AI** | Cloud API | Gemini layout parser; akurasi kuat untuk dokumen kompleks |
| **Azure Document Intelligence / AWS Textract** | Cloud API | Mature untuk form/invoice; ekosistem enterprise |
| **Reducto** | Cloud API khusus dokumen | Extraction berbasis schema + Sitasi; klaim pihak ketiga $20/1.000 halaman (Extract) |
| **Extend.ai** | Cloud API | Peringkat tinggi untuk akurasi ekstraksi; harga per halaman |
| **LlamaExtract** | Cloud API | Tier hemat dikutip $10/1.000 halaman (perlu cek harga resmi) |
| **Mistral OCR** | Cloud API | OCR + layout |

Sumber: [reducto.ai guide](https://reducto.ai/guides/best-document-ai-platforms-apis), [extend.ai best document extraction API](https://extend.ai/resources/best-document-extraction-api), [extend.ai accuracy rankings Nov 2026](https://extend.ai/resources/document-extraction-api-accuracy-rankings), [nace.ai comparison](https://nace.ai/blog/best-document-extraction-api), [airparser.com](https://airparser.com/blog/best-document-parsing-tools-2026/), [foxit developer guide](https://developer-api.foxit.com/developer-blogs/api-guides-tutorials/best-document-parsing-apis/).

**Rencana ekstraksi fase 2 (urutan uji):**

1. **Docling/PaddleOCR lokal** pada 10–20 contoh dokumen nyata dari broker; ukur field-level accuracy.
2. Bila akurasi < target (mis. 95% untuk field kritis) → coba **Google Document AI** atau **Reducto/Extend** (schema: invoice_no, date, seller, buyer, currency, items[{description, qty, unit_price, amount}], hs_code, incoterm, port_of_loading, port_of_discharge, gross_weight).
3. **Cross-document reconciliation** (deterministik): qty & nilai invoice vs packing list vs B/L; nama buyer/consignee; HS code vs deskripsi; total CIF.
4. **Human-in-the-loop wajib**: semua hasil AI berstatus `perlu review` sebelum dikirim ke broker; simpan sumber (halaman/frasa) & confidence.

## 3. Prinsip "AI yang benar" untuk produk ini

- **Aturan deterministik** untuk kalkulasi uang/tarif/checklist izin — LLM hanya untuk ekstraksi & ringkasan bersitasi.
- **Jangan pernah mengarang izin/tarif.** Setiap aturan punya sumber peraturan, tanggal berlaku, dan status verifikasi broker.
- **Confidence & audit trail**: simpan model, prompt, versi, timestamp, dan dokumen asli.
- **Evaluasi terukur**: 20–50 dokumen uji berlabel dari broker; ukur precision/recall per field, bukan "terlihat pintar".
- **Privasi**: dokumen dagang sensitif — enkripsi at rest, akses minimal, retensi terbatas, DPA dengan vendor AI.
- **Anti-slop di kode & tulisan:** tidak ada fitur hiasan tanpa bukti kebutuhan; tes nyata; README jujur soal batasan.

## 3b. Audit dokumen v0 — yang dipelajari & dipakai

- Praktik rekonsiliasi yang lazim dicek customs: konsistensi HS code, deskripsi barang, jumlah/kemasan (carton/pallet), berat netto/gross, nilai & mata uang, dan nama consignee di invoice ↔ packing list ↔ B/L. Sumber: [qumek.com](https://qumek.com/insights/commercial-invoice-and-packing-list), [cb31.com checklist](https://cb31.com/commercial-invoice-packing-list-customs-checklist.html), [harbortally.com](https://harbortally.com/guides/packing-list-vs-bill-of-lading-mismatch), [cx7.net](https://cx7.net/guide-document-consistency.php), [en.docloop.io](https://en.docloop.io/logistics-blog/detecter-incoherences-facture-packing-list-bill-of-lading).
- Pilihan library: **PyMuPDF** untuk ekstraksi teks PDF digital (cepat), fallback **pypdf**; PDF scan tidak dibaca oleh ekstraksi teks saja — butuh OCR (lihat implementasi v1 di bawah). Perbandingan 2026: [parserkit.com](https://parserkit.com/best/pdf-libraries), [unsiloed.ai](https://www.unsiloed.ai/blog/document-parser-tools-technical-comparison-developers), [pdfmux.com](https://pdfmux.com/blog/extract-text-from-pdf-python).
- Implementasi v1 di `app/server.py` (27 Des 2026): ekstraksi teks + regex field (HS, invoice no, total, qty, consignee, gross weight) + OCR lokal + rekonsiliasi lintas dokumen. **OCR terpilih: `rapidocr-onnxruntime==1.2.3`** (ONNX Runtime, offline, model bawa-an: Inggris + Mandarin). Hasil uji lokal: gambar invoice 1000×520 (8 baris, Inggris+Mandarin) terbaca semua dalam ±4,5 dtk (termasuk init ±0,7 dtk); PDF scan 1 halaman (render 150–160 dpi) terbaca verbatim; OCR gambar PNG via `_extract_text` lulus (`OCR IMAGE OK`). Batas: teks tercetak, maks 3 halaman/dokumen di app, akurasi dokumen nyata (foto blur, stempel, tulisan tangan) belum diukur. Hasil uji ada di `app/test_smoke.py` (invoice konflik HS/qty/total/consignee → 4 temuan + qty invoice↔packing list → 5 temuan; PDF scan → OCR; teks Mandarin GB18030 → field terbaca).
- Alternatif yang dipertimbangkan (belum dipakai): Docling/PaddleOCR (lebih berat), Google Document AI / Reducto / Extend / LlamaExtract / Mistral OCR (cloud, biaya per halaman, butuh DPA untuk dokumen dagang sensitif). LLM extraction belum diimplementasikan.
- Data HS: API Indonesia (BTKI 2022, 11.545 kode, butuh API key gratis; [produk/hs](https://apiindonesia.id/en/produk/hs)) adalah kandidat integrasi berikutnya; cek lisensi & catatan validitas (`validasi_catatan`).

## 4. Skill yang dipasang di repo (`.opencode/skills/`)

Disalin dari kolam skill lokal agar setiap sesi di repo ini membawa aturan kerja yang sama:

| Skill | Kenapa |
|---|---|
| `humanizer`, `unslop` | Menjaga dokumen & teks pitch tidak terdengar AI generik |
| `business-plan-document` | Kerangka business plan + disiplin data/keuangan |
| `frontend-ui-engineering` | Kualitas UI, aksesibilitas, responsif |
| `lean-build` | Cegah overbuilding; scope ketat |
| `ponytail` | Disiplin "kode paling kecil yang selesai" |
| `planning-and-task-breakdown`, `writing-plans` (global) | Memecah pekerjaan jadi unit terverifikasi |
| `verification-before-completion` | Tidak klaim selesai tanpa bukti |
| `documentation-and-adrs` | Catat keputusan & arsitektur |
| `api-and-interface-design` | Kontrak API stabil |
| `security-and-hardening` | Upload file, token, auth, input validation |
| `karpathy-guidelines` | Perubahan kecil & dapat diverifikasi |

Tool lokal yang tersedia untuk pengembangan: Python 3.14, Node 24, git, `gh` (terautentikasi sebagai `kishi160708`), Chrome DevTools MCP untuk verifikasi UI. Supabase/Vercel belum terhubung (butuh akun/kredensial owner).

## 5. Integrasi ke depan (butuh partner broker)

- **CEISA 4.0 / INSW**: akses host-to-host biasanya lewat broker/PPJK (JARVIS & Fr8co menyebut NDA + akses broker). Untuk Boxbridge, mulai sebagai layer persiapan pra-kirim; submit tetap oleh broker partner.
- **Tracking kapal/container**: API AIS/kontainer berbayar; untuk pilot cukup milestone manual + link tracking publik.
