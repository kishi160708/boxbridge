#!/usr/bin/env python3
"""Import HS rules from a validated CSV file into Boxbridge SQLite.

Usage:
    python app/import_rules.py --csv rules.csv --source "Dokumen broker 2026-12" [--status unverified|reference] [--json]

CSV header: hs_code,description,category,permits,notes
`permits` is semicolon-separated uppercase permit codes, e.g. BPOM-NA;HALAL.

All rows are validated in memory before the database is touched, then applied in
one transaction. Import can never set verification_status='broker-verified' and
preserves existing broker verification metadata on conflict.
"""

import argparse
import csv
import json
import os
import re
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
if BASE not in sys.path:
    sys.path.insert(0, BASE)

import server  # noqa: E402

EXPECTED_FIELDS = ["hs_code", "description", "category", "permits", "notes"]
HS_RE = re.compile(r"^\d{4}\.\d{2}\.\d{2}$")
PERMIT_RE = re.compile(r"^[A-Z0-9_-]+$")
ALLOWED_STATUSES = ("unverified", "reference")


class CliError(Exception):
    """Expected command-line or validation failure."""


def cell(row, key):
    value = row.get(key)
    return "" if value is None else str(value).strip()


def parse_csv(path):
    if not os.path.isfile(path):
        raise CliError(f"CSV file not found: {path}")
    rows = []
    seen_hs = set()
    try:
        with open(path, "r", encoding="utf-8-sig", newline="") as fh:
            reader = csv.reader(fh)
            try:
                try:
                    raw_headers = next(reader)
                except StopIteration:
                    raise CliError(f"CSV file is empty: {path}")
                headers = [h.strip() for h in raw_headers]
                if not headers or not any(headers):
                    raise CliError(f"CSV file is empty: {path}")
                if len(headers) != len(EXPECTED_FIELDS) or set(headers) != set(
                    EXPECTED_FIELDS
                ):
                    raise CliError(
                        "Invalid CSV header: expected "
                        + ",".join(EXPECTED_FIELDS)
                        + "; got "
                        + ",".join(raw_headers)
                    )
                for row_num, raw_row in enumerate(reader, start=2):
                    if not raw_row:
                        continue
                    if len(raw_row) != len(headers):
                        raise CliError(
                            f"Row {row_num}: expected {len(headers)} columns, "
                            f"got {len(raw_row)}"
                        )
                    raw_row = dict(zip(headers, raw_row))
                    hs_code = cell(raw_row, "hs_code")
                    if not HS_RE.fullmatch(hs_code):
                        raise CliError(
                            f"Row {row_num}: invalid hs_code {hs_code!r}; "
                            "expected 8 digits in 1234.56.78 format"
                        )
                    if hs_code in seen_hs:
                        raise CliError(
                            f"Row {row_num}: duplicate hs_code {hs_code!r} in CSV"
                        )
                    seen_hs.add(hs_code)
                    description = cell(raw_row, "description")
                    if not description:
                        raise CliError(f"Row {row_num}: description must not be empty")
                    category = cell(raw_row, "category")
                    if not category:
                        raise CliError(f"Row {row_num}: category must not be empty")
                    raw_permits = cell(raw_row, "permits")
                    if not raw_permits:
                        raise CliError(f"Row {row_num}: permits must not be empty")
                    permits = []
                    for part in raw_permits.split(";"):
                        code = part.strip()
                        if not code:
                            raise CliError(
                                f"Row {row_num}: permits contains an empty permit code"
                            )
                        if not PERMIT_RE.fullmatch(code):
                            raise CliError(
                                f"Row {row_num}: invalid permit code {part!r}; "
                                "use uppercase A-Z, 0-9, '_' or '-'"
                            )
                        permits.append(code)
                        if code not in server.PERMIT_REGISTRY:
                            raise CliError(
                                f"Row {row_num}: permit code {code!r} tidak ada di registry izin."
                            )
                    rows.append(
                        {
                            "hs_code": hs_code,
                            "description": description,
                            "category": category,
                            "permits": permits,
                            "notes": cell(raw_row, "notes"),
                        }
                    )
            except csv.Error as exc:
                raise CliError(f"Malformed CSV near row {reader.line_num}: {exc}")
    except UnicodeDecodeError as exc:
        raise CliError(f"CSV file is not valid UTF-8: {path} ({exc})")
    except OSError as exc:
        raise CliError(f"Cannot read CSV file {path}: {exc}")
    if not rows:
        raise CliError(f"CSV file has no data rows: {path}")
    return rows


def prepare_db():
    db_path = getattr(server, "DB_PATH", "")
    if db_path and db_path != ":memory:":
        parent = os.path.dirname(os.path.abspath(db_path))
        if parent:
            os.makedirs(parent, exist_ok=True)
    server.init_db()
    return server.db()


