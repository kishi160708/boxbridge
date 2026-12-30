"""Boxbridge MVP - pre-shipment compliance & milestone tracker.

Zero-dependency prototype: Python stdlib + SQLite + static frontend.
Run:  python server.py     (http://127.0.0.1:8791)
"""

import collections
import csv
import io
import ssl
import json
import os
import random
import re
import secrets
import shutil
import sqlite3
import textwrap
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlparse

BASE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("BOXBRIDGE_DB", os.path.join(BASE, "boxbridge.db"))
UPLOAD_DIR = os.environ.get("BOXBRIDGE_UPLOADS", os.path.join(BASE, "uploads"))
STATIC_DIR = os.path.join(BASE, "static")
SEED_ASSETS_DIR = os.path.join(BASE, "seed_assets")
SEED_DEMO = os.environ.get("BOXBRIDGE_DEMO", "1") == "1"
MAX_UPLOAD = 10 * 1024 * 1024
RATE_LIMIT = int(os.environ.get("BOXBRIDGE_RATE_LIMIT", "60"))
RATE_WINDOW = 60.0
_rate_state = {}
_rate_lock = threading.Lock()
OWNER_TOKEN = os.environ.get("BOXBRIDGE_OWNER_TOKEN")
DEFAULT_RULE_SOURCE = "docs/research/indonesia-import-compliance.md - contoh aturan awal, belum diverifikasi broker/PPJK"

STAGES = [
    "Pre-Check",
    "Documents Verified",
    "Permits Filed",
    "In Transit",
    "Customs & Duties",
    "Released",
]

# Referensi awal (bukan pengganti keputusan broker). Verifikasi ulang ke broker LARTAS.
HS_RULES = [
    (
        "3304.10.00",
        "Lip make-up preparations",
        "Kosmetik",
        ["BPOM-NA", "HALAL"],
        "Wajib notifikasi BPOM per SKU; label Bahasa Indonesia & komposisi.",
    ),
    (
        "3304.99.00",
        "Other beauty / skincare preparations",
        "Kosmetik",
        ["BPOM-NA", "HALAL"],
        "Krim/serum/toner: notifikasi BPOM, klaim halal bertahap.",
    ),
    (
        "3401.30.00",
        "Skin washing products (facial wash)",
        "Kosmetik",
        ["BPOM-NA", "HALAL"],
        "Notifikasi BPOM; cek kandungan aktif bila klaim khusus.",
    ),
    (
        "2106.90.99",
        "Other food preparations",
        "Pangan Olahan",
        ["BPOM-ML", "HALAL", "KARANTINA"],
        "Pangan olahan impor: izin edar ML, halal, karantina.",
    ),
    (
        "1904.10.00",
        "Prepared cereals (sereal)",
        "Pangan Olahan",
        ["BPOM-ML", "HALAL", "KARANTINA"],
        "Izin edar ML + label gizi Bahasa Indonesia.",
    ),
    (
        "9018.90.90",
        "Other medical instruments & appliances",
        "Alat Kesehatan",
        ["KEMENKES-AK"],
        "Izin edar alkes Kemenkes; cek kelas risiko.",
    ),
    (
        "9019.10.00",
        "Massage apparatus",
        "Alat Kesehatan",
        ["KEMENKES-AK"],
        "Izin edar alkes; cek klaim terapi.",
    ),
    (
        "8507.60.90",
        "Lithium-ion accumulators (baterai)",
        "Elektronik",
        ["SNI", "LARTAS"],
        "SNI baterai + persetujuan impor LARTAS.",
    ),
    (
        "8544.42.99",
        "Electric conductors with connectors (kabel)",
        "Elektronik",
        ["SNI", "LARTAS"],
        "SNI kabel + persetujuan impor.",
    ),
    (
        "7214.20.00",
        "Bars & rods of iron or non-alloy steel",
        "Material",
        ["SNI", "LARTAS"],
        "SNI baja + persetujuan impor.",
    ),
    (
        "6403.99.90",
        "Footwear with leather uppers",
        "Alas Kaki",
        ["SNI"],
        "Cek ketentuan SNI sepatu kulit.",
    ),
    (
        "8541.43.00",
        "Photovoltaic cells assembled in modules (panel surya)",
        "Energi",
        ["SNI", "LARTAS"],
        "SNI panel surya + persetujuan impor.",
    ),
]

BASE_DOCS = [
    ("invoice", "Commercial Invoice"),
    ("packing_list", "Packing List"),
    ("bl", "Bill of Lading / Air Waybill"),
    ("coo", "Certificate of Origin (Form E)"),
    ("api", "Import License (API-U)"),
]

PERMIT_DOCS = {
    "BPOM-NA": ("Notifikasi BPOM (NA)", "Notifikasi kosmetik (na)"),
    "BPOM-ML": ("Izin Edar BPOM (ML)", "Izin edar pangan olahan"),
    "KEMENKES-AK": ("Izin Edar Alkes (Kemenkes)", "Izin edar alat kesehatan"),
    "SNI": ("Sertifikat SNI / SPPT-SNI", "Sertifikat standar nasional"),
    "HALAL": ("Sertifikat Halal BPJPH", "Sertifikat halal"),
    "KARANTINA": ("Sertifikat Karantina", "Karantina pertanian/ikan"),
    "LARTAS": ("Persetujuan Impor (PI) / LARTAS", "Persetujuan impor barang terbatas"),
}


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def db():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    with db() as conn:
        conn.executescript(
            textwrap.dedent("""
            CREATE TABLE IF NOT EXISTS hs_rules (
                hs_code TEXT PRIMARY KEY,
                description TEXT NOT NULL,
                category TEXT NOT NULL,
                permits TEXT NOT NULL,
                notes TEXT DEFAULT '',
                verification_status TEXT NOT NULL DEFAULT 'unverified',
                verified_by TEXT DEFAULT '',
                verified_at TEXT DEFAULT '',
                source TEXT DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS shipments (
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
                review_token TEXT UNIQUE,
                reviewed_by TEXT DEFAULT '',
                reviewed_at TEXT DEFAULT '',
                partner TEXT DEFAULT '',
                baseline_minutes REAL,
                boxbridge_minutes REAL,
                baseline_source TEXT DEFAULT '',
                willingness_to_pay_usd REAL,
                partner_interest TEXT DEFAULT '',
                pilot_notes TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS docs (
                shipment_id INTEGER NOT NULL REFERENCES shipments(id) ON DELETE CASCADE,
                doc_key TEXT NOT NULL,
                label TEXT NOT NULL,
                required INTEGER NOT NULL DEFAULT 1,
                received INTEGER NOT NULL DEFAULT 0,
                filename TEXT,
                size INTEGER,
                uploaded_at TEXT,
                extract_status TEXT DEFAULT '',
                extract_json TEXT,
                extract_at TEXT,
                PRIMARY KEY (shipment_id, doc_key)
            );
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                shipment_id INTEGER NOT NULL REFERENCES shipments(id) ON DELETE CASCADE,
                ts TEXT NOT NULL,
                actor TEXT NOT NULL,
                message TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS finding_reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                shipment_id INTEGER NOT NULL REFERENCES shipments(id) ON DELETE CASCADE,
                finding_text TEXT NOT NULL,
                level TEXT NOT NULL,
                doc_key TEXT DEFAULT '',
                decision TEXT NOT NULL CHECK(decision IN ('confirm','dismiss','override')),
                note TEXT DEFAULT '',
                reviewer TEXT NOT NULL,
                ts TEXT NOT NULL,
                UNIQUE(shipment_id, finding_text)
            );
        """)
        )
        # Migrasi ringan untuk DB lama yang belum punya kolom ekstraksi dokumen.
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(docs)")}
        ship_cols = {r["name"] for r in conn.execute("PRAGMA table_info(shipments)")}
        for col, ddl in (
            ("share_token", "TEXT"),
            ("review_token", "TEXT"),
            ("reviewed_by", "TEXT DEFAULT ''"),
            ("reviewed_at", "TEXT DEFAULT ''"),
            ("partner", "TEXT DEFAULT ''"),
            ("baseline_minutes", "REAL"),
            ("boxbridge_minutes", "REAL"),
            ("baseline_source", "TEXT DEFAULT ''"),
            ("willingness_to_pay_usd", "REAL"),
            ("partner_interest", "TEXT DEFAULT ''"),
            ("pilot_notes", "TEXT DEFAULT ''"),
        ):
            if col not in ship_cols:
                conn.execute(f"ALTER TABLE shipments ADD COLUMN {col} {ddl}")
        for r in conn.execute(
            "SELECT id FROM shipments WHERE share_token IS NULL OR share_token=''"
        ).fetchall():
            conn.execute(
                "UPDATE shipments SET share_token=? WHERE id=?",
                (secrets.token_urlsafe(9), r["id"]),
            )
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_shipments_review_token "
            "ON shipments(review_token)"
        )
        for r in conn.execute(
            "SELECT id FROM shipments WHERE review_token IS NULL OR review_token=''"
        ).fetchall():
            conn.execute(
                "UPDATE shipments SET review_token=? WHERE id=?",
                (secrets.token_urlsafe(9), r["id"]),
            )
        conn.commit()
        for col, ddl in (
            ("extract_status", "TEXT DEFAULT ''"),
            ("extract_json", "TEXT"),
            ("extract_at", "TEXT"),
        ):
            if col not in cols:
                conn.execute(f"ALTER TABLE docs ADD COLUMN {col} {ddl}")
        rule_cols = {r["name"] for r in conn.execute("PRAGMA table_info(hs_rules)")}
        for col, ddl in (
            ("verification_status", "TEXT NOT NULL DEFAULT 'unverified'"),
            ("verified_by", "TEXT DEFAULT ''"),
            ("verified_at", "TEXT DEFAULT ''"),
            ("source", "TEXT DEFAULT ''"),
        ):
            if col not in rule_cols:
                conn.execute(f"ALTER TABLE hs_rules ADD COLUMN {col} {ddl}")
        conn.execute(
            "UPDATE hs_rules SET source=? WHERE source IS NULL OR source=''",
            (DEFAULT_RULE_SOURCE,),
        )
        conn.execute(
            "UPDATE hs_rules SET verification_status='unverified' "
            "WHERE verification_status IS NULL OR verification_status=''"
        )
        for row in HS_RULES:
            conn.execute(
                "INSERT OR IGNORE INTO hs_rules(hs_code, description, category, permits, notes, verification_status, source) "
                "VALUES (?,?,?,?,?,?,?)",
                (
                    row[0],
                    row[1],
                    row[2],
                    json.dumps(row[3]),
                    row[4],
                    "unverified",
                    DEFAULT_RULE_SOURCE,
                ),
            )
        if (
            SEED_DEMO
            and conn.execute("SELECT COUNT(*) FROM shipments").fetchone()[0] == 0
        ):
            _seed_demo(conn)


