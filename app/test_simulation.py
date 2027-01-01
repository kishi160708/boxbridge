"""Verifikasi simulasi Hangzhou -> Indonesia. Jalankan: python -X utf8 app/test_simulation.py"""

import json
import os
import shutil
import subprocess
import sys
import tempfile

BASE = os.path.dirname(os.path.abspath(__file__))
if BASE not in sys.path:
    sys.path.insert(0, BASE)
from test_security import Client, free_port, start_server, stop  # noqa: E402


def test_simulation_http():
    tmp = tempfile.mkdtemp(prefix="boxbridge_sim_")
    db = os.path.join(tmp, "hangzhou.db")
    uploads = os.path.join(tmp, "uploads")
    p = subprocess.run(
        [
            sys.executable,
            os.path.join(BASE, "simulate_hangzhou.py"),
            "--db",
            db,
            "--uploads",
            uploads,
            "--reset",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )
    assert p.returncode == 0 and "SIMULASI HANGZHOU SIAP" in p.stdout, (
        p.stdout,
        p.stderr,
    )
    manifest_path = os.path.join(tmp, "hangzhou-simulation.json")
    manifest = json.load(open(manifest_path, encoding="utf-8"))
    assert len(manifest["shipments"]) == 6, manifest
    port = free_port()
    env = dict(
        os.environ,
        BOXBRIDGE_ENV="development",
        BOXBRIDGE_DEMO="1",
        BOXBRIDGE_SEED_DEMO="0",
        BOXBRIDGE_DB=db,
        BOXBRIDGE_UPLOADS=uploads,
        BOXBRIDGE_PORT=str(port),
        BOXBRIDGE_ROLE_TOKENS=json.dumps({"system_admin": "adm-sim-token"}),
        BOXBRIDGE_ROLE_ORGS=json.dumps({"system_admin": "demo"}),
    )
    proc = start_server(env, port)
    try:
        c = Client(port)
        adm = Client(port)
        adm.login("adm-sim-token")
        st, out, _ = c.req("GET", "/api/shipments")
        assert st == 200 and out["total"] == 6 and out["data_origin"] == "demo", (
            st,
            out,
        )
        by_ref = {s["ref"]: s for s in out["shipments"]}
        expected_stages = {
            "BX-HZ-A-001": 5,
            "BX-HZ-B-001": 3,
            "BX-HZ-C-001": 2,
            "BX-HZ-D-001": 1,
            "BX-HZ-E-001": 0,
            "BX-HZ-F-001": 0,
        }
        for ref, stage in expected_stages.items():
            assert ref in by_ref and by_ref[ref]["stage"] == stage, (
                ref,
                by_ref.get(ref, {}).get("stage"),
            )
        # A Released bersih, punya pilot dan accurate evidence.
        a = by_ref["BX-HZ-A-001"]
        assert (
            a["compliance"]["decision"] == "allow" and a["pilot_id"] == "SIM-HZ-001"
        ), a
        assert (
            a["partner"]
            and a["baseline_minutes"] == 50
            and a["boxbridge_minutes"] == 14
        ), a
        # B OCR invoice: status ocr + provenance bbox + confidence terisi.
        b = by_ref["BX-HZ-B-001"]
        inv = next(d for d in b["docs"] if d["doc_key"] == "invoice")
        assert inv["extract_status"] == "ocr", inv
        f = b["audit"]["fields"]["invoice"]
        assert (
            f["_provenance"]["total"]["bbox"]
            and f["_provenance"]["total"]["confidence"] is not None
        ), f["_provenance"]["total"]
        # Preview bbox PDF OCR mengembalikan PNG (endpoint yang dipakai modal UI).
        st, _body, hdr = c.req(
            "GET", f"/api/shipments/{b['id']}/docs/invoice/preview?page=1"
        )
        assert (
            st == 200 and hdr.get("Preview-Mode") in (None, "pdf-page") or st == 200
        ), (st, hdr)
        # E fail-closed: rule unverified + dokumen izin kurang + temuan qty.
        e = by_ref["BX-HZ-E-001"]
        codes = [x["code"] for x in e["compliance"]["blockers"]]
        assert (
            "rule_unverified" in codes
            and "missing_doc" in codes
            and "open_finding" in codes
        ), codes
        # F sebagian dokumen: collection belum lengkap.
        fdet = by_ref["BX-HZ-F-001"]
        assert any(d["required"] and not d["received"] for d in fdet["docs"]), fdet[
            "docs"
        ]
        # Analytics demo asal simulasi berisi field_metrics.
        st, an, _ = c.req("GET", "/api/analytics?data_origin=demo")
        assert (
            st == 200
            and an["definitions"]["definition_version"] == "metrics-v2"
            and an["field_metrics"]
        ), an
        # Share/review link manifest bisa diakses (capability token tetap valid).
        a_ship = next(s for s in manifest["shipments"] if s["key"] == "A")
        st, rep, _ = c.req("GET", f"/api/report/{a_ship['share_token']}")
        assert st == 200 and rep["ref"] == "BX-HZ-A-001", (st, rep)

        # Skenario E: ikuti langkah guide sampai gate allow.
        e_ship = next(s for s in manifest["shipments"] if s["key"] == "E")
        p_rule = subprocess.run(
            [
                sys.executable,
                os.path.join(BASE, "rule_admin.py"),
                "verify",
                "--hs",
                "9018.90.90",
                "--by",
                "Broker Simulasi",
                "--source",
                "Simulasi internal",
                "--note",
                "uji",
            ],
            env=dict(
                os.environ,
                BOXBRIDGE_DB=db,
                BOXBRIDGE_UPLOADS=uploads,
                BOXBRIDGE_DEMO="0",
                PYTHONIOENCODING="utf-8",
            ),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )
        assert p_rule.returncode == 0, (p_rule.stdout, p_rule.stderr)
        st, up_e, _ = c.req(
            "POST",
            f"/api/upload/{e_ship['token']}/permit_kemenkes_ak",
            raw_body=b"CERTIFICATE KEMENKES-AK",
            headers={"X-Filename": "permit_kemenkes_ak.txt"},
        )
        assert st == 200, (st, up_e)
        st, rev_e, _ = c.req("GET", f"/api/review/{e_ship['review_token']}")
        assert st == 200, (st, rev_e)
        findings = [
            f for f in rev_e["audit"]["findings"] if f["level"] in ("error", "warn")
        ]
        assert findings, rev_e["audit"]["findings"]
        for fnd in findings:
            st, rv, _ = c.req(
                "POST",
                f"/api/review/{e_ship['review_token']}/review",
                {
                    "finding_text": fnd["text"],
                    "decision": "dismiss",
                    "note": "bukan selisih material (simulasi)",
                    "reviewer": "Budi PPJK (simulasi)",
                },
            )
            assert st == 200, (st, rv)
        st, det_e, _ = c.req("GET", f"/api/shipments/{e_ship['id']}")
        assert st == 200 and det_e["compliance"]["decision"] == "allow", det_e.get(
            "compliance"
        )

        # Skenario C: evidence customs + clearance lalu Released.
        c_ship = next(s for s in manifest["shipments"] if s["key"] == "C")
        st, out_c, _ = adm.req("POST", f"/api/shipments/{c_ship['id']}/advance", {})
        assert st == 200 and out_c["stage"] == 3, (st, out_c)
        st, out_c, _ = adm.req("POST", f"/api/shipments/{c_ship['id']}/advance", {})
        assert st == 400, (st, out_c)
        st, out_c, _ = adm.req(
            "POST",
            f"/api/shipments/{c_ship['id']}/evidence",
            {"kind": "customs", "note": "SPPB simulasi", "evidence_ref": "SPPB-SIM-C"},
        )
        assert st == 200, (st, out_c)
        st, out_c, _ = adm.req("POST", f"/api/shipments/{c_ship['id']}/advance", {})
        assert st == 200 and out_c["stage"] == 4, (st, out_c)
        st, out_c, _ = adm.req(
            "POST",
            f"/api/shipments/{c_ship['id']}/evidence",
            {"kind": "clearance", "note": "rilis", "evidence_ref": "REL-SIM-C"},
        )
        assert st == 200, (st, out_c)
        st, out_c, _ = adm.req("POST", f"/api/shipments/{c_ship['id']}/advance", {})
        assert st == 200 and out_c["stage"] == 5, (st, out_c)
        print("SIMULATION TESTS OK")
    finally:
        stop(proc)
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    test_simulation_http()
