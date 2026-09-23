# sha256-manifest

Build a SHA-256 manifest for a directory, ship the directory, then verify the
copy before the source is deleted. Stdlib only, no install step.

```console
$ python src/cli.py build backups/ --out backups.sha256 --db index.sqlite3
hashed 42 files (18349211 bytes) -> backups.sha256
```

## How it works

`build` walks the tree, hashes each regular file in 1 MiB chunks, and writes a
line per file in the familiar `sha256sum` layout: digest, two spaces, path.
Files with a `.sqlite3` or `.db` suffix are skipped so a live index never ends
up inside its own manifest.

`verify` re-hashes every listed path and reports three buckets: matching,
missing, and mismatched. Extra files found on disk but absent from the manifest
are reported as unlisted; they do not fail the run.

## Commands

| Command | Purpose |
| --- | --- |
| `build ROOT --out FILE` | Hash the tree and write the manifest |
| `build ROOT --db FILE` | Also mirror entries into a SQLite index |
| `verify ROOT --manifest FILE` | Compare the tree against a manifest |
| `--json` | Emit a machine-readable summary on stdout |

Exit codes: `0` clean, `1` missing or mismatched files, `2` usage or I/O error.

## Sample verification

```console
$ python src/cli.py verify backups/ --manifest backups.sha256
ok=42 missing=0 mismatched=0
```

A tampered or truncated file lands in the mismatched list and the command
exits `1`, which is convenient in a transfer script:

```sh
python src/cli.py verify /mnt/incoming/backups --manifest backups.sha256 || exit 1
rm -rf backups/
```

## Output format

Manifest files are plain text with comment lines starting `#`. Every other
line is `<64 hex chars><two spaces><relative path>`, sorted by path. The
SQLite index stores the same fields in an `entries` table keyed by path, which
makes spot checks easy:

```console
$ sqlite3 index.sqlite3 "select count(*), sum(size) from entries"
42|18349211
```

## Development and tests

```console
$ python -m unittest discover -s tests -v
```

`py_compile` and the unittest suite are the whole gate; there are no runtime
dependencies beyond the standard library.

## Limitations

Hashing is single-threaded and reads every byte, so large cold caches take a
while. Symlinks are ignored, permission errors surface as exit code `2`, and
the manifest format does not record timestamps or owners.
