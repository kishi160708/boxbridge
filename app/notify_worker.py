#!/usr/bin/env python3
"""Worker notifikasi Boxbridge: outbox JSONL (default), SMTP email, atau WhatsApp Cloud API.

Usage:
  python -X utf8 app/notify_worker.py --outbox notifications.outbox.jsonl [--db path] [--limit 50]
  BOXBRIDGE_NOTIFY_CHANNEL=email python -X utf8 app/notify_worker.py
  BOXBRIDGE_NOTIFY_CHANNEL=whatsapp python -X utf8 app/notify_worker.py

Channel `auto` memilih email/WhatsApp bila kredensial tersedia, jika tidak jatuh ke outbox.
Status di DB: pending -> sent (atau failed bila pengiriman gagal). Tidak ada token/dokumen sensitif di payload.
"""

import argparse
import json
import os
import smtplib
import ssl
import sys
import urllib.request
from datetime import datetime, timezone
from email.message import EmailMessage

BASE = os.path.dirname(os.path.abspath(__file__))
if BASE not in sys.path:
    sys.path.insert(0, BASE)
import server  # noqa: E402


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def send_outbox(payload, args):
    os.makedirs(os.path.dirname(os.path.abspath(args.outbox)), exist_ok=True)
    with open(args.outbox, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(payload, ensure_ascii=False) + "\n")


def send_email(n):
    host = os.environ.get("BOXBRIDGE_SMTP_HOST", "").strip()
    sender = os.environ.get("BOXBRIDGE_SMTP_FROM", "").strip()
    recipient = (n["recipient"] or "").strip()
    if not host or not sender:
        raise RuntimeError("SMTP belum dikonfigurasi (BOXBRIDGE_SMTP_HOST/FROM)")
    if "@" not in recipient:
        raise RuntimeError("Recipient email tidak valid")
    port = int(os.environ.get("BOXBRIDGE_SMTP_PORT", "587"))
    user = os.environ.get("BOXBRIDGE_SMTP_USER", "")
    password = os.environ.get("BOXBRIDGE_SMTP_PASSWORD", "")
    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = recipient
    msg["Subject"] = n["subject"] or "Boxbridge notification"
    msg.set_content(n["body"] or "")
    ctx = ssl.create_default_context()
    if port == 465:
        with smtplib.SMTP_SSL(host, port, timeout=15, context=ctx) as smtp:
            if user:
                smtp.login(user, password)
            smtp.send_message(msg)
    else:
        with smtplib.SMTP(host, port, timeout=15) as smtp:
            if os.environ.get("BOXBRIDGE_SMTP_TLS", "1") == "1":
                smtp.starttls(context=ctx)
            if user:
                smtp.login(user, password)
            smtp.send_message(msg)


def send_whatsapp(n):
    token = os.environ.get("BOXBRIDGE_WHATSAPP_TOKEN", "").strip()
    phone_id = os.environ.get("BOXBRIDGE_WHATSAPP_PHONE_ID", "").strip()
    recipient = (n["recipient"] or "").strip()
    if not token or not phone_id:
        raise RuntimeError(
            "WhatsApp belum dikonfigurasi (BOXBRIDGE_WHATSAPP_TOKEN/PHONE_ID)"
        )
    if not recipient:
        raise RuntimeError("Recipient WhatsApp kosong")
    body = json.dumps(
        {
            "messaging_product": "whatsapp",
            "to": recipient,
            "type": "text",
            "text": {"body": f"{n['subject']}\n{n['body']}"},
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        f"https://graph.facebook.com/v20.0/{phone_id}/messages",
        data=body,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        resp.read()


def choose_channel(n, requested):
    if requested != "auto":
        return requested
    if os.environ.get("BOXBRIDGE_SMTP_HOST") and "@" in (n["recipient"] or ""):
        return "email"
    if os.environ.get("BOXBRIDGE_WHATSAPP_TOKEN") and os.environ.get(
        "BOXBRIDGE_WHATSAPP_PHONE_ID"
    ):
        return "whatsapp"
    return "outbox"


def deliver(n, payload, args):
    channel = choose_channel(n, args.channel)
    if channel == "outbox":
        send_outbox(payload, args)
    elif channel == "email":
        send_email(n)
    elif channel == "whatsapp":
        send_whatsapp(n)
    else:
        raise RuntimeError(f"Channel tidak dikenal: {channel}")
    return channel


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--db",
        default=os.environ.get("BOXBRIDGE_DB", os.path.join(BASE, "boxbridge.db")),
    )
    ap.add_argument(
        "--outbox",
        default=os.environ.get(
            "BOXBRIDGE_OUTBOX_FILE",
            os.path.join(BASE, "..", "notifications.outbox.jsonl"),
        ),
    )
    ap.add_argument(
        "--channel", default=os.environ.get("BOXBRIDGE_NOTIFY_CHANNEL", "outbox")
    )
    ap.add_argument("--limit", type=int, default=50)
    args = ap.parse_args(argv)
    server.DB_PATH = args.db
    server.init_db()
    conn = server.db()
    try:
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
                channel = deliver(n, payload, args)
                conn.execute(
                    "UPDATE notifications SET status='sent', attempts=attempts+1, sent_at=?, error=? WHERE id=?",
                    (now_iso(), f"channel={channel}", row["id"]),
                )
                sent += 1
            except Exception as exc:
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
