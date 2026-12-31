"""Contract test: OpenAPI vs perilaku API nyata (BB-034)."""

import json
import os
import re
import shutil
import sys
import tempfile

BASE = os.path.dirname(os.path.abspath(__file__))
if BASE not in sys.path:
    sys.path.insert(0, BASE)
from test_security import Client, free_port, start_server, stop  # noqa: E402
from test_features import dev_env, create  # noqa: E402


def main():
    spec = open(
        os.path.join(BASE, "..", "docs", "plan", "openapi.yaml"), encoding="utf-8"
    ).read()
    paths = set(re.findall(r"^  (/[^:]+):", spec, re.M))
    must = {
        "/healthz",
        "/readyz",
        "/api/auth/login",
        "/api/auth/me",
        "/api/meta",
        "/api/shipments",
        "/api/shipments/{id}/classifications",
        "/api/regulatory-updates",
        "/api/rules/coverage",
        "/api/shipments/{id}/remediation",
        "/api/partners",
        "/api/shipments/{id}/comments",
        "/api/analytics",
        "/api/metrics",
        "/api/exchange-rates",
        "/api/aliases",
        "/api/shipments/{id}/tracking-events",
    }
    missing_spec = must - paths
    assert not missing_spec, f"OpenAPI tidak mendokumentasikan: {missing_spec}"

    tmp = tempfile.mkdtemp(prefix="boxbridge_contract_")
    port = free_port()
    proc = start_server(dev_env(tmp, port), port)
    try:
        c = Client(port)
        st, h, _ = c.req("GET", "/healthz")
        assert st == 200 and set(h.keys()) >= {"status"}, h
        st, r, _ = c.req("GET", "/readyz")
        assert st == 200 and r["status"] == "ready", r
        st, meta, _ = c.req("GET", "/api/meta")
        assert st == 200 and set(meta) >= {"stages", "rules", "stats"}, meta
        st, created, _ = c.req(
            "POST",
            "/api/shipments",
            {
                "buyer": "PT C",
                "product": "P",
                "hs_code": "3304.99.00",
                "qty": 1,
                "unit_value": 1,
                "incoterm": "FOB",
            },
        )
        assert (
            st == 201
            and "token" in created
            and "share_token" in created
            and "review_token" in created
        ), created
        st, lst, _ = c.req("GET", "/api/shipments?limit=1&offset=0")
        assert st == 200 and set(lst) >= {"shipments", "total", "limit", "offset"}, lst
        for item in lst["shipments"]:
            assert not ({"token", "share_token", "review_token"} & set(item)), (
                "capability secret bocor di list"
            )
        st, err, _ = c.req(
            "POST", "/api/shipments", {"buyer": "X", "product": "Y", "hs_code": "bad"}
        )
        assert st == 400 and set(err) == {"error"}, (st, err)
        st, anal, _ = c.req("GET", "/api/analytics")
        assert st == 200 and {"metrics", "definitions", "generated_at"} <= set(anal), (
            anal
        )
        st, cov, _ = c.req("GET", "/api/rules/coverage")
        assert st == 200 and "gaps" in cov, cov
        st, notifs, _ = c.req("GET", "/api/notifications")
        assert st == 200 and "notifications" in notifs, notifs
        print("CONTRACT TESTS OK")
    finally:
        stop(proc)
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
