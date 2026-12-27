import unittest
from pathlib import Path

from portability_receipt import evidence
from portability_receipt.analysis import brief
from portability_receipt.reports import read


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.data = read(Path("benchmarks/diagnostics/humanize-regression.json"))

    def test_summary_excludes_arbitrary_text(self):
        self.data["rows"][0]["test"] = "private" * 100
        self.data["rows"][0]["head"] = "private"
        self.data["bisect"]["notes"] = "private"
        self.assertNotIn("private", brief(self.data))
        self.assertIn("fb61d5a", brief(self.data))
        row = evidence.page(self.data, "all")["rows"][0]
        self.assertTrue(row["truncated"])
        self.assertEqual(len(row["test"]), 512)
        self.assertEqual(len(self.data["rows"][0]["test"]), 700)

    def test_bad_report(self):
        for key in ("base", "verdict", "rows", "bisect"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                evidence.validate({**self.data, key: "unexpected"})
        self.data["bisect"]["first_bad"] = "unexpected"
        with self.assertRaises(ValueError):
            evidence.validate(self.data)

    def test_skip_counts_and_filters(self):
        report = read(Path("benchmarks/diagnostics/humanize-skipped.json"))
        skipped = evidence.page(report, "skipped")
        self.assertEqual(skipped["total"], 24)
        self.assertEqual(skipped["next_offset"], 20)
        self.assertEqual(len(evidence.page(report, "skipped", 20)["rows"]), 4)
        self.assertEqual(evidence.page(report, "skipped", 24)["rows"], [])
        for args in (("bad", 0, 1), ("all", -1, 1), ("all", 0, 51), ("all", 0, 0)):
            with self.assertRaises(ValueError):
                evidence.page(report, *args)

    def test_large_report_last_page(self):
        report = read(Path("benchmarks/results/packaging.json"))
        last = evidence.page(report, "all", 18059, 1)
        self.assertEqual(last["total"], 18060)
        self.assertIsNone(last["next_offset"])
        self.assertEqual(len(last["rows"]), 1)
        self.assertEqual(last["rows"][0]["test"], report["rows"][-1]["test"][:512])

    def test_native_suite_can_pass_after_behavior_changed(self):
        data = read(Path("benchmarks/diagnostics/werkzeug-send-file.json"))
        info = evidence.summary(data)
        self.assertEqual(info["native_passed"], 31)
        self.assertEqual(info["hidden_regressions"], 1)
        self.assertEqual(info["review_signals"], 2)
        self.assertEqual(info["changes"]["regression"], 3)
        hidden = evidence.page(data, "hidden")
        self.assertEqual(hidden["total"], 1)
        self.assertTrue(hidden["rows"][0]["test"].endswith("::test_etag"))
        self.assertNotIn("test_etag", brief(data))

    def test_collection_diagnostics_use_local_hints(self):
        data = read(Path("benchmarks/diagnostics/blinker-control.json"))
        for problem in data["diagnostics"].values():
            problem["hint"] = "private content"
        data["diagnostics"]["native"]["code"] = "private content"
        info = evidence.summary(data)
        self.assertEqual(len(info["diagnostics"]), 1)
        self.assertEqual(info["diagnostics"][0]["roles"], ["base", "head"])
        self.assertIn("pytest-asyncio", brief(data))
        self.assertNotIn("private content", str(info))
