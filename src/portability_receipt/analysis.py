"""Small, reviewable diagnostics. Never retain exception messages or logs."""

import ast
import difflib
import re
from pathlib import Path

HINTS = {
    "spaces": "Pass paths as individual arguments. Look for split() or a shell command assembled from text.",
    "unicode": "Check for ASCII conversions. Keep paths as Unicode strings and use explicit file encodings.",
    "external-cwd": "Resolve bundled assets relative to their module. Keep user-supplied paths relative to the caller.",
    "home-spaces": "Check command construction and handling of paths under the user home.",
    "hash-seed": "Sort unordered collections before serializing them. Avoid using hash() as a persistent identifier.",
    "timezone": "Specify a time zone when converting timestamps and check date boundaries.",
    "ascii-stdio": "Choose an explicit output encoding or handle terminals that cannot display Unicode.",
    "temp-spaces": "Pass temporary paths as single arguments and avoid splitting paths on whitespace.",
}


def diagnose(stream, checkout):
    stream.seek(max(0, stream.tell() - 65536))
    tail = stream.read(65536).decode("utf-8", "replace")
    errors = re.findall(
        r"^([A-Za-z_]\w{0,64}(?:Error|Exception|Warning))(?::|$)", tail, re.MULTILINE
    )
    info = {"error": errors[-1] if errors else "Nonzero exit"}
    for file, line in reversed(
        re.findall(r'^\s*File "([^"\n]+)", line (\d{1,8})', tail, re.MULTILINE)
    ):
        try:
            path = Path(file).resolve()
            rel = path.relative_to(checkout.resolve())
            if path.is_file() and rel.suffix == ".py":
                info.update(file=rel.as_posix(), line=int(line))
                break
        except (ValueError, OSError, RuntimeError):
            continue
    return info


def propose(root, case):
    """Only rewrite a single unambiguous module-relative Path literal read."""
    info = case.get("diagnostic", {})
    if (
        case["profile"] != "external-cwd"
        or info.get("error") != "FileNotFoundError"
        or "file" not in info
    ):
        return
    path = root / info["file"]
    if (
        not path.resolve().is_relative_to(root.resolve())
        or not path.is_file()
        or path.stat().st_size > 500000
    ):
        return
    try:
        raw = path.read_bytes()
        source = raw.decode("utf8")
        tree = ast.parse(source)
    except (SyntaxError, UnicodeError):
        return
    if not any(
        isinstance(n, ast.ImportFrom)
        and n.module == "pathlib"
        and any(a.name == "Path" and not a.asname for a in n.names)
        for n in tree.body
    ):
        return
    candidates = []
    for call in ast.walk(tree):
        if not (
            isinstance(call, ast.Call)
            and isinstance(call.func, ast.Attribute)
            and call.func.attr in ("read_text", "read_bytes")
        ):
            continue
        node = call.func.value
        if not (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "Path"
            and len(node.args) == 1
            and not node.keywords
            and node.lineno == node.end_lineno == info["line"]
        ):
            continue
        arg = node.args[0]
        if (
            not isinstance(arg, ast.Constant)
            or not isinstance(arg.value, str)
            or not arg.value
            or "\x00" in arg.value
        ):
            continue
        target = Path(arg.value)
        if (
            target.is_absolute()
            or ".." in target.parts
            or not (path.parent / target).is_file()
        ):
            continue
        candidates.append(node)
    if len(candidates) != 1 or not raw.endswith(b"\n"):
        return
    node = candidates[0]
    lines = raw.splitlines(True)
    line = lines[node.lineno - 1]
    lines[node.lineno - 1] = (
        line[: node.col_offset]
        + b"(Path(__file__).resolve().parent / "
        + line[node.col_offset : node.end_col_offset]
        + b")"
        + line[node.end_col_offset :]
    )
    changed = b"".join(lines)
    diff = "".join(
        difflib.unified_diff(
            source.splitlines(True),
            changed.decode().splitlines(True),
            fromfile="a/" + info["file"],
            tofile="b/" + info["file"],
            n=2,
        )
    )
    return info["file"], changed, diff


def brief(r):
    if r.get("schema") == "receipt-suite/v1":
        from .evidence import comparison_brief

        return comparison_brief(r)
    lines = [
        f"Commit {r['commit']} on {r['platform']} | {r['verdict']}",
        f"Stable baseline: {r['stable_control']}",
    ]
    for c in r["cases"]:
        if c["verdict"] == "passed":
            continue
        d = c.get("diagnostic", {})
        location = f"{d['file']}:{d['line']}" if "file" in d else ""
        lines.append(
            f"{c['profile']} / {c['verdict']} / {d.get('error', c['status'])} {location}"
        )
        if c["verdict"] in ("sensitive", "output-drift"):
            lines.append(c["hint"])
    if r.get("repair"):
        lines.append("Candidate patch: " + r["repair"]["status"])
    return "\n".join(lines)[:4000]
