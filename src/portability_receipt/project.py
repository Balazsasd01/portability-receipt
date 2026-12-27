"""Index Python imports or compare local wheels in fresh virtual environments."""

import argparse
import ast
import hashlib
import importlib.util
import json
import platform
import subprocess
import tempfile
import venv
from pathlib import Path

from .cli import InputError, archive_commit, plan, revision, unpack


def imports(path, module, cache):
    data = path.read_bytes()
    key = hashlib.sha256(module.encode() + b"\0" + data).hexdigest()
    saved = cache / key
    if saved.exists():
        return json.loads(saved.read_text())
    refs = set()
    for node in ast.walk(ast.parse(data)):
        if isinstance(node, ast.Import):
            refs.update(a.name for a in node.names)
        if isinstance(node, ast.ImportFrom):
            name = node.module or ""
            if node.level:
                try:
                    name = importlib.util.resolve_name(
                        "." * node.level + name, module.rpartition(".")[0]
                    )
                except ImportError:
                    continue
            refs.add(name)
            refs.update(name + "." + a.name for a in node.names)
    saved.write_text(json.dumps(sorted(refs)))
    return sorted(refs)


def context(root, entry, cache, budget):
    cache.mkdir(parents=True, exist_ok=True)
    modules = {}
    for path in root.rglob("*.py"):
        rel = path.relative_to(root).as_posix()
        key = rel.removeprefix("src/")[:-3].replace("/", ".")
        modules[key] = (rel, key)
        if key.endswith(".__init__"):
            modules[key[:-9]] = (rel, key)
    nodes = {rel: key for rel, key in modules.values()}
    if entry not in nodes:
        raise InputError("Expected a committed Python file")
    queue = [entry]
    graph = {}
    selected = []
    used = 0
    while queue:
        name = queue.pop(0)
        if name in graph:
            continue
        path = root / name
        refs = imports(path, nodes[name], cache)
        graph[name] = sorted({modules[r][0] for r in refs if r in modules} - {name})
        queue.extend(graph[name])
        size = path.stat().st_size
        if used + size <= budget:
            used += size
            selected.append(name)
    return {
        "graph": graph,
        "selected": selected,
        "bytes": used,
        "reachable_bytes": sum((root / n).stat().st_size for n in graph),
    }


