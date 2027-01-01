"""Demo center, user management, webhook, and static SEO page tests (audit DA)."""

import hashlib
import hmac
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

BASE = os.path.dirname(os.path.abspath(__file__))
if BASE not in sys.path:
    sys.path.insert(0, BASE)
from test_security import Client, free_port, start_server, stop  # noqa: E402
from test_features import create, dev_env  # noqa: E402
import server  # noqa: E402


def signed(body, secret, nonce):
    raw = json.dumps(body).encode()
    ts = str(int(time.time()))
    sig = hmac.new(
        secret.encode(), (ts + ".").encode() + raw, hashlib.sha256
    ).hexdigest()
    hdr = {
        "Content-Type": "application/json",
        "X-Boxbridge-Timestamp": ts,
        "X-Boxbridge-Signature": "sha256=" + sig,
        "X-Boxbridge-Nonce": nonce,
    }
    return raw, hdr


def main():
    tmp = tempfile.mkdtemp(prefix="boxbridge_demo_")
    port = free_port()
    outbox = os.path.join(tmp, "notifications.outbox.jsonl")
    webhook_secret = "whsec-demo-test"
    admin_token = "adm-demo-token-123456"
    env = dev_env(
        tmp,
        port,
        BOXBRIDGE_DEMO="1",
        BOXBRIDGE_SEED_DEMO="1",
        BOXBRIDGE_TRACKING_WEBHOOK_SECRET=webhook_secret,
        BOXBRIDGE_OUTBOX_FILE=outbox,
        BOXBRIDGE_ROLE_TOKENS=json.dumps({"system_admin": admin_token}),
    )
    proc = start_server(env, port)
    try:
        c = Client(port)  # anonymous demo role: demo_operator org demo
        anon = Client(port)
        adm = Client(port)
        out = adm.login(admin_token)
        assert out["role"] == "system_admin", out

        # Static SEO pages, sitemap, robots (public, no auth)
        for path, needle in (
            ("/about", "Tentang Boxbridge"),
            ("/help", "Cara memakai Boxbridge"),
            ("/privacy", "Kebijakan Privasi"),
            ("/terms", "Syarat & Ketentuan"),
            ("/contact", "Hubungi Boxbridge"),
        ):
            st, html, _ = anon.req("GET", path)
            assert st == 200 and needle in html and 'rel="canonical"' in html, (
                path,
                st,
            )
        st, sm, hdr = anon.req("GET", "/sitemap.xml")
        assert st == 200 and "<loc>" in sm and "xml" in (hdr.get("Content-Type") or "")
        st, robots, _ = anon.req("GET", "/robots.txt")
        assert st == 200 and "Sitemap:" in robots and "Disallow: /api/" in robots
        st, html, _ = anon.req("GET", "/")
        assert st == 200 and "/admin_demo.js" in html and "#/demo" in html

        # Demo status: least-privilege role, ephemeral temp DB
        st, status, _ = c.req("GET", "/api/demo/status")
        assert st == 200 and status["demo_enabled"] is True, status
        assert status["auto_login"] is True and status["storage"] == "ephemeral", status
        assert status["counts"]["shipments"] >= 2, status
        assert status["channels"]["tracking_webhook_configured"] is True, status
        assert status["channels"]["outbox_file"].endswith("notifications.outbox.jsonl")
        st, me, _ = c.req("GET", "/api/auth/me")
        assert st == 200 and me["role"] == "demo_operator" and me["org_id"] == "demo", (
            me
        )
        st, denied, _ = c.req(
            "POST",
            "/api/users",
            {"name": "X", "email": "x@e.com", "role": "ops_operator"},
        )
        assert st == 403, (st, denied)
        st, denied_sim, _ = adm.req(
            "POST", "/api/demo/simulate", {"action": "advance", "shipment_id": 1}
        )
        assert st == 403, (st, denied_sim)

        # Users: create (tenant admin cannot create system_admin), list, login, 403 non-admin
        st, esc, _ = adm.req(
            "POST",
            "/api/users",
            {"name": "Esc", "email": "esc@example.com", "role": "system_admin"},
        )
        assert st == 403, (st, esc)
        st, created, _ = adm.req(
            "POST",
            "/api/users",
            {"name": "Ops Satu", "email": "ops1@example.com", "role": "ops_operator"},
        )
        assert st == 201 and created["token"].startswith("bxb_"), (st, created)
        ops_token = created["token"]
        uid = created["user"]["id"]
        st, users, _ = adm.req("GET", "/api/users")
        assert st == 200 and len(users["users"]) == 1 and len(users["roles"]) == 5
        assert "token_hash" not in users["users"][0] and ops_token not in str(users)
        ops = Client(port)
        out = ops.login(ops_token)
        assert out["role"] == "ops_operator" and out["actor"] == "ops1@example.com", out
        st, _u, _ = ops.req("GET", "/api/users")
        assert st == 403, st
        st, dup, _ = adm.req(
            "POST",
            "/api/users",
            {"name": "Dup", "email": "ops1@example.com", "role": "read_only"},
        )
        assert st >= 400, (st, dup)

        # Rotate token: old invalid + old session revoked (session_version)
        old_ops_cookie_req = ops.req("GET", "/api/meta")
        assert old_ops_cookie_req[0] == 200
        st, rot, _ = adm.req("POST", f"/api/users/{uid}/rotate", {})
        assert (
            st == 200 and rot["token"].startswith("bxb_") and rot["token"] != ops_token
        )
        st, err, _ = ops.req("GET", "/api/meta")
        assert st == 401, (st, err)
        bad = Client(port)
        st, err, _ = bad.req("POST", "/api/auth/login", {"token": ops_token})
        assert st == 401, (st, err)
        good = Client(port)
        good.login(rot["token"])

        # 2FA enrollment pending -> confirm with valid TOTP -> recovery codes once
        st, two, _ = adm.req("POST", f"/api/users/{uid}/2fa", {"enabled": True})
        assert (
            st == 200
            and two.get("pending") is True
            and not two["twofa_enabled"]
            and two["twofa_secret"]
        ), two
        assert two["otpauth"].startswith("otpauth://"), two
        # Pending enrollment is not active yet; after confirm login requires OTP
        ctr = int(time.time() // 30)
        st, badconfirm, _ = adm.req(
            "POST", f"/api/users/{uid}/2fa/confirm", {"otp": "000000"}
        )
        assert st == 400, (st, badconfirm)
        confirm_code = server._totp_at(two["twofa_secret"], ctr)
        st, conf, _ = adm.req(
            "POST", f"/api/users/{uid}/2fa/confirm", {"otp": confirm_code}
        )
        assert (
            st == 200 and conf["twofa_enabled"] and len(conf["recovery_codes"]) == 8
        ), (st, conf)
        recovery = conf["recovery_codes"][0]
        # Secret never returned again after enabled
        bad2 = Client(port)
        st, err, _ = bad2.req("POST", "/api/auth/login", {"token": rot["token"]})
        assert st == 401, (st, err)
        st, err, _ = bad2.req(
            "POST", "/api/auth/login", {"token": rot["token"], "otp": "000000"}
        )
        assert st == 401, (st, err)
        st, two_again, _ = adm.req("POST", f"/api/users/{uid}/2fa", {"enabled": True})
        assert st == 200 and "twofa_secret" not in two_again, two_again
        # Replay same TOTP counter rejected
        replay = Client(port)
        st, err, _ = replay.req(
            "POST", "/api/auth/login", {"token": rot["token"], "otp": confirm_code}
        )
        assert st == 401, (st, err)
        # Next counter accepted
        code2 = server._totp_at(two["twofa_secret"], ctr + 1)
        ok2 = Client(port)
        st, out2, login_hdr = ok2.req(
            "POST", "/api/auth/login", {"token": rot["token"], "otp": code2}
        )
        assert st == 200 and out2["authenticated"], (st, out2)
        ok2.cookie = (login_hdr.get("Set-Cookie") or "").split(";", 1)[0]
        ok2.csrf = out2["csrf_token"]

        # Active toggle revokes sessions and blocks login; recovery code works once
        st, off, _ = adm.req("POST", f"/api/users/{uid}/active", {"active": False})
        assert st == 200 and off["active"] is False, (st, off)
        st, err, _ = ok2.req("GET", "/api/meta")
        assert st == 401, (st, err)
        offc = Client(port)
        st, err, _ = offc.req(
            "POST",
            "/api/auth/login",
            {"token": rot["token"], "recovery_code": recovery},
        )
        assert st == 401, (st, err)
        st, on, _ = adm.req("POST", f"/api/users/{uid}/active", {"active": True})
        assert st == 200 and on["active"] is True
        rc = Client(port)
        st, rout, _ = rc.req(
            "POST",
            "/api/auth/login",
            {"token": rot["token"], "recovery_code": recovery},
        )
        assert st == 200 and rout["authenticated"], (st, rout)
        rc2 = Client(port)
        st, err, _ = rc2.req(
            "POST",
            "/api/auth/login",
            {"token": rot["token"], "recovery_code": recovery},
        )
        assert st == 401, (st, err)

        # Demo simulation: shipment, advance, tracking token, notification
        st, listing, _ = c.req("GET", "/api/shipments")
        assert st == 200 and listing["shipments"], listing
        ship = listing["shipments"][0]
        assert ship.get("data_origin") == "demo", ship
        st, before, _ = c.req("GET", f"/api/shipments/{ship['id']}")
        stage_before = before["stage"]
        st, sim, _ = c.req(
            "POST",
            "/api/demo/simulate",
            {"action": "advance", "shipment_id": ship["id"]},
        )
        assert (
            st == 200
            and sim["action"] == "advance"
            and sim["stage"] == min(stage_before + 1, 5)
        ), (st, sim)
        st, det, _ = c.req("GET", f"/api/shipments/{ship['id']}")
        actors = [ev.get("actor") for ev in det.get("events", [])]
        assert "demo-sim" in actors, actors
        # Public tracker requires opaque token, not ref
        st, no_tok, _ = anon.req("GET", "/api/track?ref=" + ship["ref"])
        assert st == 400, (st, no_tok)
        st, tt, _ = c.req("POST", f"/api/shipments/{ship['id']}/tracking-token", {})
        assert st == 201 and tt["token"].startswith("trk_"), (st, tt)
        st, trk, _ = anon.req("GET", "/api/track?token=" + tt["token"])
        assert st == 200 and any(
            t["provider"] == "demo-sim" for t in trk["tracking_events"]
        ), trk
        assert trk["route_quality"]["is_gps"] is False
        st, sim2, _ = c.req(
            "POST",
            "/api/demo/simulate",
            {"action": "track_event", "shipment_id": ship["id"]},
        )
        assert st == 200 and sim2["action"] == "track_event" and sim2["external_id"], (
            st,
            sim2,
        )
        st, sim3, _ = c.req(
            "POST",
            "/api/demo/simulate",
            {"action": "notify", "shipment_id": ship["id"]},
        )
        assert st == 200 and sim3.get("notification_id"), (st, sim3)
        st, sim4, _ = c.req(
            "POST",
            "/api/demo/simulate",
            {"action": "complete", "shipment_id": ship["id"]},
        )
        assert st == 200 and sim4["stage"] == 5, (st, sim4)
        st, notifs, _ = c.req("GET", "/api/notifications")
        assert st == 200 and len(notifs["notifications"]) >= 2, notifs
        recips = {n["recipient"] for n in notifs["notifications"]}
        assert "ops_operator" not in recips, recips

        # Outbox worker writes JSONL without tokens; demo outbox endpoint redacts PII
        r = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                os.path.join(BASE, "notify_worker.py"),
                "--db",
                env["BOXBRIDGE_DB"],
                "--outbox",
                outbox,
                "--channel",
                "outbox",
                "--limit",
                "10",
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert (
            r.returncode == 0 and "NOTIFY OK" in r.stdout and "failed=0" in r.stdout
        ), r.stdout + r.stderr
        raw = open(outbox, encoding="utf-8").read().lower()
        assert "token" not in raw and raw.strip(), raw[:200]
        st, ob, _ = c.req("GET", "/api/demo/outbox?limit=20")
        assert st == 200 and ob["entries"], ob
        for e in ob["entries"]:
            assert "recipient" not in e and "subject" not in e and "body" not in e, e
        st, ob_adm, _ = adm.req("GET", "/api/demo/outbox?limit=20")
        assert st == 403, (st, ob_adm)

        # Signed tracking webhook: reject missing/bad signature, replay nonce, unknown provider
        wh = Client(port)
        body = {
            "ref": ship["ref"],
            "provider": "jne-api",
            "external_id": "WEB-1",
            "event_type": "arrived",
            "status": "Arrived at warehouse",
            "occurred_at": "2027-01-01T10:00:00Z",
            "location": "Jakarta",
            "payload": {"secret": "should-not-leak", "location": "Jakarta"},
        }
        st, _e, _ = wh.req("POST", "/api/tracking/webhook", body)
        assert st == 401, st
        raw_b, hdr = signed(body, webhook_secret, "nonce-1")
        bad_hdr = dict(hdr)
        bad_hdr["X-Boxbridge-Signature"] = "sha256=" + "0" * 64
        st, _e, _ = wh.req(
            "POST", "/api/tracking/webhook", raw_body=raw_b, headers=bad_hdr
        )
        assert st == 401, st
        st, w1, _ = wh.req("POST", "/api/tracking/webhook", raw_body=raw_b, headers=hdr)
        assert (
            st == 201 and w1["inserted"] is True and w1["source_authenticated"] is True
        ), (st, w1)
        st, w_replay, _ = wh.req(
            "POST", "/api/tracking/webhook", raw_body=raw_b, headers=hdr
        )
        assert st == 409, (st, w_replay)
        raw_b2, hdr2 = signed(body, webhook_secret, "nonce-2")
        st, w2, _ = wh.req(
            "POST", "/api/tracking/webhook", raw_body=raw_b2, headers=hdr2
        )
        assert st == 200 and w2["duplicate"] is True, (st, w2)
        bad_provider = dict(body, provider="unknown-carrier")
        raw_b3, hdr3 = signed(bad_provider, webhook_secret, "nonce-3")
        st, w3, _ = wh.req(
            "POST", "/api/tracking/webhook", raw_body=raw_b3, headers=hdr3
        )
        assert st == 403, (st, w3)
        st, trk2, _ = anon.req("GET", "/api/track?token=" + tt["token"])
        assert st == 200, st
        evs = [t for t in trk2["tracking_events"] if t["provider"] == "jne-api"]
        assert (
            evs
            and evs[0]["verified"] == 0
            and evs[0]["source_authenticated"] == 1
            and evs[0]["location"] == "Jakarta"
        ), evs
        assert evs[0]["trust_level"] == "source_authenticated", evs
        assert "payload_json" not in evs[0] and "should-not-leak" not in str(trk2)

        # Evidence pack zip + permits + readyz detail
        st, det, _ = c.req("GET", f"/api/shipments/{ship['id']}")
        st, pack, hdr = c.req("GET", f"/api/shipments/{ship['id']}/evidence-pack")
        assert st == 200 and "zip" in (hdr.get("Content-Type") or ""), (st, hdr)
        st, perm, _ = c.req(
            "POST",
            "/api/permits",
            {
                "permit_code": "BPOM-NA",
                "holder": "PT Uji",
                "issuer": "BPOM",
                "valid_until": "2027-12-31",
                "evidence": "Sertifikat nomor 123",
            },
        )
        assert st == 201 and perm["status"] == "valid", (st, perm)
        st, ready, _ = anon.req("GET", "/readyz")
        assert st in (200, 503) and "checks" in ready, ready
        print("DEMO TESTS OK")
    finally:
        stop(proc)
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
