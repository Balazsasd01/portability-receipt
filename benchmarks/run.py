"""Run trusted upstream test modules from pinned commits. See README before use."""

import argparse
import json
import platform
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

from portability_receipt import __version__


def run(case, root):
    name = case["repo"].split("/")[-1]
    repo = root / name
    if not (repo / ".git").exists():
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
    for sha in [case["base"], case["head"]]:
        git = ["git", "-C", str(repo)]
        if subprocess.run(
            [*git, "cat-file", "-e", sha], check=False, capture_output=True
        ).returncode:
            subprocess.run(
                [
                    *git,
                    "fetch",
                    "-q",
                    "--depth=1",
                    "https://github.com/" + case["repo"] + ".git",
                    sha,
                ],
                check=True,
            )
    output = root / (name + ".json")
    args = [
        sys.executable,
        "-m",
        "portability_receipt.guard",
        "--repo",
        str(repo),
        "--base",
        case["base"],
        "--head",
        case["head"],
        "--suite-ref",
        case["head"],
        "--" + case["runner"],
        case["directory"],
        "--pattern",
        case["pattern"],
        "--timeout",
        "90",
        "--output",
        str(output),
    ]
    start = time.perf_counter()
    code = subprocess.run(args, check=False, stdout=subprocess.DEVNULL).returncode
    elapsed = round(time.perf_counter() - start, 3)
    if code not in (0, 2, 3, 4):
        raise SystemExit(f"Guard failed for {name} (exit {code})")
    data = json.loads(output.read_bytes())
    print(name, data["status"], len(data["rows"]), data["verdict"], elapsed, flush=True)
    return dict(
        **case,
        seconds=elapsed,
        verdict=data["verdict"],
        status=data["status"],
        outcomes=dict(Counter(row["change"] for row in data["rows"])),
        base_results=dict(Counter(row["base"] for row in data["rows"])),
        head_results=dict(Counter(row["head"] for row in data["rows"])),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    args.work.mkdir(exist_ok=True, parents=True)
    cases = json.loads(Path(__file__).with_name("projects.json").read_bytes())
    report = {
        "version": __version__,
        "python": platform.python_version(),
        "system": platform.system(),
        "machine": platform.machine(),
        "results": [run(case, args.work) for case in cases],
    }
    (args.work / "results.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf8"
    )
    sys.exit(any(r["verdict"] != "passed" for r in report["results"]))
