import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from portability_receipt.project import context, impact_paths


class ImpactTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.cache = self.root / "cache"

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def test_relative_imports_cycles_and_unparsed(self):
        self.write("src/demo/__init__.py", "from .service import run")
        self.write("src/demo/service.py", "from . import core")
        self.write("src/demo/core.py", "import demo.service")
        self.write("test_demo.py", "from demo import run")
        self.write("test_direct.py", "import demo.core")
        self.write("broken.py", "def syntax(")
        result = impact_paths(self.root, ["src/demo/core.py"], self.cache)
        self.assertEqual(result["unparsed"], ["broken.py"])
        self.assertEqual(
            result["paths"]["test_demo.py"],
            [
                "test_demo.py",
                "src/demo/__init__.py",
                "src/demo/service.py",
                "src/demo/core.py",
            ],
        )
        self.assertEqual(
            result["paths"]["test_direct.py"], ["test_direct.py", "src/demo/core.py"]
        )

    def test_ambiguous_modules_budget_and_bad_cache(self):
        self.write("demo.py", "")
        self.write("src/demo.py", "")
        self.write("entry.py", "import demo")
        result = context(self.root, "entry.py", self.cache, 1)
        self.assertEqual(result["graph"]["entry.py"], ["demo.py", "src/demo.py"])
        self.assertFalse(result["entry_in_budget"])
        self.assertEqual(result["omitted"], ["entry.py"])
        for path in self.cache.iterdir():
            path.write_text("{")
        self.assertEqual(result, context(self.root, "entry.py", self.cache, 1))

    def test_rename_and_removed_test_use_old_tree(self):
        def git(*args):
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(self.root),
                    "-c",
                    "user.name=Test",
                    "-c",
                    "user.email=test@example.invalid",
                    *args,
                ],
                check=True,
                capture_output=True,
            )

        git("init", "-q")
        self.write("original.py", "raise RuntimeError('must never import')")
        self.write("test_old.py", "import original")
        git("add", ".")
        git("commit", "-qm", "before")
        git("mv", "original.py", "renamed.py")
        git("rm", "test_old.py")
        self.write("test_new.py", "import renamed")
        git("add", ".")
        git("commit", "-qm", "after")
        self.write("test_new.py", "import uncommitted")
        result = json.loads(
            subprocess.check_output(
                [
                    sys.executable,
                    "-m",
                    "portability_receipt.project",
                    "impact",
                    "--repo",
                    str(self.root),
                    "--base",
                    "HEAD~1",
                ]
            )
        )
        self.assertEqual(
            result["before"]["paths"], {"test_old.py": ["test_old.py", "original.py"]}
        )
        self.assertEqual(
            result["after"]["paths"], {"test_new.py": ["test_new.py", "renamed.py"]}
        )
        self.assertEqual(result["before"]["changed_tests"], ["test_old.py"])
        self.assertEqual(result["after"]["changed_tests"], ["test_new.py"])
        self.assertFalse((self.root / ".receipt").exists())
