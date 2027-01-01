#!/usr/bin/env python3
"""Simulasi Boxbridge: impor barang nyata-ish dari Hangzhou ke Indonesia.

Data 100% simulasi/fiktif (nama PT, supplier, nomor invoice, kapal) tetapi
format, HS code, izin, pelabuhan, dan alur kerja mengikuti data demo aplikasi.
Jalankan dari root repo:

    python -X utf8 app/simulate_hangzhou.py --reset
    python -X utf8 app/simulate_hangzhou.py --reset --serve --port 8791

Atau atur BOXBRIDGE_DB / BOXBRIDGE_UPLOADS sendiri. Script menulis manifest
link (token capability) ke sim/hangzhou-simulation.json untuk dipakai di UI.
"""

import argparse
import json
import os
import shutil
import sys
import textwrap

BASE = os.path.dirname(os.path.abspath(__file__))
if BASE not in sys.path:
    sys.path.insert(0, BASE)
import server  # noqa: E402

ROOT = os.path.abspath(os.path.join(BASE, ".."))
DEFAULT_SIM_DIR = os.path.join(ROOT, "sim")


def _ensure_dirs(db_path, upload_dir):
    os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
    os.makedirs(upload_dir, exist_ok=True)


def _reset_sim(db_path, upload_dir, manifest_path):
    for path in (db_path, db_path + "-wal", db_path + "-shm", manifest_path):
        if os.path.isfile(path):
            os.remove(path)
    if os.path.isdir(upload_dir):
        shutil.rmtree(upload_dir)
    os.makedirs(upload_dir, exist_ok=True)


def _invoice_text(s):
    return (
        "COMMERCIAL INVOICE\n"
        f"Invoice No: {s['invoice_no']}\nInvoice Date: 2026-12-15\n"
        f"Seller: {s['supplier']}\nConsignee: {s['buyer']}\n"
        f"HS Code: {s['hs_code']}\n"
        f"Total Quantity: {s['doc_qty']} PCS\n"
        f"Unit Price: USD {s['unit_value']:.2f}\n"
        f"Total: USD {s['doc_total']:.2f}\n"
        f"Incoterms: {s['incoterm']}\n"
        "Port of Loading: Ningbo, CN\nPort of Discharge: Tanjung Priok, ID\n"
    )


def _doc_text(doc_key, s):
    common = (
        f"Consignee: {s['buyer']}\nSeller: {s['supplier']}\nHS Code: {s['hs_code']}\n"
    )
    if doc_key == "invoice":
        return _invoice_text(s)
    if doc_key == "packing_list":
        return (
            "PACKING LIST\n"
            f"Consignee: {s['buyer']}\nSeller: {s['supplier']}\n"
            f"HS Code: {s['hs_code']}\n"
            f"Total Quantity: {s['qty']} PCS\n"
            f"Gross Weight: {s['gw']} KG\nNet Weight: {s['nw']} KG\n"
            f"Total Packages: {s['pkgs']}\n"
        )
    if doc_key == "bl":
        return (
            "BILL OF LADING\n"
            f"Shipper: {s['supplier']}\nConsignee: {s['buyer']}\n"
            f"HS Code: {s['hs_code']}\n"
            f"Total Quantity: {s['qty']} PCS\n"
            f"Gross Weight: {s['gw']} KG\nTotal Packages: {s['pkgs']}\n"
            "Port of Loading: Ningbo, CN\nPort of Discharge: Tanjung Priok, ID\n"
            f"Vessel: COSCO HANGZHOU {s['vessel']}\n"
        )
    if doc_key == "coo":
        return (
            "CERTIFICATE OF ORIGIN (FORM E)\n"
            + common
            + "Port of Loading: Ningbo, CN\n"
        )
    if doc_key == "api":
        return "IMPORT LICENSE (API-U)\n" + common + f"Importir: {s['buyer']}\n"
    if doc_key.startswith("permit_"):
        permit_name = doc_key.replace("permit_", "").replace("_", " ").upper()
        return (
            f"CERTIFICATE {permit_name}\n"
            + common
            + f"Number: SIM-{permit_name}-{s['ref_suffix']}\n"
        )
    return common