def _demo_doc_text(doc_key, buyer, hs, qty, total, gross_weight=950):
    if doc_key == "invoice":
        return (
            "COMMERCIAL INVOICE\nInvoice No: INV-DEMO-49281\n"
            "Seller: Shenzhen Solartech Co.\n"
            f"Consignee: {buyer}\nHS Code: {hs}\n"
            f"Total Quantity: {qty} PCS\nTotal: USD {total:.2f}\n"
        )
    if doc_key == "packing_list":
        return (
            "PACKING LIST\n"
            f"Consignee: {buyer}\nHS Code: {hs}\n"
            f"Total Quantity: {qty} PCS\nGross Weight: {gross_weight:g} KG\n"
        )
    return f"{doc_key.upper()} (CONTOH DEMO)\nConsignee: {buyer}\nHS Code: {hs}\n"


def _seed_demo(conn):
    s1 = _create_shipment(
        conn,
        {
            "buyer": "PT Sinar Nusantara",
            "supplier": "Shenzhen Solartech Co.",
            "product": "Monocrystalline Solar Panels 550W (100 pcs)",
            "hs_code": "8541.43.00",
            "qty": 100,
            "unit_value": 180,
            "origin": "Shenzhen, CN",
            "destination": "Tanjung Priok, ID",
            "incoterm": "CIF",
        },
        actor="demo",
    )
    folder = os.path.join(UPLOAD_DIR, s1["token"])
    os.makedirs(folder, exist_ok=True)
    for key, _label, _required in _required_docs(_get_rule(conn, "8541.43.00")):
        raw = _demo_doc_text(
            key, "PT Sinar Nusantara", "8541.43.00", 100, 18000.0
        ).encode("utf-8")
        filename = f"{key}_demo.txt"
        with open(os.path.join(folder, f"{key}__{filename}"), "wb") as fh:
            fh.write(raw)
        _set_doc(conn, s1["id"], key, filename, len(raw), actor="demo")
    _advance(conn, s1["id"], actor="demo")
    _set_pilot(
        conn,
        s1["id"],
        {
            "partner": "PPJK Contoh (demo)",
            "baseline_minutes": 45,
            "boxbridge_minutes": 12,
            "baseline_source": "Estimasi demo - ganti dengan data pilot nyata",
            "willingness_to_pay_usd": 200,
            "partner_interest": "pilot",
            "pilot_notes": "Data contoh seed demo.",
        },
    )
    s2 = _create_shipment(
        conn,
        {
            "buyer": "PT Sinar Nusantara",
            "supplier": "Guangzhou Beauty Lab",
            "product": "Vitamin C Serum 30ml (2.000 pcs)",
            "hs_code": "3304.99.00",
            "qty": 2000,
            "unit_value": 4.5,
            "origin": "Guangzhou, CN",
            "destination": "Tanjung Priok, ID",
            "incoterm": "FOB",
        },
        actor="demo",
    )
    # Shipment 2: invoice hasil scan (OCR) + packing list yang cocok, sengaja
    # qty invoice 1800 PCS vs shipment/packing list 2000 PCS agar temuan tampil.
    folder2 = os.path.join(UPLOAD_DIR, s2["token"])
    os.makedirs(folder2, exist_ok=True)
    scan_src = os.path.join(SEED_ASSETS_DIR, "invoice_scan_demo.pdf")
    scan_name = "invoice_demo_scan.pdf"
    shutil.copyfile(scan_src, os.path.join(folder2, f"invoice__{scan_name}"))
    _set_doc(
        conn,
        s2["id"],
        "invoice",
        scan_name,
        os.path.getsize(scan_src),
        actor="demo",
    )
    pl_raw = _demo_doc_text(
        "packing_list",
        "PT Sinar Nusantara",
        "3304.99.00",
        2000,
        9000.0,
        gross_weight=420,
    ).encode("utf-8")
    pl_name = "packing_list_demo.txt"
    with open(os.path.join(folder2, f"packing_list__{pl_name}"), "wb") as fh:
        fh.write(pl_raw)
    _set_doc(conn, s2["id"], "packing_list", pl_name, len(pl_raw), actor="demo")


def _get_rule(conn, hs_code):
    row = conn.execute("SELECT * FROM hs_rules WHERE hs_code=?", (hs_code,)).fetchone()
    if not row:
        return None
    rule = dict(row)
    rule["permits"] = json.loads(rule["permits"])
    return rule


def _required_docs(rule):
    docs = [(k, label, 1) for k, label in BASE_DOCS]
    if rule:
        for permit in rule["permits"]:
            if permit in PERMIT_DOCS:
                label = PERMIT_DOCS[permit][0]
                key = "permit_" + permit.lower().replace("-", "_")
                docs.append((key, label, 1))
    return docs


def _new_ref(conn):
    while True:
        ref = f"BX-{random.randint(10000, 99999)}-ID"
        if not conn.execute("SELECT 1 FROM shipments WHERE ref=?", (ref,)).fetchone():
            return ref


def _event(conn, sid, actor, message):
    conn.execute(
        "INSERT INTO events(shipment_id, ts, actor, message) VALUES (?,?,?,?)",
        (sid, now_iso(), actor, message),
    )


def _create_shipment(conn, data, actor="buyer"):
    hs = re.sub(r"\s+", "", str(data.get("hs_code", "")))
    if not re.fullmatch(r"\d{4}\.\d{2}\.\d{2}", hs):
        raise ValueError("Format HS code harus 8 digit: 1234.56.78")
    buyer = str(data.get("buyer", "")).strip()
    product = str(data.get("product", "")).strip()
    if not buyer or not product:
        raise ValueError("Buyer dan produk wajib diisi.")
    try:
        qty = max(1, int(data.get("qty") or 1))
        unit_value = max(0.0, float(data.get("unit_value") or 0))
    except (TypeError, ValueError):
        raise ValueError("Qty / nilai unit tidak valid.")
    rule = _get_rule(conn, hs)
    ref = _new_ref(conn)
    token = secrets.token_urlsafe(9)
    share_token = secrets.token_urlsafe(9)
    review_token = secrets.token_urlsafe(9)
    ts = now_iso()
    cur = conn.execute(
        """INSERT INTO shipments(ref, buyer, supplier, product, hs_code, qty, unit_value,
           origin, destination, incoterm, stage, token, share_token, review_token, created_at, updated_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,0,?,?,?,?,?)""",
        (
            ref,
            buyer,
            str(data.get("supplier", "")).strip(),
            product,
            hs,
            qty,
            unit_value,
            str(data.get("origin", "")).strip(),
            str(data.get("destination", "")).strip(),
            str(data.get("incoterm", "")).strip().upper(),
            token,
            share_token,
            review_token,
            ts,
            ts,
        ),
    )
    sid = cur.lastrowid
    for key, label, required in _required_docs(rule):
        conn.execute(
            "INSERT INTO docs(shipment_id, doc_key, label, required) VALUES (?,?,?,?)",
            (sid, key, label, required),
        )
    permits = ", ".join(rule["permits"]) if rule else "HS belum dikenali"
    issues = _issues(conn, sid)
    _event(
        conn,
        sid,
        actor,
        f"Shipment dibuat · pre-check HS {hs}: {len(issues)} temuan · izin: {permits}",
    )
    conn.commit()
    return {"id": sid, "ref": ref, "token": token, "review_token": review_token}


