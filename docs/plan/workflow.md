# Efficient Workflow (Boxbridge Pilot SOP)

Goal: finish one shipment audit and have it ready for the broker in **< 15 minutes of active work** (excluding waiting for factory documents).

## Roles

| Role | Who | Tasks |
|---|---|---|
| Operator | you | create shipment, send magic link to factory, review findings, send broker review link, record feedback |
| Factory/supplier | supplier in China | upload documents through the magic link (no login) |
| Broker/PPJK reviewer | partner | verify permit rules and audit findings via the review link; CEISA submission stays with the broker |

## Steps per shipment

1. **Create shipment** (`#/new`): buyer, supplier, product, HS code, qty, value, origin, destination, incoterm. The system immediately shows permits/required documents and pre-check findings. Check the HS rule badge: `Aturan contoh — belum diverifikasi broker` means the rule is still a reference example; if you already have broker sign-off, record it with `rule_admin.py verify` (or import verified descriptions with `import_rules.py`) before sending to the broker.
2. **Send the magic link** to the factory with **"Kirim link via WhatsApp"** (or copy link). Ask for invoice, packing list, B/L/AWB, COO/Form E, API-U, and special permits (BPOM/Halal/SNI/etc.) in one message.
3. **Monitor the dashboard**: readiness rises as documents arrive; no need to chase files one by one over chat.
4. **Open detail → Audit Dokumen Otomatis**: review parsed fields (`invoice_no`, HS, qty, total, consignee, seller, weights, packages, ports, vessel, incoterm) and findings:
   - `error` blocks Clean Dispatch (for example an HS mismatch);
   - `warn` includes qty/value differences, consignee mismatch, invoice ↔ packing list qty, packing list ↔ B/L gross weight, package count mismatch, port mismatch vs shipment origin/destination, B/L shipper vs invoice seller, and duplicate invoice numbers across shipments;
   - `info` includes non-USD totals that need manual check and documents that could not be read (`perlu OCR`). Scanned PDFs/images are read with local OCR (badge "OCR lokal"); blank/unreadable files stay marked for manual review. Nothing is guessed.
5. **Clean Dispatch** is only enabled after all required documents are received and there are no `error`-level audit findings. Until then the API returns 400 and names the missing documents or errors. Warnings do not block but should be resolved with the broker.
6. **Send the broker/PPJK review link** (`#/review/<review_token>` from the review-link card on shipment detail). The broker sees the shipment summary and each current pre-check/audit finding, then records `confirm`, `dismiss`, or `override` with their name and optional note. The page shows existing decisions; the owner detail shows `reviewed_by`/`reviewed_at` and logs a `broker` event. Do not send the upload or report links to the broker for review.
7. **Share the printable audit report** (`#/report/<share_token>`) via WhatsApp/PDF. The report page has no upload control, and `review_token` is not included in report or upload responses. **Caveat:** the report API response still returns the shipment's upload `token` anyway (`docs/plan/security.md` S-1), so only send report links to parties you would trust not to upload; fix S-1 before treating it as read-only.
8. **Update stages** (`Lanjut tahap`) as the broker confirms; everything is recorded in the activity log. Stages 0→1 and 1→2 use the same gate as Clean Dispatch.
9. **No data on your phone alone**: everything is stored in local `boxbridge.db` + `uploads/`. Back up both (or the `/data` volume in Docker) before moving machines.

## Evidence to collect for the competition

- Download **Export Metrik Pilot (CSV)** from the dashboard (or `GET /api/export/pilot.csv`): docs required/received, docs parsed, discrepancies caught, missing docs, readiness, plus pilot columns (`partner`, `baseline_minutes`, `boxbridge_minutes`, `minutes_saved`, `willingness_to_pay_usd`, `partner_interest`, `baseline_source`, `pilot_notes`).
- Copy relevant numbers into `docs/plan/pilot-metrics.csv`; add manual metrics (manual audit minutes vs Boxbridge, days saved, payment interest).
- Keep screenshots/PDF reports and partner messages (without sensitive personal data) for traction slides.
- Record which findings the broker confirmed/dismissed/overrode via the review link; this is the basis for improving rules and checks.

## What not to do (save time)

- Do not retype invoice data into Excel; upload the document.
- Do not send client documents through the public GitHub repo.
- Do not open/close the SQLite DB by hand; use the CSV export.
- Do not treat OCR/rule checks as validated based only on synthetic tests; get broker review on 10–20 real documents before selling measured accuracy.
- Do not use HS codes without broker validation: the 12 current rules are examples and `unverified` until recorded otherwise via `rule_admin.py`.
- Do not assume the upload, report, and review links are interchangeable: each token grants a different capability. Do not paste a review link into public channels.

## If the factory/broker are on different devices (campus demo)

1. Run `$env:BOXBRIDGE_HOST='0.0.0.0'; python app/server.py` (PowerShell) or use the Docker/Render options in [deployment.md](deployment.md).
2. Open `http://<LAN-IP-of-computer>:8791` from a phone/laptop on the same network.
3. Magic/report/review links generated in the browser use the origin you opened — so open the app via the LAN IP, not `127.0.0.1`, when sharing links.
4. If devices are on different networks, use a hosted deployment (see [deployment.md](deployment.md)). The current app has no user login and exposes all owner endpoints without auth — only host a demo instance with non-sensitive demo data until the [security.md](security.md) hardening list is done.
