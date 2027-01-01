"""Boxbridge MVP - pre-shipment compliance & milestone tracker.

Zero-dependency prototype: Python stdlib + SQLite + static frontend.
Run:  python server.py     (http://127.0.0.1:8791)
"""

import base64
import collections
import csv
import hashlib
import hmac
import io
import ssl
import json
import os
import random
import re
import secrets
import shutil
import sqlite3
import struct
import textwrap
import threading
import time
import zipfile
import tempfile
import zlib
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlparse

BASE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("BOXBRIDGE_DB", os.path.join(BASE, "boxbridge.db"))
UPLOAD_DIR = os.environ.get("BOXBRIDGE_UPLOADS", os.path.join(BASE, "uploads"))
STATIC_DIR = os.path.join(BASE, "static")
SEED_ASSETS_DIR = os.path.join(BASE, "seed_assets")
APP_ENV = os.environ.get("BOXBRIDGE_ENV", "development").strip().lower()
IS_PROD = APP_ENV == "production"
IS_HARDENED = APP_ENV in ("production", "staging")
SYNC_EXTRACT = os.environ.get("BOXBRIDGE_SYNC_EXTRACT", "0" if IS_PROD else "1") == "1"
MAX_OCR_QUEUE = int(os.environ.get("BOXBRIDGE_MAX_OCR_QUEUE", "200"))
# Demo mati secara default; seed hanya jalan bila demo aktif (default seed ikut demo).
DEMO_ENABLED = os.environ.get("BOXBRIDGE_DEMO", "0") == "1"
SEED_DEMO = (
    DEMO_ENABLED
    and os.environ.get("BOXBRIDGE_SEED_DEMO", "1" if DEMO_ENABLED else "0") == "1"
)
ALLOW_DEMO_RESET = os.environ.get("BOXBRIDGE_ALLOW_DEMO_RESET", "0") == "1"
MAX_UPLOAD = int(os.environ.get("BOXBRIDGE_MAX_UPLOAD", str(10 * 1024 * 1024)))
MAX_JSON = int(os.environ.get("BOXBRIDGE_MAX_JSON", str(256 * 1024)))
RATE_LIMIT = int(os.environ.get("BOXBRIDGE_RATE_LIMIT", "60"))
RATE_LIMIT_AUTH = int(os.environ.get("BOXBRIDGE_RATE_LIMIT_AUTH", "10"))
RATE_LIMIT_UPLOAD = int(os.environ.get("BOXBRIDGE_RATE_LIMIT_UPLOAD", "30"))
RATE_WINDOW = 60.0
_rate_state = {}
_rate_lock = threading.Lock()
OWNER_TOKEN = os.environ.get("BOXBRIDGE_OWNER_TOKEN")
SECRET_KEY = os.environ.get("BOXBRIDGE_SECRET_KEY") or secrets.token_hex(32)
ROLES = (
    "system_admin",
    "ops_operator",
    "compliance_reviewer",
    "broker_reviewer",
    "read_only",
)
DEMO_ROLES = ("demo_viewer", "demo_operator")
TENANT_ASSIGNABLE_ROLES = (
    "ops_operator",
    "compliance_reviewer",
    "broker_reviewer",
    "read_only",
)
ALL_ROLES = ROLES + DEMO_ROLES + ("platform_admin",)
ROLE_PERMS = {
    "system_admin": {"read", "write", "advance", "review", "delete", "admin"},
    "ops_operator": {"read", "write", "advance"},
    "compliance_reviewer": {"read", "advance", "review"},
    "broker_reviewer": {"read", "review"},
    "read_only": {"read"},
    "demo_viewer": {"read"},
    "demo_operator": {"read", "write", "advance"},
    "platform_admin": {"read", "write", "advance", "review", "delete", "admin"},
}
# Rate limit menerima X-Forwarded-For hanya bila datang dari proxy tepercaya.
TRUSTED_PROXIES = {
    p.strip()
    for p in os.environ.get("BOXBRIDGE_TRUSTED_PROXIES", "127.0.0.1,::1").split(",")
    if p.strip()
}
DEFAULT_RULE_SOURCE = "docs/research/indonesia-import-compliance.md - contoh aturan awal, belum diverifikasi broker/PPJK"
PAYLOAD_TOKEN = object()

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
    (
        "6109.10.00",
        "T-shirts, singlets and other vests of cotton (knitted)",
        "Tekstil & Pakaian",
        ["SNI", "LARTAS"],
        "SNI tekstil dan pakaian jadi; cek ketentuan impor LARTAS dan label.",
    ),
    (
        "6204.62.00",
        "Women's or girls' trousers and shorts of cotton",
        "Tekstil & Pakaian",
        ["SNI", "LARTAS"],
        "SNI pakaian jadi; verifikasi label komposisi dan asal bahan.",
    ),
    (
        "9503.00.90",
        "Toys, scale models and puzzles (mainan anak)",
        "Mainan Anak",
        ["SNI", "LARTAS"],
        "SNI mainan anak dan persetujuan impor LARTAS; cek label usia dan bahan.",
    ),
    (
        "8517.12.00",
        "Cellular telephones (telepon seluler)",
        "Elektronik",
        ["SNI", "SDPPI", "LARTAS"],
        "SNI, sertifikat SDPPI/Postel untuk perangkat seluler, dan persetujuan impor.",
    ),
    (
        "8471.30.00",
        "Portable automatic data processing machines (laptop)",
        "Elektronik",
        ["SNI", "SDPPI", "LARTAS"],
        "SNI perangkat komputer, sertifikat SDPPI bila radio/WiFi, dan persetujuan impor.",
    ),
    (
        "8504.40.90",
        "Other static converters (charger/power adapter)",
        "Elektronik",
        ["SNI", "LARTAS"],
        "SNI kelistrikan dan persetujuan impor; cek kompatibilitas plug Indonesia.",
    ),
    (
        "3926.90.99",
        "Other articles of plastics",
        "Plastik",
        ["SNI", "LARTAS"],
        "Cek standar SNI plastik dan persetujuan impor LARTAS.",
    ),
    (
        "6912.00.00",
        "Ceramic tableware and kitchenware",
        "Keramik",
        ["SNI", "LARTAS"],
        "SNI keramik; cek batas migrasi timbal/kadmium untuk peralatan makan.",
    ),
    (
        "0901.21.00",
        "Roasted coffee, not decaffeinated",
        "Pangan Olahan",
        ["BPOM-ML", "HALAL", "KARANTINA"],
        "Pangan olahan impor: izin edar ML, halal, dan karantina.",
    ),
    (
        "0902.30.00",
        "Black tea in immediate packings",
        "Pangan Olahan",
        ["BPOM-ML", "HALAL", "KARANTINA"],
        "Izin edar ML, sertifikat halal, dan karantina pertanian.",
    ),
    (
        "2202.10.00",
        "Waters, including mineral and aerated, with added sugar",
        "Pangan Olahan",
        ["BPOM-ML", "HALAL", "KARANTINA"],
        "Minuman berpemanis: izin edar ML, halal, karantina, dan label gizi.",
    ),
    (
        "1006.30.99",
        "Semi-milled or wholly milled rice",
        "Pangan Olahan",
        ["BPOM-ML", "HALAL", "KARANTINA", "LARTAS"],
        "Beras impor: izin edar ML, halal, karantina, dan persetujuan impor LARTAS.",
    ),
]

BASE_DOCS = [
    ("invoice", "Commercial Invoice"),
    ("packing_list", "Packing List"),
    ("bl", "Bill of Lading / Air Waybill"),
]

PERMIT_DOCS = {
    "BPOM-NA": ("Notifikasi BPOM (NA)", "Notifikasi kosmetik (na)"),
    "BPOM-ML": ("Izin Edar BPOM (ML)", "Izin edar pangan olahan"),
    "KEMENKES-AK": ("Izin Edar Alkes (Kemenkes)", "Izin edar alat kesehatan"),
    "SNI": ("Sertifikat SNI / SPPT-SNI", "Sertifikat standar nasional"),
    "HALAL": ("Sertifikat Halal BPJPH", "Sertifikat halal"),
    "KARANTINA": ("Sertifikat Karantina", "Karantina pertanian/ikan"),
    "LARTAS": ("Persetujuan Impor (PI) / LARTAS", "Persetujuan impor barang terbatas"),
    "SDPPI": ("Sertifikat SDPPI / Postel", "Sertifikasi perangkat telekomunikasi"),
}
# Registry kode izin: import/rule yang memakai kode di luar daftar ini ditolak.
PERMIT_REGISTRY = frozenset(PERMIT_DOCS)

# Koordinat titik rute umum koridor Tiongkok -> Indonesia untuk peta tracker.
# Referensi tampilan saja; bukan data navigasi.
TRACK_PLACES = [
    ("shenzhen", 22.54, 114.06, "Shenzhen, CN"),
    ("guangzhou", 23.13, 113.26, "Guangzhou, CN"),
    ("dongguan", 23.02, 113.75, "Dongguan, CN"),
    ("foshan", 23.02, 113.12, "Foshan, CN"),
    ("hangzhou", 30.27, 120.15, "Hangzhou, CN"),
    ("yiwu", 29.31, 120.08, "Yiwu, CN"),
    ("ningbo", 29.87, 121.55, "Ningbo, CN"),
    ("shanghai", 31.23, 121.47, "Shanghai, CN"),
    ("xiamen", 24.48, 118.09, "Xiamen, CN"),
    ("qingdao", 36.07, 120.38, "Qingdao, CN"),
    ("tianjin", 39.13, 117.20, "Tianjin, CN"),
    ("hong kong", 22.32, 114.17, "Hong Kong, CN"),
    ("tanjung priok", -6.10, 106.88, "Tanjung Priok, ID"),
    ("jakarta", -6.21, 106.85, "Jakarta, ID"),
    ("tanjung perak", -7.20, 112.73, "Tanjung Perak, ID"),
    ("surabaya", -7.25, 112.75, "Surabaya, ID"),
    ("belawan", 3.79, 98.69, "Belawan, ID"),
    ("medan", 3.59, 98.67, "Medan, ID"),
    ("tanjung emas", -6.95, 110.43, "Tanjung Emas, ID"),
    ("semarang", -6.97, 110.42, "Semarang, ID"),
    ("makassar", -5.14, 119.43, "Makassar, ID"),
    ("batam", 1.12, 104.04, "Batam, ID"),
    ("denpasar", -8.65, 115.22, "Denpasar, ID"),
    ("bali", -8.65, 115.22, "Bali, ID"),
    ("balikpapan", -1.24, 116.85, "Balikpapan, ID"),
    ("pontianak", -0.03, 109.34, "Pontianak, ID"),
    ("manado", 1.48, 124.84, "Manado, ID"),
    ("palembang", -2.99, 104.76, "Palembang, ID"),
]
STAGE_PROGRESS = {0: 0.05, 1: 0.12, 2: 0.30, 3: 0.62, 4: 0.86, 5: 1.0}
CONDITIONAL_RULE_CATALOG = [
    {
        "id": "fumigation",
        "when": "Produk/kategori berbahan kayu atau furniture",
        "doc": "Sertifikat Fumigasi",
        "version": "conditional-v2",
    },
    {
        "id": "insurance",
        "when": "Incoterm CIF atau CIP",
        "doc": "Sertifikat Asuransi Kargo",
        "version": "conditional-v2",
    },
    {
        "id": "un383",
        "when": "HS 8507 / produk baterai lithium",
        "doc": "Laporan Uji UN38.3 / MSDS",
        "version": "conditional-v2",
    },
    {
        "id": "import_declaration",
        "when": "Incoterm DDP atau DAP",
        "doc": "Draft Pemberitahuan Impor (PIB)",
        "version": "conditional-v2",
    },
]


def _resolve_place(text, fallback):
    raw = (text or "").strip().lower()
    if raw:
        for key, lat, lon, label in TRACK_PLACES:
            if key in raw:
                return {"label": label, "lat": lat, "lon": lon}
    key, lat, lon, label = fallback
    return {"label": label, "lat": lat, "lon": lon}


def _tracking_route(s):
    origin = _resolve_place(s["origin"], TRACK_PLACES[0])
    destination = _resolve_place(s["destination"], TRACK_PLACES[12])
    try:
        stage = int(s["stage"] or 0)
    except (TypeError, ValueError):
        stage = 0
    progress = STAGE_PROGRESS.get(max(0, min(stage, len(STAGES) - 1)), 0.05)
    return {
        "origin": origin,
        "destination": destination,
        "progress": progress,
        "stage": stage,
        "stage_name": STAGES[max(0, min(stage, len(STAGES) - 1))],
        "stages": STAGES,
    }


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha256(data):
    if isinstance(data, str):
        data = data.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def _json_hash(obj):
    return _sha256(
        json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    )


def _rule_content_hash(row):
    return _json_hash(
        {
            "hs_code": row["hs_code"],
            "description": row["description"],
            "category": row["category"],
            "permits": row["permits"],
            "notes": row["notes"],
        }
    )


def _role_tokens():
    tokens = {}
    raw = os.environ.get("BOXBRIDGE_ROLE_TOKENS", "").strip()
    if raw:
        try:
            parsed = json.loads(raw)
        except ValueError:
            parsed = {}
        if isinstance(parsed, dict):
            for role, tok in parsed.items():
                if role in ALL_ROLES and isinstance(tok, str) and tok:
                    tokens[tok] = role
    for role in ALL_ROLES:
        tok = os.environ.get(f"BOXBRIDGE_{role.upper()}_TOKEN", "").strip()
        if tok:
            tokens[tok] = role
    if OWNER_TOKEN:
        tokens[OWNER_TOKEN] = "system_admin"
    return tokens


def _role_orgs():
    """Org binding server-side per role token (DA-007). Client header/body ignored."""
    orgs = {r: ("demo" if r in DEMO_ROLES else "default") for r in ALL_ROLES}
    raw = os.environ.get("BOXBRIDGE_ROLE_ORGS", "").strip()
    if raw:
        try:
            parsed = json.loads(raw)
        except ValueError:
            parsed = {}
        if isinstance(parsed, dict):
            for role, org in parsed.items():
                if role in ALL_ROLES and isinstance(org, str) and org.strip():
                    orgs[role] = org.strip()[:64]
    return orgs


def _role_org(role):
    return _role_orgs().get(role, "default")


def _credential_scopes(row):
    raw = (row["scopes"] or "").strip() if row else ""
    if raw:
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                return set(str(x) for x in parsed)
        except ValueError:
            pass
        return set(x.strip() for x in raw.split(",") if x.strip())
    return set(ROLE_PERMS.get(row["role"], set())) if row else set()


def _credential_for_token(conn, raw_token):
    if not raw_token:
        return None
    row = conn.execute(
        "SELECT * FROM role_credentials WHERE token_hash=?", (_sha256(raw_token),)
    ).fetchone()
    if not row:
        return None
    now = now_iso()
    if row["revoked_at"] or (row["expires_at"] and row["expires_at"] < now):
        return None
    if row["role"] not in ALL_ROLES:
        return None
    scopes = _credential_scopes(row)
    allowed = set(ROLE_PERMS.get(row["role"], set()))
    if not scopes or not scopes <= allowed:
        return None
    return row, scopes


def _auth_configured():
    return bool(_role_tokens())


def validate_config():
    """Production/staging fail-fast: demo mati dan auth/secret/encryption wajib."""
    if not IS_HARDENED:
        return
    if DEMO_ENABLED or SEED_DEMO:
        raise RuntimeError(
            "BOXBRIDGE_DEMO/SEED_DEMO harus 0 di production/staging (data demo tidak boleh aktif)."
        )
    if not _auth_configured():
        raise RuntimeError(
            "Production butuh BOXBRIDGE_ROLE_TOKENS atau BOXBRIDGE_OWNER_TOKEN."
        )
    if len(os.environ.get("BOXBRIDGE_SECRET_KEY", "")) < 32:
        raise RuntimeError("Production butuh BOXBRIDGE_SECRET_KEY >= 32 karakter.")
    if not os.environ.get("BOXBRIDGE_ENCRYPTION_KEY"):
        raise RuntimeError(
            "Production butuh BOXBRIDGE_ENCRYPTION_KEY untuk data at rest."
        )


# ---------- Enkripsi at rest (stream HMAC-SHA256 + encrypt-then-MAC, stdlib) ----------
def _at_rest_key():
    raw = os.environ.get("BOXBRIDGE_ENCRYPTION_KEY", "")
    return hashlib.sha256(raw.encode("utf-8")).digest() if raw else None


def _keystream_xor(data, key, nonce):
    out = bytearray()
    counter = 0
    while len(out) < len(data):
        block = hmac.new(
            key, nonce + struct.pack(">Q", counter), hashlib.sha256
        ).digest()
        out.extend(block)
        counter += 1
    return bytes(a ^ b for a, b in zip(data, out))


def encrypt_bytes(data):
    key = _at_rest_key()
    if not key:
        return data
    nonce = secrets.token_bytes(16)
    ct = _keystream_xor(data, key, nonce)
    tag = hmac.new(key, b"boxbridge-enc" + nonce + ct, hashlib.sha256).digest()
    return b"BBENC1" + nonce + tag + ct


def decrypt_bytes(data):
    if not data.startswith(b"BBENC1"):
        return data
    key = _at_rest_key()
    if not key:
        raise RuntimeError(
            "File terenkripsi tapi BOXBRIDGE_ENCRYPTION_KEY tidak diset."
        )
    if len(data) < 6 + 16 + 32:
        raise ValueError("File terenkripsi korup.")
    nonce = data[6:22]
    tag = data[22:54]
    ct = data[54:]
    expect = hmac.new(key, b"boxbridge-enc" + nonce + ct, hashlib.sha256).digest()
    if not hmac.compare_digest(tag, expect):
        raise ValueError("Verifikasi integritas file gagal.")
    return _keystream_xor(ct, key, nonce)


# ---------- TOTP 2FA (RFC 6238, SHA-1, 30 detik, 6 digit) ----------
def _totp_new_secret():
    return base64.b32encode(os.urandom(20)).decode("ascii").rstrip("=")


def _totp_at(secret, counter):
    padded = secret + "=" * ((8 - len(secret) % 8) % 8)
    key = base64.b32decode(padded)
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    off = digest[-1] & 0x0F
    code = (struct.unpack(">I", digest[off : off + 4])[0] & 0x7FFFFFFF) % 1000000
    return f"{code:06d}"


def _totp_match_counter(secret, code):
    code = str(code or "").strip()
    if not secret or not re.fullmatch(r"\d{6}", code):
        return None
    now = int(time.time() // 30)
    try:
        for c in (now - 1, now, now + 1):
            if hmac.compare_digest(_totp_at(secret, c), code):
                return c
    except Exception:
        return None
    return None


def _verify_totp(secret, code):
    return _totp_match_counter(secret, code) is not None


def _encrypt_field(value):
    raw = encrypt_bytes(str(value).encode("utf-8"))
    return "enc1:" + base64.b64encode(raw).decode("ascii")


def _decrypt_field(value):
    text = str(value or "")
    if not text:
        return ""
    if text.startswith("enc1:"):
        return decrypt_bytes(base64.b64decode(text[5:])).decode("utf-8")
    return text


# ---------- Capability token (256-bit, yang disimpan hanya hash) ----------
def _new_cap_token():
    return secrets.token_urlsafe(32)


def _issue_token(conn, sid, token_type, raw=None, org_id="default", expires_days=None):
    raw = raw or _new_cap_token()
    digest = _sha256(raw)
    expires = ""
    if expires_days:
        expires = (datetime.now(timezone.utc) + timedelta(days=expires_days)).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )
    conn.execute(
        "INSERT INTO capability_tokens(token_hash, token_type, shipment_id, org_id, "
        "created_at, expires_at) VALUES (?,?,?,?,?,?)",
        (digest, token_type, sid, org_id, now_iso(), expires),
    )
    return raw, digest


def _resolve_token(conn, raw, token_type):
    if not raw or len(raw) < 20:
        return None
    digest = _sha256(raw)
    row = conn.execute(
        "SELECT * FROM capability_tokens WHERE token_hash=? AND token_type=?",
        (digest, token_type),
    ).fetchone()
    if not row:
        return None
    now = now_iso()
    if row["revoked_at"]:
        return None
    if row["expires_at"] and row["expires_at"] < now:
        return None
    conn.execute(
        "UPDATE capability_tokens SET use_count=use_count+1, last_used_at=? WHERE id=?",
        (now, row["id"]),
    )
    return row["shipment_id"]


# ---------- Audit ledger append-only dengan hash chain ----------
def audit_append(
    conn,
    action,
    actor="system",
    role="",
    entity_type="",
    entity_id="",
    before=None,
    after=None,
    reason="",
    evidence="",
    org_id="default",
):
    prev = conn.execute(
        "SELECT entry_hash FROM audit_log ORDER BY id DESC LIMIT 1"
    ).fetchone()
    prev_hash = prev["entry_hash"] if prev else "GENESIS"
    ts = now_iso()
    payload = {
        "ts": ts,
        "action": action,
        "actor": actor,
        "role": role,
        "entity_type": entity_type,
        "entity_id": str(entity_id),
        "org_id": org_id,
        "before": before,
        "after": after,
        "reason": reason,
        "evidence": evidence,
        "prev_hash": prev_hash,
    }
    entry_hash = _json_hash(payload)
    conn.execute(
        "INSERT INTO audit_log(ts, action, actor, role, entity_type, entity_id, org_id, "
        "before_json, after_json, reason, evidence, prev_hash, entry_hash) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            ts,
            action,
            actor,
            role,
            entity_type,
            str(entity_id),
            org_id,
            json.dumps(before, ensure_ascii=False) if before is not None else "",
            json.dumps(after, ensure_ascii=False) if after is not None else "",
            reason,
            evidence,
            prev_hash,
            entry_hash,
        ),
    )
    return entry_hash


def audit_verify(conn):
    prev = "GENESIS"
    for row in conn.execute("SELECT * FROM audit_log ORDER BY id").fetchall():
        payload = {
            "ts": row["ts"],
            "action": row["action"],
            "actor": row["actor"],
            "role": row["role"],
            "entity_type": row["entity_type"],
            "entity_id": row["entity_id"],
            "org_id": row["org_id"],
            "before": json.loads(row["before_json"]) if row["before_json"] else None,
            "after": json.loads(row["after_json"]) if row["after_json"] else None,
            "reason": row["reason"],
            "evidence": row["evidence"],
            "prev_hash": prev,
        }
        if row["prev_hash"] != prev or _json_hash(payload) != row["entry_hash"]:
            return False, row["id"]
        prev = row["entry_hash"]
    return True, None


