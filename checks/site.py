"""Build the public demo from recorded results with the installed renderer."""

import json
from html import escape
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
titles = {
    "jinja": "Integer overflow in the int filter",
    "werkzeug": "Trailing spaces in Bearer headers",
    "flask": "Port parsing for IPv6 addresses",
    "python-dotenv": "Parser recovery after CRLF line breaks",
    "rich": "Inline code in Markdown tables",
    "markdown-it-py": "Restoring parser rules after exceptions",
    "cachetools": "Cache expiry when the clock moves back",
    "python-semver": "Slices with undefined version fields",
    "boltons": "Month boundaries and time zones",
    "wcwidth": "Flag emoji after control characters",
    "python-pathspec": "Nested POSIX character classes",
    "platformdirs": "Directory suffixes in file lookups",
}
rows = []
total = fixed = 0
for item in json.loads(Path("benchmarks/fixes/projects.json").read_bytes()):
    name = item["repo"].split("/")[-1]
    result = json.loads((out / f"{name}.json").read_bytes())
    count = len(result["rows"])
    changes = sum(r["change"] == "fixed" for r in result["rows"])
    total += count
    fixed += changes
    rows.append(f"""<li><a href="{escape(name)}.html">
    <span><b>{escape(name)}</b><small>{escape(titles[name])}</small></span>
    <code>{escape(result["head"][:7])}</code><span>{count}</span>
    <strong>+{changes}</strong><i aria-hidden="true"></i></a></li>""")
page = Path("checks/index.html").read_text(encoding="utf8")
for key, value in {
    "rows": "".join(rows),
    "projects": len(rows),
    "total": total,
    "fixed": fixed,
    "bad": json.loads((out / "humanize-regression.json").read_bytes())["bisect"][
        "first_bad"
    ][:7],
    "good": json.loads((out / "humanize-fix.json").read_bytes())["bisect"][
        "first_fixed"
    ][:7],
}.items():
    page = page.replace("{{" + key + "}}", str(value))
(out / "index.html").write_text(page, encoding="utf8")
(out / "logo.png").write_bytes(Path("vscode/logo.png").read_bytes())
