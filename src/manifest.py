"""Build and verify SHA-256 manifests for directory transfers."""

from __future__ import annotations

import hashlib
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path

CHUNK_SIZE = 1 << 20
SKIP_SUFFIXES = {".sqlite3", ".db"}


class ManifestError(Exception):
    """Raised when a manifest cannot be built or verified."""


@dataclass(frozen=True)
class Entry:
    """One file recorded in a manifest."""

    relative_path: str
    size: int
    digest: str

    def as_line(self) -> str:
        return f"{self.digest}  {self.relative_path}"


@dataclass
class BuildResult:
    """Outcome of scanning a directory tree."""

    root: Path
    entries: list[Entry] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)

    @property
    def total_bytes(self) -> int:
        return sum(entry.size for entry in self.entries)


@dataclass
class VerifyResult:
    """Comparison of a manifest against the current tree."""

    ok: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    mismatched: list[str] = field(default_factory=list)
    unlisted: list[str] = field(default_factory=list)

    @property
    def clean(self) -> bool:
        return not (self.missing or self.mismatched)


def iter_files(root: Path) -> list[Path]:
    if not root.is_dir():
        raise ManifestError(f"not a directory: {root}")
    files = [path for path in root.rglob("*") if path.is_file()]
    return sorted(files, key=lambda path: path.as_posix())


def hash_file(path: Path, chunk_size: int = CHUNK_SIZE) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_manifest(root: Path) -> BuildResult:
    root = root.resolve()
    result = BuildResult(root=root)
    for path in iter_files(root):
        relative = path.relative_to(root).as_posix()
        if path.suffix in SKIP_SUFFIXES:
            result.skipped.append(relative)
            continue
        result.entries.append(Entry(relative, path.stat().st_size, hash_file(path)))
    return result


def parse_manifest(text: str) -> list[Entry]:
    entries: list[Entry] = []
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        digest, separator, relative = line.partition("  ")
        if not separator or len(digest) != 64:
            raise ManifestError(f"malformed line {number}")
        if any(char not in "0123456789abcdef" for char in digest):
            raise ManifestError(f"bad digest on line {number}")
        entries.append(Entry(relative.strip(), 0, digest))
    return entries


def write_manifest(result: BuildResult, out_path: Path) -> None:
    lines = [f"# root: {result.root.name}", "# sha256  relative-path"]
    lines.extend(entry.as_line() for entry in result.entries)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def verify_manifest(root: Path, entries: list[Entry]) -> VerifyResult:
    root = root.resolve()
    result = VerifyResult()
    listed = set()
    for entry in entries:
        listed.add(entry.relative_path)
        target = root / entry.relative_path
        try:
            target.resolve().relative_to(root)
        except ValueError:
            raise ManifestError(f"path escapes root: {entry.relative_path}") from None
        if not target.is_file():
            result.missing.append(entry.relative_path)
        elif hash_file(target) != entry.digest:
            result.mismatched.append(entry.relative_path)
        else:
            result.ok.append(entry.relative_path)
    for path in iter_files(root):
        relative = path.relative_to(root).as_posix()
        if relative not in listed and path.suffix not in SKIP_SUFFIXES:
            result.unlisted.append(relative)
    return result


def write_index(db_path: Path, result: BuildResult) -> None:
    connection = sqlite3.connect(db_path)
    try:
        with connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS entries ("
                "path TEXT PRIMARY KEY, size INTEGER NOT NULL, digest TEXT NOT NULL)"
            )
            connection.execute("DELETE FROM entries")
            connection.executemany(
                "INSERT INTO entries (path, size, digest) VALUES (?, ?, ?)",
                [(entry.relative_path, entry.size, entry.digest) for entry in result.entries],
            )
    finally:
        connection.close()


def read_index(db_path: Path) -> list[Entry]:
    connection = sqlite3.connect(db_path)
    try:
        rows = connection.execute(
            "SELECT path, size, digest FROM entries ORDER BY path"
        ).fetchall()
    finally:
        connection.close()
    return [Entry(path, size, digest) for path, size, digest in rows]
