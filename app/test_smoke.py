"""Smoke test end-to-end lewat HTTP. Jalankan: python test_smoke.py"""

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))


def make_pdf(lines):
    import pymupdf

    doc = pymupdf.open()
    page = doc.new_page()
    y = 72
    for line in lines:
        page.insert_text((72, y), line, fontsize=11)
        y += 16
    data = doc.tobytes()
    doc.close()
    return data


def make_scanned_pdf(lines):
    """PDF berisi gambar hasil render (tanpa layer teks) untuk menguji jalur OCR."""
    import pymupdf

    src = pymupdf.open()
    page = src.new_page()
    y = 72
    for line in lines:
        page.insert_text((72, y), line, fontsize=12)
        y += 18
    pix = page.get_pixmap(dpi=150)
    out = pymupdf.open()
    pg2 = out.new_page(width=page.rect.width, height=page.rect.height)
    pg2.insert_image(pg2.rect, stream=pix.tobytes("png"))
    data = out.tobytes()
    src.close()
    out.close()
    return data


def req(port, method, path, data=None, headers=None):
    body = data if isinstance(data, (bytes, type(None))) else json.dumps(data).encode()
    hdr = dict(headers or {})
    if isinstance(data, dict):
        hdr.setdefault("Content-Type", "application/json")
    r = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}", data=body, headers=hdr, method=method
    )
    try:
        with urllib.request.urlopen(r, timeout=30) as resp:
            raw = resp.read()
            return resp.status, json.loads(
                raw
            ) if resp.headers.get_content_type() == "application/json" else raw.decode(
                "utf-8"
            )
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, raw.decode("utf-8", "replace")


