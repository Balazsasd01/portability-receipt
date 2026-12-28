"""Compare trusted Git commits without checking out either revision."""

import argparse
import ast
import json
import re
import subprocess
import sys
import tempfile
import time
from fnmatch import fnmatchcase
from pathlib import Path
from statistics import median

from .cli import InputError, archive_commit, execute, git, revision, unpack


def sample(proc, deadline):
    import psutil

    peak = cpu = samples = 0
    try:
        process = psutil.Process(proc.pid)
        while proc.poll() is None and time.monotonic() < deadline:
            with process.oneshot():
                times = process.cpu_times()
                peak = max(peak, process.memory_info().rss)
                cpu = max(cpu, times.user + times.system)
                samples += 1
            time.sleep(0.01)
    except psutil.Error:
        pass
    if not samples:
        return {}
    return {"cpu_ms": round(cpu * 1000), "rss_bytes": peak, "samples": samples}


def parameter_count(decorators):
    """Count explicit pytest case combinations without evaluating test code."""
    total = 1
    for decorator in decorators:
        if not isinstance(decorator, ast.Call):
            continue
        target = decorator.func
        if not (
            isinstance(target, ast.Attribute)
            and target.attr == "parametrize"
            and ast.unparse(target.value) in {"pytest.mark", "mark"}
        ):
            continue
        values = (
            decorator.args[1]
            if len(decorator.args) >= 2
            else next(
                (kw.value for kw in decorator.keywords if kw.arg == "argvalues"), None
            )
        )
        if not isinstance(values, (ast.List, ast.Tuple)) or any(
            isinstance(case, ast.Starred) for case in values.elts
        ):
            return None
        total *= len(values.elts)
    return total


def signals(fn, class_decorators=()):
    """Count checks and identify comparable assertion subjects without executing tests."""
    checks = skips = 0
    exact, loose, exceptions = set(), set(), set()
    for node in ast.walk(fn):
        if isinstance(node, ast.Assert):
            expr = node.test
            if isinstance(expr, ast.Constant) and expr.value:
                continue
            checks += 1
            if isinstance(expr, ast.Compare) and len(expr.ops) == 1:
                if isinstance(expr.ops[0], ast.Eq):
                    exact.add(ast.dump(expr.left))
                elif (
                    isinstance(expr.ops[0], ast.IsNot)
                    and isinstance(expr.comparators[0], ast.Constant)
                    and expr.comparators[0].value is None
                ):
                    loose.add(ast.dump(expr.left))
            elif isinstance(expr, (ast.Name, ast.Attribute, ast.Call, ast.Subscript)):
                loose.add(ast.dump(expr))
        elif isinstance(node, ast.Call):
            name = getattr(node.func, "attr", getattr(node.func, "id", ""))
            if name.startswith("assert") or name == "raises":
                checks += 1
                if node.args:
                    first = node.args[0]
                    if name in ("assertEqual", "assertListEqual", "assertDictEqual"):
                        exact.add(ast.dump(first))
                    if name in ("assertTrue", "assertIsNotNone"):
                        loose.add(ast.dump(first))
                    if name in ("raises", "assertRaises") and isinstance(
                        first, ast.Name
                    ):
                        exceptions.add(first.id)
            if name in ("skip", "skipif", "skipIf", "skipUnless", "xfail"):
                skips += 1
        elif isinstance(node, ast.Attribute) and node.attr in ("skip", "xfail"):
            # Bare decorators are not calls. Count them separately below.
            skips += int(node in fn.decorator_list)
    return (
        checks,
        skips,
        exact,
        loose,
        exceptions,
        parameter_count([*class_decorators, *fn.decorator_list]),
    )


