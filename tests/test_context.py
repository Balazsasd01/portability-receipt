import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from portability_receipt.project import context


class ContextTest(unittest.TestCase):
    def test_cycles_and_cache(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.py").write_text("import b")
            (root / "b.py").write_text("import a")
            (root / "other.py").touch()

            def index():
                return context(root, "a.py", root / "cache", 8)

            result = index()
            self.assertEqual(result["graph"], {"a.py": ["b.py"], "b.py": ["a.py"]})
            self.assertEqual(result["selected"], ["a.py"])
            self.assertEqual(result, index())
            (root / "a.py").write_text("import other")
            self.assertEqual(index()["graph"]["a.py"], ["other.py"])
