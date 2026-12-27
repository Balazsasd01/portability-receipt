import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class FrozenTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.git("init", "-q")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.invalid")
        (self.root / "tests").mkdir()
        (self.root / "src").mkdir()
        self.base = self.commit(0, "self.assertEqual(price, 0)")

    def git(self, *args):
        return (
            subprocess.check_output(["git", "-C", str(self.root), *args])
            .decode()
            .strip()
        )

    def commit(self, value, assertion):
        (self.root / "src" / "shipping.py").write_text(f"price = {value}\n")
        (self.root / "tests" / "test_price.py").write_text(
            "import unittest\nfrom shipping import price\nclass Pricing(unittest.TestCase):\n"
            f"    def test_delivery(self):\n        {assertion}\n"
        )
        self.git("add", ".")
        self.git("commit", "-qm", "fixture")
        return self.git("rev-parse", "HEAD")

    def guard(self, code, *extra, runner="--unittest"):
        p = subprocess.run(
            [
                sys.executable,
                "-m",
                "portability_receipt.guard",
                "--repo",
                str(self.root),
                "--base",
                self.base,
                runner,
                "tests",
                *extra,
            ],
            capture_output=True,
            check=False,
            timeout=60,
        )
        self.assertEqual(p.returncode, code, p.stderr or p.stdout)
        return json.loads(p.stdout)

    @unittest.skipUnless(importlib.util.find_spec("pytest"), "requires pytest extra")
    def test_pytest_parameters(self):
        test = self.root / "tests" / "test_price.py"
        test.write_text(
            "import pytest\nfrom shipping import price\n@pytest.mark.parametrize('limit',[0, 20])\ndef test_price(limit):\n    assert price <= limit\n"
        )
        self.git("commit", "-am", "parametrize")
        self.base = self.git("rev-parse", "HEAD")
        (self.root / "src" / "shipping.py").write_text("price = 10\n")
        self.git("commit", "-am", "raise price")
        result = self.guard(2, runner="--pytest")
        self.assertEqual(
            [r["change"] for r in result["rows"]], ["regression", "unchanged"]
        )

    def test_hidden_regression_and_first_bad_commit(self):
        bad = self.commit(10, "self.assertGreaterEqual(price, 0)")
        self.commit(20, "self.assertGreaterEqual(price, 0)")
        before = self.git("rev-parse", "HEAD")
        report = self.guard(
            2,
            "--bisect",
            "--html",
            str(self.root / "result.html"),
            "--summary",
            str(self.root / "result.md"),
        )
        for filename in ("result.html", "result.md"):
            artifact = self.root / filename
            self.assertIn("test_delivery", artifact.read_text(encoding="utf8"))
            artifact.unlink()
        self.assertEqual(report["rows"][0]["native"], "pass")
        self.assertEqual(report["rows"][0]["change"], "regression")
        self.assertEqual(report["bisect"]["first_bad"], bad)
        self.assertEqual(self.git("rev-parse", "HEAD"), before)
        self.assertFalse(self.git("status", "--porcelain"))

    def test_unrelated_error_blocks_bisection(self):
        middle = self.commit("missing_name", "pass")
        self.commit(1, "pass")
        self.assertEqual(self.guard(2, "--bisect")["bisect"], {"blocked": middle})

    def test_empty_selection(self):
        self.assertEqual(
            self.guard(3, "--pattern", "no_match.py")["status"]["base"], "empty"
        )

    def test_green_but_weaker(self):
        self.commit(0, "self.assertIsNotNone(price)")
        report = self.guard(4)
        self.assertEqual(report["rows"][0]["change"], "unchanged")
        self.assertIn(
            "equality replaced by truth or presence check", report["tests"].values()
        )

    @unittest.skipUnless(importlib.util.find_spec("pytest"), "requires pytest extra")
    def test_private_collection_error(self):
        (self.root / "tests/test_import.py").write_text(
            "import private_fixture_72894\n"
        )
        (self.root / "pyproject.toml").write_text(
            '[tool.hatch.build.hooks.vcs]\nversion-file = "src/private_fixture_72894.py"\n'
        )
        self.git("add", ".")
        self.git("commit", "-qm", "missing generated module")
        self.base = self.git("rev-parse", "HEAD")
        summary = self.root / "summary.md"
        report = self.guard(3, "--summary", str(summary), runner="--pytest")
        self.assertEqual(report["rows"], [])
        self.assertEqual(report["diagnostics"]["head"]["code"], "missing_version_file")
        self.assertIn("version-file", summary.read_text())
        self.assertNotIn(
            "private_fixture_72894", json.dumps(report) + summary.read_text()
        )

    def test_removed_test(self):
        self.git("rm", "tests/test_price.py")
        self.git("commit", "-qm", "delete")
        self.assertEqual(self.guard(4)["rows"][0]["native"], "missing")
