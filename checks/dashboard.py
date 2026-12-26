"""Run after examples/demo.py with Playwright and Edge installed."""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="msedge")
    for width in (390, 1280):
        page = browser.new_page(viewport={"width": width, "height": 900})
        errors = []
        page.on("pageerror", lambda exc, log=errors: log.append(str(exc)))
        page.goto(Path(sys.argv[1]).resolve().as_uri())
        assert page.locator("#times button").count() >= 7, errors
        page.click("#compare-button")
        page.locator("#compare-options [role=option]").nth(1).click()
        assert " / " in page.locator("#times button").first.inner_text()
        assert page.locator("body.dark").count()
        page.click("#theme")
        page.keyboard.press("Control+k")
        page.click("dialog button[value=issues]")
        page.wait_for_selector("#issues.active", timeout=3000)
        assert page.locator("#rows tr:visible").count() == 1
        page.click("#filter-button")
        page.get_by_role("option", name="Inconclusive").click()
        assert "No matching" in page.inner_text("#panel")
        page.click("#runs-button")
        page.locator("#runs-options [role=option]").nth(1).click()
        page.click("#times button:has-text('external-cwd')")
        assert "needs-review" in page.inner_text("#panel")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not errors, errors
        page.close()
    browser.close()
