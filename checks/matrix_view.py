"""Exercise the offline dependency report without network access."""

import json
import os
from pathlib import Path

from playwright.sync_api import sync_playwright

report = Path("site/rich-matrix.html").resolve()
data = json.loads(report.with_suffix(".json").read_bytes())
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel=os.environ.get("RECEIPT_BROWSER", "msedge"))
    for width in (360, 1280):
        page = browser.new_page(viewport={"width": width, "height": 850}, offline=True)
        page.goto(report.as_uri())
        assert "One installed package changed" in page.inner_text("#inventory")
        assert "pygments" in page.inner_text("#inventory")
        assert "2.19.2 / 2.20.0 / 2.21.0 / 2.21.1" in page.inner_text("#inventory")
        assert page.locator("#rows tr").count() == 8
        assert page.locator("#rows .fail").count() == 2
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert page.evaluate(
            "document.querySelector('.scroll').scrollWidth <= document.querySelector('.scroll').clientWidth"
        )
        page.focus("#changed")
        page.keyboard.press("Enter")
        assert page.locator("#rows tr").count() == 1
        assert "inline code in table cells" in page.inner_text("#rows")
        page.fill("#query", "no such test")
        assert page.is_visible("#empty")
        page.fill("#query", "inline code")
        assert page.locator("#rows tr").count() == 1
        page.locator("summary").first.click()
        assert data["matrix"][0]["sha256"] in page.inner_text("#versions")
        page.click("#theme")
        assert not page.locator("html.dark").count()
        with page.expect_download() as download:
            page.click("#export")
        assert json.loads(download.value.path().read_bytes()) == data
        page.close()
    browser.close()
