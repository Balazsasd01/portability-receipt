"""Compare the same unittest suite across independent Git snapshots."""

import gettext
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from .cli import InputError, archive_commit, git, revision, run_case, unpack

HINTS = {
    "collection": "pytest could not collect tests. Reproduce collection with pytest --collect-only in the affected checkout.",
    "missing_module": "An import failed during collection. Check the project's test dependencies and generated files.",
    "missing_version_file": "A missing module matches the project's version-file setting. Check the upstream build step that generates version metadata.",
    "asyncio_config": "pytest rejected asyncio_mode. Check that the project environment includes a compatible pytest-asyncio plugin.",
    "warning_filter_import": "pytest could not import a warning category. Check filterwarnings and install the package that defines that warning in the test environment.",
    "configuration": "pytest stopped on a configuration warning. Check the project's pytest options and plugin versions.",
    "interrupted": "pytest was interrupted before the suite completed. Check collection and runner logs.",
    "internal": "pytest stopped with an internal error. Check plugin compatibility in the project environment.",
    "usage": "pytest rejected its arguments or configuration. Check the test directory and pytest options.",
    "session_failed": "pytest exited with a failure despite no recorded test failures. Check session hooks and project-wide policies such as coverage thresholds when running a subset.",
    "runner": "The runner stopped before it could record test results.",
    "timeout": "The trial exceeded its time limit. Check for blocked tests before increasing --timeout.",
    "empty": "No tests were discovered. Check the test directory and --pattern.",
    "unstable": "Repeated trials disagreed. Check for shared state and order-dependent tests.",
}


def build_version(repo, sha, path, timeout):
    """Run a trusted project build away from the test suite and original checkout."""
    with tempfile.TemporaryDirectory(prefix="receipt-build-") as tmp:
        root = Path(tmp).resolve()
        source = root / "source"
        git(
            root,
            "clone",
            "-q",
            "--local",
            "--no-hardlinks",
            "--no-checkout",
            "--",
            str(repo.resolve()),
            str(source),
        )
        git(source, "checkout", "-q", "--detach", sha)
        target = source / path
        if target.exists() or not target.parent.is_dir() or target.resolve() != target:
            raise InputError(
                "Expected a missing version file inside an existing source directory"
            )
        try:
            subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-m",
                    "pip",
                    "--isolated",
                    "--disable-pip-version-check",
                    "wheel",
                    "--no-index",
                    "--no-deps",
                    "--no-build-isolation",
                    "--no-cache-dir",
                    "--wheel-dir",
                    str(root / "dist"),
                    ".",
                ],
                cwd=source,
                timeout=timeout,
                check=True,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except subprocess.TimeoutExpired as exc:
            raise InputError(f"Build timed out at {sha[:12]}") from exc
        except subprocess.CalledProcessError as exc:
            raise InputError(
                f"Build failed at {sha[:12]}. Check pip and install the project's build requirements."
            ) from exc
        if (
            target.resolve() != target
            or not target.is_file()
            or not 0 < target.stat().st_size <= 1048576
        ):
            raise InputError(
                f"Expected a generated version module of at most 1 MiB at {sha[:12]}"
            )
        return target.read_bytes()


