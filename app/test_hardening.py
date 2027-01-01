"""Hardening round 2027-01-02: credentials, MFA prod, prefs, callback, conditional docs, permit alerts, PDF pack."""

import hashlib
import hmac
import io
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import time
import urllib.parse
import zipfile

BASE = os.path.dirname(os.path.abspath(__file__))
if BASE not in sys.path:
    sys.path.insert(0, BASE)
from test_security import Client, free_port, start_server, stop  # noqa: E402
from test_features import dev_env  # noqa: E402
import server  # noqa: E402


def main():
    tmp = tempfile.mkdtemp(prefix="boxbridge_hard_")
    port = free_port()
    env = dev_env(
        tmp,
        port,
        BOXBRIDGE_ENV="production",
        BOXBRIDGE_DEMO="0",
        BOXBRIDGE_SEED_DEMO="0",
        BOXBRIDGE_ROLE_TOKENS=json.dumps({"system_admin": "adm-hard-token-123"}),
        BOXBRIDGE_SECRET_KEY="s" * 40,
        BOXBRIDGE_ENCRYPTION_KEY="e" * 40,
        BOXBRIDGE_RATE_LIMIT_AUTH="100",
        BOXBRIDGE_RATE_LIMIT="500",
        BOXBRIDGE_NOTIFY_CALLBACK_SECRET="cbsec-hardening",
    )
    proc = start_server(env, port)
    try:
        db = env["BOXBRIDGE_DB"]
        admin = Client(port)
        admin.login("adm-hard-token-123")

        # create ops + privileged compliance users via tenant admin
        st, created, _ = admin.req(
            "POST",
            "/api/users",
            {"name": "Ops H", "email": "opsh@example.test", "role": "ops_operator"},
        )
        assert st == 201, (st, created)
        ops_tok = created["token"]
        st, comp, _ = admin.req(
            "POST",
            "/api/users",
            {
                "name": "Comp H",
                "email": "comph@example.test",
                "role": "compliance_reviewer",
            },
        )
        assert st == 201, (st, comp)
        comp_id = comp["user"]["id"]
        comp_tok = comp["token"]

        # DA-016 MFA enforced for privileged in production
        bad = Client(port)
        st, out, _ = bad.req("POST", "/api/auth/login", {"token": comp_tok})
        assert st == 403 and "MFA" in out["error"], (st, out)
        st, two, _ = admin.req("POST", f"/api/users/{comp_id}/2fa", {"enabled": True})
        assert st == 200 and two.get("pending") and not two["twofa_enabled"], (st, two)
        ctr = int(time.time() // 30)
        st, conf, _ = admin.req(
            "POST",
            f"/api/users/{comp_id}/2fa/confirm",
            {"otp": server._totp_at(two["twofa_secret"], ctr)},
        )
        assert st == 200 and conf["twofa_enabled"], (st, conf)
        c2 = Client(port)
        st, out2, _ = c2.req(
            "POST",
            "/api/auth/login",
            {"token": comp_tok, "otp": server._totp_at(two["twofa_secret"], ctr + 1)},
        )
        assert st == 200 and out2["authenticated"], (st, out2)
        st, rr, _ = admin.req("POST", f"/api/users/{comp_id}/recovery-codes/reset", {})
        assert st == 200 and len(rr["recovery_codes"]) == 8, (st, rr)

        # DA-007 credential registry: scopes, expiry, revoke, cookie invalidation
        st, cr, _ = admin.req(
            "POST",
            "/api/credentials",
            {
                "role": "ops_operator",
                "scopes": ["read"],
                "expires_days": 30,
                "label": "readonly-ops",
            },
        )
        assert st == 201 and cr["token"].startswith("bxc_"), (st, cr)
        c_ro = Client(port)
        st, meta, _ = c_ro.req("GET", "/api/meta", headers={"X-Api-Token": cr["token"]})
        assert st == 200, (st, meta)
        st, denied, _ = c_ro.req(
            "POST",
            "/api/shipments",
            {
                "buyer": "X",
                "product": "Y",
                "hs_code": "3304.99.00",
                "qty": 1,
                "unit_value": 1,
            },
            headers={"X-Api-Token": cr["token"]},
        )
        assert st == 403, (st, denied)
        st, cr2, _ = admin.req(
            "POST",
            "/api/credentials",
            {"role": "ops_operator", "expires_days": 1, "label": "ops-temp"},
        )
        assert st == 201, (st, cr2)
        c_ok = login_tok = Client(port)
        out = c_ok.login(cr2["token"])
        assert out["role"] == "ops_operator" and "write" in out["scopes"], out
        con = sqlite3.connect(db)
        con.execute(
            "UPDATE role_credentials SET expires_at='2000-01-01T00:00:00Z' WHERE id=?",
            (cr2["id"],),
        )
        con.commit()
        con.close()
        st, exp, _ = c_ok.req("GET", "/api/meta")
        assert st == 401, (st, exp)
        st, cr3, _ = admin.req(
            "POST",
            "/api/credentials",
            {"role": "ops_operator", "expires_days": 10, "label": "ops-revoke"},
        )
        assert st == 201
        c3 = Client(port)
        c3.login(cr3["token"])
        st, rev, _ = admin.req("POST", f"/api/credentials/{cr3['id']}/revoke", {})
        assert st == 200 and rev["revoked"], (st, rev)
        assert c3.req("GET", "/api/meta")[0] == 401
        assert (
            Client(port).req("GET", "/api/meta", headers={"X-Api-Token": cr3["token"]})[
                0
            ]
            == 401
        )
        st, creds, _ = admin.req("GET", "/api/credentials")
        assert (
            st == 200 and creds["credentials"] and "token_hash" not in json.dumps(creds)
        ), creds

        # operator session for shipment flows
        ops = Client(port)
        ops.login(ops_tok)

        # DA-019 notification preferences
        st, pref, _ = ops.req(
            "PUT",
            "/api/notification-preferences",
            {"channel": "email", "enabled": False},
        )
        assert st == 200 and pref["enabled"] is False, (st, pref)
        st, prefs, _ = ops.req("GET", "/api/notification-preferences")
        assert st == 200 and any(
            x["channel"] == "email" and x["enabled"] == 0 for x in prefs["preferences"]
        ), prefs

        # Stage 4: conditional COO/API/profile/preference claim
        st, ship, _ = ops.req(
            "POST",
            "/api/shipments",
            {
                "buyer": "PT H",
                "product": "Serum H",
                "hs_code": "3304.99.00",
                "qty": 5,
                "unit_value": 10,
                "incoterm": "FOB",
                "origin": "Guangzhou, CN",
                "destination": "Tanjung Priok, ID",
            },
        )
        assert st == 201, (st, ship)
        sid = ship["id"]
        docs = {d["doc_key"]: d for d in ship["docs"]}
        assert (
            docs["coo"]["label"] == "Certificate of Origin (COO)"
            and "Form E" not in docs["coo"]["label"]
        ), docs["coo"]
        assert docs["api"]["requirement_status"] == "manual_review", docs["api"]
        assert "form_e" not in docs, docs
        st, prof, _ = ops.req(
            "PUT",
            "/api/org-profile",
            {
                "importer_type": "API-P",
                "nib": "123",
                "business_activity": "Produksi sendiri",
                "import_purpose": "Bahan produksi",
                "verification_source": "NIB uji",
                "verified": True,
            },
        )
        assert (
            st == 200
            and prof["importer_type"] == "API-P"
            and prof["profile_verified_at"]
        ), (st, prof)
        st, det, _ = ops.req("GET", f"/api/shipments/{sid}")
        docs = {d["doc_key"]: d for d in det["docs"]}
        assert (
            docs["api"]["label"] == "Import License (API-P)"
            and docs["api"]["requirement_status"] == "required"
        ), docs["api"]
        st, patched, _ = ops.req(
            "PATCH", f"/api/shipments/{sid}", {"preference_claim": True}
        )
        assert st == 200, (st, patched)
        docs = {d["doc_key"]: d for d in patched["docs"]}
        assert docs["form_e"]["requirement_status"] == "required", docs.get("form_e")

        # Stage 6: permit expiry alert, remediation task, gate blocker, ops alerts
        st, perm, _ = ops.req(
            "POST",
            "/api/permits",
            {
                "permit_code": "BPOM-NA",
                "holder": "PT H",
                "issuer": "BPOM",
                "valid_until": "2000-01-01",
                "evidence": "uji",
            },
        )
        assert st == 201 and perm["status"] == "expired", (st, perm)
        st, alerts, _ = ops.req("GET", "/api/permits/alerts")
        assert st == 200 and any(a["kind"] == "expired" for a in alerts["alerts"]), (
            alerts
        )
        st, det, _ = ops.req("GET", f"/api/shipments/{sid}")
        codes = [b["code"] for b in det["compliance"]["blockers"]]
        assert "permit_expired" in codes, codes
        rem = det.get("remediation") or []
        assert any("kedaluwarsa" in (x.get("finding_text") or "") for x in rem), rem
        st, ops_al, _ = ops.req("GET", "/api/ops/alerts")
        assert st == 200 and ops_al["alerts"], ops_al
        acodes = [a["code"] for a in ops_al["alerts"]]
        assert "permit_expired" in acodes and "rule_unverified" in acodes, acodes

        # Stage 6: Evidence Pack PDF + nested zip layout
        st, zbytes, hdr = ops.req("GET", f"/api/shipments/{sid}/evidence-pack")
        assert (
            st == 200
            and isinstance(zbytes, str)
            and "zip" in (hdr.get("Content-Type") or "")
        ), (st, hdr)
        # Client decodes non-json as utf-8; fetch raw via urllib for binary zip
        import urllib.request

        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/shipments/{sid}/evidence-pack",
            headers={"Cookie": ops.cookie},
        )
        with urllib.request.urlopen(req, timeout=20) as r:
            raw_zip = r.read()
        zf = zipfile.ZipFile(io.BytesIO(raw_zip))
        names = set(zf.namelist())
        expected = {
            "Boxbridge_Evidence_Pack/Evidence_Summary.pdf",
            "Boxbridge_Evidence_Pack/Evidence_Documents.zip",
            "Boxbridge_Evidence_Pack/manifest.json",
            "Boxbridge_Evidence_Pack/audit_history.json",
            "Boxbridge_Evidence_Pack/README.txt",
        }
        assert expected <= names, names
        assert zf.read("Boxbridge_Evidence_Pack/Evidence_Summary.pdf").startswith(
            b"%PDF"
        ), "not pdf"

        # DA-020 notification provider callback
        con = sqlite3.connect(db)
        cur = con.execute(
            "INSERT INTO notifications(shipment_id, org_id, kind, recipient, subject, body, dedup_key, created_at, provider_message_id) VALUES (?,?,?,?,?,?,?,?,?)",
            (
                sid,
                "default",
                "test",
                "ops@example.test",
                "Subj",
                "Body",
                "cb-test-1",
                "2027-01-01T00:00:00Z",
                "msg-123",
            ),
        )
        nid = cur.lastrowid
        con.commit()
        con.close()
        cb = Client(port)
        body = {
            "event_id": "ev-1",
            "provider_message_id": "msg-123",
            "status": "delivered",
            "occurred_at": "2027-01-01T00:00:01Z",
        }
        raw = json.dumps(body).encode()
        bad_sig = {
            "Content-Type": "application/json",
            "X-Boxbridge-Signature": "sha256=" + "0" * 64,
        }
        st, _o, _ = cb.req(
            "POST",
            "/api/notifications/provider-callback",
            raw_body=raw,
            headers=bad_sig,
        )
        assert st == 401, st
        sig = hmac.new(b"cbsec-hardening", raw, hashlib.sha256).hexdigest()
        hdr = {
            "Content-Type": "application/json",
            "X-Boxbridge-Signature": "sha256=" + sig,
        }
        st, c1, _ = cb.req(
            "POST", "/api/notifications/provider-callback", raw_body=raw, headers=hdr
        )
        assert st == 200 and c1["duplicate"] is False, (st, c1)
        st, c2, _ = cb.req(
            "POST", "/api/notifications/provider-callback", raw_body=raw, headers=hdr
        )
        assert st == 200 and c2["duplicate"] is True, (st, c2)
        body2 = {
            "event_id": "ev-2",
            "provider_message_id": "msg-123",
            "status": "failed",
            "occurred_at": "2027-01-01T00:00:02Z",
        }
        raw2 = json.dumps(body2).encode()
        sig2 = hmac.new(b"cbsec-hardening", raw2, hashlib.sha256).hexdigest()
        st, c3, _ = cb.req(
            "POST",
            "/api/notifications/provider-callback",
            raw_body=raw2,
            headers={
                "Content-Type": "application/json",
                "X-Boxbridge-Signature": "sha256=" + sig2,
            },
        )
        assert st == 200, (st, c3)
        con = sqlite3.connect(db)
        row = con.execute(
            "SELECT provider_status, status FROM notifications WHERE id=?", (nid,)
        ).fetchone()
        con.close()
        assert row[0] == "failed" and row[1] == "failed", row

        # DA-022 HTTPS email adapter + WhatsApp version default
        import notify_worker

        old = {
            k: os.environ.get(k)
            for k in (
                "BOXBRIDGE_EMAIL_API_URL",
                "BOXBRIDGE_EMAIL_API_KEY",
                "BOXBRIDGE_EMAIL_FROM",
            )
        }
        try:
            os.environ["BOXBRIDGE_EMAIL_API_URL"] = "http://insecure.example/send"
            os.environ["BOXBRIDGE_EMAIL_API_KEY"] = "k"
            os.environ["BOXBRIDGE_EMAIL_FROM"] = "noreply@example.test"
            try:
                notify_worker.send_email_https(
                    {"recipient": "a@b.test", "subject": "s", "body": "b"}
                )
                raise AssertionError("http URL harus ditolak")
            except RuntimeError as exc:
                assert "https" in str(exc).lower(), exc
            os.environ["BOXBRIDGE_EMAIL_API_URL"] = "https://mail.example/send"
            assert (
                notify_worker.choose_channel({"recipient": "a@b.test"}, "auto")
                == "email_https"
            )
        finally:
            for k, v in old.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        assert (
            "v26.0"
            in open(os.path.join(BASE, "notify_worker.py"), encoding="utf-8").read()
        )

        st, ready, _ = Client(port).req("GET", "/readyz")
        assert st == 200 and ready["checks"]["schema_migrations_ok"] is True, ready
        print("HARDENING TESTS OK")
    finally:
        stop(proc)
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