def inventory(
    repo, sha, directory=None, pattern="test*.py", exclude=None, copy_file_links=False
):
    tests = {}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "tree"
        archive = Path(tmp) / "tree.tar"
        archive_commit(repo, sha, archive, exclude)
        unpack(archive, root, copy_file_links=copy_file_links)
        for path in (root / directory if directory else root).rglob("*.py"):
            if not (
                fnmatchcase(path.name, pattern)
                or (pattern == "test*.py" and path.match("*_test.py"))
            ):
                continue
            name = path.relative_to(root).as_posix()
            try:
                tree = ast.parse(path.read_bytes())
            except (SyntaxError, UnicodeError) as exc:
                raise InputError(f"Cannot parse {name}") from exc
            for scope in [tree] + [n for n in tree.body if isinstance(n, ast.ClassDef)]:
                prefix = name + "::" + (scope.name + "::" if scope is not tree else "")
                for fn in scope.body:
                    if isinstance(
                        fn, (ast.FunctionDef, ast.AsyncFunctionDef)
                    ) and fn.name.startswith("test"):
                        tests[prefix + fn.name] = signals(
                            fn, getattr(scope, "decorator_list", ())
                        )
    return tests


def compare_tests(old, new):
    findings = {}
    broad = {"Exception", "BaseException"}
    for key, (checks, skips, exact, loose, exceptions, cases) in old.items():
        if key not in new:
            findings[key] = "removed or renamed"
            continue
        count, ignored, strict, weak, caught, remaining = new[key]
        if ignored > skips:
            findings[key] = "new skip or xfail"
        elif count < checks:
            findings[key] = "fewer assertions"
        elif (exact - strict) & (weak - loose):
            findings[key] = "equality replaced by truth or presence check"
        elif (exceptions - caught - broad) and (caught - exceptions) & broad:
            findings[key] = "broader exception accepted"
        elif cases is not None and remaining is not None and remaining < cases:
            findings[key] = f"fewer explicit pytest cases ({cases} to {remaining})"
    return findings


def classify(report, compare):
    runs = [report["baseline"], report["control_repeat"]]
    if report["stable_control"]:
        return "pass"
    if (
        all(r["status"] == "failed" for r in runs)
        and runs[0]["exit_code"] == runs[1]["exit_code"]
        and runs[0].get("diagnostic") == runs[1].get("diagnostic")
    ):
        return "fail"
    return "unknown"


def locate(repo, base, head, check, *, fixing=False):
    """Bracket one monotonic transition on the first-parent chain."""
    chain = (
        git(repo, "rev-list", "--first-parent", head, stdout=subprocess.PIPE)
        .stdout.decode()
        .splitlines()
    )
    if base not in chain:
        raise InputError("Base must be on head's first-parent chain")
    left, right = 0, chain.index(base)
    before, after = ("fail", "pass") if fixing else ("pass", "fail")
    probes = []
    skipped = set()
    while right - left > 1:
        center = (left + right) // 2
        # Probe the nearest remaining revision if the midpoint couldn't run.
        candidates = (
            center + offset
            for distance in range(len(skipped) + 1)
            for offset in (-distance, distance)
        )
        mid = next(
            (i for i in candidates if left < i < right and i not in skipped), None
        )
        if mid is None or len(skipped) >= 8:
            blocked = next(i for i in sorted(skipped) if left < i < right)
            return {
                "blocked": chain[blocked],
                "older": chain[right],
                "newer": chain[left],
                "probes": probes,
            }
        state = check(chain[mid])
        probes.append({"commit": chain[mid], "state": state})
        if state == before:
            right = mid
        elif state == after:
            left = mid
        else:
            skipped.add(mid)
    if fixing:
        return {
            "first_fixed": chain[left],
            "last_failing": chain[right],
            "probes": probes,
        }
    return {"first_bad": chain[left], "last_good": chain[right], "probes": probes}