# ---------- Audit dokumen: ekstraksi teks/OCR + rekonsiliasi deterministik ----------
EXTRACT_MAX_CHARS = 20000
OCR_MAX_PAGES = 3
OCR_DPI = 160
OCR_MIN_TEXT = 30
_OCR_ENGINE = None
_OCR_LOCK = threading.Lock()
# Lookaround (bukan \b) agar HS code tetap terbaca setelah karakter Mandarin.
# Wajib 8 digit (4.2.2) supaya nominal uang seperti 9000.00 tidak dianggap HS code.
HS_RE = re.compile(r"(?<!\d)(\d{4}\.\d{2}\.\d{2})(?!\d)")
HS_LABEL_RE = re.compile(
    r"(?:hs\s*(?:code|no\.?|编码)?|海关编码|商品编码|税则号列)\s*[:：#]?\s*"
    r"(?<!\d)(\d{4}\.\d{2}(?:\.\d{2})?)(?!\d)",
    re.I,
)
INV_RE = re.compile(
    r"(?:invoice\s*(?:no\.?|number|#)|inv\s*(?:no\.?|#)|nomor\s+invoice|"
    r"发票号码|发票号|发票编号|单据编号)\s*[:：#]?\s*([A-Za-z0-9][A-Za-z0-9\-/.]{2,30})",
    re.I,
)
CONSIGNEE_RE = re.compile(
    r"(?:consignee|sold\s+to|bill\s+to|buyer|penerima|importir|"
    r"收货人|收货单位|买方|进口商)\s*\)?\s*[:：]\s*(.{3,70})",
    re.I,
)
SELLER_RE = re.compile(
    r"(?:seller|shipper|exporter|supplier|penjual|"
    r"卖方|发货人|供货商|供应商|出口商)\s*[:：]\s*(.{3,70})",
    re.I,
)
TOTAL_RE = re.compile(
    r"(?:grand\s+total(?:\s+amount)?|total\s+(?:amount|invoice|value|nilai)|total|"
    r"价税合计|合计金额|总金额|总价|总额|合计(?!数量|件数|箱数|重量|毛重|净重))\s*[:：]?\s*"
    r"(USD|US\$|IDR|CNY|RMB|EUR|¥|￥|\$)?\s*([\d][\d.,]*)",
    re.I,
)
QTY_RE = re.compile(
    r"(?:total\s+(?:qty|quantity)|qty|quantity|jumlah|total\s+cartons|total\s+packages|"
    r"总数量|合计数量|数量|总件数|件数|总箱数|箱数|总数)\s*[:：]?\s*([\d][\d.,]*)\s*"
    r"(pcs|cartons|ctns|units|packages|kg|kgs|个|件|支|瓶|只|套|台|双|片|粒|盒)?",
    re.I,
)
GW_RE = re.compile(
    r"(?:gross\s+weight|g\.?\s*w\.?|berat\s+kotor|毛重|总毛重)\s*(?:[(（][^)）]*[)）])?\s*[:：]?\s*"
    r"([\d][\d.,]*)\s*(kg|kgs|千克|公斤)?",
    re.I,
)
# Label wajib sebelum angka agar nominal uang tidak terbaca sebagai jumlah kemasan.
PKG_RE = re.compile(
    r"(?:total\s+|jumlah\s+|总)?(?:number\s+of\s+)?"
    r"(?:packages?|cartons?|ctns?|pallets?|koli|箱数|件数|包装件数)"
    r"\s*(?:qty|quantity|count)?\s*(?:[(（][^)）]*[)）])?\s*[:：]?\s*([\d][\d.,]*)",
    re.I,
)
NW_RE = re.compile(
    r"(?:net\s+weight|n\.?\s*w\.?|berat\s+bersih|净重)\s*(?:[(（][^)）]*[)）])?\s*[:：]?\s*"
    r"([\d][\d.,]*)\s*(kg|kgs|千克|公斤)?",
    re.I,
)
POL_RE = re.compile(
    r"(?:port\s+of\s+loading|loading\s+port|(?<![a-z])pol(?![a-z])|pelabuhan\s+muat|"
    r"起运港|装运港)\s*[:：]?\s*([^\n]{2,70})",
    re.I,
)
POD_RE = re.compile(
    r"(?:port\s+of\s+discharge|discharge\s+port|destination\s+port|(?<![a-z])pod(?![a-z])|"
    r"pelabuhan\s+bongkar|目的港|卸货港)\s*[:：]?\s*([^\n]{2,70})",
    re.I,
)
VESSEL_RE = re.compile(
    r"(?:vessel(?:\s+name)?|nama\s+kapal|kapal(?:\s+nama)?|船名)\s*[:：]?\s*([^\n]{2,70})",
    re.I,
)
INCOTERM_RE = re.compile(
    r"(?:incoterms?|trade\s+term|贸易术语|成交方式)\s*[:：]?\s*(FOB|CIF|FCA|EXW|DDP)(?![A-Za-z])",
    re.I,
)
INCOTERM_BARE_RE = re.compile(r"(?<![A-Za-z])(FOB|CIF|FCA|EXW|DDP)(?![A-Za-z])")
TEXT_EXTS = (".txt", ".csv", ".md", ".json")
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp")
QTY_UNITS = {
    "",
    "pcs",
    "units",
    "unit",
    "个",
    "件",
    "支",
    "瓶",
    "只",
    "套",
    "台",
    "双",
    "片",
    "粒",
    "盒",
}
PARSED_STATUSES = ("ok", "ocr")


def _doc_parsed(status):
    return status in PARSED_STATUSES


def _num(raw):
    raw = (raw or "").strip().rstrip(".,")
    if "," in raw and "." in raw:
        s = (
            raw.replace(",", "")
            if raw.rfind(".") > raw.rfind(",")
            else raw.replace(".", "").replace(",", ".")
        )
    elif "," in raw:
        parts = raw.split(",")
        s = (
            raw.replace(",", "")
            if len(parts) > 1 and len(parts[-1]) == 3
            else raw.replace(",", ".")
        )
    else:
        s = raw
    try:
        return float(s)
    except ValueError:
        return None


def _ocr_engine():
    global _OCR_ENGINE
    if _OCR_ENGINE is None:
        from rapidocr_onnxruntime import RapidOCR

        _OCR_ENGINE = RapidOCR()
    return _OCR_ENGINE


def _ocr_png_bytes(data):
    """OCR byte gambar dengan RapidOCR lokal; '' bila OCR tidak tersedia/gagal."""
    if not data:
        return ""
    try:
        with _OCR_LOCK:
            res, _ = _ocr_engine()(data)
    except Exception:
        return ""
    lines = []
    for item in res or []:
        if isinstance(item, (list, tuple)) and len(item) >= 2:
            txt = str(item[1]).strip()
            if txt:
                lines.append(txt)
    return "\n".join(lines)


def _ocr_file(path):
    try:
        with open(path, "rb") as fh:
            data = fh.read()
    except OSError:
        return ""
    return _ocr_png_bytes(data)


def _ocr_pdf(path):
    try:
        import pymupdf

        parts = []
        with pymupdf.open(path) as pdf:
            for i, page in enumerate(pdf):
                if i >= OCR_MAX_PAGES:
                    break
                pix = page.get_pixmap(dpi=OCR_DPI)
                part = _ocr_png_bytes(pix.tobytes("png"))
                if part:
                    parts.append(part)
        return "\n".join(parts).strip()
    except Exception:
        return ""


def _decode_text(raw):
    for enc in ("utf-8-sig", "gb18030"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="ignore")


