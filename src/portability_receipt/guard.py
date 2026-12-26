"""Compare trusted Git commits without checking out either revision."""

import argparse
import ast
import json
import subprocess
import sys
import tempfile
import time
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


def inventory(repo, sha):
    tests = {}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "tree"
        archive = Path(tmp) / "tree.tar"
        archive_commit(repo, sha, archive)
        unpack(archive, root)
        for path in root.rglob("*.py"):
            if not (path.match("test*.py") or path.match("*_test.py")):
                continue
            name = path.relative_to(root).as_posix()
            try:
                tree = ast.parse(path.read_bytes())
            except (SyntaxError, UnicodeError) as exc:
                raise InputError(f"Cannot parse {name}") from exc
            for scope in [tree] + [n for n in tree.body if isinstance(n, ast.ClassDef)]:
                prefix = name + "::" + (scope.name + "::" if scope is not tree else "")
                for fn in scope.body:
                    if not isinstance(
                        fn, (ast.FunctionDef, ast.AsyncFunctionDef)
                    ) or not fn.name.startswith("test"):
                        continue
                    checks = skips = 0
                    for node in ast.walk(fn):
                        if isinstance(node, ast.Assert) and not (
                            isinstance(node.test, ast.Constant) and node.test.value
                        ):
                            checks += 1
                        if isinstance(node, ast.Attribute):
                            checks += (
                                node.attr.startswith("assert") or node.attr == "raises"
                            )
                            skips += (
                                node.attr.startswith("skip") or node.attr == "xfail"
                            )
                    tests[prefix + fn.name] = (checks, skips)
    return tests


def compare_tests(old, new):
    findings = {}
    for key, (checks, skips) in old.items():
        if key not in new:
            findings[key] = "removed or renamed"
        elif new[key][1] > skips:
            findings[key] = "new skip or xfail"
        elif new[key][0] < checks:
            findings[key] = "fewer assertions"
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


def locate(repo, good, bad, check):
    chain = (
        git(repo, "rev-list", "--first-parent", bad, stdout=subprocess.PIPE)
        .stdout.decode()
        .splitlines()
    )
    if good not in chain:
        raise InputError("Base must be on head's first-parent chain")
    left, right = 0, chain.index(good)
    while right - left > 1:
        mid = (left + right) // 2
        state = check(chain[mid])
        if state == "unknown":
            return {"blocked": chain[mid]}
        if state == "pass":
            right = mid
        else:
            left = mid
    return {"first_bad": chain[left], "last_good": chain[right]}


def guard(args):
    repo = args.repo
    base, head = [revision(repo, ref) for ref in (args.base, args.head)]
    if args.unittest or args.pytest:
        from .frozen import compare

        return compare(args, base, head, locate)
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
    parser.add_argument("--bisect", action="store_true")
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
    if args.pytest:
        import importlib.util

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
        args.suite_ref or args.pattern != "test*.py" or args.html or args.summary
    ):
        parser.error("--suite-ref, --pattern, --html and --summary require --unittest")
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
