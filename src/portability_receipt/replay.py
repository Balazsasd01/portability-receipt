"""Export metadata for a committed probe matrix and replay with explicit arguments."""

import argparse
import hashlib
import json
import platform
import subprocess
import sys
import zipfile
from pathlib import Path

from . import __version__
from .cli import PROFILES, InputError, execute, git, revision
from .containers import inspect_image
from .reports import save

FILES = (
    "requirements.txt",
    "pyproject.toml",
    "uv.lock",
    "poetry.lock",
    "package-lock.json",
    "pnpm-lock.yaml",
    "go.sum",
    "Cargo.lock",
    "pom.xml",
)


def metadata(repo, sha):
    names = git(
        repo, "ls-tree", "--name-only", sha, stdout=subprocess.PIPE
    ).stdout.splitlines()
    return {
        "os": platform.system(),
        "arch": platform.machine(),
        "python": platform.python_version(),
        "tool": __version__,
        "inputs": {
            name: git(repo, "rev-parse", sha + ":" + name, stdout=subprocess.PIPE)
            .stdout.decode()
            .strip()
            for name in FILES
            if name.encode() in names
        },
    }


def replay(args):
    cmd = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not cmd:
        raise InputError("Supply the trusted command after --")
    digest = hashlib.sha256(json.dumps(cmd).encode()).hexdigest()
    image = inspect_image(args.docker) if args.docker else None
    if args.action == "capture":
        sha = revision(args.repo, args.ref)
        spec = {
            "schema": 1,
            "commit": sha,
            "profiles": list(
                dict.fromkeys(
                    args.profile
                    or [
                        "external-cwd",
                        "spaces",
                        "unicode",
                        "ascii-stdio",
                        "hash-seed",
                        "home-spaces",
                        "temp-spaces",
                    ]
                )
            ),
            "command_hash": digest,
            "environment": metadata(args.repo, sha),
            "docker": image,
            "timeout": args.timeout,
            "compare": args.compare_output,
        }
    else:
        with zipfile.ZipFile(args.bundle) as z, z.open("receipt.json") as entry:
            spec = json.loads(entry.read(16385))
        if (
            not isinstance(spec, dict)
            or spec.get("schema") != 1
            or spec.get("command_hash") != digest
        ):
            raise InputError("Invalid bundle or different command")
        profiles = spec.get("profiles")
        if (
            not isinstance(profiles, list)
            or not 1 <= len(profiles) <= len(PROFILES)
            or any(not isinstance(p, str) or p not in PROFILES for p in profiles)
            or len(set(profiles)) != len(profiles)
            or not isinstance(spec.get("compare"), bool)
        ):
            raise InputError("Invalid profile selection")
        sha = revision(args.repo, args.ref)
        if sha != spec.get("commit"):
            raise InputError("Explicitly select the recorded commit with --ref")
        if image != spec.get("docker"):
            raise InputError("Use the recorded Docker image with --docker")
        current = metadata(args.repo, sha)
        fields = ("inputs", "tool") if image else current.keys()
        if any(current[k] != spec.get("environment", {}).get(k) for k in fields):
            raise InputError(
                "Platform, Python, tool version or dependency inputs changed"
            )
    report = execute(
        args.repo,
        sha,
        cmd,
        spec["profiles"],
        args.timeout,
        spec["compare"],
        image=image["id"] if image else None,
    )
    if image:
        report["platform"] = "linux/" + image["arch"]
        report["docker"] = image
    if args.action == "capture":
        spec["verdicts"] = [c["verdict"] for c in report["cases"]]
        with zipfile.ZipFile(args.bundle, "x") as z:
            z.writestr("receipt.json", json.dumps(spec, indent=2))
            if image:
                z.writestr("image.json", json.dumps(image))
            else:
                z.writestr(
                    "Dockerfile",
                    f"FROM python:{platform.python_version()}-slim\nWORKDIR /work\nENV PYTHONNOUSERSITE=1 PYTHONUTF8=1 PYTHONHASHSEED=0 LC_ALL=C TZ=UTC\nUSER 65534:65534\n",
                )
    if args.output:
        save(report, args.output)
    actual = [c["verdict"] for c in report["cases"]]
    print(
        json.dumps(
            {
                "commit": sha,
                "recorded": spec["verdicts"],
                "actual": actual,
                "verdict": report["verdict"],
            }
        )
    )
    if actual != spec["verdicts"]:
        return 3
    return {"passed": 0, "sensitive": 2, "inconclusive": 3}[report["verdict"]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["capture", "run"])
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--ref", default="HEAD")
    parser.add_argument(
        "--docker", metavar="IMAGE", help="Run in a pre-pulled Linux Python image"
    )
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--profile", choices=PROFILES, action="append")
    parser.add_argument("--compare-output", action="store_true")
    parser.add_argument("--timeout", type=float, default=30)
    parser.add_argument("--output", type=Path)
    try:
        split = sys.argv.index("--")
        args = parser.parse_args(sys.argv[1:split])
        args.command = sys.argv[split + 1 :]
        return replay(args)
    except (InputError, ValueError, OSError, KeyError, zipfile.BadZipFile) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