def apply_rows(rows, source, explicit_status):
    conn = prepare_db()
    inserted = 0
    updated = 0
    preserved = 0
    reset = 0
    insert_status = explicit_status or "unverified"
    try:
        conn.execute("BEGIN IMMEDIATE")
        for row in rows:
            hs = row["hs_code"]
            permits_json = json.dumps(row["permits"], ensure_ascii=False)
            new_hash = server._rule_content_hash(
                {
                    "hs_code": hs,
                    "description": row["description"],
                    "category": row["category"],
                    "permits": permits_json,
                    "notes": row["notes"],
                }
            )
            existing = conn.execute(
                "SELECT * FROM hs_rules WHERE hs_code=?",
                (hs,),
            ).fetchone()
            if existing is None:
                version = 1
                snap = dict(row, permits=row["permits"])
                conn.execute(
                    "INSERT INTO hs_rules(hs_code, description, category, permits, "
                    "notes, verification_status, verified_by, verified_at, source, "
                    "version, content_hash, effective_from) "
                    "VALUES (?,?,?,?,?,?, '', '', ?, ?, ?, ?)",
                    (
                        hs,
                        row["description"],
                        row["category"],
                        permits_json,
                        row["notes"],
                        insert_status,
                        source,
                        version,
                        new_hash,
                        server.now_iso(),
                    ),
                )
                conn.execute(
                    "INSERT INTO rule_history(hs_code, version, content_hash, snapshot_json, changed_by, change_reason, changed_at) "
                    "VALUES (?,?,?,?,?,?,?)",
                    (
                        hs,
                        version,
                        new_hash,
                        json.dumps(snap, ensure_ascii=False),
                        source,
                        "import",
                        server.now_iso(),
                    ),
                )
                inserted += 1
            else:
                old_hash = existing["content_hash"] or server._rule_content_hash(
                    dict(existing)
                )
                current_status = existing["verification_status"] or "unverified"
                if old_hash == new_hash:
                    # Materi aturan identik: idempotent, metadata verifikasi tetap.
                    if current_status == "broker-verified":
                        preserved += 1
                    continue
                # Materi berubah: verifikasi broker lama tidak boleh terbawa.
                was_verified = current_status == "broker-verified"
                status = (
                    explicit_status if explicit_status is not None else "unverified"
                )
                version = int(existing["version"] or 1) + 1
                conn.execute(
                    "UPDATE hs_rules SET description=?, category=?, permits=?, "
                    "notes=?, verification_status=?, verified_by='', verified_at='', "
                    "source=?, version=?, content_hash=?, effective_from=? WHERE hs_code=?",
                    (
                        row["description"],
                        row["category"],
                        permits_json,
                        row["notes"],
                        status,
                        source,
                        version,
                        new_hash,
                        server.now_iso(),
                        hs,
                    ),
                )
                snap = dict(row, permits=row["permits"])
                conn.execute(
                    "INSERT INTO rule_history(hs_code, version, content_hash, snapshot_json, changed_by, change_reason, changed_at) "
                    "VALUES (?,?,?,?,?,?,?)",
                    (
                        hs,
                        version,
                        new_hash,
                        json.dumps(snap, ensure_ascii=False),
                        source,
                        "material change",
                        server.now_iso(),
                    ),
                )
                if was_verified:
                    reset += 1
                    conn.execute(
                        "INSERT INTO rule_verifications(hs_code, action, actor, note, ts) "
                        "VALUES (?, 'reset', ?, ?, ?)",
                        (
                            hs,
                            source,
                            "Materi aturan berubah - verifikasi broker di-reset",
                            server.now_iso(),
                        ),
                    )
                updated += 1
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return inserted, updated, preserved


def build_parser():
    parser = argparse.ArgumentParser(
        prog="import_rules.py",
        description="Validate and import Boxbridge HS rules from CSV.",
    )
    parser.add_argument("--csv", required=True, help="Path to the source CSV file.")
    parser.add_argument(
        "--source", required=True, help="Rule source recorded in hs_rules."
    )
    parser.add_argument(
        "--status",
        choices=ALLOWED_STATUSES,
        default=None,
        help="Status for inserted/non-verified rows (default: unverified).",
    )
    parser.add_argument("--json", action="store_true", help="Print a JSON summary.")
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        source = (args.source or "").strip()
        if not source:
            raise CliError("--source must be non-empty")
        rows = parse_csv(args.csv)
        inserted, updated, preserved = apply_rows(rows, source, args.status)
    except CliError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    summary = {
        "csv": os.path.abspath(args.csv),
        "source": source,
        "status": args.status or "unverified",
        "rows": len(rows),
        "inserted": inserted,
        "updated": updated,
        "verified_preserved": preserved,
    }
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print(
            f"Imported {len(rows)} rule(s): {inserted} inserted, {updated} updated, "
            f"{preserved} broker-verified preserved (source: {source})"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
