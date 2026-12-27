# Deployment Guide — Boxbridge MVP

The MVP is a single Python process (`app/server.py`) serving both the JSON API and the static SPA, storing all state in SQLite (`BOXBRIDGE_DB`) and a local upload folder (`BOXBRIDGE_UPLOADS`). No external database, cache, or cloud service is required.

> **Verification status:** local, LAN/demo, and test commands in this guide were executed on Windows with Python 3.13.15, `pymupdf` 2.2 (or newer), and `rapidocr-onnxruntime` installed. **Docker, Render, and Procfile platform runs were NOT tested** because Docker is unavailable in this environment (`docker --version` → command not found) and there is no Render account/CLI here. Treat `Dockerfile`, `render.yaml`, and `Procfile` as reviewed-but-unverified templates and expect to validate them on the target host.

## Environment variables

| Variable | Default | Used by | Notes |
|---|---|---|---|
| `BOXBRIDGE_HOST` | `127.0.0.1` | `server.py` | Set `0.0.0.0` for LAN, Docker, Render, or any container. |
| `BOXBRIDGE_PORT` | `8791` | `server.py` | Must map to the platform's `PORT` on PaaS/Procfile hosts. |
| `BOXBRIDGE_DB` | `<repo>/app/boxbridge.db` | `server.py`, CLIs | SQLite file; parent directory must exist or be creatable. For containers use `/data/boxbridge.db`. |
| `BOXBRIDGE_UPLOADS` | `<repo>/app/uploads` | `server.py` | Upload root; created by `init_db()`. For containers use `/data/uploads`. |
| `BOXBRIDGE_DEMO` | `1` | `server.py` | `1` seeds two fake demo shipments when the DB has zero shipments; `0` disables seeding. Set `0` before any real pilot data. |

## 1. Local run (Windows PowerShell / macOS / Linux)

```bash
pip install pymupdf rapidocr-onnxruntime
cd app
python server.py
# open http://127.0.0.1:8791
```

Or from the repository root:

```bash
python -X utf8 app/server.py
```

Optional environment overrides (PowerShell):

```powershell
$env:BOXBRIDGE_PORT='8791'; $env:BOXBRIDGE_HOST='127.0.0.1'; python -X utf8 app/server.py
```

Verify with the test suites (run from repo root):

```bash
python -X utf8 app/test_smoke.py   # SMOKE OK / DEMO SEED OK / OCR IMAGE OK / REVIEW OK / REVIEW MIGRATION OK
python -X utf8 app/test_rules.py   # RULES TESTS OK
```

The tests spawn isolated servers on random ports with temporary DBs/uploads; they do not touch `app/boxbridge.db`.

### Dependencies

- Python 3.10+ (CI uses 3.12; verified locally on 3.13.15); standard library only for the server itself.
- `pymupdf` — PDF text extraction, rasterizing scanned PDF pages, generating `seed_assets/invoice_scan_demo.pdf`.
- `rapidocr-onnxruntime` — local OCR for scanned PDFs and images (CI and Docker pin `1.2.3`).
- `pypdf` — optional fallback for PDF text layers.
- Linux requires `libgl1` (OpenCV runtime for RapidOCR); CI installs it via `apt-get`. Without OCR packages the app still runs; scanned documents are marked as needing manual OCR.

## 2. LAN / demo on campus

```powershell
$env:BOXBRIDGE_HOST='0.0.0.0'
python -X utf8 app/server.py
```

1. Find the computer's LAN IP (e.g. `192.168.1.20`).
2. Open `http://192.168.1.20:8791` from phones/laptops on the same network.
3. Generate magic/report/review links from that LAN origin (the SPA builds links from `location.origin`), not from `127.0.0.1`.
4. Windows Firewall may prompt to allow inbound TCP on port 8791 the first time.
5. LAN traffic is plain HTTP with no auth; see [security.md](security.md). Use demo data only.

Demo mode: with `BOXBRIDGE_DEMO=1` (default) and an empty DB, the server creates:
- a clean solar-panel shipment (7/7 docs, stage 1, demo pilot data), and
- a cosmetics shipment with the OCR-scanned invoice `app/seed_assets/invoice_scan_demo.pdf` (two qty warnings, five documents still missing).

To reset the demo, stop the server and delete the DB and uploads folder (or point env vars at a fresh temp directory). Seeding only occurs when `shipments` is empty.

Optional: regenerate the seeded scan asset with `python -X utf8 app/make_seed_assets.py`.

## 3. Docker (config provided, not tested here)

Files: `Dockerfile` at repo root.

```bash
docker build -t boxbridge .
docker run --rm -p 8791:8791 -v boxbridge-data:/data boxbridge
# open http://127.0.0.1:8791
```

What the image does:
- Base `python:3.12-slim`; installs `libgl1`, `libglib2.0-0`, and `libgomp1` via apt (OpenCV/RapidOCR/ONNX runtime libraries), then `pymupdf` and `rapidocr-onnxruntime==1.2.3`.
- Copies `app/` to `/app/app/` (server, static files, CLIs, seed assets).
- Sets `BOXBRIDGE_HOST=0.0.0.0`, `BOXBRIDGE_PORT=8791`, `BOXBRIDGE_DB=/data/boxbridge.db`, `BOXBRIDGE_UPLOADS=/data/uploads`, `PYTHONUNBUFFERED=1`.
- Creates `/data/uploads`, declares `VOLUME /data`, exposes `8791`.
- `CMD ["python", "-X", "utf8", "app/server.py"]`.

