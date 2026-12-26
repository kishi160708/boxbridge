"""Smoke test end-to-end lewat HTTP. Jalankan: python test_smoke.py"""

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))


def req(port, method, path, data=None, headers=None):
    body = data if isinstance(data, (bytes, type(None))) else json.dumps(data).encode()
    hdr = dict(headers or {})
    if isinstance(data, dict):
        hdr.setdefault("Content-Type", "application/json")
    r = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}", data=body, headers=hdr, method=method
    )
    try:
        with urllib.request.urlopen(r, timeout=10) as resp:
            raw = resp.read()
            return resp.status, json.loads(
                raw
            ) if resp.headers.get_content_type() == "application/json" else raw.decode(
                "utf-8"
            )
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, raw.decode("utf-8", "replace")


def main():
    tmp = tempfile.mkdtemp(prefix="boxbridge_test_")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = dict(
        os.environ,
        BOXBRIDGE_DB=os.path.join(tmp, "test.db"),
        BOXBRIDGE_UPLOADS=os.path.join(tmp, "uploads"),
        BOXBRIDGE_DEMO="0",
        BOXBRIDGE_PORT=str(port),
        PYTHONIOENCODING="utf-8",
    )
    proc = subprocess.Popen(
        [sys.executable, os.path.join(BASE, "server.py")],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    try:
        for _ in range(50):
            try:
                st, _ = req(port, "GET", "/api/meta")
                if st == 200:
                    break
            except Exception:
                time.sleep(0.1)
        else:
            raise AssertionError("Server tidak start")

        st, meta = req(port, "GET", "/api/meta")
        assert st == 200 and len(meta["stages"]) == 6 and len(meta["rules"]) == 12, meta

        st, html = req(port, "GET", "/")
        assert st == 200 and "Boxbridge" in html
        st, body = req(port, "GET", "/../server.py")
        assert st == 403 and "ThreadingHTTPServer" not in str(
            body
        )  # traversal tidak membocorkan source

        # Pre-check: HS 3304.99.00 -> 5 dokumen dasar + BPOM-NA + HALAL = 7
        st, d = req(
            port,
            "POST",
            "/api/shipments",
            {
                "buyer": "PT Uji",
                "product": "Serum Uji 30ml",
                "hs_code": "3304.99.00",
                "qty": 10,
                "unit_value": 5,
                "incoterm": "FOB",
            },
        )
        assert st == 201, d
        assert d["rule"]["category"] == "Kosmetik" and len(d["docs"]) == 7, d["docs"]
        assert d["readiness"] == 0 and len(d["issues"]) == 7, d["issues"]

        # Dispatch harus ditolak saat dokumen belum lengkap
        st, err = req(port, "POST", f"/api/shipments/{d['id']}/dispatch")
        assert st == 400 and "belum diterima" in err["error"], (st, err)

        # Upload lewat magic link (tanpa login) untuk semua dokumen wajib
        token = d["token"]
        for doc in d["docs"]:
            st, up = req(
                port,
                "POST",
                f"/api/upload/{token}/{doc['doc_key']}",
                data=b"%PDF-1.4 dummy",
                headers={"X-Filename": urllib.parse.quote("dokumen uji.pdf")},
            )
            assert st == 200, (doc, up)
        st, d = req(port, "GET", f"/api/shipments/{d['id']}")
        assert d["readiness"] == 100 and d["issues"] == [], d["issues"]
        assert any(x["filename"] == "dokumen_uji.pdf" for x in d["docs"])
        saved = os.listdir(os.path.join(tmp, "uploads", token))
        assert len(saved) == 7, saved

        st, d = req(port, "POST", f"/api/shipments/{d['id']}/dispatch")
        assert st == 200 and d["stage"] == 2 and d["stage_name"] == "Permits Filed", d
        st, d = req(port, "POST", f"/api/shipments/{d['id']}/advance")
        assert d["stage"] == 3, d

        # HS tidak dikenal -> error temuan, bukan crash
        st, d2 = req(
            port,
            "POST",
            "/api/shipments",
            {
                "buyer": "PT Uji",
                "product": "Barang misterius",
                "hs_code": "9999.99.99",
                "qty": 1,
                "unit_value": 1,
            },
        )
        assert st == 201 and any(
            "belum ada di basis data" in i["text"] for i in d2["issues"]
        ), d2["issues"]
        st, err = req(
            port,
            "POST",
            "/api/shipments",
            {"buyer": "X", "product": "Y", "hs_code": "abc"},
        )
        assert st == 400, (st, err)
        st, err = req(
            port,
            "POST",
            "/api/upload/token-palsu/invoice",
            data=b"x",
            headers={"X-Filename": "a.pdf"},
        )
        assert st == 404, (st, err)

        st, meta2 = req(port, "GET", "/api/meta")
        assert meta2["stats"]["total"] == 2 and meta2["stats"]["in_transit"] == 1, (
            meta2["stats"]
        )
        print("SMOKE OK:", json.dumps(meta2["stats"]))
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
