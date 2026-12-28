"""Check the published layout against local report files in an HTTPS context."""

import os
from pathlib import Path

from playwright.sync_api import sync_playwright

root = Path("site").resolve()
base = "https://reports.test/"


def local_file(route):
    path = (root / route.request.url.removeprefix(base)).resolve()
    if path.is_dir():
        path /= "index.html"
    if not path.is_relative_to(root) or not path.is_file():
        route.abort()
        return
    route.fulfill(path=path)


with sync_playwright() as pw:
    browser = pw.chromium.launch(channel=os.environ.get("RECEIPT_BROWSER", "msedge"))
    for width in (320, 768, 1280):
        page = browser.new_page(viewport={"width": width, "height": 920})
        page.route("**/*", local_file)
        errors = []
        page.on("pageerror", lambda e, log=errors: log.append(str(e)))
        page.goto(base + "index.html")
        for path, expected in [
            ("jinja.html", ["132", "132", "0"]),
            ("humanize-regression.html", ["4", "0", "2"]),
            ("rich-matrix.html", ["4", "8", "1"]),
            ("environment/", ["7", "1", "0"]),
        ]:
            page.click("#theme")
            page.click(f'main a[href="{path}"]')
            page.wait_for_url(base + path)
            assert page.locator(".metrics b").all_text_contents() == expected, (
                path,
                errors,
            )
            if path == "environment/":
                assert page.locator("#runs option").count() == 2
            for theme in ("light", "dark"):
                assert (
                    page.evaluate("getComputedStyle(document.body).colorScheme")
                    == theme
                ), (width, path, theme)
                assert page.evaluate(
                    "document.documentElement.scrollWidth <= innerWidth"
                ), (width, path)
                assert page.locator(".brand img").evaluate("img=>img.naturalWidth>0")
                if theme == "light":
                    page.click("#theme")
            page.click(".back")
            page.wait_for_url(base + "index.html")
            assert page.locator("html.dark").count()
        assert not errors, errors
        print(width, "passed")
        page.close()
    browser.close()
