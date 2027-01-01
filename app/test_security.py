"""Security regression suite (P0 backlog). Jalankan: python -X utf8 app/test_security.py"""

import hashlib
import http.client
import json
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start_server(env, port):
    proc = subprocess.Popen(
        [sys.executable, os.path.join(BASE, "server.py")],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    for _ in range(80):
        try:
            with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/healthz", timeout=1
            ) as r:
                if r.status == 200:
                    return proc
        except Exception:
            time.sleep(0.1)
    proc.kill()
    raise AssertionError(
        "Server tidak start: " + (proc.stdout.read() or b"").decode("utf-8", "replace")
    )


def stop(proc):
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
    proc.stdout.close()


class Client:
    def __init__(self, port):
        self.port = port
        self.cookie = ""
        self.csrf = ""

    def req(self, method, path, data=None, headers=None, raw_body=None):
        hdr = dict(headers or {})
        body = raw_body
        if data is not None:
            body = json.dumps(data).encode()
            hdr.setdefault("Content-Type", "application/json")
        if self.cookie:
            hdr["Cookie"] = self.cookie
        if self.csrf and method not in ("GET", "HEAD"):
            hdr.setdefault("X-CSRF-Token", self.csrf)
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", data=body, headers=hdr, method=method
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                raw = r.read()
                ctype = r.headers.get_content_type()
                out = (
                    json.loads(raw)
                    if ctype == "application/json"
                    else raw.decode("utf-8", "replace")
                )
                return r.status, out, r.headers
        except urllib.error.HTTPError as e:
            raw = e.read()
            try:
                out = json.loads(raw)
            except Exception:
                out = raw.decode("utf-8", "replace")
            return e.code, out, e.headers

    def login(self, token):
        st, out, hdr = self.req("POST", "/api/auth/login", {"token": token})
        assert st == 200, (st, out)
        sc = hdr.get("Set-Cookie") or ""
        self.cookie = sc.split(";", 1)[0]
        self.csrf = out["csrf_token"]
        return out


