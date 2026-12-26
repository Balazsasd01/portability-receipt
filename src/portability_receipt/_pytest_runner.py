"""Collect pytest node IDs without storing assertion text or captured output."""

import json
import os
import sys
from pathlib import Path

import pytest


class Outcomes:
    def __init__(self):
        self.records = {}

    @pytest.hookimpl(hookwrapper=True)
    def pytest_runtest_makereport(self, item, call):
        report = (yield).get_result()
        key = item.nodeid
        if report.failed:
            kind = call.excinfo.typename if call.excinfo else "Failure"
            prefix = "fail" if report.when == "call" else "error"
            self.records[key] = f"{prefix}:{kind}"
        elif report.skipped:
            self.records[key] = "xfail" if hasattr(report, "wasxfail") else "skip"
        elif report.when == "call":
            self.records[key] = (
                "unexpected-success" if hasattr(report, "wasxfail") else "pass"
            )


if __name__ == "__main__":
    root = Path.cwd()
    sys.path[:0] = [str(root / "src"), str(root)]
    os.environ["PYTHONPATH"] = os.pathsep.join(sys.path[:2])
    collector = Outcomes()
    options = ["-q", "-p", "no:cacheprovider", "--rootdir", str(root)]
    if sys.argv[2] != "test*.py":
        options.extend(["-o", "python_files=" + sys.argv[2]])
    result = pytest.main([*options, "--", sys.argv[1]], plugins=[collector])
    if result not in (0, 1, 5):
        raise SystemExit(result)
    if result == 1 and not any(
        v.startswith(("error:", "fail:")) for v in collector.records.values()
    ):
        raise SystemExit(1)
    Path(sys.argv[3]).write_text(json.dumps(collector.records), encoding="utf8")
