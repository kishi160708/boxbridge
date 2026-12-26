# Boxbridge — Business Plan (Draft v0.1)

**Pre-shipment compliance audit for regulated imports from China to Indonesia**

- Prepared: 26 December 2026; updated 27 December 2026 (audit v1: local OCR, Mandarin parsing, cross-document checks, rule verification badge)
- Competition: HIYEP *Sail From Hangzhou 2026* — Track 3, Cross-border Innovation Main Track
- Currency: USD throughout. All projections come from `docs/plan/model.py` → `docs/plan/model.json`.
- Status: living draft for the founder, mentors, and pilot partners. Every forecast is a **target**, not a commitment; every unverified figure is labelled.
- Confidentiality: internal draft — contains no customer data or credentials.

---

## 0. Document control and known gaps

| Item | Status |
|---|---|
| Product | Working local MVP (`app/`): pre-check, magic-link upload, document audit v1 (PDF digital + local OCR for scans/images + Mandarin text + cross-document checks), rule verification badges, Clean Dispatch gate, 6-stage tracker, printable audit report, pilot CSV export |
| Paying customers | None yet. No paid or completed customer pilot as of this draft. |
| Team | Founder + open roles. Names, CVs, and team composition must be added before submission. |
| Financials | Scenario model only (`model.py`), driven by labelled assumptions. Not historical results. |
| Rules database | 12 example HS rules in app, each labelled `unverified` with a source field until broker review; not legal advice. Full BTKI dataset is future work. |
| Unverified deck claims | The original pitch deck cites 74%, $6.5B, $2,478 demurrage, and OECD 17.4%. These are **not used in this plan or model** until primary sources are checked (see Appendix A). |

This plan deliberately separates **what is built today**, **what we assume**, and **what must be proven by pilots**.

---

## 1. Executive summary

Importers of regulated goods into Indonesia lose time and money before cargo even moves: the factory uploads documents by chat, the buyer manually compares invoice, packing list, HS code, consignee, and permit requirements, and mistakes surface only when a broker or customs officer finds them.

**Boxbridge** is a buyer-side pre-shipment compliance layer for the China → Indonesia corridor. For each shipment it:
1. turns an HS code into a concrete permit and document checklist;
2. sends the factory a no-login magic link to upload documents;
3. extracts and reconciles document data (HS code, invoice total, quantity, consignee) and shows discrepancies before dispatch;
4. blocks Clean Dispatch until required documents are complete and no error-level audit finding remains;
5. gives the buyer a read-only audit report (PDF/print/WhatsApp) and a 6-stage tracker to share with the broker.

We start with one audit-mandatory niche — cosmetics and skincare — because BPOM notification and halal requirements make paperwork errors costly and repeatable. We partner with PPJK customs brokers instead of replacing them: the broker files, Boxbridge makes the file clean before it reaches them. The model charges a flat fee per audited shipment with zero custody of goods or funds.

**Traction (honest):** a working prototype exists and passes end-to-end HTTP tests. No paid pilots have run yet; the next milestone is 2–3 real shipments with 1–2 broker/importer partners. Base-case model: 288 audited shipments in Year 1 ($57,600 revenue, 81.0% gross margin, $2,656 EBITDA), growing to $1,296,000 revenue and $694,760 EBITDA in Year 3. These are targets; the conservative case loses $10,264 in Year 1 and only reaches positive EBITDA in Year 2.

**What must be true for this plan to work**
1. At least 3 partner accounts run 8 shipments/month each in Year 1 at ~$200/shipment (falsified if pilots convert below 1 partner after 20 conversations, or fee willingness is below $100).
2. Document audit catches discrepancies brokers value, without blocking clean shipments (falsified if partner audit time does not fall versus baseline, or false positives exceed 1 in 10 shipments).
3. Broker partners accept a buyer-side tool as complementary (falsified if 2+ brokers view it as a threat or refuse to receive its report).
4. Compliance rules stay accurate enough for pilot use through broker review (falsified if a rule error causes a rejected filing).
5. CAC and support load stay inside the model's 81% gross margin (falsified if support exceeds ~1 hour per shipment at $200 fee).

---

## 2. Problem