def compile_messages(archive, directory, suite, copy_file_links=False):
    if (
        directory.anchor
        or not directory.parts
        or ".." in directory.parts
        or ":" in str(directory)
        or directory.is_relative_to(suite)
        or suite.is_relative_to(directory)
    ):
        raise InputError(
            "Choose a locale directory inside the repository separate from the suite"
        )
    try:
        import polib
    except ImportError as exc:
        raise InputError(
            "Install portability-receipt[gettext] to compile translations"
        ) from exc

    catalogs = {}
    with tempfile.TemporaryDirectory(prefix="receipt-catalogs-") as tmp:
        root = Path(tmp) / "snapshot"
        unpack(archive, root, copy_file_links=copy_file_links)
        for po in sorted((root / directory).glob("*/LC_MESSAGES/*.po")):
            target = po.with_suffix(".mo")
            if target.exists():
                raise InputError("Refusing to overwrite a committed MO catalog")
            try:
                content = polib.pofile(str(po), check_for_duplicates=True).to_binary()
                gettext.GNUTranslations(io.BytesIO(content))
            except (OSError, ValueError, LookupError, TypeError, SyntaxError) as exc:
                raise InputError(f"Cannot compile {po.relative_to(root)}") from exc
            catalogs[target.relative_to(root)] = content
    if not catalogs:
        raise InputError("Expected locale/<language>/LC_MESSAGES/*.po catalogs")
    return catalogs


def compare(args, base, head, locate):
    relative = Path(args.unittest or args.pytest)
    if (
        relative.anchor
        or not relative.parts
        or ".." in relative.parts
        or ":" in str(relative)
    ):
        raise InputError("Choose a test subdirectory inside the repository")
    if args.exclude_dir and relative.parts[0].casefold() == args.exclude_dir.casefold():
        raise InputError("Cannot exclude the test suite")
    ref = revision(args.repo, args.suite_ref) if args.suite_ref else base
    with tempfile.TemporaryDirectory(prefix="receipt-suite-") as temp:
        root = Path(temp).resolve()
        archive = root / "revision.tar"
        archive_commit(args.repo, ref, archive, args.exclude_dir)
        unpack(archive, root / "reference", copy_file_links=args.copy_file_links)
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

        if args.pytest_k:
            command.append(args.pytest_k)
        path = args.build_version_file
        if path and (
            path.anchor
            or path.suffix != ".py"
            or ":" in str(path)
            or ".." in path.parts
            or ".git" in path.parts
            or path.is_relative_to(relative)
        ):
            raise InputError(
                "Choose a relative .py version file outside the test suite"
            )
        if (
            path
            and git(
                args.repo,
                "rev-parse",
                "--is-shallow-repository",
                stdout=subprocess.PIPE,
            ).stdout.strip()
            == b"true"
        ):
            raise InputError("Use a full clone with tags for version builds")
        generated = {}
        translations = {}

        test_env = {}
        if args.pure_python_flag:
            test_env[args.pure_python_flag] = "1"
        if args.pytest_start:
            test_env["RECEIPT_PYTEST_START"] = args.pytest_start
        if args.pytest_no_autoload:
            test_env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
            if args.pytest_plugin:
                test_env["PYTEST_PLUGINS"] = ",".join(args.pytest_plugin)

        def run(sha, native=False):
            archive_commit(args.repo, sha, archive, args.exclude_dir)
            if args.compile_messages and sha not in translations:
                translations[sha] = compile_messages(
                    archive, args.compile_messages, relative, args.copy_file_links
                )
            patch = None
            if path:
                if sha not in generated:
                    generated[sha] = build_version(args.repo, sha, path, args.timeout)
                patch = (path, generated[sha])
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
                    patch=patch,
                    custom={"baseline": test_env},
                    catalogs=translations.get(sha),
                    copy_file_links=args.copy_file_links,
                    suite=None if native else (source, relative),
                )
                if case["status"] != "passed":
                    reason = case["status"]
                    if args.pytest and reason == "failed":
                        reason = "runner"
                        if output.is_file() and output.stat().st_size <= 64:
                            code = output.read_text(encoding="ascii", errors="replace")
                            if code in HINTS:
                                reason = code
                    return {"status": case["status"], "tests": {}, "reason": reason}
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
        if args.pure_python_flag:
            result["pure_python_flag"] = args.pure_python_flag
        if args.pytest_no_autoload:
            result["pytest_plugins"] = args.pytest_plugin
        if args.copy_file_links:
            result["copy_file_links"] = True
        if args.require_fix:
            result["require_fix"] = True
            if result["verdict"] == "passed" and not any(
                r["change"] == "fixed" for r in rows
            ):
                result["verdict"] = "review"
        if args.pytest_start:
            result["pytest_start"] = args.pytest_start
        if args.pytest_k:
            result["pytest_k"] = args.pytest_k
        if args.exclude_dir:
            result["exclude_dir"] = args.exclude_dir
        skips = {
            name: list(run_data["tests"].values()).count("skip")
            for name, run_data in (("base", old), ("head", new), ("native", native))
        }
        if args.fail_on_skip:
            result["fail_on_skip"] = True
            if any(skips.values()) and result["verdict"] == "passed":
                result["verdict"] = "review"
        result["skipped"] = skips
        diagnostics = {}
        for role, run_data in (("base", old), ("head", new), ("native", native)):
            reason = run_data.get("reason", run_data["status"])
            if reason in HINTS:
                diagnostics[role] = {"code": reason, "hint": HINTS[reason]}
        if diagnostics:
            result["diagnostics"] = diagnostics
        if args.bisect_fix:
            failures = {r["test"]: r["base"] for r in rows if r["change"] == "fixed"}
        if (args.bisect or args.bisect_fix) and failures:

            def check(sha):
                records = run(sha)["tests"]
                if all(records.get(k) == v for k, v in failures.items()):
                    return "fail"
                if all(records.get(k) == "pass" for k in failures):
                    return "pass"
                return "unknown"

            result["bisect"] = locate(
                args.repo, base, head, check, fixing=args.bisect_fix
            )
        if result.get("bisect", {}).get("blocked") and result["verdict"] == "passed":
            result["verdict"] = "review"
        if translations:
            result["gettext"] = {
                "directory": args.compile_messages.as_posix(),
                "catalogs": {sha: len(files) for sha, files in translations.items()},
            }
        if path:
            result["build"] = {
                "version_file": path.as_posix(),
                "sha256": {
                    sha: hashlib.sha256(data).hexdigest()
                    for sha, data in generated.items()
                },
            }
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