def guard(args):
    repo = args.repo
    base, head = [revision(repo, ref) for ref in (args.base, args.head)]
    if args.unittest or args.pytest:
        from .frozen import compare

        result = compare(args, base, head, locate)
        directory = Path(args.unittest or args.pytest)
        result["tests"] = compare_tests(
            inventory(
                repo,
                base,
                directory,
                args.pattern,
                args.exclude_dir,
                args.copy_file_links,
            ),
            inventory(
                repo,
                head,
                directory,
                args.pattern,
                args.exclude_dir,
                args.copy_file_links,
            ),
        )
        if result["tests"] and result["verdict"] == "passed":
            result["verdict"] = "review"
        return result
    if args.metrics:
        import psutil

        if not psutil:
            raise InputError("Install metrics extra")
    command = args.command[1:] if args.command[:1] == ["--"] else args.command

    def run(sha):
        return execute(
            repo,
            sha,
            command,
            [],
            args.timeout,
            args.compare_output,
            measure=args.metrics,
        )

    pairs = []
    for i in range(args.repeat):
        order = [base, head] if i % 2 == 0 else [head, base]
        pair = [run(s) for s in order]
        pairs.append(pair[::-1] if i % 2 else pair)
    result = {
        "base": base,
        "head": head,
        "tests": compare_tests(inventory(repo, base), inventory(repo, head)),
        "metrics": {},
        "runs": pairs,
    }
    states = [{classify(p[i], args.compare_output) for p in pairs} for i in (0, 1)]

    def outputs(i):
        return {
            (p[i]["baseline"]["stdout"]["sha256"], p[i]["baseline"]["stderr"]["sha256"])
            for p in pairs
        }

    verdict = "inconclusive"
    if states[0] == {"pass"} and (not args.compare_output or len(outputs(0)) == 1):
        if states[1] == {"fail"}:
            verdict = "regression"
            if args.bisect:
                result["bisect"] = locate(
                    repo,
                    base,
                    head,
                    lambda sha: classify(run(sha), args.compare_output),
                )
        elif states[1] == {"pass"} and (
            not args.compare_output or len(outputs(1)) == 1
        ):
            verdict = (
                "output-drift"
                if args.compare_output and outputs(0) != outputs(1)
                else "passed"
            )
            for key, floor in [
                ("duration_ms", 50),
                ("cpu_ms", 30),
                ("rss_bytes", 1048576),
            ]:
                values = [
                    [
                        p[i][label].get(key)
                        for p in pairs
                        for label in ("baseline", "control_repeat")
                    ]
                    for i in (0, 1)
                ]
                if any(None in v for v in values):
                    continue
                a, b = map(median, values)
                result["metrics"][key] = {
                    "before": a,
                    "after": b,
                    "increase": b - a >= max(floor, a * args.threshold / 100),
                }
    if verdict == "passed" and (
        result["tests"] or any(m["increase"] for m in result["metrics"].values())
    ):
        verdict = "review"
    result["verdict"] = verdict
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--base", required=True)
    parser.add_argument("--head", default="HEAD")
    search = parser.add_mutually_exclusive_group()
    search.add_argument(
        "--bisect", action="store_true", help="Locate a pass-to-fail transition"
    )
    search.add_argument(
        "--bisect-fix",
        action="store_true",
        help="Locate a fail-to-pass transition in a fixed suite",
    )
    parser.add_argument(
        "--build-version-file",
        type=Path,
        metavar="PATH",
        help="Run trusted pip wheel builds and copy a generated Python version file into each fixed-suite snapshot",
    )
    parser.add_argument(
        "--compile-messages",
        type=Path,
        metavar="LOCALE_DIR",
        help="Compile gettext PO files in each revision (requires the gettext extra)",
    )
    parser.add_argument(
        "--fail-on-skip",
        action="store_true",
        help="Require review if any fixed or native test is skipped",
    )
    parser.add_argument(
        "--pytest-no-autoload",
        action="store_true",
        help="Disable automatic discovery of installed pytest plugins",
    )
    parser.add_argument(
        "--pytest-plugin",
        action="append",
        default=[],
        metavar="MODULE",
        help="With --pytest-no-autoload, explicitly load a trusted plugin module (repeatable)",
    )
    parser.add_argument(
        "--pytest-start",
        metavar="UTC",
        help="Start each pytest trial at YYYY-MM-DDTHH:MM:SSZ with a ticking clock (clock extra)",
    )
    parser.add_argument(
        "--pytest-k",
        metavar="EXPR",
        help="Apply the same pytest -k expression to all runs",
    )
    parser.add_argument(
        "--pure-python-flag",
        metavar="PROJECT_PYTHON",
        help="Set a project-specific *_PYTHON switch to 1 in every test snapshot",
    )
    parser.add_argument(
        "--copy-file-links",
        action="store_true",
        help="Copy relative symlinks to regular files within each fixed-suite snapshot",
    )
    parser.add_argument(
        "--exclude-dir",
        metavar="NAME",
        help="Omit one top-level directory from fixed-suite snapshots",
    )
    parser.add_argument(
        "--require-fix",
        action="store_true",
        help="Require a failing fixed-suite test to pass on head",
    )
    engines = parser.add_mutually_exclusive_group()
    engines.add_argument(
        "--pytest", metavar="TEST_DIR", help="Compare fixed pytest tests"
    )
    engines.add_argument(
        "--unittest",
        metavar="TEST_DIR",
        help="Run a fixed test directory against both revisions",
    )
    parser.add_argument(
        "--suite-ref", help="Commit providing the fixed tests (default base)"
    )
    parser.add_argument(
        "--pattern", default="test*.py", help="unittest discovery pattern"
    )
    parser.add_argument("--metrics", action="store_true")
    parser.add_argument("--compare-output", action="store_true")
    parser.add_argument("--repeat", type=int, choices=range(1, 11), default=1)
    parser.add_argument("--timeout", type=float, default=30)
    parser.add_argument("--threshold", type=int, default=25)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--html", type=Path, help="Offline unittest comparison")
    parser.add_argument("--summary", type=Path, help="Markdown unittest comparison")
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if args.bisect_fix:
        args.require_fix = True
    if args.pytest_no_autoload and not args.pytest:
        parser.error("--pytest-no-autoload requires --pytest")
    if args.pytest_plugin and (
        not args.pytest_no_autoload
        or any(
            not re.fullmatch(r"[a-zA-Z_]\w*(?:\.[a-zA-Z_]\w*)*", name)
            for name in args.pytest_plugin
        )
    ):
        parser.error("--pytest-plugin requires --pytest-no-autoload and a module name")
    if args.pytest_start is not None:
        from datetime import datetime

        if not args.pytest:
            parser.error("--pytest-start requires --pytest")
        try:
            stamp = datetime.strptime(args.pytest_start, "%Y-%m-%dT%H:%M:%SZ")
            if stamp.strftime("%Y-%m-%dT%H:%M:%SZ") != args.pytest_start:
                raise ValueError
        except ValueError:
            parser.error("--pytest-start expects UTC in YYYY-MM-DDTHH:MM:SSZ format")
    if args.pytest_k is not None and (not args.pytest or not args.pytest_k.strip()):
        parser.error("--pytest-k requires --pytest and a nonempty expression")
    if args.pure_python_flag is not None and not re.fullmatch(
        r"[A-Z][A-Z0-9_]{0,55}_PYTHON", args.pure_python_flag
    ):
        parser.error("Expected an uppercase project flag ending in _PYTHON")
    if args.exclude_dir is not None:
        if not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]*", args.exclude_dir):
            parser.error("--exclude-dir requires a plain top-level directory name")
        if args.build_version_file:
            parser.error("Version builds require a full checkout without exclusions")
    if args.pytest:
        import importlib.util

        if args.pytest_start and importlib.util.find_spec("time_machine") is None:
            parser.error("Install portability-receipt[clock] in the runner environment")
        if importlib.util.find_spec("pytest") is None:
            parser.error(
                "Install portability-receipt[pytest] in the runner environment"
            )
    if (args.unittest or args.pytest) and (
        args.command or args.compare_output or args.metrics
    ):
        parser.error(
            "Use fixed suites separately from command, output comparison and metrics"
        )
    if not (args.unittest or args.pytest) and (
        args.exclude_dir
        or args.copy_file_links
        or args.pure_python_flag
        or args.build_version_file
        or args.compile_messages
        or args.bisect_fix
        or args.require_fix
        or args.fail_on_skip
        or args.suite_ref
        or args.pattern != "test*.py"
        or args.html
        or args.summary
    ):
        parser.error("Fixed suite options require --pytest or --unittest")
    outputs = [p.resolve() for p in (args.output, args.html, args.summary) if p]
    if len(set(outputs)) != len(outputs):
        parser.error("Use a different output path for each report format")
    if not 0 < args.timeout <= 600:
        parser.error("Expected a timeout greater than zero and at most 600 seconds")
    try:
        result = guard(args)
        if args.html or args.summary:
            from .frozen import publish

            publish(result, args.html, args.summary)
        raw = json.dumps(result, indent=2)
        if args.output:
            args.output.write_text(raw, encoding="utf8")
        print(raw)
        return {"passed": 0, "inconclusive": 3, "review": 4}.get(result["verdict"], 2)
    except (InputError, OSError, ImportError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
