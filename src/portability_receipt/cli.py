"""Run an explicitly supplied command against independent, committed snapshots."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

from . import __version__
from .analysis import HINTS, diagnose, propose

PROFILES = {
    "ascii-stdio": "Python console encoding is ASCII",
    "temp-spaces": "Temporary directory contains spaces",
    "spaces": "Checkout directory contains spaces",
    "unicode": "Checkout directory contains non-ASCII characters",
    "external-cwd": "Command starts outside the checkout",
    "home-spaces": "Synthetic home directory contains spaces",
    "hash-seed": "Python hash seed changes from 0 to 37",
    "timezone": "TZ changes from UTC to Pacific/Honolulu (POSIX)",
}
ALLOW_ENV = ("PATH", "SystemRoot", "WINDIR", "COMSPEC", "PATHEXT")
MAX_ARCHIVE_BYTES = 250 * 1024 * 1024
MAX_MEMBERS = 50000


class InputError(Exception):
    pass


def git(repo, *args, **kwargs):
    try:
        return subprocess.run(
            ["git", "-C", str(repo), *args],
            check=True,
            stderr=subprocess.PIPE,
            **kwargs,
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        raise InputError("Git operation failed; check the repository and ref.") from exc


def revision(repo, ref):
    result = git(
        repo,
        "rev-parse",
        "--verify",
        "--end-of-options",
        ref + "^{commit}",
        stdout=subprocess.PIPE,
    )
    sha = result.stdout.decode("ascii").strip()
    if not re.fullmatch(r"[a-f0-9]{40,64}", sha):
        raise InputError("Unexpected Git commit identifier.")
    return sha


def archive_commit(repo, sha, archive, exclude=None):
    paths = []
    if exclude:
        kind = git(repo, "cat-file", "-t", f"{sha}:{exclude}", stdout=subprocess.PIPE)
        if kind.stdout.strip() != b"tree":
            raise InputError("Expected a directory to exclude")
        paths = ["--", ":/", f":(top,exclude,literal){exclude}"]
    with archive.open("wb") as stream:
        git(repo, "archive", "--format=tar", sha, *paths, stdout=stream)
    if archive.stat().st_size > MAX_ARCHIVE_BYTES:
        raise InputError("Snapshot archive exceeds the 250 MiB prototype limit.")


def unpack(archive, target, *, copy_file_links=False):
    """Never create links. Opt in to copying direct, internal file targets."""
    target.mkdir(parents=True, exist_ok=False)
    try:
        with tarfile.open(archive, "r:") as tar:
            _unpack_members(tar, target, copy_file_links)
    except tarfile.ReadError as exc:
        raise InputError("The Git snapshot is empty or unreadable") from exc


def _file_target(rel, linkname):
    link = PurePosixPath(linkname)
    if (
        not link.parts
        or link.is_absolute()
        or ":" in linkname
        or "\\" in linkname
        or linkname.endswith(("/", "/."))
    ):
        raise InputError("Expected a relative file link.")
    parts = list(rel.parent.parts)
    for part in link.parts:
        if part == "..":
            if not parts:
                raise InputError("Link leaves the snapshot.")
            parts.pop()
        else:
            parts.append(part)
    return PurePosixPath(*parts)


def _unpack_members(tar, target, copy_file_links=False):
    files = {}
    pending = []

    seen = set()
    total = 0
    for i, member in enumerate(tar):
        if i >= MAX_MEMBERS:
            raise InputError("Too many archived entries.")
        rel = PurePosixPath(member.name)
        if (
            rel.is_absolute()
            or not rel.parts
            or ".." in rel.parts
            or any("\\" in part or ":" in part for part in rel.parts)
        ):
            raise InputError("Unsupported archive path.")
        if not (
            member.isdir() or member.isfile() or (copy_file_links and member.issym())
        ):
            raise InputError(
                "Snapshot contains symlinks or special files; unsupported."
            )
        path = target.joinpath(*rel.parts)
        if not path.resolve().is_relative_to(target.resolve()):
            raise InputError("Archive path escapes snapshot.")
        if path in seen:
            raise InputError("Duplicate archive entry.")
        seen.add(path)
        if member.isdir():
            path.mkdir(parents=True, exist_ok=True)
        elif member.issym():
            pending.append((path, _file_target(rel, member.linkname)))
        else:
            if copy_file_links:
                files[rel] = member
            total = _copy_member(tar, member, path, total)

    # Resolve only against regular archive entries, never the host filesystem.
    for path, dest in pending:
        if dest not in files:
            raise InputError("Link target must be a regular file in the same snapshot.")
        total = _copy_member(tar, files[dest], path, total)

    if not seen:
        raise InputError("The Git snapshot is empty")


def _copy_member(tar, member, path, total):
    total += member.size
    if total > MAX_ARCHIVE_BYTES:
        raise InputError("Snapshot too large.")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tar.extractfile(member) as source, path.open("xb") as dest:
        shutil.copyfileobj(source, dest)
    path.chmod(0o755 if member.mode & 0o111 else 0o644)
    return total


def plan(work, profile):
    checkout = work / {"spaces": "repo with spaces", "unicode": "rêpo_世界"}.get(
        profile, "repo"
    )
    home = work / ("home with spaces" if profile == "home-spaces" else "home")
    tmp = work / ("tmp with spaces" if profile == "temp-spaces" else "tmp")
    cwd = work / "outside" if profile == "external-cwd" else checkout
    for p in (home, tmp, home / ".config", home / ".cache", home / ".local"):
        p.mkdir(parents=True, exist_ok=True)
    if profile == "external-cwd":
        cwd.mkdir()
    env = {key: os.environ[key] for key in ALLOW_ENV if key in os.environ}
    env.update(
        {
            "HOME": str(home),
            "USERPROFILE": str(home),
            "XDG_CONFIG_HOME": str(home / ".config"),
            "XDG_CACHE_HOME": str(home / ".cache"),
            "XDG_DATA_HOME": str(home / ".local"),
            "APPDATA": str(home / ".config"),
            "LOCALAPPDATA": str(home / ".local"),
            "TMPDIR": str(tmp),
            "TEMP": str(tmp),
            "TMP": str(tmp),
            "PYTHONNOUSERSITE": "1",
            "PYTHONUTF8": "1",
            "PYTHONHASHSEED": "37" if profile == "hash-seed" else "0",
            "LC_ALL": "C",
            "TZ": "Pacific/Honolulu" if profile == "timezone" else "UTC",
        }
    )
    if profile == "ascii-stdio":
        env["PYTHONIOENCODING"] = "ascii:strict"
    return checkout, cwd, env


def digest(stream):
    stream.seek(0)
    h = hashlib.sha256()
    size = 0
    for block in iter(lambda: stream.read(1024 * 1024), b""):
        size += len(block)
        h.update(block)
    return {"sha256": h.hexdigest(), "bytes": size}


def run_case(
    archive,
    work,
    profile,
    command,
    timeout,
    patch=None,
    custom=None,
    measure=False,
    suite=None,
    image=None,
    catalogs=None,
    copy_file_links=False,
):
    work.mkdir()
    checkout, cwd, env = plan(work, profile)
    unpack(archive, checkout, copy_file_links=copy_file_links)
    if suite:
        source, relative = suite
        destination = checkout / relative
        if destination.is_dir():
            shutil.rmtree(destination)
        shutil.copytree(source, destination)
    for name, content in (catalogs or {}).items():
        with (checkout / name).open("xb") as stream:
            stream.write(content)
    if custom:
        env.update(custom.get(profile, {}))
    if patch:
        (checkout / patch[0]).write_bytes(patch[1])
    args = [
        arg.replace("{repo}", str(checkout)).replace("{python}", sys.executable)
        for arg in command
    ]
    if image:
        from .containers import invocation

        container, args = invocation(image, work, cwd, checkout, env, command)
        env = None
    started = time.monotonic()
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        try:
            proc = subprocess.Popen(
                args,
                cwd=cwd,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=out,
                stderr=err,
                start_new_session=(os.name != "nt"),
            )
        except OSError:
            return {"profile": profile, "status": "launch-error", "exit_code": None}
        try:
            metrics = {}
            if measure:
                from .guard import sample

                metrics = sample(proc, started + timeout)
            code = proc.wait(timeout=max(0, started + timeout - time.monotonic()))
            status = "passed" if code == 0 else "failed"
            if image and code in (125, 126, 127):
                raise InputError("Docker failed to start the image or command")
        except subprocess.TimeoutExpired:
            if os.name != "nt":
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            else:
                proc.kill()
            proc.wait()
            if image:
                from .containers import cleanup

                cleanup(container)
            code, status = None, "timeout"
        # Clean up descendants in the original POSIX process group. This is not a sandbox.
        if os.name != "nt":
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        return {
            "profile": profile,
            "status": status,
            "exit_code": code,
            "duration_ms": round((time.monotonic() - started) * 1000),
            **metrics,
            "stdout": digest(out),
            "stderr": digest(err),
            **({"diagnostic": diagnose(err, checkout)} if status == "failed" else {}),
        }


def evaluate(baseline, case, compare_output):
    if baseline["status"] != "passed":
        return "inconclusive"
    if case["status"] in ("launch-error", "timeout"):
        return "inconclusive"
    if case["status"] != "passed":
        return "sensitive"
    if compare_output and any(
        case[key]["sha256"] != baseline[key]["sha256"] for key in ("stdout", "stderr")
    ):
        return "output-drift"
    return "passed"


def execute(
    repo,
    ref,
    command,
    profiles,
    timeout,
    compare_output=False,
    repair=False,
    custom=None,
    measure=False,
    image=None,
):
    custom = custom or {}
    if not command:
        raise InputError("Supply the command after --.")
    if not 0 < timeout <= 600:
        raise InputError("Timeout must be between 0 and 600 seconds.")
    sha = revision(repo, ref)
    with tempfile.TemporaryDirectory(prefix="portability-") as dirname:
        # macOS can expose /var via /private/var in the child's getcwd().
        # Pass the same physical path to the command and its working directory.
        folder = Path(dirname).resolve()
        saved = folder / "snapshot.tar"
        archive_commit(repo, sha, saved)
        # Reuse the same absolute root, but reconstruct it before every run.
        # This removes the profile-specific parent directory as a confounder.
        work = folder / "case"

        def fresh(profile, patch=None):
            if work.exists():
                shutil.rmtree(work)
            return run_case(
                saved,
                work,
                profile,
                command,
                timeout,
                patch,
                custom,
                measure,
                image=image,
            )

        def matrix(patch=None):
            def run(name):
                return fresh(name, patch)

            baseline = run("baseline")
            cases = []
            for profile in profiles:
                if profile == "timezone" and os.name == "nt" and not image:
                    cases.append(
                        {
                            "profile": profile,
                            "status": "unsupported",
                            "verdict": "inconclusive",
                        }
                    )
                    continue
                case = run(profile)
                case["verdict"] = evaluate(baseline, case, compare_output)
                cases.append(case)
            control = run("baseline")
            stable_control = baseline["status"] == control["status"] == "passed" and (
                not compare_output
                or all(
                    control[key]["sha256"] == baseline[key]["sha256"]
                    for key in ("stdout", "stderr")
                )
            )
            if not stable_control:
                for case in cases:
                    case["verdict"] = "inconclusive"
            for c in cases:
                c["hint"] = HINTS.get(
                    c["profile"], "Review the custom environment override."
                )
            return baseline, cases, control, stable_control

        baseline, cases, control, stable_control = matrix()
        candidate = None
        if repair and stable_control:
            for c in cases:
                if c["profile"] != "external-cwd" or c["verdict"] != "sensitive":
                    continue
                orig = folder / "original"
                unpack(saved, orig)
                patch = propose(orig, c)
                if not patch:
                    continue
                before = fresh("external-cwd")
                if (
                    before.get("diagnostic") != c.get("diagnostic")
                    or before["status"] != "failed"
                ):
                    continue
                post, checks, end, stable = matrix(patch)
                clean = (
                    stable
                    and evaluate(baseline, post, compare_output) == "passed"
                    and all(x["verdict"] == "passed" for x in checks)
                )
                candidate = {
                    "status": "verified" if clean else "needs-review",
                    "diff": patch[2],
                    "cases": checks,
                    "stable_control": stable,
                    "baseline": post,
                    "control_repeat": end,
                }
    verdicts = {c["verdict"] for c in cases}
    overall = (
        "sensitive"
        if verdicts & {"sensitive", "output-drift"}
        else "inconclusive"
        if not stable_control or "inconclusive" in verdicts
        else "passed"
    )
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "repair": candidate,
        "schema": "portability-receipt/v1",
        "tool_version": __version__,
        "commit": sha,
        "platform": sys.platform,
        "compare_output": compare_output,
        "baseline": baseline,
        "control_repeat": control,
        "stable_control": stable_control,
        "cases": cases,
        "verdict": overall,
        "note": "Clean committed Git snapshots; no raw output or environment values included. Not a security sandbox.",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Run only trusted code. Use -- before the exact command; {repo} and {python} are substituted without a shell.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Directory for JSON, offline dashboard and diagnostic brief",
    )
    parser.add_argument(
        "--repair",
        action="store_true",
        help="Try a scoped Python asset-path patch on disposable copies. Diff can include source.",
    )
    parser.add_argument(
        "--profiles-file", type=Path, help="Additional named environment probes (JSON)"
    )
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--ref", default="HEAD")
    parser.add_argument(
        "--profile",
        choices=PROFILES,
        action="append",
        help="Repeat to select specific probes (default: all)",
    )
    parser.add_argument(
        "--timeout", type=float, default=30, help="Seconds per run (default: 30)"
    )
    parser.add_argument(
        "--compare-output",
        action="store_true",
        help="Also flag changes to stdout/stderr byte hashes",
    )
    parser.add_argument(
        "--json", action="store_true", help="Emit machine-readable receipt"
    )
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    cmd = args.command[1:] if args.command[:1] == ["--"] else args.command
    profiles = list(
        dict.fromkeys(
            args.profile
            or [key for key in PROFILES if key != "timezone" or os.name != "nt"]
        )
    )
    try:
        from .reports import load_profiles, save

        custom = (
            load_profiles(args.profiles_file, PROFILES) if args.profiles_file else {}
        )
        report = execute(
            args.repo,
            args.ref,
            cmd,
            profiles + list(custom),
            args.timeout,
            args.compare_output,
            args.repair,
            custom,
        )
        if args.output:
            save(report, args.output)
    except (InputError, OSError, tarfile.TarError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=True))
    else:
        print("Portability Receipt | " + report["commit"][:12])
        print(f"{'baseline':18} {report['baseline']['status'].upper()}")
        for case in report["cases"]:
            print(
                f"{case['profile']:18} {case['verdict'].upper():14} {PROFILES.get(case['profile'], 'Custom environment')}"
            )
        print("Control repeat:", "STABLE" if report["stable_control"] else "UNSTABLE")
        print("Overall:", report["verdict"].upper())
        if report["repair"]:
            print("Patch:", report["repair"]["status"])
        if args.output:
            print("Report:", args.output / "index.html")
    return {"passed": 0, "sensitive": 2, "inconclusive": 3}[report["verdict"]]


if __name__ == "__main__":
    raise SystemExit(main())
