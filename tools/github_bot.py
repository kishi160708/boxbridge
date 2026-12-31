#!/usr/bin/env python3
"""GitHub bot helper for Boxbridge: run tests, apply safe fixes, open PR."""

import datetime
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run(cmd, **kw):
    print("$", " ".join(cmd))
    return subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True, **kw)


def main():
    # 1. Tests
    for t in (
        "app/test_smoke.py",
        "app/test_rules.py",
        "app/test_security.py",
        "app/test_features.py",
        "app/test_contract.py",
        "app/test_restore.py",
        "app/test_website.py",
    ):
        r = run([sys.executable, "-X", "utf8", t])
        print(r.stdout)
        if r.returncode != 0:
            print(r.stderr)
            print("TESTS FAILED")
            sys.exit(1)

    changed = []

    # 2. Safe fix: report endpoint must not expose upload token
    server = os.path.join(ROOT, "app", "server.py")
    with open(server, encoding="utf-8") as f:
        src = f.read()
    old = """            if not d:
                return self._json({"error": "Link laporan tidak valid"}, 404)
            d.pop("review_token", None)
            return self._json(d)"""
    new = """            if not d:
                return self._json({"error": "Link laporan tidak valid"}, 404)
            d.pop("token", None)
            d.pop("review_token", None)
            return self._json(d)"""
    if old in src and new not in src:
        src = src.replace(old, new)
        with open(server, "w", encoding="utf-8") as f:
            f.write(src)
        changed.append("fix(security): hide upload token in report API (S-1)")

    if not changed:
        print("No safe fixes to apply.")
        return 0

    # 3. Create branch + PR
    date = datetime.date.today().isoformat()
    branch = f"bot/fix-{date}"
    run(["git", "checkout", "-b", branch])
    run(["git", "add", "-A"])
    run(["git", "commit", "-m", "chore(bot): " + "; ".join(changed)])
    push = run(["git", "push", "-u", "origin", branch])
    if push.returncode != 0:
        print(push.stderr)
        sys.exit(1)
    body = "Automated safe fixes by Boxbridge GitHub bot:\n" + "\n".join(
        f"- {c}" for c in changed
    )
    pr = run(
        [
            "gh",
            "pr",
            "create",
            "--title",
            "chore(bot): automated safe fixes",
            "--body",
            body,
            "--base",
            "main",
            "--head",
            branch,
        ]
    )
    print(pr.stdout)
    if pr.returncode != 0:
        print(pr.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
