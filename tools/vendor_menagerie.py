"""Fetch the pinned Menagerie SO-101 files and verify each SHA-256 (stdlib only).

Run from the repository root:
    python tools/vendor_menagerie.py --dest third_party/menagerie/robotstudio_so101

Every file listed in <dest>/SHA256SUMS is fetched from <base-url>/<path> and its SHA-256 is
compared with the listed value. Nothing is written unless every file matches.
Exit codes: 0 = all files verified and written; 1 = a fetch failed or a digest differed.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
import urllib.request
from collections.abc import Sequence
from pathlib import Path, PurePosixPath

COMMIT = "3abca2e302625cec9429c49806121ea2855cef81"  # Table 9 "Model of record"
DEFAULT_BASE_URL = (
    f"https://raw.githubusercontent.com/google-deepmind/mujoco_menagerie/{COMMIT}/robotstudio_so101"
)


def parse_sums(text: str) -> list[tuple[str, str]]:
    """Parse GNU-format lines '<64 hex>  <relative path>'; reject absolute or '..' paths."""
    entries: list[tuple[str, str]] = []
    for line in text.splitlines():
        if not line.strip():
            continue
        digest, sep, path = line.partition("  ")
        pure = PurePosixPath(path)
        if not sep or len(digest) != 64 or pure.is_absolute() or ".." in pure.parts:
            raise ValueError(f"bad SHA256SUMS line: {line!r}")
        entries.append((digest, path))
    return entries


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fetch and verify the vendored Menagerie files.")
    parser.add_argument("--dest", type=Path, required=True)
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    args = parser.parse_args(argv)
    entries = parse_sums((args.dest / "SHA256SUMS").read_text(encoding="utf-8"))
    fetched: dict[str, bytes] = {}
    for digest, path in entries:
        try:
            with urllib.request.urlopen(f"{args.base_url}/{path}") as response:
                payload = response.read()
        except OSError as exc:
            print(f"fetch failed: {path}: {exc}", file=sys.stderr)
            return 1
        actual = hashlib.sha256(payload).hexdigest()
        if actual != digest:
            print(f"sha256 mismatch: {path}: expected {digest}, got {actual}", file=sys.stderr)
            return 1
        fetched[path] = payload
    for path, payload in fetched.items():
        target = args.dest / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
    print(f"verified and wrote {len(fetched)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
