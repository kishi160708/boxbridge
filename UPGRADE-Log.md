# UPGRADE-Log — Boxbridge

Log append-only ronde upgrade-loop. Format: `[ronde N] prioritas | item | file:baris | bukti`.

[ronde 1] P0 security | Path traversal `doc_key` di upload magic link menulis file di luar folder shipment | app/server.py:_upload (validasi doc_key milik shipment sebelum tulis file) | RED sebelum fix: `python -X utf8 app/test_smoke.py` → AssertionError `escaped__x.pdf` tertulis di temp root (exit 1); GREEN sesudah fix: request 404, 0 file bocor, `SMOKE OK` exit 0.
[ronde 1] P1 logic | Clean Dispatch lolos walau audit dokumen punya temuan level error (HS invoice bentrok) | app/server.py:_dispatch + app/static/app.js (tombol disabled saat ada error audit) | test regresi baru: 7/7 dokumen diterima + 1 error audit → dispatch 400 `Error audit: ...`, stage tetap 0; `python -X utf8 app/test_smoke.py` exit 0.
