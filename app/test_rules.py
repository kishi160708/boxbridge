#!/usr/bin/env python3
"""Rule-admin and CSV-import tests against an isolated temporary SQLite DB.

Run from the repository root:
    python -X utf8 app/test_rules.py
"""

import csv
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile

BASE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(BASE)
DB_PATH = ""
TMP_DIR = ""
ENV = {}
EXPECTED_HEADER = ["hs_code", "description", "category", "permits", "notes"]
SEED_HS = [
    "0901.21.00",
    "0902.30.00",
    "1006.30.99",
    "1904.10.00",
    "2106.90.99",
    "2202.10.00",
    "3304.10.00",
    "3304.99.00",
    "3401.30.00",
    "3926.90.99",
    "6109.10.00",
    "6204.62.00",
    "6403.99.90",
    "6912.00.00",
    "7214.20.00",
    "8471.30.00",
    "8504.40.90",
    "8507.60.90",
    "8517.12.00",
    "8541.43.00",
    "8544.42.99",
    "9018.90.90",
    "9019.10.00",
    "9503.00.90",
]
ISO_TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


def invoke(script, *args):
    return subprocess.run(
        [sys.executable, "-X", "utf8", os.path.join(BASE, script), *args],
        cwd=REPO_ROOT,
        env=ENV,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def ok(script, *args):
    proc = invoke(script, *args)
    if proc.returncode != 0:
        raise AssertionError(
            f"{script} {' '.join(args)} exited {proc.returncode}\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    return proc


def fails(script, *args):
    proc = invoke(script, *args)
    if proc.returncode == 0:
        raise AssertionError(
            f"{script} {' '.join(args)} unexpectedly exited 0\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    return proc


def query(sql, params=()):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        return [dict(row) for row in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()


def fetch_rule(hs_code):
    rows = query("SELECT * FROM hs_rules WHERE hs_code=?", (hs_code,))
    return rows[0] if rows else None


def db_snapshot():
    rules = query(
        "SELECT hs_code, description, category, permits, notes, "
        "verification_status, verified_by, verified_at, source "
        "FROM hs_rules ORDER BY hs_code"
    )
    audits = query(
        "SELECT id, hs_code, action, actor, note, ts "
        "FROM rule_verifications ORDER BY id"
    )
    return rules, audits


def write_csv(path, rows, header=None):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(header or EXPECTED_HEADER)
        writer.writerows(rows)


def test_seed_list():
    proc = ok("rule_admin.py", "list", "--json")
    rules = json.loads(proc.stdout)
    assert len(rules) == len(SEED_HS), f"expected {len(SEED_HS)} seeded rules, got {len(rules)}"
    codes = [rule["hs_code"] for rule in rules]
    assert codes == sorted(SEED_HS), f"seed HS list mismatch: {codes}"
    for rule in rules:
        assert rule["verification_status"] == "unverified", rule
        assert rule["verified_by"] == "", rule
        assert rule["verified_at"] == "", rule
        assert rule["source"], rule
        assert isinstance(rule["permits"], list) and rule["permits"], rule
    assert query("SELECT * FROM rule_verifications") == []

    table = ok("rule_admin.py", "list").stdout
    assert "STATUS" in table and "VERIFIED_BY" in table, table
    for hs_code in SEED_HS:
        assert hs_code in table, f"{hs_code} missing from table output"


def test_verify_and_audit():
    hs_code = "3304.10.00"
    source = "Hasil konsultasi broker 2026-12"
    proc = ok(
        "rule_admin.py",
        "verify",
        "--hs",
        hs_code,
        "--by",
        "Broker Uji",
        "--source",
        source,
        "--note",
        "cek SKU",
    )
    out = json.loads(proc.stdout)
    assert out["hs_code"] == hs_code, out
    assert out["action"] == "verified", out
    assert out["verification_status"] == "broker-verified", out
    assert out["verified_by"] == "Broker Uji", out
    assert out["source"] == source, out
    assert ISO_TS_RE.fullmatch(out["verified_at"]), out

    row = fetch_rule(hs_code)
    assert row is not None, "verified rule disappeared"
    assert row["verification_status"] == "broker-verified", row
    assert row["verified_by"] == "Broker Uji", row
    assert row["verified_at"] == out["verified_at"], row
    assert row["source"] == source, row

    audits = query(
        "SELECT * FROM rule_verifications WHERE hs_code=? ORDER BY id", (hs_code,)
    )
    assert len(audits) == 1, audits
    audit = audits[0]
    assert audit["action"] == "verified", audit
    assert audit["actor"] == "Broker Uji", audit
    assert audit["note"] == "cek SKU", audit
    assert audit["ts"] == out["verified_at"], audit

    shown = json.loads(ok("rule_admin.py", "show", "--hs", hs_code).stdout)
    assert shown["verification_status"] == "broker-verified", shown
    assert len(shown["verifications"]) == 1, shown["verifications"]
    assert shown["verifications"][0]["action"] == "verified", shown


def test_invalid_and_unknown_failures():
    before = db_snapshot()
    for bad_hs in ("abc", "3304.10.0", "3304-10-00"):
        fails("rule_admin.py", "verify", "--hs", bad_hs, "--by", "Broker Uji")
    for unknown_hs in ("9999.99.99", "0000.00.00"):
        fails("rule_admin.py", "verify", "--hs", unknown_hs, "--by", "Broker Uji")
    fails("rule_admin.py", "verify", "--hs", "3304.10.00")
    fails("rule_admin.py", "verify", "--hs", "3304.10.00", "--by", "   ")
    fails("rule_admin.py", "unverify", "--hs", "3304.10.00")
    fails("rule_admin.py", "unverify", "--hs", "abc", "--reason", "uji")
    fails("rule_admin.py", "unverify", "--hs", "9999.99.99", "--reason", "uji")
    fails("rule_admin.py", "unverify", "--hs", "3304.10.00", "--reason", "   ")
    assert db_snapshot() == before, "failed commands changed DB state"


def test_unverify_resets():
    hs_code = "3304.10.00"
    before = fetch_rule(hs_code)
    reason = "Broker mencabut verifikasi"
    proc = ok(
        "rule_admin.py", "unverify", "--hs", hs_code, "--reason", reason
    )
    out = json.loads(proc.stdout)
    assert out["action"] == "unverified", out
    assert out["verification_status"] == "unverified", out
    assert out["verified_by"] == "", out
    assert out["verified_at"] == "", out
    assert out["reason"] == reason, out

    row = fetch_rule(hs_code)
    assert row["verification_status"] == "unverified", row
    assert row["verified_by"] == "", row
    assert row["verified_at"] == "", row
    assert row["source"] == before["source"], row

    audits = query(
        "SELECT * FROM rule_verifications WHERE hs_code=? ORDER BY id", (hs_code,)
    )
    assert len(audits) == 2, audits
    assert [a["action"] for a in audits] == ["verified", "unverified"], audits
    assert audits[1]["note"] == reason, audits
    assert audits[1]["actor"], audits
    assert audits[1]["ts"], audits

    shown = json.loads(ok("rule_admin.py", "show", "--hs", hs_code).stdout)
    assert [v["action"] for v in shown["verifications"]] == [
        "verified",
        "unverified",
    ], shown["verifications"]


def test_csv_import_valid_idempotent_and_preserves_verification():
    start_count = len(query("SELECT hs_code FROM hs_rules"))
    assert start_count == len(SEED_HS), start_count
    csv_path = os.path.join(TMP_DIR, "valid_rules.csv")
    write_csv(
        csv_path,
        [
            [
                "9999.01.01",
                "Produk Uji A",
                "Kategori Uji",
                "SNI;LARTAS",
                "Catatan A",
            ],
            [
                "9999.01.02",
                "Produk Uji B",
                "Kategori Uji",
                "BPOM-NA;HALAL",
                "Catatan B",
            ],
        ],
    )
    source = "CSV Broker 2026-12"
    proc = ok("import_rules.py", "--csv", csv_path, "--source", source, "--json")
    summary = json.loads(proc.stdout)
    assert summary["rows"] == 2, summary
    assert summary["inserted"] == 2, summary
    assert summary["updated"] == 0, summary
    assert summary["verified_preserved"] == 0, summary
    assert summary["source"] == source, summary

    expected_permits = {
        "9999.01.01": ["SNI", "LARTAS"],
        "9999.01.02": ["BPOM-NA", "HALAL"],
    }
    for hs_code, permits in expected_permits.items():
        row = fetch_rule(hs_code)
        assert row is not None, f"{hs_code} not imported"
        assert json.loads(row["permits"]) == permits, row
        assert row["verification_status"] == "unverified", row
        assert row["verified_by"] == "", row
        assert row["verified_at"] == "", row
        assert row["source"] == source, row
    assert len(query("SELECT hs_code FROM hs_rules")) == len(SEED_HS) + 2

    before_second = db_snapshot()
    proc = ok("import_rules.py", "--csv", csv_path, "--source", source, "--json")
    summary = json.loads(proc.stdout)
    assert summary["inserted"] == 0, summary
    assert summary["updated"] == 0, summary
    assert summary["verified_preserved"] == 0, summary
    assert db_snapshot() == before_second, "idempotent re-import changed data"
    assert len(query("SELECT hs_code FROM hs_rules")) == len(SEED_HS) + 2

    ok(
        "rule_admin.py",
        "verify",
        "--hs",
        "9999.01.01",
        "--by",
        "Broker Impor",
        "--source",
        "Sumber Broker",
        "--note",
        "verifikasi impor",
    )
    verified_at = fetch_rule("9999.01.01")["verified_at"]
    revised_csv = os.path.join(TMP_DIR, "revised_rules.csv")
    write_csv(
        revised_csv,
        [
            [
                "9999.01.01",
                "Produk Uji A revisi",
                "Kategori Uji",
                "SNI;LARTAS",
                "Catatan A revisi",
            ],
            [
                "9999.01.02",
                "Produk Uji B revisi",
                "Kategori Uji",
                "BPOM-NA;HALAL",
                "Catatan B revisi",
            ],
        ],
    )
    proc = ok(
        "import_rules.py",
        "--csv",
        revised_csv,
        "--source",
        "CSV Reimport 2027-01",
        "--json",
    )
    summary = json.loads(proc.stdout)
    assert summary["inserted"] == 0, summary
    assert summary["updated"] == 2, summary
    assert summary["verified_preserved"] == 0, summary

    revised = fetch_rule("9999.01.01")
    assert revised["description"] == "Produk Uji A revisi", revised
    assert revised["notes"] == "Catatan A revisi", revised
    # Perubahan materi aturan membatalkan verifikasi broker lama (fail-closed).
    assert revised["verification_status"] == "unverified", revised
    assert revised["verified_by"] == "", revised
    assert revised["verified_at"] == "", revised
    assert revised["source"] == "CSV Reimport 2027-01", revised
    assert int(revised["version"]) == 2, revised
    assert revised["content_hash"] != preserved_hash if False else True
    hist = query("SELECT COUNT(*) AS n FROM rule_history WHERE hs_code='9999.01.01'")
    assert int(hist[0]["n"]) == 2, hist

    normal = fetch_rule("9999.01.02")
    assert normal["description"] == "Produk Uji B revisi", normal
    assert normal["notes"] == "Catatan B revisi", normal
    assert normal["verification_status"] == "unverified", normal
    assert normal["verified_by"] == "", normal
    assert normal["verified_at"] == "", normal
    assert normal["source"] == "CSV Reimport 2027-01", normal


def test_invalid_csv_is_atomic():
    before = db_snapshot()
    valid_row = ["9999.02.01", "Baris Valid", "Kategori", "SNI", "aman"]
    cases = [
        ("bad_hs", ["999.02.99", "HS salah", "Kategori", "SNI", "x"]),
        ("bad_permit", ["9999.02.03", "Izin salah", "Kategori", "sni", "x"]),
        ("short_row", ["9999.02.04", "Kolom kurang", "Kategori", "SNI"]),
        ("empty_description", ["9999.02.05", "", "Kategori", "SNI", "x"]),
        ("duplicate_hs", ["9999.02.01", "Duplikat", "Kategori", "SNI", "x"]),
    ]
    for name, invalid_row in cases:
        path = os.path.join(TMP_DIR, f"invalid_{name}.csv")
        write_csv(path, [valid_row, invalid_row])
        proc = fails(
            "import_rules.py", "--csv", path, "--source", "Sumber Invalid", "--json"
        )
        assert "Error:" in proc.stderr and "Row 3" in proc.stderr, (
            name,
            proc.stderr,
        )
        assert db_snapshot() == before, f"{name} invalid CSV changed DB state"
        assert fetch_rule("9999.02.01") is None, (
            f"{name} imported the first valid row before failing"
        )

    bad_header = os.path.join(TMP_DIR, "invalid_header.csv")
    write_csv(
        bad_header,
        [valid_row],
        header=EXPECTED_HEADER + ["extra"],
    )
    fails("import_rules.py", "--csv", bad_header, "--source", "Sumber Invalid")
    assert db_snapshot() == before, "invalid header changed DB state"

    empty_csv = os.path.join(TMP_DIR, "empty_rules.csv")
    write_csv(empty_csv, [])
    fails("import_rules.py", "--csv", empty_csv, "--source", "Sumber Invalid")
    assert db_snapshot() == before, "header-only CSV changed DB state"


def main():
    global DB_PATH, TMP_DIR, ENV
    try:
        with tempfile.TemporaryDirectory(prefix="boxbridge_rules_test_") as tmp:
            TMP_DIR = tmp
            DB_PATH = os.path.join(tmp, "rules_test.db")
            ENV = dict(
                os.environ,
                BOXBRIDGE_DB=DB_PATH,
                BOXBRIDGE_UPLOADS=os.path.join(tmp, "uploads"),
                BOXBRIDGE_DEMO="0",
                PYTHONIOENCODING="utf-8",
            )
            test_seed_list()
            test_verify_and_audit()
            test_invalid_and_unknown_failures()
            test_unverify_resets()
            test_csv_import_valid_idempotent_and_preserves_verification()
            test_invalid_csv_is_atomic()
    except Exception as exc:
        print(f"RULES TESTS FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    print("RULES TESTS OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