def db():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    validate_config()
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    with db() as conn:
        conn.executescript(
            textwrap.dedent("""
            CREATE TABLE IF NOT EXISTS organizations (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS hs_rules (
                hs_code TEXT PRIMARY KEY,
                description TEXT NOT NULL,
                category TEXT NOT NULL,
                permits TEXT NOT NULL,
                notes TEXT DEFAULT '',
                verification_status TEXT NOT NULL DEFAULT 'unverified',
                verified_by TEXT DEFAULT '',
                verified_at TEXT DEFAULT '',
                source TEXT DEFAULT '',
                version INTEGER NOT NULL DEFAULT 1,
                content_hash TEXT DEFAULT '',
                effective_from TEXT DEFAULT '',
                effective_to TEXT DEFAULT '',
                doc_requirements TEXT DEFAULT ''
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
                org_id TEXT NOT NULL DEFAULT 'default',
                data_origin TEXT NOT NULL DEFAULT 'production',
                pilot_id TEXT DEFAULT '',
                currency TEXT NOT NULL DEFAULT 'USD',
                hs_verification_required INTEGER NOT NULL DEFAULT 0,
                assigned_reviewer TEXT DEFAULT '',
                preference_claim INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS docs (
                shipment_id INTEGER NOT NULL REFERENCES shipments(id) ON DELETE CASCADE,
                doc_key TEXT NOT NULL,
                label TEXT NOT NULL,
                required INTEGER NOT NULL DEFAULT 1,
                requirement_status TEXT NOT NULL DEFAULT 'required',
                received INTEGER NOT NULL DEFAULT 0,
                filename TEXT,
                size INTEGER,
                uploaded_at TEXT,
                extract_status TEXT DEFAULT '',
                extract_json TEXT,
                extract_at TEXT,
                extract_meta TEXT DEFAULT '',
                version INTEGER NOT NULL DEFAULT 0,
                sha256 TEXT DEFAULT '',
                storage_path TEXT DEFAULT '',
                PRIMARY KEY (shipment_id, doc_key)
            );
            CREATE TABLE IF NOT EXISTS document_versions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                shipment_id INTEGER NOT NULL REFERENCES shipments(id) ON DELETE CASCADE,
                doc_key TEXT NOT NULL,
                version_no INTEGER NOT NULL,
                filename TEXT NOT NULL,
                size INTEGER NOT NULL,
                sha256 TEXT NOT NULL,
                storage_path TEXT NOT NULL,
                uploaded_by TEXT DEFAULT '',
                created_at TEXT NOT NULL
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
                ts TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS capability_tokens (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                token_hash TEXT UNIQUE NOT NULL,
                token_type TEXT NOT NULL CHECK(token_type IN ('upload','share','review')),
                shipment_id INTEGER NOT NULL REFERENCES shipments(id) ON DELETE CASCADE,
                org_id TEXT NOT NULL DEFAULT 'default',
                scope TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                expires_at TEXT DEFAULT '',
                revoked_at TEXT DEFAULT '',
                last_used_at TEXT DEFAULT '',
                use_count INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts TEXT NOT NULL,
                action TEXT NOT NULL,
                actor TEXT DEFAULT '',
                role TEXT DEFAULT '',
                entity_type TEXT DEFAULT '',
                entity_id TEXT DEFAULT '',
                org_id TEXT DEFAULT 'default',
                before_json TEXT DEFAULT '',
                after_json TEXT DEFAULT '',
                reason TEXT DEFAULT '',
                evidence TEXT DEFAULT '',
                prev_hash TEXT NOT NULL,
                entry_hash TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS waivers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                shipment_id INTEGER NOT NULL REFERENCES shipments(id) ON DELETE CASCADE,
                stage INTEGER NOT NULL,
                finding_text TEXT NOT NULL,
                role TEXT NOT NULL,
                reason TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                evidence TEXT NOT NULL,
                created_by TEXT NOT NULL,
                created_at TEXT NOT NULL,
                revoked_at TEXT DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS shipment_evidence (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                shipment_id INTEGER NOT NULL REFERENCES shipments(id) ON DELETE CASCADE,
                stage INTEGER NOT NULL,
                kind TEXT NOT NULL,
                note TEXT NOT NULL,
                evidence_ref TEXT DEFAULT '',
                verified INTEGER NOT NULL DEFAULT 0,
                created_by TEXT DEFAULT '',
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS rule_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                hs_code TEXT NOT NULL,
                version INTEGER NOT NULL,
                content_hash TEXT NOT NULL,
                snapshot_json TEXT NOT NULL,
                changed_by TEXT DEFAULT '',
                change_reason TEXT DEFAULT '',
                changed_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS rule_verifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                hs_code TEXT NOT NULL,
                action TEXT NOT NULL CHECK (action IN ('verified', 'unverified', 'reset')),
                actor TEXT NOT NULL,
                note TEXT NOT NULL DEFAULT '',
                ts TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS idempotency_keys (
                key TEXT NOT NULL,
                org_id TEXT NOT NULL,
                path TEXT NOT NULL,
                status INTEGER NOT NULL,
                response_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                PRIMARY KEY (key, org_id, path)
            );
            CREATE TABLE IF NOT EXISTS ocr_jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                shipment_id INTEGER NOT NULL REFERENCES shipments(id) ON DELETE CASCADE,
                doc_key TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'queued',
                attempts INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                started_at TEXT DEFAULT '',
                finished_at TEXT DEFAULT '',
                error TEXT DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version TEXT PRIMARY KEY,
                applied_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS exchange_rates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                base TEXT NOT NULL,
                quote TEXT NOT NULL,
                rate TEXT NOT NULL,
                source TEXT NOT NULL,
                effective_at TEXT NOT NULL,
                created_by TEXT DEFAULT '',
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS hs_classifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                shipment_id INTEGER NOT NULL REFERENCES shipments(id) ON DELETE CASCADE,
                hs_code TEXT NOT NULL,
                confidence REAL NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('candidate','manual_review','confirmed','rejected')),
                attributes_json TEXT NOT NULL,
                evidence TEXT NOT NULL,
                created_by TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                reviewed_by TEXT DEFAULT '',
                reviewed_at TEXT DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS regulatory_updates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                hs_code TEXT NOT NULL,
                proposed_json TEXT NOT NULL,
                source TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','approved','rejected')),
                diff_json TEXT DEFAULT '',
                submitted_by TEXT DEFAULT '',
                reviewed_by TEXT DEFAULT '',
                review_note TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                reviewed_at TEXT DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS field_overrides (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                shipment_id INTEGER NOT NULL REFERENCES shipments(id) ON DELETE CASCADE,
                doc_key TEXT NOT NULL,
                field TEXT NOT NULL,
                original_value TEXT DEFAULT '',
                override_value TEXT NOT NULL,
                reason TEXT NOT NULL,
                actor TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS entity_aliases (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                entity_type TEXT NOT NULL,
                alias TEXT NOT NULL,
                canonical TEXT NOT NULL,
                approved_by TEXT NOT NULL,
                source TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(entity_type, alias)
            );
            CREATE TABLE IF NOT EXISTS rate_limit_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                bucket TEXT NOT NULL,
                client_key TEXT NOT NULL,
                ts REAL NOT NULL,
                blocked INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS remediation_tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                shipment_id INTEGER NOT NULL REFERENCES shipments(id) ON DELETE CASCADE,
                org_id TEXT NOT NULL DEFAULT 'default',
                finding_text TEXT NOT NULL,
                assignee TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open','in_progress','resolved','reopened')),
                due_at TEXT DEFAULT '',
                evidence TEXT DEFAULT '',
                reason TEXT DEFAULT '',
                created_by TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                resolved_at TEXT DEFAULT '',
                resolved_version INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS workflow_deadlines (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                org_id TEXT NOT NULL DEFAULT 'default',
                stage INTEGER NOT NULL,
                hours REAL NOT NULL,
                active INTEGER NOT NULL DEFAULT 1,
                updated_by TEXT DEFAULT '',
                updated_at TEXT NOT NULL,
                UNIQUE(org_id, stage)
            );
            CREATE TABLE IF NOT EXISTS shipment_deadlines (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                shipment_id INTEGER NOT NULL REFERENCES shipments(id) ON DELETE CASCADE,
                stage INTEGER NOT NULL,
                due_at TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(shipment_id, stage)
            );
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                shipment_id INTEGER NOT NULL REFERENCES shipments(id) ON DELETE CASCADE,
                org_id TEXT NOT NULL DEFAULT 'default',
                kind TEXT NOT NULL,
                recipient TEXT NOT NULL,
                subject TEXT NOT NULL,
                body TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','sent','failed')),
                attempts INTEGER NOT NULL DEFAULT 0,
                dedup_key TEXT UNIQUE NOT NULL,
                error TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                sent_at TEXT DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS partners (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                org_id TEXT NOT NULL DEFAULT 'default',
                kind TEXT NOT NULL CHECK(kind IN ('supplier','importer','broker','partner')),
                name TEXT NOT NULL,
                canonical_name TEXT NOT NULL,
                verified_status TEXT NOT NULL DEFAULT 'unverified',
                verified_by TEXT DEFAULT '',
                verified_source TEXT DEFAULT '',
                verified_at TEXT DEFAULT '',
                attrs_json TEXT DEFAULT '{}',
                created_by TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(org_id, kind, canonical_name)
            );
            CREATE TABLE IF NOT EXISTS tracking_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                shipment_id INTEGER NOT NULL REFERENCES shipments(id) ON DELETE CASCADE,
                provider TEXT NOT NULL,
                external_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT '',
                occurred_at TEXT NOT NULL,
                received_at TEXT NOT NULL,
                payload_json TEXT DEFAULT '{}',
                dedup_hash TEXT UNIQUE NOT NULL,
                verified INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS tracking_provider_errors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                shipment_id INTEGER NOT NULL REFERENCES shipments(id) ON DELETE CASCADE,
                provider TEXT NOT NULL,
                error TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS comments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                org_id TEXT NOT NULL DEFAULT 'default',
                shipment_id INTEGER NOT NULL REFERENCES shipments(id) ON DELETE CASCADE,
                author TEXT NOT NULL,
                body TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT DEFAULT '',
                deleted_at TEXT DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS user_profiles (
                org_id TEXT NOT NULL DEFAULT 'default',
                actor TEXT NOT NULL,
                display_name TEXT DEFAULT '',
                email TEXT DEFAULT '',
                company TEXT DEFAULT '',
                job_title TEXT DEFAULT '',
                timezone TEXT DEFAULT '',
                language TEXT DEFAULT 'id',
                updated_at TEXT DEFAULT '',
                PRIMARY KEY (org_id, actor)
            );
            CREATE TABLE IF NOT EXISTS app_users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                org_id TEXT NOT NULL DEFAULT 'default',
                name TEXT NOT NULL,
                email TEXT NOT NULL,
                role TEXT NOT NULL,
                token_hash TEXT NOT NULL UNIQUE,
                token_hint TEXT DEFAULT '',
                active INTEGER NOT NULL DEFAULT 1,
                twofa_enabled INTEGER NOT NULL DEFAULT 0,
                twofa_secret TEXT DEFAULT '',
                last_login_at TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(org_id, email)
            );
            CREATE TABLE IF NOT EXISTS user_recovery_codes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES app_users(id) ON DELETE CASCADE,
                code_hash TEXT NOT NULL,
                used_at TEXT DEFAULT '',
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS tracking_tokens (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                token_hash TEXT UNIQUE NOT NULL,
                shipment_id INTEGER NOT NULL REFERENCES shipments(id) ON DELETE CASCADE,
                org_id TEXT NOT NULL DEFAULT 'default',
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                revoked_at TEXT DEFAULT '',
                last_used_at TEXT DEFAULT '',
                use_count INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS webhook_nonces (
                nonce TEXT PRIMARY KEY,
                seen_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS import_permits (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                org_id TEXT NOT NULL DEFAULT 'default',
                hs_code TEXT NOT NULL DEFAULT '',
                permit_code TEXT NOT NULL,
                holder TEXT NOT NULL DEFAULT '',
                issuer TEXT NOT NULL DEFAULT '',
                scope TEXT NOT NULL DEFAULT '',
                valid_from TEXT DEFAULT '',
                valid_until TEXT NOT NULL,
                evidence TEXT NOT NULL,
                created_by TEXT DEFAULT '',
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS role_credentials (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                token_hash TEXT UNIQUE NOT NULL,
                role TEXT NOT NULL,
                org_id TEXT NOT NULL DEFAULT 'default',
                scopes TEXT NOT NULL DEFAULT '',
                label TEXT DEFAULT '',
                created_by TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                expires_at TEXT DEFAULT '',
                revoked_at TEXT DEFAULT '',
                last_used_at TEXT DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS notification_preferences (
                org_id TEXT NOT NULL DEFAULT 'default',
                actor TEXT NOT NULL,
                channel TEXT NOT NULL,
                enabled INTEGER NOT NULL DEFAULT 1,
                updated_at TEXT DEFAULT '',
                PRIMARY KEY (org_id, actor, channel)
            );
            CREATE TABLE IF NOT EXISTS notification_callbacks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id TEXT UNIQUE NOT NULL,
                provider_message_id TEXT NOT NULL,
                status TEXT NOT NULL,
                payload_json TEXT DEFAULT '',
                received_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS org_profiles (
                org_id TEXT PRIMARY KEY,
                importer_type TEXT DEFAULT '',
                nib TEXT DEFAULT '',
                business_activity TEXT DEFAULT '',
                import_purpose TEXT DEFAULT '',
                profile_verified_at TEXT DEFAULT '',
                verification_source TEXT DEFAULT '',
                updated_by TEXT DEFAULT '',
                updated_at TEXT DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS permit_alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                permit_id INTEGER NOT NULL REFERENCES import_permits(id) ON DELETE CASCADE,
                org_id TEXT NOT NULL DEFAULT 'default',
                kind TEXT NOT NULL,
                due_date TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(permit_id, kind, due_date)
            );
        """)
        )
        conn.execute(
            "INSERT OR IGNORE INTO organizations(id, name, created_at) VALUES ('default','Default Org',?)",
            (now_iso(),),
        )
        # Migrasi ringan untuk DB lama.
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
            ("org_id", "TEXT NOT NULL DEFAULT 'default'"),
            ("data_origin", "TEXT NOT NULL DEFAULT 'production'"),
            ("pilot_id", "TEXT DEFAULT ''"),
            ("currency", "TEXT NOT NULL DEFAULT 'USD'"),
            ("hs_verification_required", "INTEGER NOT NULL DEFAULT 0"),
            ("version", "INTEGER NOT NULL DEFAULT 1"),
            ("assigned_reviewer", "TEXT DEFAULT ''"),
        ):
            if col not in ship_cols:
                conn.execute(f"ALTER TABLE shipments ADD COLUMN {col} {ddl}")
        for col, ddl in (
            ("extract_status", "TEXT DEFAULT ''"),
            ("extract_json", "TEXT"),
            ("extract_at", "TEXT"),
            ("extract_meta", "TEXT DEFAULT ''"),
            ("requirement_status", "TEXT NOT NULL DEFAULT 'required'"),
            ("version", "INTEGER NOT NULL DEFAULT 0"),
            ("sha256", "TEXT DEFAULT ''"),
            ("storage_path", "TEXT DEFAULT ''"),
            ("reason", "TEXT DEFAULT ''"),
            ("source", "TEXT DEFAULT ''"),
            ("effective_date", "TEXT DEFAULT ''"),
            ("rule_version", "TEXT DEFAULT ''"),
        ):
            if col not in cols:
                conn.execute(f"ALTER TABLE docs ADD COLUMN {col} {ddl}")
        # Index performa query populer (BB-036).
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_ship_org_origin ON shipments(org_id, data_origin, id)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_cap_ship ON capability_tokens(shipment_id, token_type)"
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_audit_ts ON audit_log(ts)")
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_reviews_ship ON finding_reviews(shipment_id, id)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_comment_ship ON comments(shipment_id, id)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_ocr_status ON ocr_jobs(status, id)"
        )
        rem_cols = {
            r["name"] for r in conn.execute("PRAGMA table_info(remediation_tasks)")
        }
        if "resolved_version" not in rem_cols:
            conn.execute(
                "ALTER TABLE remediation_tasks ADD COLUMN resolved_version INTEGER NOT NULL DEFAULT 0"
            )
        rule_cols = {r["name"] for r in conn.execute("PRAGMA table_info(hs_rules)")}
        for col, ddl in (
            ("verification_status", "TEXT NOT NULL DEFAULT 'unverified'"),
            ("verified_by", "TEXT DEFAULT ''"),
            ("verified_at", "TEXT DEFAULT ''"),
            ("source", "TEXT DEFAULT ''"),
            ("version", "INTEGER NOT NULL DEFAULT 1"),
            ("content_hash", "TEXT DEFAULT ''"),
            ("effective_from", "TEXT DEFAULT ''"),
            ("effective_to", "TEXT DEFAULT ''"),
            ("doc_requirements", "TEXT DEFAULT ''"),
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
        conn.execute("UPDATE hs_rules SET data_defaults=1 WHERE 1=0") if False else None
        # finding_reviews lama punya UNIQUE(shipment_id, finding_text): migrasi ke append-only.
        sql = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='finding_reviews'"
        ).fetchone()
        if sql and "UNIQUE" in (sql["sql"] or "").upper():
            conn.executescript(
                """
                ALTER TABLE finding_reviews RENAME TO finding_reviews_old;
                CREATE TABLE finding_reviews (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    shipment_id INTEGER NOT NULL REFERENCES shipments(id) ON DELETE CASCADE,
                    finding_text TEXT NOT NULL,
                    level TEXT NOT NULL,
                    doc_key TEXT DEFAULT '',
                    decision TEXT NOT NULL CHECK(decision IN ('confirm','dismiss','override')),
                    note TEXT DEFAULT '',
                    reviewer TEXT NOT NULL,
                    ts TEXT NOT NULL
                );
                INSERT INTO finding_reviews(id, shipment_id, finding_text, level, doc_key,
                    decision, note, reviewer, ts)
                    SELECT id, shipment_id, finding_text, level, doc_key, decision, note, reviewer, ts
                    FROM finding_reviews_old;
                DROP TABLE finding_reviews_old;
                """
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
        # Backfill content_hash/version utk rule lama.
        for r in conn.execute(
            "SELECT * FROM hs_rules WHERE content_hash IS NULL OR content_hash=''"
        ).fetchall():
            h = _rule_content_hash(dict(r))
            conn.execute(
                "UPDATE hs_rules SET content_hash=?, version=COALESCE(version,1) WHERE hs_code=?",
                (h, r["hs_code"]),
            )
        # Backfill rule_history agar audit 'as-of' tanggal lama dapat dijawab (BB-019).
        for rh in conn.execute("SELECT * FROM hs_rules").fetchall():
            has_hist = conn.execute(
                "SELECT 1 FROM rule_history WHERE hs_code=? LIMIT 1", (rh["hs_code"],)
            ).fetchone()
            if not has_hist:
                snap = {
                    "hs_code": rh["hs_code"],
                    "description": rh["description"],
                    "category": rh["category"],
                    "permits": json.loads(rh["permits"])
                    if isinstance(rh["permits"], str)
                    else rh["permits"],
                    "notes": rh["notes"] or "",
                }
                conn.execute(
                    "INSERT INTO rule_history(hs_code, version, content_hash, snapshot_json, changed_by, change_reason, changed_at) VALUES (?,?,?,?,?,?,?)",
                    (
                        rh["hs_code"],
                        int(rh["version"] or 1),
                        rh["content_hash"] or _rule_content_hash(dict(rh)),
                        json.dumps(snap, ensure_ascii=False),
                        rh["source"] or "seed",
                        "baseline",
                        rh["effective_from"] or "2026-01-01T00:00:00Z",
                    ),
                )
        # Migrasi token lama (plaintext) -> hash + capability_tokens.
        for r in conn.execute("SELECT * FROM shipments").fetchall():
            org = r["org_id"] or "default"
            for col, typ in (
                ("token", "upload"),
                ("share_token", "share"),
                ("review_token", "review"),
            ):
                val = r[col]
                if val and len(val) != 64:
                    digest = _sha256(val)
                    exists = conn.execute(
                        "SELECT 1 FROM capability_tokens WHERE token_hash=?", (digest,)
                    ).fetchone()
                    if not exists:
                        conn.execute(
                            "INSERT INTO capability_tokens(token_hash, token_type, shipment_id, org_id, created_at, scope) "
                            "VALUES (?,?,?,?,?,'legacy-migrated')",
                            (digest, typ, r["id"], org, now_iso()),
                        )
                    conn.execute(
                        f"UPDATE shipments SET {col}=? WHERE id=?",  # nosec B608
                        (digest, r["id"]),  # nosec B608 - col dari daftar kolom internal
                    )
                elif not val and col == "share_token":
                    _raw, digest = _issue_token(conn, r["id"], typ, org_id=org)
                    conn.execute(
                        "UPDATE shipments SET share_token=? WHERE id=?",
                        (digest, r["id"]),
                    )
                elif not val and col == "review_token":
                    _raw, digest = _issue_token(conn, r["id"], typ, org_id=org)
                    conn.execute(
                        "UPDATE shipments SET review_token=? WHERE id=?",
                        (digest, r["id"]),
                    )
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_shipments_review_token "
            "ON shipments(review_token)"
        )
        if ALLOW_DEMO_RESET and DEMO_ENABLED:
            conn.execute("DELETE FROM capability_tokens")
            conn.execute("DELETE FROM finding_reviews")
            conn.execute("DELETE FROM events")
            conn.execute("DELETE FROM document_versions")
            conn.execute("DELETE FROM docs")
            conn.execute("DELETE FROM shipments")
        if (
            SEED_DEMO
            and conn.execute(
                "SELECT COUNT(*) FROM shipments WHERE data_origin='demo'"
            ).fetchone()[0]
            == 0
            and conn.execute("SELECT COUNT(*) FROM shipments").fetchone()[0] == 0
        ):
            _seed_demo(conn)
        # Backfill rule_history setelah rule seed/import ada di DB.
        for rh in conn.execute("SELECT * FROM hs_rules").fetchall():
            has_hist = conn.execute(
                "SELECT 1 FROM rule_history WHERE hs_code=? LIMIT 1", (rh["hs_code"],)
            ).fetchone()
            if not has_hist:
                snap = {
                    "hs_code": rh["hs_code"],
                    "description": rh["description"],
                    "category": rh["category"],
                    "permits": json.loads(rh["permits"])
                    if isinstance(rh["permits"], str)
                    else rh["permits"],
                    "notes": rh["notes"] or "",
                }
                conn.execute(
                    "INSERT INTO rule_history(hs_code, version, content_hash, snapshot_json, changed_by, change_reason, changed_at) VALUES (?,?,?,?,?,?,?)",
                    (
                        rh["hs_code"],
                        int(rh["version"] or 1),
                        rh["content_hash"] or _rule_content_hash(dict(rh)),
                        json.dumps(snap, ensure_ascii=False),
                        rh["source"] or "seed",
                        "baseline",
                        "2026-01-01T00:00:00Z",
                    ),
                )

        def _add_col(table, col, ddl):
            names = {r["name"] for r in conn.execute(f"PRAGMA table_info({table})")}
            if col not in names:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")

        for col, ddl in (
            ("session_version", "INTEGER NOT NULL DEFAULT 1"),
            ("last_totp_counter", "INTEGER NOT NULL DEFAULT 0"),
            ("twofa_pending_secret", "TEXT DEFAULT ''"),
        ):
            _add_col("app_users", col, ddl)
        for col, ddl in (
            ("org_id", "TEXT NOT NULL DEFAULT 'default'"),
            ("source_hash", "TEXT DEFAULT ''"),
            ("jurisdiction", "TEXT DEFAULT ''"),
            ("effective_date", "TEXT DEFAULT ''"),
        ):
            _add_col("regulatory_updates", col, ddl)
        for col, ddl in (
            ("source_authenticated", "INTEGER NOT NULL DEFAULT 0"),
            ("raw_sha256", "TEXT DEFAULT ''"),
        ):
            _add_col("tracking_events", col, ddl)
        for col, ddl in (
            ("locked_until", "TEXT DEFAULT ''"),
            ("worker_id", "TEXT DEFAULT ''"),
            ("next_attempt_at", "TEXT DEFAULT ''"),
            ("provider_message_id", "TEXT DEFAULT ''"),
            ("provider_status", "TEXT DEFAULT ''"),
            ("last_response", "TEXT DEFAULT ''"),
        ):
            _add_col("notifications", col, ddl)
        _add_col("shipments", "preference_claim", "INTEGER NOT NULL DEFAULT 0")
        for col, ddl in (
            ("first_approved_by", "TEXT DEFAULT ''"),
            ("first_approved_at", "TEXT DEFAULT ''"),
            ("first_approval_note", "TEXT DEFAULT ''"),
            ("second_approved_by", "TEXT DEFAULT ''"),
            ("second_approved_at", "TEXT DEFAULT ''"),
            ("second_approval_note", "TEXT DEFAULT ''"),
        ):
            _add_col("regulatory_updates", col, ddl)
        for col, ddl in (
            ("jurisdiction", "TEXT DEFAULT ''"),
            ("regulation_number", "TEXT DEFAULT ''"),
            ("article_or_attachment", "TEXT DEFAULT ''"),
            ("official_source_url", "TEXT DEFAULT ''"),
            ("product_scope", "TEXT DEFAULT ''"),
            ("business_condition", "TEXT DEFAULT ''"),
        ):
            _add_col("hs_rules", col, ddl)
        # Rebuild notifications table when old CHECK lacks processing/dead_letter.
        row_sql = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='notifications'"
        ).fetchone()
        if row_sql and "'dead_letter'" not in (row_sql["sql"] or ""):
            conn.executescript(
                """BEGIN;
                CREATE TABLE notifications_new (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    shipment_id INTEGER NOT NULL REFERENCES shipments(id) ON DELETE CASCADE,
                    org_id TEXT NOT NULL DEFAULT 'default',
                    kind TEXT NOT NULL,
                    recipient TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    body TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','processing','sent','failed','dead_letter')),
                    attempts INTEGER NOT NULL DEFAULT 0,
                    dedup_key TEXT UNIQUE NOT NULL,
                    error TEXT DEFAULT '',
                    created_at TEXT NOT NULL,
                    sent_at TEXT DEFAULT '',
                    locked_until TEXT DEFAULT '',
                    worker_id TEXT DEFAULT '',
                    next_attempt_at TEXT DEFAULT '',
                    provider_message_id TEXT DEFAULT '',
                    provider_status TEXT DEFAULT '',
                    last_response TEXT DEFAULT ''
                );
                INSERT INTO notifications_new(id, shipment_id, org_id, kind, recipient, subject, body, status, attempts, dedup_key, error, created_at, sent_at, locked_until, worker_id, next_attempt_at, provider_message_id, provider_status, last_response)
                SELECT id, shipment_id, org_id, kind, recipient, subject, body, status, attempts, dedup_key, error, created_at, sent_at,
                       COALESCE(locked_until,''), COALESCE(worker_id,''), COALESCE(next_attempt_at,''), COALESCE(provider_message_id,''), COALESCE(provider_status,''), COALESCE(last_response,'')
                FROM notifications;
                DROP TABLE notifications;
                ALTER TABLE notifications_new RENAME TO notifications;
                COMMIT;"""
            )
        conn.execute(
            "INSERT OR IGNORE INTO schema_migrations(version, applied_at) VALUES ('v11-features', ?)",
            (now_iso(),),
        )
        conn.execute(
            "INSERT OR IGNORE INTO schema_migrations(version, applied_at) VALUES ('v12-audit', ?)",
            (now_iso(),),
        )
        conn.execute(
            "INSERT OR IGNORE INTO schema_migrations(version, applied_at) VALUES ('v13-hardening', ?)",
            (now_iso(),),
        )
        conn.commit()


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
        role="system_admin",
    )
    # Demo hanya untuk lingkungan non-production: tandai rule demo terverifikasi
    # agar alur Clean Dispatch demo tetap bisa dipamerkan tanpa mengklaim broker nyata.
    conn.execute(
        "UPDATE hs_rules SET verification_status='broker-verified', verified_by='Demo Seed (bukan broker nyata)', verified_at=?, source='demo seed' WHERE hs_code='8541.43.00'",
        (now_iso(),),
    )
    conn.commit()
    folder = os.path.join(UPLOAD_DIR, str(s1["id"]))
    os.makedirs(folder, exist_ok=True)
    s1_rule = _get_rule(conn, "8541.43.00")
    s1_row = dict(
        conn.execute("SELECT * FROM shipments WHERE id=?", (s1["id"],)).fetchone()
    )
    for req in _evaluate_requirements(conn, s1_row, s1_rule):
        if not req.get("required") or req.get("status") == "not_applicable":
            continue
        key = req["doc_key"]
        raw = _demo_doc_text(
            key, "PT Sinar Nusantara", "8541.43.00", 100, 18000.0
        ).encode("utf-8")
        filename = f"{key}_demo.txt"
        rel = f"{s1['id']}/{key}__v1__{filename}"
        with open(os.path.join(UPLOAD_DIR, rel), "wb") as fh:
            fh.write(encrypt_bytes(raw))
        conn.execute(
            "INSERT INTO document_versions(shipment_id, doc_key, version_no, filename, size, sha256, storage_path, uploaded_by, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
            (
                s1["id"],
                key,
                1,
                filename,
                len(raw),
                _sha256(raw),
                rel,
                "demo",
                now_iso(),
            ),
        )
        conn.execute(
            "UPDATE docs SET received=1, filename=?, size=?, uploaded_at=?, version=1, sha256=?, storage_path=? WHERE shipment_id=? AND doc_key=?",
            (filename, len(raw), now_iso(), _sha256(raw), rel, s1["id"], key),
        )
        conn.commit()
        _extract_doc(conn, s1["id"], key)
    _advance(conn, s1["id"], actor="demo", role="system_admin")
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
    folder2 = os.path.join(UPLOAD_DIR, str(s2["id"]))
    os.makedirs(folder2, exist_ok=True)
    scan_src = os.path.join(SEED_ASSETS_DIR, "invoice_scan_demo.pdf")
    scan_name = "invoice_demo_scan.pdf"
    with open(scan_src, "rb") as fh:
        scan_raw = fh.read()
    rel2 = f"{s2['id']}/invoice__v1__{scan_name}"
    with open(os.path.join(UPLOAD_DIR, rel2), "wb") as fh:
        fh.write(encrypt_bytes(scan_raw))
    conn.execute(
        "INSERT INTO document_versions(shipment_id, doc_key, version_no, filename, size, sha256, storage_path, uploaded_by, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
        (
            s2["id"],
            "invoice",
            1,
            scan_name,
            len(scan_raw),
            _sha256(scan_raw),
            rel2,
            "demo",
            now_iso(),
        ),
    )
    conn.execute(
        "UPDATE docs SET received=1, filename=?, size=?, uploaded_at=?, version=1, sha256=?, storage_path=? WHERE shipment_id=? AND doc_key=?",
        (
            scan_name,
            len(scan_raw),
            now_iso(),
            _sha256(scan_raw),
            rel2,
            s2["id"],
            "invoice",
        ),
    )
    conn.commit()
    _extract_doc(conn, s2["id"], "invoice")
    pl_raw = _demo_doc_text(
        "packing_list",
        "PT Sinar Nusantara",
        "3304.99.00",
        2000,
        9000.0,
        gross_weight=420,
    ).encode("utf-8")
    pl_name = "packing_list_demo.txt"
    rel3 = f"{s2['id']}/packing_list__v1__{pl_name}"
    with open(os.path.join(UPLOAD_DIR, rel3), "wb") as fh:
        fh.write(encrypt_bytes(pl_raw))
    conn.execute(
        "INSERT INTO document_versions(shipment_id, doc_key, version_no, filename, size, sha256, storage_path, uploaded_by, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
        (
            s2["id"],
            "packing_list",
            1,
            pl_name,
            len(pl_raw),
            _sha256(pl_raw),
            rel3,
            "demo",
            now_iso(),
        ),
    )
    conn.execute(
        "UPDATE docs SET received=1, filename=?, size=?, uploaded_at=?, version=1, sha256=?, storage_path=? WHERE shipment_id=? AND doc_key=?",
        (
            pl_name,
            len(pl_raw),
            now_iso(),
            _sha256(pl_raw),
            rel3,
            s2["id"],
            "packing_list",
        ),
    )
    conn.commit()
    _extract_doc(conn, s2["id"], "packing_list")
    demo_events = {
        s1["id"]: [
            (
                "demo-sim",
                "SZX-001",
                "departed",
                "Export cleared Shenzhen",
                "2026-12-28T08:00:00Z",
            ),
            (
                "demo-sim",
                "SZX-002",
                "arrived",
                "Consolidated at Shenzhen port",
                "2026-12-29T10:30:00Z",
            ),
        ],
        s2["id"]: [
            (
                "demo-sim",
                "GZ-001",
                "booking",
                "Booking confirmed at Guangzhou",
                "2026-12-30T09:00:00Z",
            ),
        ],
    }
    for sid, events in demo_events.items():
        for provider, ext, etype, status, occurred in events:
            dedup = _sha256(f"{provider}|{ext}|{etype}|{status}|{occurred}")
            conn.execute(
                "INSERT OR IGNORE INTO tracking_events(shipment_id, provider, external_id, event_type, status, occurred_at, received_at, payload_json, dedup_hash, verified) VALUES (?,?,?,?,?,?,?,?,?,0)",
                (
                    sid,
                    provider,
                    ext,
                    etype,
                    status,
                    occurred,
                    now_iso(),
                    json.dumps({"demo": True}, ensure_ascii=False),
                    dedup,
                ),
            )
    conn.commit()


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
        raw = rule.get("doc_requirements") or ""
        if raw:
            try:
                custom = json.loads(raw)
                if isinstance(custom, list) and custom:
                    out = []
                    for item in custom:
                        k = str(item.get("doc_key", "")).strip()
                        label = str(item.get("label", k)).strip()
                        if k and re.fullmatch(r"[a-z0-9_]+", k):
                            out.append((k, label, 1 if item.get("required", 1) else 0))
                    if out:
                        docs = out
            except (TypeError, ValueError):
                pass
        for permit in rule["permits"]:
            if permit in PERMIT_DOCS:
                label = PERMIT_DOCS[permit][0]
                key = "permit_" + permit.lower().replace("-", "_")
                docs.append((key, label, 1))
    return docs


def _conditional_requirements(s, rule):
    """Requirement kondisional deterministik (BB-018).

    Setiap item membawa alasan, source, effective_date, versi rule. Kondisi hanya
    memakai field shipment/rule yang persisten agar hasil bisa direproduksi.
    """
    out = []
    product = (s["product"] or "").lower()
    hs = s["hs_code"] or ""
    cat = (rule or {}).get("category", "").lower()
    if any(k in product for k in ("kayu", "wood", "furniture", "furnitur")) or (
        "kayu" in cat or "wood" in cat
    ):
        out.append(
            {
                "doc_key": "fumigation",
                "label": "Sertifikat Fumigasi",
                "reason": "Produk berbahan kayu/furnitur membutuhkan fumigasi (kondisi produk/kategori).",
                "source": "BOXBRIDGE-CONDITIONAL-RULES",
                "effective_date": "2026-01-01",
                "rule_version": "conditional-v1",
            }
        )
    if (s["incoterm"] or "").upper() in ("CIF", "CIP"):
        out.append(
            {
                "doc_key": "insurance",
                "label": "Sertifikat Asuransi Kargo",
                "reason": f"Incoterm {s['incoterm']} mewajibkan penjual menanggung asuransi pengiriman.",
                "source": "BOXBRIDGE-CONDITIONAL-RULES",
                "effective_date": "2026-01-01",
                "rule_version": "conditional-v2",
            }
        )
    if hs.startswith("8507") or any(
        k in product for k in ("baterai", "battery", "lithium", "power bank")
    ):
        out.append(
            {
                "doc_key": "un383",
                "label": "Laporan Uji UN38.3 / MSDS",
                "reason": "Baterai lithium membutuhkan laporan UN38.3 dan MSDS untuk pengangkutan.",
                "source": "BOXBRIDGE-CONDITIONAL-RULES",
                "effective_date": "2026-01-01",
                "rule_version": "conditional-v2",
            }
        )
    if (s["incoterm"] or "").upper() in ("DDP", "DAP"):
        out.append(
            {
                "doc_key": "import_declaration",
                "label": "Draft Pemberitahuan Impor (PIB)",
                "reason": f"Incoterm {s['incoterm']} menempatkan kewajiban kepabeanan pada penjual.",
                "source": "BOXBRIDGE-CONDITIONAL-RULES",
                "effective_date": "2026-01-01",
                "rule_version": "conditional-v2",
            }
        )
    return out


def _evaluate_requirements(conn, s, rule):
    reqs = []
    rule_source = (rule or {}).get("source") or ""
    rule_version = str((rule or {}).get("version") or "")
    eff = (rule or {}).get("effective_from") or ""
    unknown = rule is None
    for k, label in BASE_DOCS:
        reqs.append(
            {
                "doc_key": k,
                "label": label,
                "required": 1,
                "status": "unknown" if unknown else "required",
                "reason": "Dokumen dasar wajib semua shipment impor.",
                "source": "BOXBRIDGE-BASE-DOCS" if not unknown else "UNKNOWN-RULE",
                "effective_date": "2026-01-01",
                "rule_version": "base-v1",
            }
        )
    if rule:
        raw = rule.get("doc_requirements") or ""
        if raw:
            try:
                custom = json.loads(raw)
                if isinstance(custom, list) and custom:
                    reqs = []
                    for item in custom:
                        k = str(item.get("doc_key", "")).strip()
                        if not k or not re.fullmatch(r"[a-z0-9_]+", k):
                            continue
                        reqs.append(
                            {
                                "doc_key": k,
                                "label": str(item.get("label", k)),
                                "required": 1 if item.get("required", 1) else 0,
                                "status": "required"
                                if item.get("required", 1)
                                else "not_applicable",
                                "reason": str(
                                    item.get("reason", "Konfigurasi rule HS.")
                                ),
                                "source": rule_source,
                                "effective_date": eff or "2026-01-01",
                                "rule_version": rule_version,
                            }
                        )
            except (TypeError, ValueError):
                pass
        for permit in rule["permits"]:
            if permit in PERMIT_DOCS:
                label = PERMIT_DOCS[permit][0]
                key = "permit_" + permit.lower().replace("-", "_")
                reqs.append(
                    {
                        "doc_key": key,
                        "label": label,
                        "required": 1,
                        "status": "required",
                        "reason": f"Izin {permit} diwajibkan oleh rule HS {s['hs_code']}.",
                        "source": rule_source,
                        "effective_date": eff or "2026-01-01",
                        "rule_version": rule_version,
                    }
                )
    seen = {r["doc_key"] for r in reqs}
    if "coo" not in seen:
        reqs.append(
            {
                "doc_key": "coo",
                "label": "Certificate of Origin (COO)",
                "required": 1,
                "status": "unknown" if unknown else "required",
                "reason": "Dokumen asal barang umum untuk transaksi impor (bukan otomatis Form E preferensial).",
                "source": "BOXBRIDGE-CONDITIONAL-RULES",
                "effective_date": "2026-01-01",
                "rule_version": "conditional-v3",
            }
        )
    if "api" not in seen:
        prof = None
        if conn is not None:
            prof = conn.execute(
                "SELECT * FROM org_profiles WHERE org_id=?",
                (s["org_id"] or "default",),
            ).fetchone()
        ptype = (prof["importer_type"] if prof else "") or ""
        verified = bool(
            prof and prof["profile_verified_at"] and prof["verification_source"]
        )
        if ptype == "not_required":
            reqs.append(
                {
                    "doc_key": "api",
                    "label": "Import License (API)",
                    "required": 0,
                    "status": "not_applicable",
                    "reason": "Profil organisasi menyatakan API tidak diperlukan untuk impor ini.",
                    "source": "ORG-PROFILE",
                    "effective_date": "2026-01-01",
                    "rule_version": "conditional-v3",
                }
            )
        elif verified and ptype in ("API-U", "API-P"):
            reqs.append(
                {
                    "doc_key": "api",
                    "label": f"Import License ({ptype})",
                    "required": 1,
                    "status": "required",
                    "reason": f"Profil importir terverifikasi: {ptype} ({prof['business_activity'] or '-'} / {prof['import_purpose'] or '-'}).",
                    "source": "ORG-PROFILE",
                    "effective_date": "2026-01-01",
                    "rule_version": "conditional-v3",
                }
            )
        else:
            reqs.append(
                {
                    "doc_key": "api",
                    "label": "Import License (API-U/API-P)",
                    "required": 1,
                    "status": "unknown" if unknown else "manual_review",
                    "reason": "Profil importir belum diisi/diverifikasi; tentukan API-U (perdagangan) atau API-P (penggunaan sendiri).",
                    "source": "ORG-PROFILE",
                    "effective_date": "2026-01-01",
                    "rule_version": "conditional-v3",
                }
            )
    if s["preference_claim"] if "preference_claim" in s.keys() else 0:
        if "form_e" not in seen:
            reqs.append(
                {
                    "doc_key": "form_e",
                    "label": "Form E / Bukti Asal Preferensial ACFTA",
                    "required": 1,
                    "status": "unknown" if unknown else "required",
                    "reason": "Shipment mengklaim tarif preferensi ACFTA; Form E dan ketentuan asal barang wajib dibuktikan.",
                    "source": "BOXBRIDGE-CONDITIONAL-RULES",
                    "effective_date": "2026-01-01",
                    "rule_version": "conditional-v3",
                }
            )
    for cond in _conditional_requirements(s, rule):
        if cond["doc_key"] in seen:
            continue
        reqs.append(
            dict(
                cond,
                required=1,
                status="unknown" if unknown else "required",
            )
        )
    return reqs


def _apply_requirements(conn, sid, s, rule):
    reqs = _evaluate_requirements(conn, s, rule)
    seen = set()
    for req in reqs:
        seen.add(req["doc_key"])
        existing = conn.execute(
            "SELECT 1 FROM docs WHERE shipment_id=? AND doc_key=?",
            (sid, req["doc_key"]),
        ).fetchone()
        if existing:
            conn.execute(
                "UPDATE docs SET label=?, required=?, requirement_status=?, reason=?, source=?, effective_date=?, rule_version=? WHERE shipment_id=? AND doc_key=?",
                (
                    req["label"],
                    req["required"],
                    req["status"],
                    req["reason"],
                    req["source"],
                    req["effective_date"],
                    req["rule_version"],
                    sid,
                    req["doc_key"],
                ),
            )
        else:
            conn.execute(
                "INSERT INTO docs(shipment_id, doc_key, label, required, requirement_status, reason, source, effective_date, rule_version) VALUES (?,?,?,?,?,?,?,?,?)",
                (
                    sid,
                    req["doc_key"],
                    req["label"],
                    req["required"],
                    req["status"],
                    req["reason"],
                    req["source"],
                    req["effective_date"],
                    req["rule_version"],
                ),
            )
    for row in conn.execute(
        "SELECT doc_key FROM docs WHERE shipment_id=?", (sid,)
    ).fetchall():
        if row["doc_key"] not in seen:
            conn.execute(
                "UPDATE docs SET required=0, requirement_status='not_applicable', reason='Tidak lagi diwajibkan oleh requirement engine.' WHERE shipment_id=? AND doc_key=?",
                (sid, row["doc_key"]),
            )
    return reqs


def _strict_positive_int(value, label):
    if isinstance(value, bool) or value is None or value == "":
        raise ValueError(f"{label} wajib diisi dan harus bilangan bulat positif.")
    if isinstance(value, int):
        n = value
    elif isinstance(value, str) and re.fullmatch(r"\d+", value.strip()):
        n = int(value.strip())
    else:
        raise ValueError(f"{label} harus bilangan bulat positif (bukan desimal/teks).")
    if n < 1 or n > 1_000_000_000:
        raise ValueError(f"{label} harus di antara 1 dan 1.000.000.000.")
    return n


def _strict_money(value, label="Nilai unit"):
    if isinstance(value, bool) or value is None or value == "":
        raise ValueError(f"{label} wajib diisi dan harus angka >= 0.")
    try:
        d = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        raise ValueError(f"{label} harus angka yang valid.")
    if not d.is_finite() or d < 0 or d > Decimal("1000000000"):
        raise ValueError(f"{label} tidak valid.")
    if d.as_tuple().exponent < -4:
        raise ValueError(f"{label} maksimal 4 angka desimal.")
    return d


def _new_ref(conn):
    while True:
        ref = f"BX-{10000 + secrets.randbelow(90000)}-ID"
        if not conn.execute("SELECT 1 FROM shipments WHERE ref=?", (ref,)).fetchone():
            return ref


def _event(conn, sid, actor, message):
    conn.execute(
        "INSERT INTO events(shipment_id, ts, actor, message) VALUES (?,?,?,?)",
        (sid, now_iso(), actor, message),
    )


def _create_shipment(conn, data, actor="buyer", role="ops_operator"):
    if not isinstance(data, dict):
        raise ValueError("Body JSON tidak valid.")
    hs = re.sub(r"\s+", "", str(data.get("hs_code", "")))
    if not re.fullmatch(r"\d{4}\.\d{2}\.\d{2}", hs):
        raise ValueError("Format HS code harus 8 digit: 1234.56.78")
    buyer = str(data.get("buyer", "")).strip()[:200]
    product = str(data.get("product", "")).strip()[:200]
    if not buyer or not product:
        raise ValueError("Buyer dan produk wajib diisi.")
    qty = _strict_positive_int(data.get("qty"), "Qty")
    unit_dec = _strict_money(data.get("unit_value"), "Nilai unit")
    unit_value = float(unit_dec)
    currency = str(data.get("currency") or "USD").strip().upper()
    if not re.fullmatch(r"[A-Z]{3}", currency):
        raise ValueError("Currency harus kode 3 huruf (mis. USD, IDR).")
    org_id = str(data.get("org_id") or "default").strip()[:64]
    data_origin = str(data.get("data_origin") or "production").strip().lower()
    if data_origin not in ("production", "pilot", "demo"):
        raise ValueError("data_origin harus production, pilot, atau demo.")
    if actor == "demo" or role in DEMO_ROLES:
        org_id = "demo"
        data_origin = "demo"
    if data_origin == "demo" and IS_PROD:
        raise ValueError("Data demo tidak diizinkan di production.")
    pilot_id = str(data.get("pilot_id") or "").strip()[:80]
    pref_claim = 1 if data.get("preference_claim") else 0
    rule = _get_rule(conn, hs)
    ref = _new_ref(conn)
    ts = now_iso()
    # Placeholder unik dulu; token asli disimpan sebagai hash di capability_tokens.
    placeholder = secrets.token_hex(8)
    cur = conn.execute(
        """INSERT INTO shipments(ref, buyer, supplier, product, hs_code, qty, unit_value,
           origin, destination, incoterm, stage, token, share_token, review_token,
           created_at, updated_at, org_id, data_origin, pilot_id, preference_claim)
           VALUES (?,?,?,?,?,?,?,?,?,?,0,?,?,?,?,?,?,?,?,?)""",
        (
            ref,
            buyer,
            str(data.get("supplier", "")).strip()[:200],
            product,
            hs,
            qty,
            unit_value,
            str(data.get("origin", "")).strip()[:200],
            str(data.get("destination", "")).strip()[:200],
            str(data.get("incoterm", "")).strip().upper()[:10],
            placeholder + "-u",
            placeholder + "-s",
            placeholder + "-r",
            ts,
            ts,
            org_id,
            data_origin,
            pilot_id,
            pref_claim,
        ),
    )
    sid = cur.lastrowid
    raw_upload, h_upload = _issue_token(conn, sid, "upload", org_id=org_id)
    raw_share, h_share = _issue_token(conn, sid, "share", org_id=org_id)
    raw_review, h_review = _issue_token(conn, sid, "review", org_id=org_id)
    conn.execute(
        "UPDATE shipments SET token=?, share_token=?, review_token=? WHERE id=?",
        (h_upload, h_share, h_review, sid),
    )
    _apply_requirements(
        conn,
        sid,
        dict(conn.execute("SELECT * FROM shipments WHERE id=?", (sid,)).fetchone()),
        rule,
    )
    permits = ", ".join(rule["permits"]) if rule else "HS belum dikenali"
    issues = _issues(conn, sid)
    _event(
        conn,
        sid,
        actor,
        f"Shipment dibuat · pre-check HS {hs}: {len(issues)} temuan · izin: {permits}",
    )
    audit_append(
        conn,
        "shipment.create",
        actor=actor,
        role=role,
        entity_type="shipment",
        entity_id=sid,
        after={
            "ref": ref,
            "hs_code": hs,
            "qty": qty,
            "unit_value": str(unit_dec),
            "org_id": org_id,
        },
        org_id=org_id,
    )
    conn.commit()
    return {
        "id": sid,
        "ref": ref,
        "token": raw_upload,
        "share_token": raw_share,
        "review_token": raw_review,
    }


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
PARSED_STATUSES = ("ok", "ocr", "partial")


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


def _ocr_png_detail(data):
    """OCR byte gambar -> (teks, meta {confidence, boxes})."""
    meta = {"confidence": None, "boxes": []}
    if not data:
        return "", meta
    try:
        with _OCR_LOCK:
            res, _ = _ocr_engine()(data)
    except Exception:
        return "", meta
    lines, confs, boxes = [], [], []
    for item in res or []:
        if isinstance(item, (list, tuple)) and len(item) >= 2:
            txt = str(item[1]).strip()
            if not txt:
                continue
            lines.append(txt)
            if len(item) >= 3:
                try:
                    confs.append(float(item[2]))
                except (TypeError, ValueError):
                    pass
            if len(item) >= 1 and isinstance(item[0], (list, tuple)):
                try:
                    xs = [float(p[0]) for p in item[0]]
                    ys = [float(p[1]) for p in item[0]]
                    boxes.append(
                        [
                            round(min(xs), 1),
                            round(min(ys), 1),
                            round(max(xs), 1),
                            round(max(ys), 1),
                        ]
                    )
                except (TypeError, ValueError, IndexError):
                    pass
    if confs:
        meta["confidence"] = round(sum(confs) / len(confs), 4)
    meta["boxes"] = boxes[:200]
    return "\n".join(lines), meta


def _ocr_png_bytes(data):
    return _ocr_png_detail(data)[0]


def _ocr_file(path):
    try:
        with open(path, "rb") as fh:
            data = decrypt_bytes(fh.read())
    except (OSError, ValueError, RuntimeError):
        return ""
    return _ocr_png_bytes(data)


def _ocr_pdf(path):
    try:
        import pymupdf

        parts = []
        meta = {"pages_total": 0, "pages_processed": 0, "partial": False, "pages": []}
        with pymupdf.open(path) as pdf:
            meta["pages_total"] = len(pdf)
            for i, page in enumerate(pdf):
                if i >= OCR_MAX_PAGES:
                    meta["partial"] = True
                    break
                pix = page.get_pixmap(dpi=OCR_DPI)
                part, pmeta = _ocr_png_detail(pix.tobytes("png"))
                meta["pages_processed"] += 1
                meta["pages"].append(
                    {
                        "page": i + 1,
                        "confidence": pmeta.get("confidence"),
                        "boxes": pmeta.get("boxes", []),
                    }
                )
                if part:
                    parts.append(part)
        return "\n".join(parts).strip(), meta
    except Exception:
        return "", {
            "pages_total": 0,
            "pages_processed": 0,
            "partial": False,
            "pages": [],
        }


