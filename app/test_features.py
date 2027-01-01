"""Feature/regression suite P1-P2 (BB-018..BB-053). Jalankan: python -X utf8 app/test_features.py"""

import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.parse

BASE = os.path.dirname(os.path.abspath(__file__))
if BASE not in sys.path:
    sys.path.insert(0, BASE)
from test_security import Client, free_port, start_server, stop  # noqa: E402


def dev_env(tmp, port, **extra):
    env = dict(
        os.environ,
        BOXBRIDGE_ENV="development",
        BOXBRIDGE_DEMO="0",
        BOXBRIDGE_SEED_DEMO="0",
        BOXBRIDGE_DB=os.path.join(tmp, "f.db"),
        BOXBRIDGE_UPLOADS=os.path.join(tmp, "uploads"),
        BOXBRIDGE_PORT=str(port),
    )
    env.update(extra)
    return env


def create(c, **kw):
    payload = {
        "buyer": "PT Uji",
        "product": "Serum Uji",
        "hs_code": "3304.99.00",
        "qty": 10,
        "unit_value": 5,
        "incoterm": "FOB",
    }
    payload.update(kw)
    st, out, _ = c.req("POST", "/api/shipments", payload)
    assert st == 201, (st, out)
    return out


def upload(c, token, doc_key, text, filename="doc.txt"):
    return c.req(
        "POST",
        f"/api/upload/{token}/{doc_key}",
        raw_body=text.encode(),
        headers={"X-Filename": urllib.parse.quote(filename)},
    )