- A regulated import shipment needs a consistent document set: commercial invoice, packing list, bill of lading/airway bill, certificate of origin, importer API-U, plus product-specific permits (e.g., BPOM notification for cosmetics, halal certificate, Kemenkes medical-device licence, SNI, quarantine, LARTAS approval). Details and sources are collected in `docs/research/indonesia-import-compliance.md`.
- The factory usually works over chat/email. Documents are PDFs or scans, in English, Chinese, and Bahasa Indonesia, and are frequently misaligned: wrong HS code, different consignee, invoice total not matching quantity × unit price, or a missing permit document.
- Today, checking is manual and happens late. Existing Indonesian tools serve the broker side: JARVIS positions itself for PPJK firms with AI document drafting and CEISA submission; Fr8co sells OCR/LLM document processing and CEISA/INSW connectivity to forwarders (claims per `docs/research/competitors.md`, not independently verified here). The buyer — especially a small importer or brand team — has no simple pre-shipment layer that works before a broker is engaged and without forcing the factory to create an account.
- We do **not** claim a market-size number in this draft. The original deck's figures are unverified (Appendix A). The immediate hypothesis to test is narrower: small and mid-size Indonesian importers of cosmetics/skincare from China will pay per shipment to prevent avoidable document errors.

---

## 3. Solution and product

### 3.1 What works today

**Run:** `cd app && python server.py` → `http://127.0.0.1:8791` (port and LAN host configurable).

- **Pre-Check:** enter HS code, product, quantity, unit value, incoterm, origin/destination; app maps HS to permits and a required-document checklist, with findings.
- **Magic Link pabrik:** unique token URL; factory uploads files without login; files stored under the shipment token.
- **Audit Dokumen Otomatis v1:** deterministic extraction from digital PDFs and text files (PyMuPDF with pypdf fallback; UTF-8 then GB18030 decoding for Mandarin files), plus **local OCR** (`rapidocr-onnxruntime`, up to 3 pages/document at 160 dpi) for scanned PDFs and images. Parses English/Indonesian/Mandarin labels and checks HS code, invoice total vs quantity × unit value (USD; non-USD flagged for manual check), quantity on invoice/packing list vs shipment, consignee match, and cross-document consistency (invoice ↔ packing list quantity; packing list ↔ B/L gross weight). Unreadable docs are marked "needs OCR" rather than guessed; every rule carries a verification status badge (`unverified` today).
- **Clean Dispatch gate:** dispatch and early stage advances are blocked when required documents are missing or audit has error-level findings (e.g., HS code conflict).
- **Tracker:** six stages — Pre-Check, Documents Verified, Permits Filed, In Transit, Customs & Duties, Released — with an event log.
- **Laporan Audit:** read-only share link separate from the factory upload token; printable/PDF and WhatsApp text.
- **Pilot metrics:** `/api/export/pilot.csv` and dashboard evidence cards (documents received, parsed, discrepancies caught).
- **Demo seed:** first run includes a worked example with seven real sample text documents so the audit panel is not empty.

### 3.2 Deliberate boundaries

- No custody of goods, no payments/escrow, no marketplace. Boxbridge is software + audit evidence, not a customs broker and not legal advice.
- Deterministic rules for money/permits; AI extraction is a later assist, always with human review and audit trail.
- MVP is stdlib Python + SQLite to keep pilots cheap. Production migration (auth, multi-tenant storage, RLS, roles, hosting) is only justified after pilot evidence — architecture options are in `docs/plan/architecture.md`.

### 3.3 Known limitations (must be solved before paid scale)

- No authentication/authorisation yet; only suitable for local or demo use with non-sensitive sample data.
- No LLM extraction for unusual formats, and no benchmark yet of OCR accuracy on real broker/customer documents (tests currently use printed/synthetic samples).
- Rules database is 12 examples, not the full BTKI tariff book (candidate data source noted in research: API Indonesia, 11,545 HS codes, and EximPedia; not yet integrated or validated).
- Cross-document checks cover quantity (invoice ↔ packing list) and gross weight (packing list ↔ B/L); carton/pallet-level and item-description matching are not implemented yet.
- Single-tenant SQLite; no billing.

---

## 4. Market and entry wedge

- **Beachhead:** Indonesian importers/brands of cosmetics and skincare sourcing from China, plus the PPJK brokers who file for them.
- **Why this niche:** cosmetics are audit-mandatory (BPOM notification per SKU, halal requirements), document errors are costly, and the product set is repeatable across SKUs and shipments.
- **Expansion path:** adjacent regulated categories already represented in the rule model (packaged food, medical devices, electronics/SNI, steel/materials), then other China → ASEAN corridors.
- **Ecosystem alignment:** Hangzhou cross-border e-commerce ecosystem (Alibaba.com, HIYEP network) gives access to Chinese suppliers; Indonesian student/business networks give access to importers and brokers.
- **Market sizing:** omitted until we have a bottom-up estimate with cited sources and an explicit serviceable-obtainable fraction. This is an open task (see Appendix A), not a hidden assumption.

---

## 5. Competitive landscape

