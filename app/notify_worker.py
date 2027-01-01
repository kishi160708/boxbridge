#!/usr/bin/env python3
"""Worker notifikasi Boxbridge: outbox JSONL (default), SMTP email, atau WhatsApp Cloud API.

Status: pending -> processing (lease) -> sent | failed (backoff) | dead_letter.
Dedup under concurrent workers via BEGIN IMMEDIATE claim + locked_until.
Usage:
  python -X utf8 app/notify_worker.py --outbox notifications.outbox.jsonl [--db path] [--limit 50]
"""

import argparse
import json
import os
import secrets
import smtplib
import ssl
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

BASE = os.path.dirname(os.path.abspath(__file__))
if BASE not in sys.path:
    sys.path.insert(0, BASE)
import server  # noqa: E402


def now_iso(dt=None):
    return (dt or datetime.now(timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ")


def send_outbox(payload, args):
    os.makedirs(os.path.dirname(os.path.abspath(args.outbox)), exist_ok=True)
    with open(args.outbox, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(payload, ensure_ascii=False) + "\n")
    return ""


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
            res = smtp.send_message(msg)
    else:
        with smtplib.SMTP(host, port, timeout=15) as smtp:
            if os.environ.get("BOXBRIDGE_SMTP_TLS", "1") == "1":
                smtp.starttls(context=ctx)
            if user:
                smtp.login(user, password)
            res = smtp.send_message(msg)
    return json.dumps(res, default=str) if res else "{}"


def send_email_https(n):
    url = os.environ.get("BOXBRIDGE_EMAIL_API_URL", "").strip()
    api_key = os.environ.get("BOXBRIDGE_EMAIL_API_KEY", "").strip()
    sender = (
        os.environ.get("BOXBRIDGE_EMAIL_FROM", "").strip()
        or os.environ.get("BOXBRIDGE_SMTP_FROM", "").strip()
    )
    recipient = (n["recipient"] or "").strip()
    if not url or not url.startswith("https://") or not api_key or not sender:
        raise RuntimeError(
            "Email HTTPS API belum dikonfigurasi (BOXBRIDGE_EMAIL_API_URL https, BOXBRIDGE_EMAIL_API_KEY, BOXBRIDGE_EMAIL_FROM)"
        )
    if "@" not in recipient:
        raise RuntimeError("Recipient email tidak valid")
    body = json.dumps(
        {
            "from": sender,
            "to": recipient,
            "subject": n["subject"] or "Boxbridge notification",
            "text": n["body"] or "",
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:  # nosec B310 - URL dari env wajib https
        raw = resp.read().decode("utf-8", "replace")
    try:
        parsed = json.loads(raw)
        msg_id = parsed.get("id") or parsed.get("message_id") or ""
    except (ValueError, AttributeError):
        msg_id = ""
    return json.dumps({"message_id": msg_id, "response": raw[:800]})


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
    if os.environ.get("BOXBRIDGE_WHATSAPP_OPT_IN", "1") != "1":
        raise RuntimeError("Recipient belum opt-in WhatsApp")
    version = os.environ.get("BOXBRIDGE_META_GRAPH_VERSION", "v26.0").strip() or "v26.0"
    template = os.environ.get("BOXBRIDGE_WHATSAPP_TEMPLATE", "").strip()
    if template:
        body_obj = {
            "messaging_product": "whatsapp",
            "to": recipient,
            "type": "template",
            "template": {
                "name": template,
                "language": {
                    "code": os.environ.get("BOXBRIDGE_WHATSAPP_TEMPLATE_LANG", "id")
                },
                "components": [
                    {
                        "type": "body",
                        "parameters": [
                            {"type": "text", "text": (n["subject"] or "")[:200]},
                            {"type": "text", "text": (n["body"] or "")[:500]},
                        ],
                    }
                ],
            },
        }
    else:
        body_obj = {
            "messaging_product": "whatsapp",
            "to": recipient,
            "type": "text",
            "text": {"body": f"{n['subject']}\n{n['body']}"},
        }
    body = json.dumps(body_obj).encode("utf-8")
    req = urllib.request.Request(
        f"https://graph.facebook.com/{version}/{phone_id}/messages",
        data=body,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:  # nosec B310 - URL https Graph API konstan
        raw = resp.read().decode("utf-8", "replace")
    try:
        parsed = json.loads(raw)
        msg_id = ((parsed.get("messages") or [{}])[0] or {}).get("id", "")
    except ValueError:
        msg_id = ""
    return json.dumps({"message_id": msg_id, "response": raw[:800]})


def choose_channel(n, requested):
    if requested != "auto":
        return requested
    if os.environ.get("BOXBRIDGE_EMAIL_API_URL") and "@" in (n["recipient"] or ""):
        return "email_https"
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
        raw = send_outbox(payload, args)
    elif channel == "email":
        raw = send_email(n)
    elif channel == "email_https":
        raw = send_email_https(n)
    elif channel == "whatsapp":
        raw = send_whatsapp(n)
    else:
        raise RuntimeError(f"Channel tidak dikenal: {channel}")
    return channel, raw or ""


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
    ap.add_argument(
        "--max-attempts",
        type=int,
        default=int(os.environ.get("BOXBRIDGE_NOTIFY_MAX_ATTEMPTS", "5")),
    )
    ap.add_argument("--worker-id", default=f"worker-{os.getpid()}")
    args = ap.parse_args(argv)
    server.DB_PATH = args.db
    server.init_db()
    conn = server.db()
    sent = failed = dead = 0
    try:
        lease_until = now_iso(datetime.now(timezone.utc) + timedelta(seconds=60))
        now = now_iso()
        conn.execute("BEGIN IMMEDIATE")
        rows = conn.execute(
            "SELECT id, shipment_id FROM notifications "
            "WHERE (status='pending' OR (status='failed' AND attempts<?)) "
            "AND (next_attempt_at='' OR next_attempt_at<=?) "
            "AND (locked_until='' OR locked_until<?) "
            "ORDER BY id LIMIT ?",
            (args.max_attempts, now, now, args.limit),
        ).fetchall()
        for row in rows:
            conn.execute(
                "UPDATE notifications SET status='processing', worker_id=?, locked_until=? WHERE id=?",
                (args.worker_id, lease_until, row["id"]),
            )
        conn.commit()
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
                channel, raw = deliver(n, payload, args)
                msg_id = ""
                try:
                    p = json.loads(raw)
                    msg_id = p.get("message_id") or ""
                except (ValueError, AttributeError):
                    pass
                conn.execute(
                    "UPDATE notifications SET status='sent', attempts=attempts+1, sent_at=?, error=?, provider_message_id=?, provider_status='accepted', last_response=?, locked_until='', worker_id=? WHERE id=?",
                    (
                        now_iso(),
                        f"channel={channel}",
                        msg_id,
                        raw[:500],
                        args.worker_id,
                        row["id"],
                    ),
                )
                sent += 1
            except Exception as exc:
                attempts = int(n["attempts"] or 0) + 1
                if attempts >= args.max_attempts:
                    conn.execute(
                        "UPDATE notifications SET status='dead_letter', attempts=?, error=?, last_response=?, locked_until='', worker_id=? WHERE id=?",
                        (attempts, str(exc)[:500], "", args.worker_id, row["id"]),
                    )
                    dead += 1
                else:
                    delay = min(3600, 30 * (2 ** (attempts - 1)))
                    delay += secrets.randbelow(max(1, delay // 5) + 1)
                    nxt = now_iso(datetime.now(timezone.utc) + timedelta(seconds=delay))
                    conn.execute(
                        "UPDATE notifications SET status='failed', attempts=?, error=?, next_attempt_at=?, locked_until='', worker_id=? WHERE id=?",
                        (attempts, str(exc)[:500], nxt, args.worker_id, row["id"]),
                    )
                    failed += 1
            conn.commit()
    finally:
        conn.close()
    print(f"NOTIFY OK sent={sent} failed={failed} dead={dead}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
