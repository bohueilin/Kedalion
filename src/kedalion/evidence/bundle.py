"""Evidence bundles: manifest, SHA256SUMS, verification and sealing.

The recursive manifest walk, the mismatch vocabulary and the seal order follow
Hephaestus@73b3111 src/hephaestus/bundle.py:52-153 by specification.
INTEGRITY_LIMITATION is Hermes@5c44823 src/hermes/evidence/artifacts.py:65-68
verbatim. Kedalion departures (domain and limitation keys, LF framing, the SHA256SUMS
mirror, hash chains) are listed in docs/contracts/CONTRACT_PARITY.md.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path, PurePosixPath
from typing import Any

from kedalion.evidence.canonical import (
    canonical_json_line,
    sha256_hex,
    strict_json_loads,
)
from kedalion.evidence.trace import CHAINED_FILES, TraceIntegrityError, verify_chain

MANIFEST = "manifest.json"
SHA256SUMS = "SHA256SUMS"
VERDICT = "verdict.json"
BUNDLE_DOMAIN = "kedalion.bundle.v1"
MANIFEST_SCHEMA_VERSION = 1
INTEGRITY_LIMITATION = (
    "Local SHA-256 chaining is tamper-evident, not independently authenticated; "
    "a party able to rewrite the complete bundle can recompute every local digest."
)
_RESERVED = frozenset({MANIFEST, SHA256SUMS})
_MANIFEST_KEYS = frozenset({"domain", "files", "integrity_limitation", "schema_version"})
_HEX = frozenset("0123456789abcdef")


def _payload_hashes(bundle_dir: Path) -> dict[str, str]:
    """SHA-256 of every regular file except top-level manifest.json and SHA256SUMS."""
    if not bundle_dir.is_dir() or bundle_dir.is_symlink():
        raise ValueError(f"invalid bundle directory:{bundle_dir}")
    files: dict[str, str] = {}
    for path in sorted(bundle_dir.rglob("*"), key=lambda item: item.as_posix()):
        relative = path.relative_to(bundle_dir).as_posix()
        if path.is_symlink():
            raise ValueError(f"symlink:{relative}")
        if path.is_dir() or relative in _RESERVED:
            continue
        if not path.is_file() or "\n" in relative or "\\" in relative:
            raise ValueError(f"unsupported:{relative}")
        try:
            files[relative] = sha256_hex(path.read_bytes())
        except OSError as error:
            raise ValueError(f"unreadable:{relative}") from error
    return files


def _is_payload_path(path: str) -> bool:
    candidate = PurePosixPath(path)
    return (
        candidate.as_posix() == path
        and not candidate.is_absolute()
        and ".." not in candidate.parts
        and path not in _RESERVED
        and path != "."
        and "\n" not in path
        and "\\" not in path
    )


def _parse_manifest(data: bytes) -> dict[str, str]:
    """Return the manifest's file map, or raise ValueError for any schema departure."""
    manifest = strict_json_loads(data)
    if (
        not isinstance(manifest, dict)
        or manifest.keys() != _MANIFEST_KEYS
        or type(manifest["schema_version"]) is not int
        or manifest["schema_version"] != MANIFEST_SCHEMA_VERSION
        or manifest["domain"] != BUNDLE_DOMAIN
        or manifest["integrity_limitation"] != INTEGRITY_LIMITATION
        or not isinstance(manifest["files"], dict)
        or canonical_json_line(manifest) != data
    ):
        raise ValueError("invalid manifest")
    for path, digest in manifest["files"].items():
        valid_digest = isinstance(digest, str) and len(digest) == 64 and set(digest) <= _HEX
        if not (valid_digest and _is_payload_path(path)):
            raise ValueError("invalid manifest entry")
    return manifest["files"]


