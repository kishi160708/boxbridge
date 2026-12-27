# Roadmap & Status — Boxbridge

Updated: 27 Dec 2026.

## Done

- [x] Pitch deck (13 pages) extracted and archived (`docs/competition/deck-extract.md`).
- [x] Competition info, Track 3, rubric, and schedule collected (`docs/competition/`).
- [x] Competitor research (JARVIS, Fr8co, DeltaSoft, Trademo, Zonos, etc.) and 2026 tooling research (`docs/research/`).
- [x] MVP running: HS pre-check → permit/document checklist → factory magic link → real file upload → Clean Dispatch → 6-stage tracker → event log (`app/`).
- [x] Smoke tests passing; UI verified in Chrome (0 console errors).
- [x] Public GitHub repo with semi-private collaboration rules and project skills.
- [x] Audit v1 (27 Dec 2026): local OCR for scanned PDFs/images, Mandarin text parsing (GB18030), cross-document reconciliation (invoice qty ↔ packing list qty, packing list weight ↔ B/L), rule verification status + source in UI/API.
- [x] Pilot kit (27 Dec 2026): outreach ID/EN/ZH, broker interview guide, LOI, lead tracker, rubric evidence map (`docs/plan/pilot-kit/`) + `action-plan.md`.
- [x] Re-verification of the competition site on 27 Dec 2026 (`docs/competition/site-verification-2026-12-27.md`).
- [x] **Broker/PPJK review flow (27 Dec 2026):** separate `review_token` on shipments (unique index + backfill for legacy DBs), `finding_reviews` table, `GET /api/review/<token>`, `POST /api/review/<token>/review` with confirm/dismiss/override persistence and upsert, `broker` events, `reviewed_by`/`reviewed_at`, `#/review/<token>` UI, review-link card on shipment detail, token isolation tests (`REVIEW OK`, `REVIEW MIGRATION OK`).
- [x] **Audit v2 (27 Dec 2026):** new parsed fields (`packages`, `net_weight_kg`, `port_of_loading`, `port_of_discharge`, `vessel`, `incoterm`); new checks: package count packing list ↔ B/L, port of loading/discharge vs shipment origin/destination, B/L shipper vs invoice seller, duplicate `invoice_no` across shipments (`app/server.py::_parse_doc`, `_audit`; covered by `test_smoke.py`).
- [x] **Rule provenance CLIs (27 Dec 2026):** `app/rule_admin.py` (list/show/verify/unverify with append-only `rule_verifications` audit trail) and `app/import_rules.py` (validate-all-then-apply atomic CSV import, never sets `broker-verified`, preserves broker metadata on conflict); tests in `app/test_rules.py` (`RULES TESTS OK`).
- [x] **Demo seed with scanned OCR invoice (27 Dec 2026):** `app/seed_assets/invoice_scan_demo.pdf` + `app/make_seed_assets.py`; demo shipment 2 OCR-parses the invoice and surfaces quantity findings while five documents remain missing (`DEMO SEED OK`, `OCR IMAGE OK`).
- [x] **CI:** GitHub Actions runs `test_smoke.py` and `test_rules.py` on Python 3.12 with OCR dependencies.
- [x] **Deployment assets (untested):** `Dockerfile`, `render.yaml`, `Procfile`, and [deployment.md](deployment.md). Not built or executed here because Docker/Render are unavailable in this environment.
- [x] **Documentation:** [api-reference.md](api-reference.md), [security.md](security.md), updated `README.md`, `app/README.md`, `architecture.md`, `workflow.md`.
- [x] **Synthetic OCR benchmark (27 Dec 2026):** 6 synthetic samples, 34 fields, 97.1% exact field accuracy, 97.1% advertised only for clean synthetic documents (`docs/research/ocr-benchmark-2026-12-27.md`, `tools/benchmark_ocr.py`). Not a real-document accuracy claim.
- [x] **Submission assets present:** bilingual ROI/payback calculator (`docs/submission/roi-calculator.html`) and 8 UI screenshots (`docs/submission/assets/`).

## In progress / next

| Priority | Item | Output | Status |
|---|---|---|---|
| P0 | Confirm eligibility & deadline with organizers `cnhiyep@163.com` / WhatsApp | Written confirmation (email/chat) | **Not started** — main blocker |
| P0 | Form a team of at least 3 people with ≥1 international student (verify rule) | Team list + roles | **Not started** |
| P0 | Register in the Applicant Panel | Account + submission deck | **Not started** |
| P0 | Final submission package (PDF, updated deck v2, demo video) | Files in `docs/submission/` | **Not started** — only ROI calculator and screenshots exist |
| P1 | Validate the 12 HS rules with a real broker/PPJK | Rules set to `broker-verified` via `rule_admin.py` + sources | **Not started** — all 12 are `unverified` |
| P1 | 2–3 broker partners (LOI/WA) + 1 supplier pilot | Letters/intent + 2–3 pilot shipments in the app | **Not started** |
| P1 | Business plan 10–12 pages + financial model | `docs/plan/business-plan.md` + `docs/plan/model.py`/`model.json` | **Draft v0.1** (26 Dec 2026); team and real pilot data missing |
| P1 | Update pitch deck: team, competition, traction, roadmap, ask | Deck PDF v2 | **Not started** |
| P2 | LLM extraction for unusual formats (optional) + benchmark OCR accuracy on 10–20 real documents | Field-level benchmark | **Not started** — needs real broker documents |
| P2 | Full BTKI 2022 dataset / HS API | `hs_rules` ≥ 11,545 codes + tariffs | **Not started** |
| P2 | Production migration: Next.js + Supabase (auth, storage, RLS) | Multi-user online app | **Not started** |
| P2 | Verify container/PaaS deployment on real Docker/Render | Working public demo URL | **Configs written, untested** |
| P2 | Pre-public hardening ([security.md](security.md) checklist) | Auth/roles, rate limiting, TLS, upload validation | **Not started** |
| P3 | Broker/CEISA integration via partner; vessel tracking | Integration | **Not started** |

## Decisions made

1. **Wedge:** pre-shipment compliance audit for an audit-mandatory niche (cosmetics first), China → Indonesia corridor; not a marketplace, not escrow.
2. **Pricing model:** flat fee per shipment audit ($150–$400 — validate willingness to pay in the pilot).
3. **Brokers as partners, not disruption targets** (unlike JARVIS/Fr8co who sell to brokers).
4. **Stdlib MVP first, Next.js + Supabase after validation** (see `architecture.md`).
5. **Rule data must not be fabricated**; every rule needs a source and broker verification. Rule status changes go through `rule_admin.py` / `import_rules.py` and are audited.

## Open risks

- **Deadline:** the event site says early Jan 2027, but some sources say registration closed 15 Dec 2026 — contact organizers immediately.
- **Eligibility:** the event targets international students studying in China (graduated ≤10 years); confirm the user's position.
- **Team size:** sources disagree (1–10 vs 3–10); at least one international student is required.
- **Rule data:** LARTAS/BPOM/Halal regulations change (Permendag 16/2025, Permendag 20/2025, feed rules May 2026); periodic updates required.
- **Competition:** JARVIS and Fr8co are already live with customers; Boxbridge must prove the buyer-side wedge + niche.
- **Accuracy claims:** OCR benchmark is synthetic-only; real-document field accuracy and the 12 example rules remain unverified.
