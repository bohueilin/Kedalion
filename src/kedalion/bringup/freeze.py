"""Freeze measured values into a config file (the Block-1 measure-and-freeze tasks).

A freeze binds its values to committed exit records whose sealed evidence directories still
verify (G2 verify_bundle) and still hash to each record's SHA256SUMS digest; a missing,
unparsable, FAIL or INVALID_EVIDENCE record, or changed evidence, refuses the freeze before the
file is touched. The config is edited line by line, so each value keeps its same-line appendix
citation (G5 Task 5.15) and gains the record ids with digest prefixes; the version string is
bumped; the edited file must load with the config's own loader, else the old bytes are put
back. configs/freeze_log.jsonl gets one canonical JSON line per freeze: the SHA-256 of the file
before and after, both versions, the records, the values and who froze them.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from kedalion.evidence.bundle import verify_bundle
from kedalion.evidence.canonical import canonical_json_bytes, sha256_hex
from kedalion.exit_criteria import (
    ExitRecord,
    exit_record_path,
    load_exit_record,
    sha256sums_digest,
)

FREEZE_LOG = "configs/freeze_log.jsonl"
RULES = "configs/bringup/freeze_rules.yaml"
KEY_LINE = re.compile(r"^(?P<indent> *)(?P<key>[\w-]+):(?P<rest>.*)$")
VERSION = re.compile(r"^(?P<stem>.+-v)(?P<major>\d+)\.(?P<minor>\d+)\.(?P<patch>\d+)$")


class FreezeRefused(RuntimeError):
    """Missing or failed evidence, or an edit that does not apply to the config."""


def bound_record(
    root: Path, criterion: str, evidence_dir: Path, accept: Iterable[str] = ("PASS", "RECORDED")
) -> ExitRecord:
    """The committed exit record of `criterion`, refused unless its outcome is accepted and
    `evidence_dir` verifies and is the directory the record binds."""
    path = exit_record_path(root, criterion)
    if not path.is_file():
        raise FreezeRefused(f"{criterion}: no exit record at {path}")
    try:
        record = load_exit_record(path)
    except ValueError as error:
        raise FreezeRefused(f"{criterion}: {error}") from error
    allowed = tuple(accept)
    if record.outcome not in allowed:
        raise FreezeRefused(f"{criterion}: outcome {record.outcome}, need one of {allowed}")
    if not Path(evidence_dir).is_dir():
        raise FreezeRefused(f"{criterion}: no evidence directory {evidence_dir}")
    problems = verify_bundle(Path(evidence_dir))
    if problems:
        raise FreezeRefused(f"{criterion}: evidence does not verify: {problems}")
    if sha256sums_digest(evidence_dir) != record.sha256sums_digest:
        raise FreezeRefused(f"{criterion}: {evidence_dir} is not the evidence the record binds")
    return record


def _key_lines(lines: Sequence[str]):
    stack: list[tuple[int, str]] = []
    for number, line in enumerate(lines):
        match = KEY_LINE.match(line)
        if match is None:
            continue
        indent = len(match["indent"])
        while stack and stack[-1][0] >= indent:
            stack.pop()
        stack.append((indent, match["key"]))
        yield number, tuple(key for _, key in stack), match


def set_value(text: str, keys: Sequence[str], value: Any, note: str | None = None) -> str:
    """Replace the value on the one block-style YAML line at the key path `keys` (JSON, which
    YAML reads); the line keeps its comment and gains `note`."""
    lines = text.split("\n")
    hits = [(n, m) for n, path, m in _key_lines(lines) if path == tuple(keys)]
    if len(hits) != 1:
        raise FreezeRefused(f"{'.'.join(keys)}: {len(hits)} matching lines")
    number, match = hits[0]
    old, _, comment = match["rest"].partition("#")
    if not old.strip():
        raise FreezeRefused(f"{'.'.join(keys)} holds a block, not a value")
    comment = comment.strip()
    if note:
        comment = f"{comment} | {note}" if comment else note
    tail = f"  # {comment}" if comment else ""
    lines[number] = f"{match['indent']}{match['key']}: {json.dumps(value, sort_keys=True)}{tail}"
    return "\n".join(lines)


def next_version(version: str) -> str:
    """<name>-v<major>.<minor>.<patch> -> the next minor version."""
    match = VERSION.match(version)
    if match is None:
        raise FreezeRefused(f"version {version!r} is not <name>-v<major>.<minor>.<patch>")
    return f"{match['stem']}{match['major']}.{int(match['minor']) + 1}.0"


def utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def freeze(
    root: Path,
    rel_path: str,
    version_key: str,
    edits: Mapping[tuple[str, ...], Any],
    records: Mapping[str, ExitRecord],
    *,
    check: Callable[[Path], object],
    frozen_by: str,
) -> dict[str, Any]:
    """Write `edits` into root/rel_path, bump its version, log the freeze; returns the entry."""
    if not frozen_by.strip():
        raise FreezeRefused("a freeze names the person who froze the values")
    refused = {c: r.outcome for c, r in records.items() if r.outcome not in ("PASS", "RECORDED")}
    if not records or refused:
        raise FreezeRefused(f"a freeze binds accepted exit records; got {refused or 'none'}")
    path = Path(root) / rel_path
    before = path.read_bytes()
    old = str(yaml.safe_load(before)[version_key])
    new = next_version(old)
    note = ", ".join(f"{c} {r.sha256sums_digest[:12]}" for c, r in sorted(records.items()))
    text = before.decode("utf-8")
    for keys, value in edits.items():
        text = set_value(text, keys, value, note or None)
    after = set_value(text, (version_key,), new).encode("utf-8")
    path.write_bytes(after)
    try:
        check(path)
    except Exception as error:  # noqa: BLE001 (any loader error refuses and restores)
        path.write_bytes(before)
        raise FreezeRefused(f"{rel_path} does not load after the edit: {error}") from error
    entry = {
        "config": rel_path,
        "version": [old, new],
        "sha256": [sha256_hex(before), sha256_hex(after)],
        "records": {c: r.sha256sums_digest for c, r in sorted(records.items())},
        "values": {".".join(keys): value for keys, value in edits.items()},
        "frozen_by": frozen_by,
        "frozen_at_utc": utc_now(),
    }
    log = Path(root) / FREEZE_LOG
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("ab") as handle:
        handle.write(canonical_json_bytes(entry) + b"\n")
    return entry
