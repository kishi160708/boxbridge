# AGENTS.md — Boxbridge

Pre-shipment compliance and live clearance tracker for regulated goods imported China→Indonesia.
Stack: Python stdlib + SQLite + static SPA (no framework, no new dependencies unless asked).

## Commands

- Run: `python -X utf8 app/server.py` (http://127.0.0.1:8791, override `BOXBRIDGE_PORT`; demo OFF by default; demo lokal: `BOXBRIDGE_DEMO=1`)
- Tests:
  - `python -X utf8 app/test_smoke.py` — expects `SMOKE OK`, `DEMO SEED OK`, `OCR IMAGE OK`, `REVIEW OK`, `REVIEW MIGRATION OK`
  - `python -X utf8 app/test_rules.py` — expects `RULES TESTS OK`
  - `python -X utf8 app/test_security.py` — expects `SECURITY TESTS OK` (P0 auth/gate/upload/audit)
  - `python -X utf8 app/backup_db.py --out <file>` — backup online + integrity check
- Status backlog lengkap: `docs/plan/backlog-status.md`; runbook: `docs/plan/runbook.md`; kontrak API: `docs/plan/openapi.yaml`
- Rules CLIs: `python -X utf8 app/rule_admin.py`, `python -X utf8 app/import_rules.py`

## Map

- `app/server.py` — HTTP server, SQLite schema, JSON API, static SPA
- `app/rule_admin.py`, `app/import_rules.py` — HS rule provenance admin/import
- `app/test_smoke.py`, `app/test_rules.py` — verification entrypoints; use these before claiming done
- `docs/` — competition, research, plan, submission; `tools/` — helper scripts
- Known security note S-1: report API still returns the upload token — flag it if you touch reports, don't widen it

## Rules

- Smallest correct change; reuse helpers already in `app/server.py`; no new deps or abstractions.
- UI is trilingual (ID / EN / 中文); keep all three in sync when changing strings.
- Don't commit secrets, uploads, or local DB files.

- Simulation: `python -X utf8 app/simulate_hangzhou.py --reset --serve --port 8791` (data fiktif Hangzhou, `sim/` ignored); guide `docs/plan/simulation-hangzhou.md`; test `python -X utf8 app/test_simulation.py`
- `python -X utf8 app/test_audit.py` → `AUDIT TESTS OK` (negative multi-tenant + audit regressions)
- python -X utf8 app/test_hardening.py → HARDENING TESTS OK
