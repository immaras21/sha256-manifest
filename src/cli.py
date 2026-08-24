"""Command line entry point for the SHA-256 manifest tool."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from manifest import (
    ManifestError,
    build_manifest,
    parse_manifest,
    verify_manifest,
    write_index,
    write_manifest,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="manifest", description="Build and verify SHA-256 manifests"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    build = sub.add_parser("build", help="hash a directory tree")
    build.add_argument("root", type=Path)
    build.add_argument("--out", type=Path, default=Path("manifest.txt"))
    build.add_argument("--db", type=Path, default=None)
    build.add_argument("--json", action="store_true")

    verify = sub.add_parser("verify", help="compare a tree against a manifest")
    verify.add_argument("root", type=Path)
    verify.add_argument("--manifest", type=Path, default=Path("manifest.txt"))
    verify.add_argument("--json", action="store_true")
    return parser


def run_build(args: argparse.Namespace) -> int:
    result = build_manifest(args.root)
    write_manifest(result, args.out)
    if args.db is not None:
        write_index(args.db, result)
    if args.json:
        payload = {
            "files": len(result.entries),
            "bytes": result.total_bytes,
            "skipped": result.skipped,
        }
        print(json.dumps(payload))
    else:
        print(f"hashed {len(result.entries)} files ({result.total_bytes} bytes) -> {args.out}")
    return 0


def run_verify(args: argparse.Namespace) -> int:
    entries = parse_manifest(args.manifest.read_text(encoding="utf-8"))
    result = verify_manifest(args.root, entries)
    if args.json:
        payload = {
            "ok": len(result.ok),
            "missing": result.missing,
            "mismatched": result.mismatched,
            "unlisted": result.unlisted,
        }
        print(json.dumps(payload))
    else:
        print(
            f"ok={len(result.ok)} missing={len(result.missing)} "
            f"mismatched={len(result.mismatched)}"
        )
    return 0 if result.clean else 1


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "build":
            return run_build(args)
        return run_verify(args)
    except (ManifestError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
