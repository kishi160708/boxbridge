# Metrik & Analytics Boxbridge (BB-052/BB-060)

Sumber implementasi: `GET /api/analytics?data_origin=production|pilot|demo` di `app/server.py` (`_stats`).
Versi definisi: `metrics-v2`. Setiap response menyertakan `generated_at`, `definitions`, `metrics`, dan `field_metrics`.

| Metrik | Definisi | Sumber | Catatan |
|---|---|---|---|
| `total` | Jumlah shipment pada org + `data_origin` terfilter | `shipments` | Default production; demo tidak bercampur |
| `released` | Shipment dengan `stage >= 5` (Released) | `shipments` + gate evidence | Hanya stage yang lolos gate |
| `in_transit` | Shipment stage 3 atau 4 | `shipments` | |
| `blocked` | Shipment dengan minimal 1 blocker gate | `_compliance_gate` | Termasuk rule unverified |
| `missing_docs` | Temuan `Dokumen wajib belum diterima` | `_issues` | Per dokumen |
| `docs_received` / `docs_parsed` | Dokumen received / parsed (`ok/ocr/partial`) | `docs` | Partial tidak dihitung fully parsed untuk gate |
| `discrepancies_caught` | Temuan audit level error/warn | `_audit` | |
| `pilot_shipments` | Shipment dengan baseline & boxbridge minutes | `shipments` | Hanya origin terfilter |
| `minutes_saved` | Σ (baseline - boxbridge) | `shipments` | |
| `verified_evidence` | Evidence shipment `verified=1` | `shipment_evidence` | |
| `demo_records_excluded` | Jumlah record demo org ini | `shipments` | Transparansi; bukan bagian KPI production |
| `rate_limit_blocked_events` | Total event rate limit blocked | `/api/metrics` | Monitoring |
| `uptime_process_metrics` | requests/errors/seconds proses | `/api/metrics` | Per instance |

## Aturan data
- Demo/synthetic WAJIB `data_origin='demo'` dan tidak masuk KPI default production/pilot.
- Dashboard `/api/meta` memakai origin default (`production`, atau `demo` hanya saat `BOXBRIDGE_DEMO=1`).
- Traction/revenue/pilot claim tidak boleh dihitung dari data demo (`docs/plan/external-evidence-tracker.md`).
- Reproducibility: panggilan berurutan tanpa perubahan data menghasilkan `metrics` identik (diuji `app/test_features.py`).


## Field metrics (proxy akurasi per field)

`field_metrics` dihitung dari `docs.extract_json` (field non-underscore) + `field_overrides`, difilter `org_id` dan `data_origin`:
`extracted`, `overrides`, `override_rate`, `avg_confidence` (dari `_provenance` OCR, null bila non-OCR),
`low_conf_count`, `low_confidence_rate`, `accuracy_proxy = 1 - override_rate`.
Ini **proxy koreksi manual, bukan ground truth**; diuji di `app/test_features.py` (BB-022/BB-052).