def main():
    tmp = tempfile.mkdtemp(prefix="boxbridge_feat_")
    port = free_port()
    env = dev_env(tmp, port)
    proc = start_server(env, port)
    try:
        c = Client(port)
        db_path = env["BOXBRIDGE_DB"]

        # BB-018 conditional requirement engine + PATCH re-evaluation + unknown.
        d = create(c, product="Meja Kayu Jati", incoterm="DDP")
        keys = {x["doc_key"]: x for x in d["docs"]}
        assert "fumigation" in keys and "import_declaration" in keys, keys
        assert (
            keys["fumigation"]["reason"]
            and keys["fumigation"]["source"] == "BOXBRIDGE-CONDITIONAL-RULES"
        )
        assert all(
            r.get("source") and r.get("effective_date") for r in d["requirements"]
        )
        st, out, _ = c.req(
            "PATCH",
            f"/api/shipments/{d['id']}",
            {"product": "Serum Uji", "incoterm": "FOB"},
            headers={"If-Match": str(d["version"])},
        )
        assert st == 200, (st, out)
        rk = {x["doc_key"]: x for x in out["requirements"]}
        assert rk["fumigation"]["status"] == "not_applicable", rk
        assert out["version"] == d["version"] + 1, (out["version"], d["version"])
        st, out2, _ = c.req(
            "PATCH",
            f"/api/shipments/{d['id']}",
            {"qty": 11},
            headers={"If-Match": str(d["version"])},
        )
        assert st == 409, (st, out2)
        st, bad, _ = c.req("PATCH", f"/api/shipments/{d['id']}", {"qty": 0})
        assert st == 400, (st, bad)
        st, unk, _ = c.req(
            "POST",
            "/api/shipments",
            {
                "buyer": "PT X",
                "product": "Y",
                "hs_code": "9999.99.99",
                "qty": 1,
                "unit_value": 1,
                "incoterm": "FOB",
            },
        )
        assert st == 201 and all(
            x["requirement_status"] == "unknown" for x in unk["docs"]
        ), unk["docs"]

        # BB-019 rule registry as-of + coverage
        st, asof, _ = c.req("GET", "/api/rules/3304.99.00/as-of?date=2026-02-01")
        assert (
            st == 200
            and asof["rule"]["description"] == "Other beauty / skincare preparations"
        ), asof
        st, cov, _ = c.req("GET", "/api/rules/coverage")
        assert st == 200 and any(g["hs_code"] == "9999.99.99" for g in cov["gaps"]), cov

        # BB-021 regulatory update queue: dual approval oleh 2 platform_admin berbeda.
        import hashlib as _hl

        con = sqlite3.connect(db_path)
        for i, tok in ((1, "tok-pa1"), (2, "tok-pa2")):
            con.execute(
                "INSERT INTO app_users(org_id, name, email, role, token_hash, active, created_at, updated_at) VALUES ('default',?,?,?,?,1,?,?)",
                (
                    f"PA{i}",
                    f"pa{i}@example.test",
                    "platform_admin",
                    _hl.sha256(tok.encode()).hexdigest(),
                    "2027-01-01T00:00:00Z",
                    "2027-01-01T00:00:00Z",
                ),
            )
        con.execute(
            "UPDATE hs_rules SET verification_status='broker-verified', verified_by='Broker Uji', verified_at='2026-12-31T00:00:00Z' WHERE hs_code='3304.99.00'"
        )
        con.commit()
        con.close()
        proposed = {
            "description": "Other beauty changed",
            "category": "Kosmetik",
            "permits": ["BPOM-NA", "HALAL"],
            "notes": "Revisi baru",
            "source": "Regulasi 2027",
        }
        st, upd, _ = c.req(
            "POST",
            "/api/regulatory-updates",
            {"hs_code": "3304.99.00", "proposed": proposed, "source": "Regulasi 2027"},
        )
        assert st == 201 and upd["status"] == "pending" and "notes" in upd["diff"], upd
        con = sqlite3.connect(db_path)
        desc_before = con.execute(
            "SELECT description FROM hs_rules WHERE hs_code='3304.99.00'"
        ).fetchone()[0]
        con.close()
        assert desc_before == "Other beauty / skincare preparations"
        pa1 = Client(port)
        pa1.login("tok-pa1")
        pa2 = Client(port)
        pa2.login("tok-pa2")
        st, appr, _ = c.req(
            "POST",
            f"/api/regulatory-updates/{upd['id']}/approve",
            {"note": "ok tenant"},
        )
        assert st == 403, (st, appr)
        st, a1, _ = pa1.req(
            "POST", f"/api/regulatory-updates/{upd['id']}/approve", {"note": "ok 1"}
        )
        assert st == 200 and a1["status"] == "pending_second_approval", (st, a1)
        st, same, _ = pa1.req(
            "POST", f"/api/regulatory-updates/{upd['id']}/approve", {"note": "ok lagi"}
        )
        assert st == 403, (st, same)
        st, a2, _ = pa2.req(
            "POST", f"/api/regulatory-updates/{upd['id']}/approve", {"note": "ok 2"}
        )
        assert st == 200 and a2["status"] == "approved", (st, a2)
        con = sqlite3.connect(db_path)
        row = con.execute(
            "SELECT description, verification_status, verified_by, version FROM hs_rules WHERE hs_code='3304.99.00'"
        ).fetchone()
        con.close()
        assert (
            row[0] == "Other beauty changed"
            and row[1] == "unverified"
            and row[2] == ""
            and row[3] >= 2
        ), row
        st, asof_old, _ = c.req("GET", "/api/rules/3304.99.00/as-of?date=2026-02-01")
        assert (
            asof_old["rule"]["description"] == "Other beauty / skincare preparations"
        ), asof_old
        st, updates, _ = c.req("GET", "/api/regulatory-updates")
        assert (
            st == 200
            and updates["updates"][0]["status"] == "approved"
            and updates["updates"][0]["affected_shipments"] >= 1
        ), updates

        # BB-020 HS classification workflow (kandidat tidak otomatis final)
        d2 = create(c)
        st, cls, _ = c.req(
            "POST",
            f"/api/shipments/{d2['id']}/classifications",
            {
                "hs_code": "3304.10.00",
                "confidence": 0.7,
                "attributes": {"bentuk": "lipstick"},
                "evidence": "spec produk",
            },
        )
        assert st == 201 and cls["status"] == "manual_review", cls
        st, det2, _ = c.req("GET", f"/api/shipments/{d2['id']}")
        assert any(
            b["code"] == "classification_review" for b in det2["compliance"]["blockers"]
        ), det2["compliance"]
        st, conf, _ = c.req(
            "POST", f"/api/classifications/{cls['id']}/confirm", {"note": "cocok"}
        )
        assert st == 200 and conf["status"] == "confirmed", conf
        st, det2b, _ = c.req("GET", f"/api/shipments/{d2['id']}")
        assert (
            det2b["hs_code"] == "3304.10.00" and len(det2b["classifications"]) == 1
        ), det2b

        # BB-022/024 override field + provenance + line item
        d3 = create(c)
        inv = "COMMERCIAL INVOICE\nInvoice No: INV-F-1\nConsignee: PT Uji\nHS Code: 3304.99.00\nTotal Quantity: 10 PCS\nItem A 10 pcs USD 5 50\nTotal: USD 50.00\n"
        st, up, _ = upload(c, d3["token"], "invoice", inv, "invoice.txt")
        assert st == 200, (st, up)
        f = up["audit"]["fields"]["invoice"]
        assert f.get("line_items") and f["line_items"][0]["qty"] == 10, f
        assert f["_provenance"]["total"]["page"] == 1, f
        st, ov, _ = c.req(
            "POST",
            f"/api/shipments/{d3['id']}/docs/invoice/fields",
            {"field": "total", "value": 55, "reason": "koreksi manual"},
        )
        assert st == 200 and len(ov["overrides"]) == 1, ov
        st, det3, _ = c.req("GET", f"/api/shipments/{d3['id']}")
        ovi = det3["audit"]["fields"]["invoice"]["_overrides"]["total"]
        assert ovi["original"] == 50.0 and ovi["value"] == 55, ovi
        # Preview bbox: teks ditolak 415; PDF valid dirender jadi PNG.
        st, prev_txt, _ = c.req(
            "GET", f"/api/shipments/{d3['id']}/docs/invoice/preview"
        )
        assert st == 415, (st, prev_txt)
        import pymupdf as _pymupdf

        _pdf = _pymupdf.open()
        _pg = _pdf.new_page()
        _pg.insert_text((72, 72), "PREVIEW PDF")
        _pdf_bytes = _pdf.tobytes()
        _pdf.close()
        st, up_pdf, _ = c.req(
            "POST",
            f"/api/upload/{d3['token']}/coo",
            raw_body=_pdf_bytes,
            headers={"X-Filename": "coo.pdf"},
        )
        assert st == 200, (st, up_pdf)
        st, prev, hdr = c.req(
            "GET", f"/api/shipments/{d3['id']}/docs/coo/preview?page=1"
        )
        assert st == 200 and hdr.get("X-Preview-Mode") == "pdf-page", (st, hdr)
        st, prev_bad, _ = c.req(
            "GET", f"/api/shipments/{d3['id']}/docs/coo/preview?page=99"
        )
        assert st == 400, (st, prev_bad)
        # Field metrics proxy: override total invoice tercatat.
        st, an, _ = c.req("GET", "/api/analytics")
        fm = {(m["doc_key"], m["field"]): m for m in an.get("field_metrics", [])}
        assert ("invoice", "total") in fm, fm
        mt = fm[("invoice", "total")]
        assert (
            mt["extracted"] >= 1 and mt["overrides"] >= 1 and mt["accuracy_proxy"] < 1.0
        ), mt

        # BB-025/026 exchange rate + locale warning
        st, rate, _ = c.req(
            "POST",
            "/api/exchange-rates",
            {
                "base": "CNY",
                "quote": "USD",
                "rate": "0.14",
                "source": "BI",
                "effective_at": "2026-12-31T00:00:00Z",
            },
        )
        assert st == 201, rate
        d4 = create(c, qty=10, unit_value=5, currency="USD")
        st, up4, _ = upload(
            c,
            d4["token"],
            "invoice",
            "COMMERCIAL INVOICE\nConsignee: PT Uji\nHS Code: 3304.99.00\nTotal Quantity: 10 PCS\nTotal: CNY 400.00\n",
            "invoice.txt",
        )
        assert st == 200 and any(
            "BI" in x["text"] and "0.14" in x["text"] for x in up4["audit"]["findings"]
        ), up4["audit"]["findings"]
        st, up_loc, _ = upload(
            c,
            d4["token"],
            "invoice",
            "COMMERCIAL INVOICE\nConsignee: PT Uji\nHS Code: 3304.99.00\nTotal Quantity: 10 PCS\nTotal: USD 1.234,56\n",
            "invoice.txt",
        )
        assert any(
            "ambigu" in x["text"].lower() or "berbeda" in x["text"].lower()
            for x in up_loc["audit"]["findings"]
        ), up_loc["audit"]["findings"]

        # BB-029 alias + fuzzy candidate
        st, al, _ = c.req(
            "POST",
            "/api/aliases",
            {
                "entity_type": "company",
                "alias": "PT Uji Tbk",
                "canonical": "PT Uji",
                "source": "akta",
            },
        )
        assert st == 201, al
        d5 = create(c, buyer="PT Uji")
        st, up5, _ = upload(
            c,
            d5["token"],
            "invoice",
            "COMMERCIAL INVOICE\nConsignee: PT Uji Tbk\nHS Code: 3304.99.00\nTotal Quantity: 10 PCS\nTotal: USD 50.00\n",
            "invoice.txt",
        )
        assert not any("Consignee" in x["text"] for x in up5["audit"]["findings"]), up5[
            "audit"
        ]["findings"]
        st, up5b, _ = upload(
            c,
            d5["token"],
            "invoice",
            "COMMERCIAL INVOICE\nConsignee: PT Uji Jaya\nHS Code: 3304.99.00\nTotal Quantity: 10 PCS\nTotal: USD 50.00\n",
            "invoice.txt",
        )
        assert any("Fuzzy candidate" in x["text"] for x in up5b["audit"]["findings"]), (
            up5b["audit"]["findings"]
        )

        # BB-048 remediation + SLA + auto reopen saat data berubah
        d6 = create(c)
        finding = next(
            i["text"]
            for i in d6["issues"]
            if i["text"].startswith("Dokumen wajib belum")
        )
        st, task, _ = c.req(
            "POST",
            f"/api/shipments/{d6['id']}/remediation",
            {
                "finding_text": finding,
                "assignee": "ops@uji",
                "due_at": "2000-01-01T00:00:00Z",
            },
        )
        assert st == 201, task
        st, err, _ = c.req(
            "POST", f"/api/remediation/{task['id']}/resolve", {"reason": "selesai"}
        )
        assert st == 400, (st, err)
        st, res, _ = c.req(
            "POST",
            f"/api/remediation/{task['id']}/resolve",
            {"reason": "dokumen menyusul", "evidence": "tiket-1"},
        )
        assert st == 200 and res["status"] == "resolved", res
        st, ovr, _ = c.req("GET", "/api/remediation/overdue")
        assert st == 200 and any(t["id"] == task["id"] for t in ovr["overdue"]), ovr
        st, changed, _ = c.req(
            "PATCH", f"/api/shipments/{d6['id']}", {"incoterm": "CIF"}
        )
        assert st == 200, changed
        st, tasks, _ = c.req("GET", f"/api/shipments/{d6['id']}/remediation")
        assert any(
            t["id"] == task["id"] and t["status"] == "reopened" for t in tasks["tasks"]
        ), tasks

        # BB-049 deadline + notifikasi dedup + status
        st, cfg, _ = c.req("POST", "/api/deadlines/config", {"stage": 0, "hours": 1})
        assert st == 200, cfg
        d7 = create(c)
        st, dl, _ = c.req("GET", f"/api/shipments/{d7['id']}/deadlines")
        assert st == 200 and len(dl["deadlines"]) == 1, dl
        st, notifs1, _ = c.req("GET", "/api/notifications")
        n1 = len([n for n in notifs1["notifications"] if n["shipment_id"] == d7["id"]])
        st, dl2, _ = c.req("GET", f"/api/shipments/{d7['id']}/deadlines")
        st, notifs2, _ = c.req("GET", "/api/notifications")
        n2 = len([n for n in notifs2["notifications"] if n["shipment_id"] == d7["id"]])
        assert n1 == n2 and n1 >= 1, (n1, n2)
        con = sqlite3.connect(db_path)
        con.execute(
            "UPDATE shipment_deadlines SET due_at='2000-01-01T00:00:00Z' WHERE shipment_id=?",
            (d7["id"],),
        )
        con.commit()
        con.close()
        st, dl3, _ = c.req("GET", f"/api/shipments/{d7['id']}/deadlines")
        assert dl3["deadlines"][0]["overdue"] is True, dl3
        st, notifs3, _ = c.req("GET", "/api/notifications")
        assert any(
            n["kind"] == "deadline_overdue" and n["shipment_id"] == d7["id"]
            for n in notifs3["notifications"]
        ), notifs3
        nid = next(
            n["id"]
            for n in notifs3["notifications"]
            if n["kind"] == "deadline_overdue" and n["shipment_id"] == d7["id"]
        )
        st, retry, _ = c.req("POST", f"/api/notifications/{nid}/retry", {})
        assert st == 200 and retry["status"] == "pending", retry
        outbox = os.path.join(tmp, "notify.outbox.jsonl")
        nenv = dict(
            os.environ,
            BOXBRIDGE_DB=db_path,
            BOXBRIDGE_DEMO="0",
            PYTHONIOENCODING="utf-8",
        )
        nrun = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                os.path.join(BASE, "notify_worker.py"),
                "--db",
                db_path,
                "--outbox",
                outbox,
            ],
            env=nenv,
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert nrun.returncode == 0 and "sent=" in nrun.stdout, (
            nrun.stdout,
            nrun.stderr,
        )
        assert (
            os.path.isfile(outbox)
            and "token" not in open(outbox, encoding="utf-8").read().lower()
        )
        st, notifs4, _ = c.req("GET", "/api/notifications")
        assert any(
            n["id"] == nid and n["status"] == "sent" for n in notifs4["notifications"]
        ), notifs4

        # BB-050 partner profiles + duplicate detection + verify provenance
        st, p1, _ = c.req(
            "POST",
            "/api/partners",
            {"kind": "supplier", "name": "PT Supp A", "attrs": {"kota": "Shenzhen"}},
        )
        assert st == 201, p1
        st, p1dup, _ = c.req(
            "POST", "/api/partners", {"kind": "supplier", "name": "pt  supp a"}
        )
        assert st == 200 and p1dup["duplicate"] is True and p1dup["id"] == p1["id"], (
            p1dup
        )
        st, p2, _ = c.req(
            "POST", "/api/partners", {"kind": "supplier", "name": "PT Supp A Jaya"}
        )
        assert st == 201, p2
        st, dups, _ = c.req("GET", "/api/partners/duplicates")
        assert (
            st == 200
            and dups["duplicates"]
            and dups["duplicates"][0]["auto_merged"] is False
        ), dups
        st, err, _ = c.req("POST", f"/api/partners/{p1['id']}/verify", {})
        assert st == 400, (st, err)
        st, ver, _ = c.req(
            "POST", f"/api/partners/{p1['id']}/verify", {"source": "NIB"}
        )
        assert (
            st == 200
            and ver["verified_status"] == "verified"
            and ver["verified_by"] == "dev"
        ), ver

        # BB-051 external tracking: dedup, error terlihat, tidak auto verified
        d8 = create(c)
        ev = {
            "provider": "carrierX",
            "external_id": "E1",
            "event_type": "departed",
            "status": "in_transit",
            "occurred_at": "2026-12-30T00:00:00Z",
        }
        st, t1, _ = c.req("POST", f"/api/shipments/{d8['id']}/tracking-events", ev)
        assert st == 201 and t1["inserted"] is True, t1
        st, t2, _ = c.req("POST", f"/api/shipments/{d8['id']}/tracking-events", ev)
        assert st == 200 and t2["duplicate"] is True, t2
        st, terr, _ = c.req(
            "POST",
            f"/api/shipments/{d8['id']}/tracking-events",
            {"provider": "carrierX", "simulate_error": True},
        )
        assert st == 502, (st, terr)
        st, det8, _ = c.req("GET", f"/api/shipments/{d8['id']}")
        assert (
            len(det8["tracking_events"]) == 1
            and len(det8["tracking_errors"]) == 1
            and det8["stage"] == 0
        ), det8

        # BB-053 comments: edit/delete soft, riwayat audit tidak hilang
        st, com, _ = c.req(
            "POST", f"/api/shipments/{d8['id']}/comments", {"body": "cek dokumen"}
        )
        assert st == 201 and com["author"] == "dev", com
        st, comedit, _ = c.req(
            "PUT", f"/api/comments/{com['id']}", {"body": "cek ulang"}
        )
        assert st == 200 and comedit["body"] == "cek ulang", comedit
        st, comdel, _ = c.req("DELETE", f"/api/comments/{com['id']}")
        assert st == 200 and comdel["deleted"] is True, comdel
        st, coms, _ = c.req("GET", f"/api/shipments/{d8['id']}/comments")
        assert len(coms["comments"]) == 1 and coms["comments"][0]["deleted_at"], coms

        # BB-052 analytics reproducible + metrics + maintenance purge.
        st, a1, _ = c.req("GET", "/api/analytics")
        st, a2, _ = c.req("GET", "/api/analytics")
        assert (
            st == 200
            and a1["metrics"] == a2["metrics"]
            and a1["definitions"]["definition_version"] == "metrics-v2"
        ), (a1, a2)
        st, met, _ = c.req("GET", "/api/metrics")
        assert st == 200 and met["uptime_process_metrics"]["requests"] > 5, met
        con = sqlite3.connect(db_path)
        con.execute(
            "UPDATE capability_tokens SET expires_at='2000-01-01T00:00:00Z' WHERE id IN (SELECT id FROM capability_tokens WHERE token_type='share' LIMIT 1)"
        )
        con.commit()
        con.close()
        st, purge, _ = c.req(
            "POST", "/api/maintenance/purge", {"kind": "expired_tokens"}
        )
        assert st == 200 and purge["revoked"] >= 1, purge

        # BB-033 audit ledger tetap valid setelah semua operasi.
        st, av, _ = c.req("GET", "/api/audit/verify")
        assert st == 200 and av["ok"] is True, av

        # BB-030 background OCR queue (server terpisah, async extraction).
        tmp2 = tempfile.mkdtemp(prefix="boxbridge_async_")
        port2 = free_port()
        env2 = dev_env(tmp2, port2, BOXBRIDGE_SYNC_EXTRACT="0")
        proc2 = start_server(env2, port2)
        try:
            ca = Client(port2)
            da = create(ca)
            st, upa, _ = upload(
                ca,
                da["token"],
                "invoice",
                "COMMERCIAL INVOICE\nInvoice No: INV-ASYNC\n",
                "invoice.txt",
            )
            assert st == 200, (st, upa)
            st, jobs, _ = ca.req("GET", f"/api/shipments/{da['id']}/jobs")
            assert st == 200, jobs
            deadline = time.time() + 15
            status = None
            while time.time() < deadline:
                st, det, _ = ca.req("GET", f"/api/shipments/{da['id']}")
                doc = next(x for x in det["docs"] if x["doc_key"] == "invoice")
                status = doc["extract_status"]
                if status == "ok":
                    break
                time.sleep(0.3)
            assert status == "ok", (status, det["docs"])
            st, jobs2, _ = ca.req("GET", f"/api/shipments/{da['id']}/jobs")
            assert any(j["status"] == "done" for j in jobs2["jobs"]), jobs2
        finally:
            stop(proc2)
            shutil.rmtree(tmp2, ignore_errors=True)
        print("FEATURES TESTS OK")
    finally:
        stop(proc)
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
