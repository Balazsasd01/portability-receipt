"""Export metadata for a committed probe matrix and replay with explicit arguments."""

import argparse
import hashlib
import importlib.metadata
import json
import platform
import re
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


def package_name(name):
    if not isinstance(name, str) or not re.fullmatch(
        r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,99}", name
    ):
        raise InputError("Expected a distribution name without a path or version")
    return re.sub(r"[-_.]+", "-", name).lower()


def package_version(name):
    try:
        version = importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return None
    # Keep custom local build identifiers out of shareable receipts.
    if (
        re.fullmatch(
            r"[0-9]+(?:[.][0-9]+)*(?:(?:a|b|rc|[.]post|[.]dev)[0-9]+)?", version
        )
        and len(version) <= 64
    ):
        return version
    return "sha256:" + hashlib.sha256(version.encode()).hexdigest()


def read_bundle(path):
    with zipfile.ZipFile(path) as z:
        if z.namelist().count("receipt.json") != 1:
            raise InputError("Expected exactly one receipt.json")
        with z.open("receipt.json") as entry:
            raw = entry.read(16385)
    if len(raw) > 16384:
        raise InputError("Oversized receipt")
    try:
        spec = json.loads(raw)
    except (ValueError, RecursionError) as exc:
        raise InputError("Invalid receipt JSON") from exc
    if (
        not isinstance(spec, dict)
        or type(spec.get("schema")) is not int
        or spec.get("schema") not in (1, 2)
        or not isinstance(spec.get("environment"), dict)
    ):
        raise InputError("Invalid bundle")
    profiles = spec.get("profiles")
    verdicts = spec.get("verdicts")
    if (
        not isinstance(profiles, list)
        or not 1 <= len(profiles) <= len(PROFILES)
        or any(not isinstance(p, str) or p not in PROFILES for p in profiles)
        or len(set(profiles)) != len(profiles)
        or not isinstance(spec.get("compare"), bool)
        or not isinstance(verdicts, list)
        or len(verdicts) != len(profiles)
        or any(
            v not in ("passed", "sensitive", "inconclusive", "output-drift")
            for v in verdicts
        )
        or not isinstance(spec.get("command_hash"), str)
        or not re.fullmatch("[a-f0-9]{64}", spec["command_hash"])
    ):
        raise InputError("Invalid profile selection or metadata")
    if not isinstance(spec.get("commit"), str) or not re.fullmatch(
        r"[a-f0-9]{40}(?:[a-f0-9]{24})?", spec["commit"]
    ):
        raise InputError("Invalid recorded commit")
    packages = spec.get("packages", {})
    if (
        not isinstance(packages, dict)
        or len(packages) > 24
        or (spec["schema"] == 2) != bool(packages)
        or (packages and spec.get("docker"))
    ):
        raise InputError("Invalid package selection")
    for name, value in packages.items():
        if (
            package_name(name) != name
            or not isinstance(value, str)
            or not re.fullmatch(r"(?:sha256:[0-9a-f]{64}|[0-9][0-9a-z.]{0,63})", value)
        ):
            raise InputError("Invalid package version")
    return spec


def differences(spec, repo, sha, image):
    current = metadata(repo, sha)
    recorded = spec["environment"]
    changes = []
    versions = {}
    if sha != spec.get("commit"):
        changes.append("commit")
    if image != spec.get("docker"):
        changes.append("docker")
    for field in ("inputs", "tool") if image else current:
        if current[field] != recorded.get(field):
            changes.append(field)
            if field in ("python", "tool"):
                expected = recorded.get(field)
                if isinstance(expected, str) and re.fullmatch(
                    r"[0-9]+(?:[.][0-9]+){1,3}", expected
                ):
                    versions[field] = {"recorded": expected, "current": current[field]}
    packages = {}
    for name, expected in spec.get("packages", {}).items():
        actual = package_version(name)
        if expected != actual:
            packages[name] = {"recorded": expected, "current": actual}
    return {
        "changes": changes,
        "versions": versions,
        "packages": packages,
        "compatible": not changes and not packages,
    }


def replay(args):
    cmd = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not cmd and args.action != "check":
        raise InputError("Supply the trusted command after --")
    digest = hashlib.sha256(json.dumps(cmd).encode()).hexdigest()
    image = inspect_image(args.docker) if args.docker else None
    sha = revision(args.repo, args.ref)
    if args.action == "capture":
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
        if args.track_package:
            if image or len(args.track_package) > 24:
                raise InputError("Track at most 24 host packages without --docker")
            packages = {}
            for raw in args.track_package:
                name = package_name(raw)
                value = package_version(name)
                if value is None:
                    raise InputError(f"Distribution not installed: {name}")
                packages[name] = value
            spec["schema"] = 2
            spec["packages"] = packages
    else:
        spec = read_bundle(args.bundle)
        if args.action == "run" and spec["command_hash"] != digest:
            raise InputError("Invalid bundle or different command")
        diff = differences(spec, args.repo, sha, image)
        if args.action == "check":
            print(json.dumps(diff, indent=2))
            return 0 if diff["compatible"] else 4
        if "commit" in diff["changes"]:
            raise InputError("Explicitly select the recorded commit with --ref")
        if "docker" in diff["changes"]:
            raise InputError("Use the recorded Docker image with --docker")
        if not diff["compatible"]:
            raise InputError(
                "Environment changed. Run receipt-replay check to inspect differences."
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
    parser.add_argument("action", choices=["capture", "run", "check"])
    parser.add_argument("bundle", type=Path)
    parser.add_argument(
        "--track-package",
        action="append",
        help="Capture a named host distribution version (repeatable)",
    )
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
        split = sys.argv.index("--") if "--" in sys.argv else len(sys.argv)
        args = parser.parse_args(sys.argv[1:split])
        args.command = sys.argv[split + 1 :]
        if args.track_package and args.action != "capture":
            parser.error("--track-package is for capture only")
        if args.action == "check" and (
            args.command or args.output or args.profile or args.compare_output
        ):
            parser.error("check only compares metadata and does not run commands")
        if not 0 < args.timeout <= 600:
            parser.error("Expected a timeout greater than zero and at most 600 seconds")
        return replay(args)
    except (
        InputError,
        ValueError,
        OSError,
        KeyError,
        RuntimeError,
        zipfile.BadZipFile,
    ) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
