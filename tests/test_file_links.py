import io
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from portability_receipt.cli import InputError, unpack


class FileLinkTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.archive = Path(tmp.name) / "tree.tar"
        self.root = Path(tmp.name) / "repo"

    def snapshot(self, target):
        with tarfile.open(self.archive, "w") as tar:
            for path, dest in [
                ("tests/example.py", target),
                ("alias", "docs/example.py"),
            ]:
                info = tarfile.TarInfo(path)
                info.type = tarfile.SYMTYPE
                info.linkname = dest
                tar.addfile(info)
            source = tarfile.TarInfo("docs/example.py")
            source.size = 4
            tar.addfile(source, io.BytesIO(b"pass"))

    def test_explicit_copies_only(self):
        self.snapshot("../docs/example.py")
        with self.assertRaises(InputError):
            unpack(self.archive, self.root.parent / "strict")
        unpack(self.archive, self.root, copy_file_links=True)
        copy = self.root / "tests/example.py"
        self.assertFalse(copy.is_symlink())
        self.assertEqual(copy.read_bytes(), b"pass")
        copy.write_bytes(b"edit")
        self.assertEqual((self.root / "docs/example.py").read_bytes(), b"pass")

    def test_reject_unsafe_missing_or_indirect_targets(self):
        for i, dest in enumerate(
            [
                "../../outside",
                "/etc/passwd",
                "C:/file",
                r"..\host",
                "../alias",
                "../docs",
                "missing",
                "example.py",
                "../docs/example.py/",
            ]
        ):
            self.snapshot(dest)
            with self.subTest(dest=dest), self.assertRaises(InputError):
                unpack(self.archive, self.root.parent / str(i), copy_file_links=True)

    def test_copies_count_toward_limit(self):
        self.snapshot("../docs/example.py")
        with (
            patch("portability_receipt.cli.MAX_ARCHIVE_BYTES", 8),
            self.assertRaisesRegex(InputError, "too large"),
        ):
            unpack(self.archive, self.root, copy_file_links=True)