def pytest_trial(python, root, script, output, environment):
    """Run from a fresh source snapshot with the selected environment's pytest."""
    runner = Path(__file__).with_name("_pytest_runner.py").resolve()
    try:
        process = subprocess.run(
            [python, "-I", str(runner), script, "test*.py", str(output)],
            cwd=root,
            env=environment,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=120,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return "test-timeout", {}
    if process.returncode or not output.is_file() or output.stat().st_size > 8_000_000:
        return "runner-failed", {}
    try:
        tests = json.loads(output.read_bytes())
    except ValueError:
        return "runner-failed", {}
    if not isinstance(tests, dict) or not all(
        isinstance(v, str) for v in tests.values()
    ):
        return "runner-failed", {}
    return trial_status(tests), tests


def trial_status(tests):
    if not tests:
        return "empty"
    if any(v not in ("pass", "skip", "xfail") for v in tests.values()):
        return "test-failed"
    if "pass" not in tests.values():
        return "no-passes"
    return "passed"


def compare_matrix(rows):
    if len(rows) < 2 or any(not r.get("tests") for r in rows):
        return None
    ids = sorted(set().union(*(row["tests"] for row in rows)))
    changes = []
    for name in ids:
        outcomes = [r["tests"].get(name, "missing") for r in rows]
        if len(set(outcomes)) > 1:
            changes.append({"test": name, "outcomes": outcomes})
    return changes


def installed_packages(python, folder):
    process = subprocess.run(
        [
            python,
            "-I",
            "-m",
            "pip",
            "--isolated",
            "list",
            "--format=json",
            "--disable-pip-version-check",
            "--no-index",
        ],
        cwd=folder,
        capture_output=True,
        timeout=120,
        check=True,
    )
    return {pkg["name"]: pkg["version"] for pkg in json.loads(process.stdout)}


def matrix(archive, wheels, script, *, pytest=False, shared=()):
    results = []
    for wheel in [*wheels, *shared]:
        if not wheel.is_file() or wheel.suffix.lower() != ".whl":
            raise InputError("Expected a local wheel file")
    for wheel in wheels:
        with tempfile.TemporaryDirectory() as tmp:
            root, _, first_env = plan(Path(tmp), "baseline")
            unpack(archive, root)
            if Path(script).anchor or ".." in Path(script).parts or ":" in script:
                raise InputError("Expected a relative path inside the snapshot")
            target = (root / script).resolve()
            if not target.is_relative_to(root.resolve()) or not target.is_file():
                raise InputError("Expected a committed file")
            env = venv.EnvBuilder(with_pip=True)
            folder = Path(tmp) / "env"
            env.create(folder)
            python = env.ensure_directories(folder).env_exe
            steps = {
                "install": [
                    "-m",
                    "pip",
                    "--isolated",
                    "install",
                    "--no-index",
                    "--find-links",
                    str(wheel.resolve().parent),
                    "--only-binary=:all:",
                    str(wheel.resolve()),
                    *(str(w.resolve()) for w in shared),
                ],
                "check": ["-m", "pip", "check"],
                "test": [str(target)],
            }
            if pytest:
                del steps["test"]
            status = "passed"
            for step, cmd in steps.items():
                try:
                    result = subprocess.run(
                        [python, "-I", *cmd] if step != "test" else [python, *cmd],
                        cwd=root,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        timeout=120,
                        check=False,
                    )
                except subprocess.TimeoutExpired:
                    status = step + "-timeout"
                    break
                if result.returncode:
                    status = step + "-failed"
                    break
            row = {"wheel": wheel.name}
            if pytest and status == "passed":
                try:
                    row["installed"] = installed_packages(python, folder)
                except (subprocess.SubprocessError, ValueError):
                    results.append({"wheel": wheel.name, "status": "inventory-failed"})
                    continue
                with wheel.open("rb") as stream:
                    digest = hashlib.sha256()
                    for block in iter(lambda: stream.read(1024 * 1024), b""):
                        digest.update(block)
                    row["sha256"] = digest.hexdigest()
                first = pytest_trial(
                    python, root, script, Path(tmp) / "first.json", first_env
                )
                repeat_root, _, repeat_env = plan(Path(tmp) / "repeat", "baseline")
                unpack(archive, repeat_root)
                second = pytest_trial(
                    python, repeat_root, script, Path(tmp) / "second.json", repeat_env
                )
                if first != second:
                    status = "unstable"
                else:
                    status, row["tests"] = first
            row["status"] = status
            results.append(row)
    return results


def render_matrix(result, output):
    from .reports import offline_template

    payload = json.dumps(result, ensure_ascii=True).replace("<", r"\u003c")
    output.write_text(
        offline_template("matrix.html").replace("/*DATA*/", payload), encoding="utf8"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["context", "matrix"])
    parser.add_argument("script")
    parser.add_argument("--wheel", type=Path, action="append")
    parser.add_argument(
        "--with-wheel",
        type=Path,
        action="append",
        default=[],
        help="Additional local wheel installed with every candidate",
    )
    parser.add_argument(
        "--pytest",
        action="store_true",
        help="Repeat a committed pytest file in each wheel environment",
    )
    parser.add_argument("--budget", type=int, default=50000)
    parser.add_argument("--ref", default="HEAD")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--html", type=Path, help="Offline pytest matrix report")
    args = parser.parse_args()
    if args.html and (args.action != "matrix" or not args.pytest):
        parser.error("--html requires matrix with --pytest")
    if args.html and args.output and args.html.resolve() == args.output.resolve():
        parser.error("Choose different paths for HTML and JSON")
    if args.action != "matrix" and (args.pytest or args.with_wheel):
        parser.error("--pytest and --with-wheel require matrix")
    if args.action == "matrix" and args.pytest and not args.script.endswith(".py"):
        parser.error("Choose a committed Python test file")
    repo = Path.cwd()
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / "repo.tar"
        sha = revision(repo, args.ref)
        archive_commit(repo, sha, archive)
        result = {"commit": sha}
        if args.action == "context":
            root = Path(tmp) / "tree"
            unpack(archive, root)
            result.update(
                context(root, args.script, repo / ".receipt" / "index", args.budget)
            )
        else:
            if not args.wheel:
                parser.error("Provide --wheel for each trusted distribution")
            try:
                result["matrix"] = matrix(
                    archive,
                    args.wheel,
                    args.script,
                    pytest=args.pytest,
                    shared=args.with_wheel,
                )
            except InputError as exc:
                parser.error(str(exc))
            if args.pytest:
                result.update(
                    {
                        "runner": "pytest",
                        "python": platform.python_version(),
                        "system": platform.system(),
                        "file": args.script,
                        "trials": 2,
                        "shared": [w.name for w in args.with_wheel],
                        "differences": compare_matrix(result["matrix"]),
                    }
                )
        if args.html:
            render_matrix(result, args.html)
        raw = json.dumps(result, indent=2)
        if args.output:
            args.output.write_text(raw, encoding="utf8")
        print(raw)
        return (
            2
            if any(row["status"] != "passed" for row in result.get("matrix", []))
            else 0
        )


if __name__ == "__main__":
    raise SystemExit(main())
