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
# Arrow parametrizes two tests over zoneinfo.available_timezones().
ids = {r["test"] for r in expected["rows"]} | {
    "tests/test_formatter.py::TestFormatterFormatToken::test_timezone_formatter[localtime]",
    "tests/test_parser.py::TestDateTimeParserParse::test_parse_tz_name_zzz[localtime]",
}
assert len(actual["rows"]) == len(ids) == 1859
assert {r["test"] for r in actual["rows"]} == ids
assert all(r["native"] == r["head"] == "pass" for r in actual["rows"])
assert [r for r in actual["rows"] if r["change"] != "unchanged"] == [
    r for r in expected["rows"] if r["change"] == "fixed"
]
print("1859 passed on head, two fixes and one removed test")