def _extract_text(path):
    """Ambil teks dari PDF digital/gambar (OCR lokal) atau file teks.
    Status: ok (teks), ocr (hasil OCR), scanned (tak terbaca), failed, unsupported."""
    ext = os.path.splitext(path)[1].lower()
    if ext == ".pdf":
        text = None
        try:
            import pymupdf

            with pymupdf.open(path) as pdf:
                text = "\n".join(page.get_text() for page in pdf)
        except Exception:
            text = None
        if text is None or len(text.strip()) < OCR_MIN_TEXT:
            try:
                from pypdf import PdfReader

                alt = "\n".join(
                    (pg.extract_text() or "") for pg in PdfReader(path).pages
                )
                if alt.strip():
                    text = alt
            except Exception:
                pass
        raw_text = text
        text = (text or "").strip()
        if len(text) >= OCR_MIN_TEXT:
            return text[:EXTRACT_MAX_CHARS], "ok"
        ocr_text = _ocr_pdf(path)
        if len(ocr_text) >= OCR_MIN_TEXT:
            return ocr_text[:EXTRACT_MAX_CHARS], "ocr"
        return "", "failed" if raw_text is None else "scanned"
    if ext in TEXT_EXTS:
        try:
            with open(path, "rb") as fh:
                raw = fh.read(EXTRACT_MAX_CHARS * 4)
        except OSError:
            return "", "failed"
        text = _decode_text(raw).strip()
        return (text[:EXTRACT_MAX_CHARS], "ok") if text else ("", "scanned")
    if ext in IMAGE_EXTS:
        ocr_text = _ocr_file(path).strip()
        if len(ocr_text) >= OCR_MIN_TEXT:
            return ocr_text[:EXTRACT_MAX_CHARS], "ocr"
        return "", "scanned"
    return "", "unsupported"


def _parse_doc(text, doc_key):
    flat = re.sub(r"[ \t]+", " ", text)
    out = {"doc_type": doc_key}
    m = INV_RE.search(flat)
    if m:
        out["invoice_no"] = m.group(1)[:40]
    m = CONSIGNEE_RE.search(flat)
    if m:
        out["consignee"] = m.group(1).strip(" .,;")[:70]
    m = SELLER_RE.search(flat)
    if m:
        out["seller"] = m.group(1).strip(" .,;")[:70]
    codes = []
    for code in HS_RE.findall(flat):
        if code not in codes:
            codes.append(code)
    for m in HS_LABEL_RE.finditer(flat):
        code = m.group(1)
        if any(code == x or x.startswith(code) or code.startswith(x) for x in codes):
            continue
        codes.append(code)
    if codes:
        out["hs_codes"] = codes[:12]
    m = TOTAL_RE.search(flat)
    if m:
        amount = _num(m.group(2))
        if amount is not None:
            out["total"] = amount
            cur = (m.group(1) or "USD").upper()
            if cur in ("$", "US$"):
                cur = "USD"
            elif cur in ("¥", "￥", "RMB"):
                cur = "CNY"
            out["currency"] = cur
    m = QTY_RE.search(flat)
    if m:
        qty = _num(m.group(1))
        if qty is not None:
            out["qty"] = qty
            out["qty_unit"] = (m.group(2) or "").lower()
    m = GW_RE.search(flat)
    if m:
        weight = _num(m.group(1))
        if weight is not None:
            out["gross_weight_kg"] = weight
    m = PKG_RE.search(flat)
    if m:
        packages = _num(m.group(1))
        if packages is not None:
            out["packages"] = packages
    m = NW_RE.search(flat)
    if m:
        net_weight = _num(m.group(1))
        if net_weight is not None:
            out["net_weight_kg"] = net_weight
    m = POL_RE.search(flat)
    if m:
        value = m.group(1).strip(" .,;:")
        if value:
            out["port_of_loading"] = value[:70]
    m = POD_RE.search(flat)
    if m:
        value = m.group(1).strip(" .,;:")
        if value:
            out["port_of_discharge"] = value[:70]
    m = VESSEL_RE.search(flat)
    if m:
        value = m.group(1).strip(" .,;:")
        if value:
            out["vessel"] = value[:70]
    m = INCOTERM_RE.search(flat) or INCOTERM_BARE_RE.search(flat)
    if m:
        out["incoterm"] = m.group(1).upper()
    return out


def _extract_doc(conn, sid, doc_key):
    """Jalankan ekstraksi untuk satu dokumen yang sudah diunggah; simpan status + field JSON."""
    s = conn.execute("SELECT token FROM shipments WHERE id=?", (sid,)).fetchone()
    d = conn.execute(
        "SELECT filename, received FROM docs WHERE shipment_id=? AND doc_key=?",
        (sid, doc_key),
    ).fetchone()
    if not s or not d or not d["received"] or not d["filename"]:
        return None
    path = os.path.join(UPLOAD_DIR, s["token"], f"{doc_key}__{d['filename']}")
    ts = now_iso()
    if not os.path.isfile(path):
        conn.execute(
            "UPDATE docs SET extract_status=?, extract_at=?, extract_json=NULL WHERE shipment_id=? AND doc_key=?",
            ("missing", ts, sid, doc_key),
        )
        conn.commit()
        return "missing"
    text, status = _extract_text(path)
    fields = _parse_doc(text, doc_key) if _doc_parsed(status) else {}
    conn.execute(
        "UPDATE docs SET extract_status=?, extract_at=?, extract_json=? WHERE shipment_id=? AND doc_key=?",
        (
            status,
            ts,
            json.dumps(fields, ensure_ascii=False) if fields else None,
            sid,
            doc_key,
        ),
    )
    conn.commit()
    return status


def _name_matches(doc_name, buyer):
    words_a = {
        w for w in re.findall(r"[a-z0-9]+", (doc_name or "").lower()) if len(w) >= 3
    }
    words_b = {
        w for w in re.findall(r"[a-z0-9]+", (buyer or "").lower()) if len(w) >= 3
    }
    if not words_a or not words_b:
        return None
    return bool(words_a & words_b)


PORT_STOP_WORDS = frozenset(
    {"port", "of", "pelabuhan", "muat", "bongkar", "cn", "id", "china", "indonesia"}
)
COMPANY_STOP_WORDS = frozenset(
    {
        "pt",
        "cv",
        "co",
        "ltd",
        "limited",
        "inc",
        "llc",
        "company",
        "group",
        "trading",
        "corp",
        "corporation",
    }
)


CJK_RUN_RE = re.compile(r"[\u4e00-\u9fff]+")


def _tokens(value, stop_words=frozenset()):
    text = (value or "").lower()
    toks = {
        w for w in re.findall(r"[^\W_]+", text) if len(w) >= 3 and w not in stop_words
    }
    # Nama Mandarin tidak dipisah spasi: pakai run utuh + bigram agar
    # pelabuhan 2 karakter (mis. 深圳) dan perusahaan tetap bisa dibandingkan.
    for run in CJK_RUN_RE.findall(text):
        if len(run) >= 2:
            toks.add(run)
            toks.update(run[i : i + 2] for i in range(len(run) - 1))
    return toks


def _token_lists_match(a, b, stop_words):
    """True/False bila kedua sisi punya token informatif; None bila tak bisa dinilai."""
    ta = _tokens(a, stop_words)
    tb = _tokens(b, stop_words)
    if not ta or not tb:
        return None
    return bool(ta & tb)


