#!/usr/bin/env python3
"""Backup SQLite Boxbridge dengan sqlite3 online backup API (aman saat server jalan).

Usage:
    python -X utf8 app/backup_db.py --out backup/boxbridge-YYYYMMDD.db [--db path]
Restore:
    hentikan server, salin file backup ke BOXBRIDGE_DB, jalankan `pragma integrity_check`.
"""

import argparse
import os
import sqlite3
import sys
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))


def backup(db_path, out_path):
    if not os.path.isfile(db_path):
        raise SystemExit(f"DB tidak ditemukan: {db_path}")
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    src = sqlite3.connect(db_path, timeout=30)
    dst = sqlite3.connect(out_path)
    try:
        with dst:
            src.backup(dst)
        ok = dst.execute("PRAGMA integrity_check").fetchone()[0]
        if ok != "ok":
            raise RuntimeError(f"integrity_check gagal: {ok}")
        tables = [
            r[0]
            for r in dst.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
            )
        ]
    finally:
        dst.close()
        src.close()
    return tables


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--db",
        default=os.environ.get("BOXBRIDGE_DB", os.path.join(BASE, "boxbridge.db")),
    )
    ap.add_argument("--out", default="")
    args = ap.parse_args(argv)
    out = args.out or os.path.join(
        BASE,
        "..",
        "backup",
        f"boxbridge-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.db",
    )
    tables = backup(args.db, out)
    print(f"BACKUP OK {os.path.abspath(out)} tables={len(tables)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
