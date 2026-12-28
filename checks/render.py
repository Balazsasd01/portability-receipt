"""Round-trip saved reports through the installed CLI and an offline browser."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    browser = pw.chromium.launch(channel=os.environ.get("RECEIPT_BROWSER", "msedge"))
    for source in (
        Path("sample/report.json"),
        Path("benchmarks/diagnostics/humanize-regression.json"),
        Path("benchmarks/dependencies/rich.json"),
    ):
        target = Path(tmp) / source.with_suffix(".html").name
        subprocess.run(
            [
                sys.executable,
                "-m",
                "portability_receipt.tools",
                "render",
                source,
                "--output",
                target,
            ],
            check=True,
        )
        for width in (320, 1280):
            page = browser.new_page(
                offline=True, viewport={"width": width, "height": 850}
            )
            errors = []
            page.on("pageerror", lambda e, log=errors: log.append(str(e)))
            page.goto(target.as_uri())
            assert page.evaluate(
                "document.documentElement.scrollWidth <= innerWidth"
            ), source
            assert page.locator("html.dark,body.dark").count() == 1
            page.click("#theme")
            assert page.locator("html.dark,body.dark").count() == 0
            with page.expect_download() as save:
                page.click("#json,#export")
            assert json.loads(save.value.path().read_bytes()) == json.loads(
                source.read_bytes()
            ), source
            assert not errors, errors
            page.close()
    browser.close()