def _make_scanned_pdf(lines):
    try:
        import pymupdf
    except ImportError:
        return None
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


def _store_doc(conn, sid, doc_key, filename, data, actor="factory"):
    row = conn.execute(
        "SELECT * FROM docs WHERE shipment_id=? AND doc_key=?", (sid, doc_key)
    ).fetchone()
    if not row:
        raise KeyError(f"doc_key {doc_key} tidak ada di shipment {sid}")
    version = int(row["version"] or 0) + 1
    folder = os.path.join(server.UPLOAD_DIR, str(sid))
    os.makedirs(folder, exist_ok=True)
    rel = f"{sid}/{doc_key}__v{version}__{filename}"
    with open(os.path.join(server.UPLOAD_DIR, rel), "wb") as fh:
        fh.write(server.encrypt_bytes(data))
    digest = server._sha256(data)
    ts = server.now_iso()
    conn.execute(
        "INSERT INTO document_versions(shipment_id, doc_key, version_no, filename, size, sha256, storage_path, uploaded_by, created_at) "
        "VALUES (?,?,?,?,?,?,?,?,?)",
        (sid, doc_key, version, filename, len(data), digest, rel, actor, ts),
    )
    conn.execute(
        "UPDATE docs SET received=1, requirement_status='required', filename=?, size=?, uploaded_at=?, extract_status='', extract_json=NULL, extract_at=NULL, extract_meta='', version=?, sha256=?, storage_path=? WHERE shipment_id=? AND doc_key=?",
        (filename, len(data), ts, version, digest, rel, sid, doc_key),
    )
    conn.execute("UPDATE shipments SET updated_at=? WHERE id=?", (ts, sid))
    conn.execute(
        "INSERT INTO events(shipment_id, ts, actor, message) VALUES (?,?,?,?)",
        (sid, ts, actor, f"Dokumen diunggah: {row['label']} ({filename})"),
    )
    conn.commit()
    server._extract_doc(conn, sid, doc_key)


def _add_evidence(conn, sid, kind, note, ref):
    stage_map = {"in_transit": 3, "customs": 4, "clearance": 5}
    conn.execute(
        "INSERT INTO shipment_evidence(shipment_id, stage, kind, note, evidence_ref, verified, created_by, created_at) VALUES (?,?,?,?,?,?,?,?)",
        (sid, stage_map[kind], kind, note, ref, 1, "simulation", server.now_iso()),
    )
    conn.commit()


def _add_comment(conn, sid, author, body):
    ts = server.now_iso()
    conn.execute(
        "INSERT INTO comments(org_id, shipment_id, author, body, created_at, updated_at) VALUES ('default',?,?,?,?,?)",
        (sid, author, body, ts, ts),
    )
    conn.commit()


def _add_tracking(conn, sid, provider, ext, event_type, status, occurred_at):
    dedup = server._sha256(f"{provider}:{ext}:{event_type}:{status}:{occurred_at}")
    conn.execute(
        "INSERT OR IGNORE INTO tracking_events(shipment_id, provider, external_id, event_type, status, occurred_at, received_at, payload_json, dedup_hash, verified) "
        "VALUES (?,?,?,?,?,?,?,?,?,0)",
        (
            sid,
            provider,
            ext,
            event_type,
            status,
            occurred_at,
            server.now_iso(),
            json.dumps({"simulation": True}),
            dedup,
        ),
    )
    conn.commit()


