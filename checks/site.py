"""Build the public demo from recorded results with the installed renderer."""

import json
from html import escape
from pathlib import Path

from portability_receipt.frozen import publish
from portability_receipt.project import render_matrix
from portability_receipt.reports import render_dashboard

out = Path("site")
out.mkdir(exist_ok=True)
environment = out / "environment"
environment.mkdir(exist_ok=True)
history = [
    json.loads(path.read_bytes())
    for path in sorted(Path("sample/history").glob("*.json"), reverse=True)
]
for filename in ("report.json", "brief.txt", "candidate.patch"):
    (environment / filename).write_bytes((Path("sample") / filename).read_bytes())
(environment / "index.html").write_text(render_dashboard(history), encoding="utf8")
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
    "more-itertools": "Numeric ranges above sys.maxsize",
    "click": "Empty environment variable names",
    "attrs": "Missing exports in star imports",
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
    "marshmallow": "Empty data keys in Pluck fields",
    "dateutil": "Day 366 in leap years",
    "distlib": "Matching version prefixes",
    "pyparsing": "Numeric escapes in quoted strings",
    "filelock": "Conflicting intervals on a shared lock",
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
# Only the hosted gallery has a directory to navigate back to.
for path in [*out.glob("*.html"), out / "environment/index.html"]:
    if path == out / "index.html":
        continue
    home = "../index.html" if path.parent != out else "index.html"
    html = path.read_text(encoding="utf8").replace(
        "<!--HOME-->", f'<a class="back" href="{home}">&larr; All reports</a>', 1
    )
    project = path.stem
    if project not in titles:
        project = {
            "rich-matrix": "Rich",
            "comparison": "python-slugify",
            "index": "Environment",
        }.get(project, project.split("-")[0].capitalize())
    html = html.replace(
        "<!--PROJECT-->",
        '<span class="project">' + escape(project) + "</span>",
        1,
    )
    html = html.replace(
        "<title>Revision Lens | ",
        "<title>" + escape(project) + " | Revision Lens | ",
        1,
    )
    path.write_text(html, encoding="utf8")

assets = Path("src/portability_receipt")
page = Path("checks/index.html").read_text(encoding="utf8")
page = page.replace("/*DESIGN*/", (assets / "design.css").read_text(encoding="utf8"))
page = page.replace("/*THEME*/", (assets / "theme.js").read_text(encoding="utf8"))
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
