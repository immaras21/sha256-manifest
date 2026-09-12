import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from manifest import (  # noqa: E402
    ManifestError,
    build_manifest,
    hash_file,
    parse_manifest,
    read_index,
    verify_manifest,
    write_index,
    write_manifest,
)


class HashFileTest(unittest.TestCase):
    def test_known_digest(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.txt"
            path.write_bytes(b"abc")
            self.assertEqual(
                hash_file(path),
                "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
            )


class BuildManifestTest(unittest.TestCase):
    def test_sorted_entries_and_skip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "b.txt").write_text("two", encoding="utf-8")
            (root / "a.txt").write_text("one", encoding="utf-8")
            (root / "index.sqlite3").write_bytes(b"db")
            result = build_manifest(root)
            self.assertEqual([e.relative_path for e in result.entries], ["a.txt", "b.txt"])
            self.assertEqual(result.skipped, ["index.sqlite3"])
            self.assertEqual(result.total_bytes, 6)

    def test_missing_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ManifestError):
                build_manifest(Path(tmp) / "absent")


class ParseManifestTest(unittest.TestCase):
    def test_skips_comments(self):
        text = "# root: data\n" + "0" * 64 + "  a.txt\n"
        entries = parse_manifest(text)
        self.assertEqual([e.relative_path for e in entries], ["a.txt"])

    def test_rejects_short_digest(self):
        with self.assertRaises(ManifestError):
            parse_manifest("abc  a.txt\n")


class VerifyManifestTest(unittest.TestCase):
    def test_reports_missing_and_mismatched(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "keep.txt").write_text("same", encoding="utf-8")
            (root / "edit.txt").write_text("before", encoding="utf-8")
            manifest = root / "manifest.txt"
            write_manifest(build_manifest(root), manifest)
            (root / "edit.txt").write_text("after", encoding="utf-8")
            (root / "keep.txt").unlink()
            entries = parse_manifest(manifest.read_text(encoding="utf-8"))
            checked = verify_manifest(root, entries)
            self.assertIn("keep.txt", checked.missing)
            self.assertIn("edit.txt", checked.mismatched)
            self.assertFalse(checked.clean)


class IndexTest(unittest.TestCase):
    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "data"
            root.mkdir()
            (root / "a.txt").write_text("one", encoding="utf-8")
            db_path = Path(tmp) / "index.sqlite3"
            result = build_manifest(root)
            write_index(db_path, result)
            self.assertEqual(read_index(db_path), result.entries)
