"""Check a generated HTML/JSON pair with Edge and Playwright."""

import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

report = Path(sys.argv[1]).resolve()
data = json.loads(report.with_suffix(".json").read_text(encoding="utf8"))
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="msedge")
    for width in (390, 1280):
        page = browser.new_page(viewport={"width": width, "height": 920})
        page.goto(report.as_uri())
        assert page.locator("tbody tr").count() == len(data["rows"])
        assert page.locator("html.dark").count()
        page.click("#theme")
        assert not page.locator("html.dark").count()
        page.click("#filter-button")
        page.keyboard.press("ArrowDown")
        page.keyboard.press("Enter")
        changes = [
            r
            for r in data["rows"]
            if r["change"] != "unchanged" or r["head"] != r["native"]
        ]
        assert page.locator("tbody tr").count() == len(changes)
        page.fill("#query", "no-matching-test-xyz")
        assert page.is_visible("#empty")
        page.fill("#query", "")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        with page.expect_download() as download:
            page.click("#export")
        assert json.loads(download.value.path().read_text(encoding="utf8")) == data
        page.close()
    browser.close()
