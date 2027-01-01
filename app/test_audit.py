"""Negative multi-tenant authorization + audit regressions (DA-006..015, DA-043)."""

import hashlib
import json
import os
import shutil
import sqlite3
import sys
import tempfile

BASE = os.path.dirname(os.path.abspath(__file__))
if BASE not in sys.path:
    sys.path.insert(0, BASE)
from test_security import Client, free_port, start_server, stop  # noqa: E402
from test_features import dev_env  # noqa: E402


def add_user(db, org, role, token, name="User"):
    con = sqlite3.connect(db)
    con.execute(
        "INSERT INTO app_users(org_id, name, email, role, token_hash, active, created_at, updated_at) VALUES (?,?,?,?,?,1,?,?)",
        (
            org,
            name,
            f"{name.lower()}-{hashlib.sha256(token.encode()).hexdigest()[:6]}@{org}.test",
            role,
            hashlib.sha256(token.encode()).hexdigest(),
            "2027-01-01T00:00:00Z",
            "2027-01-01T00:00:00Z",
        ),
    )
    con.commit()
    con.close()


def login(port, token):
    c = Client(port)
    c.login(token)
    return c


def main():
    tmp = tempfile.mkdtemp(prefix="boxbridge_audit_")
    port = free_port()
    plat = "plat-audit-token"
    env = dev_env(
        tmp,
        port,
        BOXBRIDGE_DEMO="1",
        BOXBRIDGE_SEED_DEMO="1",
        BOXBRIDGE_ROLE_TOKENS=json.dumps({"platform_admin": plat}),
        BOXBRIDGE_ROLE_ORGS=json.dumps({"platform_admin": "platform"}),
    )
    proc = start_server(env, port)
    try:
        db = env["BOXBRIDGE_DB"]
        demo = Client(port)
        anon = Client(port)
        add_user(db, "org-a", "system_admin", "tok-a-admin")
        add_user(db, "org-a", "ops_operator", "tok-a-ops")
        add_user(db, "org-b", "system_admin", "tok-b-admin")
        add_user(db, "org-b", "ops_operator", "tok-b-ops")
        a_admin = login(port, "tok-a-admin")
        a_ops = login(port, "tok-a-ops")
        b_admin = login(port, "tok-b-admin")
        b_ops = login(port, "tok-b-ops")
        plat_c = login(port, plat)
        assert a_ops.req("GET", "/api/auth/me")[1]["org_id"] == "org-a"

        # Tenant isolation across shipment surfaces
        payload = {
            "buyer": "PT Alpha",
            "product": "Barang A",
            "hs_code": "3304.99.00",
            "qty": 5,
            "unit_value": 10,
            "incoterm": "FOB",
        }
        st, created, _ = a_ops.req("POST", "/api/shipments", payload)
        assert st == 201, (st, created)
        sid = created["id"]
        for method, path, data in (
            ("GET", f"/api/shipments/{sid}", None),
            ("PATCH", f"/api/shipments/{sid}", {"qty": 9}),
            ("POST", f"/api/shipments/{sid}/advance", {}),
            ("POST", f"/api/shipments/{sid}/dispatch", {}),
            ("GET", f"/api/shipments/{sid}/export", None),
            ("GET", f"/api/shipments/{sid}/evidence-pack", None),
            ("GET", f"/api/shipments/{sid}/comments", None),
            ("POST", f"/api/shipments/{sid}/comments", {"body": "x"}),
            ("GET", f"/api/shipments/{sid}/remediation", None),
            ("GET", f"/api/shipments/{sid}/deadlines", None),
            ("POST", f"/api/shipments/{sid}/assign", {"reviewer": "x"}),
            (
                "POST",
                f"/api/shipments/{sid}/tracking-events",
                {"provider": "p", "external_id": "e", "event_type": "t", "status": "s"},
            ),
            ("POST", f"/api/shipments/{sid}/tracking-token", {}),
        ):
            st, out, _ = b_ops.req(method, path, data)
            assert st == 403, (method, path, st, out)
        st, out, _ = b_admin.req("DELETE", f"/api/shipments/{sid}")
        assert st in (403, 404), (st, out)
        # Search & lists scoped
        st, res, _ = b_ops.req("GET", "/api/search?q=Alpha")
        assert st == 200 and not res["shipments"], res
        st, lst, _ = b_ops.req("GET", "/api/shipments")
        assert st == 200 and all(s["id"] != sid for s in lst["shipments"]), lst
        # Jobs scoped
        con = sqlite3.connect(db)
        cur = con.execute(
            "INSERT INTO ocr_jobs(shipment_id, doc_key, status, created_at) VALUES (?,?,?,?)",
            (sid, "invoice", "queued", "2027-01-01T00:00:00Z"),
        )
        jid = cur.lastrowid
        con.commit()
        con.close()
        st, aj, _ = a_ops.req("GET", "/api/jobs")
        assert st == 200 and any(j["id"] == jid for j in aj["jobs"]), aj
        st, bj, _ = b_ops.req("GET", "/api/jobs")
        assert st == 200 and not bj["jobs"], bj
        st, bjd, _ = b_ops.req("GET", f"/api/jobs/{jid}")
        assert st in (403, 404), (st, bjd)

        # Tenant admin cannot create system_admin; platform_admin can approve regulatory updates only
        st, esc, _ = a_admin.req(
            "POST",
            "/api/users",
            {"name": "X", "email": "x@a.test", "role": "system_admin"},
        )
        assert st == 403, (st, esc)
        st, upd, _ = a_ops.req(
            "POST",
            "/api/regulatory-updates",
            {
                "hs_code": "3304.99.00",
                "proposed": {
                    "description": "Other beauty / skincare preparations",
                    "category": "Kosmetik",
                    "permits": ["BPOM-NA", "HALAL"],
                    "notes": "baru",
                },
                "source": "JDIH uji",
            },
        )
        assert st == 201 and upd["org_id"] == "org-a" and upd["source_hash"], (st, upd)
        st, blist, _ = b_ops.req("GET", "/api/regulatory-updates")
        assert st == 200 and all(u["id"] != upd["id"] for u in blist["updates"]), blist
        st, aappr, _ = a_admin.req(
            "POST", f"/api/regulatory-updates/{upd['id']}/approve", {"note": "x"}
        )
        assert st == 403, (st, aappr)
        add_user(db, "platform", "platform_admin", "tok-plat2", name="Plat2")
        plat2 = login(port, "tok-plat2")
        st, pappr1, _ = plat_c.req(
            "POST",
            f"/api/regulatory-updates/{upd['id']}/approve",
            {"note": "ok platform 1"},
        )
        assert st == 200 and pappr1["status"] == "pending_second_approval", (st, pappr1)
        st, psame, _ = plat_c.req(
            "POST",
            f"/api/regulatory-updates/{upd['id']}/approve",
            {"note": "same"},
        )
        assert st == 403, (st, psame)
        st, pappr, _ = plat2.req(
            "POST",
            f"/api/regulatory-updates/{upd['id']}/approve",
            {"note": "ok platform 2"},
        )
        assert st == 200 and pappr["status"] == "approved", (st, pappr)

        # Demo endpoints gated: demo role only, demo org/data_origin only
        st, ob, _ = a_admin.req("GET", "/api/demo/outbox")
        assert st == 403, (st, ob)
        st, sim, _ = a_admin.req(
            "POST", "/api/demo/simulate", {"action": "advance", "shipment_id": sid}
        )
        assert st == 403, (st, sim)
        st, sim2, _ = demo.req(
            "POST", "/api/demo/simulate", {"action": "advance", "shipment_id": sid}
        )
        assert st in (403, 404), (st, sim2)
        st, stt, _ = demo.req("GET", "/api/demo/status")
        assert st == 200 and stt["storage"] == "ephemeral", stt

        # Tracking token expiry/revocation + no ref access
        st, tkt, _ = a_ops.req("POST", f"/api/shipments/{sid}/tracking-token", {})
        assert st == 201, (st, tkt)
        st, trk, _ = anon.req("GET", "/api/track?token=" + tkt["token"])
        assert st == 200 and trk["route_quality"]["is_gps"] is False, trk
        st, _deny, _ = anon.req("GET", "/api/track?ref=" + created["ref"])
        assert st == 400, st
        con = sqlite3.connect(db)
        con.execute(
            "UPDATE tracking_tokens SET expires_at='2000-01-01T00:00:00Z' WHERE shipment_id=?",
            (sid,),
        )
        con.commit()
        con.close()
        st, expired, _ = anon.req("GET", "/api/track?token=" + tkt["token"])
        assert st == 404, (st, expired)

        # Classification relabel + readyz detail + permits
        st, cls, _ = a_ops.req(
            "POST",
            f"/api/shipments/{sid}/classifications",
            {
                "hs_code": "3304.10.00",
                "confidence": 0.9,
                "attributes": {"bahan": "krim"},
                "evidence": "foto label",
            },
        )
        assert (
            st == 201
            and cls["method"] == "human_assisted_client_supplied"
            and cls["ai_generated"] is False
            and cls["review_required"] is True
        ), cls
        st, ready, _ = anon.req("GET", "/readyz")
        assert st in (200, 503) and "schema_migrations_ok" in ready["checks"], ready
        st, p, _ = a_ops.req(
            "POST",
            "/api/permits",
            {"permit_code": "BPOM-NA", "valid_until": "2000-01-01", "evidence": "x"},
        )
        assert st == 201 and p["status"] == "expired", (st, p)
        st, bl, _ = b_ops.req("GET", "/api/permits")
        assert st == 200 and not bl["permits"], bl

        # Session revocation: logout-independent version bump kills old cookie
        add_user(db, "org-a", "ops_operator", "tok-a-ops2", name="Ops2")
        c2 = login(port, "tok-a-ops2")
        assert c2.req("GET", "/api/meta")[0] == 200
        st, users, _ = a_admin.req("GET", "/api/users")
        uid = next(u["id"] for u in users["users"] if u["email"].startswith("ops2-"))
        st, _, _ = a_admin.req("POST", f"/api/users/{uid}/active", {"active": False})
        assert st == 200
        assert c2.req("GET", "/api/meta")[0] == 401
        print("AUDIT TESTS OK")
    finally:
        stop(proc)
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
