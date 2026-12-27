"""Build the public demo from recorded results with the installed renderer."""

import json
from pathlib import Path

from portability_receipt.frozen import publish
from portability_receipt.project import render_matrix
from portability_receipt.reports import save

out = Path("site")
out.mkdir(exist_ok=True)
for path in sorted(Path("sample/history").glob("*.json")):
    save(json.loads(path.read_bytes()), out / "environment")
for source in [
    *Path("benchmarks/diagnostics").glob("*.json"),
    *Path("benchmarks/fixes/reports").glob("*.json"),
]:
    publish(
        json.loads(source.read_bytes()), out / source.with_suffix(".html").name, None
    )
    (out / source.name).write_bytes(source.read_bytes())
source = Path("benchmarks/dependencies/rich.json")
render_matrix(json.loads(source.read_bytes()), out / "rich-matrix.html")
(out / "rich-matrix.json").write_bytes(source.read_bytes())
source = Path("docs/0.3/slugify.json")
publish(json.loads(source.read_bytes()), out / "comparison.html", None)
(out / "comparison.json").write_bytes(source.read_bytes())
(out / "index.html").write_text(
    """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Revision Lens</title>
<style>html{color-scheme:dark;background:#101113;color:#eee;font:16px/1.7 system-ui}
body{max-width:760px;margin:12vh auto;padding:24px}a{color:#ff9965}h1{font-size:48px;letter-spacing:-2px}
li{margin:18px 0}p{color:#b4b8c2}small{color:#999}</style>
<h1>Revision Lens</h1><p>Inspect Python test results across Git revisions.</p>
<h2>When did Humanize change?</h2>
<p>Follow two tests through three releases. See <a href="humanize-regression.html">where they broke</a> and <a href="humanize-fix.html">where they recovered</a>. Expand the intermediate revisions to inspect each probe.</p>
<h2>Which dependency changed the output?</h2>
<p><a href="rich-matrix.html">Compare four Pygments versions</a> on the same Rich commit. Filter by differences to isolate the inline code test.</p>
<h2>Twelve upstream changes</h2>
<p>35 of 560 selected tests failed before the fixes. Select Fixed in a report to inspect those cases.</p>
<ul>
<li><a href="jinja.html">Jinja</a> handles a number too large to convert to an integer.</li>
<li><a href="werkzeug.html">Werkzeug</a> drops the extra space after Bearer.</li>
<li><a href="flask.html">Flask</a> reads the port in [::1]:8080.</li>
<li><a href="python-dotenv.html">python-dotenv</a> recovers after invalid lines with Windows line endings.</li>
<li><a href="rich.html">Rich</a> highlights inline code inside Markdown tables.</li>
<li><a href="markdown-it-py.html">markdown-it-py</a> restores parser rules after exceptions.</li>
<li><a href="cachetools.html">cachetools</a> / TTL ordering when the timer moves backwards</li>
<li><a href="python-semver.html">python-semver</a> / Undefined version components in slices</li>
<li><a href="boltons.html">boltons</a> / Month boundaries, time zones and duration parsing</li>
<li><a href="wcwidth.html">wcwidth</a> / Flag emoji after control characters</li>
<li><a href="python-pathspec.html">python-pathspec</a> / Nested POSIX character classes</li>
<li><a href="platformdirs.html">platformdirs</a> / Directory suffixes in file lookups</li>
</ul>
<h2>What can a green test run miss?</h2>
<p>All 31 native tests passed after a Werkzeug change. <a href="werkzeug-send-file.html">Compare the old expectations</a> to see why three failed. The change was intentional. Select <strong>Regression missed by head tests</strong> to isolate the ETag assertion that kept the same test ID.</p>
<h2>Other comparisons</h2>
<ul><li><a href="comparison.html">Compare a python-slugify fix</a><p>A recorded upstream test fails on the parent commit and passes after the fix.</p></li>
<li>Why did Blinker stop before running any tests?
<p>With the same Python, pytest and commits, compare the <a href="blinker-control.html">missing plugin</a> with the <a href="blinker-compat.html">19 passing tests after installation</a>.</p></li>
<li>What changed in Humanize?
<p>Compare the <a href="humanize.html">missing version file</a> with the <a href="humanize-compat.html">70 tests after building each revision</a>. Filter by Fixed to see the two inputs that now produce "1 Byte".</p></li>
<li>Did the translation tests actually run?
<p>Filter for <a href="humanize-skipped.html">24 skipped tests</a> in the control. With 33 catalogs compiled per commit, <a href="humanize-complete.html">all 631 tests ran</a>. The two earlier failures are still visible.</p></li>
<li><a href="environment/">Inspect environment checks</a><p>A local example records working-directory and console-encoding failures, followed by a tested patch.</p></li></ul>
<p>These reports contain saved execution results. Filtering and exports work in your browser. This site does not execute uploaded code.</p>
<a href="https://github.com/Balazsasd01/portability-receipt">Source and reproduction instructions</a></html>""",
    encoding="utf8",
)
