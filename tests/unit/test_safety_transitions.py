"""TRANSITIONS equals the design 3.10 stateDiagram, edge for edge.

The fixture is a verbatim copy of the diagram's transition lines. Two labels need an
alias: "fault latched (reason_code, class)" is Event.LATCH_FAULT, and
"PHYSICAL_RELEASE then ACK" is the ACK edge (PHYSICAL_RELEASE is its recorded precondition).
"""

import re
from pathlib import Path

from kedalion.safety.machine import READY_GUARDS, TRANSITIONS
from kedalion.safety.states import EVENT_OWNER, Event, State

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "safety" / "state_diagram.mmd"
EDGE = re.compile(r"^\s*(\w+) --> (\w+): (.+) / (.+)$")
ALIASES = {
    "fault latched (reason_code, class)": ["LATCH_FAULT"],
    "PHYSICAL_RELEASE then ACK": ["ACK"],
}
# Edges the machine adds beyond the diagram, each justified in machine.py's docstring.
ADDED_EDGES = {
    ("E_STOP_ACTIVE", "ESTOP_PRESSED"),
    ("E_STOP_ACTIVE", "POWER_LOST"),
    ("E_STOP_ACTIVE", "USB_GONE"),
    ("E_STOP_ACTIVE", "PHYSICAL_RELEASE"),
}
# Unbracketed diagram edges that still carry guards: "then ACK" needs the recorded release;
# Every READY entry re-checks its guards, including END_SESSION (Tables 2 and 8c).
GUARDED_WITHOUT_BRACKETS = {
    ("E_STOP_ACTIVE", "ACK"),
    ("RECOVERY", "GUARDS_PASS"),
    ("TELEOP_RECORD", "END_SESSION"),
    ("SHADOW", "END_SESSION"),
}


def diagram_edges() -> dict[tuple[str, str], tuple[str, bool, set[str]]]:
    edges: dict[tuple[str, str], tuple[str, bool, set[str]]] = {}
    for line in FIXTURE.read_text(encoding="utf-8").splitlines():
        match = EDGE.match(line)
        if match is None:
            continue
        source, target, label, owners = match.groups()
        bracketed = "[" in label
        label = re.sub(r"\s*\[.*\]", "", label).strip()
        for event in ALIASES.get(label, label.split(" or ")):
            edges[source, event] = (target, bracketed, set(owners.split(" or ")))
    return edges


def table_edges() -> dict[tuple[str, str], str]:
    return {(s.value, e.value): t.target.value for (s, e), t in TRANSITIONS.items()}


def test_fixture_has_42_labelled_lines_expanding_to_75_edges() -> None:
    lines = FIXTURE.read_text(encoding="utf-8").splitlines()
    assert sum(EDGE.match(line) is not None for line in lines) == 42
    assert len(diagram_edges()) == 75


def test_every_diagram_edge_is_in_the_table_with_the_same_target() -> None:
    table = table_edges()
    for key, (target, _, _) in diagram_edges().items():
        assert table.get(key) == target, key


def test_table_adds_only_the_documented_edges() -> None:
    assert set(table_edges()) - set(diagram_edges()) == ADDED_EDGES


def test_added_edges_stay_in_e_stop_active() -> None:
    for key in ADDED_EDGES:
        assert table_edges()[key] == "E_STOP_ACTIVE"


def test_guards_exist_exactly_where_the_diagram_brackets_them() -> None:
    for key, (_, bracketed, _) in diagram_edges().items():
        edge = TRANSITIONS[State(key[0]), Event(key[1])]
        assert bool(edge.guards) == (bracketed or key in GUARDED_WITHOUT_BRACKETS), key


def test_event_owner_is_listed_on_each_diagram_edge() -> None:
    for (_, event), (_, _, owners) in diagram_edges().items():
        assert EVENT_OWNER[Event(event)].value in owners, event


def test_every_state_reaches_e_stop_active_and_idle_only_by_estop_pressed() -> None:
    hardware = {Event.ESTOP_PRESSED, Event.POWER_LOST, Event.USB_GONE}
    for state in State:
        reached = {e for (s, e), t in TRANSITIONS.items() if s is state and e in hardware}
        assert all(TRANSITIONS[state, e].target is State.E_STOP_ACTIVE for e in reached)
        assert reached == ({Event.ESTOP_PRESSED} if state is State.IDLE else hardware), state


def test_ready_is_reachable_from_e_stop_active_only_through_idle() -> None:
    from_estop = {t.target for (s, _), t in TRANSITIONS.items() if s is State.E_STOP_ACTIVE}
    assert from_estop == {State.E_STOP_ACTIVE, State.IDLE}


def test_every_ready_entry_requires_the_full_ready_guard_set() -> None:
    for key, transition in TRANSITIONS.items():
        if transition.target is State.READY:
            assert READY_GUARDS <= transition.guards, key
