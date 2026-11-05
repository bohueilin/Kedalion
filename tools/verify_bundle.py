"""Stdlib-only verifier for Kedalion evidence bundles and Hephaestus v1 manifests.

It imports nothing from kedalion on purpose: canonical JSON, the manifest walk, the
SHA256SUMS mirror and the hash chain are re-implemented from the written contract
(docs/contracts/CONTRACT_PARITY.md), so a writer bug cannot hide behind shared code.
tests/contract/test_verifier_parity.py holds both implementations to the same answers.

Usage: python -I tools/verify_bundle.py [--format kedalion|hephaestus] BUNDLE_DIR
Exit codes: 0 INTERNALLY_CONSISTENT, 1 INVALID_EVIDENCE, 2 usage error.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path, PurePosixPath
from typing import Any

MANIFEST = "manifest.json"
SHA256SUMS = "SHA256SUMS"
BUNDLE_DOMAIN = "kedalion.bundle.v1"
INTEGRITY_LIMITATION = (
    "Local SHA-256 chaining is tamper-evident, not independently authenticated; "
    "a party able to rewrite the complete bundle can recompute every local digest."
)
CHAINED_FILES = ("events.jsonl", "steps.jsonl")
GENESIS_HASH = "0" * 64
RESERVED = {"kedalion": {MANIFEST, SHA256SUMS}, "hephaestus": {MANIFEST}}
MANIFEST_KEYS = {
    "kedalion": {"domain", "files", "integrity_limitation", "schema_version"},
    "hephaestus": {"files", "schema_version"},
}


def _normalize(value: Any) -> Any:
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("canonical JSON numbers must be finite")
        return 0.0 if value == 0.0 else value
    if isinstance(value, dict):
        if not all(isinstance(key, str) for key in value):
            raise ValueError("canonical JSON object keys must be strings")
        return {key: _normalize(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_normalize(item) for item in value]
    if value is None or isinstance(value, (str, int, bool)):
        return value
    raise ValueError(f"unsupported canonical JSON value: {type(value).__name__}")


def canonical(value: Any) -> bytes:
    text = json.dumps(
        _normalize(value),
        allow_nan=False,
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    )
    return text.encode("utf-8")


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _reject(token: str) -> Any:
    raise ValueError(f"nonfinite JSON token: {token}")


def _finite(token: str) -> float:
    value = float(token)
    if not math.isfinite(value):
        raise ValueError(f"nonfinite JSON number: {token}")
    return value


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    if len({key for key, _ in pairs}) != len(pairs):
        raise ValueError("duplicate JSON key")
    return dict(pairs)


def strict_loads(data: bytes) -> Any:
    return json.loads(data, object_pairs_hook=_unique, parse_constant=_reject, parse_float=_finite)


def _scan(bundle_dir: Path, reserved: set[str]) -> dict[str, str]:
    if not bundle_dir.is_dir() or bundle_dir.is_symlink():
        raise ValueError(f"invalid bundle directory:{bundle_dir}")
    files: dict[str, str] = {}
    for path in sorted(bundle_dir.rglob("*"), key=lambda item: item.as_posix()):
        relative = path.relative_to(bundle_dir).as_posix()
        if path.is_symlink():
            raise ValueError(f"symlink:{relative}")
        if path.is_dir() or relative in reserved:
            continue
        if not path.is_file() or "\n" in relative or "\\" in relative:
            raise ValueError(f"unsupported:{relative}")
        try:
            files[relative] = _sha256(path.read_bytes())
        except OSError as error:
            raise ValueError(f"unreadable:{relative}") from error
    return files


def _valid_entry(path: Any, digest: Any, reserved: set[str]) -> bool:
    if not (isinstance(path, str) and isinstance(digest, str)):
        return False
    pure = PurePosixPath(path)
    return (
        pure.as_posix() == path
        and not pure.is_absolute()
        and ".." not in pure.parts
        and path not in reserved
        and path != "."
        and "\n" not in path
        and "\\" not in path
        and len(digest) == 64
        and set(digest) <= set("0123456789abcdef")
    )


def _manifest_files(data: bytes, fmt: str) -> dict[str, str]:
    manifest = strict_loads(data)
    if not isinstance(manifest, dict) or manifest.keys() != MANIFEST_KEYS[fmt]:
        raise ValueError("invalid manifest schema")
    version = manifest["schema_version"]
    if type(version) is not int or version != 1 or not isinstance(manifest["files"], dict):
        raise ValueError("invalid manifest schema")
    if fmt == "kedalion" and (
        manifest["domain"] != BUNDLE_DOMAIN
        or manifest["integrity_limitation"] != INTEGRITY_LIMITATION
        or canonical(manifest) + b"\n" != data
    ):
        raise ValueError("invalid manifest schema")
    files = manifest["files"]
    if not all(_valid_entry(p, d, RESERVED[fmt]) for p, d in files.items()):
        raise ValueError("invalid manifest entry")
    return files


def chain_error(data: bytes) -> str | None:
    """The first defect of a hash-chained JSONL payload, or None when it verifies."""
    if not data:
        return "trace contains no events"
    if not data.endswith(b"\n"):
        return "trace must end with a newline"
    previous = GENESIS_HASH
    for index, line in enumerate(data[:-1].split(b"\n")):
        try:
            record = strict_loads(line)
        except ValueError:
            return f"line {index} is not strict JSON"
        if not isinstance(record, dict) or canonical(record) != line:
            return f"line {index} is not a canonical JSON object"
        sequence = record.get("sequence")
        if type(sequence) is not int or sequence != index:
            return f"expected sequence {index}, observed {sequence}"
        if record.get("previous_hash") != previous:
            return f"previous hash mismatch at sequence {index}"
        claimed = record.pop("current_hash", None)
        if claimed != _sha256(canonical(record)):
            return f"current hash mismatch at sequence {index}"
        previous = claimed
    return None


def verify(bundle_dir: Path, fmt: str = "kedalion") -> list[str]:
    """Every integrity problem, in the vocabulary of kedalion.evidence.bundle."""
    manifest_path = bundle_dir / MANIFEST
    if not manifest_path.is_file() or manifest_path.is_symlink():
        return [f"missing:{MANIFEST}"]
    try:
        manifest_bytes = manifest_path.read_bytes()
        expected = _manifest_files(manifest_bytes, fmt)
    except (OSError, ValueError):
        return [f"changed:{MANIFEST}"]
    try:
        actual = _scan(bundle_dir, RESERVED[fmt])
    except ValueError as error:
        return [str(error)]
    problems = [f"missing:{p}" for p in sorted(expected.keys() - actual.keys())]
    problems += [
        f"changed:{p}" for p in sorted(expected.keys() & actual.keys()) if expected[p] != actual[p]
    ]
    problems += [f"unexpected:{p}" for p in sorted(actual.keys() - expected.keys())]
    if fmt == "hephaestus":
        return problems
    entries = {**expected, MANIFEST: _sha256(manifest_bytes)}
    mirror = "".join(f"{entries[p]}  {p}\n" for p in sorted(entries)).encode("utf-8")
    sums = bundle_dir / SHA256SUMS
    if sums.is_symlink() or not sums.is_file():
        problems.append(f"missing:{SHA256SUMS}")
    elif sums.read_bytes() != mirror:
        problems.append(f"changed:{SHA256SUMS}")
    for name in CHAINED_FILES:
        path = bundle_dir / name
        if path.is_file() and not path.is_symlink():
            error = chain_error(path.read_bytes())
            if error is not None:
                problems.append(f"chain:{name}:{error}")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify an evidence bundle.")
    parser.add_argument("--format", choices=sorted(RESERVED), default="kedalion")
    parser.add_argument("bundle_dir", type=Path)
    args = parser.parse_args(argv)
    problems = verify(args.bundle_dir, args.format)
    report = {
        "bundle": args.bundle_dir.name,
        "evidence_integrity": "INVALID_EVIDENCE" if problems else "INTERNALLY_CONSISTENT",
        "format": args.format,
        "mismatches": problems,
    }
    sys.stdout.write(canonical(report).decode("utf-8") + "\n")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