Persistence: mount a volume at `/data`; without it, the SQLite DB and uploads are lost when the container is removed. The demo seed runs on first start with an empty `/data/boxbridge.db`; set `-e BOXBRIDGE_DEMO=0` when using real data.

CLIs inside the container (optional):

```bash
docker run --rm -v boxbridge-data:/data boxbridge python -X utf8 app/rule_admin.py list
docker run --rm -v boxbridge-data:/data boxbridge python -X utf8 app/rule_admin.py verify --hs 3304.10.00 --by "Broker Name"
```

Validate on the target host before relying on it:
- `docker build` succeeds (RapidOCR/OpenCV wheels on slim Debian; `libgl1` is the known system dependency).
- OCR works inside the container (`test_smoke.py` can be run with `docker run --rm boxbridge python -X utf8 app/test_smoke.py`; it needs no external network).
- Data persists across container restarts with the volume.
- CPU/memory: RapidOCR model load takes seconds and OCR uses significant CPU; allocate at least 1 GB RAM.

## 4. Render (blueprint provided, not tested here)

File: `render.yaml` (Render Blueprint at repo root). Intended setup: a Docker web service built from `./Dockerfile`, health check `/api/meta`, persistent disk mounted at `/data`.

```text
render.yaml
  services:
    - type: web, runtime: docker, dockerfilePath: ./Dockerfile
      healthCheckPath: /api/meta
      disk: /data (1 GB)
      env: BOXBRIDGE_HOST=0.0.0.0, BOXBRIDGE_DB=/data/boxbridge.db,
           BOXBRIDGE_UPLOADS=/data/uploads, BOXBRIDGE_DEMO=1
```

Steps once the repo is pushed to GitHub:
1. Render Dashboard → **New → Blueprint** → connect the GitHub repository.
2. Review the service; apply. The service uses a paid instance type (`starter`) because Render persistent disks are not available on the free plan.
3. After deploy, open the `onrender.com` URL; `/api/meta` must return 200.
4. In Render, the app must listen on `0.0.0.0` and on Render's `PORT`. The blueprint overrides the start command with `sh -c 'BOXBRIDGE_PORT=${PORT:-8791} exec python -X utf8 app/server.py'` so the app follows Render's `PORT`. If the override is not applied by your Render plan/version, set `BOXBRIDGE_PORT=10000` (Render's default `PORT`) in the service environment and remove the override.

Free-plan fallback: remove the `disk` block and use `plan: free`; the app runs, but the SQLite DB and uploads are **ephemeral** and reset on every deploy/restart (demo data is reseeded). Do not use the free fallback for real pilot data.

Public-demo caveat: a Render URL is reachable by anyone and the MVP has no login, rate limiting, or fixed report/upload token isolation (see [security.md](security.md)). Use `BOXBRIDGE_DEMO=1` with fake data only. A public real-data deployment needs the P0 hardening items first.

## 5. Procfile platforms (Heroku-style; provided, not tested here)

File: `Procfile`:

```text
web: sh -c 'BOXBRIDGE_HOST=0.0.0.0 BOXBRIDGE_PORT=${PORT:-8791} BOXBRIDGE_DB=${BOXBRIDGE_DB:-/data/boxbridge.db} BOXBRIDGE_UPLOADS=${BOXBRIDGE_UPLOADS:-/data/uploads} exec python -X utf8 app/server.py'
```

Notes:
- Many PaaS buildpacks expect a `requirements.txt` or `Pipfile`; this repo does not include one (allowed file list excluded it). Add `pymupdf` and `rapidocr-onnxruntime==1.2.3` and an `Aptfile`/buildpack for `libgl1` on the platform side, or build from the provided `Dockerfile` instead.
- The filesystem on such platforms is usually ephemeral; mount a persistent volume at `/data` or override `BOXBRIDGE_DB` / `BOXBRIDGE_UPLOADS` to persistent paths. Ensure the parent directories are writable/creatable.
- The process binds `0.0.0.0` and maps `$PORT` using shell expansion; `sh -c` is supported on Linux dynos.

## 6. CI

`.github/workflows/ci.yml` runs on pushes to `main` and on pull requests:

```yaml
runs-on: ubuntu-latest
python-version: "3.12"
sudo apt-get update && sudo apt-get install -y libgl1
pip install pymupdf rapidocr-onnxruntime==1.2.3
python -X utf8 app/test_smoke.py
python -X utf8 app/test_rules.py
```

## 7. Backup, upgrade, troubleshooting

- **Backup:** stop writes or copy `BOXBRIDGE_DB` plus the `BOXBRIDGE_UPLOADS` directory (the `/data` volume in Docker); both are plain files. Restore by placing them back before starting.
- **Upgrade/migration:** `init_db()` runs on startup and adds missing columns/indexes (`share_token`, `review_token`, `reviewed_by/at`, pilot fields, doc extraction columns) and backfills missing tokens; `finding_reviews` and `rule_verifications` are created automatically by the server/CLIs.
- **OCR unavailable / missing `libgl1`:** the server still starts and uploads still save; scanned docs show status `scanned` and a "perlu OCR" info finding. Install `libgl1` and the OCR packages to enable extraction.
- **Port already in use:** set `BOXBRIDGE_PORT` to another port (and update the Docker `-p` mapping / Render `PORT`).
- **Demo data not appearing:** seed only runs when `BOXBRIDGE_DEMO=1` and `SELECT COUNT(*) FROM shipments` is 0; delete the DB or use a fresh volume.
- **Permission errors on `/data`:** ensure the volume mount is writable by the container user; `init_db()` creates the uploads directory but not the DB's parent directory.
- **Wrong links in shared messages:** links use the origin currently open in the browser; open the app via the LAN IP/public URL before copying links.
