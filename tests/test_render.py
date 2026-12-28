import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class RenderTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.source = Path(temp.name) / "saved.json"
        self.output = self.source.with_suffix(".html")

    def render(self, code, *args):
        p = subprocess.run(
            [
                sys.executable,
                "-m",
                "portability_receipt.tools",
                "render",
                self.source,
                *args,
            ],
            check=False,
            capture_output=True,
            timeout=15,
        )
        self.assertEqual(p.returncode, code, p.stderr)
        self.assertNotIn(b"Traceback", p.stderr)

    def test_saved_reports(self):
        for name in (
            "sample/report.json",
            "benchmarks/diagnostics/humanize-regression.json",
            "benchmarks/dependencies/rich.json",
        ):
            with self.subTest(name=name):
                data = json.loads(Path(name).read_bytes())
                data["note"] = "</script><script>alert(1)</script>"
                self.source.write_text(json.dumps(data))
                self.render(0)
                html = self.output.read_text(encoding="utf8")
                self.assertIn("Revision Lens", html)
                self.assertNotIn(data["note"], html)
                self.output.write_text("keep")
                self.render(2)
                self.assertEqual(self.output.read_text(), "keep")
                self.output.unlink()

    def test_inconsistent_matrix(self):
        data = json.loads(Path("benchmarks/dependencies/rich.json").read_bytes())
        data["differences"] = []
        self.source.write_text(json.dumps(data))
        self.render(2)
        self.assertFalse(self.output.exists())

    def test_bad_input(self):
        for text in ("{", "null", "{}"):
            self.source.write_text(text)
            self.render(2)
            self.assertFalse(self.output.exists())
