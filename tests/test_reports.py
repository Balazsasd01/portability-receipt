import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from portability_receipt.analysis import brief
from portability_receipt.cli import PROFILES, InputError, execute
from portability_receipt.reports import explain, load_profiles, save


class ReportTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.out = self.root / "report"
        self.git("init", "-q")
        self.git("config", "user.name", "Local")
        self.git("config", "user.email", "demo@example.invalid")

    def git(self, *args):
        subprocess.run(
            ["git", "-C", str(self.root), *args], check=True, capture_output=True
        )

    def scan(self, expression='Path("data.csv")', extra="", repair=True, compare=False):
        (self.root / "data.csv").write_text("2")
        (self.root / "test.py").write_text(
            "from pathlib import Path\n# </script>\nassert "
            + expression
            + '.read_text()=="2"\n'
            + extra,
            encoding="utf8",
        )
        self.git("add", "test.py", "data.csv")
        self.git("commit", "-qm", "demo")
        return execute(
            self.root,
            "HEAD",
            ["{python}", "{repo}/test.py"],
            ["external-cwd", "ascii-stdio"],
            5,
            repair=repair,
            compare_output=compare,
        )

    def test_patch_applies(self):
        r = self.scan()
        self.assertEqual(r["repair"]["status"], "verified")
        self.assertIn("test.py:3", brief(r))
        self.assertEqual(r["verdict"], "sensitive")
        save(r, self.out)
        self.git("apply", "--check", "report/candidate.patch")
        self.git("diff", "--exit-code", "test.py")

    def test_patch_must_preserve_original_output(self):
        report = self.scan(
            extra="print(Path(__file__).read_text().count('resolve'))\n", compare=True
        )
        self.assertTrue(report["repair"]["stable_control"])
        self.assertEqual(report["repair"]["status"], "needs-review")

    def test_partial(self):
        self.assertEqual(
            self.scan(extra='print("á")\n')["repair"]["status"], "needs-review"
        )

    def test_no_dynamic(self):
        self.assertIsNone(self.scan('Path("data"+".csv")')["repair"])

    def test_opt_in(self):
        self.assertIsNone(self.scan(repair=False)["repair"])

    def test_html_embedding(self):
        r = self.scan()
        save(r, self.out)
        html = (self.out / "index.html").read_text(encoding="utf8")
        self.assertEqual(html.count("</script>"), 1)
        self.assertIn("\\u003c/script>", html)
        r["repair"] = None
        save(r, self.out)
        self.assertFalse((self.out / "candidate.patch").exists())
        self.assertEqual(len(list((self.out / "history").glob("*.json"))), 2)

    def test_profiles(self):
        p = self.root / "p.json"
        for data in [
            {"../x": {"TZ": "UTC"}},
            {"baseline": {"LANG": "C"}},
            {"foo": {"PATH": "bad"}},
        ]:
            p.write_text(json.dumps(data))
            with self.assertRaises(InputError):
                load_profiles(p, PROFILES)
        p.write_text('{"night":{"APP_MODE":"night"}}')
        self.assertEqual(load_profiles(p, PROFILES)["night"]["APP_MODE"], "night")

    def test_local_model_request(self):
        save(self.scan(), self.out)
        with (
            patch("http.client.HTTPConnection") as connect,
            patch("builtins.print") as output,
        ):
            response = connect.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = b'{"response":"example"}'
            explain(self.out / "report.json", "demo")
            output.assert_called_once_with("example")
            self.assertNotIn("data.csv", connect.return_value.request.call_args.args[2])