| Player (examples) | Typical customer | What they do | Boxbridge difference |
|---|---|---|---|
| JARVIS (jar-vis.com) | PPJK brokers | AI doc drafting, HS/LARTAS validation, duty estimates, CEISA submission, tracking | Buyer-side pre-shipment audit; pairs with broker instead of selling only to broker |
| Fr8co (fr8co.ai) | Forwarders / logistics | OCR+LLM docs, host-to-host CEISA/INSW, TPS Online | Lightweight self-serve magic link for factories; flat fee per shipment; compliance-first wedge |
| DeltaSoft / bzone | PPJK / ERP users | ERP and CEISA integration layers | No ERP replacement; sits in front of broker filing |
| Global trade-compliance suites (Descartes, Zonos, Avalara, SAP/Oracle GTM, Trademo) | Enterprises | Broad trade compliance, landed cost, screening | Narrow corridor + niche + simple UX for smaller importers |

Sources: `docs/research/competitors.md` (compiled from vendor sites and public material; vendor performance claims are theirs, not audited by us).

**Risk:** brokers or incumbents could add a buyer-facing link and audit product. Our defensibility must come from corridor-specific rules with provenance, pilot data, broker partnerships, and speed of iteration — not from the UI alone.

---

## 6. Business model and pricing

- **Flat fee per audited shipment**, no custody. Original wedge range: $150–$400/shipment (`docs/competition/deck-extract.md`).
- **Base-case assumption:** $200 average fee; partner/channel share 15% of revenue; $8 per-shipment variable infrastructure cost. Conservative $150, stretch $250.
- **Pilot offer:** free audit for the first 2–3 shipments in exchange for baseline time data and feedback; then convert to paid per shipment (`docs/plan/pilot-offer.md`).
- **Sales motion:** founder-led outreach to 10–20 importers/PPJK brokers, demo with real (anonymised) docs, then a small paid pilot; broker partners receive a share for referrals.
- **Why a fee per shipment:** aligns price with value (avoided delays/rework), easy to trial, no integration needed, and avoids taking custody or a percentage of goods value.

---

## 7. Go-to-market plan

1. **Pilot partners (weeks 1–4):** contact PPJK brokers and cosmetics importers; offer the one-page pilot offer; log every conversation. Target: 1–2 partners, 2–3 real shipments, filled `docs/plan/pilot-metrics.csv`.
2. **Proof package (weeks 3–6):** before/after audit time per shipment, discrepancies caught, partner testimonial/LOI, and a one-page case study. This directly feeds the competition's 30-point "Actual Data & Results" criterion.
3. **Channel (months 2–4):** broker referral share, Chinese supplier/agency introductions, and Hangzhou cross-border network events.
4. **Content and demos:** a 3-minute walkthrough on one serum shipment from pre-check to clean dispatch; judge-friendly print report.
5. **Team and resources:** recruit at least 3 members including an international student in China (verify the exact rule with organisers), with roles for product/engineering, compliance research, and growth/pilot operations.

---

## 8. Operations and compliance

- **Rule provenance:** every HS rule must carry a source (regulation/dataset) and verification status. Until broker-verified, it is labelled as a reference example. (See `docs/research/indonesia-import-compliance.md` and the roadmap.)
- **Human in the loop:** the audit report states that findings are review aids, not legal/customs advice; the broker/PPJK makes the final filing decision.
- **Data handling:** never commit customer docs, DB files, or credentials (already enforced in `.gitignore`); pilot data must be minimised/anonymised; authentication and encrypted storage are prerequisites before handling real client documents.
- **Quality loop:** `python -X utf8 app/test_smoke.py` runs end-to-end on every push (GitHub Actions); upgrade-loop audits track fixes in `UPGRADE-Log.md`.

---

## 9. Financial projections (model output)

Generated by `python docs/plan/model.py` → `docs/plan/model.json`. All numbers are planning assumptions, not commitments.

### Base case

| Year | Partners | Shipments/partner/mo | Shipments | Revenue ($) | Gross margin | Opex ($) | EBITDA ($) |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 3 | 8 | 288 | 57,600 | 81.0% | 44,000 | 2,656 |
| 2 | 12 | 12 | 1,728 | 345,600 | 81.0% | 139,000 | 140,936 |
| 3 | 30 | 18 | 6,480 | 1,296,000 | 81.0% | 355,000 | 694,760 |

COGS = 15% partner share + $8 per shipment. Opex = payroll + GTM + tools + G&A (per `model.py`).

### Scenario range

| Scenario | Y1 rev | Y1 EBITDA | Y2 rev | Y2 EBITDA | Y3 rev | Y3 EBITDA |
|---|---:|---:|---:|---:|---:|---:|
| Conservative ($150 fee, 1→4→10 partners) | 7,200 | -10,264 | 43,200 | 1,416 | 144,000 | 50,720 |
| Base ($200 fee, 3→12→30 partners) | 57,600 | 2,656 | 345,600 | 140,936 | 1,296,000 | 694,760 |
| Stretch ($250 fee, 5→25→60 partners) | 150,000 | 60,700 | 1,350,000 | 832,300 | 4,320,000 | 2,883,760 |

