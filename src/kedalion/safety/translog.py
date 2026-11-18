"""Offline check of the supervisor's transition log: a pure function of the stored bytes."""

import json
from pathlib import Path
from typing import Any

from kedalion.evidence.canonical import canonical_json_bytes, sha256_hex
from kedalion.safety.machine import GENESIS_HASH, TRANSITIONS
from kedalion.safety.states import EVENT_OWNER


def _digest(record: dict[str, Any]) -> str | None:
    try:
        return sha256_hex(canonical_json_bytes(record))
    except ValueError:
        return None


def verify_transition_log(path: Path) -> list[str]:
    return verify_transition_bytes(Path(path).read_bytes())


def verify_transition_bytes(data: bytes) -> list[str]:
    """Return problems as "<kind>:<line index>"; an empty list means internally consistent.

    Per line: parses as JSON; sequence equals the line index; previous_hash links to the
    prior line; current_hash recomputes; "from" equals the prior line's "to"; an accepted
    line is an edge of TRANSITIONS fired by the event's owner; a refused line does not move.
    """
    problems: list[str] = []
    previous_hash = GENESIS_HASH
    previous_to: object = None
    for index, line in enumerate(data.splitlines()):
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            problems.append(f"unparseable:{index}")
            break
        claimed = record.pop("current_hash", None)
        if record.get("sequence") != index:
            problems.append(f"sequence:{index}")
        if record.get("previous_hash") != previous_hash:
            problems.append(f"previous_hash:{index}")
        if claimed is None or claimed != _digest(record):
            problems.append(f"current_hash:{index}")
        if previous_to is not None and record.get("from") != previous_to:
            problems.append(f"from_state:{index}")
        source, event = record.get("from"), record.get("event")
        keys_ok = isinstance(source, str) and isinstance(event, str)
        edge = TRANSITIONS.get((source, event)) if keys_ok else None
        if record.get("accepted") is True:
            owner_ok = keys_ok and EVENT_OWNER.get(event) == record.get("owner")
            if edge is None or edge.target != record.get("to") or not owner_ok:
                problems.append(f"not_in_table:{index}")
        elif record.get("to") != source:
            problems.append(f"refused_moved:{index}")
        previous_hash = claimed
        previous_to = record.get("to")
    return problems
