# Boxbridge — Judge Q&A Bank

**Status date:** 27 December 2026  
**Facts to keep straight:** working local prototype; 0 paying customers; 0 completed pilots; 0 real shipments; 0 signed LOIs; $0 revenue; 0 of 12 HS rules broker-verified. Demo seed, screenshots and the 6-document OCR benchmark are synthetic. Team roster is placeholders.

**Answering rule:** answer the question in one sentence, give one piece of evidence, then state the gap and how the pilot measures it. Never fill a missing number with a demo figure, a vendor claim or a projection.

---

## 1. "What real data or traction do you have?"

**Answer:** As of 27 December 2026 we have no commercial traction: 0 paying customers, 0 completed pilots, 0 real shipments, 0 signed LOIs and $0 revenue. What exists is a working local MVP that passes its automated tests, eight product screenshots from a synthetic demo seed, a reproducible synthetic OCR benchmark (6 generated documents, 33 of 34 scored fields exact), a three-scenario planning model and a pilot kit. The demo figures such as 45 → 12 minutes, $200 willingness to pay and "PPJK Contoh (demo)" are test fixtures, not customer results.

**Evidence:** `README.md`; `docs/plan/business-plan.md` §4.1–4.2 and §B.3; `docs/research/ocr-benchmark-2026-12-27.md`; `docs/submission/assets/README.txt`.

---

## 2. "Why not just use JARVIS or Fr8co?"

**Answer:** Based on the public vendor pages we reviewed on 26 December 2026, JARVIS and Fr8co sell to PPJK brokers and forwarders: document drafting, HS/LARTAS validation, CEISA/INSW connectivity and filing. Boxbridge is the buyer-side layer before that: HS pre-check, a required-document checklist, a login-free factory upload link, cross-document discrepancy checks, a broker review token and a Clean Dispatch gate. We do not file, do not take custody and do not replace the broker. The honest risk is that an incumbent adds a buyer-side link; our answer has to be faster validation in the cosmetics niche, broker partnerships and pilot evidence, not a UI claim.

**Evidence:** `docs/research/competitors.md` (vendor claims not independently audited); `docs/plan/business-plan.md` §6; `docs/submission/Boxbridge-Pitch-Deck-v2.pdf` slides 3 and 7.

---

## 3. "What if a broker copies you?"

**Answer:** A single broker can copy a checklist and a magic link. What is harder to copy is a cross-broker, broker-verified cosmetics playbook with source and verifier provenance, plus the audit trail and pilot evidence behind it. Our intended position is partner, not competitor: the broker keeps the client and the filing fee, gets a review link, and can earn a modelled 15% referral share. If brokers only want the workflow in-house and refuse to receive the report, that falsifies our channel assumption; we would then test a direct importer offer or partner with a broker-software vendor instead of forcing the channel. Today none of this is proven.

**Evidence:** `docs/plan/business-plan.md` §1, §6 and §12 (incumbent expansion and "not invented here" risks); `docs/plan/pilot-kit/README.md` ("Jangan paksa pilot bila broker menganggap Boxbridge pesaing").

---

## 4. "How accurate is the OCR and AI?"

**Answer:** The audit is deterministic, not an LLM: PyMuPDF text extraction with a `pypdf` fallback, local RapidOCR for scanned PDFs/images (max 3 pages, 160 DPI), regex parsing over EN/ID/ZH labels and rule-based cross-document checks. Our only benchmark is synthetic: 6 clean generated documents, 33 of 34 scored fields exact (97.1%), 5 of 6 full-field matches; the single miss was a lost space in one consignee name at 110 DPI. That is not real-world accuracy. Real scans with stamps, handwriting, tables, skew or low DPI are untested; unreadable files are flagged "perlu OCR" and never guessed. Next step is a benchmark on 10–20 real, anonymised broker documents.

**Evidence:** `docs/research/ocr-benchmark-2026-12-27.md` (results and limitations); `docs/plan/business-plan.md` §3.2–3.4; `app/test_smoke.py`; `tools/benchmark_ocr.py`.

---

## 5. "Why charge $150–$400 per shipment?"

**Answer:** It is a pricing hypothesis, not validated pricing. We use a flat fee per audited shipment because it is easy for an importer to approve without an ERP integration, scales with usage, avoids taking a percentage of cargo value, and needs no custody or escrow. The model assumes $200 per shipment; after a modelled 15% partner share and $8 variable infrastructure cost, that leaves about $162 contribution per shipment (81.0% gross margin). At $150 the modelled contribution is about $119.50; at $250 it is about $204.50. The $400 upper bound is untested, and stated willingness to pay below $100 in the pilot is a falsification signal.

