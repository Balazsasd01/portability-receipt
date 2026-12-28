"""Verify the public report directory and its local links offline."""

import os
from pathlib import Path

from playwright.sync_api import sync_playwright

root = Path("site").resolve()
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel=os.environ.get("RECEIPT_BROWSER", "msedge"))
    for width in (320, 390, 1024, 1440):
        page = browser.new_page(viewport={"width": width, "height": 850}, offline=True)
        page.goto((root / "index.html").as_uri())
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert page.locator(".metrics b").all_text_contents() == ["12", "560", "35"]
        rows = page.locator("#reports li:visible")
        assert rows.count() == 12
        for term in ("JINJA", "integer overflow", "2eb4542"):
            page.fill("#query", term)
            assert (
                rows.count() == 1
                and rows.first.locator("a").get_attribute("href") == "jinja.html"
            )
        page.fill("#query", "no match here")
        assert page.is_visible("#empty")
        page.fill("#query", "")
        assert rows.count() == 12
        page.click("#theme")
        assert page.locator("html.light").count() == 1
        page.click("#theme")
        assert not page.locator("html.light").count()
        links = {a.get_attribute("href") for a in page.locator("main a").all()}
        assert len(links) == 24
        for link in links:
            assert (
                root / link / ("index.html" if link.endswith("/") else "")
            ).is_file(), link
        page.close()
    browser.close()