def test_prod_fail_fast():
    base = dict(
        os.environ,
        BOXBRIDGE_ENV="production",
        BOXBRIDGE_DEMO="0",
        BOXBRIDGE_PORT=str(free_port()),
        BOXBRIDGE_DB=os.path.join(tempfile.mkdtemp(), "x.db"),
    )
    # tanpa auth
    env = dict(base, BOXBRIDGE_SECRET_KEY="s" * 40, BOXBRIDGE_ENCRYPTION_KEY="e" * 40)
    p = subprocess.run(
        [sys.executable, os.path.join(BASE, "server.py")],
        env=env,
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert p.returncode != 0 and "BOXBRIDGE_ROLE_TOKENS" in (p.stdout + p.stderr), (
        p.stderr
    )
    # demo on di production
    env2 = dict(env, BOXBRIDGE_OWNER_TOKEN="owner-token-123", BOXBRIDGE_DEMO="1")
    p2 = subprocess.run(
        [sys.executable, os.path.join(BASE, "server.py")],
        env=env2,
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert p2.returncode != 0 and "DEMO" in (p2.stdout + p2.stderr), p2.stderr
    # tanpa encryption key
    env3 = dict(env, BOXBRIDGE_OWNER_TOKEN="owner-token-123")
    env3.pop("BOXBRIDGE_ENCRYPTION_KEY")
    p3 = subprocess.run(
        [sys.executable, os.path.join(BASE, "server.py")],
        env=env3,
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert p3.returncode != 0 and "ENCRYPTION" in (p3.stdout + p3.stderr), p3.stderr
    print("PROD CONFIG FAIL-FAST OK")


def test_prod_flow():
    tmp = tempfile.mkdtemp(prefix="boxbridge_sec_")
    port = free_port()
    roles = {
        "system_admin": "sys-" + "a" * 32,
        "ops_operator": "ops-" + "b" * 32,
        "compliance_reviewer": "comp-" + "c" * 32,
        "broker_reviewer": "brok-" + "d" * 32,
        "read_only": "read-" + "e" * 32,
    }
    env = dict(
        os.environ,
        BOXBRIDGE_ENV="production",
        BOXBRIDGE_DEMO="0",
        BOXBRIDGE_DB=os.path.join(tmp, "prod.db"),
        BOXBRIDGE_UPLOADS=os.path.join(tmp, "uploads"),
        BOXBRIDGE_ROLE_TOKENS=json.dumps(roles),
        BOXBRIDGE_SECRET_KEY="k" * 40,
        BOXBRIDGE_ENCRYPTION_KEY="enckey-" + "z" * 32,
        BOXBRIDGE_SYNC_EXTRACT="1",
        BOXBRIDGE_PORT=str(port),
    )
    proc = start_server(env, port)
    try:
        anon = Client(port)
        st, out, _ = anon.req("GET", "/healthz")
        assert st == 200, out
        st, out, _ = anon.req("GET", "/readyz")
        assert st == 200, out
        st, out, _ = anon.req("GET", "/api/meta")
        assert st == 401, (st, out)
        st, out, _ = anon.req("GET", "/api/shipments")
        assert st == 401, (st, out)
        st, out, _ = anon.req("POST", "/api/auth/login", {"token": "salah"})
        assert st == 401, (st, out)

        ops = Client(port)
        ops.login(roles["ops_operator"])
        st, meta, _ = ops.req("GET", "/api/meta")
        assert st == 200 and meta["demo_enabled"] is False, (st, meta)
        assert meta["stats"]["total"] == 0, meta

        # CSRF wajib untuk cookie session.
        payload = {
            "buyer": "PT Uji",
            "product": "Serum",
            "hs_code": "3304.99.00",
            "qty": 10,
            "unit_value": 5,
            "incoterm": "FOB",
        }
        st, out, _ = ops.req(
            "POST", "/api/shipments", payload, headers={"X-CSRF-Token": "salah"}
        )
        assert st == 403, (st, out)
        st, created, _ = ops.req("POST", "/api/shipments", payload)
        assert st == 201, (st, created)
        sid = created["id"]
        raw_tokens = [created["token"], created["share_token"], created["review_token"]]
        assert all(len(t) >= 40 for t in raw_tokens), raw_tokens
        assert len(set(raw_tokens)) == 3

        # DB hanya menyimpan hash token, bukan token mentah.
        db_path = env["BOXBRIDGE_DB"]
        con = sqlite3.connect(db_path)
        con.row_factory = sqlite3.Row
        row = con.execute("SELECT * FROM shipments WHERE id=?", (sid,)).fetchone()
        blob = json.dumps(dict(row))
        for raw in raw_tokens:
            assert raw not in blob, "raw token tersimpan di DB"
        assert (
            len(
                con.execute(
                    "SELECT id FROM capability_tokens WHERE shipment_id=?", (sid,)
                ).fetchall()
            )
            == 3
        )
        # File upload terenkripsi (bukan plaintext) dicek nanti setelah upload.
        con.close()

        st, det, _ = ops.req("GET", f"/api/shipments/{sid}")
        assert st == 200 and det["compliance"]["decision"] == "block", det.get(
            "compliance"
        )
        assert any(
            b["code"] == "rule_unverified" for b in det["compliance"]["blockers"]
        ), det["compliance"]

        # Read-only tidak boleh menulis.
        ro = Client(port)
        ro.login(roles["read_only"])
        st, out, _ = ro.req("POST", "/api/shipments", payload)
        assert st == 403, (st, out)
        st, out, _ = ro.req("GET", "/api/shipments")
        assert st == 200 and out["total"] == 1, out

        # Body limits ketat.
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        conn.putrequest("POST", "/api/shipments")
        conn.putheader("Content-Type", "application/json")
        conn.putheader("Cookie", ops.cookie)
        conn.putheader("X-CSRF-Token", ops.csrf)
        conn.putheader("Content-Length", "-1")
        conn.endheaders()
        r = conn.getresponse()
        assert r.status == 400, r.status
        r.read()
        conn.close()

        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        conn.putrequest("POST", "/api/shipments")
        conn.putheader("Content-Type", "application/json")
        conn.putheader("Cookie", ops.cookie)
        conn.putheader("X-CSRF-Token", ops.csrf)
        conn.putheader("Connection", "close")
        conn.endheaders()
        r = conn.getresponse()
        assert r.status == 411, r.status
        r.read()
        conn.close()

        # Upload: PDF korup ditolak, ekstensi mismatch ditolak, teks valid diterima & terenkripsi.
        up_tok = created["token"]
        st, out, _ = anon.req(
            "POST",
            f"/api/upload/{up_tok}/invoice",
            raw_body=b"%PDF-1.4 rusak",
            headers={"X-Filename": "invoice.pdf"},
        )
        assert st == 400, (st, out)
        st, out, _ = anon.req(
            "POST",
            f"/api/upload/{up_tok}/invoice",
            raw_body=b"COMMERCIAL INVOICE",
            headers={"X-Filename": "invoice.exe"},
        )
        assert st == 415, (st, out)
        st, out, _ = anon.req(
            "POST",
            f"/api/upload/{up_tok}/invoice",
            raw_body=b"COMMERCIAL INVOICE\nInvoice No: INV-SEC-1\n",
            headers={"X-Filename": "invoice.txt"},
        )
        assert st == 200, (st, out)
        assert out["docs"][0]["version"] == 1
        files = []
        for root, _dirs, names in os.walk(env["BOXBRIDGE_UPLOADS"]):
            for n in names:
                files.append(os.path.join(root, n))
        assert files and all(open(f, "rb").read(6) == b"BBENC1" for f in files), files

        # Versi upload immutabel (v1 tetap ada, v2 dibuat) dan tanpa overwrite.
        st, out, _ = anon.req(
            "POST",
            f"/api/upload/{up_tok}/invoice",
            raw_body=b"COMMERCIAL INVOICE\nInvoice No: INV-SEC-2\n",
            headers={"X-Filename": "invoice.txt"},
        )
        assert st == 200 and out["docs"][0]["version"] == 2, out
        con = sqlite3.connect(db_path)
        vers = [
            r[0]
            for r in con.execute(
                "SELECT version_no FROM document_versions WHERE shipment_id=? AND doc_key='invoice' ORDER BY id",
                (sid,),
            ).fetchall()
        ]
        assert vers == [1, 2], vers
        con.close()

        # Review broker wajib login di production.
        review_tok = created["review_token"]
        st, rev, _ = anon.req("GET", f"/api/review/{review_tok}")
        assert st == 200, (st, rev)
        finding = rev["issues"][0]
        st, out, _ = anon.req(
            "POST",
            f"/api/review/{review_tok}/review",
            {"finding_text": finding["text"], "decision": "confirm", "note": "x"},
        )
        assert st == 401, (st, out)
        broker = Client(port)
        broker.login(roles["broker_reviewer"])
        st, out, _ = broker.req("GET", f"/api/shipments/{sid}")
        assert st == 403, (st, out)
        st, out, _ = anon.req(
            "POST",
            f"/api/review/{review_tok}/review",
            {"finding_text": finding["text"], "decision": "confirm", "note": "x"},
            headers={"Cookie": broker.cookie, "X-CSRF-Token": broker.csrf},
        )
        assert st == 403, (st, out)
        admin = Client(port)
        admin.login(roles["system_admin"])
        st, out, _ = admin.req(
            "POST", f"/api/shipments/{sid}/assign", {"reviewer": "broker_reviewer"}
        )
        assert st == 200 and out["assigned_reviewer"] == "broker_reviewer", (st, out)
        st, out, _ = anon.req(
            "POST",
            f"/api/review/{review_tok}/review",
            {"finding_text": finding["text"], "decision": "confirm", "note": "x"},
            headers={"Cookie": broker.cookie, "X-CSRF-Token": broker.csrf},
        )
        assert st == 200 and out["review"]["reviewer"] == "broker_reviewer", (st, out)

        # Fail-closed gate -?verifikasi rule -?lengkapi dokumen -?evidence -?Released.
        con = sqlite3.connect(db_path)
        con.execute(
            "UPDATE hs_rules SET verification_status='broker-verified', verified_by='Broker Uji', verified_at='2026-12-31T00:00:00Z' WHERE hs_code='3304.99.00'"
        )
        con.commit()
        for doc in created["docs"]:
            if doc["doc_key"] == "invoice":
                continue
            st, out, _ = anon.req(
                "POST",
                f"/api/upload/{up_tok}/{doc['doc_key']}",
                raw_body=b"Dokumen pendukung teks",
                headers={"X-Filename": "dok.txt"},
            )
            assert st == 200, (doc["doc_key"], st, out)
        st, out, _ = ops.req("POST", f"/api/shipments/{sid}/dispatch", {})
        assert st == 200 and out["stage"] == 2, (st, out)
        st, out, _ = ops.req("POST", f"/api/shipments/{sid}/advance", {})
        assert st == 200 and out["stage"] == 3, (st, out)
        st, out, _ = ops.req("POST", f"/api/shipments/{sid}/advance", {})
        assert st == 400 and "customs" in out["error"].lower(), (st, out)
        st, out, _ = ops.req(
            "POST",
            f"/api/shipments/{sid}/evidence",
            {
                "kind": "customs",
                "note": "PIB SPPB terverifikasi",
                "evidence_ref": "SPPB-1",
            },
        )
        assert st == 200, (st, out)
        st, out, _ = ops.req("POST", f"/api/shipments/{sid}/advance", {})
        assert st == 200 and out["stage"] == 4, (st, out)
        st, out, _ = ops.req(
            "POST",
            f"/api/shipments/{sid}/evidence",
            {"kind": "clearance", "note": "Dokumen pelepasan", "evidence_ref": "REL-1"},
        )
        assert st == 200, (st, out)
        st, out, _ = ops.req("POST", f"/api/shipments/{sid}/advance", {})
        assert st == 400 and "released" in out["error"].lower(), (st, out)
        comp = Client(port)
        comp.login(roles["compliance_reviewer"])
        st, out, _ = comp.req("POST", f"/api/shipments/{sid}/advance", {})
        assert st == 200 and out["stage"] == 5, (st, out)
        st, out, _ = ro.req("DELETE", f"/api/shipments/{sid}")
        assert st == 403, (st, out)

        # Org isolation: token terikat server-side ke org user (X-Org-Id diabaikan).
        other = Client(port)
        tok_b = "bxb_tenant_b_1234567890abcdef"
        con = sqlite3.connect(db_path)
        con.execute(
            "INSERT INTO app_users(org_id, name, email, role, token_hash, active, created_at, updated_at) VALUES (?,?,?,?,?,1,?,?)",
            (
                "org-b",
                "Ops B",
                "ops-b@example.com",
                "ops_operator",
                hashlib.sha256(tok_b.encode()).hexdigest(),
                "2026-12-31T00:00:00Z",
                "2026-12-31T00:00:00Z",
            ),
        )
        con.commit()
        con.close()
        other.login(tok_b)
        st, created_b, _ = other.req("POST", "/api/shipments", payload)
        assert st == 201 and created_b.get("org_id") == "org-b", (st, created_b)
        st, out, _ = ops.req("GET", f"/api/shipments/{created_b['id']}")
        assert st == 403, (st, out)
        st, out, _ = other.req("GET", f"/api/shipments/{sid}")
        assert st == 403, (st, out)
        # Header X-Org-Id dari klien tidak boleh memindahkan tenant.
        st, out, _ = other.req(
            "GET", f"/api/shipments/{sid}", headers={"X-Org-Id": "default"}
        )
        assert st == 403, (st, out)

        # Token kedaluwarsa ditolak.
        con = sqlite3.connect(db_path)
        con.execute(
            "UPDATE capability_tokens SET expires_at='2000-01-01T00:00:00Z' WHERE token_type='share' AND shipment_id=?",
            (sid,),
        )
        con.commit()
        con.close()
        st, out, _ = anon.req("GET", f"/api/report/{created['share_token']}")
        assert st == 404, (st, out)

        # Audit ledger hash chain valid, dan terdeteksi bila diubah.
        st, out, _ = comp.req("GET", "/api/audit/verify")
        assert st == 200 and out["ok"] is True, out
        con = sqlite3.connect(db_path)
        con.execute("UPDATE audit_log SET before_json='{\"tampered\":1}' WHERE id=1")
        con.commit()
        con.close()
        st, out, _ = comp.req("GET", "/api/audit/verify")
        assert st == 200 and out["ok"] is False, out
        print("PROD SECURITY FLOW OK")
    finally:
        stop(proc)
        shutil.rmtree(tmp, ignore_errors=True)


def test_import_rejects_unknown_permit():
    tmp = tempfile.mkdtemp(prefix="boxbridge_permit_")
    csv_path = os.path.join(tmp, "rules.csv")
    with open(csv_path, "w", encoding="utf-8", newline="") as fh:
        fh.write(
            "hs_code,description,category,permits,notes\n9999.02.01,Produk,Kategori,IZIN-ASING,catatan\n"
        )
    env = dict(
        os.environ,
        BOXBRIDGE_DB=os.path.join(tmp, "r.db"),
        BOXBRIDGE_UPLOADS=os.path.join(tmp, "u"),
        BOXBRIDGE_DEMO="0",
    )
    p = subprocess.run(
        [
            sys.executable,
            os.path.join(BASE, "import_rules.py"),
            "--csv",
            csv_path,
            "--source",
            "uji",
        ],
        env=env,
        capture_output=True,
        text=True,
    )
    assert p.returncode != 0 and "registry" in (p.stderr + p.stdout).lower(), (
        p.stdout,
        p.stderr,
    )
    print("PERMIT REGISTRY OK")


if __name__ == "__main__":
    test_prod_fail_fast()
    test_import_rejects_unknown_permit()
    test_prod_flow()
    print("SECURITY TESTS OK")
