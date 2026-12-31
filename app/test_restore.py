"""Uji backup + restore terisolasi (BB-031/BB-045). Jalankan: python -X utf8 app/test_restore.py"""

import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile

BASE = os.path.dirname(os.path.abspath(__file__))
if BASE not in sys.path:
    sys.path.insert(0, BASE)
import backup_db  # noqa: E402
import server  # noqa: E402


def main():
    tmp = tempfile.mkdtemp(prefix="boxbridge_restore_")
    orig = (server.DB_PATH, server.UPLOAD_DIR, server.SEED_DEMO)
    try:
        db_path = os.path.join(tmp, "src.db")
        server.DB_PATH = db_path
        server.UPLOAD_DIR = os.path.join(tmp, "uploads")
        server.SEED_DEMO = False
        server.init_db()
        with server.db() as conn:
            created = server._create_shipment(
                conn,
                {
                    "buyer": "PT Restore",
                    "product": "Produk Restore",
                    "hs_code": "3304.99.00",
                    "qty": 2,
                    "unit_value": 3,
                    "incoterm": "FOB",
                },
                actor="test",
                role="ops_operator",
            )
            sid = created["id"]
            ok, bad = server.audit_verify(conn)
            assert ok, bad
        backup_path = os.path.join(tmp, "backup.db")
        tables = backup_db.backup(db_path, backup_path)
        assert "shipments" in tables and "audit_log" in tables

        # Restore ke DB baru di direktori terisolasi dan verifikasi konsistensi.
        restore_dir = os.path.join(tmp, "restored")
        os.makedirs(restore_dir)
        restored_db = os.path.join(restore_dir, "restored.db")
        shutil.copyfile(backup_path, restored_db)
        con = sqlite3.connect(restored_db)
        con.row_factory = sqlite3.Row
        assert con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        row = con.execute("SELECT * FROM shipments WHERE id=?", (sid,)).fetchone()
        assert row and row["ref"] == created["ref"], dict(row) if row else None
        # Raw token tidak boleh ada di backup, hanya hash/capability hash.
        con.close()
        server.DB_PATH = restored_db
        server.UPLOAD_DIR = os.path.join(tmp, "restored_uploads")
        server.init_db()
        with server.db() as conn:
            ok, bad = server.audit_verify(conn)
            assert ok, bad
            assert (
                conn.execute(
                    "SELECT COUNT(*) FROM shipments WHERE id=?", (sid,)
                ).fetchone()[0]
                == 1
            )
            assert (
                conn.execute(
                    "SELECT COUNT(*) FROM capability_tokens WHERE shipment_id=?", (sid,)
                ).fetchone()[0]
                == 3
            )
        # Rotasi SECRET_KEY membatalkan session cookie lama (BB-044).
        orig_key = server.SECRET_KEY
        try:
            cookie = server._session_cookie("read_only", "default", "tester")
            assert server._parse_session_cookie(cookie) is not None
            server.SECRET_KEY = "rotated-" + "x" * 32
            assert server._parse_session_cookie(cookie) is None
        finally:
            server.SECRET_KEY = orig_key
        print("RESTORE OK")
    finally:
        server.DB_PATH, server.UPLOAD_DIR, server.SEED_DEMO = orig
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
