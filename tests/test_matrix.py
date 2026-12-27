import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

from portability_receipt.cli import InputError, plan
from portability_receipt.project import (
    compare_matrix,
    matrix,
    package_changes,
    pytest_trial,
    trial_status,
)


class MatrixTests(unittest.TestCase):
    def test_matrix_does_not_embed_executable_test_ids(self):
        from portability_receipt.project import render_matrix

        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "unsafe.html"
            render_matrix(
                {
                    "matrix": [
                        {"installed": {"pkg": "</script><script>alert(1)</script>"}},
                        {"installed": {"pkg": "2"}},
                    ]
                },
                output,
            )
            html = output.read_text(encoding="utf8")
            self.assertNotIn("<script>alert(1)", html)
            self.assertIn(r"\u003c/script>", html)

    def test_inventory_changes(self):
        old = {"installed": {"My_Lib": "1", "helper": "3", "Gone": "1"}}
        new = {"installed": {"my.lib": "2", "helper": "3", "Extra": "1"}}
        self.assertEqual(
            package_changes([old, new]),
            {"my-lib": ["1", "2"], "gone": ["1", None], "extra": [None, "1"]},
        )
        self.assertEqual(package_changes([old, old]), {})
        self.assertIsNone(package_changes([old]))
        self.assertIsNone(package_changes([old, {"status": "install-failed"}]))

    def test_missing_is_distinct_from_skip(self):
        rows = [{"tests": {"a": "pass", "b": "skip"}}, {"tests": {"a": "pass"}}]
        self.assertEqual(
            compare_matrix(rows), [{"test": "b", "outcomes": ["skip", "missing"]}]
        )
        self.assertEqual(compare_matrix([rows[0], rows[0]]), [])
        self.assertIsNone(compare_matrix([rows[0], {"status": "install-failed"}]))

    def test_no_false_success(self):
        self.assertEqual(trial_status({}), "empty")
        self.assertEqual(trial_status({"x": "skip", "y": "xfail"}), "no-passes")
        self.assertEqual(
            trial_status({"x": "pass", "y": "error:RuntimeError"}), "test-failed"
        )
        self.assertEqual(trial_status({"x": "pass", "y": "skip"}), "passed")

    def test_rejects_missing_candidate_before_starting(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            self.assertRaisesRegex(InputError, "local wheel"),
        ):
            matrix(None, [Path(tmp) / "absent.whl"], "tests.py", pytest=True)

    @unittest.skipUnless(importlib.util.find_spec("pytest"), "requires pytest")
    def test_actual_pytest_failure_and_privacy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, _, env = plan(Path(tmp), "baseline")
            root.mkdir()
            (root / "test_demo.py").write_text(
                "def test_success(): pass\n"
                "def test_failure(): raise ValueError('private marker')\n"
            )
            status, records = pytest_trial(
                sys.executable, root, "test_demo.py", Path(tmp) / "report.json", env
            )
            self.assertEqual(status, "test-failed")
            self.assertEqual(
                records,
                {
                    "test_demo.py::test_success": "pass",
                    "test_demo.py::test_failure": "fail:ValueError",
                },
            )
