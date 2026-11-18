"""Seal a small measurement directory and bind an exit record to it."""

from __future__ import annotations

import shutil
import subprocess
import sys
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path

from kedalion.evidence.bundle import write_manifest, write_sha256sums
from kedalion.evidence.canonical import canonical_json_bytes
from kedalion.exit_criteria import ExitRecord, sha256sums_digest, write_exit_record


def run_verifier(root: Path, evidence_dir: Path) -> int:
    """Exit code of the stdlib verifier tools/verify_bundle.py on evidence_dir."""
    tool = Path(root) / "tools" / "verify_bundle.py"
    return subprocess.run([sys.executable, str(tool), str(evidence_dir)], check=False).returncode


def seal_measurement(
    evidence_dir: Path,
    payloads: Mapping[str, object],
    attachments: Mapping[str, Path | bytes] | None = None,
) -> str:
    """Write each payload as canonical JSON + LF, copy attachments (photos, logs) byte for
    byte, then write the manifest and SHA256SUMS (G2 order); returns the SHA256SUMS digest."""
    evidence_dir = Path(evidence_dir)
    evidence_dir.mkdir(parents=True, exist_ok=False)
    for name, payload in payloads.items():
        (evidence_dir / name).write_bytes(canonical_json_bytes(payload) + b"\n")
    for name, source in (attachments or {}).items():
        if isinstance(source, bytes):
            (evidence_dir / name).write_bytes(source)
        else:
            shutil.copyfile(source, evidence_dir / name)
    write_manifest(evidence_dir)
    write_sha256sums(evidence_dir)
    return sha256sums_digest(evidence_dir)


def record_measurement(
    root: Path, evidence_dir: Path, write_to: Path | None = None, **fields
) -> tuple[ExitRecord, Path]:
    """Exit record for a sealed evidence_dir, written under write_to (default: the repo root)."""
    record = ExitRecord(
        sha256sums_digest=sha256sums_digest(evidence_dir),
        verifier_exit_code=run_verifier(root, evidence_dir),
        recorded_at_utc=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        **fields,
    )
    return record, write_exit_record(write_to or root, record)
