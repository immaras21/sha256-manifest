import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cli import main  # noqa: E402


class CliTest(unittest.TestCase):
    def test_build_then_verify(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "tree"
            root.mkdir()
            (root / "a.txt").write_text("one", encoding="utf-8")
            manifest = Path(tmp) / "manifest.txt"
            self.assertEqual(main(["build", str(root), "--out", str(manifest)]), 0)
            self.assertTrue(manifest.is_file())
            self.assertEqual(main(["verify", str(root), "--manifest", str(manifest)]), 0)

    def test_verify_fails_after_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "tree"
            root.mkdir()
            target = root / "a.txt"
            target.write_text("one", encoding="utf-8")
            manifest = Path(tmp) / "manifest.txt"
            main(["build", str(root), "--out", str(manifest)])
            target.write_text("two", encoding="utf-8")
            self.assertEqual(main(["verify", str(root), "--manifest", str(manifest)]), 1)

    def test_missing_manifest_exits_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "tree"
            root.mkdir()
            code = main(["verify", str(root), "--manifest", str(Path(tmp) / "none.txt")])
            self.assertEqual(code, 2)