**Financing plan (indicative, not raised):** run lean on competition/prize funds for first pilots. If pilot evidence supports scale, an optional $50,000 pre-seed would fund 18 months of runway: product/security/OCR $17,500 (35%), pilot operations and data $10,000 (20%), go-to-market $10,000 (20%), compliance/legal/broker advisory $7,500 (15%), reserve $5,000 (10%). `model.py` asserts the allocation sums to the ask.

---

## 10. Roadmap and milestones

| Horizon | Milestone | Evidence |
|---|---|---|
| Next 30 days | Confirm competition eligibility/deadline; form team; 10+ partner conversations; 1 partner LOI | Email/chat records, LOI, conversation log |
| Next 60 days | 2–3 real pilot shipments; baseline vs Boxbridge audit time; 1 case study | Filled `pilot-metrics.csv`, partner quote |
| Next 90 days | Paid pilot or written willingness-to-pay; business plan + deck v2; 3-minute demo video | Invoice/WA confirmation, deck PDF |
| Months 4–6 | Auth/security for real documents; OCR accuracy benchmark on 10–20 real documents; broker-verified rule set for first niche; 2 broker partners | Test coverage, rule provenance sheet, benchmark report |
| Year 1 | 3 active partners, 288 audited shipments (base target) | Pilot metrics and revenue records |

---

## 11. Risks and mitigations

| Risk | Severity | Mitigation |
|---|---|---|
| Rule/regulation error causes wrong filing | High | Label as reference; broker verification; human final review; provenance per rule |
| Compliance/liability perception | High | Position as audit aid, not legal advice/customs broker; partner with licensed PPJK |
| Incumbents add buyer-side tools | Medium | Niche depth, pilot data, broker channel, fast iteration |
| Long sales cycles / low willingness to pay | High | Free pilot with explicit metric, flat low fee, broker referral channel |
| Security/privacy of client documents | High | Auth, encryption, access roles, data minimisation before real docs; local-only today |
| OCR/extraction accuracy | Medium | Local OCR + deterministic checks; unreadable docs marked as needing OCR; verification status badge per rule; manual review; benchmark on labelled real documents before claiming accuracy |
| Single corridor/category concentration | Medium | Expand only after beachhead proof; reuse rule engine and doc audit |
| Key-person / student team time | Medium | Recruit 3+ roles, document SOP (`docs/plan/workflow.md`), keep MVP simple |

---

## 12. Team and resources (to complete before submission)

- **Founder / product & pilot lead:** [Name] — customer discovery, pilot delivery, product decisions.
- **Compliance research / broker relations:** [Name] — rule provenance, PPJK partner, regulatory updates.
- **Engineering:** [Name] — audit engine, OCR/AI extraction, security, deployment.
- **Advisor / broker partner:** [Name / firm] — validate rules and pilot workflow.
- **Why the team can win:** Indonesia–China corridor access, student/ecosystem network in Hangzhou, working prototype already built, and a broker-partner model that lowers adoption friction.

---

## Appendix A — Data provenance and open questions

**Used in this plan**
- Product capabilities: verified by `python -X utf8 app/test_smoke.py` (`SMOKE OK`, `DEMO SEED OK`, `OCR IMAGE OK`) and code in `app/server.py`; OCR/Chinese tests use synthetic printed documents, not real customer docs.
- Competitor descriptions and regulation notes: compiled in `docs/research/` with vendor/public sources; vendor claims are not independently audited.
- Financial figures: assumptions inside `docs/plan/model.py`; outputs reproduced in `model.json`.

**Not used until verified**
- 74% (manual error/rate claim from deck), $6.5B market figure, $2,478 demurrage figure, OECD 17.4% — primary sources missing from repo.
- Market size/TAM/SAM/SOM — needs bottom-up calculation with cited import statistics.
- Any claim that Boxbridge is "production-ready", "legally compliant", or "broker-approved" — none is true yet.

**Open questions for the founder**
1. Confirm eligibility, team-size rule, and submission deadlines with HIYEP organisers (see `docs/competition/overview.md`).
2. Which 10 brokers/importers will be contacted this week, and who owns follow-up?
3. What is the real baseline audit time for one shipment? (Fill `pilot-metrics.csv` during pilot.)
4. Will the team include at least one international student in China as required?
5. Which first-niche rule set will be broker-verified first (start with 3304.99.00 skincare)?
