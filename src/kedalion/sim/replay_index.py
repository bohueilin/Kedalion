"""Prepare a D-V study manifest from the session archive and owner-marked free-space ticks.

Annotations use this JSON shape, with one entry per declared session and saved episode:
{"schema_id":"kedalion.replay-annotations.v1","sessions":{"session-id":{"0":[[4,8]],"1":[]}}}.
An empty list explicitly selects no free-space ticks for that episode. Bounds are inclusive.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import sys
from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

from pydantic import BaseModel, ConfigDict

from kedalion.evidence.canonical import canonical_json_line, sha256_hex, strict_json_loads
from kedalion.sim.replay_prereg_freeze import verified_receipt
from kedalion.sim.replay_study_inputs import archive_files, load_study


class _Annotations(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    schema_id: Literal["kedalion.replay-annotations.v1"]
    sessions: dict[str, dict[str, list[list[int]]]]


def _publish(path: Path, data: bytes, validate: Callable[[Path], None] | None = None) -> None:
    with TemporaryDirectory(prefix=".replay-", dir=path.parent) as directory:
        staged = Path(directory) / "pending"
        with staged.open("xb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        if validate is not None:
            validate(staged)
        path.hardlink_to(staged)


def publish_new(path: Path, data: bytes) -> None:
    """Publish complete bytes exclusively. A retry at an occupied name raises FileExistsError."""
    _publish(path, data)


def _digest(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def prepare_index(
    receipt: Path, receipt_sha256: str, sessions_dir: Path, annotations: Path, out: Path
) -> str:
    """Hash the archive, preserve owner ranges and verify exact bytes before publishing."""
    if out.parent.resolve().is_relative_to(sessions_dir.resolve()):
        raise ValueError("manifest destination must be outside the source sessions directory")
    spec = verified_receipt(receipt, receipt_sha256)["spec"]
    selection = _Annotations.model_validate(strict_json_loads(annotations.read_bytes()))
    names = spec["development_sessions"] + spec["held_out_sessions"]
    if set(names) != selection.sessions.keys():
        raise ValueError("annotations must cover exactly the frozen session IDs")
    sessions = {}
    for name in names:
        files = archive_files(sessions_dir, name, spec["recording_mode"])
        ranges = selection.sessions[name]
        if ranges.keys() != {str(index) for index in files.sidecars}:
            raise ValueError(
                f"{name}: supply ranges or [] for every saved episode by decimal index"
            )
        sessions[name] = {
            "metadata_sha256": _digest(files.metadata),
            "registers_sha256": {file: _digest(path) for file, path in files.registers.items()},
            "transitions_sha256": {file: _digest(path) for file, path in files.transitions.items()},
            "episodes": [
                {
                    "episode_index": index,
                    "sidecar_sha256": _digest(files.sidecars[index]),
                    "free_space_ticks": ranges[str(index)],
                }
                for index in sorted(files.sidecars)
            ],
        }
    data = canonical_json_line(
        {"schema_id": "kedalion.replay-study-inputs.v1", "sessions": sessions}
    )

    def validate(staged: Path) -> None:
        load_study(receipt, receipt_sha256, staged, sessions_dir)

    _publish(out, data, validate)
    return sha256_hex(data)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument(
        "--sha256", required=True, help="independently retained freeze receipt digest"
    )
    parser.add_argument("--sessions-dir", type=Path, required=True)
    parser.add_argument("--annotations", type=Path, required=True)
    parser.add_argument(
        "--out", type=Path, required=True, help="new path outside the sessions directory"
    )
    args = parser.parse_args(argv)
    try:
        digest = prepare_index(
            args.receipt, args.sha256, args.sessions_dir, args.annotations, args.out
        )
    except (OSError, ValueError) as error:
        print(f"REFUSED: {error}", file=sys.stderr)
        return 2
    print(f"PREPARED sha256={digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