def _decode_text(raw):
    for enc in ("utf-8-sig", "gb18030"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="ignore")


def _extract_text(path):
    """Ambil teks dari PDF digital/gambar (OCR lokal) atau file teks.
    Status: ok (teks), ocr (hasil OCR), partial (OCR sebagian halaman), scanned, failed, unsupported."""
    ext = os.path.splitext(path)[1].lower()
    meta = {}
    if ext == ".pdf":
        text = None
        pages_total = 0
        try:
            import pymupdf

            with pymupdf.open(path) as pdf:
                pages_total = len(pdf)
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
            except Exception:  # nosec B110
                pass
        raw_text = text
        text = (text or "").strip()
        if len(text) >= OCR_MIN_TEXT:
            return (
                text[:EXTRACT_MAX_CHARS],
                "ok",
                {"pages_total": pages_total, "pages_processed": pages_total},
            )
        ocr_text, meta = _ocr_pdf(path)
        if len(ocr_text) >= OCR_MIN_TEXT:
            pages_total = meta.get("pages_total", pages_total)
            if meta.get("partial") or pages_total > OCR_MAX_PAGES:
                return ocr_text[:EXTRACT_MAX_CHARS], "partial", meta
            return ocr_text[:EXTRACT_MAX_CHARS], "ocr", meta
        return "", "failed" if raw_text is None else "scanned", meta
    if ext in TEXT_EXTS:
        try:
            with open(path, "rb") as fh:
                raw = decrypt_bytes(fh.read(EXTRACT_MAX_CHARS * 4))
        except (OSError, ValueError, RuntimeError):
            return "", "failed", meta
        text = _decode_text(raw).strip()
        return (text[:EXTRACT_MAX_CHARS], "ok", meta) if text else ("", "scanned", meta)
    if ext in IMAGE_EXTS:
        try:
            with open(path, "rb") as fh:
                img_bytes = decrypt_bytes(fh.read())
        except (OSError, ValueError, RuntimeError):
            return "", "failed", meta
        ocr_text, meta = _ocr_png_detail(img_bytes)
        meta["pages_total"] = 1
        meta["pages_processed"] = 1
        ocr_text = ocr_text.strip()
        if len(ocr_text) >= OCR_MIN_TEXT:
            return ocr_text[:EXTRACT_MAX_CHARS], "ocr", meta
        return "", "scanned", meta
    return "", "unsupported", meta


LINE_ITEM_RE = re.compile(
    r"^\s*(.{2,80}?)\s+(\d[\d.,]*)\s*(pcs|units|cartons|ctns|kg)?\s+"
    r"(?:USD|US\$|IDR|CNY|RMB|EUR|\$)?\s*(\d[\d.,]*)\s+"
    r"(?:USD|US\$|IDR|CNY|RMB|EUR|\$)?\s*(\d[\d.,]*)\s*$",
    re.I,
)


def _parse_line_items(text):
    items = []
    for line in text.splitlines():
        m = LINE_ITEM_RE.match(line.strip())
        if not m:
            continue
        desc = m.group(1).strip(" -:;")
        qty = _num(m.group(2))
        unit_price = _num(m.group(4))
        amount = _num(m.group(5))
        if qty is None or unit_price is None or amount is None:
            continue
        if desc.lower().startswith(("total", "subtotal", "grand")):
            continue
        items.append(
            {
                "description": desc[:120],
                "qty": qty,
                "unit": (m.group(3) or "").lower(),
                "unit_price": unit_price,
                "amount": amount,
                "raw": line.strip()[:200],
            }
        )
    return items[:100]


