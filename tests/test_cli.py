import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

from portability_receipt.cli import InputError, execute, unpack


class MatrixTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.repo = Path(self.temp.name)
        self.git("init", "-q")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.invalid")

    def tearDown(self):
        self.temp.cleanup()

    def git(self, *args):
        return subprocess.run(
            ["git", "-C", str(self.repo), *args], check=True, capture_output=True
        )

    def commit(self, script):
        (self.repo / "smoke.py").write_text(script, encoding="utf-8")
        self.git("add", "smoke.py")
        self.git("commit", "-qm", "fixture")

    def run_matrix(self, profiles, compare=False, timeout=5):
        return execute(
            self.repo,
            "HEAD",
            ["{python}", "{repo}/smoke.py"],
            profiles,
            timeout,
            compare,
        )

    def test_spaces_detected(self):
        self.commit(
            "from pathlib import Path\nassert ' ' not in Path(__file__).parent.name\n"
        )
        report = self.run_matrix(["spaces", "unicode"])
        self.assertEqual(report["verdict"], "sensitive")
        self.assertEqual(
            [x["verdict"] for x in report["cases"]], ["sensitive", "passed"]
        )

    def test_unicode_detected(self):
        self.commit(
            "from pathlib import Path\nassert Path(__file__).parent.name.isascii()\n"
        )
        self.assertEqual(self.run_matrix(["unicode"])["verdict"], "sensitive")

    def test_external_cwd_detected(self):
        self.commit(
            "from pathlib import Path\nassert Path.cwd() == Path(__file__).parent\n"
        )
        self.assertEqual(self.run_matrix(["external-cwd"])["verdict"], "sensitive")

    def test_home_and_hashseed(self):
        self.commit(
            "import os\nimport pathlib\nassert ' ' not in pathlib.Path(os.environ['HOME']).name\nassert os.environ['PYTHONHASHSEED'] == '0'\n"
        )
        self.assertEqual(
            [
                c["verdict"]
                for c in self.run_matrix(["home-spaces", "hash-seed"])["cases"]
            ],
            ["sensitive", "sensitive"],
        )

    @unittest.skipIf(os.name == "nt", "TZ probe is POSIX only")
    def test_timezone(self):
        self.commit("import os\nassert os.environ['TZ'] == 'UTC'\n")
        self.assertEqual(self.run_matrix(["timezone"])["verdict"], "sensitive")

    def test_output_drift(self):
        self.commit("import os\nprint(os.environ['PYTHONHASHSEED'])\n")
        self.assertEqual(
            self.run_matrix(["hash-seed"], True)["cases"][0]["verdict"], "output-drift"
        )
        self.assertEqual(self.run_matrix(["hash-seed"])["verdict"], "passed")

    def test_baseline_failure(self):
        self.commit("raise SystemExit(4)\n")
        self.assertEqual(self.run_matrix(["spaces"])["verdict"], "inconclusive")

    def test_timeout(self):
        self.commit(
            "import os,time\nif os.environ['PYTHONHASHSEED'] == '37': time.sleep(3)\n"
        )
        self.assertEqual(
            self.run_matrix(["hash-seed"], timeout=1)["cases"][0]["status"], "timeout"
        )

    def test_no_secret_environment_or_output(self):
        self.commit(
            "import os\nassert 'PORTABILITY_TEST_SECRET' not in os.environ\nprint('test-secret-text')\n"
        )
        os.environ["PORTABILITY_TEST_SECRET"] = "my-secret"
        try:
            report = self.run_matrix(["spaces"])
            self.assertEqual(report["verdict"], "passed")
            self.assertNotIn("test-secret-text", str(report))
            self.assertNotIn("my-secret", str(report))
        finally:
            os.environ.pop("PORTABILITY_TEST_SECRET")

    def test_committed_only_and_isolated(self):
        self.commit(
            "from pathlib import Path\nassert not Path(__file__).with_name('marker').exists()\nPath(__file__).with_name('marker').touch()\n"
        )
        (self.repo / "smoke.py").write_text("raise SystemExit(7)\n")
        self.assertEqual(self.run_matrix(["spaces", "unicode"])["verdict"], "passed")
        self.assertFalse((self.repo / "marker").exists())

    def test_unstable_control_is_inconclusive(self):
        self.commit(
            "from pathlib import Path\nmarker = Path(__file__).parents[2] / 'external_marker'\nassert not marker.exists()\nmarker.touch()\n"
        )
        report = self.run_matrix(["spaces"])
        self.assertFalse(report["stable_control"])
        self.assertEqual(report["verdict"], "inconclusive")

    def test_bad_ref(self):
        self.commit("pass\n")
        with self.assertRaises(InputError):
            execute(
                self.repo, "missing", ["{python}", "{repo}/smoke.py"], ["spaces"], 5
            )

    def test_cli_exit_codes_and_saved_report(self):
        fixtures = [
            ("pass\n", 0, "passed"),
            (
                "from pathlib import Path\nassert Path.cwd() == Path(__file__).parent\n",
                2,
                "sensitive",
            ),
            ("raise SystemExit(4)\n", 3, "inconclusive"),
        ]
        for script, expected_code, verdict in fixtures:
            with self.subTest(verdict=verdict):
                self.commit(script)
                output = self.repo / "receipt"
                result = subprocess.run(
                    [
                        sys.executable,
                        "-m",
                        "portability_receipt",
                        "--repo",
                        str(self.repo),
                        "--profile",
                        "external-cwd",
                        "--output",
                        str(output),
                        "--json",
                        "--",
                        "{python}",
                        "{repo}/smoke.py",
                    ],
                    check=False,
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                self.assertEqual(result.returncode, expected_code, result.stderr)
                report = json.loads(result.stdout)
                self.assertEqual(report["verdict"], verdict)
                self.assertEqual(
                    json.loads((output / "report.json").read_text()), report
                )
                self.assertTrue((output / "index.html").is_file())
                self.assertTrue((output / "brief.txt").is_file())

    def test_cli_setup_error(self):
        self.commit("pass\n")
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "portability_receipt",
                "--repo",
                str(self.repo),
                "--ref",
                "missing",
                "--",
                "{python}",
                "{repo}/smoke.py",
            ],
            check=False,
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("Git operation failed", result.stderr)
        self.assertNotIn("Traceback", result.stderr)


class ArchiveTests(unittest.TestCase):
    def test_reject_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "bad.tar"
            with tarfile.open(archive, "w") as tar:
                info = tarfile.TarInfo("../escape")
                info.size = 3
                tar.addfile(info, io.BytesIO(b"bad"))
            with self.assertRaises(InputError):
                unpack(archive, Path(tmp) / "target")
            self.assertFalse((Path(tmp) / "escape").exists())

    def test_reject_links(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "bad.tar"
            with tarfile.open(archive, "w") as tar:
                info = tarfile.TarInfo("link")
                info.type = tarfile.SYMTYPE
                info.linkname = "/etc/passwd"
                tar.addfile(info)
            with self.assertRaises(InputError):
                unpack(archive, Path(tmp) / "target")


if __name__ == "__main__":
    unittest.main()
