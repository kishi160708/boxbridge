#!/usr/bin/env python3
"""Admin CLI for Boxbridge HS rule verification.

Run from anywhere:
    python app/rule_admin.py list [--json]
    python app/rule_admin.py show --hs 3304.10.00
    python app/rule_admin.py verify --hs 3304.10.00 --by "Broker Name" [--source TEXT] [--note TEXT]
    python app/rule_admin.py unverify --hs 3304.10.00 --reason TEXT
"""

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
if BASE not in sys.path:
    sys.path.insert(0, BASE)

import server  # noqa: E402

HS_RE = re.compile(r"^\d{4}\.\d{2}\.\d{2}$")
AUDIT_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS rule_verifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    hs_code TEXT NOT NULL,
    action TEXT NOT NULL CHECK (action IN ('verified', 'unverified')),
    actor TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT '',
    ts TEXT NOT NULL
)
"""


class CliError(Exception):
    """Expected command-line or validation failure."""


def utc_now_iso():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace(
        "+00:00", "Z"
    )


def validate_hs(value):
    hs = (value or "").strip()
    if not HS_RE.fullmatch(hs):
        raise CliError(
            f"Invalid HS code {value!r}: expected 8-digit dotted format like 3304.10.00"
        )
    return hs


def prepare_db():
    """Call server.init_db() (creating/seeding the DB if absent) and open a connection."""
    db_path = getattr(server, "DB_PATH", "")
    if db_path and db_path != ":memory:":
        parent = os.path.dirname(os.path.abspath(db_path))
        if parent:
            os.makedirs(parent, exist_ok=True)
    server.init_db()
    conn = server.db()
    try:
        conn.execute(AUDIT_TABLE_SQL)
        conn.commit()
    except Exception:
        conn.close()
        raise
    return conn


def parse_permits(raw):
    try:
        return json.loads(raw) if raw else []
    except (TypeError, ValueError):
        return raw or ""


def rule_to_dict(row):
    data = dict(row)
    data["permits"] = parse_permits(data.get("permits"))
    for key in ("notes", "verified_by", "verified_at", "source"):
        if data.get(key) is None:
            data[key] = ""
    if not data.get("verification_status"):
        data["verification_status"] = "unverified"
    return data


def fetch_rule(conn, hs):
    row = conn.execute("SELECT * FROM hs_rules WHERE hs_code=?", (hs,)).fetchone()
    if row is None:
        raise CliError(f"HS code {hs} not found in hs_rules")
    return row


def print_json(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def print_table(rules):
    columns = [
        ("hs_code", "HS_CODE"),
        ("verification_status", "STATUS"),
        ("verified_by", "VERIFIED_BY"),
        ("verified_at", "VERIFIED_AT"),
        ("category", "CATEGORY"),
        ("source", "SOURCE"),
        ("description", "DESCRIPTION"),
    ]
    rows = [[str(rule.get(key, "") or "") for key, _ in columns] for rule in rules]
    widths = [
        max([len(label)] + [len(row[i]) for row in rows])
        for i, (_, label) in enumerate(columns)
    ]
    header = "  ".join(label.ljust(widths[i]) for i, (_, label) in enumerate(columns))
    print(header)
    print("  ".join("-" * w for w in widths))
    for row in rows:
        print("  ".join(cell.ljust(widths[i]) for i, cell in enumerate(row)))


def cmd_list(args):
    conn = prepare_db()
    try:
        rows = conn.execute("SELECT * FROM hs_rules ORDER BY hs_code").fetchall()
    finally:
        conn.close()
    rules = [rule_to_dict(r) for r in rows]
    if args.json:
        print_json(rules)
    else:
        print_table(rules)


def cmd_show(args):
    hs = validate_hs(args.hs)
    conn = prepare_db()
    try:
        rule = rule_to_dict(fetch_rule(conn, hs))
        history = [
            dict(r)
            for r in conn.execute(
                "SELECT id, hs_code, action, actor, note, ts "
                "FROM rule_verifications WHERE hs_code=? ORDER BY id",
                (hs,),
            ).fetchall()
        ]
    finally:
        conn.close()
    rule["verifications"] = history
    print_json(rule)


def cmd_verify(args):
    hs = validate_hs(args.hs)
    by = (args.by or "").strip()
    if not by:
        raise CliError("--by must be a non-empty broker name")
    note = (args.note or "").strip()
    provided_source = (args.source or "").strip() if args.source is not None else ""
    ts = utc_now_iso()
    conn = prepare_db()
    try:
        row = fetch_rule(conn, hs)
        source = provided_source or (row["source"] or "")
        try:
            conn.execute(
                "UPDATE hs_rules SET verification_status='broker-verified', "
                "verified_by=?, verified_at=?, source=? WHERE hs_code=?",
                (by, ts, source, hs),
            )
            conn.execute(
                "INSERT INTO rule_verifications(hs_code, action, actor, note, ts) "
                "VALUES (?, 'verified', ?, ?, ?)",
                (hs, by, note, ts),
            )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
    finally:
        conn.close()
    print_json(
        {
            "hs_code": hs,
            "action": "verified",
            "verification_status": "broker-verified",
            "verified_by": by,
            "verified_at": ts,
            "source": source,
            "note": note,
        }
    )


def cmd_unverify(args):
    hs = validate_hs(args.hs)
    reason = (args.reason or "").strip()
    if not reason:
        raise CliError("--reason must be non-empty")
    actor = "cli"
    ts = utc_now_iso()
    conn = prepare_db()
    try:
        row = fetch_rule(conn, hs)
        source = row["source"] or ""
        try:
            conn.execute(
                "UPDATE hs_rules SET verification_status='unverified', "
                "verified_by='', verified_at='' WHERE hs_code=?",
                (hs,),
            )
            conn.execute(
                "INSERT INTO rule_verifications(hs_code, action, actor, note, ts) "
                "VALUES (?, 'unverified', ?, ?, ?)",
                (hs, actor, reason, ts),
            )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
    finally:
        conn.close()
    print_json(
        {
            "hs_code": hs,
            "action": "unverified",
            "verification_status": "unverified",
            "verified_by": "",
            "verified_at": "",
            "source": source,
            "reason": reason,
            "note": reason,
        }
    )


def build_parser():
    parser = argparse.ArgumentParser(
        prog="rule_admin.py", description="Manage and audit Boxbridge HS rule verification."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_list = sub.add_parser("list", help="List HS rules as a table or JSON array.")
    p_list.add_argument("--json", action="store_true", help="Print a JSON array.")
    p_list.set_defaults(func=cmd_list)

    p_show = sub.add_parser("show", help="Show one HS rule and its verification history.")
    p_show.add_argument("--hs", required=True, help="HS code in 1234.56.78 format.")
    p_show.set_defaults(func=cmd_show)

    p_verify = sub.add_parser("verify", help="Mark an HS rule as broker-verified.")
    p_verify.add_argument("--hs", required=True, help="HS code in 1234.56.78 format.")
    p_verify.add_argument("--by", required=True, help="Broker/PPJK name (must be non-empty).")
    p_verify.add_argument("--source", default=None, help="Optional source override.")
    p_verify.add_argument("--note", default="", help="Optional audit note.")
    p_verify.set_defaults(func=cmd_verify)

    p_unverify = sub.add_parser("unverify", help="Reset an HS rule to unverified.")
    p_unverify.add_argument("--hs", required=True, help="HS code in 1234.56.78 format.")
    p_unverify.add_argument("--reason", required=True, help="Reason for removing verification.")
    p_unverify.set_defaults(func=cmd_unverify)
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        args.func(args)
    except CliError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
