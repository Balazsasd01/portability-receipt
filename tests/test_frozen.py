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
    def test_plugin_selection(self):
        (self.root / "src" / "local_plugin.py").write_text(
            "import os\nimport pytest\n@pytest.fixture\ndef mode(): return os.environ['PYTEST_DISABLE_PLUGIN_AUTOLOAD']\n"
        )
        (self.root / "tests" / "test_price.py").write_text(
            "def test_mode(mode): assert mode == '1'\n"
        )
        self.git("add", ".")
        self.git("commit", "-qm", "plugin fixture")
        self.base = self.git("rev-parse", "HEAD")
        self.git("commit", "--allow-empty", "-qm", "repeat")
        report = self.guard(
            0,
            "--pytest-no-autoload",
            "--pytest-plugin",
            "local_plugin",
            runner="--pytest",
        )
        self.assertEqual(report["pytest_plugins"], ["local_plugin"])
        self.assertEqual(report["rows"][0]["head"], "pass")

    @unittest.skipUnless(importlib.util.find_spec("pytest"), "requires pytest extra")
    def test_session_policy_failure(self):
        (self.root / "tests" / "conftest.py").write_text(
            "def pytest_sessionfinish(session): session.exitstatus = 1\n"
        )
        self.base = self.commit(1, "self.assertTrue(True)")
        self.commit(2, "self.assertTrue(True)")
        result = self.guard(3, runner="--pytest")
        self.assertEqual(result["diagnostics"]["head"]["code"], "session_failed")
        self.assertEqual(result["rows"], [])

    @unittest.skipUnless(importlib.util.find_spec("pytest"), "requires pytest extra")
    def test_invalid_start(self):
        p = subprocess.run(
            [
                sys.executable,
                "-m",
                "portability_receipt.guard",
                "--base",
                self.base,
                "--pytest",
                "tests",
                "--pytest-start",
                "2025-02-29T12:00:00Z",
            ],
            check=False,
            capture_output=True,
        )
        self.assertEqual(p.returncode, 2)
        self.assertIn(b"--pytest-start expects", p.stderr)

    @unittest.skipUnless(
        importlib.util.find_spec("time_machine"), "requires clock extra"
    )
    def test_trial_start(self):
        check = "self.assertTrue(1739534400 <= __import__('time').time() < 1739534460)"
        self.base = self.commit(1, check)
        self.commit(2, check)
        start = "2025-02-14T12:00:00Z"
        data = self.guard(
            0, "--pytest-start", start, "--pytest-k", "delivery", runner="--pytest"
        )
        self.assertEqual(data["pytest_start"], start)
        self.assertEqual(data["rows"][0]["base"], "pass")
        self.assertEqual(data["rows"][0]["head"], "pass")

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

    @unittest.skipUnless(importlib.util.find_spec("pytest"), "requires pytest extra")
    def test_scoped_reproduction(self):
        (self.root / "docs").mkdir()
        (self.root / "docs/example.txt").write_text("ignored")
        (self.root / "tests/test_scope.py").write_text(
            "from pathlib import Path\nfrom shipping import price\n"
            "def test_target():\n"
            "    assert not (Path(__file__).resolve().parents[1] / 'docs').exists()\n"
            "    assert price == 1\n"
            "def test_other(): assert False\n"
        )
        self.git("add", ".")
        self.git("commit", "-qm", "add failing test")
        self.base = self.git("rev-parse", "HEAD")
        self.commit(1, "self.assertEqual(price, 0)")
        args = (
            "--exclude-dir",
            "docs",
            "--pytest-k",
            "target and not other",
            "--require-fix",
        )
        report = self.guard(0, *args, runner="--pytest")
        self.assertEqual([r["change"] for r in report["rows"]], ["fixed"])
        self.assertEqual(report["exclude_dir"], "docs")
        self.assertEqual(report["pytest_k"], "target and not other")
        self.base = report["head"]
        self.assertEqual(self.guard(4, *args, runner="--pytest")["verdict"], "review")
        self.assertEqual(
            self.guard(3, "--pytest-k", "absent", runner="--pytest")["verdict"],
            "inconclusive",
        )

    def test_version_builds_use_each_commit(self):
        (self.root / "pyproject.toml").write_text(
            '[build-system]\nrequires = []\nbuild-backend = "backend"\nbackend-path = ["."]\n'
        )
        (self.root / "backend.py").write_text(
            r"""import subprocess
from pathlib import Path
from zipfile import ZipFile

def build_wheel(wheel_directory, config_settings=None, metadata_directory=None):
    ref = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    Path("src/version.py").write_text(f"commit = {ref!r}")
    name = "fixture-1.0-py3-none-any.whl"
    with ZipFile(Path(wheel_directory) / name, "w") as wheel:
        wheel.writestr("fixture-1.0.dist-info/METADATA", "Metadata-Version: 2.1\nName: fixture\nVersion: 1.0\n")
        wheel.writestr("fixture-1.0.dist-info/WHEEL", "Wheel-Version: 1.0\nTag: py3-none-any\n")
        wheel.writestr("fixture-1.0.dist-info/RECORD", "")
    return name
"""
        )
        self.git("add", ".")
        self.base = self.commit(
            1, "from version import commit; self.assertEqual(price, 1 if commit else 0)"
        )
        head = self.commit(2, "self.assertEqual(price, 2)")
        report = self.guard(2, "--build-version-file", "src/version.py")
        import hashlib

        self.assertEqual(
            report["build"]["sha256"],
            {
                sha: hashlib.sha256(f"commit = {sha!r}".encode()).hexdigest()
                for sha in (self.base, head)
            },
        )
        self.assertFalse((self.root / "src/version.py").exists())
        self.assertEqual(self.git("rev-parse", "HEAD"), head)

    def test_invalid_build_paths(self):
        for path in (
            "../escape.py",
            "tests/added.py",
            "src/shipping.py",
            "src/version.txt",
        ):
            with self.subTest(path=path):
                result = subprocess.run(
                    [
                        sys.executable,
                        "-m",
                        "portability_receipt.guard",
                        "--repo",
                        str(self.root),
                        "--base",
                        self.base,
                        "--unittest",
                        "tests",
                        "--build-version-file",
                        path,
                    ],
                    capture_output=True,
                    check=False,
                    timeout=30,
                )
                self.assertEqual(result.returncode, 1)
                self.assertIn(b"version file", result.stderr)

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
        search = self.guard(2, "--bisect")["bisect"]
        self.assertEqual(search["blocked"], middle)
        self.assertEqual(search["older"], self.base)
        self.assertEqual(search["newer"], self.git("rev-parse", "HEAD"))
        self.assertNotIn("first_bad", search)

    def test_bisect_around_unrelated_failure(self):
        self.commit(0, "pass")
        middle = self.commit("missing_name", "pass")
        good = self.commit(0, "pass")
        bad = self.commit(1, "pass")
        search = self.guard(2, "--bisect")["bisect"]
        self.assertEqual(search["probes"][0], {"commit": middle, "state": "unknown"})
        self.assertEqual((search["last_good"], search["first_bad"]), (good, bad))

    def test_locate_fix_and_report_probes(self):
        self.base = self.commit(1, "self.assertEqual(price, 0)")
        failing = self.commit(2, "self.assertEqual(price, 0)")
        fixed = self.commit(0, "self.assertEqual(price, 0)")
        self.commit(0, "self.assertEqual(price, 0)  # later")
        summary = self.root / "fix.md"
        search = self.guard(0, "--bisect-fix", "--summary", str(summary))["bisect"]
        self.assertEqual(
            (search["last_failing"], search["first_fixed"]), (failing, fixed)
        )
        self.assertIn(fixed, summary.read_text())
        self.base = fixed
        self.assertNotIn("bisect", self.guard(4, "--bisect-fix"))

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

    def test_skip_policy_preserves_default_and_regressions(self):
        (self.root / "tests/test_skip.py").write_text(
            "import unittest\nclass Optional(unittest.TestCase):\n"
            "    def test_optional(self): self.skipTest('not configured')\n"
        )
        self.git("add", ".")
        self.git("commit", "-qm", "optional test")
        self.base = self.git("rev-parse", "HEAD")
        self.assertEqual(self.guard(0)["verdict"], "passed")
        report = self.guard(4, "--fail-on-skip")
        self.assertEqual(report["skipped"], {"base": 1, "head": 1, "native": 1})
        self.assertEqual(report["verdict"], "review")
        self.commit(2, "self.assertEqual(price, 0)")
        self.assertEqual(self.guard(2, "--fail-on-skip")["verdict"], "regression")

    @unittest.skipUnless(importlib.util.find_spec("polib"), "requires gettext extra")
    def test_gettext_catalogs_are_revision_specific(self):
        po = self.root / "locale/fr/LC_MESSAGES/demo.po"
        po.parent.mkdir(parents=True)
        po.write_text('msgid "Hello"\nmsgstr "Bonjour"\n')
        (self.root / "tests/test_translation.py").write_text(
            "import unittest, gettext\nfrom pathlib import Path\n"
            "class Messages(unittest.TestCase):\n"
            "    def test_translation(self):\n"
            "        root = Path(__file__).resolve().parents[1]\n"
            "        t = gettext.translation('demo', root / 'locale', ['fr'])\n"
            "        self.assertEqual(t.gettext('Hello'), 'Bonjour')\n"
        )
        self.git("add", ".")
        self.git("commit", "-qm", "translate")
        self.base = self.git("rev-parse", "HEAD")
        po.write_text('msgid "Hello"\nmsgstr "Bonsoir"\n')
        self.git("commit", "-qam", "break translation")
        result = self.guard(2, "--compile-messages", "locale", "--fail-on-skip")
        self.assertEqual(
            result["gettext"]["catalogs"], {self.base: 1, result["head"]: 1}
        )
        self.assertEqual(result["rows"][-1]["change"], "regression")
        self.assertFalse(po.with_suffix(".mo").exists())

    @unittest.skipUnless(importlib.util.find_spec("pytest"), "requires pytest extra")
    def test_strict_filter_failure_is_private(self):
        import pytest

        if pytest.version_tuple[:2] < (9, 2):
            self.skipTest(
                "older pytest versions handle missing filters as usage errors"
            )
        (self.root / "pytest.ini").write_text(
            "[pytest]\nfilterwarnings =\n  error\n  ignore:warning:absent_private_filter928.SampleWarning\n"
        )
        self.git("add", "pytest.ini")
        self.git("commit", "-qm", "missing warning package")
        self.base = self.git("rev-parse", "HEAD")
        report = self.guard(3, runner="--pytest")
        self.assertEqual(report["diagnostics"]["head"]["code"], "warning_filter_import")
        self.assertNotIn("absent_private_filter928", json.dumps(report))

    def test_removed_test(self):
        self.git("rm", "tests/test_price.py")
        self.git("commit", "-qm", "delete")
        self.assertEqual(self.guard(4)["rows"][0]["native"], "missing")

    @unittest.skipUnless(importlib.util.find_spec("pytest"), "requires pytest extra")
    def test_fewer_cases_on_class(self):
        test = self.root / "tests" / "test_price.py"
        for limits in ("[0, 10, 20]", "[0, 20]"):
            test.write_text(
                "import pytest\nfrom shipping import price\n"
                f"@pytest.mark.parametrize('limit', {limits})\n"
                "class TestPrice:\n"
                "    def test_limit(self,limit): assert price <= limit\n"
            )
            self.git("commit", "-am", "change case list")
        self.base = self.git("rev-parse", "HEAD~1")
        result = self.guard(4, runner="--pytest")
        self.assertIn("fewer explicit pytest cases (3 to 2)", result["tests"].values())
        self.assertEqual(sum(r["native"] == "missing" for r in result["rows"]), 1)

    def test_project_flag_in_fixed_and_native_runs(self):
        self.base = self.commit(
            0, "self.assertEqual(__import__('os').getenv('DEMO_PYTHON'),'1')"
        )
        self.commit(1, "self.assertEqual(__import__('os').getenv('DEMO_PYTHON'),'1')")
        report = self.guard(0, "--pure-python-flag", "DEMO_PYTHON")
        self.assertEqual(report["pure_python_flag"], "DEMO_PYTHON")
        self.assertEqual(report["rows"][0]["native"], "pass")

    def test_subtest_failure_survives_later_skip(self):
        self.base = self.commit(
            0,
            "with self.subTest(): self.assertEqual(price,0)\n        with self.subTest(): self.skipTest('later skip')",
        )
        self.commit(1, "self.assertEqual(price,1)")
        # Both outcomes differ, but a skipped baseline cannot establish a regression.
        report = self.guard(3)
        self.assertEqual(report["rows"][0]["head"], "fail:AssertionError")

    @unittest.skipUnless(importlib.util.find_spec("pytest"), "requires pytest")
    def test_pytest_failure_survives_teardown_skip(self):
        test = self.root / "tests/test_price.py"
        test.write_text(
            "import pytest\nfrom shipping import price\n@pytest.fixture\ndef resource():\n    yield\n    if price: pytest.skip('teardown')\ndef test_price(resource): assert price == 0\n"
        )
        self.git("commit", "-am", "fixture")
        self.base = self.git("rev-parse", "HEAD")
        (self.root / "src/shipping.py").write_text("price = 1\n")
        self.git("commit", "-am", "change")
        report = self.guard(2, runner="--pytest")
        self.assertEqual(report["rows"][0]["head"], "fail:AssertionError")
