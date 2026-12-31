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
        print("WEBSITE TESTS OK")
    finally:
        stop(proc)
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
