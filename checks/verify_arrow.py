"""Verify the full Linux suite and the single known test removal."""

import json
from pathlib import Path

expected = json.loads(Path("benchmarks/diagnostics/arrow-full.json").read_bytes())
actual = json.loads(Path("full.json").read_bytes())
for key in (
    "base",
    "head",
    "suite",
    "pytest_start",
    "pytest_plugins",
    "tests",
    "trials",
    "status",
    "verdict",
):
    assert actual[key] == expected[key], key
assert len(actual["rows"]) == 1857
assert all(r["native"] == r["head"] == "pass" for r in actual["rows"])
assert [r for r in actual["rows"] if r["change"] != "unchanged"] == [
    r for r in expected["rows"] if r["change"] == "fixed"
]
print("1857 passed on head, two fixes and one removed test")
