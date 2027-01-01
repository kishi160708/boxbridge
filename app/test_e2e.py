"""Browser E2E + a11y check (BB-042/BB-046). Jalankan: python -X utf8 app/test_e2e.py

Butuh `playwright` Python + browser (Windows memakai Edge/Chrome terpasang; CI memasang chromium).
"""

import json
import os
import shutil
import sys
import tempfile
import urllib.parse

BASE = os.path.dirname(os.path.abspath(__file__))
if BASE not in sys.path:
    sys.path.insert(0, BASE)
from test_security import Client, free_port, start_server, stop  # noqa: E402
from test_features import dev_env  # noqa: E402


def launch_browser(p):
    try:
        return p.chromium.launch(headless=True)
    except Exception:
        pass
    for channel in ("msedge", "chrome"):
        try:
            return p.chromium.launch(headless=True, channel=channel)
        except Exception:
            continue
    raise AssertionError("Tidak ada browser Playwright/Edge/Chrome terpasang")


def check_no_unlabeled_controls(page, selector):
    bad = page.eval_on_selector_all(
        selector,
        """els => els.filter(e => {
            if (e.type === 'hidden') return false;
            const hasLabel = e.labels && e.labels.length > 0;
            const aria = e.getAttribute('aria-label') || e.getAttribute('aria-labelledby');
            return !hasLabel && !aria;
        }).map(e => e.name || e.id || e.outerHTML.slice(0,80))""",
    )
    assert not bad, f"Kontrol tanpa label di {selector}: {bad}"


