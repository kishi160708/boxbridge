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

        st, meta = req(port, "GET", "/api/meta")
        assert st == 200 and len(meta["stages"]) == 6 and len(meta["rules"]) == 12, meta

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
        st, err = req(port, "POST", f"/api/shipments/{d['id']}/dispatch")
        assert st == 400 and "belum diterima" in err["error"], (st, err)

        # Upload lewat magic link (tanpa login) untuk semua dokumen wajib
        token = d["token"]
        for doc in d["docs"]:
            st, up = req(
                port,
                "POST",
                f"/api/upload/{token}/{doc['doc_key']}",
                data=b"%PDF-1.4 dummy",
                headers={"X-Filename": urllib.parse.quote("dokumen uji.pdf")},
            )
            assert st == 200, (doc, up)
        st, d = req(port, "GET", f"/api/shipments/{d['id']}")
        assert d["readiness"] == 100 and d["issues"] == [], d["issues"]
        assert any(x["filename"] == "dokumen_uji.pdf" for x in d["docs"])
        saved = os.listdir(os.path.join(tmp, "uploads", token))
        assert len(saved) == 7, saved

        # Tahap 0 -> 1 lolos karena dokumen lengkap & tidak ada error audit
        st, d = req(port, "POST", f"/api/shipments/{d['id']}/advance")
        assert st == 200 and d["stage"] == 1, d
        st, d = req(port, "POST", f"/api/shipments/{d['id']}/dispatch")
        assert st == 200 and d["stage"] == 2 and d["stage_name"] == "Permits Filed", d
        st, d = req(port, "POST", f"/api/shipments/{d['id']}/advance")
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
        st, err = req(port, "POST", f"/api/shipments/{d2['id']}/advance")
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

        # Aturan HS membawa status verifikasi + sumber (tidak mengklaim terverifikasi)
        assert up["rule"]["verification_status"] == "unverified", up["rule"]
        assert up["rule"]["source"] and "belum diverifikasi" in up["rule"]["source"], up[
            "rule"
        ]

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
                data=b"dummy",
                headers={"X-Filename": "dokumen.pdf"},
            )
            assert st == 200, (doc, up)
        assert up["readiness"] == 100
        st, err = req(port, "POST", f"/api/shipments/{d4['id']}/dispatch")
        assert st == 400 and "error audit" in err["error"].lower(), (st, err)
        st, err = req(port, "POST", f"/api/shipments/{d4['id']}/advance")
        assert st == 400 and "error audit" in err["error"].lower(), (st, err)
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

        st, meta2 = req(port, "GET", "/api/meta")
        stats2 = meta2["stats"]
        assert stats2["total"] == 4 and stats2["in_transit"] == 1, stats2
        assert stats2["docs_received"] == 19, stats2
        assert stats2["docs_parsed"] == 5, stats2
        assert stats2["discrepancies_caught"] == 6, stats2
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
        text, status = server._extract_text(path)
        assert status == "ocr", (status, text)
        fields = server._parse_doc(text, "invoice")
        # Nominal 9000.00 tidak boleh terbaca sebagai HS code (regresi false positive)
        assert fields["hs_codes"] == ["3304.99.00"] and fields["total"] == 9000.0, fields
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
        assert s1["audit"]["summary"] == {"parsed": 7, "need_ocr": 0, "findings": 0}, (
            s1["audit"]
        )
        assert s1["baseline_minutes"] == 45 and s1["boxbridge_minutes"] == 12, s1
        assert s1["partner"] == "PPJK Contoh (demo)", s1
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


if __name__ == "__main__":
    main()
