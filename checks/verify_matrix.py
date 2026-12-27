"""Verify the Rich dependency example against the recorded Windows outcomes."""

import json
import sys
from pathlib import Path

record = Path(__file__).resolve().parents[1] / "benchmarks/dependencies/rich.json"
reference = json.loads(record.read_bytes())
actual = json.loads(Path(sys.argv[1]).read_bytes())
for key in ("commit", "runner", "file", "trials", "shared", "differences"):
    assert actual[key] == reference[key], key
assert len(actual["matrix"]) == 4
assert actual["package_changes"] == {
    "pygments": ["2.19.2", "2.20.0", "2.21.0", "2.21.1"]
}
for row, expected in zip(actual["matrix"], reference["matrix"]):
    for key in ("wheel", "sha256", "status", "tests"):
        assert row[key] == expected[key], (row["wheel"], key)
    assert row["installed"]["Pygments"] == expected["installed"]["Pygments"]
    print(row["wheel"], row["status"])