SCENARIOS = [
    {
        "key": "A",
        "pilot_id": "SIM-HZ-001",
        "buyer": "PT Surya Nusantara Energi",
        "supplier": "Hangzhou Sunlink New Energy Technology Co., Ltd.",
        "product": "Panel Surya Monokristalin 550Wp (120 pcs)",
        "hs_code": "8541.43.00",
        "qty": 120,
        "unit_value": 142.5,
        "incoterm": "CIF",
        "gw": 2280,
        "nw": 2100,
        "pkgs": 24,
        "vessel": "012S",
        "target_stage": 5,
        "pilot": {
            "partner": "PPJK Sinar Logistik Nusantara (simulasi)",
            "baseline_minutes": 50,
            "boxbridge_minutes": 14,
            "baseline_source": "simulasi stopwatch: 5 shipment sejenis",
            "willingness_to_pay_usd": 250,
            "partner_interest": "pilot",
            "pilot_notes": "Simulasi data pilot - bukan transaksi nyata.",
        },
    },
    {
        "key": "B",
        "pilot_id": "SIM-HZ-002",
        "buyer": "PT Kosmetika Ayu Nusantara",
        "supplier": "Hangzhou Meili Cosmetics Co., Ltd.",
        "product": "Vitamin C Brightening Serum 30ml (2.400 pcs)",
        "hs_code": "3304.99.00",
        "qty": 2400,
        "unit_value": 3.8,
        "incoterm": "FOB",
        "gw": 1120,
        "nw": 980,
        "pkgs": 40,
        "vessel": "048S",
        "target_stage": 3,
        "scanned_invoice": True,
        "comment": (
            "simulation",
            "Invoice hasil scan OCR; cek confidence dan kotak bbox sebelum lanjut.",
        ),
    },
    {
        "key": "C",
        "pilot_id": "SIM-HZ-003",
        "buyer": "PT Elektronika Jaya Mandiri",
        "supplier": "Hangzhou Zhineng Power Technology Co., Ltd.",
        "product": "Battery Pack Li-ion 48V 20Ah (300 pcs)",
        "hs_code": "8507.60.90",
        "qty": 300,
        "unit_value": 22.0,
        "incoterm": "CIF",
        "gw": 1650,
        "nw": 1500,
        "pkgs": 30,
        "vessel": "051S",
        "target_stage": 2,
        "comment": ("simulation", "Menunggu jadwal kapal; berkas izin sudah lengkap."),
    },
    {
        "key": "D",
        "pilot_id": "SIM-HZ-004",
        "buyer": "PT Rasa Timur Nusantara",
        "supplier": "Hangzhou Chaxiang Food Co., Ltd.",
        "product": "Instant Matcha Latte Premix 1kg (500 cartons)",
        "hs_code": "2106.90.99",
        "qty": 500,
        "unit_value": 18.0,
        "incoterm": "FOB",
        "gw": 5600,
        "nw": 5000,
        "pkgs": 500,
        "vessel": "055S",
        "target_stage": 1,
    },
    {
        "key": "E",
        "pilot_id": "SIM-HZ-005",
        "buyer": "PT Merah Putih Medika",
        "supplier": "Hangzhou Aopu Medical Instrument Co., Ltd.",
        "product": "Portable Nebulizer Medis (250 units)",
        "hs_code": "9018.90.90",
        "qty": 250,
        "unit_value": 28.5,
        "incoterm": "CIF",
        "gw": 425,
        "nw": 380,
        "pkgs": 25,
        "vessel": "061S",
        "target_stage": 0,
        "doc_qty": 240,
        "doc_total": 7125.0,
        "skip_docs": ["permit_kemenkes_ak"],
        "leave_rule_unverified": True,
    },
    {
        "key": "F",
        "pilot_id": "SIM-HZ-006",
        "buyer": "PT Langkah Nyaman",
        "supplier": "Hangzhou Kangfu Footwear Co., Ltd.",
        "product": "Sandal EVA Ringan (1.200 pasang)",
        "hs_code": "6403.99.90",
        "qty": 1200,
        "unit_value": 4.25,
        "incoterm": "FOB",
        "gw": 780,
        "nw": 720,
        "pkgs": 60,
        "vessel": "066S",
        "target_stage": 0,
        "partial_docs": ["invoice", "packing_list"],
    },
]