def _parse_doc(text, doc_key):
    flat = re.sub(r"[ \t]+", " ", text)
    out = {
        "doc_type": doc_key,
        "_raw": {},
        "_parser": {"name": "regex", "version": "2"},
    }
    if doc_key == "invoice":
        items = _parse_line_items(text)
        if items:
            out["line_items"] = items
    m = INV_RE.search(flat)
    if m:
        out["invoice_no"] = m.group(1)[:40]
        out["_raw"]["invoice_no"] = m.group(1)
    m = CONSIGNEE_RE.search(flat)
    if m:
        out["consignee"] = m.group(1).strip(" .,;")[:70]
        out["_raw"]["consignee"] = m.group(1).strip()
    m = SELLER_RE.search(flat)
    if m:
        out["seller"] = m.group(1).strip(" .,;")[:70]
        out["_raw"]["seller"] = m.group(1).strip()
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
            raw_cur = m.group(1)
            cur = (raw_cur or "").upper()
            if cur in ("$", "US$"):
                cur = "USD"
            elif cur in ("¥", "￥", "RMB"):
                cur = "CNY"
            out["currency"] = cur
            out["currency_explicit"] = bool(raw_cur)
            out["_raw"]["total"] = m.group(2)
            out["_parser"]["number_locale"] = (
                "id"
                if "," in m.group(2)
                and "." in m.group(2)
                and m.group(2).rfind(",") > m.group(2).rfind(".")
                else "intl"
            )
            if (
                "," in m.group(2)
                and "." in m.group(2)
                and m.group(2).rfind(",") > m.group(2).rfind(".")
            ):
                out["locale_ambiguous"] = True
    m = QTY_RE.search(flat)
    if m:
        qty = _num(m.group(1))
        if qty is not None:
            out["qty"] = qty
            out["qty_unit"] = (m.group(2) or "").lower()
            out["_raw"]["qty"] = m.group(1)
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
    d = conn.execute(
        "SELECT filename, received, storage_path FROM docs WHERE shipment_id=? AND doc_key=?",
        (sid, doc_key),
    ).fetchone()
    if not d or not d["received"] or not d["filename"]:
        return None
    if d["storage_path"]:
        path = os.path.join(UPLOAD_DIR, d["storage_path"])
    else:
        s = conn.execute("SELECT token FROM shipments WHERE id=?", (sid,)).fetchone()
        path = os.path.join(
            UPLOAD_DIR, s["token"] if s else "", f"{doc_key}__{d['filename']}"
        )
    ts = now_iso()
    if not os.path.isfile(path):
        conn.execute(
            "UPDATE docs SET extract_status=?, extract_at=?, extract_json=NULL, extract_meta=? WHERE shipment_id=? AND doc_key=?",
            ("missing", ts, "", sid, doc_key),
        )
        conn.commit()
        return "missing"
    text, status, meta = _extract_text(path)
    fields = _parse_doc(text, doc_key) if _doc_parsed(status) else {}
    if fields:
        conf = meta.get("confidence") if isinstance(meta, dict) else None
        boxes = (meta.get("boxes") or []) if isinstance(meta, dict) else []
        pages = (meta.get("pages") or []) if isinstance(meta, dict) else []
        if conf is None and pages:
            conf = pages[0].get("confidence")
        prov = {}
        for key in list(fields.keys()):
            if key.startswith("_"):
                continue
            bbox = boxes[0] if boxes else None
            page_no = 1
            if pages and "page" in pages[0]:
                page_no = pages[0]["page"]
                if not bbox:
                    bbox = (
                        pages[0].get("boxes", [None])[0]
                        if pages[0].get("boxes")
                        else None
                    )
            prov[key] = {
                "page": page_no,
                "confidence": float(conf)
                if conf is not None
                else (1.0 if status == "ok" else None),
                "bbox": bbox,
                "extractor": "regex+ocr" if status in ("ocr", "partial") else "regex",
            }
        fields["_provenance"] = prov
        fields["_extraction"] = {
            "status": status,
            "pages_total": meta.get("pages_total") if isinstance(meta, dict) else None,
            "pages_processed": meta.get("pages_processed")
            if isinstance(meta, dict)
            else None,
            "partial": bool(meta.get("partial")) if isinstance(meta, dict) else False,
        }
    conn.execute(
        "UPDATE docs SET extract_status=?, extract_at=?, extract_json=?, extract_meta=? WHERE shipment_id=? AND doc_key=?",
        (
            status,
            ts,
            json.dumps(fields, ensure_ascii=False) if fields else None,
            json.dumps(meta, ensure_ascii=False) if meta else "",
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


def _norm_entity(value):
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", (value or "").lower())).strip()


def _match_entity(conn, entity_type, doc_value, ship_value, stop_words=frozenset()):
    """Exact/canonical/alias vs fuzzy candidate, dengan alasan (BB-029)."""
    a = _norm_entity(doc_value)
    b = _norm_entity(ship_value)
    if not a or not b:
        return {"status": "unknown", "score": None, "reason": "nilai kosong"}
    if a == b:
        return {"status": "canonical", "score": 1.0, "reason": "exact normalized match"}
    rows = conn.execute(
        "SELECT alias, canonical FROM entity_aliases WHERE entity_type=?",
        (entity_type,),
    ).fetchall()
    for r in rows:
        al, can = _norm_entity(r["alias"]), _norm_entity(r["canonical"])
        if (a == al and b == can) or (b == al and a == can):
            return {
                "status": "canonical",
                "score": 1.0,
                "reason": f"approved alias: {r['alias']} -> {r['canonical']}",
            }
    ta = _tokens(doc_value, stop_words)
    tb = _tokens(ship_value, stop_words)
    if not ta or not tb:
        return {"status": "unknown", "score": None, "reason": "token tidak informatif"}
    overlap = len(ta & tb) / max(1, len(ta | tb))
    if overlap <= 0:
        return {"status": "none", "score": 0.0, "reason": "tidak ada token yang sama"}
    return {
        "status": "fuzzy",
        "score": round(overlap, 3),
        "reason": f"token overlap Jaccard {overlap:.2f} (bukan exact/alias) - perlu review",
    }


def _lookup_exchange_rate(conn, base, quote):
    row = conn.execute(
        "SELECT * FROM exchange_rates WHERE base=? AND quote=? ORDER BY effective_at DESC, id DESC LIMIT 1",
        (base, quote),
    ).fetchone()
    if not row:
        return None
    return dict(row)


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
    # Manual override field (BB-022/024): nilai OCR asli tetap di extract_json,
    # override diterapkan di view audit + provenance override dicatat.
    overrides = {}
    for r in conn.execute(
        "SELECT doc_key, field, override_value, actor, created_at FROM field_overrides WHERE shipment_id=? ORDER BY id",
        (s["id"],),
    ).fetchall():
        overrides[(r["doc_key"], r["field"])] = dict(r)
    for key, ov in list(overrides.items()):
        doc_key, field = key
        p = parsed.get(doc_key)
        if p is None:
            continue
        orig = p.get(field)
        raw_val = ov["override_value"]
        try:
            val = json.loads(raw_val)
        except (TypeError, ValueError, json.JSONDecodeError):
            val = raw_val
        if field in (
            "total",
            "qty",
            "packages",
            "gross_weight_kg",
            "net_weight_kg",
        ) or field.startswith("line"):
            try:
                val = float(val)
            except (TypeError, ValueError):
                pass
        p.setdefault("_overrides", {})[field] = {
            "original": orig,
            "value": val,
            "actor": ov["actor"],
            "at": ov["created_at"],
        }
        p[field] = val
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
            cur = (p.get("currency") or "").upper()
            ship_cur = (s["currency"] if "currency" in s.keys() else "USD") or "USD"
            if p.get("locale_ambiguous"):
                findings.append(
                    {
                        "level": "warn",
                        "doc_key": "invoice",
                        "text": f"Format angka total invoice '{p['total']:g}' ambigu (pemisah ribuan/desimal) - verifikasi manual.",
                    }
                )
            if not cur:
                findings.append(
                    {
                        "level": "warn",
                        "doc_key": "invoice",
                        "text": f"Total invoice ({p['total']:g}) tidak menyebut mata uang - verifikasi manual.",
                    }
                )
            elif cur == ship_cur:
                if declared_total > 0:
                    try:
                        d_total = Decimal(str(p["total"]))
                        d_decl = Decimal(str(s["qty"])) * Decimal(str(s["unit_value"]))
                        diff = abs(d_total - d_decl) / d_decl
                        if diff > Decimal("0.02"):
                            findings.append(
                                {
                                    "level": "warn",
                                    "doc_key": "invoice",
                                    "text": f"Total invoice {cur} {p['total']:,.2f} berbeda {float(diff) * 100:.1f}% dari nilai shipment {ship_cur} {float(d_decl):,.2f}.",
                                }
                            )
                    except (InvalidOperation, ZeroDivisionError):
                        pass
            else:
                rate_row = _lookup_exchange_rate(conn, cur, ship_cur)
                if rate_row and declared_total > 0:
                    try:
                        rate = Decimal(str(rate_row["rate"]))
                        d_total = Decimal(str(p["total"])) * rate
                        d_decl = Decimal(str(s["qty"])) * Decimal(str(s["unit_value"]))
                        diff = abs(d_total - d_decl) / d_decl
                        if diff > Decimal("0.02"):
                            findings.append(
                                {
                                    "level": "warn",
                                    "doc_key": "invoice",
                                    "text": f"Total invoice {cur} {p['total']:,.2f} x rate {rate} ({rate_row['source']}, {rate_row['effective_at']}) = {ship_cur} {float(d_total):,.2f}, berbeda {float(diff) * 100:.1f}% dari nilai shipment.",
                                }
                            )
                    except (InvalidOperation, ZeroDivisionError):
                        pass
                else:
                    findings.append(
                        {
                            "level": "info",
                            "doc_key": "invoice",
                            "text": f"Total invoice dalam {cur} ({p['total']:g}) belum dibandingkan otomatis (shipment {ship_cur}, exchange rate belum tersedia) - verifikasi manual.",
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
        if p.get("consignee"):
            match = _match_entity(
                conn, "company", p["consignee"], s["buyer"], COMPANY_STOP_WORDS
            )
            if match["status"] == "none":
                findings.append(
                    {
                        "level": "warn",
                        "doc_key": d["doc_key"],
                        "text": f"Consignee di {d['label']} ('{p['consignee'][:40]}') tidak cocok dengan buyer '{s['buyer']}'.",
                    }
                )
            elif match["status"] == "fuzzy":
                findings.append(
                    {
                        "level": "warn",
                        "doc_key": d["doc_key"],
                        "text": f"Fuzzy candidate consignee di {d['label']} ('{p['consignee'][:40]}') vs buyer '{s['buyer']}': {match['reason']}.",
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
            match = _match_entity(
                conn, "port", bl[field], s[ship_field], PORT_STOP_WORDS
            )
            if match["status"] == "none":
                findings.append(
                    {
                        "level": "warn",
                        "doc_key": "bl",
                        "text": f"{shown} di {bl_label} ('{bl[field]}') tidak cocok dengan {ship_field} shipment '{s[ship_field]}'.",
                    }
                )
            elif match["status"] == "fuzzy":
                findings.append(
                    {
                        "level": "warn",
                        "doc_key": "bl",
                        "text": f"Fuzzy candidate {shown} di {bl_label} ('{bl[field]}') vs {ship_field} '{s[ship_field]}': {match['reason']}.",
                    }
                )
    if bl and inv and bl.get("seller") and inv.get("seller"):
        match = _match_entity(
            conn, "company", bl["seller"], inv["seller"], COMPANY_STOP_WORDS
        )
        if match["status"] == "none":
            findings.append(
                {
                    "level": "warn",
                    "doc_key": "bl",
                    "text": f"Shipper di {bl_label} ('{bl['seller']}') tidak cocok dengan seller di {inv_label} ('{inv['seller']}').",
                }
            )
        elif match["status"] == "fuzzy":
            findings.append(
                {
                    "level": "warn",
                    "doc_key": "bl",
                    "text": f"Fuzzy candidate shipper di {bl_label} ('{bl['seller']}') vs seller di {inv_label} ('{inv['seller']}'): {match['reason']}.",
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


def _active_waivers(conn, sid):
    now = now_iso()
    return conn.execute(
        "SELECT * FROM waivers WHERE shipment_id=? AND revoked_at='' AND expires_at>? ORDER BY id",
        (sid, now),
    ).fetchall()


def _latest_decisions(conn, sid):
    out = {}
    for r in conn.execute(
        "SELECT finding_text, decision FROM finding_reviews WHERE shipment_id=? ORDER BY id",
        (sid,),
    ).fetchall():
        out[r["finding_text"]] = r["decision"]
    return out


def _compliance_gate(conn, sid, target=None):
    """Gate kepatuhan fail-closed. Blocker kosong = boleh lanjut ke target."""
    s = conn.execute("SELECT * FROM shipments WHERE id=?", (sid,)).fetchone()
    if not s:
        raise KeyError("Shipment tidak ditemukan")
    rule = _get_rule(conn, s["hs_code"])
    docs = [
        dict(d)
        for d in conn.execute(
            "SELECT * FROM docs WHERE shipment_id=? ORDER BY rowid", (sid,)
        ).fetchall()
    ]
    decisions = _latest_decisions(conn, sid)
    waivers = {w["finding_text"]: w for w in _active_waivers(conn, sid)}
    blockers, warnings = [], []

    def add(level, code, text, doc_key=""):
        item = {"level": level, "code": code, "text": text, "doc_key": doc_key}
        (blockers if level == "error" else warnings).append(item)

    if not rule:
        if s["hs_code"] not in waivers:
            add(
                "error",
                "unknown_hs",
                f"HS {s['hs_code']} belum ada di basis data - verifikasi manual ke broker sebelum kirim.",
            )
    elif (rule.get("verification_status") or "unverified") != "broker-verified":
        if f"rule:{s['hs_code']}" not in waivers:
            add(
                "error",
                "rule_unverified",
                f"Aturan HS {s['hs_code']} belum diverifikasi broker ({rule.get('verification_status') or 'unverified'}).",
            )
    elif (
        not (rule.get("verified_by") or "").strip()
        or not (rule.get("source") or "").strip()
    ):
        add(
            "error",
            "rule_provenance_missing",
            f"Rule HS {s['hs_code']} ditandai verified tanpa verifier/source.",
        )
    latest_cls = conn.execute(
        "SELECT * FROM hs_classifications WHERE shipment_id=? ORDER BY id DESC LIMIT 1",
        (sid,),
    ).fetchone()
    if latest_cls and latest_cls["status"] in ("candidate", "manual_review"):
        add(
            "error",
            "classification_review",
            f"Klasifikasi HS {latest_cls['hs_code']} masih {latest_cls['status']} (confidence {latest_cls['confidence']}) - butuh konfirmasi reviewer.",
        )
    today = now_iso()[:10]
    eff_from = (rule or {}).get("effective_from") or ""
    eff_to = (rule or {}).get("effective_to") or ""
    if rule and eff_from and eff_from[:10] > today:
        add(
            "error",
            "rule_not_effective",
            f"Aturan HS {s['hs_code']} belum berlaku (effective_from {eff_from[:10]}).",
        )
    if rule and eff_to and eff_to[:10] < today:
        add(
            "error",
            "rule_expired",
            f"Aturan HS {s['hs_code']} sudah kedaluwarsa (effective_to {eff_to[:10]}).",
        )
    if rule:
        rule_permits = [str(x).lower() for x in (rule.get("permits") or [])]
        for p in conn.execute(
            "SELECT * FROM import_permits WHERE org_id=? AND valid_until < ?",
            (s["org_id"] or "default", today),
        ).fetchall():
            if (p["permit_code"] or "").strip().lower() in rule_permits:
                add(
                    "error",
                    "permit_expired",
                    f"Izin {p['permit_code']} kedaluwarsa sejak {p['valid_until']} - perbarui sebelum lanjut.",
                )
    for d in docs:
        if d["requirement_status"] == "not_applicable":
            continue
        if d["required"] and not d["received"]:
            text = f"Dokumen wajib belum diterima: {d['label']}"
            if text not in waivers:
                add("error", "missing_doc", text, d["doc_key"])
    for d in docs:
        if d["received"] and d["extract_status"] in (
            "",
            "queued",
            "pending",
            "scanned",
            "failed",
            "unsupported",
            "partial",
            "missing",
        ):
            if d["extract_status"] in ("", "queued", "pending"):
                text = (
                    f"{d['label']}: ekstraksi belum selesai - tunggu job OCR/parsing."
                )
            else:
                text = (
                    f"{d['label']}: tidak bisa dibaca otomatis (scan/format) - perlu OCR atau review manual."
                    if d["extract_status"] not in ("partial", "missing")
                    else f"{d['label']}: ekstraksi {d['extract_status']} - verifikasi manual."
                )
            if text in decisions and decisions[text] in ("dismiss", "override"):
                continue
            if text in waivers:
                continue
            add("error", "doc_unverified", text, d["doc_key"])
        if d["received"] and d["extract_status"] in ("ocr", "partial"):
            try:
                meta = json.loads(d.get("extract_meta") or "{}")
            except (TypeError, ValueError):
                meta = {}
            conf = meta.get("confidence")
            if conf is not None and float(conf) < 0.6:
                has_override = conn.execute(
                    "SELECT 1 FROM field_overrides WHERE shipment_id=? AND doc_key=? LIMIT 1",
                    (sid, d["doc_key"]),
                ).fetchone()
                if not has_override:
                    add(
                        "error",
                        "low_confidence",
                        f"{d['label']}: confidence OCR rendah ({float(conf):.2f} < 0.60) - perlu review/override manual.",
                        d["doc_key"],
                    )
    audit = _audit(conn, s, docs, rule)
    for f in audit["findings"]:
        if f["level"] not in ("error", "warn"):
            continue
        text = f["text"]
        if decisions.get(text) in ("dismiss", "override"):
            continue
        if text in waivers:
            continue
        add("error", "open_finding", text, f.get("doc_key", ""))
    if rule and not s["incoterm"]:
        w = "Incoterm kosong - pastikan pembagian biaya & risiko jelas."
        if w not in decisions and w not in waivers:
            warnings.append(
                {"level": "warn", "code": "incoterm_empty", "text": w, "doc_key": ""}
            )
    if target is not None:
        if target >= 2:
            # Semua dokumen izin (permit_*) harus diterima sebelum Permits Filed.
            for d in docs:
                if (
                    d["doc_key"].startswith("permit_")
                    and d["required"]
                    and not d["received"]
                ):
                    pass  # sudah tertangkap missing_doc
        if target >= 3:
            ev = conn.execute(
                "SELECT 1 FROM shipment_evidence WHERE shipment_id=? AND stage>=3 AND verified=1 AND kind IN ('in_transit','transit','bl') LIMIT 1",
                (sid,),
            ).fetchone()
            bl = conn.execute(
                "SELECT 1 FROM docs WHERE shipment_id=? AND doc_key='bl' AND received=1",
                (sid,),
            ).fetchone()
            if not ev and not bl:
                add(
                    "error",
                    "evidence_transit",
                    "Bukti In Transit belum ada (upload B/L atau catat evidence in_transit).",
                )
        if target >= 4:
            ev = conn.execute(
                "SELECT 1 FROM shipment_evidence WHERE shipment_id=? AND stage>=4 AND verified=1 AND kind IN ('customs','customs_duties') LIMIT 1",
                (sid,),
            ).fetchone()
            if not ev:
                add(
                    "error",
                    "evidence_customs",
                    "Bukti Customs & Duties belum ada (catat evidence customs yang terverifikasi).",
                )
        if target >= 5:
            ev = conn.execute(
                "SELECT 1 FROM shipment_evidence WHERE shipment_id=? AND stage>=5 AND verified=1 AND kind IN ('clearance','released','customs_release') LIMIT 1",
                (sid,),
            ).fetchone()
            if not ev:
                add(
                    "error",
                    "evidence_clearance",
                    "Bukti pelepasan (clearance) belum ada - stage Released butuh evidence terverifikasi.",
                )
    stages = [
        {
            "stage": target if target is not None else s["stage"],
            "status": "block" if blockers else ("review" if warnings else "allow"),
        }
    ]
    return {
        "decision": "block" if blockers else ("review" if warnings else "allow"),
        "blockers": blockers,
        "warnings": warnings,
        "stages": stages,
        "open_findings": len(blockers),
    }


def _clearance_authorized(role):
    return role in ("system_admin", "compliance_reviewer")


def _detail(conn, sid):
    s = conn.execute("SELECT * FROM shipments WHERE id=?", (sid,)).fetchone()
    if not s:
        return None
    rule = _get_rule(conn, s["hs_code"])
    if SYNC_EXTRACT:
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
    total = (Decimal(str(s["qty"])) * Decimal(str(s["unit_value"]))).quantize(
        Decimal("0.01")
    )
    gate = _compliance_gate(conn, sid, target=None)
    out.update(
        {
            "stage_name": STAGES[s["stage"]],
            "stage_max": len(STAGES) - 1,
            "rule": rule,
            "docs": docs,
            "issues": _issues(conn, sid),
            "audit": _audit(conn, s, docs, rule),
            "readiness": readiness,
            "readiness_detail": {
                "collection": {
                    "status": "complete"
                    if not any(d["required"] and not d["received"] for d in docs)
                    else "incomplete"
                },
                "extraction": {
                    "status": "complete"
                    if all(
                        (not d["received"]) or _doc_parsed(d.get("extract_status"))
                        for d in docs
                    )
                    else "incomplete"
                },
                "validation": "blocked" if gate["blockers"] else "clear",
                "approval": "approved" if s["reviewed_at"] else "pending",
            },
            "compliance": gate,
            "requirements": [
                {
                    "doc_key": d["doc_key"],
                    "label": d["label"],
                    "required": d["required"],
                    "status": d["requirement_status"],
                    "received": d["received"],
                    "reason": d["reason"] if "reason" in d.keys() else "",
                    "source": d["source"] if "source" in d.keys() else "",
                    "effective_date": d["effective_date"]
                    if "effective_date" in d.keys()
                    else "",
                    "rule_version": d["rule_version"]
                    if "rule_version" in d.keys()
                    else "",
                }
                for d in docs
            ],
            "classifications": [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM hs_classifications WHERE shipment_id=? ORDER BY id DESC",
                    (sid,),
                ).fetchall()
            ],
            "overrides": [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM field_overrides WHERE shipment_id=? ORDER BY id",
                    (sid,),
                ).fetchall()
            ],
            "tracking_events": [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM tracking_events WHERE shipment_id=? ORDER BY id DESC",
                    (sid,),
                ).fetchall()
            ],
            "tracking_errors": [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM tracking_provider_errors WHERE shipment_id=? ORDER BY id DESC",
                    (sid,),
                ).fetchall()
            ],
            "remediation": _remediation_view(conn, sid),
            "events": events,
            "total_value": float(total),
            "total_value_decimal": str(total),
            "currency": s["currency"] if "currency" in s.keys() else "USD",
        }
    )
    return out


def _clean_dispatch_detail(conn, sid):
    d = _detail(conn, sid)
    gate = _compliance_gate(conn, sid, target=2)
    if gate["blockers"]:
        raise ValueError("; ".join(b["text"] for b in gate["blockers"]))
    return d


def _advance(conn, sid, actor="buyer", role="system_admin"):
    s = conn.execute("SELECT * FROM shipments WHERE id=?", (sid,)).fetchone()
    if not s:
        raise KeyError("Shipment tidak ditemukan")
    if s["stage"] >= len(STAGES) - 1:
        raise ValueError("Shipment sudah di tahap akhir (Released).")
    nxt = s["stage"] + 1
    gate = _compliance_gate(conn, sid, target=nxt)
    if gate["blockers"]:
        raise ValueError("; ".join(b["text"] for b in gate["blockers"]))
    if nxt == len(STAGES) - 1 and not _clearance_authorized(role):
        raise ValueError(
            "Stage Released hanya boleh disahkan system_admin atau compliance_reviewer."
        )
    before = s["stage"]
    conn.execute(
        "UPDATE shipments SET stage=?, updated_at=? WHERE id=? AND stage=?",
        (nxt, now_iso(), sid, before),
    )
    _event(conn, sid, actor, f"Tahap maju: {STAGES[before]} -> {STAGES[nxt]}")
    audit_append(
        conn,
        "shipment.advance",
        actor=actor,
        role=role,
        entity_type="shipment",
        entity_id=sid,
        before={"stage": before},
        after={"stage": nxt},
        org_id=s["org_id"] or "default",
    )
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


def _dispatch(conn, sid, actor="buyer", role="system_admin"):
    s = conn.execute("SELECT * FROM shipments WHERE id=?", (sid,)).fetchone()
    if not s:
        raise KeyError("Shipment tidak ditemukan")
    if s["stage"] < 2:
        gate = _compliance_gate(conn, sid, target=2)
        if gate["blockers"]:
            raise ValueError("; ".join(b["text"] for b in gate["blockers"]))
        conn.execute(
            "UPDATE shipments SET stage=2, updated_at=? WHERE id=? AND stage=?",
            (now_iso(), sid, s["stage"]),
        )
        _event(
            conn,
            sid,
            actor,
            "Clean Dispatch: berkas terverifikasi dikirim ke broker untuk pengajuan izin.",
        )
        audit_append(
            conn,
            "shipment.dispatch",
            actor=actor,
            role=role,
            entity_type="shipment",
            entity_id=sid,
            before={"stage": s["stage"]},
            after={"stage": 2},
            org_id=s["org_id"] or "default",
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


def _field_metrics(conn, org_id, origin):
    """Proxy akurasi per field: override rate + confidence OCR (bukan ground truth)."""
    rows = conn.execute(
        "SELECT d.doc_key, d.extract_json FROM docs d JOIN shipments s ON s.id=d.shipment_id "
        "WHERE s.org_id=? AND s.data_origin=? AND d.received=1 AND d.extract_json IS NOT NULL AND d.extract_json!=''",
        (org_id, origin),
    ).fetchall()
    acc = {}
    for r in rows:
        try:
            data = json.loads(r["extract_json"])
        except (TypeError, ValueError):
            continue
        if not isinstance(data, dict):
            continue
        prov = (
            data.get("_provenance") if isinstance(data.get("_provenance"), dict) else {}
        )
        for field, val in data.items():
            if field.startswith("_") or isinstance(val, (dict, list)):
                continue
            key = (r["doc_key"], field)
            m = acc.setdefault(
                key,
                {
                    "extracted": 0,
                    "overrides": 0,
                    "conf_sum": 0.0,
                    "conf_n": 0,
                    "low_conf": 0,
                },
            )
            m["extracted"] += 1
            p = prov.get(field) if isinstance(prov.get(field), dict) else {}
            conf = p.get("confidence")
            if isinstance(conf, (int, float)):
                m["conf_sum"] += float(conf)
                m["conf_n"] += 1
                if float(conf) < 0.60:
                    m["low_conf"] += 1
    ov = conn.execute(
        "SELECT doc_key, field, COUNT(DISTINCT shipment_id) AS n FROM field_overrides fo "
        "JOIN shipments s ON s.id=fo.shipment_id WHERE s.org_id=? AND s.data_origin=? "
        "GROUP BY doc_key, field",
        (org_id, origin),
    ).fetchall()
    for r in ov:
        key = (r["doc_key"], r["field"])
        if key in acc:
            acc[key]["overrides"] = int(r["n"])
    out = []
    for (doc_key, field), m in sorted(acc.items()):
        extracted = m["extracted"]
        override_rate = round(m["overrides"] / extracted, 4) if extracted else 0.0
        avg_conf = round(m["conf_sum"] / m["conf_n"], 4) if m["conf_n"] else None
        low_rate = round(m["low_conf"] / m["conf_n"], 4) if m["conf_n"] else None
        out.append(
            {
                "doc_key": doc_key,
                "field": field,
                "extracted": extracted,
                "overrides": m["overrides"],
                "override_rate": override_rate,
                "avg_confidence": avg_conf,
                "low_conf_count": m["low_conf"],
                "low_confidence_rate": low_rate,
                "accuracy_proxy": round(1.0 - override_rate, 4),
            }
        )
    return out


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
        "version": rule.get("version") or 1,
        "content_hash": rule.get("content_hash") or "",
        "effective_from": rule.get("effective_from") or "",
        "effective_to": rule.get("effective_to") or "",
        "jurisdiction": rule.get("jurisdiction") or "",
        "regulation_number": rule.get("regulation_number") or "",
        "article_or_attachment": rule.get("article_or_attachment") or "",
        "official_source_url": rule.get("official_source_url") or "",
        "product_scope": rule.get("product_scope") or "",
        "business_condition": rule.get("business_condition") or "",
        "docs": [{"key": k, "label": l} for k, l, _ in _required_docs(rule)],
    }


def _review_history(conn, sid):
    return [
        dict(r)
        for r in conn.execute(
            "SELECT id, shipment_id, finding_text, level, doc_key, decision, note, reviewer, ts "
            "FROM finding_reviews WHERE shipment_id=? ORDER BY id",
            (sid,),
        )
    ]


def _reviews(conn, sid):
    """Proyeksi keputusan terbaru per temuan; riwayat lengkap ada di review_history."""
    latest = {}
    for r in _review_history(conn, sid):
        latest[r["finding_text"]] = r
    return sorted(latest.values(), key=lambda x: (x["ts"], x["id"]))


def _review_detail(conn, token):
    sid = _resolve_token(conn, token, "review")
    if not sid:
        return None
    s = conn.execute("SELECT id FROM shipments WHERE id=?", (sid,)).fetchone()
    if not s:
        return None
    d = _detail(conn, s["id"])
    # Link review hanya untuk mereview temuan: jangan bocorkan token upload/share.
    d.pop("token", None)
    d.pop("share_token", None)
    d.pop("review_token", None)
    d["reviews"] = _reviews(conn, s["id"])
    d["review_history"] = _review_history(conn, s["id"])
    return d


def _save_review(conn, token, data, actor=None, role=None, org_id=None):
    sid = _resolve_token(conn, token, "review")
    if not sid:
        raise KeyError("Link review tidak valid")
    s = conn.execute("SELECT * FROM shipments WHERE id=?", (sid,)).fetchone()
    if not s:
        raise KeyError("Link review tidak valid")
    if IS_PROD:
        if role != "broker_reviewer" and role != "system_admin":
            raise PermissionError("Review broker butuh login broker_reviewer.")
        if org_id and org_id != (s["org_id"] or "default"):
            raise PermissionError("Shipment berada di organisasi lain.")
        if role != "system_admin":
            assigned = (
                (s["assigned_reviewer"] or "").strip()
                if "assigned_reviewer" in s.keys()
                else ""
            )
            if not assigned or assigned != (actor or ""):
                raise PermissionError("Shipment belum ditugaskan ke reviewer ini.")
    if not isinstance(data, dict):
        raise ValueError("Body JSON tidak valid")
    reviewer = str(data.get("reviewer") or "").strip()
    if not reviewer and IS_PROD:
        reviewer = (actor or "").strip()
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
    level = str(matched.get("level") or "info")[:20]
    doc_key = str(matched.get("doc_key") or "")[:80]
    note = str(data.get("note") or "").strip()[:500]
    ts = now_iso()
    # Append-only: keputusan lama tidak pernah ditimpa.
    cur = conn.execute(
        """INSERT INTO finding_reviews(shipment_id, finding_text, level, doc_key,
           decision, note, reviewer, ts) VALUES (?,?,?,?,?,?,?,?)""",
        (s["id"], finding_text, level, doc_key, decision, note, reviewer, ts),
    )
    conn.execute(
        "UPDATE shipments SET reviewed_by=?, reviewed_at=? WHERE id=?",
        (reviewer, ts, s["id"]),
    )
    _event(conn, s["id"], "broker", f"Review broker: {decision} - {finding_text[:80]}")
    audit_append(
        conn,
        "review.create",
        actor=reviewer,
        role=role or "broker",
        entity_type="shipment",
        entity_id=s["id"],
        before={"reviewed_by": s["reviewed_by"], "reviewed_at": s["reviewed_at"]},
        after={"decision": decision, "finding_text": finding_text, "note": note},
        org_id=s["org_id"] or "default",
    )
    conn.commit()
    row = conn.execute(
        "SELECT id, shipment_id, finding_text, level, doc_key, decision, note, reviewer, ts "
        "FROM finding_reviews WHERE id=?",
        (cur.lastrowid,),
    ).fetchone()
    return {
        "review": dict(row),
        "reviews": _reviews(conn, s["id"]),
        "review_history": _review_history(conn, s["id"]),
    }


MAX_IMAGE_PIXELS = 40_000_000
MAX_PDF_PAGES = 100
TEXT_EXTS_SET = set(TEXT_EXTS)
IMAGE_KIND_EXTS = {
    "png": {".png"},
    "jpeg": {".jpg", ".jpeg"},
    "gif": {".gif"},
    "webp": {".webp"},
    "bmp": {".bmp"},
    "tiff": {".tif", ".tiff"},
}


class UploadError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def _img_dims(data):
    """Tebak tipe + dimensi gambar dari signature; raise UploadError bila korup/bomb."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        if len(data) < 33 or data[12:16] != b"IHDR":
            raise UploadError("PNG korup (header tidak lengkap).")
        w, h = struct.unpack(">II", data[16:24])
        kind = "png"
        if b"IDAT" not in data or b"IEND" not in data[-64:]:
            raise UploadError("PNG korup (chunk data tidak lengkap).")
    elif data.startswith(b"\xff\xd8\xff"):
        kind = "jpeg"
        i, w, h = 2, 0, 0
        while i + 4 < len(data):
            if data[i] != 0xFF:
                i += 1
                continue
            marker = data[i + 1]
            i += 2
            if marker in (0xD8, 0xD9):
                continue
            if i + 2 > len(data):
                break
            seglen = struct.unpack(">H", data[i : i + 2])[0]
            if seglen < 2 or i + seglen > len(data):
                raise UploadError("JPEG korup (segmen tidak valid).")
            if marker in (
                0xC0,
                0xC1,
                0xC2,
                0xC3,
                0xC5,
                0xC6,
                0xC7,
                0xC9,
                0xCA,
                0xCB,
                0xCD,
                0xCE,
                0xCF,
            ):
                if seglen < 7:
                    raise UploadError("JPEG korup (SOF tidak lengkap).")
                h, w = struct.unpack(">HH", data[i + 3 : i + 7])
                break
            i += seglen
        if not data.rstrip(b"\x00").endswith(b"\xff\xd9"):
            raise UploadError("JPEG korup (EOI tidak ditemukan).")
    elif data.startswith((b"GIF87a", b"GIF89a")):
        kind = "gif"
        if len(data) < 13:
            raise UploadError("GIF korup.")
        w, h = struct.unpack("<HH", data[6:10])
    elif data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        kind = "webp"
        w, h = 0, 0
        chunk = data[12:16]
        if chunk == b"VP8X" and len(data) >= 30:
            w = 1 + int.from_bytes(data[24:27], "little")
            h = 1 + int.from_bytes(data[27:30], "little")
        elif chunk == b"VP8 " and len(data) >= 30:
            if data[23:26] != b"\x9d\x01\x2a":
                raise UploadError("WEBP korup.")
            w, h = struct.unpack("<HH", data[26:30])
        elif chunk == b"VP8L" and len(data) >= 25:
            bits = int.from_bytes(data[21:25], "little")
            w, h = (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
        else:
            raise UploadError("WEBP korup atau varian tidak didukung.")
    elif data.startswith(b"BM"):
        kind = "bmp"
        if len(data) < 26:
            raise UploadError("BMP korup.")
        dib = struct.unpack("<I", data[14:18])[0]
        if dib == 12:
            w, h = struct.unpack("<HH", data[18:22])
        else:
            w, h = struct.unpack("<ii", data[18:26])
        h = abs(h)
    elif data.startswith((b"II*\x00", b"MM\x00*")):
        kind = "tiff"
        w, h = 0, 0  # TIFF divalidasi via decode PIL/header minimal
    else:
        return None
    if w <= 0 or h <= 0:
        if kind not in ("tiff",):
            raise UploadError("Dimensi gambar tidak valid.")
    if w * h > MAX_IMAGE_PIXELS:
        raise UploadError("Gambar terlalu besar (indikasi image bomb).")
    return kind, w, h


def validate_upload(data, filename=""):
    if not data:
        raise UploadError("File kosong.")
    if len(data) > MAX_UPLOAD:
        raise UploadError("File terlalu besar.", 413)
    ext = os.path.splitext(filename or "")[1].lower()
    info = {"kind": "", "mime": "application/octet-stream", "ext": ext}
    if data.startswith(b"%PDF"):
        if len(data) > MAX_UPLOAD:
            raise UploadError("File terlalu besar.", 413)
        try:
            import pymupdf
        except ImportError:
            if b"%%EOF" not in data[-1024:]:
                raise UploadError("PDF korup (EOF tidak ditemukan).")
            pages = 1
        else:
            try:
                with pymupdf.open(stream=data, filetype="pdf") as pdf:
                    if pdf.needs_pass:
                        raise UploadError("PDF terenkripsi tidak didukung.")
                    pages = len(pdf)
                    if pages > MAX_PDF_PAGES:
                        raise UploadError(
                            "PDF terlalu banyak halaman (indikasi page bomb)."
                        )
                    # Trigger parse ringan agar PDF rusak terdeteksi.
                    for i in range(min(pages, 3)):
                        pdf[i].get_text()
            except UploadError:
                raise
            except Exception:
                raise UploadError("PDF korup atau tidak bisa dibaca.")
        if pages < 1:
            raise UploadError("PDF tidak memiliki halaman.")
        info.update({"kind": "pdf", "mime": "application/pdf", "ext": ".pdf"})
    else:
        dims = _img_dims(data)
        if dims:
            kind, _w, _h = dims
            if ext and ext not in IMAGE_KIND_EXTS.get(kind, {kind}):
                raise UploadError("Ekstensi file tidak cocok dengan isi gambar.")
            info.update(
                {
                    "kind": kind,
                    "ext": sorted(IMAGE_KIND_EXTS.get(kind, {"." + kind}))[0],
                }
            )
        else:
            if ext and ext not in TEXT_EXTS_SET:
                raise UploadError("Tipe file tidak didukung.", 415)
            if b"\x00" in data[:4096]:
                raise UploadError("File biner tidak dikenali.", 415)
            try:
                text = data[:4096].decode("utf-8")
            except UnicodeDecodeError:
                ctrl = sum(1 for b in data[:4096] if b < 9 or (13 < b < 32))
                if ctrl > max(1, len(data[:4096]) // 20):
                    raise UploadError("Isi file bukan teks/gambar yang valid.", 415)
                text = ""
            if not text and not any(ext in TEXT_EXTS_SET for ext in (ext,)):
                raise UploadError("File tidak dikenali.", 415)
            info.update({"kind": "text", "mime": "text/plain", "ext": ext or ".txt"})
    if ext and info["kind"] == "pdf" and ext != ".pdf":
        raise UploadError("Ekstensi file tidak cocok dengan isi PDF.")
    return info


def _valid_upload(data):
    try:
        validate_upload(
            data, "file.txt" if not data.startswith(b"%PDF") else "file.pdf"
        )
        return True
    except UploadError:
        return False


def _collect_finding_texts(conn, sid):
    s = conn.execute("SELECT * FROM shipments WHERE id=?", (sid,)).fetchone()
    if not s:
        return set()
    rule = _get_rule(conn, s["hs_code"])
    docs = [
        dict(d)
        for d in conn.execute(
            "SELECT * FROM docs WHERE shipment_id=? ORDER BY rowid", (sid,)
        ).fetchall()
    ]
    texts = {i["text"] for i in _issues(conn, sid)}
    texts.update(f["text"] for f in _audit(conn, s, docs, rule)["findings"])
    return texts


def _remediation_view(conn, sid):
    tasks = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM remediation_tasks WHERE shipment_id=? ORDER BY id", (sid,)
        ).fetchall()
    ]
    if not tasks:
        return tasks
    now = now_iso()
    current = _collect_finding_texts(conn, sid)
    out = []
    for t in tasks:
        if t["status"] == "resolved" and t["finding_text"] in current:
            srow = conn.execute(
                "SELECT version FROM shipments WHERE id=?", (sid,)
            ).fetchone()
            if srow and int(srow["version"] or 1) != int(
                t.get("resolved_version") or 0
            ):
                conn.execute(
                    "UPDATE remediation_tasks SET status='reopened', resolved_at='' WHERE id=?",
                    (t["id"],),
                )
                audit_append(
                    conn,
                    "remediation.reopen_auto",
                    actor="system",
                    role="system",
                    entity_type="remediation",
                    entity_id=t["id"],
                    before={"status": "resolved"},
                    after={"status": "reopened"},
                    reason="Temuan muncul kembali setelah data berubah",
                    org_id=t["org_id"],
                )
                t["status"] = "reopened"
                t["resolved_at"] = ""
        t["sla_breached"] = bool(
            t["due_at"] and t["due_at"] < now and t["status"] not in ("resolved",)
        )
        out.append(t)
    return out


def _enqueue_ocr_job(conn, sid, doc_key):
    queued = conn.execute(
        "SELECT COUNT(*) FROM ocr_jobs WHERE status='queued'"
    ).fetchone()[0]
    if queued >= MAX_OCR_QUEUE:
        raise UploadError("Queue OCR penuh (backpressure) - coba lagi nanti.", 503)
    existing = conn.execute(
        "SELECT id FROM ocr_jobs WHERE shipment_id=? AND doc_key=? AND status IN ('queued','running') LIMIT 1",
        (sid, doc_key),
    ).fetchone()
    if existing:
        return existing["id"]
    cur = conn.execute(
        "INSERT INTO ocr_jobs(shipment_id, doc_key, status, created_at) VALUES (?,?,?,?)",
        (sid, doc_key, "queued", now_iso()),
    )
    return cur.lastrowid


def _ocr_job_step(job):
    """Proses satu job; return status akhir. Idempotent terhadap duplicate record."""
    job_id = job["id"]
    with db() as conn:
        conn.execute(
            "UPDATE ocr_jobs SET status='running', attempts=attempts+1, started_at=?, error='' WHERE id=?",
            (now_iso(), job_id),
        )
        conn.commit()
        conn.execute(
            "DELETE FROM ocr_jobs WHERE shipment_id=? AND doc_key=? AND status='queued' AND id<>?",
            (job["shipment_id"], job["doc_key"], job_id),
        )
        _extract_doc(conn, job["shipment_id"], job["doc_key"])
        status = conn.execute(
            "SELECT extract_status FROM docs WHERE shipment_id=? AND doc_key=?",
            (job["shipment_id"], job["doc_key"]),
        ).fetchone()
        if status and status["extract_status"] in ("ok", "ocr", "partial", "scanned"):
            conn.execute(
                "UPDATE ocr_jobs SET status='done', finished_at=? WHERE id=?",
                (now_iso(), job_id),
            )
        else:
            conn.execute(
                "UPDATE ocr_jobs SET status='failed', finished_at=?, error=? WHERE id=?",
                (now_iso(), "extraction failed", job_id),
            )
        conn.commit()
        return conn.execute(
            "SELECT status FROM ocr_jobs WHERE id=?", (job_id,)
        ).fetchone()["status"]


def _ocr_worker_loop():
    while True:
        try:
            with db() as conn:
                job = conn.execute(
                    "SELECT * FROM ocr_jobs WHERE status='queued' OR (status='failed' AND attempts<3) ORDER BY id LIMIT 1"
                ).fetchone()
            if not job:
                time.sleep(0.4)
                continue
            try:
                _ocr_job_step(dict(job))
            except Exception as exc:
                with db() as conn:
                    attempts = (job["attempts"] or 0) + 1
                    nxt = "queued" if attempts < 3 else "failed"
                    conn.execute(
                        "UPDATE ocr_jobs SET status=?, attempts=?, finished_at=?, error=? WHERE id=?",
                        (nxt, attempts, now_iso(), str(exc)[:200], job["id"]),
                    )
                    conn.commit()
                time.sleep(0.5)
        except Exception:
            time.sleep(1.0)


def _apply_rule_change(conn, hs, data, actor, role, reason, source, org_id="default"):
    """Ubah rule di registry dengan version/hash/history + reset verifikasi (BB-019/021)."""
    permit_list = data.get("permits")
    if isinstance(permit_list, str):
        permit_list = [p.strip() for p in permit_list.split(";") if p.strip()]
    if not isinstance(permit_list, list) or not permit_list:
        raise ValueError("permits wajib berupa daftar kode izin.")
    for p in permit_list:
        if p not in PERMIT_REGISTRY:
            raise ValueError(f"Kode izin {p!r} tidak ada di registry.")
    row = conn.execute("SELECT * FROM hs_rules WHERE hs_code=?", (hs,)).fetchone()
    new = {
        "hs_code": hs,
        "description": str(
            data.get("description") or (row["description"] if row else "")
        ).strip(),
        "category": str(
            data.get("category") or (row["category"] if row else "")
        ).strip(),
        "permits": json.dumps(permit_list, ensure_ascii=False),
        "notes": str(
            data.get("notes")
            if data.get("notes") is not None
            else (row["notes"] if row else "")
        ).strip(),
    }
    if not new["description"] or not new["category"]:
        raise ValueError("description dan category wajib diisi.")
    new_hash = _rule_content_hash(new)
    if row and (row["content_hash"] or _rule_content_hash(dict(row))) == new_hash:
        return {
            "changed": False,
            "version": row["version"] if row else 1,
            "content_hash": new_hash,
        }
    version = int(row["version"] or 1) + 1 if row else 1
    ts = now_iso()
    if row:
        was_verified = (row["verification_status"] or "") == "broker-verified"
        conn.execute(
            "UPDATE hs_rules SET description=?, category=?, permits=?, notes=?, "
            "verification_status='unverified', verified_by='', verified_at='', source=?, "
            "version=?, content_hash=?, effective_from=? WHERE hs_code=?",
            (
                new["description"],
                new["category"],
                new["permits"],
                new["notes"],
                source,
                version,
                new_hash,
                ts,
                hs,
            ),
        )
        if was_verified:
            conn.execute(
                "INSERT INTO rule_verifications(hs_code, action, actor, note, ts) VALUES (?, 'reset', ?, ?, ?)",
                (hs, actor, "Perubahan rule disetujui - verifikasi direset", ts),
            )
    else:
        conn.execute(
            "INSERT INTO hs_rules(hs_code, description, category, permits, notes, verification_status, source, version, content_hash, effective_from) VALUES (?,?,?,?,?,'unverified',?,?,?,?)",
            (
                hs,
                new["description"],
                new["category"],
                new["permits"],
                new["notes"],
                source,
                version,
                new_hash,
                ts,
            ),
        )
    conn.execute(
        "INSERT INTO rule_history(hs_code, version, content_hash, snapshot_json, changed_by, change_reason, changed_at) VALUES (?,?,?,?,?,?,?)",
        (hs, version, new_hash, json.dumps(new, ensure_ascii=False), actor, reason, ts),
    )
    audit_append(
        conn,
        "rule.change",
        actor=actor,
        role=role,
        entity_type="rule",
        entity_id=hs,
        before=dict(row) if row else None,
        after=new,
        reason=reason,
        org_id=org_id,
    )
    return {"changed": True, "version": version, "content_hash": new_hash}


def _rule_as_of(conn, hs, date_str):
    """Rekonstruksi versi rule yang berlaku pada tanggal tertentu (BB-019)."""
    history = conn.execute(
        "SELECT * FROM rule_history WHERE hs_code=? ORDER BY version, id", (hs,)
    ).fetchall()
    current = conn.execute("SELECT * FROM hs_rules WHERE hs_code=?", (hs,)).fetchone()
    chosen = None
    for h in history:
        if h["changed_at"][:10] <= date_str:
            chosen = dict(h)
    if chosen:
        snap = json.loads(chosen["snapshot_json"])
        snap["version"] = chosen["version"]
        snap["content_hash"] = chosen["content_hash"]
        snap["changed_at"] = chosen["changed_at"]
        return snap
    if current:
        d = dict(current)
        d["permits"] = json.loads(d["permits"])
        return d
    return None


def _notification_recipient(conn, org_id):
    """Resolve ke alamat nyata (email terdaftar); jangan pernah pakai label role."""
    row = conn.execute(
        "SELECT email FROM app_users WHERE org_id=? AND active=1 AND email<>'' "
        "ORDER BY (role='ops_operator') DESC, id LIMIT 1",
        (org_id or "default",),
    ).fetchone()
    if row and row["email"]:
        return row["email"]
    prof = conn.execute(
        "SELECT email FROM user_profiles WHERE org_id=? AND email<>'' LIMIT 1",
        (org_id or "default",),
    ).fetchone()
    if prof and prof["email"]:
        return prof["email"]
    return f"unassigned@{re.sub(r'[^a-z0-9.-]', '', (org_id or 'default').lower())}.invalid"


def _ensure_shipment_deadlines(conn, sid):
    s = conn.execute("SELECT * FROM shipments WHERE id=?", (sid,)).fetchone()
    if not s:
        return []
    cfg = conn.execute(
        "SELECT * FROM workflow_deadlines WHERE org_id=? AND stage=? AND active=1",
        (s["org_id"] or "default", s["stage"]),
    ).fetchone()
    if cfg:
        existing = conn.execute(
            "SELECT * FROM shipment_deadlines WHERE shipment_id=? AND stage=?",
            (sid, s["stage"]),
        ).fetchone()
        if not existing:
            due = (
                datetime.now(timezone.utc) + timedelta(hours=float(cfg["hours"]))
            ).strftime("%Y-%m-%dT%H:%M:%SZ")
            conn.execute(
                "INSERT OR IGNORE INTO shipment_deadlines(shipment_id, stage, due_at, created_at) VALUES (?,?,?,?)",
                (sid, s["stage"], due, now_iso()),
            )
            conn.execute(
                "INSERT OR IGNORE INTO notifications(shipment_id, org_id, kind, recipient, subject, body, dedup_key, created_at) VALUES (?,?,?,?,?,?,?,?)",
                (
                    sid,
                    s["org_id"] or "default",
                    "deadline_created",
                    _notification_recipient(conn, s["org_id"] or "default"),
                    f"Deadline tahap {STAGES[s['stage']]} untuk {s['ref']}",
                    f"Shipment {s['ref']} memiliki deadline tahap {STAGES[s['stage']]} pada {due}. Buka aplikasi untuk detail.",
                    f"deadline:{sid}:{s['stage']}:{due}",
                    now_iso(),
                ),
            )
    rows = conn.execute(
        "SELECT * FROM shipment_deadlines WHERE shipment_id=? ORDER BY id", (sid,)
    ).fetchall()
    now = now_iso()
    out = []
    for r in rows:
        d = dict(r)
        d["overdue"] = bool(d["due_at"] < now)
        if d["overdue"]:
            conn.execute(
                "INSERT OR IGNORE INTO notifications(shipment_id, org_id, kind, recipient, subject, body, dedup_key, created_at) VALUES (?,?,?,?,?,?,?,?)",
                (
                    sid,
                    s["org_id"] or "default",
                    "deadline_overdue",
                    _notification_recipient(conn, s["org_id"] or "default"),
                    f"Overdue tahap {STAGES[d['stage']]} untuk {s['ref']}",
                    f"Shipment {s['ref']} melewati deadline tahap {STAGES[d['stage']]} ({d['due_at']}).",
                    f"overdue:{sid}:{d['stage']}:{d['due_at']}",
                    now_iso(),
                ),
            )
        out.append(d)
    return out


def _refresh_permit_alerts(conn, org_id):
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    soon = (datetime.now(timezone.utc) + timedelta(days=30)).strftime("%Y-%m-%d")
    for p in conn.execute(
        "SELECT * FROM import_permits WHERE org_id=? ORDER BY id", (org_id,)
    ).fetchall():
        until = p["valid_until"] or ""
        if until < today:
            kind = "expired"
        elif until <= soon:
            kind = "expiring_soon"
        else:
            continue
        conn.execute(
            "INSERT OR IGNORE INTO permit_alerts(permit_id, org_id, kind, due_date, created_at) VALUES (?,?,?,?,?)",
            (p["id"], org_id, kind, until, now_iso()),
        )
        code = (p["permit_code"] or "").strip().lower()
        for sh in conn.execute(
            "SELECT * FROM shipments WHERE org_id=?", (org_id,)
        ).fetchall():
            rule = _get_rule(conn, sh["hs_code"])
            permits = [str(x).lower() for x in (rule["permits"] if rule else [])]
            if code not in permits:
                continue
            text = (
                f"Izin {p['permit_code']} "
                + ("kedaluwarsa" if kind == "expired" else "segera kedaluwarsa")
                + f" ({until})"
            )
            exists = conn.execute(
                "SELECT 1 FROM remediation_tasks WHERE shipment_id=? AND finding_text=? AND status IN ('open','in_progress','reopened')",
                (sh["id"], text),
            ).fetchone()
            if not exists:
                conn.execute(
                    "INSERT INTO remediation_tasks(shipment_id, org_id, finding_text, status, due_at, created_by, created_at) VALUES (?,?,?,'open',?,?,?)",
                    (sh["id"], org_id, text, until, "permit-monitor", now_iso()),
                )
    conn.commit()
    return [
        dict(r)
        for r in conn.execute(
            "SELECT a.*, p.permit_code, p.holder, p.valid_until FROM permit_alerts a "
            "JOIN import_permits p ON p.id=a.permit_id WHERE a.org_id=? ORDER BY a.due_date",
            (org_id,),
        ).fetchall()
    ]


def _ops_alerts(conn):
    alerts = []

    def add(sev, code, message, **meta):
        alerts.append(dict({"severity": sev, "code": code, "message": message}, **meta))

    ok, bad_id = audit_verify(conn)
    if not ok:
        add(
            "critical",
            "audit_chain_invalid",
            f"Audit chain tidak valid (first_bad_id={bad_id}).",
            first_bad_id=bad_id,
        )
    try:
        os.makedirs(UPLOAD_DIR, exist_ok=True)
        st = os.statvfs(UPLOAD_DIR)
        free_mb = round(st.f_bavail * st.f_frsize / 1048576, 1)
    except (AttributeError, OSError):
        free_mb = None
    if free_mb is not None:
        if free_mb < 100:
            add(
                "critical",
                "storage_low",
                f"Storage tersisa {free_mb} MB.",
                free_mb=free_mb,
            )
        elif free_mb < 500:
            add(
                "warning",
                "storage_low",
                f"Storage tersisa {free_mb} MB.",
                free_mb=free_mb,
            )
    if not SYNC_EXTRACT:
        backlog = conn.execute(
            "SELECT COUNT(*) FROM ocr_jobs WHERE status IN ('queued','running')"
        ).fetchone()[0]
        if backlog > 50:
            add(
                "warning", "ocr_backlog", f"Antrean OCR {backlog} job.", backlog=backlog
            )
    inproc = os.environ.get("BOXBRIDGE_NOTIFY_INPROCESS", "0") == "1"
    if not inproc:
        add(
            "warning",
            "notify_worker_inactive",
            "Worker notifikasi in-process belum aktif (BOXBRIDGE_NOTIFY_INPROCESS=0).",
        )
    notif = {}
    for r in conn.execute(
        "SELECT status, COUNT(*) AS c FROM notifications GROUP BY status"
    ):
        notif[r["status"]] = r["c"]
    if notif.get("dead_letter"):
        add(
            "warning",
            "notify_dead_letter",
            f"{notif['dead_letter']} notifikasi dead_letter.",
            count=notif["dead_letter"],
        )
    unverified = conn.execute(
        "SELECT COUNT(*) FROM hs_rules WHERE verification_status != 'broker-verified'"
    ).fetchone()[0]
    if unverified:
        add(
            "warning",
            "rule_unverified",
            f"{unverified} rule HS belum diverifikasi broker.",
            count=unverified,
        )
    for org in [
        r["org_id"] for r in conn.execute("SELECT DISTINCT org_id FROM import_permits")
    ]:
        for al in _refresh_permit_alerts(conn, org):
            sev = "critical" if al["kind"] == "expired" else "warning"
            add(
                sev,
                "permit_" + al["kind"],
                f"Izin {al['permit_code']} ({al['holder']}) {al['kind']} pada {al['valid_until']}.",
                permit_id=al["permit_id"],
                org_id=org,
            )
    if not alerts:
        add("informational", "all_clear", "Tidak ada alert operasional.")
    rank = {"critical": 0, "warning": 1, "informational": 2}
    alerts.sort(key=lambda a: rank.get(a["severity"], 9))
    overall = (
        "critical"
        if any(a["severity"] == "critical" for a in alerts)
        else ("warning" if any(a["severity"] == "warning" for a in alerts) else "ok")
    )
    return {"generated_at": now_iso(), "overall": overall, "alerts": alerts}


class BodyError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


class AuthError(Exception):
    def __init__(self, message, status=401):
        super().__init__(message)
        self.status = status


def _b64e(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64d(text):
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _session_cookie(
    role,
    org_id,
    actor,
    ttl=8 * 3600,
    user_id=None,
    session_version=None,
    cred_id=None,
    scopes=None,
):
    payload = {
        "role": role,
        "org": org_id,
        "actor": actor,
        "exp": int(time.time()) + ttl,
        "iat": int(time.time()),
        "sid": secrets.token_hex(8),
    }
    if user_id is not None:
        payload["uid"] = int(user_id)
        payload["sver"] = int(session_version or 1)
    if cred_id is not None:
        payload["cid"] = int(cred_id)
    if scopes is not None:
        payload["scopes"] = sorted(scopes)
    body = _b64e(json.dumps(payload, separators=(",", ":")).encode())
    sig = hmac.new(SECRET_KEY.encode(), body.encode(), hashlib.sha256).hexdigest()
    return body + "." + sig


def _parse_session_cookie(value):
    if not value or "." not in value:
        return None
    body, sig = value.rsplit(".", 1)
    expect = hmac.new(SECRET_KEY.encode(), body.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expect):
        return None
    try:
        data = json.loads(_b64d(body))
    except Exception:
        return None
    if not isinstance(data, dict) or data.get("role") not in ALL_ROLES:
        return None
    if int(data.get("exp", 0)) < int(time.time()):
        return None
    return data


def _csrf_token(cookie_value):
    return hmac.new(
        SECRET_KEY.encode(), b"csrf:" + cookie_value.encode(), hashlib.sha256
    ).hexdigest()


def _redact_path(path):
    parsed = urlparse(path or "")
    parts = [p for p in parsed.path.split("/") if p]
    if (
        len(parts) >= 3
        and parts[0] == "api"
        and parts[1] in ("upload", "report", "review")
    ):
        parts[2] = "<redacted>"
    return "/" + "/".join(parts)


_log_lock = threading.Lock()


def log_event(level, message, **fields):
    rec = {"ts": now_iso(), "level": level, "msg": message}
    for k, v in fields.items():
        sval = str(v)
        if re.search(r"(?i)(token|password|secret|key|authorization|cookie)", k):
            sval = "[REDACTED]"
        rec[k] = sval[:500]
    line = json.dumps(rec, ensure_ascii=False)
    path = os.environ.get("BOXBRIDGE_LOG_FILE") or os.path.join(
        os.path.dirname(os.path.abspath(DB_PATH)), "boxbridge.log"
    )
    try:
        with _log_lock:
            os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
            with open(path, "a", encoding="utf-8") as fh:
                fh.write(line + "\n")
    except OSError:
        print(line, flush=True)


class Handler(BaseHTTPRequestHandler):
    server_version = "BoxbridgeMVP/2.0"
    sys_version = ""
    timeout = 30

    def setup(self):
        super().setup()
        self._req_id = secrets.token_hex(8)
        self._t0 = time.time()
        try:
            self.connection.settimeout(self.timeout)
        except OSError:
            pass

    def log_message(self, fmt, *args):
        pass

    def log_error(self, fmt, *args):
        log_event("error", fmt % args, request_id=getattr(self, "_req_id", ""))

    # ---------- response helpers ----------
    def _headers(self, extra=None):
        self.send_header("X-Request-Id", self._req_id)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
        )
        if self.headers.get("X-Forwarded-Proto", "").lower() == "https" or hasattr(
            self.connection, "cipher"
        ):
            self.send_header(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; base-uri 'self'; form-action 'self'; "
            "script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob: https://tile.openstreetmap.org https://*.tile.openstreetmap.org; "
            "font-src 'self' data:; connect-src 'self'; frame-ancestors 'none'",
        )
        for k, v in (extra or {}).items():
            self.send_header(k, v)

    def _json(self, obj, status=200, extra=None):
        m = getattr(self.server, "metrics", None)
        if m is not None:
            m["requests"] = m.get("requests", 0) + 1
            m["seconds"] = round(
                m.get("seconds", 0.0)
                + (time.time() - getattr(self, "_t0", time.time())),
                4,
            )
            if status >= 400:
                m["errors"] = m.get("errors", 0) + 1
        try:
            log_event(
                "info",
                "http_request",
                request_id=self._req_id,
                method=self.command,
                path=_redact_path(self.path),
                status=status,
                ms=int((time.time() - getattr(self, "_t0", time.time())) * 1000),
            )
        except Exception:  # nosec B110
            pass
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self._headers(extra)
        self.end_headers()
        self.wfile.write(body)

    def _bytes(self, body, content_type, status=200, extra=None):
        m = getattr(self.server, "metrics", None)
        if m is not None:
            m["requests"] = m.get("requests", 0) + 1
            m["seconds"] = round(
                m.get("seconds", 0.0)
                + (time.time() - getattr(self, "_t0", time.time())),
                4,
            )
            if status >= 400:
                m["errors"] = m.get("errors", 0) + 1
        try:
            log_event(
                "info",
                "http_request",
                request_id=self._req_id,
                method=self.command,
                path=_redact_path(self.path),
                status=status,
                ms=int((time.time() - getattr(self, "_t0", time.time())) * 1000),
            )
        except Exception:  # nosec B110
            pass
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self._headers(extra)
        self.end_headers()
        self.wfile.write(body)

    def _read_body(self, limit, required=True):
        if (self.headers.get("Transfer-Encoding") or "").strip():
            raise BodyError(
                "Transfer-Encoding tidak didukung; kirim Content-Length.", 400
            )
        raw = self.headers.get("Content-Length")
        if raw is None:
            if required:
                raise BodyError("Content-Length wajib ada.", 411)
            return b""
        raw = raw.strip()
        if not re.fullmatch(r"\d+", raw):
            raise BodyError("Content-Length tidak valid.", 400)
        length = int(raw)
        if length > limit:
            raise OverflowError("Body terlalu besar.")
        if length == 0:
            return b""
        data = self.rfile.read(length)
        if len(data) != length:
            raise BodyError("Body tidak lengkap.", 400)
        return data

    def _json_body(self):
        raw = self._read_body(MAX_JSON, required=True)
        if not raw:
            return {}
        try:
            data = json.loads(raw)
        except (ValueError, UnicodeDecodeError):
            raise ValueError("Body JSON tidak valid")
        if not isinstance(data, dict):
            raise ValueError("Body JSON tidak valid")
        return data

    def _route(self):
        parsed = urlparse(self.path)
        path = parsed.path
        parts = [unquote(p) for p in path.strip("/").split("/") if p]
        query = {}
        for pair in (parsed.query or "").split("&"):
            if "=" in pair:
                k, v = pair.split("=", 1)
                query[unquote(k)] = unquote(v.replace("+", " "))
        return path, parts, query

    # ---------- auth / guards ----------
    def _client_ip(self):
        peer = self.client_address[0] if self.client_address else "unknown"
        if peer in TRUSTED_PROXIES:
            xff = self.headers.get("X-Forwarded-For")
            if xff:
                return xff.split(",")[0].strip() or peer
        return peer

    def _rate_limit(self, bucket="api", limit=None):
        limit = limit or RATE_LIMIT
        ip = self._client_ip()
        if ip in ("127.0.0.1", "::1") and not IS_PROD:
            return True
        now = time.time()
        with db() as conn:
            conn.execute(
                "DELETE FROM rate_limit_events WHERE ts<?", (now - RATE_WINDOW,)
            )
            cnt = conn.execute(
                "SELECT COUNT(*) FROM rate_limit_events WHERE bucket=? AND client_key=? AND ts>?",
                (bucket, ip, now - RATE_WINDOW),
            ).fetchone()[0]
            if cnt >= limit:
                conn.execute(
                    "INSERT INTO rate_limit_events(bucket, client_key, ts, blocked) VALUES (?,?,?,1)",
                    (bucket, ip, now),
                )
                conn.commit()
                log_event(
                    "warn",
                    "rate_limit_blocked",
                    bucket=bucket,
                    client=ip,
                    request_id=self._req_id,
                )
                self._json(
                    {"error": "Terlalu banyak permintaan"},
                    429,
                    {"Retry-After": str(int(RATE_WINDOW))},
                )
                return False
            conn.execute(
                "INSERT INTO rate_limit_events(bucket, client_key, ts, blocked) VALUES (?,?,?,0)",
                (bucket, ip, now),
            )
            conn.commit()
        return True

    def _cookies(self):
        out = {}
        for part in (self.headers.get("Cookie") or "").split(";"):
            if "=" in part:
                k, v = part.split("=", 1)
                out[k.strip()] = v.strip()
        return out

    def _auth(self):
        cookie = self._cookies().get("bb_session")
        sess = _parse_session_cookie(cookie)
        if sess:
            scopes = sess.get("scopes")
            if sess.get("uid") is not None:
                with db() as conn:
                    u = conn.execute(
                        "SELECT * FROM app_users WHERE id=?", (int(sess["uid"]),)
                    ).fetchone()
                if (
                    not u
                    or not u["active"]
                    or int(u["session_version"] or 1) != int(sess.get("sver") or 0)
                    or u["role"] != sess["role"]
                    or (u["org_id"] or "default") != (sess.get("org") or "default")
                ):
                    return None
            if sess.get("cid") is not None:
                with db() as conn:
                    cred = conn.execute(
                        "SELECT * FROM role_credentials WHERE id=?", (int(sess["cid"]),)
                    ).fetchone()
                    now = now_iso()
                    if (
                        not cred
                        or cred["revoked_at"]
                        or (cred["expires_at"] and cred["expires_at"] < now)
                        or cred["role"] != sess["role"]
                        or (cred["org_id"] or "default")
                        != (sess.get("org") or "default")
                    ):
                        return None
                    scopes = sorted(_credential_scopes(cred))
            return {
                "role": sess["role"],
                "actor": sess.get("actor") or sess["role"],
                "org_id": sess.get("org") or "default",
                "via": "cookie",
                "cookie": cookie,
                "user_id": sess.get("uid"),
                "scopes": scopes,
            }
        if cookie:
            return None
        supplied = (
            self.headers.get("X-Owner-Token") or self.headers.get("X-Api-Token") or ""
        )
        authz = self.headers.get("Authorization") or ""
        if authz.lower().startswith("bearer "):
            supplied = authz[7:].strip()
        tokens = _role_tokens()
        if supplied:
            with db() as conn:
                found = _credential_for_token(conn, supplied)
                if found:
                    row, scopes = found
                    conn.execute(
                        "UPDATE role_credentials SET last_used_at=? WHERE id=?",
                        (now_iso(), row["id"]),
                    )
                    conn.commit()
                    return {
                        "role": row["role"],
                        "actor": row["label"] or row["role"],
                        "org_id": row["org_id"] or "default",
                        "via": "credential",
                        "cred_id": row["id"],
                        "scopes": sorted(scopes),
                    }
            for tok, role in tokens.items():
                if secrets.compare_digest(supplied, tok):
                    return {
                        "role": role,
                        "actor": role,
                        "org_id": _role_org(role),
                        "via": "token",
                        "scopes": sorted(ROLE_PERMS.get(role, set())),
                    }
            return None
        if not IS_PROD and not supplied:
            if DEMO_ENABLED:
                return {
                    "role": "demo_operator",
                    "actor": "demo",
                    "org_id": "demo",
                    "via": "demo",
                    "scopes": sorted(ROLE_PERMS["demo_operator"]),
                }
            if not tokens:
                return {
                    "role": "system_admin",
                    "actor": "dev",
                    "org_id": "default",
                    "via": "dev",
                    "scopes": sorted(ROLE_PERMS["system_admin"]),
                }
        return None

    def _send_auth_error(self, ctx):
        if ctx is None:
            self._json({"error": "Autentikasi diperlukan"}, 401)
        else:
            self._json({"error": "Akses ditolak untuk role ini"}, 403)
        return None

    def _require(self, perm):
        ctx = self._auth()
        if ctx is None:
            return self._send_auth_error(None)
        allowed = set(ctx.get("scopes") or ROLE_PERMS.get(ctx["role"], set()))
        if perm not in allowed:
            return self._send_auth_error(ctx)
        return ctx

    def _csrf_ok(self, ctx, json_post=True):
        if ctx and ctx.get("via") == "cookie":
            supplied = self.headers.get("X-CSRF-Token") or ""
            expect = _csrf_token(ctx.get("cookie") or "")
            if not secrets.compare_digest(supplied, expect):
                return False, 403
        if json_post:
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
                h = urlparse(val).netloc or urlparse(val).path
            except Exception:
                h = val
            if host and h and h != host:
                return False, 403
        return True, None

    def _shipment_for_org(self, conn, sid, ctx):
        s = conn.execute("SELECT * FROM shipments WHERE id=?", (sid,)).fetchone()
        if not s:
            raise KeyError("Shipment tidak ditemukan")
        if (s["org_id"] or "default") != (ctx["org_id"] or "default"):
            raise PermissionError("Shipment berada di organisasi lain.")
        if ctx["role"] in DEMO_ROLES and (
            (s["data_origin"] or "") != "demo" or (s["org_id"] or "") != "demo"
        ):
            raise PermissionError("Role demo hanya boleh mengakses fixture demo.")
        if ctx["role"] == "broker_reviewer":
            assigned = (
                (s["assigned_reviewer"] or "").strip()
                if "assigned_reviewer" in s.keys()
                else ""
            )
            if assigned != (ctx.get("actor") or ""):
                raise PermissionError("Shipment tidak ditugaskan ke reviewer ini.")
        return s

    def _sanitize_detail(self, d):
        for k in ("token", "share_token", "review_token"):
            d.pop(k, None)
        return d

    def _handle(self, fn):
        try:
            return fn()
        except AuthError as exc:
            self._json({"error": str(exc)}, exc.status)
        except PermissionError as exc:
            self._json({"error": str(exc)}, 403)
        except UploadError as exc:
            self._json({"error": str(exc)}, exc.status)
        except BodyError as exc:
            self._json({"error": str(exc)}, exc.status)
        except OverflowError as exc:
            self._json({"error": str(exc) or "Body terlalu besar."}, 413)
        except ValueError as exc:
            self._json({"error": str(exc)}, 400)
        except KeyError as exc:
            self._json({"error": str(exc).strip("'")}, 404)
        except Exception as exc:  # pragma: no cover
            log_event(
                "error",
                "unhandled_exception",
                request_id=self._req_id,
                exc_type=type(exc).__name__,
                detail=str(exc)[:300],
            )
            self._json(
                {"error": "Terjadi kesalahan internal.", "request_id": self._req_id},
                500,
            )

    def _origin_default(self):
        return "demo" if DEMO_ENABLED else "production"

    # ---------- GET ----------
    def do_GET(self):
        path, parts, query = self._route()
        if not self._rate_limit("read", RATE_LIMIT):
            return

        def run():
            if path == "/healthz":
                return self._json({"status": "ok", "env": APP_ENV})
            if path == "/readyz":
                checks = {}
                try:
                    t0 = time.time()
                    with db() as conn:
                        conn.execute("SELECT 1").fetchone()
                        checks["db_latency_ms"] = round((time.time() - t0) * 1000, 2)
                        migs = {
                            r["version"]
                            for r in conn.execute(
                                "SELECT version FROM schema_migrations"
                            )
                        }
                        checks["schema_migrations_ok"] = (
                            "v12-audit" in migs and "v13-hardening" in migs
                        )
                        notif = {}
                        for r in conn.execute(
                            "SELECT status, COUNT(*) AS c FROM notifications GROUP BY status"
                        ):
                            notif[r["status"]] = r["c"]
                        checks["notifications"] = notif
                        rules = {}
                        for r in conn.execute(
                            "SELECT verification_status, COUNT(*) AS c FROM hs_rules GROUP BY verification_status"
                        ):
                            rules[r["verification_status"]] = r["c"]
                        checks["rule_registry"] = rules
                    os.makedirs(UPLOAD_DIR, exist_ok=True)
                    checks["storage_writable"] = os.access(UPLOAD_DIR, os.W_OK)
                    try:
                        st = os.statvfs(UPLOAD_DIR)
                        checks["storage_free_mb"] = round(
                            st.f_bavail * st.f_frsize / 1048576, 1
                        )
                    except (AttributeError, OSError):
                        checks["storage_free_mb"] = None
                    checks["encryption_key_configured"] = bool(
                        os.environ.get("BOXBRIDGE_ENCRYPTION_KEY")
                    )
                    checks["ocr_worker_expected"] = not SYNC_EXTRACT
                    checks["notify_inprocess_enabled"] = (
                        os.environ.get("BOXBRIDGE_NOTIFY_INPROCESS", "0") == "1"
                    )
                    checks["notify_channel"] = os.environ.get(
                        "BOXBRIDGE_NOTIFY_CHANNEL", "outbox"
                    )
                    ok = bool(
                        checks["storage_writable"] and checks["schema_migrations_ok"]
                    )
                    return self._json(
                        {"status": "ready" if ok else "not_ready", "checks": checks},
                        200 if ok else 503,
                    )
                except Exception:
                    return self._json({"status": "not_ready", "checks": checks}, 503)
            if path == "/api/auth/me":
                cfg = {"env": APP_ENV, "demo_enabled": DEMO_ENABLED}
                ctx = self._auth()
                if not ctx:
                    return self._json({"authenticated": False, **cfg})
                out = {
                    "authenticated": True,
                    "role": ctx["role"],
                    "actor": ctx["actor"],
                    "org_id": ctx["org_id"],
                    "via": ctx.get("via", ""),
                    **cfg,
                }
                if ctx.get("via") == "cookie":
                    out["csrf_token"] = _csrf_token(ctx.get("cookie") or "")
                return self._json(out)
            if path == "/api/track":
                token = str(query.get("token") or "").strip()
                if not token:
                    return self._json({"error": "Token tracking wajib diisi."}, 400)
                with db() as conn:
                    tt = conn.execute(
                        "SELECT * FROM tracking_tokens WHERE token_hash=?",
                        (_sha256(token),),
                    ).fetchone()
                    now = now_iso()
                    if (
                        not tt
                        or tt["revoked_at"]
                        or (tt["expires_at"] and tt["expires_at"] < now)
                    ):
                        return self._json(
                            {"error": "Token tracking tidak valid atau kedaluwarsa."},
                            404,
                        )
                    s = conn.execute(
                        "SELECT * FROM shipments WHERE id=?", (tt["shipment_id"],)
                    ).fetchone()
                    if not s or (s["org_id"] or "default") != (
                        tt["org_id"] or "default"
                    ):
                        return self._json(
                            {"error": "Token tracking tidak valid atau kedaluwarsa."},
                            404,
                        )
                    conn.execute(
                        "UPDATE tracking_tokens SET use_count=use_count+1, last_used_at=? WHERE id=?",
                        (now, tt["id"]),
                    )
                    conn.commit()
                    events = []
                    for r in conn.execute(
                        "SELECT provider, external_id, event_type, status, occurred_at, received_at, verified, source_authenticated, payload_json "
                        "FROM tracking_events WHERE shipment_id=? ORDER BY occurred_at DESC, id DESC",
                        (s["id"],),
                    ).fetchall():
                        try:
                            payload = json.loads(r["payload_json"] or "{}")
                            if not isinstance(payload, dict):
                                payload = {}
                        except (TypeError, ValueError):
                            payload = {}
                        loc = str(
                            payload.get("location") or payload.get("port") or ""
                        ).strip()[:120]
                        verified = int(r["verified"] or 0)
                        src_auth = int(r["source_authenticated"] or 0)
                        events.append(
                            {
                                "provider": r["provider"],
                                "external_id": r["external_id"],
                                "event_type": r["event_type"],
                                "status": r["status"],
                                "occurred_at": r["occurred_at"],
                                "received_at": r["received_at"],
                                "verified": verified,
                                "source_authenticated": src_auth,
                                "trust_level": (
                                    "carrier_confirmed"
                                    if verified
                                    else (
                                        "source_authenticated"
                                        if src_auth
                                        else "manual_or_simulated"
                                    )
                                ),
                                "location": loc,
                            }
                        )
                route = _tracking_route(s)
                return self._json(
                    {
                        "ref": s["ref"],
                        "stage": route["stage"],
                        "stage_name": route["stage_name"],
                        "stages": route["stages"],
                        "origin": s["origin"] if "origin" in s.keys() else "",
                        "destination": s["destination"]
                        if "destination" in s.keys()
                        else "",
                        "origin_coords": route["origin"],
                        "destination_coords": route["destination"],
                        "progress": route["progress"],
                        "tracking_events": events,
                        "route_quality": {
                            "type": "schematic_stage_based",
                            "is_gps": False,
                            "note": "Rute bersifat skematis berdasarkan tahap dan pelabuhan; bukan GPS real-time.",
                        },
                        "updated_at": s["updated_at"]
                        if "updated_at" in s.keys()
                        else "",
                    }
                )
            if path.startswith("/api/report/"):
                return self._get_report(parts)
            if path.startswith("/api/review/"):
                return self._get_review(parts)
            if path.startswith("/api/upload/"):
                return self._get_upload(parts)
            if path.startswith("/api/"):
                ctx = self._require("read")
                if not ctx:
                    return
                if self._feature_get(path, parts, query, ctx):
                    return
                return self._api_get(path, parts, query, ctx)
            return self._static(path)

        self._handle(run)

    def _get_report(self, parts):
        if len(parts) != 3:
            return self._json({"error": "Endpoint tidak ditemukan"}, 404)
        with db() as conn:
            sid = _resolve_token(conn, parts[2], "share")
            d = _detail(conn, sid) if sid else None
        if not d:
            return self._json({"error": "Link laporan tidak valid"}, 404)
        self._sanitize_detail(d)
        d.pop("review_history", None)
        return self._json(d)

    def _get_review(self, parts):
        if len(parts) != 3:
            return self._json({"error": "Endpoint tidak ditemukan"}, 404)
        with db() as conn:
            d = _review_detail(conn, parts[2])
        if not d:
            return self._json({"error": "Link review tidak valid"}, 404)
        return self._json(d)

    def _get_upload(self, parts):
        if len(parts) != 3:
            return self._json({"error": "Endpoint tidak ditemukan"}, 404)
        with db() as conn:
            sid = _resolve_token(conn, parts[2], "upload")
            s = (
                conn.execute("SELECT * FROM shipments WHERE id=?", (sid,)).fetchone()
                if sid
                else None
            )
            if not s:
                return self._json({"error": "Link upload tidak valid"}, 404)
            docs = [
                {
                    "doc_key": d["doc_key"],
                    "label": d["label"],
                    "required": d["required"],
                    "requirement_status": d["requirement_status"],
                    "received": d["received"],
                    "filename": d["filename"],
                    "size": d["size"],
                    "uploaded_at": d["uploaded_at"],
                }
                for d in conn.execute(
                    "SELECT * FROM docs WHERE shipment_id=? ORDER BY rowid", (sid,)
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

    def _api_get(self, path, parts, query, ctx):
        if path == "/api/audit/verify":
            with db() as conn:
                ok, bad_id = audit_verify(conn)
            return self._json({"ok": ok, "first_bad_id": bad_id})
        if path == "/api/export/pilot.csv":
            origin = (query.get("data_origin") or self._origin_default()).strip()
            with db() as conn:
                rows = conn.execute(
                    "SELECT id FROM shipments WHERE org_id=? AND data_origin=? ORDER BY id",
                    (ctx["org_id"], origin),
                ).fetchall()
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
                    "data_origin",
                    "pilot_id",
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
                        d.get("data_origin") or "",
                        d.get("pilot_id") or "",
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
            self._headers()
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/api/meta":
            with db() as conn:
                rules = [
                    _rule_public(dict(r, permits=json.loads(r["permits"])))
                    for r in conn.execute("SELECT * FROM hs_rules ORDER BY hs_code")
                ]
                stats = self._stats(conn, ctx)
            return self._json(
                {
                    "stages": STAGES,
                    "rules": rules,
                    "conditional_rules": CONDITIONAL_RULE_CATALOG,
                    "stats": stats,
                    "env": APP_ENV,
                    "demo_enabled": DEMO_ENABLED,
                    "data_origins": ["production", "pilot", "demo"],
                }
            )
        if path == "/api/shipments":
            origin = (query.get("data_origin") or self._origin_default()).strip()
            if origin not in ("production", "pilot", "demo"):
                return self._json({"error": "data_origin tidak valid"}, 400)
            try:
                limit = min(200, max(1, int(query.get("limit", "100"))))
                offset = max(0, int(query.get("offset", "0")))
            except ValueError:
                return self._json({"error": "limit/offset tidak valid"}, 400)
            with db() as conn:
                where = "org_id=? AND data_origin=?"
                params = [ctx["org_id"], origin]
                if ctx["role"] == "broker_reviewer":
                    where += " AND assigned_reviewer=?"
                    params.append(ctx["actor"])
                total = conn.execute(
                    f"SELECT COUNT(*) FROM shipments WHERE {where}",  # nosec B608
                    params,  # nosec B608 - where dari builder internal
                ).fetchone()[0]
                rows = conn.execute(
                    f"SELECT id FROM shipments WHERE {where} ORDER BY id DESC LIMIT ? OFFSET ?",  # nosec B608
                    params + [limit, offset],
                ).fetchall()
                items = []
                for r in rows:
                    d = _detail(conn, r["id"])
                    d.pop("events", None)
                    self._sanitize_detail(d)
                    items.append(d)
            return self._json(
                {
                    "shipments": items,
                    "total": total,
                    "limit": limit,
                    "offset": offset,
                    "data_origin": origin,
                }
            )
        if len(parts) == 3 and parts[1] == "shipments":
            try:
                sid = int(parts[2])
            except ValueError:
                return self._json({"error": "ID shipment tidak valid"}, 400)
            with db() as conn:
                s = self._shipment_for_org(conn, sid, ctx)
                d = _detail(conn, s["id"])
            self._sanitize_detail(d)
            d["review_history"] = self._reviews_history_safe(sid)
            return self._json(d)
        return self._json({"error": "Endpoint tidak ditemukan"}, 404)

    def _reviews_history_safe(self, sid):
        with db() as conn:
            return _review_history(conn, sid)

    def _stats(self, conn, ctx):
        origin = self._origin_default()
        rows = conn.execute(
            "SELECT id FROM shipments WHERE org_id=? AND data_origin=?",
            (ctx["org_id"], origin),
        ).fetchall()
        details = [_detail(conn, r["id"]) for r in rows]
        total = len(details)
        return {
            "total": total,
            "data_origin": origin,
            "released": sum(1 for d in details if d["stage"] >= len(STAGES) - 1),
            "in_transit": sum(1 for d in details if d["stage"] in (3, 4)),
            "blocked": sum(1 for d in details if d["compliance"]["blockers"]),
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
                sum(_pilot_saved(d) for d in details if _pilot_saved(d) is not None), 2
            ),
        }

    # ---------- POST ----------
    def do_POST(self):
        path, parts, query = self._route()
        bucket = (
            "auth"
            if path == "/api/auth/login"
            else ("upload" if len(parts) >= 2 and parts[1] == "upload" else "write")
        )
        limit = (
            RATE_LIMIT_AUTH
            if bucket == "auth"
            else (RATE_LIMIT_UPLOAD if bucket == "upload" else RATE_LIMIT)
        )
        if not self._rate_limit(bucket, limit):
            return

        def run():
            if path == "/api/auth/login":
                return self._login()
            if path == "/api/auth/logout":
                return self._logout()
            if path == "/api/tracking/webhook":
                return self._tracking_webhook()
            if path == "/api/notifications/provider-callback":
                return self._notification_callback()
            if path.startswith("/api/") and self._feature_post(path, parts, query):
                return
            is_upload = len(parts) == 4 and parts[1] == "upload" and parts[3]
            is_review = (
                len(parts) == 4 and parts[1] == "review" and parts[3] == "review"
            )
            if is_upload:
                return self._upload(parts[2], parts[3])
            if is_review:
                return self._review_post(parts[2])
            if len(parts) >= 2 and parts[1] == "shipments":
                return self._shipment_post(parts, query)
            return self._json({"error": "Endpoint tidak ditemukan"}, 404)

        self._handle(run)

    def _login(self):
        data = self._json_body()
        token = str(data.get("token") or "").strip()
        role = None
        actor = None
        user_id = None
        user_row = None
        org_id = "default"
        otp_counter = None
        cred_id = None
        scopes = None
        for tok, r in _role_tokens().items():
            if secrets.compare_digest(token, tok):
                role = r
                actor = r
                org_id = _role_org(r)
                scopes = sorted(ROLE_PERMS.get(r, set()))
                break
        if not role and token:
            with db() as conn:
                u = conn.execute(
                    "SELECT * FROM app_users WHERE token_hash=?", (_sha256(token),)
                ).fetchone()
                if u and not u["active"]:
                    time.sleep(0.2)
                    raise AuthError("Akun nonaktif", 401)
                if (
                    u
                    and IS_PROD
                    and u["role"]
                    in ("system_admin", "platform_admin", "compliance_reviewer")
                    and not u["twofa_enabled"]
                ):
                    time.sleep(0.2)
                    raise AuthError(
                        "MFA wajib aktif untuk akun privileged di production", 403
                    )
                if u and u["twofa_enabled"]:
                    otp = str(data.get("otp") or "").strip()
                    recovery = str(data.get("recovery_code") or "").strip()
                    secret = _decrypt_field(u["twofa_secret"])
                    matched = _totp_match_counter(secret, otp)
                    if matched is not None and matched > int(
                        u["last_totp_counter"] or 0
                    ):
                        otp_counter = matched
                    elif recovery:
                        rc = conn.execute(
                            "SELECT * FROM user_recovery_codes WHERE user_id=? AND code_hash=? AND used_at=''",
                            (u["id"], _sha256(recovery.upper())),
                        ).fetchone()
                        if not rc:
                            time.sleep(0.2)
                            raise AuthError("Kode 2FA/recovery tidak valid", 401)
                        conn.execute(
                            "UPDATE user_recovery_codes SET used_at=? WHERE id=?",
                            (now_iso(), rc["id"]),
                        )
                        conn.commit()
                    else:
                        time.sleep(0.2)
                        raise AuthError("Kode 2FA diperlukan atau salah", 401)
                if u:
                    user_row = u
                    role = u["role"]
                    actor = u["email"] or u["name"]
                    org_id = u["org_id"] or "default"
                    user_id = u["id"]
                    scopes = sorted(ROLE_PERMS.get(role, set()))
                if not u:
                    found = _credential_for_token(conn, token)
                    if found:
                        crow, cscopes = found
                        role = crow["role"]
                        actor = crow["label"] or crow["role"]
                        org_id = crow["org_id"] or "default"
                        cred_id = crow["id"]
                        scopes = sorted(cscopes)
                        conn.execute(
                            "UPDATE role_credentials SET last_used_at=? WHERE id=?",
                            (now_iso(), cred_id),
                        )
                        conn.commit()
        if not role:
            time.sleep(0.2)
            raise AuthError("Token tidak valid", 401)
        cookie = _session_cookie(
            role,
            org_id,
            actor,
            user_id=user_id,
            session_version=(user_row["session_version"] if user_row else None),
            cred_id=cred_id,
            scopes=scopes,
        )
        secure = (
            "; Secure"
            if (
                IS_PROD
                or (self.headers.get("X-Forwarded-Proto") or "").lower() == "https"
            )
            else ""
        )
        with db() as conn:
            if user_id:
                if otp_counter is not None:
                    conn.execute(
                        "UPDATE app_users SET last_login_at=?, updated_at=?, last_totp_counter=? WHERE id=?",
                        (now_iso(), now_iso(), otp_counter, user_id),
                    )
                else:
                    conn.execute(
                        "UPDATE app_users SET last_login_at=?, updated_at=? WHERE id=?",
                        (now_iso(), now_iso(), user_id),
                    )
            audit_append(
                conn,
                "auth.login",
                actor=actor,
                role=role,
                entity_type="session",
                entity_id=actor
                if user_id
                else (f"credential:{cred_id}" if cred_id else role),
                org_id=org_id,
            )
            conn.commit()
        return self._json(
            {
                "authenticated": True,
                "role": role,
                "actor": actor,
                "org_id": org_id,
                "scopes": scopes or sorted(ROLE_PERMS.get(role, set())),
                "csrf_token": _csrf_token(cookie),
            },
            extra={
                "Set-Cookie": f"bb_session={cookie}; HttpOnly; SameSite=Lax; Path=/{secure}"
            },
        )

    def _tracking_webhook(self):
        expected = os.environ.get("BOXBRIDGE_TRACKING_WEBHOOK_SECRET", "").strip()
        if not expected:
            return self._json(
                {
                    "error": "Webhook tracking belum dikonfigurasi (set BOXBRIDGE_TRACKING_WEBHOOK_SECRET)."
                },
                503,
            )
        raw = self._read_body(MAX_JSON, required=True)
        raw_text = ""
        try:
            raw_text = raw.decode("utf-8")
        except UnicodeDecodeError:
            raise ValueError("Body webhook tidak valid")
        sig = (self.headers.get("X-Boxbridge-Signature") or "").strip()
        ts_raw = (self.headers.get("X-Boxbridge-Timestamp") or "").strip()
        nonce = (self.headers.get("X-Boxbridge-Nonce") or "").strip()[:128]
        if not sig or not ts_raw or not nonce:
            return self._json(
                {
                    "error": "Header X-Boxbridge-Signature, X-Boxbridge-Timestamp, dan X-Boxbridge-Nonce wajib ada."
                },
                401,
            )
        try:
            ts_val = int(ts_raw)
        except ValueError:
            return self._json({"error": "Timestamp webhook tidak valid."}, 401)
        if abs(int(time.time()) - ts_val) > 300:
            return self._json(
                {"error": "Timestamp webhook di luar toleransi 300 detik."}, 401
            )
        expect_sig = hmac.new(
            expected.encode("utf-8"),
            (ts_raw + ".").encode("utf-8") + raw,
            hashlib.sha256,
        ).hexdigest()
        got_sig = sig[7:] if sig.lower().startswith("sha256=") else sig
        if not secrets.compare_digest(got_sig, expect_sig):
            return self._json({"error": "Signature webhook tidak valid."}, 401)
        try:
            data = json.loads(raw_text) if raw_text else {}
        except ValueError:
            raise ValueError("Body JSON tidak valid")
        if not isinstance(data, dict):
            raise ValueError("Body JSON tidak valid")
        ref = str(data.get("ref") or "").strip()
        if not ref:
            raise ValueError("ref wajib diisi")
        provider = str(data.get("provider") or "").strip()[:80]
        allowed = {
            p.strip()
            for p in os.environ.get(
                "BOXBRIDGE_TRACKING_PROVIDERS", "jne-api,demo-carrier,carrierX,webhook"
            ).split(",")
            if p.strip()
        }
        if not provider or provider not in allowed:
            return self._json(
                {"error": "Provider tracking tidak terdaftar/diizinkan."}, 403
            )
        external_id = str(data.get("external_id") or "").strip()[:200]
        event_type = str(data.get("event_type") or "").strip()[:80]
        status = str(data.get("status") or "")[:80]
        occurred_at = str(data.get("occurred_at") or now_iso())[:64]
        location = str(data.get("location") or "")[:160]
        payload = data.get("payload") if isinstance(data.get("payload"), dict) else {}
        if location:
            payload["location"] = location
        if not external_id or not event_type:
            raise ValueError("external_id dan event_type wajib diisi")
        dedup = _sha256(f"{provider}|{external_id}|{event_type}|{status}|{occurred_at}")
        with db() as conn:
            ship = conn.execute(
                "SELECT id, org_id FROM shipments WHERE ref=? COLLATE NOCASE", (ref,)
            ).fetchone()
            if not ship:
                raise KeyError("Shipment tidak ditemukan")
            try:
                conn.execute(
                    "INSERT INTO webhook_nonces(nonce, seen_at) VALUES (?,?)",
                    (nonce, now_iso()),
                )
            except sqlite3.IntegrityError:
                return self._json(
                    {"error": "Nonce webhook sudah pernah dipakai (replay)."}, 409
                )
            cur = conn.execute(
                "INSERT OR IGNORE INTO tracking_events(shipment_id, provider, external_id, event_type, status, occurred_at, received_at, payload_json, dedup_hash, verified, source_authenticated, raw_sha256) VALUES (?,?,?,?,?,?,?,?,?,0,1,?)",
                (
                    ship["id"],
                    provider,
                    external_id,
                    event_type,
                    status,
                    occurred_at,
                    now_iso(),
                    json.dumps(payload, ensure_ascii=False),
                    dedup,
                    _sha256(raw),
                ),
            )
            inserted = cur.rowcount > 0
            if inserted:
                audit_append(
                    conn,
                    "tracking.webhook",
                    actor=f"provider:{provider}",
                    role="carrier_webhook",
                    entity_type="shipment",
                    entity_id=ship["id"],
                    after={
                        "provider": provider,
                        "event_type": event_type,
                        "status": status,
                        "source_authenticated": True,
                    },
                    org_id=ship["org_id"] or "default",
                )
            conn.commit()
        return self._json(
            {
                "inserted": inserted,
                "duplicate": not inserted,
                "ref": ref,
                "source_authenticated": True,
                "verified": False,
            },
            201 if inserted else 200,
        )

    def _notification_callback(self):
        secret = os.environ.get("BOXBRIDGE_NOTIFY_CALLBACK_SECRET", "").strip()
        if not secret:
            return self._json(
                {"error": "Callback notifikasi belum dikonfigurasi."}, 503
            )
        raw = self._read_body(MAX_JSON, required=True)
        sig = (self.headers.get("X-Boxbridge-Signature") or "").strip()
        expect = hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
        got = sig[7:] if sig.lower().startswith("sha256=") else sig
        if not got or not secrets.compare_digest(got, expect):
            return self._json({"error": "Signature callback tidak valid."}, 401)
        try:
            data = json.loads(raw.decode("utf-8") or "{}")
        except (ValueError, UnicodeDecodeError):
            raise ValueError("Body JSON tidak valid")
        if not isinstance(data, dict):
            raise ValueError("Body JSON tidak valid")
        event_id = str(data.get("event_id") or "").strip()[:120]
        msg_id = str(data.get("provider_message_id") or "").strip()[:200]
        status = str(data.get("status") or "").strip().lower()
        if (
            not event_id
            or not msg_id
            or status not in ("accepted", "delivered", "read", "failed")
        ):
            raise ValueError(
                "event_id, provider_message_id, dan status (accepted/delivered/read/failed) wajib diisi."
            )
        with db() as conn:
            cur = conn.execute(
                "INSERT OR IGNORE INTO notification_callbacks(event_id, provider_message_id, status, payload_json, received_at) VALUES (?,?,?,?,?)",
                (
                    event_id,
                    msg_id,
                    status,
                    json.dumps(data, ensure_ascii=False)[:4000],
                    now_iso(),
                ),
            )
            duplicate = cur.rowcount == 0
            if not duplicate:
                if status == "failed":
                    conn.execute(
                        "UPDATE notifications SET provider_status=?, last_response=?, status='failed', error=? WHERE provider_message_id=?",
                        (
                            status,
                            json.dumps(data, ensure_ascii=False)[:500],
                            "provider_failed",
                            msg_id,
                        ),
                    )
                else:
                    conn.execute(
                        "UPDATE notifications SET provider_status=?, last_response=? WHERE provider_message_id=?",
                        (status, json.dumps(data, ensure_ascii=False)[:500], msg_id),
                    )
                audit_append(
                    conn,
                    "notification.callback",
                    actor="provider_callback",
                    role="system",
                    entity_type="notification",
                    entity_id=msg_id,
                    after={"event_id": event_id, "status": status},
                    org_id="default",
                )
            conn.commit()
        return self._json(
            {
                "ok": True,
                "duplicate": duplicate,
                "provider_message_id": msg_id,
                "status": status,
            }
        )

    def _logout(self):
        return self._json(
            {"authenticated": False},
            extra={
                "Set-Cookie": "bb_session=; HttpOnly; SameSite=Lax; Path=/; Max-Age=0"
            },
        )

    def _shipment_post(self, parts, query):
        ctx = self._require("write" if len(parts) == 2 else "advance")
        if not ctx:
            return
        if len(parts) == 2 and parts[1] == "shipments":
            ok, code = self._csrf_ok(ctx, json_post=True)
            if not ok:
                return self._json({"error": "Permintaan tidak valid"}, code)
            idem_key = (self.headers.get("Idempotency-Key") or "").strip()[:120]
            if idem_key:
                with db() as conn:
                    row = conn.execute(
                        "SELECT * FROM idempotency_keys WHERE key=? AND org_id=? AND path=?",
                        (idem_key, ctx["org_id"], "/api/shipments"),
                    ).fetchone()
                    if row:
                        return self._json(
                            json.loads(row["response_json"]), row["status"]
                        )
            data = self._json_body()
            data["org_id"] = ctx["org_id"]
            data.pop("data_origin", None) if IS_PROD else None
            with db() as conn:
                created = _create_shipment(
                    conn, data, actor=ctx["actor"], role=ctx["role"]
                )
                detail = _detail(conn, created["id"])
                detail.update(
                    {
                        "token": created["token"],
                        "share_token": created["share_token"],
                        "review_token": created["review_token"],
                    }
                )
                if idem_key:
                    conn.execute(
                        "INSERT OR REPLACE INTO idempotency_keys(key, org_id, path, status, response_json, created_at) VALUES (?,?,?,?,?,?)",
                        (
                            idem_key,
                            ctx["org_id"],
                            "/api/shipments",
                            201,
                            json.dumps(detail, ensure_ascii=False),
                            now_iso(),
                        ),
                    )
                    conn.commit()
            return self._json(detail, 201)
        try:
            sid = int(parts[2])
        except ValueError:
            raise ValueError("ID shipment tidak valid")
        action = parts[3] if len(parts) > 3 else None
        if action not in (
            "advance",
            "dispatch",
            "upload",
            "pilot",
            "evidence",
            "waivers",
            "review",
        ):
            return self._json({"error": "Aksi tidak dikenal"}, 404)
        if action == "upload":
            if len(parts) != 5:
                return self._json({"error": "Endpoint tidak ditemukan"}, 404)
            ctx2 = self._require("write")
            if not ctx2:
                return
            ok, code = self._csrf_ok(ctx2, json_post=False)
            if not ok:
                return self._json({"error": "Permintaan tidak valid"}, code)
            return self._buyer_upload(sid, parts[4], ctx2)
        if action in ("advance", "dispatch"):
            ctx2 = self._require("advance")
            if not ctx2:
                return
            ok, code = self._csrf_ok(ctx2, json_post=True)
            if not ok:
                return self._json({"error": "Permintaan tidak valid"}, code)
            self._json_body()
            with db() as conn:
                s = self._shipment_for_org(conn, sid, ctx2)
                if action == "advance":
                    _advance(conn, sid, ctx2["actor"], ctx2["role"])
                else:
                    _dispatch(conn, sid, ctx2["actor"], ctx2["role"])
                d = _detail(conn, sid)
            return self._json(d)
        if action == "pilot":
            ctx2 = self._require("write")
            if not ctx2:
                return
            ok, code = self._csrf_ok(ctx2, json_post=True)
            if not ok:
                return self._json({"error": "Permintaan tidak valid"}, code)
            data = self._json_body()
            with db() as conn:
                self._shipment_for_org(conn, sid, ctx2)
                _set_pilot(conn, sid, data)
                d = _detail(conn, sid)
            return self._json(d)
        if action == "evidence":
            ctx2 = self._require("advance")
            if not ctx2:
                return
            ok, code = self._csrf_ok(ctx2, json_post=True)
            if not ok:
                return self._json({"error": "Permintaan tidak valid"}, code)
            data = self._json_body()
            kind = str(data.get("kind") or "").strip().lower()[:40]
            if kind not in ("in_transit", "customs", "clearance"):
                raise ValueError(
                    "kind evidence harus in_transit, customs, atau clearance."
                )
            note = str(data.get("note") or "").strip()[:500]
            if not note:
                raise ValueError("Catatan evidence wajib diisi.")
            ref = str(data.get("evidence_ref") or "").strip()[:200]
            with db() as conn:
                self._shipment_for_org(conn, sid, ctx2)
                stage_map = {"in_transit": 3, "customs": 4, "clearance": 5}
                conn.execute(
                    "INSERT INTO shipment_evidence(shipment_id, stage, kind, note, evidence_ref, verified, created_by, created_at) VALUES (?,?,?,?,?,?,?,?)",
                    (
                        sid,
                        stage_map[kind],
                        kind,
                        note,
                        ref,
                        1,
                        ctx2["actor"],
                        now_iso(),
                    ),
                )
                _event(
                    conn, sid, ctx2["actor"], f"Evidence {kind} dicatat: {note[:80]}"
                )
                audit_append(
                    conn,
                    "shipment.evidence",
                    actor=ctx2["actor"],
                    role=ctx2["role"],
                    entity_type="shipment",
                    entity_id=sid,
                    after={"kind": kind},
                    org_id=ctx2["org_id"],
                )
                conn.commit()
                d = _detail(conn, sid)
            return self._json(d)
        if action == "waivers":
            ctx2 = self._require("review")
            if not ctx2:
                return
            if ctx2["role"] not in ("system_admin", "compliance_reviewer"):
                return self._json(
                    {"error": "Waiver hanya untuk system_admin/compliance_reviewer"},
                    403,
                )
            ok, code = self._csrf_ok(ctx2, json_post=True)
            if not ok:
                return self._json({"error": "Permintaan tidak valid"}, code)
            data = self._json_body()
            finding = str(data.get("finding_text") or data.get("code") or "").strip()[
                :500
            ]
            reason = str(data.get("reason") or "").strip()[:500]
            evidence = str(data.get("evidence") or "").strip()[:300]
            expires_at = str(data.get("expires_at") or "").strip()[:40]
            if not finding or not reason or not evidence or not expires_at:
                raise ValueError(
                    "Waiver butuh finding_text/code, reason, evidence, expires_at."
                )
            if expires_at <= now_iso():
                raise ValueError(
                    "expires_at waiver harus di masa depan (format UTC ISO)."
                )
            with db() as conn:
                s = self._shipment_for_org(conn, sid, ctx2)
                conn.execute(
                    "INSERT INTO waivers(shipment_id, stage, finding_text, role, reason, expires_at, evidence, created_by, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
                    (
                        sid,
                        s["stage"],
                        finding,
                        ctx2["role"],
                        reason,
                        expires_at,
                        evidence,
                        ctx2["actor"],
                        now_iso(),
                    ),
                )
                audit_append(
                    conn,
                    "waiver.create",
                    actor=ctx2["actor"],
                    role=ctx2["role"],
                    entity_type="shipment",
                    entity_id=sid,
                    after={"finding": finding, "expires_at": expires_at},
                    reason=reason,
                    evidence=evidence,
                    org_id=ctx2["org_id"],
                )
                conn.commit()
                d = _detail(conn, sid)
            return self._json(d)
        return self._json({"error": "Aksi tidak dikenal"}, 404)

    def _review_post(self, token):
        ctx = self._auth()
        if IS_PROD and (
            not ctx or ctx["role"] not in ("broker_reviewer", "system_admin")
        ):
            return self._json(
                {"error": "Review broker butuh login broker_reviewer."},
                401 if not ctx else 403,
            )
        if ctx:
            ok, code = self._csrf_ok(ctx, json_post=True)
            if not ok:
                return self._json({"error": "Permintaan tidak valid"}, code)
        data = self._json_body()
        with db() as conn:
            out = _save_review(
                conn,
                token,
                data,
                actor=(ctx or {}).get("actor"),
                role=(ctx or {}).get("role"),
                org_id=(ctx or {}).get("org_id"),
            )
        return self._json(out)

    def _buyer_upload(self, sid, doc_key, ctx):
        with db() as conn:
            s = self._shipment_for_org(conn, sid, ctx)
            return self._store_upload(conn, s["id"], doc_key, ctx["actor"], ctx["role"])

    def _upload(self, token, doc_key):
        raw_name = unquote(self.headers.get("X-Filename") or "dokumen.pdf")
        data = self._read_body(MAX_UPLOAD)
        with db() as conn:
            sid = _resolve_token(conn, token, "upload")
            if not sid:
                return self._json({"error": "Link upload tidak valid"}, 404)
            doc = conn.execute(
                "SELECT 1 FROM docs WHERE shipment_id=? AND doc_key=?", (sid, doc_key)
            ).fetchone()
            if not doc:
                return self._json(
                    {"error": "Dokumen tidak dikenal untuk shipment ini"}, 404
                )
            return self._store_upload(
                conn, sid, doc_key, "factory", "ops_operator", raw_name, data
            )

    def _store_upload(self, conn, sid, doc_key, actor, role, raw_name=None, data=None):
        if raw_name is None:
            raw_name = unquote(self.headers.get("X-Filename") or "dokumen.pdf")
        if data is None:
            data = self._read_body(MAX_UPLOAD)
        s = conn.execute("SELECT * FROM shipments WHERE id=?", (sid,)).fetchone()
        if not s:
            raise KeyError("Shipment tidak ditemukan")
        doc = conn.execute(
            "SELECT * FROM docs WHERE shipment_id=? AND doc_key=?", (sid, doc_key)
        ).fetchone()
        if not doc:
            raise KeyError("Dokumen tidak dikenal untuk shipment ini")
        if not re.fullmatch(r"[a-z0-9_]{1,60}", doc_key):
            raise ValueError("doc_key tidak valid")
        base = os.path.basename(raw_name.replace("\\", "/"))
        if len(base) > 120:
            base = base[-120:]
        safe = re.sub(r"[^A-Za-z0-9._-]+", "_", base)[:80] or "dokumen"
        info = validate_upload(data, base)
        if not SYNC_EXTRACT:
            queued = conn.execute(
                "SELECT COUNT(*) FROM ocr_jobs WHERE status='queued'"
            ).fetchone()[0]
            if queued >= MAX_OCR_QUEUE:
                raise UploadError(
                    "Queue OCR penuh (backpressure) - coba lagi nanti.", 503
                )
        stored_name = safe
        if info["ext"] and not safe.lower().endswith(info["ext"]):
            stored_name = (os.path.splitext(safe)[0] or "dokumen") + info["ext"]
        digest = _sha256(data)
        version_no = int(doc["version"] or 0) + 1
        folder = os.path.join(UPLOAD_DIR, str(sid))
        tmp_dir = os.path.join(UPLOAD_DIR, ".tmp")
        os.makedirs(folder, exist_ok=True)
        os.makedirs(tmp_dir, exist_ok=True)
        rel_path = f"{sid}/{doc_key}__v{version_no}__{stored_name}"
        final_path = os.path.join(UPLOAD_DIR, rel_path)
        tmp_path = os.path.join(tmp_dir, secrets.token_hex(12))
        blob = encrypt_bytes(data)
        try:
            with open(tmp_path, "wb") as fh:
                fh.write(blob)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp_path, final_path)
        except OSError:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise
        ts = now_iso()
        try:
            conn.execute(
                "INSERT INTO document_versions(shipment_id, doc_key, version_no, filename, size, sha256, storage_path, uploaded_by, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
                (
                    sid,
                    doc_key,
                    version_no,
                    stored_name,
                    len(data),
                    digest,
                    rel_path,
                    actor,
                    ts,
                ),
            )
            conn.execute(
                "UPDATE docs SET received=1, requirement_status='required', filename=?, size=?, uploaded_at=?, extract_status='', extract_json=NULL, extract_at=NULL, extract_meta='', version=?, sha256=?, storage_path=? WHERE shipment_id=? AND doc_key=?",
                (
                    stored_name,
                    len(data),
                    ts,
                    version_no,
                    digest,
                    rel_path,
                    sid,
                    doc_key,
                ),
            )
            conn.execute(
                "UPDATE shipments SET updated_at=?, version=version+1 WHERE id=?",
                (ts, sid),
            )
            _event(
                conn, sid, actor, f"Dokumen diunggah: {doc['label']} ({stored_name})"
            )
            audit_append(
                conn,
                "document.upload",
                actor=actor,
                role=role,
                entity_type="document",
                entity_id=f"{sid}:{doc_key}",
                before={"version": version_no - 1, "filename": doc["filename"]},
                after={
                    "version": version_no,
                    "filename": stored_name,
                    "sha256": digest,
                    "mime": info["mime"],
                },
                org_id=s["org_id"] or "default",
            )
            conn.commit()
        except Exception:
            conn.rollback()
            try:
                os.unlink(final_path)
            except OSError:
                pass
            raise
        if SYNC_EXTRACT:
            _extract_doc(conn, sid, doc_key)
        else:
            _enqueue_ocr_job(conn, sid, doc_key)
            conn.execute(
                "UPDATE docs SET extract_status='queued' WHERE shipment_id=? AND doc_key=?",
                (sid, doc_key),
            )
            conn.commit()
        d = _detail(conn, sid)
        self._sanitize_detail(d)
        return self._json(d)

    def do_PATCH(self):
        path, parts, query = self._route()
        if not self._rate_limit("write", RATE_LIMIT):
            return
        self._handle(
            lambda: (
                None
                if self._feature_patch(parts)
                else self._json({"error": "Endpoint tidak ditemukan"}, 404)
            )
        )

    def do_PUT(self):
        path, parts, query = self._route()
        if not self._rate_limit("write", RATE_LIMIT):
            return
        self._handle(
            lambda: (
                None
                if self._feature_put(parts)
                else self._json({"error": "Endpoint tidak ditemukan"}, 404)
            )
        )

    def do_DELETE(self):
        path, parts, query = self._route()
        if not self._rate_limit("write", RATE_LIMIT):
            return

        def run():
            if path.startswith("/api/") and self._feature_delete(parts):
                return
            if not (len(parts) == 3 and parts[1] == "shipments"):
                return self._json({"error": "Endpoint tidak ditemukan"}, 404)
            ctx = self._require("delete")
            if not ctx:
                return
            ok, code = self._csrf_ok(ctx, json_post=False)
            if not ok:
                return self._json({"error": "Permintaan tidak valid"}, code)
            try:
                sid = int(parts[2])
            except ValueError:
                return self._json({"error": "ID shipment tidak valid"}, 400)
            with db() as conn:
                s = self._shipment_for_org(conn, sid, ctx)
                audit_append(
                    conn,
                    "shipment.delete",
                    actor=ctx["actor"],
                    role=ctx["role"],
                    entity_type="shipment",
                    entity_id=sid,
                    before={
                        "ref": s["ref"],
                        "hs_code": s["hs_code"],
                        "stage": s["stage"],
                    },
                    org_id=s["org_id"] or "default",
                )
                conn.execute(
                    "DELETE FROM capability_tokens WHERE shipment_id=?", (sid,)
                )
                for table in (
                    "tracking_tokens",
                    "tracking_events",
                    "tracking_provider_errors",
                    "field_overrides",
                    "remediation_tasks",
                    "shipment_deadlines",
                    "notifications",
                    "comments",
                    "ocr_jobs",
                    "shipment_evidence",
                    "waivers",
                    "finding_reviews",
                    "events",
                    "document_versions",
                    "docs",
                ):
                    conn.execute(f"DELETE FROM {table} WHERE shipment_id=?", (sid,))  # nosec B608 - table dari whitelist internal
                conn.execute("DELETE FROM shipments WHERE id=?", (sid,))
                conn.commit()
            folder = os.path.join(UPLOAD_DIR, str(sid))
            if os.path.isdir(folder):
                shutil.rmtree(folder, ignore_errors=True)
            self.send_response(204)
            self._headers()
            self.end_headers()

        self._handle(run)

    # ---------- fitur P1/P2 (BB-018..BB-053) ----------
    def _require_csrf_ctx(self, perm, json_post=True):
        ctx = self._require(perm)
        if not ctx:
            return None
        ok, code = self._csrf_ok(ctx, json_post=json_post)
        if not ok:
            self._json({"error": "Permintaan tidak valid"}, code)
            return None
        return ctx

    def _feature_get(self, path, parts, query, ctx):
        if path == "/api/credentials":
            if ctx["role"] not in ("system_admin", "platform_admin"):
                return (
                    self._json(
                        {"error": "Hanya admin yang dapat melihat kredensial."}, 403
                    )
                    or True
                )
            with db() as conn:
                if ctx["role"] == "platform_admin":
                    rows = conn.execute(
                        "SELECT id, role, org_id, scopes, label, created_by, created_at, expires_at, revoked_at, last_used_at FROM role_credentials ORDER BY id DESC LIMIT 200"
                    ).fetchall()
                else:
                    rows = conn.execute(
                        "SELECT id, role, org_id, scopes, label, created_by, created_at, expires_at, revoked_at, last_used_at FROM role_credentials WHERE org_id=? ORDER BY id DESC LIMIT 200",
                        (ctx["org_id"],),
                    ).fetchall()
            return self._json({"credentials": [dict(r) for r in rows]}) or True
        if path == "/api/notification-preferences":
            with db() as conn:
                rows = [
                    dict(r)
                    for r in conn.execute(
                        "SELECT channel, enabled, updated_at FROM notification_preferences WHERE org_id=? AND actor=? ORDER BY channel",
                        (ctx["org_id"], ctx["actor"]),
                    )
                ]
            return (
                self._json(
                    {"preferences": rows, "channels": ["email", "whatsapp", "outbox"]}
                )
                or True
            )
        if path == "/api/org-profile":
            with db() as conn:
                row = conn.execute(
                    "SELECT * FROM org_profiles WHERE org_id=?", (ctx["org_id"],)
                ).fetchone()
            data = (
                dict(row)
                if row
                else {
                    "org_id": ctx["org_id"],
                    "importer_type": "",
                    "nib": "",
                    "business_activity": "",
                    "import_purpose": "",
                    "profile_verified_at": "",
                    "verification_source": "",
                    "updated_by": "",
                    "updated_at": "",
                }
            )
            return self._json(data) or True
        if path == "/api/permits/alerts":
            with db() as conn:
                alerts = _refresh_permit_alerts(conn, ctx["org_id"])
            return self._json({"alerts": alerts}) or True
        if path == "/api/ops/alerts":
            with db() as conn:
                out = _ops_alerts(conn)
            return self._json(out) or True
        if path == "/api/users":
            if ctx["role"] != "system_admin":
                return (
                    self._json(
                        {"error": "Hanya system_admin yang dapat melihat pengguna."},
                        403,
                    )
                    or True
                )
            with db() as conn:
                rows = [
                    dict(r)
                    for r in conn.execute(
                        "SELECT id, org_id, name, email, role, active, twofa_enabled, token_hint, last_login_at, created_at, updated_at FROM app_users WHERE org_id=? ORDER BY id DESC",
                        (ctx["org_id"],),
                    )
                ]
            return self._json({"users": rows, "roles": list(ROLES)}) or True
        if path == "/api/demo/status":
            outbox = os.environ.get("BOXBRIDGE_OUTBOX_FILE") or os.path.join(
                os.path.dirname(DB_PATH), "notifications.outbox.jsonl"
            )
            db_norm = os.path.abspath(DB_PATH).replace("\\", "/")
            tmp_norm = (
                os.path.abspath(tempfile.gettempdir()).replace("\\", "/").rstrip("/")
                + "/"
            )
            ephemeral = (
                db_norm.startswith("/tmp/")  # nosec B108 - cek path string, bukan temp file
                or db_norm.startswith("/var/tmp/")  # nosec B108
                or db_norm.lower().startswith(tmp_norm.lower())
            )
            with db() as conn:
                counts = {
                    "shipments": conn.execute(
                        "SELECT COUNT(*) FROM shipments WHERE org_id=?",
                        (ctx["org_id"],),
                    ).fetchone()[0],
                    "demo_shipments": conn.execute(
                        "SELECT COUNT(*) FROM shipments WHERE org_id=? AND data_origin='demo'",
                        (ctx["org_id"],),
                    ).fetchone()[0],
                    "tracking_events": conn.execute(
                        "SELECT COUNT(*) FROM tracking_events"
                    ).fetchone()[0],
                    "notifications": conn.execute(
                        "SELECT COUNT(*) FROM notifications WHERE org_id=?",
                        (ctx["org_id"],),
                    ).fetchone()[0],
                    "users": conn.execute(
                        "SELECT COUNT(*) FROM app_users WHERE org_id=?",
                        (ctx["org_id"],),
                    ).fetchone()[0],
                    "rules": conn.execute("SELECT COUNT(*) FROM hs_rules").fetchone()[
                        0
                    ],
                }
            return (
                self._json(
                    {
                        "demo_enabled": DEMO_ENABLED,
                        "env": APP_ENV,
                        "auto_login": ctx.get("via") in ("dev", "demo"),
                        "storage": "ephemeral" if ephemeral else "persistent",
                        "counts": counts,
                        "channels": {
                            "smtp_configured": bool(
                                os.environ.get("BOXBRIDGE_SMTP_HOST")
                            ),
                            "whatsapp_configured": bool(
                                os.environ.get("BOXBRIDGE_WHATSAPP_TOKEN")
                                and os.environ.get("BOXBRIDGE_WHATSAPP_PHONE_ID")
                            ),
                            "tracking_webhook_configured": bool(
                                os.environ.get("BOXBRIDGE_TRACKING_WEBHOOK_SECRET")
                            ),
                            "outbox_file": os.path.basename(outbox),
                            "outbox_exists": os.path.isfile(outbox),
                        },
                    }
                )
                or True
            )
        if path == "/api/demo/outbox":
            if not DEMO_ENABLED:
                return self._json({"error": "Endpoint demo tidak aktif."}, 404) or True
            if ctx["role"] not in DEMO_ROLES:
                return (
                    self._json(
                        {"error": "Hanya role demo yang dapat membaca outbox demo."},
                        403,
                    )
                    or True
                )
            outbox = os.environ.get("BOXBRIDGE_OUTBOX_FILE") or os.path.join(
                os.path.dirname(DB_PATH), "notifications.outbox.jsonl"
            )
            try:
                limit = int(query.get("limit") or "50")
            except ValueError:
                limit = 50
            limit = max(1, min(limit, 200))
            entries = []
            if os.path.isfile(outbox):
                with open(outbox, "r", encoding="utf-8", errors="replace") as fh:
                    lines = collections.deque(fh, maxlen=limit)
                with db() as conn:
                    demo_refs = {
                        r["ref"]
                        for r in conn.execute(
                            "SELECT ref FROM shipments WHERE org_id=? AND data_origin='demo'",
                            (ctx["org_id"],),
                        )
                    }
                for line in lines:
                    try:
                        entry = json.loads(line)
                        ref = entry.get("shipment_ref") or ""
                        if demo_refs and ref and ref not in demo_refs:
                            continue
                        entries.append(
                            {
                                "id": entry.get("id"),
                                "shipment_ref": ref,
                                "kind": entry.get("kind"),
                                "status": "sent",
                                "created_at": entry.get("created_at"),
                            }
                        )
                    except ValueError:
                        continue
            return (
                self._json(
                    {
                        "file": os.path.basename(outbox),
                        "count": len(entries),
                        "entries": entries,
                    }
                )
                or True
            )
        if len(parts) == 4 and parts[1] == "shipments" and parts[3] == "evidence-pack":
            sid = int(parts[2])
            with db() as conn:
                s = self._shipment_for_org(conn, sid, ctx)
                d = _detail(conn, sid)
                audit_ok, first_bad = audit_verify(conn)
                docs_rows = [
                    dict(r)
                    for r in conn.execute(
                        "SELECT doc_key, filename, size, sha256, version, extract_status, extract_json FROM docs WHERE shipment_id=? ORDER BY rowid",
                        (sid,),
                    )
                ]
                pack = {
                    "generated_at": now_iso(),
                    "generated_by": ctx["actor"],
                    "generated_role": ctx["role"],
                    "org_id": ctx["org_id"],
                    "shipment": {
                        k: d.get(k)
                        for k in (
                            "id",
                            "ref",
                            "buyer",
                            "supplier",
                            "product",
                            "hs_code",
                            "qty",
                            "unit_value",
                            "currency",
                            "total_value",
                            "origin",
                            "destination",
                            "incoterm",
                            "stage",
                            "stage_name",
                            "readiness",
                            "data_origin",
                            "version",
                            "created_at",
                            "updated_at",
                        )
                    },
                    "rule": d.get("rule"),
                    "docs": [
                        {
                            "doc_key": x["doc_key"],
                            "filename": x["filename"],
                            "size": x["size"],
                            "sha256": x["sha256"],
                            "version": x["version"],
                            "extract_status": x["extract_status"],
                            "provenance": (
                                json.loads(x["extract_json"] or "{}") or {}
                            ).get("_provenance", {}),
                        }
                        for x in docs_rows
                    ],
                    "requirements": d.get("requirements"),
                    "audit": d.get("audit"),
                    "compliance": d.get("compliance"),
                    "review_history": d.get("review_history"),
                    "waivers": d.get("waivers"),
                    "evidence": d.get("evidence"),
                    "overrides": d.get("overrides"),
                    "tracking_events": d.get("tracking_events"),
                    "audit_chain": {"ok": audit_ok, "first_bad_id": first_bad},
                    "disclaimer": (
                        "Compliance Evidence Pack ini adalah alat bantu review internal, BUKAN nasihat hukum, "
                        "keputusan kepabeanan resmi, atau jaminan kepatuhan. Verifikasi ke broker/PPJK berlisensi."
                    ),
                }

            def _pdf_text_lines():
                sh = pack["shipment"]
                lines = [
                    "BOXBRIDGE COMPLIANCE EVIDENCE PACK",
                    f"Generated: {pack['generated_at']} by {pack['generated_by']} ({pack['generated_role']})",
                    "",
                    "1. SHIPMENT",
                    f"Ref: {sh.get('ref')} | HS: {sh.get('hs_code')} | Stage: {sh.get('stage')} {sh.get('stage_name')}",
                    f"Buyer: {sh.get('buyer')} | Supplier: {sh.get('supplier')}",
                    f"Product: {sh.get('product')} | Qty: {sh.get('qty')} | Value: {sh.get('total_value')} {sh.get('currency')}",
                    f"Origin: {sh.get('origin')} -> Destination: {sh.get('destination')} | Incoterm: {sh.get('incoterm')}",
                    f"Data origin: {sh.get('data_origin')} | Readiness: {sh.get('readiness')}%",
                    "",
                    "2. DOCUMENTS / OCR CONFIDENCE",
                ]
                for x in pack["docs"]:
                    confs = [
                        str(v.get("confidence"))
                        for v in (x.get("provenance") or {}).values()
                        if isinstance(v, dict) and v.get("confidence") is not None
                    ]
                    lines.append(
                        f"- {x['doc_key']}: status={x['extract_status']} file={x['filename']} sha256={x['sha256']} conf={','.join(confs[:6]) or '-'}"
                    )
                lines += ["", "3. FINDINGS"]
                for f in (pack.get("audit") or {}).get("findings", []):
                    lines.append(f"- [{f.get('level')}] {f.get('text')}")
                lines += ["", "4. RULE / REGULATION SOURCE"]
                rule = pack.get("rule") or {}
                lines.append(
                    f"HS {rule.get('hs_code')} status={rule.get('verification_status')} version={rule.get('version')} source={rule.get('source')} verified_by={rule.get('verified_by')} effective={rule.get('effective_from')}..{rule.get('effective_to')}"
                )
                lines += ["", "5. REVIEW / HUMAN DECISIONS"]
                for r in pack.get("review_history") or []:
                    lines.append(
                        f"- {r.get('reviewer')} {r.get('decision')} {r.get('finding_text')} @ {r.get('ts')}"
                    )
                lines += ["", "6. EVIDENCE / TRACKING"]
                for e in pack.get("evidence") or []:
                    lines.append(
                        f"- evidence {e.get('kind')}: {e.get('note')} ref={e.get('evidence_ref')} verified={e.get('verified')}"
                    )
                for e in pack.get("tracking_events") or []:
                    lines.append(
                        f"- tracking {e.get('provider')} {e.get('event_type')} {e.get('occurred_at')} verified={e.get('verified')}"
                    )
                lines += ["", "7. AUDIT CHAIN"]
                ac = pack.get("audit_chain") or {}
                lines.append(
                    f"audit_chain_ok={ac.get('ok')} first_bad_id={ac.get('first_bad_id')}"
                )
                lines += ["", "8. DISCLAIMER", pack["disclaimer"]]
                return lines

            try:
                import pymupdf

                pdf = pymupdf.open()
                txt_lines = _pdf_text_lines()
                per_page = 62
                for i in range(0, len(txt_lines), per_page):
                    page = pdf.new_page(width=595, height=842)
                    chunk = "\n".join(txt_lines[i : i + per_page])
                    chunk = chunk.encode("latin-1", "replace").decode("latin-1")
                    page.insert_textbox(
                        pymupdf.Rect(36, 36, 559, 806), chunk, fontsize=8.5
                    )
                pdf_bytes = pdf.tobytes()
                pdf.close()
            except Exception:
                pdf_bytes = ("%PDF-1.1\n" + "\n".join(_pdf_text_lines())).encode(
                    "latin-1", "replace"
                )
            docs_buf = io.BytesIO()
            with zipfile.ZipFile(docs_buf, "w", zipfile.ZIP_DEFLATED) as dz:
                dz.writestr(
                    "documents_manifest.json",
                    json.dumps(pack["docs"], ensure_ascii=False, indent=2),
                )
                dz.writestr(
                    "README.txt",
                    "Metadata dokumen & SHA-256. File mentah tidak disertakan; ambil dari penyimpanan terenkripsi dengan otorisasi.\n",
                )
            audit_history = {
                "audit_chain": pack["audit_chain"],
                "review_history": pack.get("review_history"),
                "events": (d.get("events") if isinstance(d, dict) else []),
                "waivers": pack.get("waivers"),
            }
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
                zf.writestr("Boxbridge_Evidence_Pack/Evidence_Summary.pdf", pdf_bytes)
                zf.writestr(
                    "Boxbridge_Evidence_Pack/Evidence_Documents.zip",
                    docs_buf.getvalue(),
                )
                zf.writestr(
                    "Boxbridge_Evidence_Pack/manifest.json",
                    json.dumps(pack, ensure_ascii=False, indent=2),
                )
                zf.writestr(
                    "Boxbridge_Evidence_Pack/audit_history.json",
                    json.dumps(audit_history, ensure_ascii=False, indent=2),
                )
                zf.writestr(
                    "Boxbridge_Evidence_Pack/README.txt",
                    f"Evidence pack {s['ref']} (generated {pack['generated_at']}). PDF untuk dibaca manusia; ZIP dokumen untuk audit teknis (hash/SHA-256).\n",
                )
            self._bytes(
                buf.getvalue(),
                "application/zip",
                200,
                {
                    "Content-Disposition": f'attachment; filename="Boxbridge_Evidence_Pack-{sid}.zip"'
                },
            )
            return True
        if path == "/api/permits":
            with db() as conn:
                rows = []
                today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
                for r in conn.execute(
                    "SELECT * FROM import_permits WHERE org_id=? ORDER BY id DESC LIMIT 200",
                    (ctx["org_id"],),
                ).fetchall():
                    x = dict(r)
                    x["status"] = (
                        "expired" if (x["valid_until"] or "") < today else "valid"
                    )
                    rows.append(x)
            self._json({"permits": rows, "as_of": today})
            return True
        if (
            len(parts) == 6
            and parts[1] == "shipments"
            and parts[3] == "docs"
            and parts[5] == "preview"
        ):
            sid = int(parts[2])
            doc_key = parts[4]
            try:
                page_no = int(query.get("page") or "1")
            except ValueError:
                raise ValueError("page tidak valid")
            if page_no < 1 or page_no > MAX_PDF_PAGES:
                raise ValueError("page di luar rentang")
            with db() as conn:
                self._shipment_for_org(conn, sid, ctx)
                d = conn.execute(
                    "SELECT filename, received, storage_path FROM docs WHERE shipment_id=? AND doc_key=?",
                    (sid, doc_key),
                ).fetchone()
            if not d:
                raise KeyError("Dokumen tidak ditemukan")
            if not d["received"] or not d["storage_path"]:
                return self._json({"error": "Dokumen belum diunggah"}, 404) or True
            full = os.path.join(UPLOAD_DIR, d["storage_path"])
            if not os.path.isfile(full):
                return (
                    self._json({"error": "File dokumen tidak ditemukan"}, 404) or True
                )
            with open(full, "rb") as fh:
                raw = decrypt_bytes(fh.read())
            ext = os.path.splitext(d["filename"] or "")[1].lower()
            if ext == ".pdf":
                try:
                    import pymupdf

                    with pymupdf.open(stream=raw, filetype="pdf") as pdf:
                        if page_no > len(pdf):
                            raise ValueError("Halaman preview tidak ada")
                        pix = pdf[page_no - 1].get_pixmap(dpi=OCR_DPI)
                        body_bytes = pix.tobytes("png")
                except ValueError:
                    raise
                except Exception:
                    raise ValueError("PDF tidak bisa dirender untuk preview")
                self._bytes(
                    body_bytes,
                    "image/png",
                    extra={
                        "X-Preview-Page": str(page_no),
                        "X-Preview-Mode": "pdf-page",
                    },
                )
                return True
            image_mimes = {
                ".png": "image/png",
                ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg",
                ".gif": "image/gif",
                ".webp": "image/webp",
                ".bmp": "image/bmp",
                ".tif": "image/tiff",
                ".tiff": "image/tiff",
            }
            if ext in image_mimes:
                if page_no != 1:
                    raise ValueError("Preview gambar hanya halaman 1")
                self._bytes(
                    raw,
                    image_mimes[ext],
                    extra={"X-Preview-Page": "1", "X-Preview-Mode": "image"},
                )
                return True
            self._json(
                {"error": "Preview bbox hanya untuk dokumen PDF/gambar (bukan teks)."},
                415,
            )
            return True
        if path == "/api/jobs":
            with db() as conn:
                sql = (
                    "SELECT j.* FROM ocr_jobs j JOIN shipments s ON s.id=j.shipment_id "
                    "WHERE s.org_id=?"
                )
                args = [ctx["org_id"]]
                if ctx["role"] == "broker_reviewer":
                    sql += " AND s.assigned_reviewer=?"
                    args.append(ctx.get("actor") or "")
                sql += " ORDER BY j.id DESC LIMIT 100"
                rows = [dict(r) for r in conn.execute(sql, args).fetchall()]
            self._json({"jobs": rows})
            return True
        if len(parts) == 3 and parts[1] == "jobs":
            with db() as conn:
                r = conn.execute(
                    "SELECT j.* FROM ocr_jobs j JOIN shipments s ON s.id=j.shipment_id "
                    "WHERE j.id=? AND s.org_id=?",
                    (int(parts[2]), ctx["org_id"]),
                ).fetchone()
                if r and ctx["role"] == "broker_reviewer":
                    srow = conn.execute(
                        "SELECT assigned_reviewer FROM shipments WHERE id=?",
                        (r["shipment_id"],),
                    ).fetchone()
                    if not srow or (srow["assigned_reviewer"] or "") != (
                        ctx.get("actor") or ""
                    ):
                        r = None
            if not r:
                self._json({"error": "Job tidak ditemukan"}, 404)
            else:
                self._json(dict(r))
            return True
        if path == "/api/rules/coverage":
            with db() as conn:
                known = {
                    r["hs_code"]: r["verification_status"]
                    for r in conn.execute(
                        "SELECT hs_code, verification_status FROM hs_rules"
                    )
                }
                ship_hs = [
                    r["hs_code"]
                    for r in conn.execute(
                        "SELECT DISTINCT hs_code FROM shipments WHERE org_id=?",
                        (ctx["org_id"],),
                    )
                ]
            gaps = [
                {"hs_code": h, "status": known.get(h, "missing_rule")}
                for h in ship_hs
                if known.get(h) != "broker-verified"
            ]
            self._json(
                {
                    "gaps": gaps,
                    "covered": len(
                        [h for h in ship_hs if known.get(h) == "broker-verified"]
                    ),
                    "total_shipment_hs": len(set(ship_hs)),
                }
            )
            return True
        if len(parts) == 4 and parts[1] == "rules" and parts[3] == "as-of":
            date_str = (query.get("date") or "")[:10]
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date_str):
                self._json({"error": "date wajib format YYYY-MM-DD"}, 400)
                return True
            with db() as conn:
                rule = _rule_as_of(conn, unquote(parts[2]), date_str)
            if not rule:
                self._json({"error": "Rule tidak ditemukan"}, 404)
            else:
                self._json({"as_of": date_str, "rule": rule})
            return True
        if path == "/api/regulatory-updates":
            with db() as conn:
                rows = []
                if ctx["role"] == "platform_admin":
                    cur = conn.execute(
                        "SELECT * FROM regulatory_updates ORDER BY id DESC LIMIT 100"
                    )
                else:
                    cur = conn.execute(
                        "SELECT * FROM regulatory_updates WHERE org_id=? ORDER BY id DESC LIMIT 100",
                        (ctx["org_id"],),
                    )
                for r in cur.fetchall():
                    d = dict(r)
                    d["proposed"] = json.loads(d.pop("proposed_json") or "{}")
                    d["diff"] = (
                        json.loads(d.pop("diff_json") or "{}")
                        if d.get("diff_json")
                        else {}
                    )
                    d["affected_shipments"] = conn.execute(
                        "SELECT COUNT(*) FROM shipments WHERE org_id=? AND hs_code=?",
                        (ctx["org_id"], d["hs_code"]),
                    ).fetchone()[0]
                    rows.append(d)
            self._json({"updates": rows})
            return True
        if path == "/api/exchange-rates":
            with db() as conn:
                rows = [
                    dict(r)
                    for r in conn.execute(
                        "SELECT * FROM exchange_rates ORDER BY effective_at DESC, id DESC LIMIT 100"
                    )
                ]
            self._json({"exchange_rates": rows})
            return True
        if path == "/api/aliases":
            with db() as conn:
                rows = [
                    dict(r)
                    for r in conn.execute(
                        "SELECT * FROM entity_aliases ORDER BY id DESC LIMIT 200"
                    )
                ]
            self._json({"aliases": rows})
            return True
        if path == "/api/profile":
            with db() as conn:
                row = conn.execute(
                    "SELECT * FROM user_profiles WHERE org_id=? AND actor=?",
                    (ctx["org_id"], ctx["actor"]),
                ).fetchone()
            profile = (
                dict(row)
                if row
                else {
                    "org_id": ctx["org_id"],
                    "actor": ctx["actor"],
                    "display_name": ctx["actor"],
                    "email": "",
                    "company": ctx["org_id"],
                    "job_title": "",
                    "timezone": "Asia/Jakarta",
                    "language": "id",
                    "updated_at": "",
                }
            )
            self._json(
                {
                    "profile": profile,
                    "actor": ctx["actor"],
                    "role": ctx["role"],
                    "org_id": ctx["org_id"],
                    "via": ctx.get("via", ""),
                    "permissions": sorted(ROLE_PERMS.get(ctx["role"], set())),
                }
            )
            return True
        if path == "/api/roles":
            self._json(
                {
                    "roles": [
                        {"role": r, "permissions": sorted(ROLE_PERMS[r])} for r in ROLES
                    ],
                    "current_role": ctx["role"],
                    "permissions": sorted(ROLE_PERMS.get(ctx["role"], set())),
                }
            )
            return True
        if path == "/api/search":
            q = str(query.get("q") or "").strip()[:100]
            if not q:
                self._json({"query": "", "shipments": [], "partners": [], "rules": []})
                return True
            like = (
                "%"
                + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
                + "%"
            )
            origin = (query.get("data_origin") or self._origin_default()).strip()
            with db() as conn:
                if ctx["role"] == "broker_reviewer":
                    ship_rows = conn.execute(
                        "SELECT id, ref, buyer, supplier, product, hs_code, stage, data_origin, created_at "
                        "FROM shipments WHERE org_id=? AND data_origin=? AND assigned_reviewer=? "
                        "AND (ref LIKE ? ESCAPE '\\' OR buyer LIKE ? ESCAPE '\\' OR supplier LIKE ? ESCAPE '\\' "
                        "OR product LIKE ? ESCAPE '\\' OR hs_code LIKE ? ESCAPE '\\') ORDER BY id DESC LIMIT 20",
                        (
                            ctx["org_id"],
                            origin,
                            ctx["actor"],
                            like,
                            like,
                            like,
                            like,
                            like,
                        ),
                    ).fetchall()
                else:
                    ship_rows = conn.execute(
                        "SELECT id, ref, buyer, supplier, product, hs_code, stage, data_origin, created_at "
                        "FROM shipments WHERE org_id=? AND data_origin=? "
                        "AND (ref LIKE ? ESCAPE '\\' OR buyer LIKE ? ESCAPE '\\' OR supplier LIKE ? ESCAPE '\\' "
                        "OR product LIKE ? ESCAPE '\\' OR hs_code LIKE ? ESCAPE '\\') ORDER BY id DESC LIMIT 20",
                        (ctx["org_id"], origin, like, like, like, like, like),
                    ).fetchall()
                partner_rows = conn.execute(
                    "SELECT id, kind, name, verified_status, verified_source, verified_at FROM partners "
                    "WHERE org_id=? AND (name LIKE ? ESCAPE '\\' OR canonical_name LIKE ? ESCAPE '\\') ORDER BY id DESC LIMIT 20",
                    (ctx["org_id"], like, like),
                ).fetchall()
                rule_rows = conn.execute(
                    "SELECT hs_code, description, category, permits FROM hs_rules "
                    "WHERE hs_code LIKE ? ESCAPE '\\' OR description LIKE ? ESCAPE '\\' OR category LIKE ? ESCAPE '\\' ORDER BY hs_code LIMIT 20",
                    (like, like, like),
                ).fetchall()
            rules_out = []
            for r in rule_rows:
                d = dict(r)
                try:
                    d["permits"] = json.loads(d.get("permits") or "[]")
                except Exception:  # nosec B110
                    pass
                rules_out.append(d)
            self._json(
                {
                    "query": q,
                    "data_origin": origin,
                    "shipments": [dict(r) for r in ship_rows],
                    "partners": [dict(r) for r in partner_rows],
                    "rules": rules_out,
                }
            )
            return True
        if path == "/api/partners":
            with db() as conn:
                rows = [
                    dict(r)
                    for r in conn.execute(
                        "SELECT * FROM partners WHERE org_id=? ORDER BY id DESC",
                        (ctx["org_id"],),
                    )
                ]
            for r in rows:
                r["attrs"] = json.loads(r.pop("attrs_json") or "{}")
            self._json({"partners": rows})
            return True
        if path == "/api/partners/duplicates":
            with db() as conn:
                rows = conn.execute(
                    "SELECT * FROM partners WHERE org_id=? ORDER BY id",
                    (ctx["org_id"],),
                ).fetchall()
            groups = []
            seen = set()
            for i, a in enumerate(rows):
                for b in rows[i + 1 :]:
                    ta, tb = _tokens(a["name"]), _tokens(b["name"])
                    if not ta or not tb:
                        continue
                    inter = len(ta & tb)
                    score = max(inter / len(ta | tb), inter / min(len(ta), len(tb)))
                    if score >= 0.6:
                        key = (a["id"], b["id"])
                        if key not in seen:
                            seen.add(key)
                            groups.append(
                                {
                                    "a": dict(a),
                                    "b": dict(b),
                                    "score": round(score, 3),
                                    "auto_merged": False,
                                }
                            )
            self._json({"duplicates": groups})
            return True
        if len(parts) == 4 and parts[1] == "shipments" and parts[3] == "comments":
            sid = int(parts[2])
            with db() as conn:
                self._shipment_for_org(conn, sid, ctx)
                rows = [
                    dict(r)
                    for r in conn.execute(
                        "SELECT * FROM comments WHERE shipment_id=? ORDER BY id", (sid,)
                    )
                ]
            self._json({"comments": rows})
            return True
        if len(parts) == 4 and parts[1] == "shipments" and parts[3] == "jobs":
            sid = int(parts[2])
            with db() as conn:
                self._shipment_for_org(conn, sid, ctx)
                rows = [
                    dict(r)
                    for r in conn.execute(
                        "SELECT * FROM ocr_jobs WHERE shipment_id=? ORDER BY id DESC",
                        (sid,),
                    )
                ]
            self._json({"jobs": rows})
            return True
        if len(parts) == 4 and parts[1] == "shipments" and parts[3] == "remediation":
            sid = int(parts[2])
            with db() as conn:
                self._shipment_for_org(conn, sid, ctx)
                rows = _remediation_view(conn, sid)
                conn.commit()
            self._json({"tasks": rows})
            return True
        if path == "/api/remediation/overdue":
            with db() as conn:
                rows = []
                for r in conn.execute(
                    "SELECT * FROM remediation_tasks WHERE org_id=? ORDER BY id",
                    (ctx["org_id"],),
                ).fetchall():
                    t = dict(r)
                    breached = bool(
                        t["due_at"]
                        and t["due_at"] < now_iso()
                        and (
                            t["status"] != "resolved"
                            or (t["resolved_at"] and t["resolved_at"] > t["due_at"])
                        )
                    )
                    if breached:
                        t["sla_breached"] = True
                        rows.append(t)
            self._json({"overdue": rows})
            return True
        if len(parts) == 4 and parts[1] == "shipments" and parts[3] == "deadlines":
            sid = int(parts[2])
            with db() as conn:
                self._shipment_for_org(conn, sid, ctx)
                rows = _ensure_shipment_deadlines(conn, sid)
                conn.commit()
            self._json({"deadlines": rows})
            return True
        if path == "/api/notifications":
            with db() as conn:
                rows = [
                    dict(r)
                    for r in conn.execute(
                        "SELECT * FROM notifications WHERE org_id=? ORDER BY id DESC LIMIT 100",
                        (ctx["org_id"],),
                    )
                ]
            self._json({"notifications": rows})
            return True
        if path == "/api/analytics":
            origin = (query.get("data_origin") or self._origin_default()).strip()
            with db() as conn:
                stats = self._stats(conn, ctx)
                evidence_count = conn.execute(
                    "SELECT COUNT(*) FROM shipment_evidence e JOIN shipments s ON s.id=e.shipment_id WHERE s.org_id=? AND s.data_origin=? AND e.verified=1",
                    (ctx["org_id"], origin),
                ).fetchone()[0]
                demo_count = conn.execute(
                    "SELECT COUNT(*) FROM shipments WHERE org_id=? AND data_origin='demo'",
                    (ctx["org_id"],),
                ).fetchone()[0]
                field_metrics = _field_metrics(conn, ctx["org_id"], origin)
            self._json(
                {
                    "generated_at": now_iso(),
                    "data_origin": origin,
                    "metrics": dict(
                        stats,
                        verified_evidence=evidence_count,
                        demo_records_excluded=demo_count,
                    ),
                    "field_metrics": field_metrics,
                    "definitions": {
                        "total": "semua shipment pada data_origin terfilter",
                        "released": "shipment stage >= Released (5)",
                        "pilot_shipments": "shipment dengan baseline_minutes & boxbridge_minutes",
                        "minutes_saved": "jumlah baseline_minutes - boxbridge_minutes",
                        "field_accuracy_proxy": "1 - override_rate per field; proxy koreksi manual, BUKAN ground truth",
                        "definition_version": "metrics-v2",
                    },
                }
            )
            return True
        if path == "/api/metrics":
            with db() as conn:
                blocked = conn.execute(
                    "SELECT COUNT(*) FROM rate_limit_events WHERE blocked=1"
                ).fetchone()[0]
            self._json(
                {
                    "uptime_process_metrics": dict(self.server.metrics),
                    "rate_limit_blocked_events": blocked,
                }
            )
            return True
        if len(parts) == 4 and parts[1] == "shipments" and parts[3] == "export":
            sid = int(parts[2])
            with db() as conn:
                self._shipment_for_org(conn, sid, ctx)
                d = _detail(conn, sid)
            self._sanitize_detail(d)
            d["review_history"] = self._reviews_history_safe(sid)
            self._json({"exported_at": now_iso(), "shipment": d})
            return True
        return False

    def _feature_post(self, path, parts, query):
        if parts == ["api", "credentials"]:
            ctx = self._require_csrf_ctx("admin")
            if not ctx:
                return True
            if ctx["role"] not in ("system_admin", "platform_admin"):
                self._json({"error": "Hanya admin yang dapat membuat kredensial."}, 403)
                return True
            data = self._json_body()
            role = str(data.get("role") or "").strip()
            if role not in ALL_ROLES or role in DEMO_ROLES:
                raise ValueError("Role tidak dikenal.")
            if (
                role in ("system_admin", "platform_admin")
                and ctx["role"] != "platform_admin"
            ):
                self._json(
                    {
                        "error": "Hanya platform_admin yang dapat membuat kredensial role tersebut."
                    },
                    403,
                )
                return True
            if ctx["role"] != "platform_admin" and role not in TENANT_ASSIGNABLE_ROLES:
                self._json(
                    {"error": "Role tidak dapat diberikan oleh tenant admin."}, 403
                )
                return True
            org_id = (
                str(data.get("org_id") or ctx["org_id"]).strip()[:64]
                if ctx["role"] == "platform_admin"
                else ctx["org_id"]
            )
            raw_scopes = data.get("scopes")
            if raw_scopes is None or raw_scopes == "":
                scopes = set(ROLE_PERMS.get(role, set()))
            elif isinstance(raw_scopes, list):
                scopes = set(str(x) for x in raw_scopes)
            elif isinstance(raw_scopes, str):
                scopes = set(x.strip() for x in raw_scopes.split(",") if x.strip())
            else:
                raise ValueError("scopes harus list atau string dipisah koma.")
            if not scopes or not scopes <= set(ROLE_PERMS.get(role, set())):
                raise ValueError("scopes tidak valid untuk role ini.")
            try:
                days = int(data.get("expires_days") or 90)
            except (TypeError, ValueError):
                raise ValueError("expires_days tidak valid.")
            days = max(1, min(days, 365))
            expires = (datetime.now(timezone.utc) + timedelta(days=days)).strftime(
                "%Y-%m-%dT%H:%M:%SZ"
            )
            token = "bxc_" + secrets.token_urlsafe(24)
            label = str(data.get("label") or role)[:120]
            with db() as conn:
                cur = conn.execute(
                    "INSERT INTO role_credentials(token_hash, role, org_id, scopes, label, created_by, created_at, expires_at) VALUES (?,?,?,?,?,?,?,?)",
                    (
                        _sha256(token),
                        role,
                        org_id,
                        ",".join(sorted(scopes)),
                        label,
                        ctx["actor"],
                        now_iso(),
                        expires,
                    ),
                )
                audit_append(
                    conn,
                    "credential.create",
                    actor=ctx["actor"],
                    role=ctx["role"],
                    entity_type="credential",
                    entity_id=cur.lastrowid,
                    after={
                        "role": role,
                        "org_id": org_id,
                        "scopes": sorted(scopes),
                        "expires_at": expires,
                    },
                    org_id=ctx["org_id"],
                )
                conn.commit()
                cid = cur.lastrowid
            self._json(
                {
                    "id": cid,
                    "token": token,
                    "token_once": True,  # nosec B105 - flag boolean
                    "role": role,
                    "org_id": org_id,
                    "scopes": sorted(scopes),
                    "expires_at": expires,
                    "label": label,
                },
                201,
            )
            return True
        if len(parts) == 4 and parts[1] == "credentials" and parts[3] == "revoke":
            ctx = self._require_csrf_ctx("admin")
            if not ctx:
                return True
            if ctx["role"] not in ("system_admin", "platform_admin"):
                self._json(
                    {"error": "Hanya admin yang dapat mencabut kredensial."}, 403
                )
                return True
            cid = int(parts[2])
            with db() as conn:
                row = conn.execute(
                    "SELECT * FROM role_credentials WHERE id=?", (cid,)
                ).fetchone()
                if not row or (
                    ctx["role"] != "platform_admin"
                    and (row["org_id"] or "default") != ctx["org_id"]
                ):
                    raise KeyError("Kredensial tidak ditemukan")
                ts = now_iso()
                conn.execute(
                    "UPDATE role_credentials SET revoked_at=? WHERE id=? AND revoked_at=''",
                    (ts, cid),
                )
                audit_append(
                    conn,
                    "credential.revoke",
                    actor=ctx["actor"],
                    role=ctx["role"],
                    entity_type="credential",
                    entity_id=cid,
                    after={"revoked_at": ts},
                    org_id=ctx["org_id"],
                )
                conn.commit()
            self._json({"id": cid, "revoked": True, "revoked_at": ts})
            return True
        if parts == ["api", "permits", "alerts", "refresh"]:
            ctx = self._require_csrf_ctx("write")
            if not ctx:
                return True
            with db() as conn:
                alerts = _refresh_permit_alerts(conn, ctx["org_id"])
            self._json({"alerts": alerts})
            return True
        if (
            len(parts) == 5
            and parts[1] == "users"
            and parts[3] == "recovery-codes"
            and parts[4] == "reset"
        ):
            ctx = self._require_csrf_ctx("admin")
            if not ctx:
                return True
            if ctx["role"] not in ("system_admin", "platform_admin"):
                self._json(
                    {"error": "Hanya admin yang dapat mereset recovery code."}, 403
                )
                return True
            uid = int(parts[2])
            codes = []
            hashes = set()
            while len(codes) < 8:
                c = secrets.token_hex(5).upper()
                if c in hashes:
                    continue
                hashes.add(c)
                codes.append(c)
            with db() as conn:
                u = conn.execute(
                    "SELECT * FROM app_users WHERE id=? AND org_id=?",
                    (uid, ctx["org_id"]),
                ).fetchone()
                if not u:
                    raise KeyError("Pengguna tidak ditemukan")
                conn.execute("DELETE FROM user_recovery_codes WHERE user_id=?", (uid,))
                for c in codes:
                    conn.execute(
                        "INSERT INTO user_recovery_codes(user_id, code_hash, created_at) VALUES (?,?,?)",
                        (uid, _sha256(c), now_iso()),
                    )
                conn.execute(
                    "UPDATE app_users SET session_version=session_version+1, updated_at=? WHERE id=?",
                    (now_iso(), uid),
                )
                audit_append(
                    conn,
                    "user.recovery_reset",
                    actor=ctx["actor"],
                    role=ctx["role"],
                    entity_type="user",
                    entity_id=uid,
                    org_id=ctx["org_id"],
                )
                conn.commit()
            self._json(
                {"id": uid, "recovery_codes": codes, "recovery_codes_once": True}
            )
            return True
        if len(parts) == 4 and parts[1] == "shipments" and parts[3] == "tracking-token":
            ctx = self._require_csrf_ctx("write")
            if not ctx:
                return True
            sid = int(parts[2])
            data = self._json_body()
            try:
                days = int(data.get("expires_days") or 30)
            except (TypeError, ValueError):
                raise ValueError("expires_days tidak valid")
            days = max(1, min(days, 90))
            raw = "trk_" + secrets.token_urlsafe(32)
            expires = (datetime.now(timezone.utc) + timedelta(days=days)).strftime(
                "%Y-%m-%dT%H:%M:%SZ"
            )
            with db() as conn:
                srow = self._shipment_for_org(conn, sid, ctx)
                conn.execute(
                    "INSERT INTO tracking_tokens(token_hash, shipment_id, org_id, created_at, expires_at) VALUES (?,?,?,?,?)",
                    (
                        _sha256(raw),
                        sid,
                        srow["org_id"] or "default",
                        now_iso(),
                        expires,
                    ),
                )
                audit_append(
                    conn,
                    "tracking.token_issue",
                    actor=ctx["actor"],
                    role=ctx["role"],
                    entity_type="shipment",
                    entity_id=sid,
                    after={"expires_at": expires},
                    org_id=ctx["org_id"],
                )
                conn.commit()
            self._json(
                {
                    "token": raw,
                    "expires_at": expires,
                    "path": "/#/track?token=" + raw,
                    "token_once": True,  # nosec B105 - flag boolean, bukan password
                },
                201,
            )
            return True
        if parts == ["api", "permits"]:
            ctx = self._require_csrf_ctx("write")
            if not ctx:
                return True
            data = self._json_body()
            code = str(data.get("permit_code") or "").strip().upper()[:60]
            until = str(data.get("valid_until") or "").strip()[:10]
            evidence = str(data.get("evidence") or "").strip()[:300]
            if not code or not evidence:
                raise ValueError("permit_code dan evidence wajib diisi.")
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", until):
                raise ValueError("valid_until wajib format YYYY-MM-DD.")
            with db() as conn:
                cur = conn.execute(
                    "INSERT INTO import_permits(org_id, hs_code, permit_code, holder, issuer, scope, valid_from, valid_until, evidence, created_by, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        ctx["org_id"],
                        str(data.get("hs_code") or "")[:20],
                        code,
                        str(data.get("holder") or "")[:160],
                        str(data.get("issuer") or "")[:120],
                        str(data.get("scope") or "")[:200],
                        str(data.get("valid_from") or "")[:10],
                        until,
                        evidence,
                        ctx["actor"],
                        now_iso(),
                    ),
                )
                conn.commit()
                row = dict(
                    conn.execute(
                        "SELECT * FROM import_permits WHERE id=?", (cur.lastrowid,)
                    ).fetchone()
                )
            today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            row["status"] = "expired" if until < today else "valid"
            self._json(row, 201)
            return True
        if parts == ["api", "users"]:
            ctx = self._require_csrf_ctx("admin")
            if not ctx:
                return True
            if ctx["role"] != "system_admin":
                self._json(
                    {"error": "Hanya system_admin yang dapat menambah pengguna."}, 403
                )
                return True
            data = self._json_body()
            name = str(data.get("name") or "").strip()[:120]
            email = str(data.get("email") or "").strip().lower()[:160]
            role = str(data.get("role") or "").strip()
            if not name or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
                raise ValueError("Nama dan email valid wajib diisi.")
            if role not in ALL_ROLES or role in DEMO_ROLES:
                raise ValueError("Role tidak dikenal.")
            if ctx["role"] != "platform_admin" and role == "system_admin":
                self._json(
                    {
                        "error": "Tenant admin tidak dapat membuat system_admin (platform_admin only)."
                    },
                    403,
                )
                return True
            if ctx["role"] != "platform_admin" and role not in TENANT_ASSIGNABLE_ROLES:
                self._json(
                    {"error": "Role tidak dapat diberikan oleh tenant admin."}, 403
                )
                return True
            token = "bxb_" + secrets.token_urlsafe(24)
            hint = token[:10] + "..." + token[-4:]
            try:
                with db() as conn:
                    cur = conn.execute(
                        "INSERT INTO app_users(org_id, name, email, role, token_hash, token_hint, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?)",
                        (
                            ctx["org_id"],
                            name,
                            email,
                            role,
                            _sha256(token),
                            hint,
                            now_iso(),
                            now_iso(),
                        ),
                    )
                    audit_append(
                        conn,
                        "user.create",
                        actor=ctx["actor"],
                        role=ctx["role"],
                        entity_type="user",
                        entity_id=cur.lastrowid,
                        after={"email": email, "role": role},
                        org_id=ctx["org_id"],
                    )
                    conn.commit()
                    u = dict(
                        conn.execute(
                            "SELECT id, org_id, name, email, role, active, twofa_enabled, token_hint, last_login_at, created_at, updated_at FROM app_users WHERE id=?",
                            (cur.lastrowid,),
                        ).fetchone()
                    )
            except sqlite3.IntegrityError:
                raise ValueError("Email sudah terdaftar di organisasi ini.")
            self._json({"user": u, "token": token, "token_once": True}, 201)  # nosec B105
            return True
        if (
            len(parts) == 4
            and parts[1] == "users"
            and parts[3] in ("rotate", "2fa", "active", "role")
        ):
            ctx = self._require_csrf_ctx("admin")
            if not ctx:
                return True
            if ctx["role"] not in ("system_admin", "platform_admin"):
                self._json({"error": "Hanya admin yang dapat mengelola pengguna."}, 403)
                return True
            action = parts[3]
            uid = int(parts[2])
            data = self._json_body()
            with db() as conn:
                u = conn.execute(
                    "SELECT * FROM app_users WHERE id=? AND org_id=?",
                    (uid, ctx["org_id"]),
                ).fetchone()
                if not u:
                    raise KeyError("Pengguna tidak ditemukan")
                out = {}
                if action == "rotate":
                    token = "bxb_" + secrets.token_urlsafe(24)
                    hint = token[:10] + "..." + token[-4:]
                    conn.execute(
                        "UPDATE app_users SET token_hash=?, token_hint=?, session_version=session_version+1, updated_at=? WHERE id=?",
                        (_sha256(token), hint, now_iso(), uid),
                    )
                    audit_append(
                        conn,
                        "user.rotate_token",
                        actor=ctx["actor"],
                        role=ctx["role"],
                        entity_type="user",
                        entity_id=uid,
                        org_id=ctx["org_id"],
                    )
                    out = {"id": uid, "token": token, "token_once": True}  # nosec B105
                elif action == "2fa":
                    enabled = bool(data.get("enabled"))
                    if not enabled:
                        conn.execute(
                            "UPDATE app_users SET twofa_enabled=0, twofa_secret='', twofa_pending_secret='', last_totp_counter=0, session_version=session_version+1, updated_at=? WHERE id=?",
                            (now_iso(), uid),
                        )
                        conn.execute(
                            "DELETE FROM user_recovery_codes WHERE user_id=?", (uid,)
                        )
                        audit_append(
                            conn,
                            "user.2fa",
                            actor=ctx["actor"],
                            role=ctx["role"],
                            entity_type="user",
                            entity_id=uid,
                            after={"enabled": False},
                            org_id=ctx["org_id"],
                        )
                        out = {"id": uid, "twofa_enabled": False}
                    elif u["twofa_enabled"]:
                        out = {"id": uid, "twofa_enabled": True}
                    else:
                        secret = _totp_new_secret()
                        conn.execute(
                            "UPDATE app_users SET twofa_enabled=0, twofa_pending_secret=?, updated_at=? WHERE id=?",
                            (_encrypt_field(secret), now_iso(), uid),
                        )
                        audit_append(
                            conn,
                            "user.2fa.pending",
                            actor=ctx["actor"],
                            role=ctx["role"],
                            entity_type="user",
                            entity_id=uid,
                            org_id=ctx["org_id"],
                        )
                        out = {
                            "id": uid,
                            "twofa_enabled": False,
                            "pending": True,
                            "twofa_secret": secret,
                            "twofa_secret_once": True,  # nosec B105 - flag boolean
                            "otpauth": f"otpauth://totp/Boxbridge:{u['email']}?secret={secret}&issuer=Boxbridge",
                        }
                elif action == "role":
                    new_role = str(data.get("role") or "").strip()
                    if new_role not in ALL_ROLES or new_role in DEMO_ROLES:
                        raise ValueError("Role tidak dikenal.")
                    if (
                        ctx["role"] != "platform_admin"
                        and new_role not in TENANT_ASSIGNABLE_ROLES
                    ):
                        self._json(
                            {
                                "error": "Tenant admin tidak dapat memberi role tersebut."
                            },
                            403,
                        )
                        return True
                    if u["email"] == ctx["actor"] and new_role != u["role"]:
                        raise ValueError("Tidak dapat mengubah role akun sendiri.")
                    conn.execute(
                        "UPDATE app_users SET role=?, session_version=session_version+1, updated_at=? WHERE id=?",
                        (new_role, now_iso(), uid),
                    )
                    audit_append(
                        conn,
                        "user.role_change",
                        actor=ctx["actor"],
                        role=ctx["role"],
                        entity_type="user",
                        entity_id=uid,
                        before={"role": u["role"]},
                        after={"role": new_role},
                        org_id=ctx["org_id"],
                    )
                    out = {"id": uid, "role": new_role}
                else:
                    active = bool(data.get("active"))
                    if u["email"] == ctx["actor"] and not active:
                        raise ValueError("Tidak dapat menonaktifkan akun sendiri.")
                    conn.execute(
                        "UPDATE app_users SET active=?, session_version=session_version+1, updated_at=? WHERE id=?",
                        (1 if active else 0, now_iso(), uid),
                    )
                    audit_append(
                        conn,
                        "user.active",
                        actor=ctx["actor"],
                        role=ctx["role"],
                        entity_type="user",
                        entity_id=uid,
                        after={"active": active},
                        org_id=ctx["org_id"],
                    )
                    out = {"id": uid, "active": active}
                conn.commit()
            self._json(out)
            return True
        if (
            len(parts) == 5
            and parts[1] == "users"
            and parts[3] == "2fa"
            and parts[4] == "confirm"
        ):
            ctx = self._require_csrf_ctx("admin")
            if not ctx:
                return True
            if ctx["role"] not in ("system_admin", "platform_admin"):
                self._json({"error": "Hanya admin yang dapat mengelola pengguna."}, 403)
                return True
            uid = int(parts[2])
            data = self._json_body()
            otp = str(data.get("otp") or "").strip()
            with db() as conn:
                u = conn.execute(
                    "SELECT * FROM app_users WHERE id=? AND org_id=?",
                    (uid, ctx["org_id"]),
                ).fetchone()
                if not u:
                    raise KeyError("Pengguna tidak ditemukan")
                pending = _decrypt_field(u["twofa_pending_secret"])
                counter = _totp_match_counter(pending, otp)
                if counter is None:
                    raise ValueError("Kode 2FA tidak valid; enrollment belum aktif.")
                codes = []
                hashes = set()
                while len(codes) < 8:
                    c = secrets.token_hex(5).upper()
                    if c in hashes:
                        continue
                    hashes.add(c)
                    codes.append(c)
                conn.execute(
                    "UPDATE app_users SET twofa_enabled=1, twofa_secret=?, twofa_pending_secret='', last_totp_counter=?, session_version=session_version+1, updated_at=? WHERE id=?",
                    (_encrypt_field(pending), counter, now_iso(), uid),
                )
                conn.execute("DELETE FROM user_recovery_codes WHERE user_id=?", (uid,))
                for c in codes:
                    conn.execute(
                        "INSERT INTO user_recovery_codes(user_id, code_hash, created_at) VALUES (?,?,?)",
                        (uid, _sha256(c), now_iso()),
                    )
                audit_append(
                    conn,
                    "user.2fa_enabled",
                    actor=ctx["actor"],
                    role=ctx["role"],
                    entity_type="user",
                    entity_id=uid,
                    org_id=ctx["org_id"],
                )
                conn.commit()
            self._json(
                {
                    "id": uid,
                    "twofa_enabled": True,
                    "recovery_codes": codes,
                    "recovery_codes_once": True,
                }
            )
            return True
        if parts == ["api", "demo", "simulate"]:
            if not DEMO_ENABLED:
                self._json(
                    {"error": "Simulasi hanya tersedia saat BOXBRIDGE_DEMO=1."}, 403
                )
                return True
            ctx = self._require_csrf_ctx("write")
            if not ctx:
                return True
            if ctx["role"] not in DEMO_ROLES or ctx["role"] != "demo_operator":
                self._json({"error": "Simulasi hanya untuk role demo_operator."}, 403)
                return True
            data = self._json_body()
            action = str(data.get("action") or "").strip()
            if action not in ("advance", "complete", "track_event", "notify"):
                raise ValueError("action harus advance/complete/track_event/notify")
            try:
                sid = int(data.get("shipment_id") or 0)
            except (TypeError, ValueError):
                raise ValueError("shipment_id tidak valid")
            with db() as conn:
                s = self._shipment_for_org(conn, sid, ctx)
                if (s["data_origin"] or "") != "demo":
                    raise PermissionError(
                        "Simulasi hanya boleh mengubah fixture data_origin=demo."
                    )
                ref = s["ref"]
                stage = int(s["stage"] or 0)
                if action in ("advance", "complete"):
                    if stage >= 5:
                        raise ValueError("Shipment sudah Released.")
                    steps = 1 if action == "advance" else 5 - stage
                    route = _tracking_route(s)
                    origin_label = route["origin"]["label"]
                    dest_label = route["destination"]["label"]
                    added = 0
                    for _ in range(steps):
                        row = conn.execute(
                            "SELECT stage FROM shipments WHERE id=?", (sid,)
                        ).fetchone()
                        stage = min(5, int(row["stage"] or 0) + 1)
                        ts = now_iso()
                        conn.execute(
                            "UPDATE shipments SET stage=?, version=version+1, updated_at=? WHERE id=?",
                            (stage, ts, sid),
                        )
                        _event(
                            conn,
                            sid,
                            "demo-sim",
                            f"Simulasi demo: tahap -> {STAGES[stage]}",
                        )
                        loc = origin_label if stage <= 3 else dest_label
                        dedup = _sha256(
                            f"demo-sim|demo-{sid}-stage-{stage}-{secrets.token_hex(4)}|stage_update|{STAGES[stage]}|{ts}"
                        )
                        conn.execute(
                            "INSERT OR IGNORE INTO tracking_events(shipment_id, provider, external_id, event_type, status, occurred_at, received_at, payload_json, dedup_hash, verified) VALUES (?,?,?,?,?,?,?,?,?,0)",
                            (
                                sid,
                                "demo-sim",
                                f"demo-{sid}-{secrets.token_hex(3)}",
                                "stage_update",
                                STAGES[stage],
                                ts,
                                ts,
                                json.dumps({"location": loc, "demo": True}),
                                dedup,
                            ),
                        )
                        conn.execute(
                            "INSERT OR IGNORE INTO notifications(shipment_id, org_id, kind, recipient, subject, body, dedup_key, created_at) VALUES (?,?,?,?,?,?,?,?)",
                            (
                                sid,
                                ctx["org_id"],
                                "stage_update",
                                _notification_recipient(conn, ctx["org_id"]),
                                f"Simulasi tahap {STAGES[stage]}",
                                f"{ref} -> {STAGES[stage]}",
                                f"demo-stage-{sid}-{stage}-{ts}-{secrets.token_hex(2)}",
                                ts,
                            ),
                        )
                        added += 1
                    conn.commit()
                    out = {
                        "action": action,
                        "shipment_id": sid,
                        "ref": ref,
                        "stage": stage,
                        "stage_name": STAGES[stage],
                        "steps": added,
                    }
                elif action == "track_event":
                    ts = now_iso()
                    route = _tracking_route(s)
                    loc = (
                        route["origin"]["label"]
                        if stage <= 3
                        else route["destination"]["label"]
                    )
                    ext = f"demo-track-{secrets.token_hex(4)}"
                    dedup = _sha256(f"demo-sim|{ext}|position|{STAGES[stage]}|{ts}")
                    conn.execute(
                        "INSERT OR IGNORE INTO tracking_events(shipment_id, provider, external_id, event_type, status, occurred_at, received_at, payload_json, dedup_hash, verified) VALUES (?,?,?,?,?,?,?,?,?,0)",
                        (
                            sid,
                            "demo-sim",
                            ext,
                            "position",
                            STAGES[stage],
                            ts,
                            ts,
                            json.dumps({"location": loc, "demo": True}),
                            dedup,
                        ),
                    )
                    conn.commit()
                    out = {
                        "action": action,
                        "shipment_id": sid,
                        "ref": ref,
                        "external_id": ext,
                        "location": loc,
                        "status": STAGES[stage],
                    }
                else:
                    ts = now_iso()
                    cur = conn.execute(
                        "INSERT INTO notifications(shipment_id, org_id, kind, recipient, subject, body, dedup_key, created_at) VALUES (?,?,?,?,?,?,?,?)",
                        (
                            sid,
                            ctx["org_id"],
                            "demo_reminder",
                            _notification_recipient(conn, ctx["org_id"]),
                            f"Pengingat demo {ref}",
                            f"Shipment {ref} masih di tahap {STAGES[stage]}.",
                            f"demo-notify-{sid}-{secrets.token_hex(6)}",
                            ts,
                        ),
                    )
                    conn.commit()
                    out = {
                        "action": action,
                        "shipment_id": sid,
                        "ref": ref,
                        "notification_id": cur.lastrowid,
                        "stage_name": STAGES[stage],
                    }
            self._json(out)
            return True
        if parts == ["api", "regulatory-updates"]:
            ctx = self._require_csrf_ctx("write")
            if not ctx:
                return True
            data = self._json_body()
            hs = str(data.get("hs_code") or "").strip()
            if not re.fullmatch(r"\d{4}\.\d{2}\.\d{2}", hs):
                raise ValueError("Format HS code harus 8 digit.")
            proposed = data.get("proposed")
            if not isinstance(proposed, dict):
                raise ValueError("proposed wajib berupa object rule.")
            source = str(data.get("source") or "").strip()
            if not source:
                raise ValueError("source update regulasi wajib diisi.")
            with db() as conn:
                cur = conn.execute(
                    "SELECT * FROM hs_rules WHERE hs_code=?", (hs,)
                ).fetchone()
                old = dict(cur) if cur else {}
                if old.get("permits"):
                    try:
                        old["permits"] = json.loads(old["permits"])
                    except ValueError:
                        pass
                diff = {}
                keys = ("description", "category", "permits", "notes")
                for k in keys:
                    nv = proposed.get(k)
                    if nv is not None and nv != old.get(k):
                        diff[k] = {"old": old.get(k), "new": nv}
                cur2 = conn.execute(
                    "INSERT INTO regulatory_updates(hs_code, proposed_json, source, status, diff_json, submitted_by, created_at, org_id, source_hash, jurisdiction, effective_date) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        hs,
                        json.dumps(proposed, ensure_ascii=False),
                        source,
                        "pending",
                        json.dumps(diff, ensure_ascii=False),
                        ctx["actor"],
                        now_iso(),
                        ctx["org_id"],
                        _sha256(source),
                        str(data.get("jurisdiction") or "ID")[:40],
                        str(data.get("effective_date") or "")[:20],
                    ),
                )
                audit_append(
                    conn,
                    "regulatory_update.submit",
                    actor=ctx["actor"],
                    role=ctx["role"],
                    entity_type="regulatory_update",
                    entity_id=cur2.lastrowid,
                    after={"hs_code": hs, "diff": diff},
                    org_id=ctx["org_id"],
                )
                conn.commit()
                row = conn.execute(
                    "SELECT * FROM regulatory_updates WHERE id=?", (cur2.lastrowid,)
                ).fetchone()
            out = dict(row)
            out["proposed"] = json.loads(out.pop("proposed_json"))
            out["diff"] = json.loads(out.pop("diff_json") or "{}")
            self._json(out, 201)
            return True
        if (
            len(parts) == 4
            and parts[1] == "regulatory-updates"
            and parts[3] in ("approve", "reject")
        ):
            ctx = self._require_csrf_ctx("review")
            if not ctx:
                return True
            if ctx["role"] != "platform_admin":
                self._json(
                    {
                        "error": "Perubahan master hs_rules global hanya dapat disetujui platform_admin."
                    },
                    403,
                )
                return True
            data = self._json_body()
            with db() as conn:
                upd = conn.execute(
                    "SELECT * FROM regulatory_updates WHERE id=?", (int(parts[2]),)
                ).fetchone()
                if not upd:
                    raise KeyError("Update regulasi tidak ditemukan")
                if upd["status"] != "pending":
                    raise ValueError("Update regulasi sudah diputuskan.")
                if parts[3] == "approve":
                    note = str(data.get("note") or "")[:500]
                    if not (upd["first_approved_by"] or "").strip():
                        conn.execute(
                            "UPDATE regulatory_updates SET first_approved_by=?, first_approved_at=?, first_approval_note=? WHERE id=?",
                            (ctx["actor"], now_iso(), note, upd["id"]),
                        )
                        audit_append(
                            conn,
                            "regulatory_update.first_approval",
                            actor=ctx["actor"],
                            role=ctx["role"],
                            entity_type="regulatory_update",
                            entity_id=upd["id"],
                            after={"first_approved_by": ctx["actor"]},
                            reason=note,
                            org_id=ctx["org_id"],
                        )
                        conn.commit()
                        self._json(
                            {
                                "id": upd["id"],
                                "status": "pending_second_approval",
                                "first_approved_by": ctx["actor"],
                            }
                        )
                        return True
                    if (upd["first_approved_by"] or "") == ctx["actor"]:
                        self._json(
                            {
                                "error": "Dual approval: persetujuan kedua harus dari platform_admin berbeda."
                            },
                            403,
                        )
                        return True
                    proposed = json.loads(upd["proposed_json"])
                    res = _apply_rule_change(
                        conn,
                        upd["hs_code"],
                        proposed,
                        ctx["actor"],
                        ctx["role"],
                        str(data.get("note") or "approved regulatory update")[:300],
                        upd["source"],
                        ctx["org_id"],
                    )
                    conn.execute(
                        "UPDATE regulatory_updates SET status='approved', reviewed_by=?, reviewed_at=?, review_note=?, second_approved_by=?, second_approved_at=?, second_approval_note=? WHERE id=?",
                        (
                            ctx["actor"],
                            now_iso(),
                            note,
                            ctx["actor"],
                            now_iso(),
                            note,
                            upd["id"],
                        ),
                    )
                    audit_append(
                        conn,
                        "regulatory_update.approve",
                        actor=ctx["actor"],
                        role=ctx["role"],
                        entity_type="regulatory_update",
                        entity_id=upd["id"],
                        after=dict(
                            res,
                            first_approved_by=upd["first_approved_by"],
                            second_approved_by=ctx["actor"],
                        ),
                        reason=note,
                        org_id=ctx["org_id"],
                    )
                else:
                    conn.execute(
                        "UPDATE regulatory_updates SET status='rejected', reviewed_by=?, reviewed_at=?, review_note=? WHERE id=?",
                        (
                            ctx["actor"],
                            now_iso(),
                            str(data.get("note") or "")[:500],
                            upd["id"],
                        ),
                    )
                    audit_append(
                        conn,
                        "regulatory_update.reject",
                        actor=ctx["actor"],
                        role=ctx["role"],
                        entity_type="regulatory_update",
                        entity_id=upd["id"],
                        reason=str(data.get("note") or ""),
                        org_id=ctx["org_id"],
                    )
                conn.commit()
            self._json(
                {
                    "id": int(parts[2]),
                    "status": "approved" if parts[3] == "approve" else "rejected",
                }
            )
            return True
        if (
            len(parts) == 4
            and parts[1] == "shipments"
            and parts[3] == "classifications"
        ):
            ctx = self._require_csrf_ctx("advance")
            if not ctx:
                return True
            sid = int(parts[2])
            data = self._json_body()
            hs = str(data.get("hs_code") or "").strip()
            if not re.fullmatch(r"\d{4}\.\d{2}\.\d{2}", hs):
                raise ValueError("Format HS code kandidat harus 8 digit.")
            try:
                conf = float(data.get("confidence"))
            except (TypeError, ValueError):
                raise ValueError("confidence wajib angka 0..1.")
            if not (0 <= conf <= 1):
                raise ValueError("confidence harus 0..1.")
            attrs = data.get("attributes")
            if not isinstance(attrs, dict) or not attrs:
                raise ValueError("attributes produk wajib diisi (object non-kosong).")
            evidence = str(data.get("evidence") or "").strip()
            if not evidence:
                raise ValueError("evidence klasifikasi wajib diisi.")
            status = "candidate" if conf >= 0.85 else "manual_review"
            with db() as conn:
                self._shipment_for_org(conn, sid, ctx)
                cur = conn.execute(
                    "INSERT INTO hs_classifications(shipment_id, hs_code, confidence, status, attributes_json, evidence, created_by, created_at) VALUES (?,?,?,?,?,?,?,?)",
                    (
                        sid,
                        hs,
                        conf,
                        status,
                        json.dumps(attrs, ensure_ascii=False),
                        evidence,
                        ctx["actor"],
                        now_iso(),
                    ),
                )
                audit_append(
                    conn,
                    "classification.submit",
                    actor=ctx["actor"],
                    role=ctx["role"],
                    entity_type="shipment",
                    entity_id=sid,
                    after={"hs_code": hs, "confidence": conf, "status": status},
                    org_id=ctx["org_id"],
                )
                conn.commit()
                row = dict(
                    conn.execute(
                        "SELECT * FROM hs_classifications WHERE id=?", (cur.lastrowid,)
                    ).fetchone()
                )
            row["attributes"] = json.loads(row.pop("attributes_json"))
            row["method"] = "human_assisted_client_supplied"
            row["ai_generated"] = False
            row["review_required"] = True
            row["disclaimer"] = (
                "Alat bantu review klasifikasi HS oleh manusia; kode & confidence diisi klien, "
                "bukan model AI otomatis dan bukan keputusan final sebelum direview reviewer."
            )
            self._json(row, 201)
            return True
        if (
            len(parts) == 4
            and parts[1] == "classifications"
            and parts[3] in ("confirm", "reject")
        ):
            ctx = self._require_csrf_ctx("review")
            if not ctx:
                return True
            if ctx["role"] not in ("system_admin", "compliance_reviewer"):
                self._json(
                    {
                        "error": "Konfirmasi klasifikasi hanya untuk compliance_reviewer/system_admin"
                    },
                    403,
                )
                return True
            data = self._json_body()
            with db() as conn:
                c = conn.execute(
                    "SELECT * FROM hs_classifications WHERE id=?", (int(parts[2]),)
                ).fetchone()
                if not c:
                    raise KeyError("Klasifikasi tidak ditemukan")
                self._shipment_for_org(conn, c["shipment_id"], ctx)
                new_status = "confirmed" if parts[3] == "confirm" else "rejected"
                conn.execute(
                    "UPDATE hs_classifications SET status=?, reviewed_by=?, reviewed_at=? WHERE id=?",
                    (new_status, ctx["actor"], now_iso(), c["id"]),
                )
                if new_status == "confirmed":
                    s = conn.execute(
                        "SELECT * FROM shipments WHERE id=?", (c["shipment_id"],)
                    ).fetchone()
                    conn.execute(
                        "UPDATE shipments SET hs_code=?, updated_at=?, version=version+1 WHERE id=?",
                        (c["hs_code"], now_iso(), s["id"]),
                    )
                    s2 = dict(
                        conn.execute(
                            "SELECT * FROM shipments WHERE id=?", (s["id"],)
                        ).fetchone()
                    )
                    _apply_requirements(
                        conn, s["id"], s2, _get_rule(conn, c["hs_code"])
                    )
                audit_append(
                    conn,
                    "classification.review",
                    actor=ctx["actor"],
                    role=ctx["role"],
                    entity_type="classification",
                    entity_id=c["id"],
                    before={"status": c["status"]},
                    after={
                        "status": new_status,
                        "note": str(data.get("note") or "")[:200],
                    },
                    org_id=ctx["org_id"],
                )
                conn.commit()
            self._json({"id": int(parts[2]), "status": new_status})
            return True
        if (
            len(parts) == 6
            and parts[1] == "shipments"
            and parts[3] == "docs"
            and parts[5] == "fields"
        ):
            ctx = self._require_csrf_ctx("advance")
            if not ctx:
                return True
            sid = int(parts[2])
            doc_key = parts[4]
            data = self._json_body()
            field = str(data.get("field") or "").strip()
            value = data.get("value")
            reason = str(data.get("reason") or "").strip()
            if (
                not re.fullmatch(r"[a-z0-9_]{1,40}", field)
                or value is None
                or not reason
            ):
                raise ValueError("field, value, reason wajib valid.")
            with db() as conn:
                self._shipment_for_org(conn, sid, ctx)
                d = conn.execute(
                    "SELECT extract_json FROM docs WHERE shipment_id=? AND doc_key=?",
                    (sid, doc_key),
                ).fetchone()
                if not d:
                    raise KeyError("Dokumen tidak ditemukan")
                orig = ""
                if d["extract_json"]:
                    try:
                        orig = json.loads(d["extract_json"]).get(field, "")
                    except (TypeError, ValueError):
                        orig = ""
                conn.execute(
                    "INSERT INTO field_overrides(shipment_id, doc_key, field, original_value, override_value, reason, actor, created_at) VALUES (?,?,?,?,?,?,?,?)",
                    (
                        sid,
                        doc_key,
                        field,
                        json.dumps(orig, ensure_ascii=False)
                        if not isinstance(orig, str)
                        else orig,
                        json.dumps(value, ensure_ascii=False)
                        if not isinstance(value, str)
                        else value,
                        reason,
                        ctx["actor"],
                        now_iso(),
                    ),
                )
                audit_append(
                    conn,
                    "field.override",
                    actor=ctx["actor"],
                    role=ctx["role"],
                    entity_type="document",
                    entity_id=f"{sid}:{doc_key}",
                    before={"field": field, "original": orig},
                    after={"field": field, "value": value},
                    reason=reason,
                    org_id=ctx["org_id"],
                )
                conn.commit()
                det = _detail(conn, sid)
            self._sanitize_detail(det)
            self._json(det)
            return True
        if parts == ["api", "exchange-rates"]:
            ctx = self._require_csrf_ctx("write")
            if not ctx:
                return True
            data = self._json_body()
            base = str(data.get("base") or "").upper()
            quote = str(data.get("quote") or "").upper()
            source = str(data.get("source") or "").strip()
            effective_at = str(data.get("effective_at") or now_iso())[:40]
            if (
                not re.fullmatch(r"[A-Z]{3}", base)
                or not re.fullmatch(r"[A-Z]{3}", quote)
                or base == quote
            ):
                raise ValueError("base/quote currency tidak valid.")
            try:
                rate = Decimal(str(data.get("rate")))
            except (InvalidOperation, ValueError):
                raise ValueError("rate tidak valid.")
            if not rate.is_finite() or rate <= 0 or not source:
                raise ValueError("rate > 0 dan source wajib diisi.")
            with db() as conn:
                conn.execute(
                    "INSERT INTO exchange_rates(base, quote, rate, source, effective_at, created_by, created_at) VALUES (?,?,?,?,?,?,?)",
                    (
                        base,
                        quote,
                        str(rate),
                        source,
                        effective_at,
                        ctx["actor"],
                        now_iso(),
                    ),
                )
                audit_append(
                    conn,
                    "exchange_rate.create",
                    actor=ctx["actor"],
                    role=ctx["role"],
                    entity_type="exchange_rate",
                    entity_id=f"{base}/{quote}",
                    after={
                        "rate": str(rate),
                        "source": source,
                        "effective_at": effective_at,
                    },
                    org_id=ctx["org_id"],
                )
                conn.commit()
            self._json(
                {
                    "base": base,
                    "quote": quote,
                    "rate": str(rate),
                    "source": source,
                    "effective_at": effective_at,
                },
                201,
            )
            return True
        if parts == ["api", "aliases"]:
            ctx = self._require_csrf_ctx("write")
            if not ctx:
                return True
            data = self._json_body()
            etype = str(data.get("entity_type") or "").strip().lower()
            alias = str(data.get("alias") or "").strip()
            canonical = str(data.get("canonical") or "").strip()
            source = str(data.get("source") or "").strip()
            if (
                etype not in ("company", "port")
                or not alias
                or not canonical
                or not source
            ):
                raise ValueError(
                    "entity_type (company/port), alias, canonical, source wajib diisi."
                )
            with db() as conn:
                conn.execute(
                    "INSERT INTO entity_aliases(entity_type, alias, canonical, approved_by, source, created_at) VALUES (?,?,?,?,?,?) ON CONFLICT(entity_type, alias) DO UPDATE SET canonical=excluded.canonical, approved_by=excluded.approved_by, source=excluded.source, created_at=excluded.created_at",
                    (etype, alias, canonical, ctx["actor"], source, now_iso()),
                )
                audit_append(
                    conn,
                    "alias.upsert",
                    actor=ctx["actor"],
                    role=ctx["role"],
                    entity_type="alias",
                    entity_id=f"{etype}:{alias}",
                    after={"canonical": canonical, "source": source},
                    org_id=ctx["org_id"],
                )
                conn.commit()
            self._json(
                {
                    "entity_type": etype,
                    "alias": alias,
                    "canonical": canonical,
                    "source": source,
                },
                201,
            )
            return True
        if len(parts) == 4 and parts[1] == "shipments" and parts[3] == "assign":
            ctx = self._require_csrf_ctx("review")
            if not ctx:
                return True
            if ctx["role"] not in ("system_admin", "compliance_reviewer"):
                self._json(
                    {
                        "error": "Penugasan reviewer hanya untuk compliance_reviewer/system_admin"
                    },
                    403,
                )
                return True
            data = self._json_body()
            reviewer = str(data.get("reviewer") or "").strip()[:80]
            if not reviewer:
                raise ValueError("reviewer wajib diisi.")
            sid = int(parts[2])
            with db() as conn:
                s = self._shipment_for_org(conn, sid, ctx)
                conn.execute(
                    "UPDATE shipments SET assigned_reviewer=?, updated_at=? WHERE id=?",
                    (reviewer, now_iso(), sid),
                )
                audit_append(
                    conn,
                    "shipment.assign",
                    actor=ctx["actor"],
                    role=ctx["role"],
                    entity_type="shipment",
                    entity_id=sid,
                    before={
                        "assigned_reviewer": s["assigned_reviewer"]
                        if "assigned_reviewer" in s.keys()
                        else ""
                    },
                    after={"assigned_reviewer": reviewer},
                    org_id=ctx["org_id"],
                )
                conn.commit()
            self._json({"id": sid, "assigned_reviewer": reviewer})
            return True
        if len(parts) == 4 and parts[1] == "shipments" and parts[3] == "remediation":
            ctx = self._require_csrf_ctx("write")
            if not ctx:
                return True
            sid = int(parts[2])
            data = self._json_body()
            finding = str(data.get("finding_text") or "").strip()
            with db() as conn:
                self._shipment_for_org(conn, sid, ctx)
                if finding not in _collect_finding_texts(conn, sid):
                    raise ValueError("finding_text bukan temuan aktif shipment ini.")
                cur = conn.execute(
                    "INSERT INTO remediation_tasks(shipment_id, org_id, finding_text, assignee, due_at, created_by, created_at) VALUES (?,?,?,?,?,?,?)",
                    (
                        sid,
                        ctx["org_id"],
                        finding,
                        str(data.get("assignee") or "")[:120],
                        str(data.get("due_at") or "")[:40],
                        ctx["actor"],
                        now_iso(),
                    ),
                )
                audit_append(
                    conn,
                    "remediation.create",
                    actor=ctx["actor"],
                    role=ctx["role"],
                    entity_type="remediation",
                    entity_id=cur.lastrowid,
                    after={"finding_text": finding, "assignee": data.get("assignee")},
                    org_id=ctx["org_id"],
                )
                conn.commit()
                row = dict(
                    conn.execute(
                        "SELECT * FROM remediation_tasks WHERE id=?", (cur.lastrowid,)
                    ).fetchone()
                )
            self._json(row, 201)
            return True
        if (
            len(parts) == 4
            and parts[1] == "remediation"
            and parts[3] in ("resolve", "reopen", "assign")
        ):
            ctx = self._require_csrf_ctx("write")
            if not ctx:
                return True
            data = self._json_body()
            with db() as conn:
                t = conn.execute(
                    "SELECT * FROM remediation_tasks WHERE id=?", (int(parts[2]),)
                ).fetchone()
                if not t:
                    raise KeyError("Task remediasi tidak ditemukan")
                if t["org_id"] != ctx["org_id"] and ctx["role"] != "system_admin":
                    raise PermissionError("Task berada di organisasi lain.")
                if parts[3] == "resolve":
                    evidence = str(data.get("evidence") or "").strip()
                    reason = str(data.get("reason") or "").strip()
                    if not evidence or not reason:
                        raise ValueError("Penyelesaian task butuh evidence dan reason.")
                    conn.execute(
                        "UPDATE remediation_tasks SET status='resolved', evidence=?, reason=?, resolved_at=?, resolved_version=? WHERE id=?",
                        (
                            evidence[:500],
                            reason[:500],
                            now_iso(),
                            int(
                                conn.execute(
                                    "SELECT version FROM shipments WHERE id=?",
                                    (t["shipment_id"],),
                                ).fetchone()["version"]
                                or 1
                            ),
                            t["id"],
                        ),
                    )
                elif parts[3] == "reopen":
                    conn.execute(
                        "UPDATE remediation_tasks SET status='reopened', resolved_at='' WHERE id=?",
                        (t["id"],),
                    )
                else:
                    conn.execute(
                        "UPDATE remediation_tasks SET assignee=? WHERE id=?",
                        (str(data.get("assignee") or "")[:120], t["id"]),
                    )
                audit_append(
                    conn,
                    f"remediation.{parts[3]}",
                    actor=ctx["actor"],
                    role=ctx["role"],
                    entity_type="remediation",
                    entity_id=t["id"],
                    before=dict(t),
                    after={
                        "action": parts[3],
                        "evidence": str(data.get("evidence") or "")[:300],
                        "reason": str(data.get("reason") or "")[:300],
                    },
                    org_id=ctx["org_id"],
                )
                conn.commit()
                row = dict(
                    conn.execute(
                        "SELECT * FROM remediation_tasks WHERE id=?", (t["id"],)
                    ).fetchone()
                )
            self._json(row)
            return True
        if parts == ["api", "deadlines", "config"]:
            ctx = self._require_csrf_ctx("write")
            if not ctx:
                return True
            data = self._json_body()
            try:
                stage = int(data.get("stage"))
                hours = float(data.get("hours"))
            except (TypeError, ValueError):
                raise ValueError("stage dan hours wajib angka.")
            if stage < 0 or stage >= len(STAGES) or hours <= 0 or hours > 24 * 365:
                raise ValueError("stage/hours tidak valid.")
            active = 1 if data.get("active", True) else 0
            with db() as conn:
                conn.execute(
                    "INSERT INTO workflow_deadlines(org_id, stage, hours, active, updated_by, updated_at) VALUES (?,?,?,?,?,?) ON CONFLICT(org_id, stage) DO UPDATE SET hours=excluded.hours, active=excluded.active, updated_by=excluded.updated_by, updated_at=excluded.updated_at",
                    (ctx["org_id"], stage, hours, active, ctx["actor"], now_iso()),
                )
                audit_append(
                    conn,
                    "deadline.config",
                    actor=ctx["actor"],
                    role=ctx["role"],
                    entity_type="workflow_deadline",
                    entity_id=f"{ctx['org_id']}:{stage}",
                    after={"hours": hours, "active": active},
                    org_id=ctx["org_id"],
                )
                conn.commit()
            self._json({"stage": stage, "hours": hours, "active": bool(active)})
            return True
        if len(parts) == 4 and parts[1] == "notifications" and parts[3] == "retry":
            ctx = self._require_csrf_ctx("write")
            if not ctx:
                return True
            with db() as conn:
                n = conn.execute(
                    "SELECT * FROM notifications WHERE id=? AND org_id=?",
                    (int(parts[2]), ctx["org_id"]),
                ).fetchone()
                if not n:
                    raise KeyError("Notifikasi tidak ditemukan")
                conn.execute(
                    "UPDATE notifications SET status='pending', error='' WHERE id=?",
                    (n["id"],),
                )
                audit_append(
                    conn,
                    "notification.retry",
                    actor=ctx["actor"],
                    role=ctx["role"],
                    entity_type="notification",
                    entity_id=n["id"],
                    org_id=ctx["org_id"],
                )
                conn.commit()
            self._json({"id": int(parts[2]), "status": "pending"})
            return True
        if (
            len(parts) == 4
            and parts[1] == "shipments"
            and parts[3] == "tracking-events"
        ):
            ctx = self._require_csrf_ctx("write")
            if not ctx:
                return True
            sid = int(parts[2])
            data = self._json_body()
            provider = str(data.get("provider") or "").strip()[:80]
            external_id = str(data.get("external_id") or "").strip()[:120]
            event_type = str(data.get("event_type") or "").strip()[:80]
            status = str(data.get("status") or "").strip()[:80]
            occurred_at = str(data.get("occurred_at") or now_iso())[:40]
            with db() as conn:
                self._shipment_for_org(conn, sid, ctx)
                if not provider or data.get("simulate_error"):
                    err = "provider error/disimulasikan gagal"
                    conn.execute(
                        "INSERT INTO tracking_provider_errors(shipment_id, provider, error, created_at) VALUES (?,?,?,?)",
                        (sid, provider or "unknown", err, now_iso()),
                    )
                    audit_append(
                        conn,
                        "tracking.provider_error",
                        actor=ctx["actor"],
                        role=ctx["role"],
                        entity_type="shipment",
                        entity_id=sid,
                        reason=err,
                        org_id=ctx["org_id"],
                    )
                    conn.commit()
                    self._json({"error": err, "tracking_errors": [err]}, 502)
                    return True
                if not external_id or not event_type:
                    raise ValueError("external_id dan event_type wajib diisi.")
                dedup = _sha256(
                    f"{provider}|{external_id}|{event_type}|{status}|{occurred_at}"
                )
                cur = conn.execute(
                    "INSERT OR IGNORE INTO tracking_events(shipment_id, provider, external_id, event_type, status, occurred_at, received_at, payload_json, dedup_hash, verified) VALUES (?,?,?,?,?,?,?,?,?,0)",
                    (
                        sid,
                        provider,
                        external_id,
                        event_type,
                        status,
                        occurred_at,
                        now_iso(),
                        json.dumps(data.get("payload") or {}, ensure_ascii=False),
                        dedup,
                    ),
                )
                inserted = cur.rowcount > 0
                if inserted:
                    audit_append(
                        conn,
                        "tracking.event",
                        actor=ctx["actor"],
                        role=ctx["role"],
                        entity_type="shipment",
                        entity_id=sid,
                        after={
                            "provider": provider,
                            "event_type": event_type,
                            "status": status,
                            "verified": 0,
                        },
                        org_id=ctx["org_id"],
                    )
                conn.commit()
                rows = [
                    dict(r)
                    for r in conn.execute(
                        "SELECT * FROM tracking_events WHERE shipment_id=? ORDER BY id DESC",
                        (sid,),
                    )
                ]
            self._json(
                {"inserted": inserted, "duplicate": not inserted, "events": rows},
                201 if inserted else 200,
            )
            return True
        if parts == ["api", "partners"]:
            ctx = self._require_csrf_ctx("write")
            if not ctx:
                return True
            data = self._json_body()
            kind = str(data.get("kind") or "").strip().lower()
            name = str(data.get("name") or "").strip()[:200]
            canonical = _norm_entity(name)
            if kind not in ("supplier", "importer", "broker", "partner") or not name:
                raise ValueError(
                    "kind supplier/importer/broker/partner dan name wajib diisi."
                )
            attrs = data.get("attrs") if isinstance(data.get("attrs"), dict) else {}
            with db() as conn:
                existing = conn.execute(
                    "SELECT * FROM partners WHERE org_id=? AND kind=? AND canonical_name=?",
                    (ctx["org_id"], kind, canonical),
                ).fetchone()
                if existing:
                    out = dict(existing)
                    out["duplicate"] = True
                    out["attrs"] = json.loads(out.pop("attrs_json") or "{}")
                    self._json(out, 200)
                    return True
                cur = conn.execute(
                    "INSERT INTO partners(org_id, kind, name, canonical_name, attrs_json, created_by, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?)",
                    (
                        ctx["org_id"],
                        kind,
                        name,
                        canonical,
                        json.dumps(attrs, ensure_ascii=False),
                        ctx["actor"],
                        now_iso(),
                        now_iso(),
                    ),
                )
                audit_append(
                    conn,
                    "partner.create",
                    actor=ctx["actor"],
                    role=ctx["role"],
                    entity_type="partner",
                    entity_id=cur.lastrowid,
                    after={"kind": kind, "name": name},
                    org_id=ctx["org_id"],
                )
                conn.commit()
                out = dict(
                    conn.execute(
                        "SELECT * FROM partners WHERE id=?", (cur.lastrowid,)
                    ).fetchone()
                )
            out["attrs"] = json.loads(out.pop("attrs_json") or "{}")
            out["duplicate"] = False
            self._json(out, 201)
            return True
        if len(parts) == 4 and parts[1] == "partners" and parts[3] == "verify":
            ctx = self._require_csrf_ctx("review")
            if not ctx:
                return True
            if ctx["role"] not in ("system_admin", "compliance_reviewer"):
                self._json(
                    {
                        "error": "Verifikasi partner hanya untuk compliance_reviewer/system_admin"
                    },
                    403,
                )
                return True
            data = self._json_body()
            source = str(data.get("source") or "").strip()
            if not source:
                raise ValueError("source verifikasi partner wajib diisi.")
            with db() as conn:
                p = conn.execute(
                    "SELECT * FROM partners WHERE id=? AND org_id=?",
                    (int(parts[2]), ctx["org_id"]),
                ).fetchone()
                if not p:
                    raise KeyError("Partner tidak ditemukan")
                conn.execute(
                    "UPDATE partners SET verified_status='verified', verified_by=?, verified_source=?, verified_at=?, updated_at=? WHERE id=?",
                    (ctx["actor"], source, now_iso(), now_iso(), p["id"]),
                )
                audit_append(
                    conn,
                    "partner.verify",
                    actor=ctx["actor"],
                    role=ctx["role"],
                    entity_type="partner",
                    entity_id=p["id"],
                    before={"verified_status": p["verified_status"]},
                    after={"verified_status": "verified", "source": source},
                    org_id=ctx["org_id"],
                )
                conn.commit()
                p2 = dict(
                    conn.execute(
                        "SELECT * FROM partners WHERE id=?", (p["id"],)
                    ).fetchone()
                )
            p2["attrs"] = json.loads(p2.pop("attrs_json") or "{}")
            self._json(p2)
            return True
        if len(parts) == 4 and parts[1] == "shipments" and parts[3] == "comments":
            ctx = self._require_csrf_ctx("write")
            if not ctx:
                return True
            sid = int(parts[2])
            data = self._json_body()
            body = str(data.get("body") or "").strip()
            if not body or len(body) > 2000:
                raise ValueError("Isi komentar wajib (maks 2000 karakter).")
            with db() as conn:
                self._shipment_for_org(conn, sid, ctx)
                cur = conn.execute(
                    "INSERT INTO comments(org_id, shipment_id, author, body, created_at) VALUES (?,?,?,?,?)",
                    (ctx["org_id"], sid, ctx["actor"], body, now_iso()),
                )
                audit_append(
                    conn,
                    "comment.create",
                    actor=ctx["actor"],
                    role=ctx["role"],
                    entity_type="comment",
                    entity_id=cur.lastrowid,
                    after={"shipment_id": sid, "body": body[:200]},
                    org_id=ctx["org_id"],
                )
                conn.commit()
                row = dict(
                    conn.execute(
                        "SELECT * FROM comments WHERE id=?", (cur.lastrowid,)
                    ).fetchone()
                )
            self._json(row, 201)
            return True
        if parts == ["api", "maintenance", "purge"]:
            ctx = self._require_csrf_ctx("delete")
            if not ctx:
                return True
            data = self._json_body()
            kind = str(data.get("kind") or "").strip()
            with db() as conn:
                if kind == "expired_tokens":
                    cur = conn.execute(
                        "UPDATE capability_tokens SET revoked_at=? WHERE revoked_at='' AND expires_at<>'' AND expires_at<?",
                        (now_iso(), now_iso()),
                    )
                    result = {"revoked": cur.rowcount}
                elif kind == "demo":
                    if IS_PROD:
                        raise ValueError("Demo purge tidak diizinkan di production.")
                    rows = conn.execute(
                        "SELECT id FROM shipments WHERE org_id=? AND data_origin='demo'",
                        (ctx["org_id"],),
                    ).fetchall()
                    for r in rows:
                        conn.execute(
                            "DELETE FROM capability_tokens WHERE shipment_id=?",
                            (r["id"],),
                        )
                        for table in (
                            "shipment_evidence",
                            "waivers",
                            "finding_reviews",
                            "events",
                            "document_versions",
                            "docs",
                        ):
                            conn.execute(
                                f"DELETE FROM {table} WHERE shipment_id=?",  # nosec B608
                                (r["id"],),  # nosec B608 - table dari whitelist internal
                            )
                        conn.execute("DELETE FROM shipments WHERE id=?", (r["id"],))
                    result = {"deleted_demo_shipments": len(rows)}
                else:
                    raise ValueError("kind purge harus expired_tokens atau demo.")
                audit_append(
                    conn,
                    "maintenance.purge",
                    actor=ctx["actor"],
                    role=ctx["role"],
                    entity_type="maintenance",
                    entity_id=kind,
                    after=result,
                    org_id=ctx["org_id"],
                )
                conn.commit()
            self._json(dict(result, kind=kind))
            return True
        return False

    def _feature_patch(self, parts):
        if len(parts) == 3 and parts[1] == "shipments":
            ctx = self._require_csrf_ctx("write", json_post=True)
            if not ctx:
                return True
            sid = int(parts[2])
            data = self._json_body()
            allowed = {
                "buyer",
                "supplier",
                "product",
                "hs_code",
                "qty",
                "unit_value",
                "origin",
                "destination",
                "incoterm",
                "currency",
                "preference_claim",
            }
            if any(k not in allowed for k in data):
                raise ValueError("Field tidak dikenal untuk update shipment.")
            with db() as conn:
                s = self._shipment_for_org(conn, sid, ctx)
                if_match = self.headers.get("If-Match")
                if if_match is not None:
                    try:
                        expected = int(if_match.strip('"'))
                    except ValueError:
                        raise ValueError("If-Match tidak valid.")
                    if expected != int(s["version"] or 1):
                        raise BodyError(
                            "Versi shipment berubah (optimistic lock conflict).", 409
                        )
                updates = dict(s)
                if "buyer" in data:
                    v = str(data["buyer"]).strip()[:200]
                    if not v:
                        raise ValueError("buyer tidak boleh kosong.")
                    updates["buyer"] = v
                if "supplier" in data:
                    updates["supplier"] = str(data["supplier"]).strip()[:200]
                if "product" in data:
                    v = str(data["product"]).strip()[:200]
                    if not v:
                        raise ValueError("product tidak boleh kosong.")
                    updates["product"] = v
                if "hs_code" in data:
                    hs = re.sub(r"\s+", "", str(data["hs_code"]))
                    if not re.fullmatch(r"\d{4}\.\d{2}\.\d{2}", hs):
                        raise ValueError("Format HS code harus 8 digit.")
                    updates["hs_code"] = hs
                if "qty" in data:
                    updates["qty"] = _strict_positive_int(data["qty"], "Qty")
                if "unit_value" in data:
                    updates["unit_value"] = float(
                        _strict_money(data["unit_value"], "Nilai unit")
                    )
                for k in ("origin", "destination"):
                    if k in data:
                        updates[k] = str(data[k]).strip()[:200]
                if "incoterm" in data:
                    updates["incoterm"] = str(data["incoterm"]).strip().upper()[:10]
                if "currency" in data:
                    cur = str(data["currency"]).strip().upper()
                    if not re.fullmatch(r"[A-Z]{3}", cur):
                        raise ValueError("currency tidak valid.")
                    updates["currency"] = cur
                if "preference_claim" in data:
                    updates["preference_claim"] = 1 if data["preference_claim"] else 0
                conn.execute(
                    "UPDATE shipments SET buyer=?, supplier=?, product=?, hs_code=?, qty=?, unit_value=?, origin=?, destination=?, incoterm=?, currency=?, preference_claim=?, version=version+1, updated_at=? WHERE id=? AND version=?",
                    (
                        updates["buyer"],
                        updates["supplier"],
                        updates["product"],
                        updates["hs_code"],
                        updates["qty"],
                        updates["unit_value"],
                        updates["origin"],
                        updates["destination"],
                        updates["incoterm"],
                        updates["currency"],
                        updates.get("preference_claim", 0),
                        now_iso(),
                        sid,
                        s["version"] or 1,
                    ),
                )
                s2 = dict(
                    conn.execute(
                        "SELECT * FROM shipments WHERE id=?", (sid,)
                    ).fetchone()
                )
                _apply_requirements(conn, sid, s2, _get_rule(conn, s2["hs_code"]))
                audit_append(
                    conn,
                    "shipment.update",
                    actor=ctx["actor"],
                    role=ctx["role"],
                    entity_type="shipment",
                    entity_id=sid,
                    before={k: s[k] for k in allowed if k in s.keys()},
                    after={k: updates[k] for k in allowed},
                    org_id=ctx["org_id"],
                )
                conn.commit()
                det = _detail(conn, sid)
            self._sanitize_detail(det)
            self._json(det)
            return True
        if len(parts) == 3 and parts[1] == "partners":
            ctx = self._require_csrf_ctx("write", json_post=True)
            if not ctx:
                return True
            data = self._json_body()
            with db() as conn:
                p = conn.execute(
                    "SELECT * FROM partners WHERE id=? AND org_id=?",
                    (int(parts[2]), ctx["org_id"]),
                ).fetchone()
                if not p:
                    raise KeyError("Partner tidak ditemukan")
                name = str(data.get("name") or p["name"]).strip()[:200]
                attrs = (
                    data.get("attrs")
                    if isinstance(data.get("attrs"), dict)
                    else json.loads(p["attrs_json"] or "{}")
                )
                conn.execute(
                    "UPDATE partners SET name=?, canonical_name=?, attrs_json=?, updated_at=? WHERE id=?",
                    (
                        name,
                        _norm_entity(name),
                        json.dumps(attrs, ensure_ascii=False),
                        now_iso(),
                        p["id"],
                    ),
                )
                audit_append(
                    conn,
                    "partner.update",
                    actor=ctx["actor"],
                    role=ctx["role"],
                    entity_type="partner",
                    entity_id=p["id"],
                    before={"name": p["name"]},
                    after={"name": name},
                    org_id=ctx["org_id"],
                )
                conn.commit()
                p2 = dict(
                    conn.execute(
                        "SELECT * FROM partners WHERE id=?", (p["id"],)
                    ).fetchone()
                )
            p2["attrs"] = json.loads(p2.pop("attrs_json") or "{}")
            self._json(p2)
            return True
        return False

    def _feature_put(self, parts):
        if parts == ["api", "notification-preferences"]:
            ctx = self._require_csrf_ctx("write", json_post=True)
            if not ctx:
                return True
            data = self._json_body()
            channel = str(data.get("channel") or "").strip().lower()
            if channel not in ("email", "whatsapp", "outbox"):
                raise ValueError("channel harus email/whatsapp/outbox.")
            enabled = 1 if data.get("enabled", True) else 0
            with db() as conn:
                conn.execute(
                    "INSERT INTO notification_preferences(org_id, actor, channel, enabled, updated_at) VALUES (?,?,?,?,?) "
                    "ON CONFLICT(org_id, actor, channel) DO UPDATE SET enabled=excluded.enabled, updated_at=excluded.updated_at",
                    (ctx["org_id"], ctx["actor"], channel, enabled, now_iso()),
                )
                audit_append(
                    conn,
                    "notification.preference",
                    actor=ctx["actor"],
                    role=ctx["role"],
                    entity_type="preference",
                    entity_id=channel,
                    after={"enabled": bool(enabled)},
                    org_id=ctx["org_id"],
                )
                conn.commit()
            self._json({"channel": channel, "enabled": bool(enabled)})
            return True
        if parts == ["api", "org-profile"]:
            ctx = self._require_csrf_ctx("write", json_post=True)
            if not ctx:
                return True
            data = self._json_body()
            importer_type = str(data.get("importer_type") or "").strip()
            if importer_type not in ("", "API-U", "API-P", "not_required"):
                raise ValueError(
                    "importer_type harus API-U, API-P, not_required, atau kosong."
                )
            fields = {
                "importer_type": importer_type,
                "nib": str(data.get("nib") or "").strip()[:60],
                "business_activity": str(data.get("business_activity") or "").strip()[
                    :160
                ],
                "import_purpose": str(data.get("import_purpose") or "").strip()[:160],
                "verification_source": str(
                    data.get("verification_source") or ""
                ).strip()[:240],
            }
            verified = (
                bool(data.get("verified"))
                and bool(fields["verification_source"])
                and bool(importer_type)
            )
            verified_at = now_iso() if verified else ""
            with db() as conn:
                conn.execute(
                    "INSERT INTO org_profiles(org_id, importer_type, nib, business_activity, import_purpose, profile_verified_at, verification_source, updated_by, updated_at) "
                    "VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(org_id) DO UPDATE SET importer_type=excluded.importer_type, nib=excluded.nib, business_activity=excluded.business_activity, import_purpose=excluded.import_purpose, profile_verified_at=excluded.profile_verified_at, verification_source=excluded.verification_source, updated_by=excluded.updated_by, updated_at=excluded.updated_at",
                    (
                        ctx["org_id"],
                        fields["importer_type"],
                        fields["nib"],
                        fields["business_activity"],
                        fields["import_purpose"],
                        verified_at,
                        fields["verification_source"],
                        ctx["actor"],
                        now_iso(),
                    ),
                )
                audit_append(
                    conn,
                    "org_profile.update",
                    actor=ctx["actor"],
                    role=ctx["role"],
                    entity_type="org_profile",
                    entity_id=ctx["org_id"],
                    after=dict(fields, profile_verified_at=verified_at),
                    org_id=ctx["org_id"],
                )
                for sh in conn.execute(
                    "SELECT * FROM shipments WHERE org_id=?", (ctx["org_id"],)
                ).fetchall():
                    _apply_requirements(
                        conn, sh["id"], dict(sh), _get_rule(conn, sh["hs_code"])
                    )
                conn.commit()
                row = dict(
                    conn.execute(
                        "SELECT * FROM org_profiles WHERE org_id=?", (ctx["org_id"],)
                    ).fetchone()
                )
            self._json(row)
            return True
        if parts == ["api", "profile"]:
            ctx = self._require_csrf_ctx("write", json_post=True)
            if not ctx:
                return True
            data = self._json_body()
            fields = {
                "display_name": (str(data.get("display_name") or "").strip(), 120),
                "email": (str(data.get("email") or "").strip(), 200),
                "company": (str(data.get("company") or "").strip(), 160),
                "job_title": (str(data.get("job_title") or "").strip(), 120),
                "timezone": (str(data.get("timezone") or "").strip(), 64),
                "language": (str(data.get("language") or "id").strip(), 8),
            }
            for k, (v, limit) in fields.items():
                if len(v) > limit:
                    raise ValueError(f"{k} maksimal {limit} karakter.")
            values = {k: v for k, (v, _) in fields.items()}
            if values["language"] not in ("id", "en", "zh"):
                raise ValueError("language harus id/en/zh.")
            if values["email"] and (
                "@" not in values["email"] or " " in values["email"]
            ):
                raise ValueError("Format email tidak valid.")
            with db() as conn:
                old = conn.execute(
                    "SELECT * FROM user_profiles WHERE org_id=? AND actor=?",
                    (ctx["org_id"], ctx["actor"]),
                ).fetchone()
                before = dict(old) if old else None
                conn.execute(
                    "INSERT INTO user_profiles(org_id, actor, display_name, email, company, job_title, timezone, language, updated_at) "
                    "VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(org_id, actor) DO UPDATE SET "
                    "display_name=excluded.display_name, email=excluded.email, company=excluded.company, "
                    "job_title=excluded.job_title, timezone=excluded.timezone, language=excluded.language, updated_at=excluded.updated_at",
                    (
                        ctx["org_id"],
                        ctx["actor"],
                        values["display_name"],
                        values["email"],
                        values["company"],
                        values["job_title"],
                        values["timezone"],
                        values["language"],
                        now_iso(),
                    ),
                )
                audit_append(
                    conn,
                    "profile.update",
                    actor=ctx["actor"],
                    role=ctx["role"],
                    entity_type="user_profile",
                    entity_id=f"{ctx['org_id']}:{ctx['actor']}",
                    before=before,
                    after=values,
                    org_id=ctx["org_id"],
                )
                conn.commit()
                row = conn.execute(
                    "SELECT * FROM user_profiles WHERE org_id=? AND actor=?",
                    (ctx["org_id"], ctx["actor"]),
                ).fetchone()
            self._json({"profile": dict(row), "saved": True})
            return True
        if len(parts) == 3 and parts[1] == "comments":
            ctx = self._require_csrf_ctx("write", json_post=True)
            if not ctx:
                return True
            data = self._json_body()
            body = str(data.get("body") or "").strip()
            if not body or len(body) > 2000:
                raise ValueError("Isi komentar wajib (maks 2000 karakter).")
            with db() as conn:
                c = conn.execute(
                    "SELECT * FROM comments WHERE id=? AND org_id=?",
                    (int(parts[2]), ctx["org_id"]),
                ).fetchone()
                if not c or c["deleted_at"]:
                    raise KeyError("Komentar tidak ditemukan")
                conn.execute(
                    "UPDATE comments SET body=?, updated_at=? WHERE id=?",
                    (body, now_iso(), c["id"]),
                )
                audit_append(
                    conn,
                    "comment.edit",
                    actor=ctx["actor"],
                    role=ctx["role"],
                    entity_type="comment",
                    entity_id=c["id"],
                    before={"body": c["body"]},
                    after={"body": body},
                    org_id=ctx["org_id"],
                )
                conn.commit()
                row = dict(
                    conn.execute(
                        "SELECT * FROM comments WHERE id=?", (c["id"],)
                    ).fetchone()
                )
            self._json(row)
            return True
        return False

    def _feature_delete(self, parts):
        if len(parts) == 3 and parts[1] == "comments":
            ctx = self._require_csrf_ctx("write", json_post=False)
            if not ctx:
                return True
            with db() as conn:
                c = conn.execute(
                    "SELECT * FROM comments WHERE id=? AND org_id=?",
                    (int(parts[2]), ctx["org_id"]),
                ).fetchone()
                if not c:
                    raise KeyError("Komentar tidak ditemukan")
                conn.execute(
                    "UPDATE comments SET deleted_at=? WHERE id=?", (now_iso(), c["id"])
                )
                audit_append(
                    conn,
                    "comment.delete",
                    actor=ctx["actor"],
                    role=ctx["role"],
                    entity_type="comment",
                    entity_id=c["id"],
                    org_id=ctx["org_id"],
                )
                conn.commit()
            self._json({"id": int(parts[2]), "deleted": True})
            return True
        return False

    # ---------- static ----------
    def _static(self, path):
        clean_pages = {
            "/about": "about.html",
            "/help": "help.html",
            "/privacy": "privacy.html",
            "/terms": "terms.html",
            "/contact": "contact.html",
        }
        rel = (
            "index.html"
            if path in ("/", "")
            else clean_pages.get(path, path.lstrip("/"))
        )
        static_root = os.path.normpath(STATIC_DIR)
        full = os.path.normpath(os.path.join(static_root, rel))
        if full != static_root and not full.startswith(static_root + os.sep):
            return self._json({"error": "Forbidden"}, 403)
        if not os.path.isfile(full):
            if rel == "favicon.ico":
                full = os.path.join(STATIC_DIR, "favicon.svg")
            elif os.path.splitext(rel)[1]:
                self.send_response(404)
                self.send_header("Content-Type", "application/json")
                self._headers()
                self.end_headers()
                self.wfile.write(b'{"error":"Aset tidak ditemukan"}')
                return
            else:
                full = os.path.join(STATIC_DIR, "index.html")
        ctype = {
            ".html": "text/html; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".js": "application/javascript; charset=utf-8",
            ".svg": "image/svg+xml",
            ".json": "application/json; charset=utf-8",
            ".webmanifest": "application/manifest+json; charset=utf-8",
            ".txt": "text/plain; charset=utf-8",
            ".ico": "image/x-icon",
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".webp": "image/webp",
            ".woff2": "font/woff2",
            ".xml": "application/xml; charset=utf-8",
        }.get(os.path.splitext(full)[1].lower(), "application/octet-stream")
        with open(full, "rb") as fh:
            body = fh.read()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self._headers()
        self.end_headers()
        self.wfile.write(body)


def serve(port=8791, host=None):
    init_db()
    host = host or os.environ.get("BOXBRIDGE_HOST", "127.0.0.1")
    cert = os.environ.get("BOXBRIDGE_TLS_CERT")
    key = os.environ.get("BOXBRIDGE_TLS_KEY")
    if not SYNC_EXTRACT:
        threading.Thread(target=_ocr_worker_loop, daemon=True).start()
    if os.environ.get("BOXBRIDGE_NOTIFY_INPROCESS", "0") == "1":

        def _notify_loop():
            import notify_worker

            interval = max(5, int(os.environ.get("BOXBRIDGE_NOTIFY_INTERVAL", "30")))
            while True:
                try:
                    notify_worker.main(["--limit", "20"])
                except Exception as exc:  # pragma: no cover
                    log_event("error", "notify_worker_error", detail=str(exc)[:300])
                time.sleep(interval)

        threading.Thread(target=_notify_loop, daemon=True).start()
    httpd = ThreadingHTTPServer((host, port), Handler)
    httpd.metrics = {"requests": 0, "errors": 0, "seconds": 0.0}
    if cert and key:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        ctx.load_cert_chain(certfile=cert, keyfile=key)
        httpd.socket = ctx.wrap_socket(httpd.socket, server_side=True)
        print(
            f"Boxbridge MVP jalan di https://{host}:{port}  (DB: {DB_PATH}) (TLS aktif)"
        )
    else:
        print(f"Boxbridge MVP jalan di http://{host}:{port}  (DB: {DB_PATH})")
        if not os.environ.get("BOXBRIDGE_ENCRYPTION_KEY"):
            print(
                "WARNING: BOXBRIDGE_ENCRYPTION_KEY tidak diset - uploads tersimpan tanpa enkripsi."
            )
    if IS_PROD and DEMO_ENABLED:
        raise RuntimeError("Demo tidak boleh aktif di production.")
    if not _auth_configured() and not IS_PROD:
        print("WARNING: auth belum dikonfigurasi - mode development terbuka.")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


if __name__ == "__main__":
    serve(int(os.environ.get("BOXBRIDGE_PORT") or os.environ.get("PORT", "8791")))
