"""Check the pinned Humanize comparison, including the negative control."""

import json
import sys
from pathlib import Path


def load(path):
    report = json.loads(Path(path).read_bytes())
    rows = {r["test"]: r for r in report["rows"]}
    assert len(rows) == len(report["rows"]) == 631
    assert set(report["status"].values()) == {"stable"}
    assert report["trials"] >= 2 and report["fail_on_skip"]
    return report, rows


control, before = load(sys.argv[1])
complete, after = load(sys.argv[2])
for field in ("base", "head", "suite", "directory", "pattern", "build"):
    assert control[field] == complete[field], field
assert control["verdict"] == "review" and complete["verdict"] == "passed"
assert before.keys() == after.keys()
assert complete["gettext"]["catalogs"] == {complete[k]: 33 for k in ("base", "head")}
skipped = {k for k, row in before.items() if row["head"] == "skip"}
assert len(skipped) == 24 and all(k.startswith("tests/test_i18n.py::") for k in skipped)
for name, row in after.items():
    if name in skipped:
        for role in ("base", "head", "native"):
            assert before[name][role] == "skip" and row[role] == "pass", name
    else:
        assert row == before[name], name
    assert row["head"] == row["native"] == "pass", name
assert sum(row["change"] == "fixed" for row in after.values()) == 2
print("631 matching test IDs, 24 skips resolved, 607 other outcomes preserved.")