def test_dev_flow():
    from playwright.sync_api import sync_playwright

    tmp = tempfile.mkdtemp(prefix="boxbridge_e2e_")
    port = free_port()
    proc = start_server(dev_env(tmp, port), port)
    try:
        with sync_playwright() as p:
            browser = launch_browser(p)
            page = browser.new_page(viewport={"width": 1280, "height": 900})
            page_errors = []
            page.on("pageerror", lambda e: page_errors.append(str(e)))
            base = f"http://127.0.0.1:{port}"

            page.goto(base + "/", wait_until="networkidle")
            assert "Boxbridge" in page.title()
            page.click('a[href="#/new"]')
            page.wait_for_selector("#create-form")
            check_no_unlabeled_controls(
                page, "form#create-form input, form#create-form select"
            )
            page.fill("#f-buyer", "PT E2E")
            page.fill("#f-supplier", "Supplier E2E")
            page.fill("#f-product", "Serum E2E 30ml")
            page.select_option("#hs-select", "3304.99.00")
            page.fill("#f-qty", "10")
            page.fill("#f-unit", "5")
            page.click('#create-form button[type="submit"]')
            page.wait_for_url("**/#/shipment/*")
            page.wait_for_selector("text=Serum E2E 30ml")
            assert page.locator(".doc").count() >= 7
            # Upload lewat magic link halaman detail (UI yang sama dengan buyer upload)
            page.locator('input[type=file][data-doc="invoice"]').set_input_files(
                files=[
                    {
                        "name": "invoice.txt",
                        "mimeType": "text/plain",
                        "buffer": (
                            "COMMERCIAL INVOICE\nInvoice No: INV-E2E-1\nConsignee: PT E2E\n"
                            "HS Code: 3304.99.00\nTotal Quantity: 10 PCS\nTotal: USD 50.00\n"
                        ).encode(),
                    }
                ]
            )
            page.wait_for_selector("text=invoice.txt", timeout=15000)
            assert page.locator("#comment-form").count() == 1
            check_no_unlabeled_controls(
                page, "form#pilot-form input, form#pilot-form select"
            )
            # Komentar via UI
            page.fill("#comment-body", "komentar e2e")
            page.click('#comment-form button[type="submit"]')
            page.wait_for_selector("text=komentar e2e", timeout=10000)
            # Keyboard: dashboard row dapat dibuka dengan Enter
            page.goto(base + "/#/", wait_until="networkidle")
            row = page.locator("tbody tr").first
            row.focus()
            page.keyboard.press("Enter")
            page.wait_for_url("**/#/shipment/*")
            # Halaman publik, profil, partner, pencarian, notifikasi, 404
            page.goto(base + "/#/about", wait_until="networkidle")
            page.wait_for_selector(".public-page h1")
            page.click('#lang-switch button[data-lang="zh"]')
            page.wait_for_function(
                "document.querySelector('#nav a[data-route=track]').textContent === '货运追踪'"
            )
            page.click('#lang-switch button[data-lang="id"]')
            page.wait_for_function(
                "document.querySelector('#nav a[data-route=track]').textContent === 'Lacak Paket'"
            )
            page.goto(base + "/#/help", wait_until="networkidle")
            page.wait_for_selector(".public-page h1")
            page.goto(base + "/#/profile", wait_until="networkidle")
            page.wait_for_selector("#profile-form")
            check_no_unlabeled_controls(
                page, "form#profile-form input, form#profile-form select"
            )
            page.fill("#pf-name", "E2E User")
            with page.expect_response(
                lambda r: "/api/profile" in r.url and r.request.method == "PUT"
            ) as ri:
                page.click('#profile-form button[type="submit"]')
            assert ri.value.ok
            page.wait_for_selector("text=Profil disimpan", timeout=10000)
            page.goto(base + "/#/team", wait_until="networkidle")
            page.wait_for_selector("table")
            page.goto(base + "/#/partners", wait_until="networkidle")
            page.wait_for_selector("#partner-form")
            check_no_unlabeled_controls(
                page, "form#partner-form input, form#partner-form select"
            )
            page.fill("#p-name", "PT E2E Supplier")
            page.click('#partner-form button[type="submit"]')
            page.wait_for_selector("text=PT E2E Supplier", timeout=10000)
            page.goto(base + "/#/search?q=PT%20E2E", wait_until="networkidle")
            page.wait_for_selector("#search-q")
            page.wait_for_selector("text=PT E2E Supplier", timeout=10000)
            page.goto(base + "/#/notifications", wait_until="networkidle")
            page.wait_for_selector("h1")
            page.goto(base + "/#/tidak-ada", wait_until="networkidle")
            page.wait_for_selector(".notfound")
            # Halaman login, tracker peta, dan katalog aturan
            page.goto(base + "/#/login", wait_until="networkidle")
            page.wait_for_selector("#login-form")
            page.wait_for_selector(".login-shell")
            check_no_unlabeled_controls(page, "#login-form input")
            page.click("#toggle-token")
            assert page.locator("#login-token").get_attribute("type") == "text"
            page.goto(base + "/#/track", wait_until="networkidle")
            page.wait_for_selector("#track-form")
            page.wait_for_selector(".track-empty")
            check_no_unlabeled_controls(page, "#track-form input")
            tid = page.evaluate(
                "fetch('/api/shipments').then(r => r.json()).then(d => d.shipments[0].id)"
            )
            tok = page.evaluate(
                "id => fetch('/api/shipments/' + id + '/tracking-token', {method:'POST', headers:{'Content-Type':'application/json'}, body:'{}'}).then(r => r.json()).then(x => x.token)",
                tid,
            )
            page.goto(base + "/#/track?token=" + tok, wait_until="networkidle")
            page.wait_for_selector("#track-map .track-svg")
            assert page.locator("#track-live-map").count() == 1
            page.click("#track-live-map")
            page.wait_for_selector("#track-map.leaflet-container", timeout=10000)
            page.goto(base + "/#/rules", wait_until="networkidle")
            page.wait_for_selector("#rules-search")
            assert page.locator("[data-rule-row]").count() == 24
            page.fill("#rules-search", "8517")
            page.wait_for_function(
                "[...document.querySelectorAll('[data-rule-row]')].filter(r => r.style.display !== 'none').length === 1"
            )
            assert "SDPPI" in page.locator("[data-rule-row]:visible").first.inner_text()
            # Mobile layout tidak overflow horizontal
            page.goto(base + "/#/", wait_until="networkidle")
            page.set_viewport_size({"width": 390, "height": 844})
            page.reload(wait_until="networkidle")
            overflow = page.evaluate(
                "document.documentElement.scrollWidth - window.innerWidth"
            )
            assert overflow <= 3, f"overflow horizontal mobile: {overflow}px"
            assert not page_errors, page_errors
            browser.close()
        print("E2E DEV/a11y OK")
    finally:
        stop(proc)
        shutil.rmtree(tmp, ignore_errors=True)


