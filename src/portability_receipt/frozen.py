"""Compare the same unittest suite across independent Git snapshots."""

import json
import re
import shutil
import tempfile
from pathlib import Path

from .cli import InputError, archive_commit, revision, run_case, unpack


def compare(args, base, head, locate):
    relative = Path(args.unittest or args.pytest)
    if (
        relative.anchor
        or not relative.parts
        or ".." in relative.parts
        or ":" in str(relative)
    ):
        raise InputError("Choose a test subdirectory inside the repository")
    ref = revision(args.repo, args.suite_ref) if args.suite_ref else base
    with tempfile.TemporaryDirectory(prefix="receipt-suite-") as temp:
        root = Path(temp).resolve()
        archive = root / "revision.tar"
        archive_commit(args.repo, ref, archive)
        unpack(archive, root / "reference")
        source = root / "reference" / relative
        if not source.is_dir():
            raise InputError("Missing test directory at suite revision")
        work = root / "trial"
        output = work / "outcomes.json"
        command = [
            "{python}",
            "-I",
            str(
                Path(__file__)
                .with_name("_pytest_runner.py" if args.pytest else "_suite.py")
                .resolve()
            ),
            relative.as_posix(),
            args.pattern,
            str(output),
        ]

        def run(sha, native=False):
            archive_commit(args.repo, sha, archive)
            trials = []
            for _ in range(max(2, args.repeat)):
                if work.exists():
                    shutil.rmtree(work)
                case = run_case(
                    archive,
                    work,
                    "baseline",
                    command,
                    args.timeout,
                    suite=None if native else (source, relative),
                )
                if case["status"] != "passed":
                    return {"status": case["status"], "tests": {}}
                if not output.is_file() or output.stat().st_size > 8_000_000:
                    return {"status": "missing or oversized result", "tests": {}}
                records = json.loads(output.read_text(encoding="utf8"))
                if not isinstance(records, dict) or not all(
                    isinstance(v, str) for v in records.values()
                ):
                    raise InputError("Malformed unittest result")
                trials.append(records)
            if not trials[0]:
                return {"status": "empty", "tests": {}}
            if any(t != trials[0] for t in trials):
                return {"status": "unstable", "tests": {}}
            return {"status": "stable", "tests": trials[0]}

        old, new = run(base), run(head)
        native = new if ref == head else run(head, native=True)
        rows = []
        failures = {}
        uncertain = old["status"] != "stable" or new["status"] != "stable"
        for name in sorted(old["tests"].keys() | new["tests"].keys()):
            before = old["tests"].get(name, "missing")
            after = new["tests"].get(name, "missing")
            change = "unchanged"
            if before == "pass" and after.startswith("fail:"):
                failures[name] = after
                change = "regression"
            elif before.startswith("fail:") and after == "pass":
                change = "fixed"
            elif before != after or before not in ("pass", "skip", "xfail"):
                change = "uncertain"
                uncertain = True
            rows.append(
                {
                    "test": name,
                    "base": before,
                    "head": after,
                    "native": native["tests"].get(name, "missing"),
                    "change": change,
                }
            )
        for name in sorted(
            native["tests"].keys() - (old["tests"].keys() | new["tests"].keys())
        ):
            rows.append(
                {
                    "test": name,
                    "base": "missing",
                    "head": "missing",
                    "native": native["tests"][name],
                    "change": "new",
                }
            )
        verdict = "passed"
        if failures:
            verdict = "regression"
        elif (
            uncertain
            or "pass" not in old["tests"].values()
            and not any(r["change"] == "fixed" for r in rows)
        ):
            verdict = "inconclusive"
        elif (
            native["status"] != "stable"
            or any(v not in ("pass", "skip", "xfail") for v in native["tests"].values())
            or any(r["head"] == "pass" and r["native"] != "pass" for r in rows)
        ):
            verdict = "review"
        result = {
            "schema": "receipt-suite/v1",
            "runner": "pytest" if args.pytest else "unittest",
            "base": base,
            "head": head,
            "suite": ref,
            "directory": relative.as_posix(),
            "pattern": args.pattern,
            "trials": max(2, args.repeat),
            "status": {
                "base": old["status"],
                "head": new["status"],
                "native": native["status"],
            },
            "verdict": verdict,
            "rows": rows,
            "native_tests": native["tests"],
        }
        if args.bisect and failures:

            def check(sha):
                records = run(sha)["tests"]
                if all(records.get(k) == v for k, v in failures.items()):
                    return "fail"
                if all(records.get(k) == "pass" for k in failures):
                    return "pass"
                return "unknown"

            result["bisect"] = locate(args.repo, base, head, check)
        return result


def label(test):
    name, bracket, params = test.partition("[")
    name = re.split(r"::|\.", name)[-1]
    words = name.removeprefix("test_").replace("_", " ").strip() or name
    return words[:1].upper() + words[1:] + bracket + params


def outcome(value):
    return {
        "fail:AssertionError": "Assertion failed",
        "pass": "Passed",
        "skip": "Skipped",
        "xfail": "Expected failure",
        "missing": "Not reported",
        "unexpected-success": "Unexpected pass",
    }.get(value, value.replace("fail:", "Failed: ").replace("error:", "Error: "))


def safe_cell(value):
    return re.sub(r"[^\w .:-]", "_", value)[:240]


def publish(result, html, summary):
    if html:
        from .reports import offline_template

        template = offline_template("comparison.html")
        payload = json.dumps(result, ensure_ascii=True).replace("<", r"\u003c")
        labels = {
            "names": [label(row["test"]) for row in result["rows"]],
            "outcomes": {
                v: outcome(v)
                for row in result["rows"]
                for v in (row["base"], row["head"], row["native"])
            },
        }
        display = json.dumps(labels, ensure_ascii=True).replace("<", r"\u003c")
        html.write_text(
            template.replace("/*DATA*/", payload + ", display=" + display),
            encoding="utf8",
        )
    if summary:
        lines = [
            f"## Regression Guard: {result['verdict']}",
            f"Base `{result['base'][:12]}` to head `{result['head'][:12]}` with tests from `{result['suite'][:12]}`",
            "",
            ", ".join(f"{key} **{value}**" for key, value in result["status"].items()),
            "",
        ]
        changes = [
            r
            for r in result["rows"]
            if r["change"] != "unchanged" or r["native"] != r["head"]
        ]
        lines.append(
            f"Test IDs compared: {len(result['rows'])}. Differences: {len(changes)}."
        )
        if changes:
            lines.extend(
                [
                    "",
                    "| Test | Base | Head | Native tests | Change |",
                    "|---|---|---|---|---|",
                ]
            )
            for row in changes[:50]:
                cells = [
                    label(row["test"]),
                    *(outcome(row[k]) for k in ("base", "head", "native")),
                    row["change"],
                ]
                lines.append("| " + " | ".join(safe_cell(v) for v in cells) + " |")
            lines.extend(["", "<details><summary>Test identifiers</summary>", ""])
            lines.extend(f"- `{safe_cell(r['test'])}`" for r in changes[:50])
            lines.append("</details>")
        if result.get("tests"):
            lines.extend(["", "### Test changes to review", ""])
            for name, reason in list(result["tests"].items())[:50]:
                lines.append(f"- `{safe_cell(name)}` {reason}")
        summary.write_text("\n".join(lines) + "\n", encoding="utf8")
