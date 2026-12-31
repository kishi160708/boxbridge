#!/usr/bin/env python3
"""Worker notifikasi Boxbridge (outbox file, tanpa token/dokumen sensitif).

Usage:
  python -X utf8 app/notify_worker.py --outbox notifications.outbox.jsonl [--db path] [--limit 50]

Status di DB: pending -> sent (atau failed bila penulisan outbox gagal).
Dedup dicegah oleh UNIQUE(dedup_key) di tabel notifications.
"""

import argparse
import json
import os
import sys
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
if BASE not in sys.path:
    sys.path.insert(0, BASE)
import server  # noqa: E402


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--db",
        default=os.environ.get("BOXBRIDGE_DB", os.path.join(BASE, "boxbridge.db")),
    )
    ap.add_argument(
        "--outbox", default=os.path.join(BASE, "..", "notifications.outbox.jsonl")
    )
    ap.add_argument("--limit", type=int, default=50)
    args = ap.parse_args(argv)
    server.DB_PATH = args.db
    server.init_db()
    conn = server.db()
    try:
        # Lengkapi shipment_ref ringan tanpa membocorkan token.
        rows = conn.execute(
            "SELECT id, shipment_id FROM notifications WHERE status='pending' ORDER BY id LIMIT ?",
            (args.limit,),
        ).fetchall()
        sent, failed = 0, 0
        for row in rows:
            s = conn.execute(
                "SELECT ref FROM shipments WHERE id=?", (row["shipment_id"],)
            ).fetchone()
            n = conn.execute(
                "SELECT * FROM notifications WHERE id=?", (row["id"],)
            ).fetchone()
            payload = {
                "id": n["id"],
                "shipment_ref": s["ref"] if s else "",
                "kind": n["kind"],
                "recipient": n["recipient"],
                "subject": n["subject"],
                "body": n["body"],
                "created_at": n["created_at"],
            }
            try:
                os.makedirs(
                    os.path.dirname(os.path.abspath(args.outbox)), exist_ok=True
                )
                with open(args.outbox, "a", encoding="utf-8") as fh:
                    fh.write(json.dumps(payload, ensure_ascii=False) + "\n")
                conn.execute(
                    "UPDATE notifications SET status='sent', attempts=attempts+1, sent_at=?, error='' WHERE id=?",
                    (now_iso(), row["id"]),
                )
                sent += 1
            except OSError as exc:
                conn.execute(
                    "UPDATE notifications SET status='failed', attempts=attempts+1, error=? WHERE id=?",
                    (str(exc)[:200], row["id"]),
                )
                failed += 1
        conn.commit()
    finally:
        conn.close()
    print(f"NOTIFY OK sent={sent} failed={failed}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
