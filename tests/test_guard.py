import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class GuardTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.git("init", "-q")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.base = self.commit("def test_one(): assert 1 == 1\nprint(1)")

    def git(self, *args):
        return (
            subprocess.check_output(["git", "-C", str(self.repo), *args])
            .decode()
            .strip()
        )

    def commit(self, code):
        (self.repo / "test_app.py").write_text(code + "\n")
        self.git("add", ".")
        self.git("commit", "-qm", "fixture")
        return self.git("rev-parse", "HEAD")

    def check_guard(self, code, *args):
        p = subprocess.run(
            [
                sys.executable,
                "-m",
                "portability_receipt.guard",
                "--repo",
                str(self.repo),
                "--base",
                self.base,
                *args,
                "--",
                "{python}",
                "{repo}/test_app.py",
            ],
            capture_output=True,
            check=False,
            timeout=60,
        )
        self.assertEqual(p.returncode, code, p.stderr)
        return json.loads(p.stdout)

    def test_replay(self):
        import zipfile

        bundle = self.repo / "run.zip"

        def replay(action, token):
            return subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "portability_receipt.replay",
                    action,
                    str(bundle),
                    "--repo",
                    str(self.repo),
                    "--profile",
                    "spaces",
                    "--",
                    "{python}",
                    "{repo}/test_app.py",
                    token,
                ],
                capture_output=True,
                check=False,
                timeout=30,
            )

        p = replay("capture", "private-argument")
        self.assertEqual(p.returncode, 0, p.stderr)
        with zipfile.ZipFile(bundle) as z:
            self.assertEqual(set(z.namelist()), {"Dockerfile", "receipt.json"})
            self.assertNotIn(b"private-argument", z.read("receipt.json"))
        self.assertEqual(replay("run", "private-argument").returncode, 0)
        self.assertIn(b"different command", replay("run", "changed").stderr)
        self.commit("raise SystemExit(2)")
        self.assertIn(b"recorded commit", replay("run", "private-argument").stderr)

    def test_bisect(self):
        self.commit("print(2)")
        first = self.commit("raise ValueError()")
        last = self.commit("raise ValueError(1)")
        result = self.check_guard(2, "--bisect")
        self.assertEqual(result["bisect"]["first_bad"], first)
        self.assertEqual(self.git("rev-parse", "HEAD"), last)
        self.assertFalse(self.git("status", "--porcelain"))
        self.assertIn("removed", next(iter(result["tests"].values())))

    def test_review(self):
        self.commit("def test_one(): assert True\nprint(2)")
        result = self.check_guard(4)
        self.assertIn("fewer assertions", result["tests"].values())
        self.assertEqual(
            self.check_guard(2, "--compare-output")["verdict"], "output-drift"
        )

    def test_bad_baseline(self):
        self.base = self.commit("raise ValueError()")
        self.commit("print(1)")
        self.assertEqual(self.check_guard(3)["verdict"], "inconclusive")
