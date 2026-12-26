"""Check profile parsing with generated JSON. Run with hypothesis installed."""
import json
import tempfile
from pathlib import Path

from hypothesis import given
from hypothesis import strategies as st

from portability_receipt.cli import PROFILES, InputError
from portability_receipt.reports import load_profiles


@given(st.text(max_size=300), st.sampled_from(["APP_MODE", "PATH", "HOME", "PYTHONPATH"]))
def check_value(value, key):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.json"
        data = {"case": {key: value}}
        path.write_text(json.dumps(data))
        valid = key == "APP_MODE" and "\0" not in value and len(value) <= 256
        try:
            actual = load_profiles(path, PROFILES)
        except InputError:
            assert not valid
        else:
            assert valid and actual == data


check_value()
