"""Hash-chained JSONL: one canonical JSON object per line, bound to its predecessor.

Chain rule copied by specification from Hermes@5c44823
src/hermes/evidence/trace.py:43-93 and 370-397: record 0 links to GENESIS_HASH,
record i links to record i-1's current_hash, and current_hash is the SHA-256 of the
canonical JSON of the record without current_hash.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any, Self

from kedalion.evidence.canonical import (
    canonical_digest,
    canonical_json_bytes,
    canonical_json_line,
    strict_json_loads,
)

GENESIS_HASH = "0" * 64  # Hermes@5c44823 src/hermes/evidence/trace.py:43
CHAIN_FIELDS = ("sequence", "previous_hash", "current_hash")
#: Top-level bundle files whose hash chain verify_bundle checks.
CHAINED_FILES = ("events.jsonl", "steps.jsonl")


class TraceIntegrityError(ValueError):
    """A hash-chained JSONL payload does not verify."""


class ChainWriter:
    """Write records to a new hash-chained JSONL file, flushing every line."""

    def __init__(self, path: Path) -> None:
        self._file = path.open("xb")
        self.sequence = 0
        self.root = GENESIS_HASH

    def append(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        clash = sorted(set(CHAIN_FIELDS) & set(payload))
        if clash:
            raise ValueError(f"payload uses reserved chain fields: {clash}")
        record = {**payload, "sequence": self.sequence, "previous_hash": self.root}
        record["current_hash"] = canonical_digest(record)
        self._file.write(canonical_json_line(record))
        self._file.flush()
        self.sequence += 1
        self.root = record["current_hash"]
        return record

    def close(self) -> None:
        self._file.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()


def write_chain(path: Path, payloads: Iterable[Mapping[str, Any]]) -> str:
    """Write every payload as one chained line; return the root (last current_hash)."""
    with ChainWriter(path) as writer:
        for payload in payloads:
            writer.append(payload)
    return writer.root


def verify_chain(data: bytes) -> str:
    """Return the chain root, or raise TraceIntegrityError naming the first defect."""
    if not data:
        raise TraceIntegrityError("trace contains no events")
    if not data.endswith(b"\n"):
        raise TraceIntegrityError("trace must end with a newline")
    previous = GENESIS_HASH
    for index, line in enumerate(data[:-1].split(b"\n")):
        try:
            record = strict_json_loads(line)
        except ValueError as error:
            raise TraceIntegrityError(f"line {index} is not strict JSON") from error
        if not isinstance(record, dict) or canonical_json_bytes(record) != line:
            raise TraceIntegrityError(f"line {index} is not a canonical JSON object")
        sequence = record.get("sequence")
        if type(sequence) is not int or sequence != index:
            raise TraceIntegrityError(f"expected sequence {index}, observed {sequence}")
        if record.get("previous_hash") != previous:
            raise TraceIntegrityError(f"previous hash mismatch at sequence {index}")
        claimed = record.pop("current_hash", None)
        if claimed != canonical_digest(record):
            raise TraceIntegrityError(f"current hash mismatch at sequence {index}")
        previous = claimed
    return previous
