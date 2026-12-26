"""Index Python imports or compare local wheels in fresh virtual environments."""

import argparse
import ast
import hashlib
import importlib.util
import json
import subprocess
import tempfile
import venv
from pathlib import Path

from .cli import InputError, archive_commit, revision, unpack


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


def matrix(archive, wheels, script):
    results = []
    for wheel in wheels:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            unpack(archive, root)
            target = (root / script).resolve()
            if not target.is_relative_to(root.resolve()) or not target.is_file():
                raise InputError("Expected a committed smoke script")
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
                ],
                "check": ["-m", "pip", "check"],
                "test": [str(target)],
            }
            status = "passed"
            for step, cmd in steps.items():
                try:
                    result = subprocess.run(
                        [python, *cmd],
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
            results.append({"wheel": wheel.name, "status": status})
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["context", "matrix"])
    parser.add_argument("script")
    parser.add_argument("--wheel", type=Path, action="append")
    parser.add_argument("--budget", type=int, default=50000)
    parser.add_argument("--ref", default="HEAD")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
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
            result["matrix"] = matrix(archive, args.wheel, args.script)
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