def test_prod_login_flow():
    from playwright.sync_api import sync_playwright

    tmp = tempfile.mkdtemp(prefix="boxbridge_e2e_prod_")
    port = free_port()
    role_token = "ops-" + "q" * 32
    env = dict(
        os.environ,
        BOXBRIDGE_ENV="production",
        BOXBRIDGE_DEMO="0",
        BOXBRIDGE_SEED_DEMO="0",
        BOXBRIDGE_DB=os.path.join(tmp, "p.db"),
        BOXBRIDGE_UPLOADS=os.path.join(tmp, "uploads"),
        BOXBRIDGE_ROLE_TOKENS=json.dumps(
            {"ops_operator": role_token, "system_admin": "sys-" + "r" * 32}
        ),
        BOXBRIDGE_SECRET_KEY="s" * 40,
        BOXBRIDGE_ENCRYPTION_KEY="e" * 40,
        BOXBRIDGE_SYNC_EXTRACT="1",
        BOXBRIDGE_PORT=str(port),
    )
    proc = start_server(env, port)
    try:
        with sync_playwright() as p:
            browser = launch_browser(p)
            page = browser.new_page()
            base = f"http://127.0.0.1:{port}"
            page.goto(base + "/#/about", wait_until="networkidle")
            page.wait_for_selector(".public-page h1")
            assert page.locator("#login-form").count() == 0
            page.goto(base + "/", wait_until="networkidle")
            page.wait_for_selector("#login-form")
            check_no_unlabeled_controls(page, "#login-form input")
            # Error state login salah: toast role alert.
            page.fill("#login-token", "token-salah")
            page.click('#login-form button[type="submit"]')
            page.wait_for_selector('#toast[role="alert"]', timeout=10000)
            page.fill("#login-token", role_token)
            page.click('#login-form button[type="submit"]')
            page.wait_for_selector("text=Dashboard", timeout=10000)
            page.wait_for_selector("#account:not([hidden])", timeout=10000)
            assert page.locator("#nav").is_visible()
            browser.close()
        print("E2E PROD LOGIN OK")
    finally:
        stop(proc)
        shutil.rmtree(tmp, ignore_errors=True)


def test_demo_flow():
    from playwright.sync_api import sync_playwright

    tmp = tempfile.mkdtemp(prefix="boxbridge_e2e_demo_")
    port = free_port()
    env = dev_env(
        tmp,
        port,
        BOXBRIDGE_DEMO="1",
        BOXBRIDGE_SEED_DEMO="1",
        BOXBRIDGE_ROLE_TOKENS=json.dumps({"system_admin": "adm-e2e-token"}),
        BOXBRIDGE_ROLE_ORGS=json.dumps({"system_admin": "demo"}),
    )
    proc = start_server(env, port)
    try:
        with sync_playwright() as p:
            browser = launch_browser(p)
            page = browser.new_page(viewport={"width": 1280, "height": 900})
            page_errors = []
            page.on("pageerror", lambda e: page_errors.append(str(e)))
            base = f"http://127.0.0.1:{port}"

            page.goto(base + "/about", wait_until="networkidle")
            assert page.locator("h1").count() >= 1
            page.goto(base + "/#/demo", wait_until="networkidle")
            page.wait_for_selector("#sim-shipment")
            page.select_option("#sim-shipment", index=0)
            page.click('[data-sim="advance"]')
            page.wait_for_selector("#sim-result:not(:empty)", timeout=10000)
            assert "stage" in page.locator("#sim-result").inner_text().lower()
            page.evaluate(
                "fetch('/api/auth/login', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({token:'adm-e2e-token'})}).then(r => r.json())"
            )
            page.goto(base + "/#/team", wait_until="networkidle")
            page.wait_for_selector("#user-form")
            check_no_unlabeled_controls(
                page, "form#user-form input, form#user-form select"
            )
            page.fill("#user-name", "Demo Reviewer")
            page.fill("#user-email", "reviewer@boxbridge.demo")
            page.select_option("#user-role", "compliance_reviewer")
            page.click('#user-form button[type="submit"]')
            page.wait_for_selector("#secret-box", timeout=10000)
            assert page.locator("#secret-box").is_visible()
            page.set_viewport_size({"width": 390, "height": 844})
            page.goto(base + "/#/demo", wait_until="networkidle")
            overflow = page.evaluate(
                "document.documentElement.scrollWidth - window.innerWidth"
            )
            assert overflow <= 3, f"overflow horizontal mobile demo: {overflow}px"
            assert not page_errors, page_errors
            browser.close()
        print("E2E DEMO FLOW OK")
    finally:
        stop(proc)
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    test_dev_flow()
    test_prod_login_flow()
    test_demo_flow()
    print("E2E TESTS OK")