def _audit(conn, s, docs, rule):
    parsed, statuses = {}, {}
    for d in docs:
        if not d["received"]:
            continue
        statuses[d["doc_key"]] = d.get("extract_status") or "pending"
        if _doc_parsed(statuses[d["doc_key"]]) and d.get("extract_json"):
            try:
                parsed[d["doc_key"]] = json.loads(d["extract_json"])
            except (TypeError, ValueError):
                pass
    findings = []
    declared_hs = s["hs_code"]
    declared_total = round(s["qty"] * s["unit_value"], 2)
    for d in docs:
        p = parsed.get(d["doc_key"])
        if not p:
            continue
        for code in p.get("hs_codes", []):
            if not (
                code == declared_hs
                or declared_hs.startswith(code)
                or code.startswith(declared_hs)
            ):
                findings.append(
                    {
                        "level": "error",
                        "doc_key": d["doc_key"],
                        "text": f"HS code di {d['label']} ({code}) berbeda dari HS shipment ({declared_hs}).",
                    }
                )
                break
        if d["doc_key"] == "invoice" and p.get("total") is not None:
            cur = (p.get("currency") or "USD").upper()
            if cur == "USD":
                if declared_total > 0:
                    diff = abs(p["total"] - declared_total) / declared_total
                    if diff > 0.02:
                        findings.append(
                            {
                                "level": "warn",
                                "doc_key": "invoice",
                                "text": f"Total invoice ${p['total']:,.2f} berbeda {diff * 100:.1f}% dari nilai shipment ${declared_total:,.2f}.",
                            }
                        )
            else:
                findings.append(
                    {
                        "level": "info",
                        "doc_key": "invoice",
                        "text": f"Total invoice dalam {cur} ({p['total']:g}) belum dibandingkan otomatis (hanya USD) - verifikasi manual.",
                    }
                )
        unit = (p.get("qty_unit") or "").lower()
        if (
            p.get("qty") is not None
            and d["doc_key"] in ("invoice", "packing_list")
            and unit in QTY_UNITS
        ):
            if abs(p["qty"] - s["qty"]) > 0.5:
                findings.append(
                    {
                        "level": "warn",
                        "doc_key": d["doc_key"],
                        "text": f"Qty di {d['label']} ({p['qty']:g}) berbeda dari qty shipment ({s['qty']}).",
                    }
                )
        if p.get("consignee") and _name_matches(p["consignee"], s["buyer"]) is False:
            findings.append(
                {
                    "level": "warn",
                    "doc_key": d["doc_key"],
                    "text": f"Consignee di {d['label']} ('{p['consignee'][:40]}') tidak cocok dengan buyer '{s['buyer']}'.",
                }
            )
    # Rekonsiliasi lintas dokumen: invoice vs packing list (qty), packing list vs B/L (berat).
    inv, pl, bl = parsed.get("invoice"), parsed.get("packing_list"), parsed.get("bl")
    if inv and pl and inv.get("qty") is not None and pl.get("qty") is not None:
        u_inv = (inv.get("qty_unit") or "").lower()
        u_pl = (pl.get("qty_unit") or "").lower()
        if (
            u_inv in QTY_UNITS
            and u_pl in QTY_UNITS
            and abs(inv["qty"] - pl["qty"]) > 0.5
        ):
            findings.append(
                {
                    "level": "warn",
                    "doc_key": "packing_list",
                    "text": f"Qty invoice ({inv['qty']:g}) dan packing list ({pl['qty']:g}) tidak sama.",
                }
            )
    if (
        pl
        and bl
        and pl.get("gross_weight_kg") is not None
        and bl.get("gross_weight_kg") is not None
    ):
        gw_pl, gw_bl = pl["gross_weight_kg"], bl["gross_weight_kg"]
        top = max(gw_pl, gw_bl)
        if top > 0 and abs(gw_pl - gw_bl) / top > 0.02:
            findings.append(
                {
                    "level": "warn",
                    "doc_key": "bl",
                    "text": f"Gross weight packing list ({gw_pl:g} kg) dan B/L ({gw_bl:g} kg) berbeda lebih dari 2%.",
                }
            )
    if bl and pl and pl.get("packages") is not None and bl.get("packages") is not None:
        pkg_pl, pkg_bl = pl["packages"], bl["packages"]
        if abs(pkg_pl - pkg_bl) > 0.5:
            findings.append(
                {
                    "level": "warn",
                    "doc_key": "bl",
                    "text": f"Jumlah kemasan di Packing List ({pkg_pl:g}) dan B/L ({pkg_bl:g}) tidak sama.",
                }
            )
    labels = {d["doc_key"]: d["label"] for d in docs}
    bl_label = labels.get("bl", "B/L")
    inv_label = labels.get("invoice", "Commercial Invoice")
    for field, ship_field, shown in (
        ("port_of_loading", "origin", "Port of loading"),
        ("port_of_discharge", "destination", "Port of discharge"),
    ):
        if bl and bl.get(field) and s[ship_field]:
            if _token_lists_match(bl[field], s[ship_field], PORT_STOP_WORDS) is False:
                findings.append(
                    {
                        "level": "warn",
                        "doc_key": "bl",
                        "text": f"{shown} di {bl_label} ('{bl[field]}') tidak cocok dengan {ship_field} shipment '{s[ship_field]}'.",
                    }
                )
    if bl and inv and bl.get("seller") and inv.get("seller"):
        if _token_lists_match(bl["seller"], inv["seller"], COMPANY_STOP_WORDS) is False:
            findings.append(
                {
                    "level": "warn",
                    "doc_key": "bl",
                    "text": f"Shipper di {bl_label} ('{bl['seller']}') tidak cocok dengan seller di {inv_label} ('{inv['seller']}').",
                }
            )
    if inv and inv.get("invoice_no"):
        no = inv["invoice_no"]
        rows = conn.execute(
            "SELECT s.ref AS ref, d.extract_json AS extract_json FROM docs d "
            "JOIN shipments s ON s.id = d.shipment_id "
            "WHERE d.doc_key='invoice' AND d.shipment_id != ? "
            "AND d.extract_json IS NOT NULL AND d.extract_json != '' ORDER BY s.id",
            (s["id"],),
        ).fetchall()
        for row in rows:
            try:
                other = json.loads(row["extract_json"])
            except (TypeError, ValueError):
                continue
            if isinstance(other, dict) and other.get("invoice_no") == no:
                findings.append(
                    {
                        "level": "warn",
                        "doc_key": "invoice",
                        "text": f"Invoice no {no} juga muncul di shipment {row['ref']} - cek duplikasi dokumen.",
                    }
                )
    need_ocr = [
        d["label"]
        for d in docs
        if statuses.get(d["doc_key"]) in ("scanned", "unsupported", "failed")
    ]
    for label in need_ocr:
        findings.append(
            {
                "level": "info",
                "doc_key": "",
                "text": f"{label}: tidak bisa dibaca otomatis (scan/format) - perlu OCR atau review manual.",
            }
        )
    return {
        "fields": parsed,
        "findings": findings,
        "statuses": statuses,
        "summary": {
            "parsed": len(parsed),
            "need_ocr": len(need_ocr),
            "findings": len(findings),
        },
    }


def _issues(conn, sid):
    s = conn.execute("SELECT * FROM shipments WHERE id=?", (sid,)).fetchone()
    rule = _get_rule(conn, s["hs_code"])
    docs = conn.execute(
        "SELECT * FROM docs WHERE shipment_id=? ORDER BY rowid", (sid,)
    ).fetchall()
    issues = []
    if not rule:
        issues.append(
            {
                "level": "error",
                "text": f"HS {s['hs_code']} belum ada di basis data - verifikasi manual ke broker sebelum kirim.",
            }
        )
    for d in docs:
        if d["required"] and not d["received"]:
            issues.append(
                {"level": "warn", "text": f"Dokumen wajib belum diterima: {d['label']}"}
            )
    if rule and not s["incoterm"]:
        issues.append(
            {
                "level": "warn",
                "text": "Incoterm kosong - pastikan pembagian biaya & risiko jelas.",
            }
        )
    return issues


def _detail(conn, sid):
    s = conn.execute("SELECT * FROM shipments WHERE id=?", (sid,)).fetchone()
    if not s:
        return None
    rule = _get_rule(conn, s["hs_code"])
    for d in conn.execute(
        "SELECT doc_key FROM docs WHERE shipment_id=? AND received=1 AND COALESCE(extract_status,'')=''",
        (sid,),
    ).fetchall():
        _extract_doc(conn, sid, d["doc_key"])
    docs = [
        dict(d)
        for d in conn.execute(
            "SELECT * FROM docs WHERE shipment_id=? ORDER BY rowid", (sid,)
        )
    ]
    required = [d for d in docs if d["required"]]
    received = [d for d in required if d["received"]]
    readiness = round(100 * len(received) / len(required)) if required else 0
    if not rule:
        readiness = min(readiness, 60)
    events = [
        dict(e)
        for e in conn.execute(
            "SELECT ts, actor, message FROM events WHERE shipment_id=? ORDER BY id DESC LIMIT 30",
            (sid,),
        )
    ]
    out = dict(s)
    out.update(
        {
            "stage_name": STAGES[s["stage"]],
            "stage_max": len(STAGES) - 1,
            "rule": rule,
            "docs": docs,
            "issues": _issues(conn, sid),
            "audit": _audit(conn, s, docs, rule),
            "readiness": readiness,
            "events": events,
            "total_value": round(s["qty"] * s["unit_value"], 2),
        }
    )
    return out


def _clean_dispatch_detail(conn, sid):
    d = _detail(conn, sid)
    missing = [
        f"Dokumen wajib belum diterima: {x['label']}"
        for x in d["docs"]
        if x["required"] and not x["received"]
    ]
    if missing:
        raise ValueError("; ".join(missing))
    audit_errors = [f["text"] for f in d["audit"]["findings"] if f["level"] == "error"]
    if audit_errors:
        raise ValueError("Error audit: " + "; ".join(audit_errors))
    return d


