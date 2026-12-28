"""Collect pytest node IDs without storing assertion text or captured output."""

import json
import os
import re
import sys
from pathlib import Path

import pytest


def configuration_problem(warning):
    text = str(warning)
    if "Failed to import filter module" in text:
        return "warning_filter_import"
    if "Unknown config option: asyncio_mode" in text:
        return "asyncio_config"
    return "configuration"


class Outcomes:
    def __init__(self):
        self.records = {}
        self.problem = None

    def pytest_collectreport(self, report):
        if not report.failed or self.problem:
            return
        self.problem = "collection"
        # Only classify known failure signatures. Never copy tracebacks to disk.
        text = str(report.longrepr)
        missing = re.search(
            r"ModuleNotFoundError: No module named ['\"]([a-zA-Z0-9_.]+)['\"]", text
        )
        if missing:
            self.problem = "missing_module"
            module = missing.group(1).replace(".", "/") + ".py"
            config = Path("pyproject.toml")
            if config.is_file() and config.stat().st_size <= 1_000_000:
                contents = config.read_text(encoding="utf8", errors="replace")
                pattern = (
                    r"""(?m)^\s*version-file\s*=\s*["'](?:src/)?"""
                    + re.escape(module)
                    + r"""["']"""
                )
                if re.search(pattern, contents):
                    self.problem = "missing_version_file"

    def pytest_internalerror(self, excrepr, excinfo):
        if isinstance(excinfo.value, pytest.PytestConfigWarning):
            self.problem = configuration_problem(excinfo.value)

    @pytest.hookimpl(hookwrapper=True)
    def pytest_runtest_makereport(self, item, call):
        report = (yield).get_result()
        key = item.nodeid
        # A parent call may pass after a failing subtest. Teardown skips
        # must not erase the failure either. Retain the first failed phase.
        previous = self.records.get(key)
        if previous and previous.startswith(("fail:", "error:")):
            return
        if report.failed:
            kind = call.excinfo.typename if call.excinfo else "Failure"
            prefix = "fail" if report.when == "call" else "error"
            self.records[key] = f"{prefix}:{kind}"
        elif report.skipped:
            self.records[key] = "xfail" if hasattr(report, "wasxfail") else "skip"
        elif report.when == "call" and previous not in (
            "skip",
            "xfail",
            "unexpected-success",
        ):
            self.records[key] = (
                "unexpected-success" if hasattr(report, "wasxfail") else "pass"
            )


if __name__ == "__main__":
    # This interpreter runs one trial. Leave the parent clock and timezone alone.
    start = os.environ.pop("RECEIPT_PYTEST_START", None)
    if start:
        from datetime import datetime, timezone

        import time_machine

        instant = datetime.strptime(start, "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=timezone.utc
        )
        time_machine.travel(instant.timestamp(), tick=True).start()
    root = Path.cwd()
    sys.path[:0] = [str(root / "src"), str(root)]
    os.environ["PYTHONPATH"] = os.pathsep.join(sys.path[:2])
    collector = Outcomes()
    options = ["-q", "-p", "no:cacheprovider", "--rootdir", str(root)]
    if sys.argv[2] != "test*.py":
        options.extend(["-o", "python_files=" + sys.argv[2]])
    if len(sys.argv) > 4:
        options.append("-k=" + sys.argv[4])
    try:
        result = pytest.main([*options, "--", sys.argv[1]], plugins=[collector])
    except pytest.PytestConfigWarning as warning:
        # Strict warning filters can abort setup before pytest calls any hooks.
        Path(sys.argv[3]).write_text(configuration_problem(warning), encoding="ascii")
        raise SystemExit(4) from None
    if result not in (0, 1, 5):
        reason = collector.problem or {2: "interrupted", 3: "internal", 4: "usage"}.get(
            int(result), "runner"
        )
        Path(sys.argv[3]).write_text(reason, encoding="ascii")
        raise SystemExit(result)
    if result == 1 and not any(
        v.startswith(("error:", "fail:")) for v in collector.records.values()
    ):
        if collector.records:
            Path(sys.argv[3]).write_text("session_failed", encoding="ascii")
        raise SystemExit(1)
    Path(sys.argv[3]).write_text(json.dumps(collector.records), encoding="utf8")