def seed(db_path, upload_dir, manifest_path):
    server.DB_PATH = db_path
    server.UPLOAD_DIR = upload_dir
    server.SEED_DEMO = False
    server.ALLOW_DEMO_RESET = False
    _ensure_dirs(db_path, upload_dir)
    server.init_db()
    manifest = {
        "simulation": "Hangzhou -> Indonesia",
        "note": "Data fiktif realistis. Bukan transaksi nyata.",
        "shipments": [],
    }
    with server.db() as conn:
        # Semua aturan seed dianggap terverifikasi broker SIMULASI kecuali skenario E.
        conn.execute(
            "UPDATE hs_rules SET verification_status='broker-verified', verified_by='PPJK Simulasi (bukan broker nyata)', verified_at=?, source='Simulasi Hangzhou - data fiktif realistis'",
            (server.now_iso(),),
        )
        conn.commit()
        for sc in SCENARIOS:
            sc = dict(sc)
            sc.setdefault("doc_qty", sc["qty"])
            sc.setdefault("invoice_no", f"HZ-SIM-{sc['key']}-INV")
            sc.setdefault("doc_total", round(sc["qty"] * sc["unit_value"], 2))
            sc["ref_suffix"] = sc["key"]
            created = server._create_shipment(
                conn,
                {
                    "buyer": sc["buyer"],
                    "supplier": sc["supplier"],
                    "product": sc["product"],
                    "hs_code": sc["hs_code"],
                    "qty": sc["qty"],
                    "unit_value": sc["unit_value"],
                    "incoterm": sc["incoterm"],
                    "origin": "Ningbo, CN",
                    "destination": "Tanjung Priok, ID",
                    "data_origin": "demo",
                    "org_id": "demo",
                    "pilot_id": sc["pilot_id"],
                },
                actor="simulation",
                role="system_admin",
            )
            sid = created["id"]
            conn.execute(
                "UPDATE shipments SET ref=? WHERE id=?",
                (f"BX-HZ-{sc['key']}-001", sid),
            )
            conn.commit()
            docs = [
                r["doc_key"]
                for r in conn.execute(
                    "SELECT doc_key FROM docs WHERE shipment_id=? ORDER BY rowid",
                    (sid,),
                ).fetchall()
            ]
            if sc.get("leave_rule_unverified"):
                conn.execute(
                    "UPDATE hs_rules SET verification_status='unverified', verified_by='', verified_at='' WHERE hs_code=?",
                    (sc["hs_code"],),
                )
                conn.commit()
            skip = set(sc.get("skip_docs", []))
            if sc.get("partial_docs"):
                upload_keys = [k for k in docs if k in set(sc["partial_docs"])]
            else:
                upload_keys = [k for k in docs if k not in skip]
            for key in upload_keys:
                if key == "invoice" and sc.get("scanned_invoice"):
                    lines = [
                        "COMMERCIAL INVOICE",
                        f"Invoice No: HZ-SIM-{sc['key']}-INV",
                        f"Seller: {sc['supplier']}",
                        f"Consignee: {sc['buyer']}",
                        f"HS Code: {sc['hs_code']}",
                        f"Total Quantity: {sc['qty']} PCS",
                        f"Total: USD {sc['doc_total']:.2f}",
                    ]
                    pdf = _make_scanned_pdf(lines)
                    if pdf:
                        _store_doc(conn, sid, key, "invoice_scan_demo.pdf", pdf)
                    else:
                        _store_doc(
                            conn,
                            sid,
                            key,
                            "invoice.txt",
                            _doc_text(key, sc).encode("utf-8"),
                        )
                else:
                    _store_doc(
                        conn, sid, key, f"{key}.txt", _doc_text(key, sc).encode("utf-8")
                    )
            # Event simulasi
            conn.execute(
                "INSERT INTO events(shipment_id, ts, actor, message) VALUES (?,?,?,?)",
                (
                    sid,
                    server.now_iso(),
                    "simulation",
                    f"Simulasi dibuat: {sc['pilot_id']} · Hangzhou -> Tanjung Priok",
                ),
            )
            conn.commit()
            # Naikkan stage sesuai target.
            target = sc["target_stage"]
            if target >= 1:
                server._advance(conn, sid, actor="simulation", role="system_admin")
            if target >= 2:
                server._dispatch(conn, sid, actor="simulation", role="system_admin")
            if target >= 3:
                server._advance(conn, sid, actor="simulation", role="system_admin")
            if target >= 4:
                _add_evidence(
                    conn,
                    sid,
                    "customs",
                    "SPPB/PIB simulasi terverifikasi",
                    f"SPPB-SIM-{sc['key']}",
                )
                server._advance(conn, sid, actor="simulation", role="system_admin")
            if target >= 5:
                _add_evidence(
                    conn,
                    sid,
                    "clearance",
                    "Dokumen pelepasan simulasi",
                    f"REL-SIM-{sc['key']}",
                )
                server._advance(conn, sid, actor="simulation", role="system_admin")
            if sc.get("pilot"):
                server._set_pilot(conn, sid, sc["pilot"])
            if sc.get("comment"):
                _add_comment(conn, sid, sc["comment"][0], sc["comment"][1])
            if sc["key"] == "B":
                _add_tracking(
                    conn,
                    sid,
                    "simulasi-carrier",
                    "COSU-SIM-002",
                    "vessel_departed",
                    "in_transit",
                    "2026-12-18T08:00:00Z",
                )
            detail = server._detail(conn, sid)
            manifest["shipments"].append(
                {
                    "key": sc["key"],
                    "id": sid,
                    "ref": detail["ref"],
                    "pilot_id": sc["pilot_id"],
                    "buyer": sc["buyer"],
                    "supplier": sc["supplier"],
                    "product": sc["product"],
                    "hs_code": sc["hs_code"],
                    "stage": detail["stage"],
                    "stage_name": detail["stage_name"],
                    "compliance": detail["compliance"]["decision"],
                    "blockers": [b["code"] for b in detail["compliance"]["blockers"]],
                    "token": created["token"],
                    "share_token": created["share_token"],
                    "review_token": created["review_token"],
                    "upload_url": f"/#/upload/{created['token']}",
                    "report_url": f"/#/report/{created['share_token']}",
                    "review_url": f"/#/review/{created['review_token']}",
                }
            )
    os.makedirs(os.path.dirname(os.path.abspath(manifest_path)), exist_ok=True)
    with open(manifest_path, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=2)
    return manifest


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Seed simulasi impor Hangzhou -> Indonesia ke Boxbridge."
    )
    ap.add_argument(
        "--db",
        default=os.environ.get(
            "BOXBRIDGE_DB", os.path.join(DEFAULT_SIM_DIR, "hangzhou.db")
        ),
    )
    ap.add_argument(
        "--uploads",
        default=os.environ.get(
            "BOXBRIDGE_UPLOADS", os.path.join(DEFAULT_SIM_DIR, "uploads")
        ),
    )
    ap.add_argument("--manifest", default="")
    ap.add_argument("--reset", action="store_true")
    ap.add_argument("--serve", action="store_true")
    ap.add_argument(
        "--port", type=int, default=int(os.environ.get("BOXBRIDGE_PORT", "8791"))
    )
    args = ap.parse_args(argv)
    manifest_path = args.manifest or os.path.join(
        os.path.dirname(os.path.abspath(args.db)), "hangzhou-simulation.json"
    )
    if args.reset:
        _reset_sim(args.db, args.uploads, manifest_path)
    manifest = seed(args.db, args.uploads, manifest_path)
    print("SIMULASI HANGZHOU SIAP")
    print(f"DB: {args.db}\nUploads: {args.uploads}\nManifest: {manifest_path}")
    for s in manifest["shipments"]:
        print(
            f"- {s['key']} [{s['stage_name']}] {s['hs_code']} {s['product']} | {s['compliance']} {s['blockers']}"
        )
    if args.serve:
        server.DEMO_ENABLED = True
        server.SEED_DEMO = False
        print(f"Buka http://127.0.0.1:{args.port} (mode development, data_origin=demo)")
        server.serve(port=args.port)
    return 0


if __name__ == "__main__":
    sys.exit(main())