def write_manifest(bundle_dir: Path) -> dict[str, Any]:
    """Write manifest.json (canonical JSON + LF) over every payload file; return it."""
    manifest = {
        "domain": BUNDLE_DOMAIN,
        "files": _payload_hashes(bundle_dir),
        "integrity_limitation": INTEGRITY_LIMITATION,
        "schema_version": MANIFEST_SCHEMA_VERSION,
    }
    (bundle_dir / MANIFEST).write_bytes(canonical_json_line(manifest))
    return manifest


def _sha256sums_bytes(manifest_bytes: bytes, files: Mapping[str, str]) -> bytes:
    entries = {**files, MANIFEST: sha256_hex(manifest_bytes)}
    lines = (f"{entries[path]}  {path}\n" for path in sorted(entries))
    return "".join(lines).encode("utf-8")


def write_sha256sums(bundle_dir: Path) -> Path:
    """Write GNU-format SHA256SUMS mirroring the manifest plus manifest.json itself."""
    manifest_bytes = (bundle_dir / MANIFEST).read_bytes()
    target = bundle_dir / SHA256SUMS
    target.write_bytes(_sha256sums_bytes(manifest_bytes, _parse_manifest(manifest_bytes)))
    return target


def _verify_digests(bundle_dir: Path) -> list[str]:
    manifest_path = bundle_dir / MANIFEST
    if not manifest_path.is_file() or manifest_path.is_symlink():
        return [f"missing:{MANIFEST}"]
    try:
        manifest_bytes = manifest_path.read_bytes()
        expected = _parse_manifest(manifest_bytes)
    except (OSError, ValueError):
        return [f"changed:{MANIFEST}"]
    try:
        actual = _payload_hashes(bundle_dir)
    except ValueError as error:
        return [str(error)]
    problems = [f"missing:{path}" for path in sorted(expected.keys() - actual.keys())]
    problems += [
        f"changed:{path}"
        for path in sorted(expected.keys() & actual.keys())
        if expected[path] != actual[path]
    ]
    problems += [f"unexpected:{path}" for path in sorted(actual.keys() - expected.keys())]
    sums = bundle_dir / SHA256SUMS
    if sums.is_symlink() or not sums.is_file():
        problems.append(f"missing:{SHA256SUMS}")
    elif sums.read_bytes() != _sha256sums_bytes(manifest_bytes, expected):
        problems.append(f"changed:{SHA256SUMS}")
    return problems


def verify_bundle(bundle_dir: Path) -> list[str]:
    """Every integrity problem of a sealed bundle; an empty list means consistent."""
    problems = _verify_digests(bundle_dir)
    for name in CHAINED_FILES:
        path = bundle_dir / name
        if path.is_file() and not path.is_symlink():
            try:
                verify_chain(path.read_bytes())
            except TraceIntegrityError as error:
                problems.append(f"chain:{name}:{error}")
    return problems


class SealError(RuntimeError):
    """Sealing could not prove that the stored verdict re-derives from stored bytes."""


def seal_bundle(bundle_dir: Path, gate: Callable[[Path], dict[str, Any]]) -> dict[str, Any]:
    """Seal raw evidence, store the verdict, prove it re-derives byte for byte."""
    for name in (MANIFEST, SHA256SUMS, VERDICT):
        if (bundle_dir / name).exists():
            raise SealError(f"bundle already holds {name}; seal a fresh directory")

    def require_intact(stage: str) -> None:
        problems = _verify_digests(bundle_dir)
        if problems:
            raise SealError(f"bundle failed verification after {stage}: {problems}")

    write_manifest(bundle_dir)
    write_sha256sums(bundle_dir)
    provisional = gate(bundle_dir)
    require_intact("the provisional gate run")
    (bundle_dir / VERDICT).write_bytes(canonical_json_line(provisional))
    write_manifest(bundle_dir)
    write_sha256sums(bundle_dir)
    require_intact("sealing the verdict")
    offline = gate(bundle_dir)
    require_intact("the offline gate run")
    if (bundle_dir / VERDICT).read_bytes() != canonical_json_line(offline):
        raise SealError("stored verdict differs from a fresh offline gate run")
    return offline
