import json
from pathlib import Path

import pytest

from kedalion.evidence.canonical import canonical_json_bytes, sha256_hex
from kedalion.safety.machine import READY_GUARDS, IllegalTransition, SupervisorMachine
from kedalion.safety.states import Event, Owner
from kedalion.safety.translog import verify_transition_log


def write_session(path: Path) -> None:
    m = SupervisorMachine(log_path=path)
    m.fire(Event.ARM, Owner.OPERATOR, dict.fromkeys(READY_GUARDS, True))
    m.fire(Event.START_TELEOP, Owner.OPERATOR, {})
    with pytest.raises(IllegalTransition):
        m.fire(Event.START_AUTO, Owner.OPERATOR, {})
    m.fire(
        Event.CLASS_A_FAULT,
        Owner.SUPERVISOR,
        {},
        reason_code="FRAME_STALE:wrist",
        reaction_class="A",
    )


def rewrite(path: Path, index: int, **changes: object) -> None:
    lines = path.read_bytes().splitlines()
    row = json.loads(lines[index])
    row.update(changes)
    lines[index] = canonical_json_bytes(row)
    path.write_bytes(b"\n".join(lines) + b"\n")


def rehash(row: dict[str, object]) -> dict[str, object]:
    body = {k: v for k, v in row.items() if k != "current_hash"}
    return {**body, "current_hash": sha256_hex(canonical_json_bytes(body))}


def test_clean_session_log_verifies(tmp_path: Path) -> None:
    log = tmp_path / "transitions.jsonl"
    write_session(log)
    assert verify_transition_log(log) == []


def test_edited_target_breaks_the_hash(tmp_path: Path) -> None:
    log = tmp_path / "transitions.jsonl"
    write_session(log)
    rewrite(log, 1, to="AUTONOMOUS_SUPERVISED")
    assert verify_transition_log(log) == [
        "current_hash:1",
        "not_in_table:1",
        "from_state:2",
    ]


def test_deleted_line_breaks_sequence_and_link(tmp_path: Path) -> None:
    log = tmp_path / "transitions.jsonl"
    write_session(log)
    lines = log.read_bytes().splitlines()
    log.write_bytes(b"\n".join([lines[0], *lines[2:]]) + b"\n")
    assert verify_transition_log(log) == [
        "sequence:1",
        "previous_hash:1",
        "from_state:1",
        "sequence:2",
    ]


def test_rehashed_forgery_of_an_illegal_edge_is_still_caught(tmp_path: Path) -> None:
    log = tmp_path / "transitions.jsonl"
    write_session(log)
    lines = log.read_bytes().splitlines()
    forged = rehash({**json.loads(lines[0]), "to": "AUTONOMOUS_SUPERVISED"})
    log.write_bytes(canonical_json_bytes(forged) + b"\n")
    assert verify_transition_log(log) == ["not_in_table:0"]


def test_unparseable_line_stops_the_check(tmp_path: Path) -> None:
    log = tmp_path / "transitions.jsonl"
    write_session(log)
    log.write_bytes(log.read_bytes() + b"not json\n")
    assert verify_transition_log(log) == ["unparseable:4"]


def test_empty_log_has_no_problems(tmp_path: Path) -> None:
    log = tmp_path / "transitions.jsonl"
    log.write_bytes(b"")
    assert verify_transition_log(log) == []
