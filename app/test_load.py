"""Load test ringan + rate limit controlled error (BB-043). Jalankan: python -X utf8 app/test_load.py"""

import os
import shutil
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

BASE = os.path.dirname(os.path.abspath(__file__))
if BASE not in sys.path:
    sys.path.insert(0, BASE)
from test_security import Client, free_port, start_server, stop  # noqa: E402


def main():
    tmp = tempfile.mkdtemp(prefix="boxbridge_load_")
    port = free_port()
    env = dict(
        os.environ,
        BOXBRIDGE_ENV="development",
        BOXBRIDGE_DEMO="0",
        BOXBRIDGE_SEED_DEMO="0",
        BOXBRIDGE_DB=os.path.join(tmp, "load.db"),
        BOXBRIDGE_UPLOADS=os.path.join(tmp, "uploads"),
        BOXBRIDGE_RATE_LIMIT="5",
        BOXBRIDGE_PORT=str(port),
    )
    proc = start_server(env, port)
    try:
        c = Client(port)
        # Isi awal
        for i in range(10):
            st, out, _ = c.req(
                "POST",
                "/api/shipments",
                {
                    "buyer": "PT Load",
                    "product": f"Produk {i}",
                    "hs_code": "3304.99.00",
                    "qty": 10,
                    "unit_value": 5,
                    "incoterm": "FOB",
                },
            )
            assert st == 201, (st, out)
        t0 = time.time()
        errors = []

        def hit(i):
            cl = Client(port)
            st, out, _ = cl.req(
                "GET", "/api/meta" if i % 3 == 0 else "/api/shipments?limit=20"
            )
            if st != 200:
                errors.append((st, out))
            return st

        with ThreadPoolExecutor(max_workers=8) as ex:
            results = list(ex.map(hit, range(80)))
        elapsed = time.time() - t0
        assert not errors, errors[:3]
        assert elapsed < 30, elapsed
        # Rate limit via X-Forwarded-For (trusted proxy local) → 429 terkendali.
        st, out, _ = c.req(
            "GET", "/healthz", headers={"X-Forwarded-For": "203.0.113.9"}
        )
        assert st == 200, (st, out)
        statuses = []
        for _ in range(8):
            st, out, hdr = c.req(
                "GET", "/api/meta", headers={"X-Forwarded-For": "203.0.113.9"}
            )
            statuses.append(st)
        assert 429 in statuses and statuses.count(429) >= 2, statuses
        # Server tetap responsif setelah limit.
        st, out, _ = c.req("GET", "/healthz")
        assert st == 200, (st, out)
        st, met, _ = c.req("GET", "/api/metrics")
        assert st == 200, met
        print(
            f"LOAD TESTS OK requests=80 elapsed={elapsed:.2f}s rate_statuses={statuses}"
        )
    finally:
        stop(proc)
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
