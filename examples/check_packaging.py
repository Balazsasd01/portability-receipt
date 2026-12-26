"""Smoke test for the packaging wheel matrix example."""
from packaging.version import Version

assert Version("1.0rc1") < Version("1.0") < Version("1.0.post1")
