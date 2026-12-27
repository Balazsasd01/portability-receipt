"""Read-only views of a saved fixed-suite comparison."""

import re
from collections import Counter

CHANGES = ("regression", "fixed", "uncertain", "unchanged", "new")
FIELDS = ("test", "base", "head", "native", "change")
BOUNDARIES = (
    "first_bad",
    "last_good",
    "first_fixed",
    "last_failing",
    "blocked",
    "older",
    "newer",
)


def commit_id(value):
    return isinstance(value, str) and re.fullmatch(
        r"[a-f0-9]{40}(?:[a-f0-9]{24})?", value
    )


def validate(data):
    if (
        data.get("schema") != "receipt-suite/v1"
        or not all(commit_id(data.get(key)) for key in ("base", "head", "suite"))
        or data.get("verdict") not in ("passed", "review", "regression", "inconclusive")
        or not isinstance(data.get("rows"), list)
    ):
        raise ValueError("Invalid fixed-suite report")
    for row in data["rows"]:
        if (
            not isinstance(row, dict)
            or not all(isinstance(row.get(k), str) for k in FIELDS)
            or row["change"] not in CHANGES
        ):
            raise ValueError("Invalid test outcome")
    search = data.get("bisect", {})
    if not isinstance(search, dict) or any(
        not commit_id(search[k]) for k in BOUNDARIES if k in search
    ):
        raise ValueError("Invalid search boundary")
    return data


def hidden(row):
    return row["change"] == "regression" and row["native"] == "pass"


def diagnostics(data):
    # Only use messages shipped with this installation, never free-form report text.
    from .frozen import HINTS

    findings = data.get("diagnostics")
    grouped = {}
    if isinstance(findings, dict):
        for role in ("base", "head", "native"):
            item = findings.get(role)
            code = item.get("code") if isinstance(item, dict) else None
            if isinstance(code, str) and code in HINTS:
                grouped.setdefault(code, []).append(role)
    return [
        {"code": code, "roles": roles, "hint": HINTS[code]}
        for code, roles in grouped.items()
    ]


def summary(data):
    rows = data["rows"]
    search = data.get("bisect", {})
    return {
        "base": data["base"],
        "head": data["head"],
        "suite": data["suite"],
        "verdict": data["verdict"],
        "test_ids": len(rows),
        "diagnostics": diagnostics(data),
        "native_passed": sum(row["native"] == "pass" for row in rows),
        "hidden_regressions": sum(hidden(row) for row in rows),
        "review_signals": len(data["tests"])
        if isinstance(data.get("tests"), dict)
        else 0,
        "changes": dict(Counter(row["change"] for row in rows)),
        "skipped": {
            role: sum(row[role] == "skip" for row in rows)
            for role in ("base", "head", "native")
        },
        "boundary": {k: search[k] for k in BOUNDARIES if k in search},
    }


def comparison_brief(data):
    info = summary(data)
    lines = [
        f"Comparison {info['base'][:12]} to {info['head'][:12]} | {info['verdict']}",
        f"Tests from {info['suite'][:12]} | {info['test_ids']} test IDs",
    ]
    for problem in info["diagnostics"]:
        lines.append(f"{', '.join(problem['roles'])}: {problem['hint']}")
    lines.append(f"Passing native tests: {info['native_passed']}")
    if info["hidden_regressions"]:
        lines.append(
            f"Regressions with passing native tests: {info['hidden_regressions']}"
        )
    if info["review_signals"]:
        lines.append(f"Test changes to review: {info['review_signals']}")
    lines.extend(f"{k}: {v}" for k, v in sorted(info["changes"].items()))
    lines.extend(f"{k}: {v}" for k, v in info["boundary"].items())
    lines.extend(f"Skipped on {k}: {v}" for k, v in info["skipped"].items() if v)
    return "\n".join(lines)


def page(data, change="differences", offset=0, limit=20):
    if not 1 <= limit <= 50 or offset < 0:
        raise ValueError("Choose limit 1 to 50 and a nonnegative offset")
    if change not in (*CHANGES, "all", "differences", "skipped", "hidden"):
        raise ValueError("Unknown test filter")

    def matches(row):
        if change == "all":
            return True
        if change == "differences":
            return row["change"] != "unchanged" or row["native"] != row["head"]
        if change == "skipped":
            return "skip" in (row["base"], row["head"], row["native"])
        if change == "hidden":
            return hidden(row)
        return row["change"] == change

    total = 0
    records = []
    for row in data["rows"]:
        if not matches(row):
            continue
        total += 1
        if total <= offset or len(records) >= limit:
            continue
        item = {key: row[key][:512] for key in FIELDS}
        if any(len(row[key]) > 512 for key in FIELDS):
            item["truncated"] = True
        records.append(item)
    return {
        "total": total,
        "offset": offset,
        "rows": records,
        "next_offset": offset + limit if offset + limit < total else None,
    }