def main():
    tmp = tempfile.mkdtemp(prefix="boxbridge_test_")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = dict(
        os.environ,
        BOXBRIDGE_DB=os.path.join(tmp, "test.db"),
        BOXBRIDGE_UPLOADS=os.path.join(tmp, "uploads"),
        BOXBRIDGE_DEMO="0",
        BOXBRIDGE_PORT=str(port),
        PYTHONIOENCODING="utf-8",
    )
    proc = subprocess.Popen(
        [sys.executable, os.path.join(BASE, "server.py")],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    try:
        for _ in range(50):
            try:
                st, _ = req(port, "GET", "/api/meta")
                if st == 200:
                    break
            except Exception:
                time.sleep(0.1)
        else:
            raise AssertionError("Server tidak start")

        # Aturan seed awalnya unverified; untuk alur dokumen di smoke test ini
        # verifikasi broker disimulasikan langsung di DB sementara.
        import sqlite3 as _sql

        _c = _sql.connect(os.path.join(tmp, "test.db"))
        _c.execute(
            "UPDATE hs_rules SET verification_status='broker-verified', verified_by='Test Broker', verified_at='2026-12-31T00:00:00Z'"
        )
        _c.commit()
        _c.close()
        st, meta = req(port, "GET", "/api/meta")
        assert st == 200 and len(meta["stages"]) == 6 and len(meta["rules"]) == 24, meta

        st, html = req(port, "GET", "/")
        assert st == 200 and "Boxbridge" in html
        assert "lang-switch" in html and "/i18n.js" in html
        st, i18n_js = req(port, "GET", "/i18n.js")
        assert st == 200 and "货运看板" in i18n_js and "Shipment Dashboard" in i18n_js
        st, body = req(port, "GET", "/../server.py")
        assert st == 403 and "ThreadingHTTPServer" not in str(
            body
        )  # traversal tidak membocorkan source

        # Pre-check: HS 3304.99.00 -> 5 dokumen dasar + BPOM-NA + HALAL = 7
        st, d = req(
            port,
            "POST",
            "/api/shipments",
            {
                "buyer": "PT Uji",
                "product": "Serum Uji 30ml",
                "hs_code": "3304.99.00",
                "qty": 10,
                "unit_value": 5,
                "incoterm": "FOB",
            },
        )
        assert st == 201, d
        assert d["rule"]["category"] == "Kosmetik" and len(d["docs"]) == 7, d["docs"]
        assert d["readiness"] == 0 and len(d["issues"]) == 7, d["issues"]

        # Dispatch harus ditolak saat dokumen belum lengkap
        st, err = req(port, "POST", f"/api/shipments/{d['id']}/dispatch", {})
        assert st == 400 and "belum diterima" in err["error"], (st, err)

        # Upload lewat magic link (tanpa login) untuk semua dokumen wajib
        token = d["token"]
        for doc in d["docs"]:
            st, up = req(
                port,
                "POST",
                f"/api/upload/{token}/{doc['doc_key']}",
                data=b"Dokumen uji teks",
                headers={"X-Filename": urllib.parse.quote("dokumen uji.txt")},
            )
            assert st == 200, (doc, up)
        st, d = req(port, "GET", f"/api/shipments/{d['id']}")
        assert d["readiness"] == 100 and d["issues"] == [], d["issues"]
        assert any(x["filename"] == "dokumen_uji.txt" for x in d["docs"])
        saved = os.listdir(os.path.join(tmp, "uploads", str(d["id"])))
        assert len(saved) == 7, saved

        # Tahap 0 -> 1 lolos karena dokumen lengkap & tidak ada error audit
        st, d = req(port, "POST", f"/api/shipments/{d['id']}/advance", {})
        assert st == 200 and d["stage"] == 1, d
        st, d = req(port, "POST", f"/api/shipments/{d['id']}/dispatch", {})
        assert st == 200 and d["stage"] == 2 and d["stage_name"] == "Permits Filed", d
        st, d = req(port, "POST", f"/api/shipments/{d['id']}/advance", {})
        assert d["stage"] == 3, d

        # HS tidak dikenal -> error temuan, bukan crash
        st, d2 = req(
            port,
            "POST",
            "/api/shipments",
            {
                "buyer": "PT Uji",
                "product": "Barang misterius",
                "hs_code": "9999.99.99",
                "qty": 1,
                "unit_value": 1,
            },
        )
        assert st == 201 and any(
            "belum ada di basis data" in i["text"] for i in d2["issues"]
        ), d2["issues"]
        st, err = req(port, "POST", f"/api/shipments/{d2['id']}/advance", {})
        assert st == 400 and "belum diterima" in err["error"], (st, err)
        st, d2_after = req(port, "GET", f"/api/shipments/{d2['id']}")
        assert d2_after["stage"] == 0, d2_after["stage"]
        st, err = req(
            port,
            "POST",
            "/api/shipments",
            {"buyer": "X", "product": "Y", "hs_code": "abc"},
        )
        assert st == 400, (st, err)
        st, err = req(
            port,
            "POST",
            "/api/upload/token-palsu/invoice",
            data=b"x",
            headers={"X-Filename": "a.pdf"},
        )
        assert st == 404, (st, err)

        # --- Audit dokumen otomatis: ekstraksi PDF + rekonsiliasi ---
        st, d3 = req(
            port,
            "POST",
            "/api/shipments",
            {
                "buyer": "PT Uji",
                "product": "Serum Uji Audit",
                "hs_code": "3304.99.00",
                "qty": 10,
                "unit_value": 5,
                "incoterm": "FOB",
            },
        )
        assert st == 201, d3
        token3 = d3["token"]
        inv_pdf = make_pdf(
            [
                "COMMERCIAL INVOICE",
                "Invoice No: INV-2026-001",
                "Seller: Guangzhou Beauty Lab",
                "Consignee: PT Beda Jaya",
                "HS Code: 3304.10.00",
                "Total Quantity: 12 PCS",
                "Total: USD 60.00",
            ]
        )
        st, up = req(
            port,
            "POST",
            f"/api/upload/{token3}/invoice",
            data=inv_pdf,
            headers={"X-Filename": "invoice.pdf"},
        )
        assert st == 200, up
        audit = up["audit"]
        f_inv = audit["fields"]["invoice"]
        assert f_inv["invoice_no"] == "INV-2026-001", f_inv
        assert f_inv["hs_codes"] == ["3304.10.00"] and f_inv["total"] == 60.0, f_inv
        texts = " | ".join(f["text"] for f in audit["findings"])
        for needle in (
            "berbeda dari HS shipment",
            "Total invoice",
            "Qty di",
            "tidak cocok dengan buyer",
        ):
            assert needle in texts, (needle, texts)
        n_findings = len(audit["findings"])
        assert n_findings == 4, audit["findings"]

        # File teks dengan data yang cocok -> terbaca, tanpa temuan tambahan
        pl_txt = (
            "PACKING LIST\nConsignee: PT Uji\nHS Code: 3304.99.00\n"
            "Total Quantity: 10 PCS\nGross Weight: 25 KG\n"
        )
        st, up = req(
            port,
            "POST",
            f"/api/upload/{token3}/packing_list",
            data=pl_txt.encode(),
            headers={"X-Filename": "packing_list.txt"},
        )
        assert st == 200, up
        f_pl = up["audit"]["fields"]["packing_list"]
        assert f_pl["qty"] == 10 and f_pl["gross_weight_kg"] == 25.0, f_pl
        assert f_pl["hs_codes"] == ["3304.99.00"], f_pl
        # Rekonsiliasi lintas dokumen: qty invoice (12) vs packing list (10) -> 1 temuan baru
        assert len(up["audit"]["findings"]) == n_findings + 1, up["audit"]["findings"]
        assert any(
            "Qty invoice (12) dan packing list (10) tidak sama" in f["text"]
            for f in up["audit"]["findings"]
        ), up["audit"]["findings"]

        # PDF scan (tanpa teks) -> status scanned, muncul saran OCR
        st, up = req(
            port,
            "POST",
            f"/api/upload/{token3}/coo",
            data=make_pdf([]),
            headers={"X-Filename": "coo_scan.pdf"},
        )
        assert st == 200, up
        assert up["audit"]["statuses"]["coo"] == "scanned", up["audit"]["statuses"]
        assert any(
            "tidak bisa dibaca otomatis" in f["text"]
            and "Certificate of Origin" in f["text"]
            for f in up["audit"]["findings"]
        ), up["audit"]["findings"]

        # PDF scan berisi gambar -> OCR lokal membaca teks, status "ocr", field terisi
        st, up = req(
            port,
            "POST",
            f"/api/upload/{token3}/bl",
            data=make_scanned_pdf(
                ["BILL OF LADING", "Consignee: PT Uji", "Gross Weight: 25 KG"]
            ),
            headers={"X-Filename": "bl_scan.pdf"},
        )
        assert st == 200, up
        assert up["audit"]["statuses"]["bl"] == "ocr", up["audit"]["statuses"]
        f_bl = up["audit"]["fields"]["bl"]
        assert f_bl["consignee"] == "PT Uji" and f_bl["gross_weight_kg"] == 25.0, f_bl
        assert not any(
            "berbeda lebih dari 2%" in f["text"] for f in up["audit"]["findings"]
        ), up["audit"]["findings"]

        # File teks Mandarin (GB18030) -> decode + regex label Mandarin terbaca
        cn_txt = (
            "商业发票\n"
            "发票号码：FP-2026-88\n"
            "卖方：广州美妆实验室\n"
            "收货人：PT Uji\n"
            "海关编码：3304.99.00\n"
            "数量：10 件\n"
            "毛重：25 KG\n"
            "净重（KG）：20\n"
            "总箱数（CTNS）：10\n"
            "贸易术语：FOB\n"
            "起运港：深圳\n"
            "目的港：雅加达\n"
            "船名：COSCO STAR\n"
        )
        st, up = req(
            port,
            "POST",
            f"/api/upload/{token3}/api",
            data=cn_txt.encode("gb18030"),
            headers={"X-Filename": "api_zh.txt"},
        )
        assert st == 200, up
        assert up["audit"]["statuses"]["api"] == "ok", up["audit"]["statuses"]
        f_api = up["audit"]["fields"]["api"]
        assert f_api["invoice_no"] == "FP-2026-88", f_api
        assert f_api["consignee"].startswith("PT Uji"), f_api
        assert f_api["hs_codes"] == ["3304.99.00"], f_api
        assert f_api["qty"] == 10.0 and f_api["qty_unit"] == "件", f_api
        assert f_api["seller"] == "广州美妆实验室", f_api
        assert f_api["net_weight_kg"] == 20.0 and f_api["packages"] == 10.0, f_api
        assert f_api["incoterm"] == "FOB", f_api
        assert f_api["port_of_loading"] == "深圳", f_api
        assert f_api["port_of_discharge"] == "雅加达", f_api
        assert f_api["vessel"] == "COSCO STAR", f_api

        # Aturan HS membawa status verifikasi + sumber (tidak mengklaim terverifikasi)
        assert up["rule"]["verification_status"] == "broker-verified", up["rule"]
        assert up["rule"]["verified_by"] == "Test Broker", up["rule"]

        # doc_key aneh tidak boleh menulis file di luar folder upload shipment
        st, err = req(
            port,
            "POST",
            f"/api/upload/{token3}/..%2F..%2Fescaped",
            data=b"x",
            headers={"X-Filename": "x.pdf"},
        )
        assert st == 404, (st, err)
        leaked = [
            os.path.join(root, name)
            for root, _, names in os.walk(tmp)
            for name in names
            if name.startswith("escaped")
        ]
        assert not leaked, leaked

        # Audit error (HS dokumen bentrok) harus menahan Clean Dispatch
        st, d4 = req(
            port,
            "POST",
            "/api/shipments",
            {
                "buyer": "PT Uji",
                "product": "Serum Uji Dispatch",
                "hs_code": "3304.99.00",
                "qty": 10,
                "unit_value": 5,
                "incoterm": "FOB",
            },
        )
        assert st == 201, d4
        token4 = d4["token"]
        st, up = req(
            port,
            "POST",
            f"/api/upload/{token4}/invoice",
            data=make_pdf(
                [
                    "COMMERCIAL INVOICE",
                    "Invoice No: INV-2026-D4",
                    "Consignee: PT Uji",
                    "HS Code: 3304.10.00",
                    "Total Quantity: 10 PCS",
                    "Total: USD 50.00",
                ]
            ),
            headers={"X-Filename": "invoice.pdf"},
        )
        assert st == 200, up
        assert [f["level"] for f in up["audit"]["findings"]] == ["error"], up["audit"]
        for doc in d4["docs"]:
            if doc["doc_key"] == "invoice":
                continue
            st, up = req(
                port,
                "POST",
                f"/api/upload/{token4}/{doc['doc_key']}",
                data=b"Dokumen pelengkap teks",
                headers={"X-Filename": "dokumen.txt"},
            )
            assert st == 200, (doc, up)
        assert up["readiness"] == 100
        st, err = req(port, "POST", f"/api/shipments/{d4['id']}/dispatch", {})
        assert st == 400 and "berbeda dari hs shipment" in err["error"].lower(), (
            st,
            err,
        )
        st, err = req(port, "POST", f"/api/shipments/{d4['id']}/advance", {})
        assert st == 400 and "berbeda dari hs shipment" in err["error"].lower(), (
            st,
            err,
        )
        st, d4_after = req(port, "GET", f"/api/shipments/{d4['id']}")
        assert d4_after["stage"] == 0, d4_after["stage"]

        # Bukti pilot: simpan metrik manual vs Boxbridge + validasi input
        st, pil = req(
            port,
            "POST",
            f"/api/shipments/{d4['id']}/pilot",
            {
                "partner": "PPJK Uji",
                "baseline_minutes": 45,
                "boxbridge_minutes": 12,
                "baseline_source": "stopwatch",
                "willingness_to_pay_usd": 200,
                "partner_interest": "pilot",
                "pilot_notes": "uji",
            },
        )
        assert st == 200 and pil["partner"] == "PPJK Uji", pil
        assert pil["baseline_minutes"] == 45.0 and pil["boxbridge_minutes"] == 12.0, pil
        assert any("Data pilot disimpan" in e["message"] for e in pil["events"]), pil[
            "events"
        ]
        for bad in (
            {"baseline_minutes": -1},
            {"partner_interest": "ngawur"},
            {"boxbridge_minutes": "NaN"},
        ):
            st, err = req(port, "POST", f"/api/shipments/{d4['id']}/pilot", bad)
            assert st == 400, (bad, st, err)

        # Laporan read-only via share_token terpisah dari token upload pabrik
        assert d3["share_token"] and d3["share_token"] != token3
        st, rep = req(port, "GET", f"/api/report/{d3['share_token']}")
        assert st == 200 and rep["ref"] == d3["ref"], rep
        assert rep["audit"]["summary"]["parsed"] == 4, rep["audit"]["summary"]
        assert rep["audit"]["statuses"]["coo"] == "scanned"
        assert rep["audit"]["statuses"]["bl"] == "ocr"
        st, err = req(port, "GET", "/api/report/tidak-ada")
        assert st == 404, (st, err)

        st, csv_text = req(port, "GET", "/api/export/pilot.csv")
        assert st == 200 and "discrepancies_caught" in csv_text, csv_text[:200]
        assert d3["ref"] in csv_text and csv_text.count("\n") >= 4, csv_text
        assert "minutes_saved" in csv_text and "PPJK Uji" in csv_text, csv_text[:400]

        # --- Audit v2: field baru + kemasan/pelabuhan/shipper/duplikat invoice ---
        def upload_text(token, doc_key, filename, content):
            st, up = req(
                port,
                "POST",
                f"/api/upload/{token}/{doc_key}",
                data=content.encode("utf-8"),
                headers={"X-Filename": filename},
            )
            assert st == 200, (doc_key, up)
            return up

        def new_shipment(product):
            st, created = req(
                port,
                "POST",
                "/api/shipments",
                {
                    "buyer": "PT Uji",
                    "product": product,
                    "hs_code": "3304.99.00",
                    "qty": 10,
                    "unit_value": 5,
                    "origin": "Shenzhen, CN",
                    "destination": "Tanjung Priok, ID",
                    "incoterm": "FOB",
                },
            )
            assert st == 201, created
            return created

        # Dokumen cocok: kemasan, pelabuhan, shipper tidak memicu warning
        s5 = new_shipment("Serum Uji Audit v2 Cocok")
        up = upload_text(
            s5["token"],
            "invoice",
            "inv_v2.txt",
            "COMMERCIAL INVOICE\n"
            "Invoice No: INV-AUDIT-MATCH-01\n"
            "Seller: Guangzhou Beauty Lab\n"
            "Consignee: PT Uji\n"
            "HS Code: 3304.99.00\n"
            "Total Quantity: 10 PCS\n"
            "Total: USD 50.00\n"
            "Incoterm: FOB\n"
            "Port of Loading: Shenzhen, CN\n"
            "Port of Discharge: Tanjung Priok, ID\n"
            "Vessel: COSCO STAR\n",
        )
        f_inv5 = up["audit"]["fields"]["invoice"]
        assert f_inv5["incoterm"] == "FOB", f_inv5
        assert f_inv5["port_of_loading"] == "Shenzhen, CN", f_inv5
        assert f_inv5["port_of_discharge"] == "Tanjung Priok, ID", f_inv5
        assert f_inv5["vessel"] == "COSCO STAR", f_inv5
        assert up["audit"]["findings"] == [], up["audit"]["findings"]
        up = upload_text(
            s5["token"],
            "packing_list",
            "pl_v2.txt",
            "PACKING LIST\n"
            "Consignee: PT Uji\n"
            "HS Code: 3304.99.00\n"
            "Total Quantity: 10 PCS\n"
            "Gross Weight: 25 KG\n"
            "Net Weight: 20 KG\n"
            "Total Packages: 12 CTNS\n",
        )
        f_pl5 = up["audit"]["fields"]["packing_list"]
        assert f_pl5["packages"] == 12.0 and f_pl5["net_weight_kg"] == 20.0, f_pl5
        assert up["audit"]["findings"] == [], up["audit"]["findings"]
        up = upload_text(
            s5["token"],
            "bl",
            "bl_v2.txt",
            "BILL OF LADING\n"
            "Shipper: Guangzhou Beauty Lab\n"
            "Consignee: PT Uji\n"
            "Port of Loading: Shenzhen, CN\n"
            "Port of Discharge: Tanjung Priok, ID\n"
            "Vessel: COSCO STAR\n"
            "Gross Weight: 25 KG\n"
            "Total Packages: 12 CTNS\n",
        )
        f_bl5 = up["audit"]["fields"]["bl"]
        assert f_bl5["seller"] == "Guangzhou Beauty Lab", f_bl5
        assert f_bl5["packages"] == 12.0 and f_bl5["gross_weight_kg"] == 25.0, f_bl5
        assert f_bl5["port_of_loading"] == "Shenzhen, CN", f_bl5
        assert f_bl5["port_of_discharge"] == "Tanjung Priok, ID", f_bl5
        assert f_bl5["vessel"] == "COSCO STAR", f_bl5
        assert up["audit"]["findings"] == [], up["audit"]["findings"]

        # Dokumen beda: kemasan, pelabuhan, shipper -> 4 warning
        s6 = new_shipment("Serum Uji Audit v2 Beda")
        up = upload_text(
            s6["token"],
            "invoice",
            "inv_beda.txt",
            "COMMERCIAL INVOICE\n"
            "Invoice No: INV-AUDIT-MISMATCH-02\n"
            "Seller: Guangzhou Beauty Lab\n"
            "Consignee: PT Uji\n"
            "HS Code: 3304.99.00\n"
            "Total Quantity: 10 PCS\n"
            "Total: USD 50.00\n",
        )
        assert up["audit"]["findings"] == [], up["audit"]["findings"]
        up = upload_text(
            s6["token"],
            "packing_list",
            "pl_beda.txt",
            "PACKING LIST\n"
            "Consignee: PT Uji\n"
            "HS Code: 3304.99.00\n"
            "Total Quantity: 10 PCS\n"
            "Gross Weight: 25 KG\n"
            "Net Weight: 18 KG\n"
            "Total Packages: 12 CTNS\n",
        )
        assert up["audit"]["findings"] == [], up["audit"]["findings"]
        up = upload_text(
            s6["token"],
            "bl",
            "bl_beda.txt",
            "BILL OF LADING\n"
            "Shipper: Shenzhen Other Trading Co.\n"
            "Consignee: PT Uji\n"
            "Port of Loading: Shanghai, CN\n"
            "Port of Discharge: Singapore, SG\n"
            "Vessel: OTHER VESSEL\n"
            "Gross Weight: 25 KG\n"
            "Total Packages: 10 CTNS\n",
        )
        findings6 = up["audit"]["findings"]
        texts6 = " | ".join(f["text"] for f in findings6)
        assert len(findings6) == 4 and all(f["level"] == "warn" for f in findings6), (
            findings6
        )
        for needle in (
            "Jumlah kemasan di Packing List (12) dan B/L (10) tidak sama.",
            "Port of loading di Bill of Lading / Air Waybill ('Shanghai, CN') tidak cocok dengan origin shipment 'Shenzhen, CN'.",
            "Port of discharge di Bill of Lading / Air Waybill ('Singapore, SG') tidak cocok dengan destination shipment 'Tanjung Priok, ID'.",
            "Shipper di Bill of Lading / Air Waybill ('Shenzhen Other Trading Co') tidak cocok dengan seller di Commercial Invoice ('Guangzhou Beauty Lab').",
        ):
            assert needle in texts6, (needle, texts6)

        # Nomor invoice sama lintas dua shipment -> warning duplikasi
        s7 = new_shipment("Serum Uji Duplikat A")
        s8 = new_shipment("Serum Uji Duplikat B")
        inv_dup = (
            "COMMERCIAL INVOICE\n"
            "Invoice No: INV-DUP-9001\n"
            "Seller: Guangzhou Beauty Lab\n"
            "Consignee: PT Uji\n"
            "HS Code: 3304.99.00\n"
            "Total Quantity: 10 PCS\n"
            "Total: USD 50.00\n"
        )
        up = upload_text(s7["token"], "invoice", "inv_dup_a.txt", inv_dup)
        assert up["audit"]["findings"] == [], up["audit"]["findings"]
        up = upload_text(s8["token"], "invoice", "inv_dup_b.txt", inv_dup)
        findings8 = up["audit"]["findings"]
        assert len(findings8) == 1 and findings8[0]["level"] == "warn", findings8
        assert (
            findings8[0]["text"]
            == f"Invoice no INV-DUP-9001 juga muncul di shipment {s7['ref']} - cek duplikasi dokumen."
        ), findings8
        st, d7 = req(port, "GET", f"/api/shipments/{s7['id']}")
        assert st == 200 and any(
            f["text"]
            == f"Invoice no INV-DUP-9001 juga muncul di shipment {s8['ref']} - cek duplikasi dokumen."
            for f in d7["audit"]["findings"]
        ), d7["audit"]["findings"]

        st, meta2 = req(port, "GET", "/api/meta")
        stats2 = meta2["stats"]
        assert stats2["total"] == 8 and stats2["in_transit"] == 1, stats2
        assert stats2["missing_docs"] == 27, stats2
        assert stats2["docs_received"] == 27, stats2
        assert stats2["docs_parsed"] == 26, stats2
        assert stats2["discrepancies_caught"] == 12, stats2
        assert stats2["pilot_shipments"] == 1 and stats2["minutes_saved"] == 33.0, (
            stats2
        )
        print("SMOKE OK:", json.dumps(meta2["stats"]))
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        shutil.rmtree(tmp, ignore_errors=True)
    check_demo_seed()
    check_ocr_image()
    check_review()


def check_ocr_image():
    """OCR gambar PNG (bukan PDF) lewat _extract_text; status harus 'ocr'."""
    import pymupdf

    if BASE not in sys.path:
        sys.path.insert(0, BASE)
    import server

    tmp = tempfile.mkdtemp(prefix="boxbridge_ocr_img_")
    try:
        doc = pymupdf.open()
        page = doc.new_page()
        y = 72
        for line in ["COMMERCIAL INVOICE", "HS Code: 3304.99.00", "Total: USD 9000.00"]:
            page.insert_text((72, y), line, fontsize=12)
            y += 18
        pix = page.get_pixmap(dpi=150)
        path = os.path.join(tmp, "invoice_scan.png")
        pix.save(path)
        doc.close()
        text, status, _meta = server._extract_text(path)
        assert status == "ocr", (status, text)
        fields = server._parse_doc(text, "invoice")
        # Nominal 9000.00 tidak boleh terbaca sebagai HS code (regresi false positive)
        assert fields["hs_codes"] == ["3304.99.00"] and fields["total"] == 9000.0, (
            fields
        )
        # HS 6 digit hanya diterima bila berlabel (mis. "HS Code:"), bukan angka bebas
        short = server._parse_doc("HS Code: 3304.99\nTotal: USD 9000.00\n", "invoice")
        assert short["hs_codes"] == ["3304.99"], short
        print("OCR IMAGE OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def check_demo_seed():
    tmp = tempfile.mkdtemp(prefix="boxbridge_demo_")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = dict(
        os.environ,
        BOXBRIDGE_DB=os.path.join(tmp, "demo.db"),
        BOXBRIDGE_UPLOADS=os.path.join(tmp, "uploads"),
        BOXBRIDGE_DEMO="1",
        BOXBRIDGE_PORT=str(port),
        PYTHONIOENCODING="utf-8",
    )
    proc = subprocess.Popen(
        [sys.executable, os.path.join(BASE, "server.py")],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    try:
        for _ in range(50):
            try:
                st, _ = req(port, "GET", "/api/meta")
                if st == 200:
                    break
            except Exception:
                time.sleep(0.1)
        else:
            raise AssertionError("Server demo tidak start")
        st, data = req(port, "GET", "/api/shipments")
        assert st == 200, data
        seeded = [x for x in data["shipments"] if x["hs_code"] == "8541.43.00"]
        assert len(seeded) == 1, data["shipments"]
        s1 = seeded[0]
        assert s1["stage"] == 1 and s1["readiness"] == 100, s1
        assert s1["audit"]["summary"] == {"parsed": 8, "need_ocr": 0, "findings": 0}, (
            s1["audit"]
        )
        assert s1["baseline_minutes"] == 45 and s1["boxbridge_minutes"] == 12, s1
        assert s1["partner"] == "PPJK Contoh (demo)", s1
        # Shipment 2: invoice scan (OCR) + packing list, stage & pilot tetap kosong.
        seeded2 = [x for x in data["shipments"] if x["hs_code"] == "3304.99.00"]
        assert len(seeded2) == 1, data["shipments"]
        s2 = seeded2[0]
        assert s2["stage"] == 0 and s2["readiness"] < 100, s2
        assert s2["baseline_minutes"] is None and s2["boxbridge_minutes"] is None, s2
        assert s2["partner"] == "" and s2["willingness_to_pay_usd"] is None, s2
        docs2 = {d["doc_key"]: d for d in s2["docs"]}
        inv = docs2["invoice"]
        assert inv["received"] == 1 and inv["filename"] == "invoice_demo_scan.pdf", inv
        assert inv["extract_status"] in ("ocr", "scanned"), inv
        pl = docs2["packing_list"]
        assert pl["received"] == 1 and pl["filename"] == "packing_list_demo.txt", pl
        assert pl["extract_status"] == "ok", pl
        # Tidak semua dokumen di-seed: dashboard tetap menunjukkan dokumen kurang.
        assert any(d["required"] and not d["received"] for d in s2["docs"]), s2["docs"]
        if inv["extract_status"] == "ocr":
            inv_f = s2["audit"]["fields"].get("invoice") or {}
            assert inv_f.get("invoice_no") == "INV-DEMO-COSM-002", inv_f
            assert inv_f.get("qty") == 1800, inv_f
            assert inv_f.get("total") == 9000.0, inv_f
            assert inv_f.get("hs_codes") == ["3304.99.00"], inv_f
            texts2 = [f["text"] for f in s2["audit"]["findings"]]
            assert (
                "Qty di Commercial Invoice (1800) berbeda dari qty shipment (2000)."
                in texts2
            ), texts2
            assert "Qty invoice (1800) dan packing list (2000) tidak sama." in texts2, (
                texts2
            )
            assert not any(f["level"] == "error" for f in s2["audit"]["findings"]), s2[
                "audit"
            ]["findings"]
        else:
            # Tanpa OCR: tetap graceful, tandai perlu OCR / review manual.
            assert s2["audit"]["summary"]["need_ocr"] >= 1, s2["audit"]
            assert any("perlu OCR" in f["text"] for f in s2["audit"]["findings"]), s2[
                "audit"
            ]["findings"]
        st, meta = req(port, "GET", "/api/meta")
        assert (
            st == 200
            and meta["stats"]["pilot_shipments"] == 1
            and meta["stats"]["minutes_saved"] == 33.0
        ), meta
        print("DEMO SEED OK")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        shutil.rmtree(tmp, ignore_errors=True)


def check_review():
    """Review broker/PPJK lewat token terpisah: API, persistensi, event, isolasi token."""
    tmp = tempfile.mkdtemp(prefix="boxbridge_review_")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = dict(
        os.environ,
        BOXBRIDGE_DB=os.path.join(tmp, "review.db"),
        BOXBRIDGE_UPLOADS=os.path.join(tmp, "uploads"),
        BOXBRIDGE_DEMO="0",
        BOXBRIDGE_PORT=str(port),
        PYTHONIOENCODING="utf-8",
    )
    proc = subprocess.Popen(
        [sys.executable, os.path.join(BASE, "server.py")],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    try:
        for _ in range(50):
            try:
                st, _ = req(port, "GET", "/api/meta")
                if st == 200:
                    break
            except Exception:
                time.sleep(0.1)
        else:
            raise AssertionError("Server review tidak start")

        st, created = req(
            port,
            "POST",
            "/api/shipments",
            {
                "buyer": "PT Review Uji",
                "supplier": "Supplier Uji",
                "product": "Serum Review 30ml",
                "hs_code": "3304.99.00",
                "qty": 10,
                "unit_value": 5,
                "incoterm": "FOB",
            },
        )
        assert st == 201, created
        sid = created["id"]
        token = created["token"]
        share = created["share_token"]
        rtoken = created["review_token"]
        assert isinstance(rtoken, str) and len(rtoken) >= 8, created
        assert len({rtoken, token, share}) == 3, (rtoken, token, share)

        st, owner = req(port, "GET", f"/api/shipments/{sid}")
        assert st == 200 and "review_token" not in owner, owner
        assert owner["reviewed_by"] == "" and owner["reviewed_at"] == "", owner

        st, rev = req(port, "GET", f"/api/review/{rtoken}")
        assert st == 200, rev
        assert rev["id"] == sid and rev["ref"] == created["ref"], rev
        assert rev["reviews"] == [], rev
        assert "token" not in rev and "share_token" not in rev, rev
        texts = [x["text"] for x in rev["issues"]] + [
            x["text"] for x in rev["audit"]["findings"]
        ]
        assert len(texts) >= 2 and all(
            any(x["text"] == t for x in rev["issues"])
            for t in texts[: len(rev["issues"])]
        ), texts

        st, err = req(port, "GET", "/api/review/token-tidak-ada")
        assert st == 404 and err["error"] == "Link review tidak valid", (st, err)

        f0 = rev["issues"][0]
        f1 = rev["issues"][1]
        base_payload = {
            "finding_text": f0["text"],
            "level": f0["level"],
            "doc_key": "",
            "decision": "confirm",
            "note": "Sesuai dokumen",
            "reviewer": "Budi PPJK",
        }
        # Validasi 400: keputusan salah, reviewer kosong/terlalu panjang, temuan asing.
        st, err = req(
            port,
            "POST",
            f"/api/review/{rtoken}/review",
            dict(base_payload, decision="hapus"),
        )
        assert st == 400 and "Keputusan review" in err["error"], (st, err)
        st, err = req(
            port,
            "POST",
            f"/api/review/{rtoken}/review",
            dict(base_payload, reviewer="   "),
        )
        assert st == 400 and "reviewer" in err["error"].lower(), (st, err)
        st, err = req(
            port,
            "POST",
            f"/api/review/{rtoken}/review",
            dict(base_payload, reviewer="x" * 81),
        )
        assert st == 400 and "reviewer" in err["error"].lower(), (st, err)
        st, err = req(
            port,
            "POST",
            f"/api/review/{rtoken}/review",
            dict(base_payload, finding_text="Temuan karangan yang tidak ada"),
        )
        assert (
            st == 400 and err["error"] == "Temuan tidak ditemukan pada shipment ini"
        ), (
            st,
            err,
        )
        st, err = req(
            port,
            "POST",
            "/api/review/token-tidak-ada/review",
            base_payload,
        )
        assert st == 404 and err["error"] == "Link review tidak valid", (st, err)

        # Confirm tersimpan.
        st, out = req(port, "POST", f"/api/review/{rtoken}/review", base_payload)
        assert st == 200, out
        assert out["review"]["decision"] == "confirm", out
        assert out["review"]["reviewer"] == "Budi PPJK", out
        assert out["review"]["note"] == "Sesuai dokumen", out
        assert len(out["reviews"]) == 1, out
        reviewed_at = out["review"]["ts"]
        assert reviewed_at, out

        # Dismiss temuan kedua.
        st, out = req(
            port,
            "POST",
            f"/api/review/{rtoken}/review",
            {
                "finding_text": f1["text"],
                "level": f1["level"],
                "doc_key": "",
                "decision": "dismiss",
                "note": "Bukan selisih material",
                "reviewer": "Siti PPJK",
            },
        )
        assert st == 200 and out["review"]["decision"] == "dismiss", out
        assert len(out["reviews"]) == 2, out

        # Persistensi via GET review + detail owner + event.
        st, rev2 = req(port, "GET", f"/api/review/{rtoken}")
        assert st == 200 and len(rev2["reviews"]) == 2, rev2
        by_text = {r["finding_text"]: r for r in rev2["reviews"]}
        assert by_text[f0["text"]]["decision"] == "confirm", by_text
        assert by_text[f1["text"]]["decision"] == "dismiss", by_text
        assert rev2["reviewed_by"] == "Siti PPJK" and rev2["reviewed_at"], rev2
        st, owner2 = req(port, "GET", f"/api/shipments/{sid}")
        assert st == 200
        assert owner2["reviewed_by"] == "Siti PPJK" and owner2["reviewed_at"], owner2
        broker_events = [e for e in owner2["events"] if e["actor"] == "broker"]
        assert any(
            e["message"] == f"Review broker: confirm - {f0['text'][:80]}"
            for e in broker_events
        ), broker_events
        assert any(
            e["message"] == f"Review broker: dismiss - {f1['text'][:80]}"
            for e in broker_events
        ), broker_events

        # Upsert: temuan sama tidak menghasilkan baris ganda.
        st, out = req(
            port,
            "POST",
            f"/api/review/{rtoken}/review",
            dict(base_payload, decision="override", note="Override broker"),
        )
        assert st == 200 and len(out["reviews"]) == 2, out
        assert out["review"]["decision"] == "override", out
        assert len(out["review_history"]) == 3, out
        assert out["review"]["id"] != by_text[f0["text"]]["id"], out
        st, owner3 = req(port, "GET", f"/api/shipments/{sid}")
        assert owner3["reviewed_by"] == "Budi PPJK", owner3
        assert sum(1 for e in owner3["events"] if e["actor"] == "broker") == 3, owner3[
            "events"
        ]

        # review_token tidak boleh bocor ke report/upload; POST report review tetap 404.
        st, report = req(port, "GET", f"/api/report/{share}")
        assert st == 200 and "review_token" not in report, report
        assert "token" not in report and "share_token" not in report, report
        st, upload = req(port, "GET", f"/api/upload/{token}")
        assert st == 200 and "review_token" not in upload, upload
        st, up = req(
            port,
            "POST",
            f"/api/upload/{token}/invoice",
            data=b"COMMERCIAL INVOICE\nInvoice No: INV-REV-1\n",
            headers={"X-Filename": urllib.parse.quote("invoice.txt")},
        )
        assert st == 200 and "review_token" not in up, up
        assert "share_token" not in up and "token" not in up, up
        st, err = req(port, "POST", f"/api/report/{share}/review", base_payload)
        assert st == 404, (st, err)
        st, err = req(port, "POST", f"/api/report/{token}/review", base_payload)
        assert st == 404, (st, err)
        print("REVIEW OK")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        shutil.rmtree(tmp, ignore_errors=True)
    check_review_migration()


def check_review_migration():
    """DB lama tanpa kolom review: init_db menambah kolom, tabel, dan backfill token."""
    import sqlite3

    if BASE not in sys.path:
        sys.path.insert(0, BASE)
    import server

    legacy_dir = tempfile.mkdtemp(prefix="boxbridge_legacy_")
    db_path = os.path.join(legacy_dir, "legacy.db")
    conn = sqlite3.connect(db_path)
    conn.executescript(
        """
        CREATE TABLE shipments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ref TEXT UNIQUE NOT NULL,
            buyer TEXT NOT NULL,
            supplier TEXT DEFAULT '',
            product TEXT NOT NULL,
            hs_code TEXT NOT NULL,
            qty INTEGER NOT NULL DEFAULT 1,
            unit_value REAL NOT NULL DEFAULT 0,
            origin TEXT DEFAULT '',
            destination TEXT DEFAULT '',
            incoterm TEXT DEFAULT '',
            stage INTEGER NOT NULL DEFAULT 0,
            token TEXT UNIQUE NOT NULL,
            share_token TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        INSERT INTO shipments(ref,buyer,product,hs_code,token,share_token,created_at,updated_at)
        VALUES ('BX-LEGACY-1','PT Lama','Produk Lama','3304.99.00','tok-legacy','shr-legacy',
                '2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
        """
    )
    conn.commit()
    conn.close()
    orig = (server.DB_PATH, server.UPLOAD_DIR, server.SEED_DEMO)
    try:
        server.DB_PATH = db_path
        server.UPLOAD_DIR = os.path.join(legacy_dir, "uploads")
        server.SEED_DEMO = False
        server.init_db()
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(shipments)")}
        assert {"review_token", "reviewed_by", "reviewed_at"} <= cols, cols
        row = conn.execute(
            "SELECT review_token, reviewed_by, reviewed_at FROM shipments WHERE ref='BX-LEGACY-1'"
        ).fetchone()
        assert row and row["review_token"], dict(row) if row else None
        idx = [
            r["name"]
            for r in conn.execute("PRAGMA index_list(shipments)")
            if r["unique"]
        ]
        assert idx, idx
        tables = {
            r["name"]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        assert "finding_reviews" in tables, tables
        conn.close()
        print("REVIEW MIGRATION OK")
    finally:
        server.DB_PATH, server.UPLOAD_DIR, server.SEED_DEMO = orig
        shutil.rmtree(legacy_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