def _advance(conn, sid, actor="buyer"):
    s = conn.execute("SELECT * FROM shipments WHERE id=?", (sid,)).fetchone()
    if not s:
        raise KeyError("Shipment tidak ditemukan")
    if s["stage"] >= len(STAGES) - 1:
        raise ValueError("Shipment sudah di tahap akhir (Released).")
    if s["stage"] < 2:
        _clean_dispatch_detail(conn, sid)
    nxt = s["stage"] + 1
    conn.execute(
        "UPDATE shipments SET stage=?, updated_at=? WHERE id=?", (nxt, now_iso(), sid)
    )
    _event(conn, sid, actor, f"Tahap maju: {STAGES[s['stage']]} -> {STAGES[nxt]}")
    conn.commit()


def _set_doc(conn, sid, doc_key, filename, size, actor="buyer", record_event=True):
    row = conn.execute(
        "SELECT * FROM docs WHERE shipment_id=? AND doc_key=?", (sid, doc_key)
    ).fetchone()
    if not row:
        raise KeyError("Dokumen tidak dikenal untuk shipment ini")
    ts = now_iso()
    conn.execute(
        "UPDATE docs SET received=1, filename=?, size=?, uploaded_at=?, extract_status='', extract_json=NULL, extract_at=NULL WHERE shipment_id=? AND doc_key=?",
        (filename, size, ts, sid, doc_key),
    )
    conn.execute("UPDATE shipments SET updated_at=? WHERE id=?", (ts, sid))
    if record_event:
        _event(conn, sid, actor, f"Dokumen diunggah: {row['label']} ({filename})")
    conn.commit()


def _dispatch(conn, sid, actor="buyer"):
    s = conn.execute("SELECT * FROM shipments WHERE id=?", (sid,)).fetchone()
    if not s:
        raise KeyError("Shipment tidak ditemukan")
    if s["stage"] < 2:
        _clean_dispatch_detail(conn, sid)
        conn.execute(
            "UPDATE shipments SET stage=2, updated_at=? WHERE id=?", (now_iso(), sid)
        )
        _event(
            conn,
            sid,
            actor,
            "Clean Dispatch: berkas terverifikasi dikirim ke broker untuk pengajuan izin.",
        )
        conn.commit()


def _pilot_saved(d):
    b, bm = d.get("baseline_minutes"), d.get("boxbridge_minutes")
    if b is None or bm is None:
        return None
    return round(b - bm, 2)


def _set_pilot(conn, sid, data):
    s = conn.execute("SELECT id FROM shipments WHERE id=?", (sid,)).fetchone()
    if not s:
        raise KeyError("Shipment tidak ditemukan")

    def opt_num(key, label):
        raw = data.get(key)
        if raw in (None, ""):
            return None
        try:
            x = float(raw)
        except (TypeError, ValueError):
            raise ValueError(f"{label} tidak valid.")
        if x != x or x in (float("inf"), float("-inf")) or x < 0:
            raise ValueError(f"{label} tidak valid.")
        return round(x, 2)

    baseline = opt_num("baseline_minutes", "Menit baseline")
    box_min = opt_num("boxbridge_minutes", "Menit Boxbridge")
    wtp = opt_num("willingness_to_pay_usd", "Kesediaan bayar")
    partner = str(data.get("partner", "")).strip()[:120]
    source = str(data.get("baseline_source", "")).strip()[:200]
    interest = str(data.get("partner_interest", "")).strip().lower()[:30]
    if interest not in ("", "lead", "pilot", "paid", "loi", "churn"):
        raise ValueError("Status minat partner tidak valid.")
    notes = str(data.get("pilot_notes", "")).strip()[:500]
    conn.execute(
        """UPDATE shipments SET partner=?, baseline_minutes=?, boxbridge_minutes=?,
           baseline_source=?, willingness_to_pay_usd=?, partner_interest=?, pilot_notes=?,
           updated_at=? WHERE id=?""",
        (partner, baseline, box_min, source, wtp, interest, notes, now_iso(), sid),
    )

    def fmt(x):
        return "-" if x is None else f"{x:g}"

    _event(
        conn,
        sid,
        "buyer",
        f"Data pilot disimpan: {fmt(baseline)} -> {fmt(box_min)} menit · minat {interest or '-'}",
    )
    conn.commit()


def _rule_public(rule):
    return {
        "hs_code": rule["hs_code"],
        "description": rule["description"],
        "category": rule["category"],
        "permits": rule["permits"],
        "notes": rule["notes"],
        "verification_status": rule.get("verification_status") or "unverified",
        "verified_by": rule.get("verified_by") or "",
        "verified_at": rule.get("verified_at") or "",
        "source": rule.get("source") or "",
        "docs": [{"key": k, "label": l} for k, l, _ in _required_docs(rule)],
    }


def _reviews(conn, sid):
    return [
        dict(r)
        for r in conn.execute(
            "SELECT id, shipment_id, finding_text, level, doc_key, decision, note, reviewer, ts "
            "FROM finding_reviews WHERE shipment_id=? ORDER BY ts, id",
            (sid,),
        )
    ]


def _review_detail(conn, token):
    s = conn.execute(
        "SELECT id FROM shipments WHERE review_token=?", (token,)
    ).fetchone()
    if not s:
        return None
    d = _detail(conn, s["id"])
    # Link review hanya untuk mereview temuan: jangan bocorkan token upload/share.
    d.pop("token", None)
    d.pop("share_token", None)
    d["reviews"] = _reviews(conn, s["id"])
    return d


def _save_review(conn, token, data):
    s = conn.execute(
        "SELECT * FROM shipments WHERE review_token=?", (token,)
    ).fetchone()
    if not s:
        raise KeyError("Link review tidak valid")
    if not isinstance(data, dict):
        raise ValueError("Body JSON tidak valid")
    reviewer = str(data.get("reviewer") or "").strip()
    if not reviewer or len(reviewer) > 80:
        raise ValueError("Nama reviewer wajib diisi (maks 80 karakter).")
    decision = str(data.get("decision") or "").strip().lower()
    if decision not in ("confirm", "dismiss", "override"):
        raise ValueError("Keputusan review harus confirm, dismiss, atau override.")
    finding_text = str(data.get("finding_text") or "")
    d = _detail(conn, s["id"])
    findings = list(d["issues"]) + list(d["audit"]["findings"])
    matched = next((f for f in findings if f["text"] == finding_text), None)
    if not matched:
        raise ValueError("Temuan tidak ditemukan pada shipment ini")
    raw_level = str(data.get("level") or "").strip()
    level = str(matched.get("level") or "info")[:20]
    raw_doc = data.get("doc_key")
    doc_key = str(matched.get("doc_key") or "")[:80]
    note = str(data.get("note") or "").strip()[:500]
    ts = now_iso()
    conn.execute(
        """INSERT INTO finding_reviews(shipment_id, finding_text, level, doc_key,
           decision, note, reviewer, ts)
           VALUES (?,?,?,?,?,?,?,?)
           ON CONFLICT(shipment_id, finding_text) DO UPDATE SET
             level=excluded.level, doc_key=excluded.doc_key,
             decision=excluded.decision, note=excluded.note,
             reviewer=excluded.reviewer, ts=excluded.ts""",
        (s["id"], finding_text, level, doc_key, decision, note, reviewer, ts),
    )
    conn.execute(
        "UPDATE shipments SET reviewed_by=?, reviewed_at=? WHERE id=?",
        (reviewer, ts, s["id"]),
    )
    _event(conn, s["id"], "broker", f"Review broker: {decision} - {finding_text[:80]}")
    conn.commit()
    row = conn.execute(
        "SELECT id, shipment_id, finding_text, level, doc_key, decision, note, reviewer, ts "
        "FROM finding_reviews WHERE shipment_id=? AND finding_text=?",
        (s["id"], finding_text),
    ).fetchone()
    return {"review": dict(row), "reviews": _reviews(conn, s["id"])}