**Evidence:** `docs/plan/business-plan.md` §1, §5.1–5.2 and §9; `docs/plan/model.json`; `docs/plan/model.py`.

---

## 6. "Who actually pays — the broker or the importer?"

**Answer:** The importer or brand buying the audit pays, not the factory. The broker is a channel and reviewer, not the payer in the model: a referring partner receives a modelled 15% revenue share, keeps the filing relationship and does not lose the filing fee. That is an assumption to test in the pilot; the interview guide records stated willingness to pay in USD per shipment and partner status (`lead`, `pilot`, `paid`, `loi`, `churn`). We have no signed payer yet, so any statement that importers will pay is an untested hypothesis.

**Evidence:** `docs/plan/business-plan.md` §2.4 and §5.1; `docs/plan/pilot-kit/broker-interview.md`; `docs/plan/pilot-metrics.csv`; `docs/plan/pilot-offer.md`.

---

## 7. "How big is the market?"

**Answer:** We do not have a verified market size, and we will not invent one. The plan deliberately excludes the deck's earlier 74%, $6.5B, $2,478 and 17.4% figures because their primary sources are not in the repository. What we claim is narrower and testable: small and mid-size Indonesian importers of cosmetics and skincare sourcing from China will pay a flat fee per shipment to catch document errors before dispatch. The base case's 288 shipments in Year 1 come from 3 partner accounts averaging 8 shipments per month; it is a planning assumption, not a market share. A bottom-up estimate from sourced HS chapter 33 import values, importer counts, shipments per SKU and an explicit serviceable fraction is still an open task.

**Evidence:** `docs/plan/business-plan.md` §2.3, §B.2 and §B.4 (open question 10); `docs/plan/model.json`.

---

## 8. "What is your regulatory liability if a rule is wrong?"

**Answer:** We limit the role, not the risk: Boxbridge does not submit PIB/PEB, does not connect to CEISA/INSW, takes no custody of goods or funds, and gives review aids rather than legal or customs advice. The licensed PPJK broker makes the filing decision. Every HS rule carries a source and a `verification_status`; all 12 current rules are labelled `unverified` examples, and a rule becomes `broker-verified` only through the audited `rule_admin.py` workflow with a named broker and source. Residual risk remains: a wrong rule could cause rework or a held shipment, so paid use requires broker verification, disclaimers, periodic re-verification and the legal/advisory budget in the plan.

**Evidence:** `docs/plan/business-plan.md` §8.1–8.2, §9.3 and §12; `app/rule_admin.py`; `app/import_rules.py`; `docs/plan/security.md`.

---

## 9. "How do you handle private shipment documents and security?"

**Answer:** Not well enough for real client data yet, and we say so. The MVP has no user login or per-shipment authorisation, capability tokens travel in URLs, the report API still exposes the upload token (S-1), the upload response discloses the share token (S-2), and uploads have no content-type allowlist, malware scan or at-rest encryption. The current local demo uses synthetic data only. Before any real-document pilot we must fix the token projections, add authentication and roles, TLS and encrypted storage, upload validation, rate limiting, retention/backups and audit logging; until then a pilot uses anonymised copies or a controlled local setup agreed with the partner.

**Evidence:** `docs/plan/security.md` findings S-1 to S-13 and P0/P1 lists; `docs/plan/business-plan.md` §8.3; `app/README.md` ("Prototype limitations").

---

## 10. "What is the China–Indonesia cross-border advantage?"

**Answer:** The product is built around the corridor rather than a generic trade-compliance suite: trilingual UI (ID · EN · 中文), Mandarin label parsing with UTF-8 then GB18030 decoding for text files, a login-free magic link designed for Chinese suppliers, and permit categories relevant to Indonesian imports such as BPOM-NA, BPOM-ML, Kemenkes, SNI, Halal, Karantina and LARTAS. The planned team includes a China–Indonesia bridge role. But this is currently product capability and research, not a proven network or data moat: no Chinese factory or Indonesian broker has completed a real shipment through the app yet. The advantage becomes real only with broker-verified rules, local partners and pilot evidence.

**Evidence:** `app/README.md` (Mandarin/GB18030 support); `app/test_smoke.py` (Mandarin parsing and OCR tests); `docs/plan/business-plan.md` §2.2 and §11; `docs/submission/Boxbridge-Pitch-Deck-v2.pdf` slide 13.