def comparison_html(result):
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
    return template.replace("/*DATA*/", payload + ", display=" + display)


def publish(result, html, summary):
    if html:
        html.write_text(comparison_html(result), encoding="utf8")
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
        if search := result.get("bisect"):
            if "blocked" in search:
                lines.append(
                    f"Unresolved between `{search['older']}` and `{search['newer']}`."
                )
            elif "first_fixed" in search:
                lines.append(
                    f"Last failing `{search['last_failing']}`, first fixed `{search['first_fixed']}`."
                )
            else:
                lines.append(
                    f"Last passing `{search['last_good']}`, first failing `{search['first_bad']}`."
                )
            for probe in search["probes"]:
                lines.append(f"- `{probe['commit']}` {probe['state']}")
        if result.get("require_fix"):
            lines.append(
                f"Required fix check: {sum(row['change'] == 'fixed' for row in result['rows'])} failing tests now pass."
            )
        if "pytest_plugins" in result:
            plugins = ", ".join(safe_cell(name) for name in result["pytest_plugins"])
            lines.append(
                f"Plugin autoload disabled. Explicit modules: {plugins or 'none'}."
            )
        if result.get("copy_file_links"):
            lines.append("Internal file links were read as independent copies.")
        for key in ("pytest_k", "pytest_start", "exclude_dir", "pure_python_flag"):
            if key in result:
                lines.append(f"{key}: {safe_cell(result[key])}")
        if "skipped" in result:
            lines.append(
                "Skipped: "
                + ", ".join(
                    f"{key} {count}" for key, count in result["skipped"].items()
                )
            )
        if "build" in result:
            lines.append(
                f"Generated version module: {safe_cell(result['build']['version_file'])}"
            )
        for role, diagnostic in result.get("diagnostics", {}).items():
            lines.append(f"- **{role}** {diagnostic['hint']}")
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
