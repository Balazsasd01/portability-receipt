"""Check a generated HTML/JSON pair with Edge and Playwright."""

import json
import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

report = Path(sys.argv[1]).resolve()
data = json.loads(report.with_suffix(".json").read_text(encoding="utf8"))
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel=os.environ.get("RECEIPT_BROWSER", "msedge"))
    for width in (390, 1280):
        page = browser.new_page(viewport={"width": width, "height": 920})
        page.goto(report.as_uri())
        assert page.locator("tbody tr").count() == min(100, len(data["rows"]))
        n = len(data["rows"])
        assert page.is_visible("#pager") == (n > 100)
        if n > 100:
            assert page.is_disabled("#previous")
            page.click("#next")
            assert (
                page.locator("#rows code").first.text_content()
                == data["rows"][100]["test"]
            )
            page.click("#previous")
            assert page.is_disabled("#first")
            page.click("#last")
            assert page.is_disabled("#next")
            assert (
                page.locator("#rows code").last.text_content()
                == data["rows"][-1]["test"]
            )
            assert page.locator("#rows tr").count() == (n - 1) % 100 + 1
            assert page.inner_text("#count").endswith(f"of {n}")
            page.fill("#query", data["rows"][0]["test"])
            assert (
                page.locator("#rows code").first.text_content()
                == data["rows"][0]["test"]
            )
            page.fill("#query", "")
            page.click("#last")
            page.click("#first")
            assert page.is_disabled("#previous")
        if data.get("copy_file_links"):
            assert "independent copies" in page.inner_text("#info")
        if flag := data.get("pure_python_flag"):
            assert f"{flag}=1" in page.inner_text("#info")
        if search := data.get("bisect"):
            boundary = search.get("first_fixed") or search.get("first_bad")
            if boundary:
                assert boundary[:12] in page.inner_text("#searchResult")
            if search.get("probes"):
                page.get_by_text("Intermediate revisions tested", exact=False).click()
                for probe in search["probes"]:
                    assert probe["commit"][:12] in page.inner_text(
                        "#searchResult + details"
                    )
        assert page.locator("html.dark").count()
        assert page.locator("#export svg").count() == 1
        assert "\u00b7" not in page.inner_text("body")
        for button in page.locator("#stats button").all():
            outcome = button.get_attribute("data-outcome")
            button.click()
            assert button.get_attribute("aria-pressed") == "true"
            assert page.locator("tbody tr").count() == min(
                100, sum(row["change"] == outcome for row in data["rows"])
            )
            button.click()
            assert page.locator("tbody tr").count() == min(100, len(data["rows"]))
        if data["rows"]:
            details = page.locator("#rows details").first
            details.locator("summary").click()
            assert details.locator("code").inner_text() == data["rows"][0]["test"]
            if data["rows"][0]["base"] == "fail:AssertionError":
                assert "Assertion failed" in page.inner_text("#rows")
            query = data["rows"][0]["test"]
            page.fill("#query", query)
            assert page.locator("#rows tr").count() == min(
                100, sum(query.lower() in row["test"].lower() for row in data["rows"])
            )
            page.fill("#query", "")
            if "replacement_delimiters" in query:
                page.fill("#query", "replacement delimiters")
                assert page.locator("#rows tr").count() == 1
                page.fill("#query", "")
        page.click("#theme")
        assert not page.locator("html.dark").count()
        if data.get("diagnostics"):
            for problem in data["diagnostics"].values():
                assert problem["hint"] in page.inner_text("#diagnostics")
        if data["rows"]:
            skipped = [
                row
                for row in data["rows"]
                if "skip" in (row["base"], row["head"], row["native"])
            ]
            if skipped:
                page.click("#filter-button")
                page.keyboard.press("End")
                page.keyboard.press("Enter")
                assert page.locator("tbody tr").count() == min(100, len(skipped))
                page.click("#filter-button")
                page.keyboard.press("Home")
                page.keyboard.press("Enter")
            page.click("#filter-button")
            page.keyboard.press("ArrowDown")
            page.keyboard.press("Enter")
            changes = [
                r
                for r in data["rows"]
                if r["change"] != "unchanged" or r["head"] != r["native"]
            ]
            assert page.locator("tbody tr").count() == min(100, len(changes))
            page.click("#filter-button")
            page.keyboard.press("ArrowDown")
            page.keyboard.press("Enter")
            hidden = [
                r["test"]
                for r in data["rows"]
                if r["change"] == "regression" and r["native"] == "pass"
            ]
            assert page.locator("#rows code").all_text_contents() == hidden[:100]
            page.fill("#query", "no-matching-test-xyz")
            assert page.is_visible("#empty")
            page.fill("#query", "")
        else:
            assert not page.is_visible("#query")
            assert not page.is_visible("#empty")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        with page.expect_download() as download:
            page.click("#export")
        assert json.loads(download.value.path().read_text(encoding="utf8")) == data
        page.close()
    browser.close()
