"""Website completeness suite: public assets, profile, roles, search, partners. Jalankan: python -X utf8 app/test_website.py"""

import os
import shutil
import sys
import tempfile
import urllib.parse

BASE = os.path.dirname(os.path.abspath(__file__))
if BASE not in sys.path:
    sys.path.insert(0, BASE)
from test_security import Client, free_port, start_server, stop  # noqa: E402
from test_features import create, dev_env  # noqa: E402


def main():
    tmp = tempfile.mkdtemp(prefix="boxbridge_website_")
    port = free_port()
    proc = start_server(dev_env(tmp, port), port)
    try:
        c = Client(port)
        st, html, _ = c.req("GET", "/")
        assert st == 200
        for needle in (
            'id="account"',
            "site-footer",
            "/pages.js",
            "#/partners",
            "#/notifications",
        ):
            assert needle in html, needle
        st, js, _ = c.req("GET", "/pages.js")
        assert st == 200 and "BXPages" in js and "handlePublic" in js
        st, css, _ = c.req("GET", "/style.css")
        assert st == 200 and ".site-footer" in css
        st, fav, hdr = c.req("GET", "/favicon.svg")
        assert (
            st == 200
            and "svg" in fav
            and "image/svg+xml" in (hdr.get("Content-Type") or "")
        )
        st, favico, hdr = c.req("GET", "/favicon.ico")
        assert st == 200 and "image/svg+xml" in (hdr.get("Content-Type") or "")
        st, robots, hdr = c.req("GET", "/robots.txt")
        assert (
            st == 200
            and "Disallow: /api/" in robots
            and "text/plain" in (hdr.get("Content-Type") or "")
        )
        st, leaf, _ = c.req("GET", "/vendor/leaflet.js")
        assert st == 200 and "Leaflet" in leaf
        st, leafcss, _ = c.req("GET", "/vendor/leaflet.css")
        assert st == 200 and ".leaflet-container" in leafcss
        st, missed, _ = c.req("GET", "/missing-asset.js")
        assert st == 404, st
        st, idx, hdr = c.req("GET", "/")
        csp = hdr.get("Content-Security-Policy") or ""
        assert "tile.openstreetmap.org" in csp and "frame-ancestors 'none'" in csp, csp
        assert "Permissions-Policy" in hdr, dict(hdr)

        # Profile defaults + update + validation + audit
        st, prof, _ = c.req("GET", "/api/profile")
        assert (
            st == 200 and prof["actor"] == "dev" and prof["profile"]["language"] == "id"
        ), prof
        assert "admin" in prof["permissions"]
        st, upd, _ = c.req(
            "PUT",
            "/api/profile",
            {
                "display_name": "Andre Test",
                "email": "andre@example.com",
                "company": "PT Boxbridge",
                "job_title": "Import Manager",
                "timezone": "Asia/Jakarta",
                "language": "en",
            },
        )
        assert (
            st == 200
            and upd["saved"] is True
            and upd["profile"]["display_name"] == "Andre Test"
        ), (st, upd)
        st, prof2, _ = c.req("GET", "/api/profile")
        assert (
            prof2["profile"]["email"] == "andre@example.com"
            and prof2["profile"]["language"] == "en"
        )
        st, _, _ = c.req(
            "PUT", "/api/profile", {"display_name": "X", "email": "not-an-email"}
        )
        assert st == 400, st

        # Roles matrix
        st, roles, _ = c.req("GET", "/api/roles")
        assert (
            st == 200
            and len(roles["roles"]) == 5
            and roles["current_role"] == "system_admin"
        ), roles

        # Search across shipments + partners, wildcard escaped
        ship = create(c, buyer="PT Website", product="Serum Website")
        st, partner, _ = c.req(
            "POST", "/api/partners", {"kind": "supplier", "name": "PT Website Supplier"}
        )
        assert st == 201, (st, partner)
        pid = partner["id"]
        st, ver, _ = c.req(
            "POST", f"/api/partners/{pid}/verify", {"source": "NIB verification 2026"}
        )
        assert st == 200 and ver["verified_status"] == "verified", (st, ver)
        st, res, _ = c.req("GET", "/api/search?q=" + urllib.parse.quote("Website"))
        assert st == 200
        assert any(s["id"] == ship["id"] for s in res["shipments"]), res
        assert any(p["id"] == pid for p in res["partners"]), res
        st, res_rule, _ = c.req("GET", "/api/search?q=" + urllib.parse.quote("3304"))
        assert st == 200 and any(
            r["hs_code"] == "3304.99.00" for r in res_rule["rules"]
        ), res_rule
        st, res_wild, _ = c.req("GET", "/api/search?q=%25")
        assert st == 200 and not res_wild["shipments"] and not res_wild["partners"], (
            res_wild
        )
        st, res_empty, _ = c.req("GET", "/api/search?q=")
        assert st == 200 and not res_empty["shipments"] and res_empty["query"] == ""

        # Notifications list remains available for the page
        st, notes, _ = c.req("GET", "/api/notifications")
        assert st == 200 and isinstance(notes["notifications"], list)

        # Auth config fields + public package tracking endpoint (no cookie/login needed)
        st, me, _ = c.req("GET", "/api/auth/me")
        assert st == 200 and {"env", "demo_enabled"} <= set(me), me
        st, trk_err, _ = c.req("GET", "/api/track")
        assert st == 400, (st, trk_err)
        st, trk_404, _ = c.req("GET", "/api/track?token=trk-not-found")
        assert st == 404, (st, trk_404)
        st, trk_ref_denied, _ = c.req("GET", "/api/track?ref=BX-NOT-FOUND")
        assert st == 400, (st, trk_ref_denied)
        track_ship = create(
            c,
            buyer="PT Track",
            product="Produk Lacak",
            origin="Shenzhen, CN",
            destination="Tanjung Perak, Surabaya, ID",
            incoterm="CIF",
        )
        st, det_track, _ = c.req("GET", f"/api/shipments/{track_ship['id']}")
        keys_track = {d["doc_key"] for d in det_track["docs"]}
        assert "insurance" in keys_track, keys_track
        st, evt, _ = c.req(
            "POST",
            f"/api/shipments/{track_ship['id']}/tracking-events",
            {
                "provider": "demo-carrier",
                "external_id": "TRK-1",
                "event_type": "arrived",
                "status": "At Surabaya port",
                "occurred_at": "2026-12-30T10:00:00Z",
                "payload": {"location": "Surabaya"},
            },
        )
        assert st == 201, (st, evt)
        st, tkt, _ = c.req(
            "POST", f"/api/shipments/{track_ship['id']}/tracking-token", {}
        )
        assert st == 201 and tkt["token"].startswith("trk_"), (st, tkt)
        st, trk, _ = c.req(
            "GET", "/api/track?token=" + urllib.parse.quote(tkt["token"])
        )
        assert st == 200 and trk["ref"] == track_ship["ref"], (st, trk)
        assert abs(trk["origin_coords"]["lat"] - 22.54) < 0.01, trk
        assert "Tanjung Perak" in trk["destination_coords"]["label"], trk
        assert trk["progress"] == 0.05 and trk["stage_name"] == "Pre-Check", trk
        assert (
            len(trk["tracking_events"]) == 1
            and trk["tracking_events"][0]["provider"] == "demo-carrier"
            and trk["tracking_events"][0]["location"] == "Surabaya"
            and "payload_json" not in trk["tracking_events"][0]
        ), trk
        assert "buyer" not in trk and "token" not in trk, trk

        # Expanded rules catalog + battery conditional requirement
        st, meta, _ = c.req("GET", "/api/meta")
        assert st == 200 and len(meta["rules"]) == 24, len(meta["rules"])
        assert len(meta.get("conditional_rules") or []) == 4, meta.get(
            "conditional_rules"
        )
        rule_phone = [r for r in meta["rules"] if r["hs_code"] == "8517.12.00"][0]
        assert "SDPPI" in rule_phone["permits"] and rule_phone["docs"], rule_phone
        bat = create(
            c,
            buyer="PT Baterai",
            product="Lithium Battery Pack",
            hs_code="8507.60.90",
            incoterm="FOB",
        )
        st, det_bat, _ = c.req("GET", f"/api/shipments/{bat['id']}")
        assert "un383" in {d["doc_key"] for d in det_bat["docs"]}, det_bat["docs"]
        print("WEBSITE TESTS OK")
    finally:
        stop(proc)
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
