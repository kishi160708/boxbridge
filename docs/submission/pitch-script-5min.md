# Boxbridge — 5-Minute Pitch Script

**Deck:** `docs/submission/Boxbridge-Pitch-Deck-v2.html` / `docs/submission/Boxbridge-Pitch-Deck-v2.pdf` (14 slides)  
**Target:** 5:00 · 650–750 spoken words · ~145 words per minute  
**Status of the facts in this script (27 Dec 2026):** working local prototype; 0 paying customers; 0 completed pilots; 0 LOIs; 0 real shipments. All 12 HS rules are unverified examples. Demo seed and OCR benchmark are synthetic. Team slots are placeholders.

> Delivery: bracketed cues are not spoken. Pause briefly after each slide change. Do not add market-size, accuracy or customer claims that are not in this script.

---

## 0:00–0:17 · Slide 1 — Cover

Good morning. Boxbridge is a buyer-side pre-shipment compliance audit for regulated goods imported from China into Indonesia. The prototype works. Real pilots have not run yet. I will show what is built, what is still unproven, and how we will test it.

`[click to next slide]`

## 0:17–0:43 · Slide 2 — Problem

Regulated imports break on paperwork before cargo moves. A cosmetics shipment needs an invoice, packing list, bill of lading, import licence, BPOM notification, and halal or other permits. Factories send PDFs, scans, and photos in English, Mandarin, or Bahasa Indonesia. The buyer cross-checks HS code, consignee, quantity, weight, and total by hand. Mistakes surface late, at the broker or customs, and rework delays shipment.

`[click to next slide]`

## 0:43–1:00 · Slide 3 — Positioning

Tools we reviewed, like JARVIS and Fr8co, serve broker-side filing and customs connectivity. Boxbridge is buyer-side: we clean the file before it reaches the broker. The broker still files and keeps the client relationship. We take no custody of goods or funds.

`[click to next slide]`

## 1:00–1:30 · Slide 4 — Product workflow

Seven steps. The buyer enters the HS code; the app maps it to example permit rules and a required-document checklist. The factory gets a magic link and uploads with no account. A deterministic audit reads digital PDFs and runs local OCR on scans. The broker reviews each finding through a separate link. Clean Dispatch stays blocked while required documents are missing or an error-level finding remains. A printable report and tracker follow.

`[click to next slide]`

## 1:30–1:56 · Slide 5 — Product proof

These are real MVP screens on synthetic demo data. In the cosmetics shipment, OCR reads a scanned invoice and finds 1,800 pieces against 2,000 on the packing list and shipment. Two quantity mismatches, and five missing documents. The broker view lets a reviewer handle each finding. A clean demo shipment shows seven-of-seven. The pilot row is placeholder text, not traction.

`[click to next slide]`

## 1:56–2:21 · Slide 6 — Technology

Twelve reference HS rules map codes to permit types. All twelve are examples and stay unverified until a broker signs off. Extraction is PDF text, local OCR, and a regex parser, no language model. Our synthetic benchmark scored thirty-three of thirty-four fields exactly on six synthetic documents. That is not real-document accuracy. The MVP is local-demo only; security hardening comes first.

`[click to next slide]`

## 2:21–2:38 · Slide 7 — Defensibility

Defensibility must be earned, not claimed. The intended moat: corridor playbooks with source and verification provenance; a broker review audit trail; one shared shipment record; and pilot evidence. Today: no proprietary dataset at scale, no broker-verified rules, and no live partner network.

`[click to next slide]`

## 2:38–3:02 · Slide 8 — Business model

A flat fee per audited shipment, targeting one hundred fifty to four hundred dollars. In our model, the importer pays. At two hundred dollars, a fifteen percent partner share and eight dollars of infrastructure cost leave eighty-one percent gross margin. Pricing is untested. The pilot is free for two to three shipments in exchange for baseline time data and willingness to pay.

`[click to next slide]`

## 3:02–3:20 · Slide 9 — Go-to-market

Go-to-market is founder-led: ten or more conversations with PPJK brokers and cosmetics importers; two to three pilot shipments; one broker partner or non-binding LOI; then paid repeat volume. The pilot kit exists: outreach messages, interview guide, LOI template, lead tracker, and evidence map.

`[click to next slide]`

## 3:20–3:43 · Slide 10 — Honest traction

Now the honest part. As of December twenty-seventh, twenty twenty-six: zero paying customers, zero signed LOIs, zero completed pilots, zero real shipments. Demo minutes, willingness-to-pay, and partner name are synthetic fixtures, not traction. What exists: a working local MVP, passing tests, eight screenshots, a three-scenario model, and a pilot kit. Next: real pilots, not more features.

`[click to next slide]`

## 3:43–4:07 · Slide 11 — Financial scenarios

Planning scenarios, not forecasts. Conservative: one partner, four shipments monthly, one hundred fifty dollars: forty-eight shipments, seventy-two hundred dollars revenue, and a ten-thousand-dollar EBITDA loss in year one. Base: three partners, eight monthly shipments each, two hundred dollars: two hundred eighty-eight shipments, fifty-seven thousand six hundred dollars revenue, and slightly positive EBITDA. Every figure rests on untested assumptions.

`[click to next slide]`

## 4:07–4:29 · Slide 12 — Roadmap

Next ninety days: confirm eligibility, complete the roster, fix token exposure, and secure one LOI within thirty days. Within sixty days, run two to three real pilot shipments. Within ninety days, convert to paid or written willingness to pay, broker-verify the first cosmetics rules, and benchmark OCR on ten to twenty real documents.

`[click to next slide]`

## 4:29–4:43 · Slide 13 — Team

The team slide is placeholders. The competition requires an international student, and eligibility is not yet confirmed. We will not invent names. The working prototype, research, model, and pilot kit are what exist today.

`[click to next slide]`

## 4:43–5:00 · Slide 14 — Ask and close

The ask: fund the first clean shipments. Incubation or prize support would fund real pilots, broker verification, and security fixes. A fifty-thousand-dollar pre-seed is optional and indicative, not raised or committed. From factory floor to warehouse door: zero port surprises. Thank you.

---

## Catatan penyampaian (Indonesia)

Sampaikan dengan tempo tenang, sekitar 140 kata per menit; berhenti sejenak setiap ganti slide. Jangan menambahkan angka pasar, klaim akurasi, atau nama pelanggan di luar naskah. Sebut data demo sebagai **data sintetis**, bukan traction. Jangan menyebut 97,1% sebagai akurasi dokumen nyata; itu benchmark **6 dokumen sintetis**. Tegaskan tiga hal: prototipe lokal sudah berjalan, pilot nyata belum dijalankan, dan 12 aturan HS masih contoh sampai diverifikasi broker/PPJK. Jika waktu mepet, potong Slide 13 menjadi satu kalimat; jangan potong status jujur di Slide 10 atau kalimat "belum diverifikasi" di Slide 6.