def _valid_upload(data):
    if data.startswith(b"%PDF"):
        return True
    if data.startswith(b"\x89PNG"):
        return True
    if data.startswith(b"\xff\xd8\xff"):
        return True
    if data.startswith(b"GIF8"):
        return True
    chunk = data[:512]
    if b"\x00" in chunk:
        return False
    # UTF-8 decodable text
    try:
        chunk.decode("utf-8")
        return True
    except UnicodeDecodeError:
        pass
    # other text encodings (e.g. GB18030): accept if mostly printable
    ctrl = sum(1 for b in chunk if b < 9 or (13 < b < 32))
    return ctrl <= max(1, len(chunk) // 20)


class Handler(BaseHTTPRequestHandler):
    server_version = "BoxbridgeMVP/1.0"

    def log_message(self, fmt, *args):
        pass

    # ---------- helpers ----------
    def _json(self, obj, status=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'",
        )
        self.end_headers()
        self.wfile.write(body)

    def _read_body(self, limit=MAX_UPLOAD):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length > limit:
            raise OverflowError("File terlalu besar (maks 10 MB).")
        return self.rfile.read(length) if length else b""

    def _route(self):
        path = urlparse(self.path).path
        parts = [unquote(p) for p in path.strip("/").split("/") if p]
        return path, parts

    # ---------- guards ----------
    def _client_ip(self):
        return self.client_address[0] if self.client_address else "unknown"

    def _rate_limit(self):
        if self._client_ip() in ("127.0.0.1", "::1"):
            return True
        now = datetime.now(timezone.utc).timestamp()
        with _rate_lock:
            dq = _rate_state.setdefault(self._client_ip(), collections.deque())
            while dq and now - dq[0] > RATE_WINDOW:
                dq.popleft()
            if len(dq) >= RATE_LIMIT:
                retry = max(1, int(RATE_WINDOW - (now - dq[0])))
                self.send_response(429)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Retry-After", str(retry))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("X-Frame-Options", "DENY")
                self.send_header("Referrer-Policy", "no-referrer")
                self.send_header(
                    "Content-Security-Policy",
                    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'",
                )
                body = json.dumps({"error": "Terlalu banyak permintaan"}).encode()
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return False
            dq.append(now)
        return True

    def _owner_auth_ok(self):
        if not OWNER_TOKEN:
            return True
        supplied = self.headers.get("X-Owner-Token") or ""
        return secrets.compare_digest(supplied, OWNER_TOKEN)

    def _owner_endpoint(self, path, method):
        if path == "/api/meta" or path == "/api/export/pilot.csv":
            return True
        if path.startswith("/api/shipments"):
            return True
        return False

    def _csrf_ok(self):
        # Applies to state-changing JSON POSTs only; upload uses raw body.
        ctype = (self.headers.get("Content-Type") or "").lower()
        if not ctype.startswith("application/json"):
            return False, 415
        origin = self.headers.get("Origin")
        referer = self.headers.get("Referer")
        host = self.headers.get("Host")
        for val in (origin, referer):
            if not val:
                continue
            try:
                from urllib.parse import urlparse as _u

                h = _u(val).netloc or _u(val).path
            except Exception:
                h = val
            if host and h and h != host:
                return False, 403
        return True, None

    # ---------- GET ----------
    def do_GET(self):
        path, parts = self._route()
        if not self._rate_limit():
            return
        if self._owner_endpoint(path, "GET") and not self._owner_auth_ok():
            return self._json({"error": "Autentikasi owner diperlukan"}, 401)
        try:
            if path.startswith("/api/"):
                return self._api_get(path, parts)
            return self._static(path)
        except Exception as exc:  # pragma: no cover - last resort logging
            self._json({"error": f"Server error: {exc}"}, 500)

    def _api_get(self, path, parts):
        if path == "/api/export/pilot.csv":
            with db() as conn:
                rows = conn.execute("SELECT id FROM shipments ORDER BY id").fetchall()
                details = [_detail(conn, r["id"]) for r in rows]
            out = io.StringIO()
            w = csv.writer(out)
            w.writerow(
                [
                    "ref",
                    "buyer",
                    "product",
                    "hs_code",
                    "niche",
                    "stage",
                    "readiness",
                    "docs_required",
                    "docs_received",
                    "docs_parsed",
                    "discrepancies_caught",
                    "missing_docs",
                    "created_at",
                    "updated_at",
                    "partner",
                    "baseline_minutes",
                    "boxbridge_minutes",
                    "minutes_saved",
                    "willingness_to_pay_usd",
                    "partner_interest",
                    "baseline_source",
                    "pilot_notes",
                ]
            )
            for d in details:
                req = [x for x in d["docs"] if x["required"]]
                w.writerow(
                    [
                        d["ref"],
                        d["buyer"],
                        d["product"],
                        d["hs_code"],
                        d["rule"]["category"] if d["rule"] else "",
                        d["stage_name"],
                        d["readiness"],
                        len(req),
                        sum(1 for x in d["docs"] if x["received"]),
                        sum(
                            1
                            for x in d["docs"]
                            if x["received"] and _doc_parsed(x.get("extract_status"))
                        ),
                        sum(
                            1
                            for f in d["audit"]["findings"]
                            if f["level"] in ("error", "warn")
                        ),
                        sum(
                            1
                            for i in d["issues"]
                            if i["text"].startswith("Dokumen wajib belum")
                        ),
                        d["created_at"],
                        d["updated_at"],
                        d.get("partner") or "",
                        ""
                        if d.get("baseline_minutes") is None
                        else d["baseline_minutes"],
                        ""
                        if d.get("boxbridge_minutes") is None
                        else d["boxbridge_minutes"],
                        "" if _pilot_saved(d) is None else _pilot_saved(d),
                        ""
                        if d.get("willingness_to_pay_usd") is None
                        else d["willingness_to_pay_usd"],
                        d.get("partner_interest") or "",
                        d.get("baseline_source") or "",
                        d.get("pilot_notes") or "",
                    ]
                )
            body = out.getvalue().encode("utf-8-sig")
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header(
                "Content-Disposition",
                'attachment; filename="boxbridge-pilot-metrics.csv"',
            )
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'",
            )
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/api/meta":
            with db() as conn:
                rules = [
                    _rule_public(dict(r, permits=json.loads(r["permits"])))
                    for r in conn.execute("SELECT * FROM hs_rules ORDER BY hs_code")
                ]
                stats = self._stats(conn)
            return self._json({"stages": STAGES, "rules": rules, "stats": stats})
        if path == "/api/shipments":
            with db() as conn:
                rows = conn.execute(
                    "SELECT id FROM shipments ORDER BY id DESC"
                ).fetchall()
                items = []
                for r in rows:
                    d = _detail(conn, r["id"])
                    d.pop("events", None)
                    items.append(d)
            return self._json({"shipments": items})
        if len(parts) == 3 and parts[1] == "shipments":
            try:
                sid = int(parts[2])
            except ValueError:
                return self._json({"error": "ID shipment tidak valid"}, 400)
            with db() as conn:
                d = _detail(conn, sid)
            if not d:
                return self._json({"error": "Shipment tidak ditemukan"}, 404)
            return self._json(d)
        if len(parts) == 3 and parts[1] == "report":
            with db() as conn:
                s = conn.execute(
                    "SELECT id FROM shipments WHERE share_token=?", (parts[2],)
                ).fetchone()
                d = _detail(conn, s["id"]) if s else None
            if not d:
                return self._json({"error": "Link laporan tidak valid"}, 404)
            d.pop("token", None)
            d.pop("review_token", None)
            d.pop("share_token", None)
            return self._json(d)
        if len(parts) == 3 and parts[1] == "review":
            with db() as conn:
                d = _review_detail(conn, parts[2])
            if not d:
                return self._json({"error": "Link review tidak valid"}, 404)
            return self._json(d)
        if len(parts) == 3 and parts[1] == "upload":
            with db() as conn:
                s = conn.execute(
                    "SELECT * FROM shipments WHERE token=?", (parts[2],)
                ).fetchone()
                if not s:
                    return self._json({"error": "Link upload tidak valid"}, 404)
                docs = [
                    dict(d)
                    for d in conn.execute(
                        "SELECT doc_key, label, required, received, filename, size, uploaded_at FROM docs WHERE shipment_id=? ORDER BY rowid",
                        (s["id"],),
                    )
                ]
            return self._json(
                {
                    "ref": s["ref"],
                    "product": s["product"],
                    "supplier": s["supplier"],
                    "buyer": s["buyer"],
                    "destination": s["destination"],
                    "hs_code": s["hs_code"],
                    "docs": docs,
                }
            )
        return self._json({"error": "Endpoint tidak ditemukan"}, 404)

    def _stats(self, conn):
        rows = conn.execute("SELECT id FROM shipments").fetchall()
        details = [_detail(conn, r["id"]) for r in rows]
        total = len(details)
        return {
            "total": total,
            "released": sum(1 for d in details if d["stage"] >= len(STAGES) - 1),
            "in_transit": sum(1 for d in details if d["stage"] in (3, 4)),
            "missing_docs": sum(
                1
                for d in details
                for i in d["issues"]
                if i["text"].startswith("Dokumen wajib belum")
            ),
            "docs_received": sum(
                1 for d in details for x in d["docs"] if x["received"]
            ),
            "docs_parsed": sum(
                1
                for d in details
                for x in d["docs"]
                if x["received"] and _doc_parsed(x.get("extract_status"))
            ),
            "discrepancies_caught": sum(
                1
                for d in details
                for f in d["audit"]["findings"]
                if f["level"] in ("error", "warn")
            ),
            "pilot_shipments": sum(1 for d in details if _pilot_saved(d) is not None),
            "minutes_saved": round(
                sum(_pilot_saved(d) for d in details if _pilot_saved(d) is not None),
                2,
            ),
        }

    # ---------- POST ----------
    def do_POST(self):
        path, parts = self._route()
        if not self._rate_limit():
            return
        is_upload = len(parts) == 4 and parts[1] == "upload" and parts[3]
        is_review = len(parts) == 4 and parts[1] == "review" and parts[3] == "review"
        if self._owner_endpoint(path, "POST") and not self._owner_auth_ok():
            return self._json({"error": "Autentikasi owner diperlukan"}, 401)
        # CSRF for state-changing JSON posts (not capability uploads)
        state_changing = (
            (len(parts) == 2 and parts[1] == "shipments")
            or (
                len(parts) >= 4
                and parts[1] == "shipments"
                and parts[3] in ("advance", "dispatch", "pilot")
            )
            or is_review
        )
        if state_changing:
            ok, code = self._csrf_ok()
            if not ok:
                return self._json({"error": "Permintaan tidak valid"}, code)
        try:
            if is_upload:
                return self._upload(parts[2], parts[3])
            if is_review:
                return self._review_post(parts[2])
            if len(parts) >= 2 and parts[1] == "shipments":
                return self._shipment_post(parts)
            return self._json({"error": "Endpoint tidak ditemukan"}, 404)
        except OverflowError as exc:
            self._json({"error": str(exc)}, 413)
        except ValueError as exc:
            self._json({"error": str(exc)}, 400)
        except KeyError as exc:
            self._json({"error": str(exc).strip("'")}, 404)
        except Exception as exc:  # pragma: no cover
            self._json({"error": f"Server error: {exc}"}, 500)

    def _shipment_post(self, parts):
        if len(parts) == 2:
            try:
                data = json.loads(self._read_body() or b"{}")
            except json.JSONDecodeError:
                raise ValueError("Body JSON tidak valid")
            with db() as conn:
                created = _create_shipment(conn, data)
                detail = _detail(conn, created["id"])
            return self._json(detail, 201)

        try:
            sid = int(parts[2])
        except ValueError:
            raise ValueError("ID shipment tidak valid")
        action = parts[3] if len(parts) > 3 else None
        if action == "advance":
            with db() as conn:
                _advance(conn, sid)
                d = _detail(conn, sid)
            return self._json(d)
        if action == "dispatch":
            with db() as conn:
                _dispatch(conn, sid)
                d = _detail(conn, sid)
            return self._json(d)
        if action == "upload" and len(parts) == 5:
            return self._buyer_upload(sid, parts[4])
        if action == "pilot":
            try:
                data = json.loads(self._read_body() or b"{}")
            except json.JSONDecodeError:
                raise ValueError("Body JSON tidak valid")
            if not isinstance(data, dict):
                raise ValueError("Body JSON tidak valid")
            with db() as conn:
                _set_pilot(conn, sid, data)
                d = _detail(conn, sid)
            return self._json(d)
        return self._json({"error": "Aksi tidak dikenal"}, 404)

    def _review_post(self, token):
        try:
            data = json.loads(self._read_body() or b"{}")
        except json.JSONDecodeError:
            raise ValueError("Body JSON tidak valid")
        with db() as conn:
            out = _save_review(conn, token, data)
        return self._json(out)

    def _buyer_upload(self, sid, doc_key):
        with db() as conn:
            s = conn.execute(
                "SELECT token FROM shipments WHERE id=?", (sid,)
            ).fetchone()
        if not s:
            return self._json({"error": "Shipment tidak ditemukan"}, 404)
        return self._upload(s["token"], doc_key)

    def _upload(self, token, doc_key):
        with db() as conn:
            s = conn.execute(
                "SELECT id FROM shipments WHERE token=?", (token,)
            ).fetchone()
            if not s:
                return self._json({"error": "Link upload tidak valid"}, 404)
            doc = conn.execute(
                "SELECT 1 FROM docs WHERE shipment_id=? AND doc_key=?",
                (s["id"], doc_key),
            ).fetchone()
            if not doc:
                return self._json(
                    {"error": "Dokumen tidak dikenal untuk shipment ini"}, 404
                )
            raw_name = unquote(self.headers.get("X-Filename") or "dokumen.pdf")
            ext = os.path.splitext(raw_name)[1].lower()[:10]
            if not re.fullmatch(r"\.[a-z0-9]+", ext or ""):
                ext = ".bin"
            safe = re.sub(r"[^A-Za-z0-9._-]+", "_", raw_name)[:80] or "dokumen"
            if not safe.lower().endswith(ext):
                safe = (safe + ext)[-80:]
            try:
                data = self._read_body()
            except OverflowError:
                return self._json({"error": "File terlalu besar (maks 10 MB)."}, 413)
            if not data:
                raise ValueError("File kosong.")
            if not _valid_upload(data):
                self._json({"error": "Tipe file tidak didukung"}, 415)
                return
            folder = os.path.join(UPLOAD_DIR, token)
            os.makedirs(folder, exist_ok=True)
            stored = f"{doc_key}__{safe}"
            with open(os.path.join(folder, stored), "wb") as fh:
                fh.write(data)
            _set_doc(conn, s["id"], doc_key, safe, len(data), actor="factory")
            _extract_doc(conn, s["id"], doc_key)
            d = _detail(conn, s["id"])
            d.pop("review_token", None)
            d.pop("token", None)
            d.pop("share_token", None)
        return self._json(d)

    def do_DELETE(self):
        path, parts = self._route()
        if not self._rate_limit():
            return
        if not (len(parts) == 3 and parts[1] == "shipments"):
            return self._json({"error": "Endpoint tidak ditemukan"}, 404)
        try:
            sid = int(parts[2])
        except ValueError:
            return self._json({"error": "ID shipment tidak valid"}, 400)
        if not self._owner_auth_ok() and OWNER_TOKEN:
            return self._json({"error": "Autentikasi owner diperlukan"}, 401)
        # owner auth required if token set; already enforced above
        if OWNER_TOKEN and not self._owner_auth_ok():
            return self._json({"error": "Autentikasi owner diperlukan"}, 401)
        with db() as conn:
            s = conn.execute(
                "SELECT token FROM shipments WHERE id=?", (sid,)
            ).fetchone()
            if not s:
                return self._json({"error": "Shipment tidak ditemukan"}, 404)
            token = s["token"]
            conn.execute("DELETE FROM finding_reviews WHERE shipment_id=?", (sid,))
            conn.execute("DELETE FROM events WHERE shipment_id=?", (sid,))
            conn.execute("DELETE FROM docs WHERE shipment_id=?", (sid,))
            conn.execute("DELETE FROM shipments WHERE id=?", (sid,))
            conn.commit()
        folder = os.path.join(UPLOAD_DIR, token)
        if os.path.isdir(folder):
            shutil.rmtree(folder, ignore_errors=True)
        self.send_response(204)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'",
        )
        self.end_headers()
        return

    # ---------- static ----------
    def _static(self, path):
        rel = "index.html" if path in ("/", "") else path.lstrip("/")
        static_root = os.path.normpath(STATIC_DIR)
        full = os.path.normpath(os.path.join(static_root, rel))
        if full != static_root and not full.startswith(static_root + os.sep):
            return self._json({"error": "Forbidden"}, 403)
        if not os.path.isfile(full):
            full = os.path.join(STATIC_DIR, "index.html")
        ctype = {
            ".html": "text/html; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".js": "application/javascript; charset=utf-8",
            ".svg": "image/svg+xml",
        }.get(os.path.splitext(full)[1].lower(), "application/octet-stream")
        with open(full, "rb") as fh:
            body = fh.read()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'",
        )
        self.end_headers()
        self.wfile.write(body)


def serve(port=8791, host=None):
    init_db()
    host = host or os.environ.get("BOXBRIDGE_HOST", "127.0.0.1")
    cert = os.environ.get("BOXBRIDGE_TLS_CERT")
    key = os.environ.get("BOXBRIDGE_TLS_KEY")
    httpd = ThreadingHTTPServer((host, port), Handler)
    if cert and key:
        httpd.socket = ssl.wrap_socket(
            httpd.socket, certfile=cert, keyfile=key, server_side=True
        )
        print(
            f"Boxbridge MVP jalan di https://{host}:{port}  (DB: {DB_PATH}) (TLS aktif)"
        )
    else:
        print(f"Boxbridge MVP jalan di http://{host}:{port}  (DB: {DB_PATH})")
        print("WARNING: database dan uploads tersimpan tanpa enkripsi (data at rest).")
    if not OWNER_TOKEN:
        print("WARNING: BOXBRIDGE_OWNER_TOKEN tidak diset - mode demo terbuka.")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


if __name__ == "__main__":
    serve(int(os.environ.get("BOXBRIDGE_PORT", "8791")))