---

## 11. "Does your team meet the competition's eligibility and international-student rule?"

**Answer:** We cannot claim that yet. The organiser site text extracted on 27 December 2026 says participants may register as a team of 1–10 members and each team must include international students, and that the event targets international students studying in China or those who graduated within the past 10 years; press sources cited in our notes say 3–10 members. The owner reports having registered, but team size, the international-student requirement and the submission deadline are not confirmed in writing by the organiser. The deck shows five role placeholders; no names, CVs, advisor commitment or qualifying international student are recorded yet. This is a critical path item for the next 30 days, not a marketing detail.

**Evidence:** `docs/competition/site-verification-2026-12-27.md`; `docs/plan/business-plan.md` §4.3 and §11; `docs/submission/Boxbridge-Pitch-Deck-v2.pdf` slide 13.

---

## 12. "What would you do with prize money or incubation support?"

**Answer:** The first use is evidence, not headcount. Competition incubation or prize support would fund 2–3 real pilot shipments, broker verification of the first cosmetics rule set, fixing the known security/token issues, and the legal/advisory work needed for a real-document pilot; we stay lean until pilots show demand. Separately, the plan carries an optional, indicative $50,000 pre-seed that is not raised and not committed: $17,500 (35%) product/security/OCR, $10,000 (20%) pilot operations and data, $10,000 (20%) go-to-market, $7,500 (15%) compliance/legal/broker advisory, $5,000 (10%) reserve. No award, investment or commitment is implied.

**Evidence:** `docs/plan/model.json` (`funding`); `docs/plan/business-plan.md` §9.3; `docs/submission/Boxbridge-Pitch-Deck-v2.pdf` slide 14.

---

## 13. "What happens if the pilots fail or nobody pays?"

**Answer:** We have pre-committed stop rules rather than a hope-based plan. The assumptions are falsified if fewer than one partner converts after 20 qualified conversations, stated willingness to pay is below $100 per shipment, measured audit time does not fall against baseline, false positives exceed 1 in 10 shipments, two or more brokers treat Boxbridge as a threat or refuse the report, or support exceeds about one hour per shipment at a $200 fee. If the 2–3 shipment pilot criteria are not met after 20 qualified conversations, we stop paid scale and payroll/GTM growth, and revise the niche, pricing or workflow before spending more. These are pre-set tests; no pilot has run yet.

**Evidence:** `docs/plan/business-plan.md` §1 (conditions the plan depends on), §7.2 and §12; `docs/plan/pilot-kit/README.md` (success criteria).

---

## 14. "What happens in the next 90 days?"

**Answer:** The next 90 days are targeted for 26 January, 25 February and 27 March 2027, and none of it has started as of 27 December. In 30 days: confirm eligibility, team rule and deadline with the organiser; complete a roster including a qualifying international student; fix the report/upload token exposure; define data handling; hold 10+ qualified broker/importer conversations; secure one non-binding LOI. In 60 days: run 2–3 real pilot shipments (anonymised or controlled), record manual versus Boxbridge minutes and at least one real discrepancy, and produce one case study. In 90 days: convert to a paid pilot or written willingness to pay, broker-verify the first cosmetics/skincare rules through `rule_admin.py`, benchmark OCR on 10–20 real documents, and publish the demo video.

**Evidence:** `docs/plan/business-plan.md` §10; `docs/plan/roadmap.md`; `docs/plan/pilot-kit/README.md`; `docs/plan/pilot-kit/loi-template.md`.

---

## 15. "What is your technical moat?"

**Answer:** Today we have no defensible data moat; we have an explainable codebase: deterministic rules, local OCR, a regex parser, token-separated review, rule provenance CLIs and tests. The moat we intend to earn is workflow and data provenance: corridor- and niche-specific playbooks where every rule has a source, verification status and named broker; a finding-level broker review audit trail; one shared pre-shipment record linking buyer, factory and broker; and accumulated pilot evidence on real documents. None of those advantages exists at scale yet. The software itself can be copied; broker-verified content, review history and distribution are the compounding parts, and the 60-day pilot is designed to start proving them.

**Evidence:** `docs/plan/business-plan.md` §3.2, §6 and §7; `docs/plan/architecture.md` (rule verification CLIs, review flow); `app/rule_admin.py`; `app/import_rules.py`; `docs/submission/Boxbridge-Pitch-Deck-v2.pdf` slide 7.
