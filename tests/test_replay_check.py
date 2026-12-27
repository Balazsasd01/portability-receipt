import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from portability_receipt.cli import InputError
from portability_receipt.replay import package_name, package_version, read_bundle


class ReplayCheckTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.bundle = self.root / "receipt.zip"
        (self.root / "example.py").write_text("print(1)")
        for args in (
            ["init", "-q"],
            ["add", "example.py"],
            [
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.invalid",
                "commit",
                "-qm",
                "fixture",
            ],
        ):
            subprocess.run(["git", "-C", str(self.root), *args], check=True)
        self.marker = self.root / "ran"
        self.cmd = [
            "--",
            "{python}",
            "-c",
            "import pathlib,sys; pathlib.Path(sys.argv[1]).touch()",
            str(self.marker),
        ]

    def invoke(self, action, *options, code=0):
        proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "portability_receipt.replay",
                action,
                str(self.bundle),
                "--repo",
                str(self.root),
                *options,
            ],
            capture_output=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(proc.returncode, code, proc.stderr)
        return proc

    def write(self, data):
        with zipfile.ZipFile(self.bundle, "w") as archive:
            archive.writestr("receipt.json", json.dumps(data))

    def test_check_does_not_run_code_or_record_paths(self):
        self.invoke(
            "capture",
            "--profile",
            "spaces",
            "--track-package",
            "portability_receipt",
            *self.cmd,
        )
        self.marker.unlink()
        data = read_bundle(self.bundle)
        self.assertEqual(data["schema"], 2)
        self.assertNotIn(str(self.marker), json.dumps(data))
        self.assertTrue(json.loads(self.invoke("check").stdout)["compatible"])
        self.assertFalse(self.marker.exists())
        data["packages"]["portability-receipt"] = "0.0.1"
        data["environment"]["python"] = "3.0.0"
        self.write(data)
        diff = json.loads(self.invoke("check", code=4).stdout)
        self.assertEqual(diff["versions"]["python"]["recorded"], "3.0.0")
        self.assertEqual(diff["packages"]["portability-receipt"]["recorded"], "0.0.1")
        self.assertIn(
            b"Environment changed", self.invoke("run", *self.cmd, code=2).stderr
        )
        self.assertFalse(self.marker.exists())

    def test_legacy_and_invalid_metadata(self):
        self.invoke("capture", "--profile", "spaces", *self.cmd)
        self.marker.unlink()
        data = read_bundle(self.bundle)
        self.assertEqual(data["schema"], 1)
        self.invoke("check")
        self.write(dict(data, verdicts=[]))
        self.invoke("run", *self.cmd, code=2)
        self.assertFalse(self.marker.exists())
        self.write(dict(data, schema=2, packages={"missing-private-test-53891": "1.0"}))
        report = json.loads(self.invoke("check", code=4).stdout)
        self.assertIsNone(report["packages"]["missing-private-test-53891"]["current"])
        self.write(dict(data, schema=2, packages={"../invalid": "1"}))
        self.invoke("check", code=2)
        self.write(dict(data, padding="x" * 20000))
        self.invoke("check", code=2)

    def test_empty_snapshot_fails_without_a_traceback(self):
        subprocess.run(
            ["git", "-C", str(self.root), "rm", "--cached", "example.py"],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            [
                "git",
                "-C",
                str(self.root),
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.invalid",
                "commit",
                "-qm",
                "empty",
            ],
            check=True,
        )
        proc = self.invoke("capture", "--profile", "spaces", *self.cmd, code=2)
        self.assertIn(b"empty", proc.stderr)
        self.assertNotIn(b"Traceback", proc.stderr)
        self.assertFalse(self.marker.exists())

    def test_only_public_versions_are_stored_verbatim(self):
        self.assertEqual(package_name("A_B.C"), "a-b-c")
        with self.assertRaises(InputError):
            package_name("user:secret@example.com")
        with patch("importlib.metadata.version", return_value="1.0+private"):
            result = package_version("example")
            self.assertTrue(result.startswith("sha256:"))
            self.assertNotIn("private", result)
