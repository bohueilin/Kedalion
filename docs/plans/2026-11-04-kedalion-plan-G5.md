## G5. Supervisor logic: state machine, limiter, liveness, registers, ports, stop actions

Scope. This group builds the hardware-free supervisor logic of design section 3.10 and appendix Tables 2, 5, 8b, 8c, 8d and 1.27: the 13-state machine with its exact transition table (checked edge for edge against a verbatim copy of the design diagram), guards, latching of FAULT_LATCHED and E_STOP_ACTIVE, and a hash-chained JSONL transition log with an offline verifier; the per-motor slew limiter against the last sent target with per-mode caps from `configs/safety/limits.yaml`; the clamp monitor that derives CLAMP_COUNTER, COUNTER_CLEAR and CLAMP_SATURATED; the Table 5 liveness monitor and the `demote` step that turns its reactions into transitions; the Table 2 register manifest with read-back diff and a write-guarded bus; the MotorBus protocol with an in-memory FakeBus; the HOLD and PARK_THEN_RELEASE stop actions as functions over MotorBus; and USB-serial port binding with the `kedalion ports` command. **No step in this group energizes a servo, opens a serial port or needs hardware attached**: every test runs on FakeBus or fake comports, so none carries `@pytest.mark.hardware`, and the S2/S4/S11 preconditions do not arise here. `kedalion ports list` reads USB descriptors only. The modules under `src/kedalion/safety/` import neither lerobot, serial nor cv2, nor `kedalion.hardware` at run time (the bus type is imported under `TYPE_CHECKING` only). Out of scope, owned elsewhere: the LeRobot adapter that maps MotorBus onto `FeetechMotorsBus` with `normalize=False`, the 30 Hz supervisor loop, per-mode servo register writes (Table 2 addr 41, 46, 48; D-09), the frozen-frame camera detector of Table 5 (needs image data and a calibrated epsilon) and the policy-process-death escalation to FAULT_LATCHED after the 0.5-1.0 s grace of Table 8e (G7); the cage check (G6). Every task runs from the repository root (`cd Kedalion`); the lint steps run `ruff check` and `ruff format --check` with G1's `[tool.ruff]` settings (ruff 0.17.3, line length 100, rules `B, E, F, I, UP, W`). **Depends on** G1 (Task 1.2 `REGISTRARS`, the `dev` group), G2 (`canonical_json_bytes`, which Task 5.2's pinned digest depends on) and, for Task 5.14 only, G3 and G4: its Step 5 edits the last `REGISTRARS` entry, `"kedalion.gates.qa_cli:register"` (G4 Task 4.12), and its Step 4 error lists the subcommands G2-G4 register.

**Interfaces added** (beyond the brief's shared skeleton; the brief's names are used verbatim):

- `kedalion.safety.states`: `Signal` (StrEnum of the ten supervisor signals, used as reason-code prefixes), `EVENT_OWNER: Mapping[Event, Owner]`, `OWNER_RANK`, `by_priority(events) -> list[Event]`. Event values are spelled as in the diagram (`Event.T_HOLD_60S == "T_HOLD_60s"`); `Event.LATCH_FAULT` is the diagram's "fault latched (reason_code, class)" edge.
- `kedalion.safety.machine`: `Transition(target, guards)`, guard sets `READY_GUARDS`, `ARMED_GUARDS` (the eight of Table 8d), `ENABLING_GUARDS`, `AT_REST_GUARDS`, names `FAULT_CLEARED`, `RELEASE_RECORDED`; `GENESIS_HASH`; `TransitionRecord`; `GuardFailed(IllegalTransition)` (both carry `.record`); `SupervisorMachine(state=State.IDLE, log_path=None, *, mono_ns=time.monotonic_ns, wall=<UTC ISO-8601>)` with `.state`, `.records`, `.can_fire(event) -> bool` and `.fire(event, owner, guards=None, *, reason_code="", reaction_class=None)`.
- `kedalion.safety.translog.verify_transition_log(path) -> list[str]` (entries `"<kind>:<line>"`).
- `kedalion.safety.config`: `TBD = "TBD-measure"`, `MaybePositive`, `NotMeasuredError(RuntimeError)`, `FrozenModel`, `load_yaml(path) -> dict`, `measured(value, name) -> float`.
- `kedalion.safety.limiter`: `MODES`, `MODE_FOR_STATE`, `is_gripper(motor)`, `ModeCaps`, `ClampMonitorConfig`, `HoldConfig`, `ParkConfig` (`rest_for`, `tolerance`, `still_step`), `LimitsConfig` (`from_yaml`, `ticks(seconds)`, `caps_for(state, motors)`).
- `kedalion.safety.clamp_monitor.ClampMonitor(cfg, loop_hz)` with `observe(clamped, gap) -> Event | None` and `reset()`.
- `kedalion.safety.liveness`: `LivenessTick(motors_absent, overrun, camera_age_s, policy_stall_ticks)` (the `tick` of `observe`), `LivenessMonitor.reasons`, `serial_timeout_s(cfg, healthy_p999_s)`.
- `kedalion.safety.demote.demote(machine, reaction, reasons) -> list[TransitionRecord]`.
- `kedalion.safety.registers`: `Mismatch(motor, register, expected, observed, kind)` with kind in changed / missing / unmeasured / unexpected; `RegisterManifest(role, expected)` whose `from_yaml(path, role)` takes the bus role ("follower" or "leader"), plus `with_calibration(calibration)`, `registers()`, `digest()`; `read_registers(bus, manifest)`; `WritePolicy`, `load_write_policy(path)`.
- `kedalion.safety.units`: `RESOLUTION`, `JointCalibration(range_min, range_max, degrees)`, `RawCodec` (`from_lerobot_calibration`, `decode`, `encode`).
- `kedalion.safety.stop_actions`: `TORQUE_OFF_STATES`, `TorqueOffRefused`, `ParkOutcome`, `ParkRun`, `hold(bus, last_applied)`, `hold_expired(ticks_in_hold, limits)`, `park_tick(bus, codec, run, limits) -> ParkOutcome`, `release(bus, motors, state)`.
- `kedalion.hardware.bus.FakeBus(registers, *, track_goal=False)` with `.absent`, `.calls`, `.writes(register)`.
- `kedalion.hardware.guarded_bus`: `GuardedBus(inner, policy)` with `commissioning(motors)`, `WriteRefused(PermissionError)`.
- `kedalion.hardware.ports`: `PortIdentity.matches(port)`, `.describe()`, `resolve_all(expected, comports) -> dict[str, str]`, `load_port_identities(path)`.
- `kedalion.hardware.ports_cli`: `add_parser(subparsers)`, `run(args) -> int`, `main(argv=None) -> int`, `system_comports()`. `add_parser` is registered as the G1 `REGISTRARS` entry `"kedalion.hardware.ports_cli:add_parser"` (it adds the `ports` subcommand and sets `func`; G1's `main()` returns `int(args.func(args))`).

**Facts this group relies on** (labels per the brief):

| Fact | Label | Source |
|---|---|---|
| 13 states, every edge, event ownership, "every state has a hardware-owned transition to E_STOP_ACTIVE (IDLE takes only ESTOP_PRESSED)", JSONL fields per transition | doc-stated | design 3.10 stateDiagram and the paragraph after it; appendix Table 8c |
| Eight ARMED entry guards | doc-stated | appendix Table 8d |
| Caps TELEOP 5, AUTONOMOUS 3, PARK and RECOVERY 1 deg/tick, gripper 5 units/tick | doc-stated (the appendix labels the values experience) | appendix Table 8a S6; design 3.10 S6 |
| HOLD re-sends the last applied target, never re-samples Present_Position, at most 60 s; PARK within 3 deg, still 0.5 s, timeout 10 s; torque off only in PARKED, IDLE, E_STOP_ACTIVE | doc-stated | appendix Tables 8b and 8c |
| Clamp saturation: >= 10 consecutive clamped ticks with abs(a - q) not decreasing, or > 50 % of ticks in 1 s | doc-stated (experience in the appendix) | appendix Table 8b class A |
| Liveness: serial timeout max(10 ms, 3 x p99.9); absent 2 ticks HOLD, 5 FAULT_LATCHED; overruns > 2 % per 5 s or 3 consecutive HOLD; camera age 50-150 ms skip, > 150 ms HOLD, > 1 s FAULT via HOLD; fps 30 | doc-stated (thresholds labelled experience) | appendix Table 5 |
| Policy deadline miss > 2 ticks is class A (HOLD) | doc-stated | appendix Table 8b class A; Table 8e row 4 |
| Register lab values (13, 14, 15, 16, 19, 21-23, 28, 33-38, 48), Torque_Enable whitelist {0, 1, 2}, EEPROM write rule | doc-stated | appendix Table 2 |
| D-07 default pinch-release gives gripper Protective_Torque 0 | doc-stated | design section 5 D-07; appendix Table 2 addr 34 |
| LeRobot DEGREES = (raw - mid) x 360 / 4095, gripper RANGE_0_100 clamped; max_relative_target clamps against the present position; sync_read raises ConnectionError, sync_write has no status packet; motor names and IDs 1-6 | doc-stated | LeRobot v0.6.1 `src/lerobot/motors/motors_bus.py:854-911`, `:1173-1197`; `src/lerobot/robots/so_follower/so_follower.py:50-62`, `:223-226` |
| Bus identity (vid 0x1A86, pid 0x55D3 default, CH343 unique serial), resolve at every start, refuse on mismatch | doc-stated; pid unverified on the delivered boards | appendix Table 1.27 |
| pyserial on macOS returns the /dev/cu.* callout node as `device` | doc-stated | pyserial 3.5 `serial/tools/list_ports_osx.py:270` |
| Chain rule: record 0 links to 64 zeros, current_hash = SHA-256 of the canonical JSON without current_hash | doc-stated | Hermes@5c44823 `src/hermes/evidence/trace.py:43-93` |
| The diagram has 42 labelled edge lines that expand to 75 (state, event) edges; the table adds 4 | computed | Task 5.2 test |
| First-record digest `c2463b4358df6d979ddbcb1895b01672739b8df31ce36c1b9b5df5a67b6ee738` (fixed clocks, Hermes canonical JSON) | computed | Task 5.2 test |
| READY guard set = registers match, supply in band, ports bound, calibration hash, e-stop test, supervising human | experience (composed from Table 2 rule and Table 8a S2, S7, S11, S12, S14; the design gives no single list) | this plan |

### Task 5.1: States, events and owners

The vocabulary of design 3.10. The policy owns no transition, so `Owner` has no policy member and `Owner("policy")` raises.

**Files:**
- Create: `src/kedalion/safety/__init__.py`
- Create: `src/kedalion/safety/states.py`
- Test: `tests/unit/test_safety_states.py`

**Step 1: Write the failing test**

`tests/unit/test_safety_states.py`:

```python
import pytest

from kedalion.safety.states import EVENT_OWNER, Event, Owner, Signal, State, by_priority

DESIGN_STATES = {
    "IDLE",
    "READY",
    "TELEOP_RECORD",
    "SHADOW",
    "ARMED",
    "AUTONOMOUS_SUPERVISED",
    "SOFT_CLAMP_WARNING",
    "HOLD",
    "FAULT_LATCHED",
    "RECOVERY",
    "PARKING",
    "PARKED",
    "E_STOP_ACTIVE",
}


def owned_by(owner: Owner) -> set[str]:
    return {event.value for event, who in EVENT_OWNER.items() if who is owner}


def test_thirteen_states_named_as_in_design() -> None:
    assert len(State) == 13
    assert {state.value for state in State} == DESIGN_STATES


def test_hardware_owns_only_the_three_hardware_events() -> None:
    assert owned_by(Owner.HARDWARE) == {"ESTOP_PRESSED", "POWER_LOST", "USB_GONE"}


def test_supervisor_owns_classes_timers_and_derived_events() -> None:
    assert owned_by(Owner.SUPERVISOR) == {
        "CLASS_A_FAULT",
        "CLASS_B_FAULT",
        "FAULT",
        "CLAMP_SATURATED",
        "LATCH_FAULT",
        "T_HOLD_60s",
        "TIMEOUT_10s",
        "AT_REST",
        "CLAMP_COUNTER",
        "COUNTER_CLEAR",
    }


def test_operator_owns_the_operator_events_of_design_3_10() -> None:
    assert owned_by(Owner.OPERATOR) == {
        "ARM",
        "ARM_AUTO",
        "START_TELEOP",
        "START_SHADOW",
        "START_AUTO",
        "STOP",
        "PARK",
        "ACK",
        "ACK_FAULT",
        "END_SESSION",
        "ENABLE_RELEASED",
        "GUARDS_PASS",
        "DISARM",
        "PHYSICAL_RELEASE",
    }


def test_every_event_has_exactly_one_owner() -> None:
    assert set(EVENT_OWNER) == set(Event)


def test_the_policy_is_not_an_owner() -> None:
    with pytest.raises(ValueError, match="policy"):
        Owner("policy")


def test_supervisor_signals_match_design_3_10() -> None:
    assert {signal.value for signal in Signal} == {
        "DEADLINE_MISS",
        "FRAME_STALE",
        "READ_FAIL",
        "TEMP_HI",
        "VOLT_OUT_OF_BAND",
        "CURRENT_HI",
        "STATUS_BIT",
        "CAGE_HIT",
        "CLAMP_SATURATED",
        "HEARTBEAT_LOST",
    }


def test_by_priority_orders_hardware_then_supervisor_then_operator() -> None:
    pending = [Event.START_AUTO, Event.CLASS_A_FAULT, Event.ESTOP_PRESSED, Event.STOP]
    assert by_priority(pending) == [
        Event.ESTOP_PRESSED,
        Event.CLASS_A_FAULT,
        Event.START_AUTO,
        Event.STOP,
    ]
```

**Step 2: Run the test to verify it fails**

Run: `uv run pytest tests/unit/test_safety_states.py -v`

Expected: FAIL at collection: `E   ModuleNotFoundError: No module named 'kedalion.safety'`, summary line `1 error`.

**Step 3: Write the package marker and the module**

`src/kedalion/safety/__init__.py`:

```python
"""Supervisor logic: state machine, limiter, liveness, registers, stop actions (hardware-free)."""
```

`src/kedalion/safety/states.py`:

```python
"""States, events and owners of the supervisor state machine.

Source: design section 3.10 (stateDiagram and the event-ownership paragraph) and
appendix Table 8c. The policy owns no transition, so Owner has no policy member.
"""

from collections.abc import Iterable, Mapping
from enum import StrEnum
from types import MappingProxyType


class State(StrEnum):
    """The 13 states of design 3.10."""

    IDLE = "IDLE"
    READY = "READY"
    TELEOP_RECORD = "TELEOP_RECORD"
    SHADOW = "SHADOW"
    ARMED = "ARMED"
    AUTONOMOUS_SUPERVISED = "AUTONOMOUS_SUPERVISED"
    SOFT_CLAMP_WARNING = "SOFT_CLAMP_WARNING"
    HOLD = "HOLD"
    FAULT_LATCHED = "FAULT_LATCHED"
    RECOVERY = "RECOVERY"
    PARKING = "PARKING"
    PARKED = "PARKED"
    E_STOP_ACTIVE = "E_STOP_ACTIVE"


class Owner(StrEnum):
    """Who may fire an event. Rank: hardware > supervisor > operator."""

    HARDWARE = "hardware"
    SUPERVISOR = "supervisor"
    OPERATOR = "operator"


class Event(StrEnum):
    """Transition events, spelled as in the design 3.10 diagram.

    LATCH_FAULT is the diagram's "fault latched (reason_code, class)" edge.
    CLASS_A_FAULT, CLASS_B_FAULT and FAULT name reaction classes of supervisor signals.
    """

    ESTOP_PRESSED = "ESTOP_PRESSED"
    POWER_LOST = "POWER_LOST"
    USB_GONE = "USB_GONE"
    CLASS_A_FAULT = "CLASS_A_FAULT"
    CLASS_B_FAULT = "CLASS_B_FAULT"
    FAULT = "FAULT"
    CLAMP_SATURATED = "CLAMP_SATURATED"
    LATCH_FAULT = "LATCH_FAULT"
    T_HOLD_60S = "T_HOLD_60s"
    TIMEOUT_10S = "TIMEOUT_10s"
    AT_REST = "AT_REST"
    CLAMP_COUNTER = "CLAMP_COUNTER"
    COUNTER_CLEAR = "COUNTER_CLEAR"
    ARM = "ARM"
    ARM_AUTO = "ARM_AUTO"
    START_TELEOP = "START_TELEOP"
    START_SHADOW = "START_SHADOW"
    START_AUTO = "START_AUTO"
    STOP = "STOP"
    PARK = "PARK"
    ACK = "ACK"
    ACK_FAULT = "ACK_FAULT"
    END_SESSION = "END_SESSION"
    ENABLE_RELEASED = "ENABLE_RELEASED"
    GUARDS_PASS = "GUARDS_PASS"
    DISARM = "DISARM"
    PHYSICAL_RELEASE = "PHYSICAL_RELEASE"


class Signal(StrEnum):
    """Supervisor signals of design 3.10. They become reason codes, not transition events."""

    DEADLINE_MISS = "DEADLINE_MISS"
    FRAME_STALE = "FRAME_STALE"
    READ_FAIL = "READ_FAIL"
    TEMP_HI = "TEMP_HI"
    VOLT_OUT_OF_BAND = "VOLT_OUT_OF_BAND"
    CURRENT_HI = "CURRENT_HI"
    STATUS_BIT = "STATUS_BIT"
    CAGE_HIT = "CAGE_HIT"
    CLAMP_SATURATED = "CLAMP_SATURATED"
    HEARTBEAT_LOST = "HEARTBEAT_LOST"


_HARDWARE_EVENTS = (Event.ESTOP_PRESSED, Event.POWER_LOST, Event.USB_GONE)
_SUPERVISOR_EVENTS = (
    Event.CLASS_A_FAULT,
    Event.CLASS_B_FAULT,
    Event.FAULT,
    Event.CLAMP_SATURATED,
    Event.LATCH_FAULT,
    Event.T_HOLD_60S,
    Event.TIMEOUT_10S,
    Event.AT_REST,
    Event.CLAMP_COUNTER,
    Event.COUNTER_CLEAR,
)


def _owners() -> dict[Event, Owner]:
    owners = dict.fromkeys(Event, Owner.OPERATOR)
    owners.update(dict.fromkeys(_SUPERVISOR_EVENTS, Owner.SUPERVISOR))
    owners.update(dict.fromkeys(_HARDWARE_EVENTS, Owner.HARDWARE))
    return owners


EVENT_OWNER: Mapping[Event, Owner] = MappingProxyType(_owners())
OWNER_RANK: Mapping[Owner, int] = MappingProxyType(
    {Owner.HARDWARE: 0, Owner.SUPERVISOR: 1, Owner.OPERATOR: 2}
)


def by_priority(events: Iterable[Event]) -> list[Event]:
    """Order pending events hardware > supervisor > operator; stable within one owner."""
    return sorted(events, key=lambda event: OWNER_RANK[EVENT_OWNER[event]])
```

**Step 4: Run the test to verify it passes**

Run: `uv run pytest tests/unit/test_safety_states.py -v`

Expected: PASS, summary line `8 passed`.

**Step 5: Lint**

Run: `uv run ruff check src/kedalion/safety tests/unit/test_safety_states.py`

Expected: `All checks passed!`

Run: `uv run ruff format --check src/kedalion/safety tests/unit/test_safety_states.py`

Expected: `3 files already formatted`

**Step 6: Commit**

```bash
git add src/kedalion/safety/__init__.py src/kedalion/safety/states.py tests/unit/test_safety_states.py
git commit -m "feat(safety): states, events and owners of the supervisor machine"
```

### Task 5.2: Transition table, guards, latching and the chained transition log

`TRANSITIONS` must equal the design 3.10 diagram. The fixture is the diagram's transition block copied verbatim from design section 3.10, so the test fails if either drifts. Two additions are documented in the module docstring: hardware events self-loop in E_STOP_ACTIVE, and PHYSICAL_RELEASE is a recorded self-loop that the following ACK requires ("PHYSICAL_RELEASE then ACK"). A missing guard counts as False. Every `fire()` call, accepted or refused, appends one canonical JSON line; the line chain uses the Hermes field names `sequence`, `previous_hash`, `current_hash`. A log that already has records is never appended to (one log per session, suggested name `transitions.jsonl` in the session bundle).

**Files:**
- Create: `tests/fixtures/safety/state_diagram.mmd`
- Create: `src/kedalion/safety/machine.py`
- Test: `tests/unit/test_safety_transitions.py`
- Test: `tests/unit/test_safety_machine.py`

**Step 1: Create the diagram fixture (verbatim copy of the design 3.10 stateDiagram transition lines, 44 lines)**

`tests/fixtures/safety/state_diagram.mmd`:

```text
stateDiagram-v2
    [*] --> IDLE
    IDLE --> READY: ARM [READY guards] / operator
    READY --> TELEOP_RECORD: START_TELEOP / operator
    READY --> SHADOW: START_SHADOW / operator
    READY --> ARMED: ARM_AUTO [8 guards of 8d] / operator
    ARMED --> AUTONOMOUS_SUPERVISED: START_AUTO [enabling input held] / operator
    AUTONOMOUS_SUPERVISED --> SOFT_CLAMP_WARNING: CLAMP_COUNTER / supervisor
    SOFT_CLAMP_WARNING --> AUTONOMOUS_SUPERVISED: COUNTER_CLEAR / supervisor
    SOFT_CLAMP_WARNING --> HOLD: CLAMP_SATURATED or CLASS_A_FAULT or STOP or ENABLE_RELEASED / supervisor or operator
    SOFT_CLAMP_WARNING --> PARKING: CLASS_B_FAULT or PARK / supervisor or operator
    TELEOP_RECORD --> HOLD: CLASS_A_FAULT or STOP / supervisor or operator
    SHADOW --> HOLD: CLASS_A_FAULT or CLASS_B_FAULT or STOP / supervisor or operator
    ARMED --> HOLD: FAULT / supervisor
    AUTONOMOUS_SUPERVISED --> HOLD: CLASS_A_FAULT or STOP or ENABLE_RELEASED / supervisor or operator
    TELEOP_RECORD --> READY: END_SESSION / operator
    SHADOW --> READY: END_SESSION / operator
    TELEOP_RECORD --> PARKING: CLASS_B_FAULT / supervisor
    AUTONOMOUS_SUPERVISED --> PARKING: CLASS_B_FAULT or PARK / supervisor or operator
    HOLD --> READY: ACK [READY guards] / operator
    HOLD --> PARKING: PARK or T_HOLD_60s / operator or supervisor
    HOLD --> FAULT_LATCHED: fault latched (reason_code, class) / supervisor
    FAULT_LATCHED --> RECOVERY: ACK_FAULT / operator
    FAULT_LATCHED --> READY: ACK [full READY guards] / operator
    RECOVERY --> READY: GUARDS_PASS / operator
    RECOVERY --> PARKING: PARK / operator
    PARKING --> PARKED: AT_REST [within 3 deg, still 0.5 s] / supervisor
    PARKING --> HOLD: TIMEOUT_10s / supervisor
    PARKED --> IDLE: DISARM / operator
    PARKED --> READY: ARM [READY guards] / operator
    TELEOP_RECORD --> E_STOP_ACTIVE: ESTOP_PRESSED or POWER_LOST or USB_GONE / hardware
    SHADOW --> E_STOP_ACTIVE: ESTOP_PRESSED or POWER_LOST or USB_GONE / hardware
    ARMED --> E_STOP_ACTIVE: ESTOP_PRESSED or POWER_LOST or USB_GONE / hardware
    AUTONOMOUS_SUPERVISED --> E_STOP_ACTIVE: ESTOP_PRESSED or POWER_LOST or USB_GONE / hardware
    HOLD --> E_STOP_ACTIVE: ESTOP_PRESSED or POWER_LOST or USB_GONE / hardware
    READY --> HOLD: FAULT / supervisor
    IDLE --> E_STOP_ACTIVE: ESTOP_PRESSED / hardware
    READY --> E_STOP_ACTIVE: ESTOP_PRESSED or POWER_LOST or USB_GONE / hardware
    SOFT_CLAMP_WARNING --> E_STOP_ACTIVE: ESTOP_PRESSED or POWER_LOST or USB_GONE / hardware
    PARKING --> E_STOP_ACTIVE: ESTOP_PRESSED or POWER_LOST or USB_GONE / hardware
    PARKED --> E_STOP_ACTIVE: ESTOP_PRESSED or POWER_LOST or USB_GONE / hardware
    RECOVERY --> E_STOP_ACTIVE: ESTOP_PRESSED or POWER_LOST or USB_GONE / hardware
    FAULT_LATCHED --> E_STOP_ACTIVE: ESTOP_PRESSED or POWER_LOST or USB_GONE / hardware
    E_STOP_ACTIVE --> IDLE: PHYSICAL_RELEASE then ACK / operator
```

**Step 2: Write the failing test for the transition table**

The parity test expands every labelled line of the fixture into edges and compares them with `TRANSITIONS`, allowing only the two documented additions.

Create `tests/unit/test_safety_transitions.py`:

```python
"""TRANSITIONS equals the design 3.10 stateDiagram, edge for edge.

The fixture is a verbatim copy of the diagram's transition lines. Two labels need an
alias: "fault latched (reason_code, class)" is Event.LATCH_FAULT, and
"PHYSICAL_RELEASE then ACK" is the ACK edge (PHYSICAL_RELEASE is its recorded precondition).
"""

import re
from pathlib import Path

from kedalion.safety.machine import TRANSITIONS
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
# GUARDS_PASS re-checks the READY guards (Table 8c RECOVERY -> READY "via guards").
GUARDED_WITHOUT_BRACKETS = {("E_STOP_ACTIVE", "ACK"), ("RECOVERY", "GUARDS_PASS")}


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
```

**Step 3: Run it to verify it fails**

```bash
uv run pytest tests/unit/test_safety_transitions.py -v
```

Expected: FAIL at collection with `E   ModuleNotFoundError: No module named 'kedalion.safety.machine'` and the summary line `1 error`.

**Step 4: Implement the transition table**

The module docstring documents the two additions to the diagram; `_build` derives every edge from the design 3.10 diagram, and the guard sets are the READY and ARMED guards of Table 8d.

Create `src/kedalion/safety/machine.py`:

```python
"""Supervisor state machine: transition table, guards, latching, hash-chained JSONL log.

Source: design section 3.10 (stateDiagram, event ownership, the JSONL rule) and appendix
Tables 8c and 8d. tests/unit/test_safety_transitions.py checks TRANSITIONS edge for edge
against a copy of the diagram. Two documented additions: hardware events self-loop in
E_STOP_ACTIVE ("every state has a hardware-owned transition to E_STOP_ACTIVE"), and
PHYSICAL_RELEASE is a recorded self-loop that the later ACK requires
("PHYSICAL_RELEASE then ACK"). Every fire() call, accepted or refused, appends one
canonical JSON line chained by the Hermes rule (Hermes@5c44823 trace.py:43-93).
"""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from kedalion.safety.states import Event, State

GENESIS_HASH = "0" * 64  # Hermes@5c44823 src/hermes/evidence/trace.py:43

# Re-checked at every READY entry (Table 8c READY row).
READY_GUARDS = frozenset(
    {
        "registers_match_manifest",  # Table 2 rule; Table 8a S7
        "supply_voltage_in_band",  # Table 8a S14 READY check
        "ports_bound",  # Table 1.27; Table 8a S12
        "calibration_hash_matches",  # Table 8a S12
        "estop_test_passed",  # Table 8a S2 and S12
        "supervising_human_named",  # Table 8a S11
    }
)
# The eight ARMED entry guards of Table 8d.
ARMED_GUARDS = frozenset(
    {
        "promotion_verdict_admissible",  # 8d.1: PROVEN or CONDITIONAL
        "hw_session_authorized",  # 8d.2
        "estop_test_this_session",  # 8d.3
        "enabling_input_held",  # 8d.4
        "watchdog_selftest_passed",  # 8d.5
        "cage_acceptance_matches",  # 8d.6
        "registers_match_manifest",  # 8d.7
        "spec_frozen_if_eval_rollout",  # 8d.8
    }
)
ENABLING_GUARDS = frozenset({"enabling_input_held"})  # START_AUTO [enabling input held]
AT_REST_GUARDS = frozenset({"within_rest_tolerance", "still_for_dwell"})  # Table 8b
FAULT_CLEARED = "fault_condition_cleared"  # Table 8a S8: latched until the cause clears
RELEASE_RECORDED = "physical_release_recorded"  # computed by the machine, never supplied


@dataclass(frozen=True)
class Transition:
    target: State
    guards: frozenset[str] = frozenset()


def _build() -> dict[tuple[State, Event], Transition]:
    table: dict[tuple[State, Event], Transition] = {}

    def add(
        source: State,
        events: tuple[Event, ...],
        target: State,
        guards: frozenset[str] = frozenset(),
    ) -> None:
        for event in events:
            if (source, event) in table:
                raise ValueError(f"duplicate transition: {source} on {event}")
            table[source, event] = Transition(target, guards)

    s, e = State, Event
    add(s.IDLE, (e.ARM,), s.READY, READY_GUARDS)
    add(s.READY, (e.START_TELEOP,), s.TELEOP_RECORD)
    add(s.READY, (e.START_SHADOW,), s.SHADOW)
    add(s.READY, (e.ARM_AUTO,), s.ARMED, ARMED_GUARDS)
    add(s.READY, (e.FAULT,), s.HOLD)
    add(s.ARMED, (e.START_AUTO,), s.AUTONOMOUS_SUPERVISED, ENABLING_GUARDS)
    add(s.ARMED, (e.FAULT,), s.HOLD)
    add(s.AUTONOMOUS_SUPERVISED, (e.CLAMP_COUNTER,), s.SOFT_CLAMP_WARNING)
    add(s.AUTONOMOUS_SUPERVISED, (e.CLASS_A_FAULT, e.STOP, e.ENABLE_RELEASED), s.HOLD)
    add(s.AUTONOMOUS_SUPERVISED, (e.CLASS_B_FAULT, e.PARK), s.PARKING)
    add(s.SOFT_CLAMP_WARNING, (e.COUNTER_CLEAR,), s.AUTONOMOUS_SUPERVISED)
    add(
        s.SOFT_CLAMP_WARNING,
        (e.CLAMP_SATURATED, e.CLASS_A_FAULT, e.STOP, e.ENABLE_RELEASED),
        s.HOLD,
    )
    add(s.SOFT_CLAMP_WARNING, (e.CLASS_B_FAULT, e.PARK), s.PARKING)
    add(s.TELEOP_RECORD, (e.CLASS_A_FAULT, e.STOP), s.HOLD)
    add(s.TELEOP_RECORD, (e.END_SESSION,), s.READY)
    add(s.TELEOP_RECORD, (e.CLASS_B_FAULT,), s.PARKING)
    add(s.SHADOW, (e.CLASS_A_FAULT, e.CLASS_B_FAULT, e.STOP), s.HOLD)
    add(s.SHADOW, (e.END_SESSION,), s.READY)
    add(s.HOLD, (e.ACK,), s.READY, READY_GUARDS)
    add(s.HOLD, (e.PARK, e.T_HOLD_60S), s.PARKING)
    add(s.HOLD, (e.LATCH_FAULT,), s.FAULT_LATCHED)
    add(s.FAULT_LATCHED, (e.ACK_FAULT,), s.RECOVERY)
    add(s.FAULT_LATCHED, (e.ACK,), s.READY, READY_GUARDS | {FAULT_CLEARED})
    add(s.RECOVERY, (e.GUARDS_PASS,), s.READY, READY_GUARDS)
    add(s.RECOVERY, (e.PARK,), s.PARKING)
    add(s.PARKING, (e.AT_REST,), s.PARKED, AT_REST_GUARDS)
    add(s.PARKING, (e.TIMEOUT_10S,), s.HOLD)
    add(s.PARKED, (e.DISARM,), s.IDLE)
    add(s.PARKED, (e.ARM,), s.READY, READY_GUARDS)
    hardware = (e.ESTOP_PRESSED, e.POWER_LOST, e.USB_GONE)
    for state in State:
        # IDLE takes only ESTOP_PRESSED: power and USB loss show up through bus reads,
        # which may not run in IDLE (design 3.10).
        add(state, (e.ESTOP_PRESSED,) if state is s.IDLE else hardware, s.E_STOP_ACTIVE)
    add(s.E_STOP_ACTIVE, (e.PHYSICAL_RELEASE,), s.E_STOP_ACTIVE)
    add(s.E_STOP_ACTIVE, (e.ACK,), s.IDLE, frozenset({RELEASE_RECORDED}))
    return table


TRANSITIONS: Mapping[tuple[State, Event], Transition] = MappingProxyType(_build())
```

**Step 5: Run the tests to verify they pass**

```bash
uv run pytest tests/unit/test_safety_transitions.py -v
```

Expected: PASS, summary line `8 passed`.

```bash
uv run ruff check src/kedalion/safety/machine.py tests/unit/test_safety_transitions.py
uv run ruff format --check src/kedalion/safety/machine.py tests/unit/test_safety_transitions.py
```

Expected: `All checks passed!` and `2 files already formatted`.

**Step 6: Commit**

```bash
git add tests/fixtures/safety/state_diagram.mmd src/kedalion/safety/machine.py tests/unit/test_safety_transitions.py
git commit -m "feat(safety): transition table checked against the design 3.10 diagram"
```

**Step 7: Write the failing test for the supervisor machine**

Firing, guards (a missing guard counts as False), owners, refused edges and the FAULT_LATCHED latch, which only ACK_FAULT with the fault cleared leaves.

Create `tests/unit/test_safety_machine.py`:

```python
from pathlib import Path

import pytest

from kedalion.safety.machine import (
    ARMED_GUARDS,
    FAULT_CLEARED,
    READY_GUARDS,
    TRANSITIONS,
    GuardFailed,
    IllegalTransition,
    SupervisorMachine,
)
from kedalion.safety.states import EVENT_OWNER, Event, Owner, State

ALL_READY = dict.fromkeys(READY_GUARDS, True)
OP, SUP, HW = Owner.OPERATOR, Owner.SUPERVISOR, Owner.HARDWARE
LOG_KEYS = {
    "sequence",
    "t_mono_ns",
    "t_wall",
    "from",
    "to",
    "event",
    "owner",
    "accepted",
    "guard_results",
    "reason_code",
    "reaction_class",
    "previous_hash",
    "current_hash",
}


def fixed_clock_machine(
    state: State = State.IDLE, log_path: Path | None = None
) -> SupervisorMachine:
    ticks = iter(range(1_000, 10**9, 1_000))
    return SupervisorMachine(
        state,
        log_path,
        mono_ns=lambda: next(ticks),
        wall=lambda: "2026-01-01T00:00:00.000000+00:00",
    )


def test_teleop_session_round_trip() -> None:
    m = fixed_clock_machine()
    m.fire(Event.ARM, OP, ALL_READY)
    m.fire(Event.START_TELEOP, OP, {})
    record = m.fire(Event.END_SESSION, OP, {})
    assert m.state is State.READY
    assert (record.source, record.target, record.accepted) == (
        State.TELEOP_RECORD,
        State.READY,
        True,
    )


def test_missing_guard_counts_as_false_and_state_is_unchanged() -> None:
    m = fixed_clock_machine()
    guards = dict(ALL_READY)
    del guards["ports_bound"]
    with pytest.raises(GuardFailed, match="ports_bound") as info:
        m.fire(Event.ARM, OP, guards)
    assert m.state is State.IDLE
    assert info.value.record.accepted is False
    assert info.value.record.guard_results["ports_bound"] is False


def test_arm_auto_needs_all_eight_table_8d_guards() -> None:
    assert len(ARMED_GUARDS) == 8
    m = fixed_clock_machine(State.READY)
    for missing in sorted(ARMED_GUARDS):
        guards = dict.fromkeys(ARMED_GUARDS - {missing}, True)
        with pytest.raises(GuardFailed, match=missing):
            m.fire(Event.ARM_AUTO, OP, guards)
    m.fire(Event.ARM_AUTO, OP, dict.fromkeys(ARMED_GUARDS, True))
    assert m.state is State.ARMED


def test_wrong_owner_is_refused() -> None:
    m = fixed_clock_machine(State.TELEOP_RECORD)
    with pytest.raises(IllegalTransition, match="owned by operator"):
        m.fire(Event.STOP, SUP, {})
    assert m.state is State.TELEOP_RECORD


def test_policy_cannot_fire_anything() -> None:
    m = fixed_clock_machine(State.AUTONOMOUS_SUPERVISED)
    with pytest.raises(ValueError, match="policy"):
        m.fire(Event.STOP, "policy", {})


def test_every_missing_edge_is_refused() -> None:
    for state in State:
        for event in Event:
            if (state, event) in TRANSITIONS:
                continue
            m = fixed_clock_machine(state)
            with pytest.raises(IllegalTransition):
                m.fire(event, EVENT_OWNER[event], {})
            assert m.state is state


def test_fault_latched_never_auto_clears() -> None:
    m = fixed_clock_machine(State.HOLD)
    m.fire(Event.LATCH_FAULT, SUP, {}, reason_code="READ_FAIL:gripper", reaction_class="A")
    assert m.state is State.FAULT_LATCHED
    for event in (Event.COUNTER_CLEAR, Event.GUARDS_PASS, Event.AT_REST, Event.ARM):
        with pytest.raises(IllegalTransition):
            m.fire(event, EVENT_OWNER[event], {})
    with pytest.raises(GuardFailed, match=FAULT_CLEARED):
        m.fire(Event.ACK, OP, ALL_READY)
    assert m.state is State.FAULT_LATCHED
    m.fire(Event.ACK, OP, {**ALL_READY, FAULT_CLEARED: True})
    assert m.state is State.READY


def test_fault_latched_ack_fault_enters_recovery_then_guards_pass_to_ready() -> None:
    m = fixed_clock_machine(State.FAULT_LATCHED)
    m.fire(Event.ACK_FAULT, OP, {})
    with pytest.raises(GuardFailed):
        m.fire(Event.GUARDS_PASS, OP, {})
    m.fire(Event.GUARDS_PASS, OP, ALL_READY)
    assert m.state is State.READY
```

**Step 8: Run it to verify it fails**

```bash
uv run pytest tests/unit/test_safety_machine.py -v
```

Expected: FAIL at collection with `E   ImportError: cannot import name 'GuardFailed' from 'kedalion.safety.machine'` and the summary line `1 error`.

**Step 9: Implement the supervisor machine**

`fire()` is the only writer of the state; every call, refused or accepted, becomes one hash-chained `TransitionRecord`. The E_STOP_ACTIVE release and the log file come in the next two cycles.

In `src/kedalion/safety/machine.py`, replace these lines:

```python
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from kedalion.safety.states import Event, State
```

with:

```python
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from types import MappingProxyType

from kedalion.evidence.canonical import canonical_json_bytes, sha256_hex
from kedalion.safety.states import EVENT_OWNER, Event, Owner, State
```

Append to the end of `src/kedalion/safety/machine.py`:

```python
@dataclass(frozen=True)
class TransitionRecord:
    sequence: int
    source: State
    target: State
    event: Event
    owner: Owner
    accepted: bool
    guard_results: Mapping[str, bool]
    reason_code: str
    reaction_class: str | None
    t_mono_ns: int
    t_wall: str
    previous_hash: str
    current_hash: str


class IllegalTransition(Exception):
    """No edge for (state, event), or the wrong owner fired it. The refusal is logged."""

    def __init__(self, message: str, record: TransitionRecord) -> None:
        super().__init__(message)
        self.record = record


class GuardFailed(IllegalTransition):
    """The edge exists but at least one guard is False or missing (missing counts as False)."""


def _utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="microseconds")


class SupervisorMachine:
    """The only writer of supervisor state. Demotion and promotion both go through fire()."""

    def __init__(
        self,
        state: State = State.IDLE,
        log_path: Path | None = None,
        *,
        mono_ns: Callable[[], int] = time.monotonic_ns,
        wall: Callable[[], str] = _utc_now,
    ) -> None:
        self.state = State(state)
        self._log_path = Path(log_path) if log_path is not None else None
        self._mono_ns = mono_ns
        self._wall = wall
        self._sequence = 0
        self._previous_hash = GENESIS_HASH
        self.records: list[TransitionRecord] = []

    def can_fire(self, event: Event) -> bool:
        return (self.state, Event(event)) in TRANSITIONS

    def fire(
        self,
        event: Event,
        owner: Owner,
        guards: Mapping[str, bool] | None = None,
        *,
        reason_code: str = "",
        reaction_class: str | None = None,
    ) -> TransitionRecord:
        event, owner = Event(event), Owner(owner)
        supplied = dict(guards or {})
        source = self.state
        context = {
            "from": source.value,
            "event": event.value,
            "owner": owner.value,
            "reason_code": reason_code,
            "reaction_class": reaction_class,
        }
        edge = TRANSITIONS.get((source, event))
        if edge is None or EVENT_OWNER[event] != owner:
            problem = (
                f"no transition from {source} on {event}"
                if edge is None
                else f"{event} is owned by {EVENT_OWNER[event]}, not {owner}"
            )
            raise IllegalTransition(problem, self._append(context, source, False, {}))
        results = {name: supplied.get(name) is True for name in sorted(edge.guards)}
        failed = sorted(name for name, ok in results.items() if not ok)
        if failed:
            refused = self._append(context, source, False, results)
            raise GuardFailed(f"{source} on {event}: guards failed: {', '.join(failed)}", refused)
        record = self._append(context, edge.target, True, results)
        self.state = edge.target
        return record

    def _append(
        self,
        context: dict[str, str | None],
        target: State,
        accepted: bool,
        guard_results: dict[str, bool],
    ) -> TransitionRecord:
        t_mono_ns, t_wall = self._mono_ns(), self._wall()
        body = {
            "sequence": self._sequence,
            "t_mono_ns": t_mono_ns,
            "t_wall": t_wall,
            **context,
            "to": target.value,
            "accepted": accepted,
            "guard_results": guard_results,
            "previous_hash": self._previous_hash,
        }
        current = sha256_hex(canonical_json_bytes(body))
        record = TransitionRecord(
            sequence=self._sequence,
            source=State(context["from"]),
            target=target,
            event=Event(context["event"]),
            owner=Owner(context["owner"]),
            accepted=accepted,
            guard_results=MappingProxyType(dict(guard_results)),
            reason_code=str(context["reason_code"]),
            reaction_class=context["reaction_class"],
            t_mono_ns=t_mono_ns,
            t_wall=t_wall,
            previous_hash=self._previous_hash,
            current_hash=current,
        )
        self._sequence += 1
        self._previous_hash = current
        self.records.append(record)
        return record
```

**Step 10: Run the tests to verify they pass**

```bash
uv run pytest tests/unit/test_safety_machine.py -v
```

Expected: PASS, summary line `8 passed`.

```bash
uv run ruff check src/kedalion/safety/machine.py tests/unit/test_safety_machine.py
uv run ruff format --check src/kedalion/safety/machine.py tests/unit/test_safety_machine.py
```

Expected: `All checks passed!` and `2 files already formatted`.

**Step 11: Commit**

```bash
git add src/kedalion/safety/machine.py tests/unit/test_safety_machine.py
git commit -m "feat(safety): supervisor machine with guards and the fault latch"
```

**Step 12: Write the failing test for the E_STOP_ACTIVE exit**

E_STOP_ACTIVE is left only by PHYSICAL_RELEASE then ACK (to IDLE, never READY); a new hardware event cancels a recorded release, and no caller can supply the release guard.

Append to the end of `tests/unit/test_safety_machine.py`:

```python
def test_e_stop_exit_needs_physical_release_then_ack() -> None:
    m = fixed_clock_machine(State.AUTONOMOUS_SUPERVISED)
    m.fire(Event.ESTOP_PRESSED, HW, {})
    with pytest.raises(GuardFailed, match="physical_release_recorded"):
        m.fire(Event.ACK, OP, {})
    m.fire(Event.PHYSICAL_RELEASE, OP, {})
    m.fire(Event.ACK, OP, {})
    assert m.state is State.IDLE


def test_a_new_hardware_event_cancels_a_recorded_release() -> None:
    m = fixed_clock_machine(State.READY)
    m.fire(Event.USB_GONE, HW, {})
    m.fire(Event.PHYSICAL_RELEASE, OP, {})
    m.fire(Event.ESTOP_PRESSED, HW, {})
    with pytest.raises(GuardFailed):
        m.fire(Event.ACK, OP, {})
    assert m.state is State.E_STOP_ACTIVE


def test_caller_cannot_supply_the_release_guard() -> None:
    m = fixed_clock_machine(State.E_STOP_ACTIVE)
    with pytest.raises(ValueError, match="computed by the machine"):
        m.fire(Event.ACK, OP, {"physical_release_recorded": True})


def test_e_stop_active_cannot_jump_to_ready() -> None:
    m = fixed_clock_machine(State.E_STOP_ACTIVE)
    with pytest.raises(IllegalTransition):
        m.fire(Event.ARM, OP, ALL_READY)


def test_can_fire_reports_edges_without_logging() -> None:
    m = fixed_clock_machine(State.READY)
    assert m.can_fire(Event.FAULT)
    assert not m.can_fire(Event.CLASS_A_FAULT)
    assert m.records == []
```

**Step 13: Run it to verify it fails**

```bash
uv run pytest tests/unit/test_safety_machine.py -v
```

Expected: FAIL, summary line `2 failed, 11 passed`; `FAILED tests/unit/test_safety_machine.py::test_e_stop_exit_needs_physical_release_then_ack`.

**Step 14: Implement the E_STOP_ACTIVE exit**

The machine computes `physical_release_recorded` itself: it is set when PHYSICAL_RELEASE self-loops in E_STOP_ACTIVE and cleared by any other event that lands there.

In `src/kedalion/safety/machine.py`, replace these lines:

```python
        self._previous_hash = GENESIS_HASH
```

with:

```python
        self._previous_hash = GENESIS_HASH
        self._release_recorded = False
```

In `src/kedalion/safety/machine.py`, replace these lines:

```python
        supplied = dict(guards or {})
```

with:

```python
        supplied = dict(guards or {})
        if RELEASE_RECORDED in supplied:
            raise ValueError(f"guard {RELEASE_RECORDED!r} is computed by the machine")
```

In `src/kedalion/safety/machine.py`, replace these lines:

```python
        results = {name: supplied.get(name) is True for name in sorted(edge.guards)}
```

with:

```python
        results = {name: supplied.get(name) is True for name in sorted(edge.guards)}
        if RELEASE_RECORDED in edge.guards:
            results[RELEASE_RECORDED] = self._release_recorded
```

In `src/kedalion/safety/machine.py`, replace these lines:

```python
        self.state = edge.target
```

with:

```python
        self.state = edge.target
        if edge.target is State.E_STOP_ACTIVE:
            self._release_recorded = event is Event.PHYSICAL_RELEASE
```

**Step 15: Run the tests to verify they pass**

```bash
uv run pytest tests/unit/test_safety_machine.py -v
```

Expected: PASS, summary line `13 passed`.

```bash
uv run ruff check src/kedalion/safety/machine.py tests/unit/test_safety_machine.py
uv run ruff format --check src/kedalion/safety/machine.py tests/unit/test_safety_machine.py
```

Expected: `All checks passed!` and `2 files already formatted`.

**Step 16: Commit**

```bash
git add src/kedalion/safety/machine.py tests/unit/test_safety_machine.py
git commit -m "feat(safety): E_STOP_ACTIVE exit only by physical release then ACK"
```

**Step 17: Write the failing test for the chained transition log file**

Every call appends one canonical, chained JSONL line, and an existing log is never appended to. The pinned digest in `test_first_record_digest_is_pinned` depends on the G2 canonical JSON (Hermes semantics, D-12) and on the exact record fields; it is `computed`.

In `tests/unit/test_safety_machine.py`, replace these lines:

```python
from pathlib import Path

import pytest

from kedalion.safety.machine import (
    ARMED_GUARDS,
    FAULT_CLEARED,
    READY_GUARDS,
    TRANSITIONS,
    GuardFailed,
    IllegalTransition,
    SupervisorMachine,
)
```

with:

```python
import json
from pathlib import Path

import pytest

from kedalion.evidence.canonical import canonical_json_bytes
from kedalion.safety.machine import (
    ARMED_GUARDS,
    FAULT_CLEARED,
    READY_GUARDS,
    TRANSITIONS,
    GuardFailed,
    IllegalTransition,
    SupervisorMachine,
)
```

Append to the end of `tests/unit/test_safety_machine.py`:

```python
def test_every_call_appends_one_canonical_chained_line(tmp_path: Path) -> None:
    log = tmp_path / "transitions.jsonl"
    m = fixed_clock_machine(log_path=log)
    m.fire(Event.ARM, OP, ALL_READY)
    with pytest.raises(IllegalTransition):
        m.fire(Event.START_AUTO, OP, {})
    m.fire(Event.START_TELEOP, OP, {})
    lines = log.read_bytes().splitlines()
    assert len(lines) == len(m.records) == 3
    previous = "0" * 64
    for index, line in enumerate(lines):
        row = json.loads(line)
        assert set(row) == LOG_KEYS
        assert canonical_json_bytes(row) == line
        assert row["sequence"] == index
        assert row["previous_hash"] == previous
        previous = row["current_hash"]
    assert [json.loads(x)["accepted"] for x in lines] == [True, False, True]


def test_first_record_digest_is_pinned() -> None:
    m = fixed_clock_machine()
    record = m.fire(Event.ARM, OP, ALL_READY)
    assert record.current_hash == "c2463b4358df6d979ddbcb1895b01672739b8df31ce36c1b9b5df5a67b6ee738"


def test_existing_log_is_never_appended_to(tmp_path: Path) -> None:
    log = tmp_path / "transitions.jsonl"
    log.write_bytes(b'{"sequence":0}\n')
    with pytest.raises(FileExistsError):
        SupervisorMachine(log_path=log)
```

**Step 18: Run it to verify it fails**

```bash
uv run pytest tests/unit/test_safety_machine.py -v
```

Expected: FAIL, summary line `2 failed, 14 passed`; `FAILED tests/unit/test_safety_machine.py::test_every_call_appends_one_canonical_chained_line`.

**Step 19: Implement the chained transition log file**

The constructor refuses a non-empty log, and `_append` writes and fsyncs each record before returning it.

In `src/kedalion/safety/machine.py`, replace these lines:

```python
import time
```

with:

```python
import os
import time
```

In `src/kedalion/safety/machine.py`, replace these lines:

```python
        self._log_path = Path(log_path) if log_path is not None else None
```

with:

```python
        self._log_path = Path(log_path) if log_path is not None else None
        log = self._log_path
        if log is not None and log.exists() and log.stat().st_size > 0:
            raise FileExistsError(f"transition log already has records: {log.name}")
```

In `src/kedalion/safety/machine.py`, replace these lines:

```python
        current = sha256_hex(canonical_json_bytes(body))
```

with:

```python
        current = sha256_hex(canonical_json_bytes(body))
        if self._log_path is not None:
            with self._log_path.open("ab") as handle:
                handle.write(canonical_json_bytes({**body, "current_hash": current}) + b"\n")
                handle.flush()
                os.fsync(handle.fileno())
```

**Step 20: Run the tests to verify they pass**

```bash
uv run pytest tests/unit/test_safety_machine.py -v
```

Expected: PASS, summary line `16 passed`.

```bash
uv run ruff check src/kedalion/safety/machine.py tests/unit/test_safety_machine.py
uv run ruff format --check src/kedalion/safety/machine.py tests/unit/test_safety_machine.py
```

Expected: `All checks passed!` and `2 files already formatted`.

**Step 21: Commit**

```bash
git add src/kedalion/safety/machine.py tests/unit/test_safety_machine.py
git commit -m "feat(safety): hash-chained JSONL transition log"
```


### Task 5.3: Offline verifier for the transition log

A pure function of the stored bytes: it recomputes the chain and replays every line against `TRANSITIONS`, so a forger who rehashes an illegal edge is still caught (`not_in_table`).

**Files:**
- Create: `src/kedalion/safety/translog.py`
- Test: `tests/unit/test_safety_translog.py`

**Step 1: Write the failing test**

`tests/unit/test_safety_translog.py`:

```python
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
```

**Step 2: Run the test to verify it fails**

Run: `uv run pytest tests/unit/test_safety_translog.py -v`

Expected: FAIL at collection: `E   ModuleNotFoundError: No module named 'kedalion.safety.translog'`, summary line `1 error`.

**Step 3: Write the implementation**

`src/kedalion/safety/translog.py`:

```python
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
    """Return problems as "<kind>:<line index>"; an empty list means internally consistent.

    Per line: parses as JSON; sequence equals the line index; previous_hash links to the
    prior line; current_hash recomputes; "from" equals the prior line's "to"; an accepted
    line is an edge of TRANSITIONS fired by the event's owner; a refused line does not move.
    """
    problems: list[str] = []
    previous_hash = GENESIS_HASH
    previous_to: object = None
    for index, line in enumerate(Path(path).read_bytes().splitlines()):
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
```

**Step 4: Run the test to verify it passes**

Run: `uv run pytest tests/unit/test_safety_translog.py -v`

Expected: PASS, summary line `6 passed`.

**Step 5: Lint**

Run: `uv run ruff check src/kedalion/safety/translog.py tests/unit/test_safety_translog.py`

Expected: `All checks passed!`

Run: `uv run ruff format --check src/kedalion/safety/translog.py tests/unit/test_safety_translog.py`

Expected: `2 files already formatted`

**Step 6: Commit**

```bash
git add src/kedalion/safety/translog.py tests/unit/test_safety_translog.py
git commit -m "feat(safety): offline verifier for the transition log"
```

### Task 5.4: Config loading rules, limits config and the slew limiter

`clamp_step` limits each motor's step from the last SENT target (Table 8a S6), not from the present position as LeRobot's `max_relative_target` does. `configs/safety/limits.yaml` holds every motion limit of this group and a `config_version` string that G7's freezes of measured values bump (Task 7.38); unmeasured values are the string `TBD-measure`, and `measured()` raises `NotMeasuredError` when code needs one, so an unmeasured threshold stops a run before any bus I/O. SHADOW uses the TELEOP caps because a human teleoperates in SHADOW (Table 8c).

**Files:**
- Create: `src/kedalion/safety/config.py`
- Create: `configs/safety/limits.yaml`
- Create: `src/kedalion/safety/limiter.py`
- Test: `tests/unit/test_safety_config.py`
- Test: `tests/unit/test_safety_limiter.py`

**Step 1: Write the failing config test**

`tests/unit/test_safety_config.py`:

```python
from pathlib import Path

import pytest

from kedalion.safety.config import TBD, NotMeasuredError, load_yaml, measured


def test_measured_passes_numbers_through() -> None:
    assert measured(3, "x") == 3.0


def test_measured_refuses_tbd_and_names_the_key() -> None:
    with pytest.raises(NotMeasuredError, match=r"park\.timeout_s is TBD-measure"):
        measured(TBD, "park.timeout_s")


def test_load_yaml_requires_schema_version_1(tmp_path: Path) -> None:
    path = tmp_path / "x.yaml"
    path.write_text("schema_version: 2\n", encoding="utf-8")
    with pytest.raises(ValueError, match="schema_version: 1"):
        load_yaml(path)
    path.write_text("schema_version: 1\nloop_hz: 30\n", encoding="utf-8")
    assert load_yaml(path) == {"schema_version": 1, "loop_hz": 30}
```

**Step 2: Run it to verify it fails**

Run: `uv run pytest tests/unit/test_safety_config.py -v`

Expected: FAIL at collection: `E   ModuleNotFoundError: No module named 'kedalion.safety.config'`, summary line `1 error`.

**Step 3: Write the config helper**

`src/kedalion/safety/config.py`:

```python
"""Loading rules shared by configs/safety/*.yaml and configs/robots/ports.yaml.

Every number in those files cites an appendix row in a same-line comment or is the
string TBD-measure. Code that needs a TBD-measure value raises NotMeasuredError rather
than guessing, so an unmeasured threshold stops the run before any bus I/O.
"""

from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, PositiveFloat

TBD = "TBD-measure"
MaybePositive = PositiveFloat | Literal["TBD-measure"]


class NotMeasuredError(RuntimeError):
    """A config value is still TBD-measure."""


class FrozenModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


def load_yaml(path: Path) -> dict[str, Any]:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise ValueError(f"{Path(path).name}: expected a mapping with schema_version: 1")
    return data


def measured(value: float | str, name: str) -> float:
    if value == TBD:
        raise NotMeasuredError(f"{name} is TBD-measure; fill it from its evidence file first")
    return float(value)
```

**Step 4: Run it to verify it passes**

Run: `uv run pytest tests/unit/test_safety_config.py -v`

Expected: PASS, summary line `3 passed`.

**Step 5: Write the failing limiter test**

`tests/unit/test_safety_limiter.py`:

```python
import math
from pathlib import Path

import pytest
from pydantic import ValidationError

from kedalion.safety.config import NotMeasuredError, load_yaml
from kedalion.safety.limiter import LimitsConfig, clamp_step
from kedalion.safety.states import State

REPO = Path(__file__).resolve().parents[2]
LIMITS = REPO / "configs" / "safety" / "limits.yaml"
ARM = [
    "shoulder_pan",
    "shoulder_lift",
    "elbow_flex",
    "wrist_flex",
    "wrist_roll",
    "gripper",
]


def test_step_within_cap_passes_unchanged() -> None:
    sent, clamped = clamp_step({"a": 10.0}, {"a": 12.5}, {"a": 3.0})
    assert sent == {"a": 12.5}
    assert clamped == set()


def test_step_beyond_cap_is_cut_to_the_cap_in_its_direction() -> None:
    sent, clamped = clamp_step({"a": 10.0, "b": 0.0}, {"a": 20.0, "b": -9.0}, {"a": 3.0, "b": 3.0})
    assert sent == {"a": 13.0, "b": -3.0}
    assert clamped == {"a", "b"}


def test_step_exactly_at_cap_is_not_clamped() -> None:
    assert clamp_step({"a": 0.0}, {"a": 3.0}, {"a": 3.0}) == ({"a": 3.0}, set())


def test_reference_is_the_last_sent_target_not_the_present_position() -> None:
    # The arm sagged to 7.0 but the last sent target was 10.0: the cap is measured from 10.0.
    sent, _ = clamp_step({"a": 10.0}, {"a": 20.0}, {"a": 3.0})
    assert sent == {"a": 13.0}


def test_mismatched_motor_sets_are_refused() -> None:
    with pytest.raises(ValueError, match="same motors"):
        clamp_step({"a": 0.0}, {"a": 1.0, "b": 1.0}, {"a": 1.0, "b": 1.0})


@pytest.mark.parametrize("bad", [math.nan, math.inf])
def test_non_finite_target_is_refused(bad: float) -> None:
    with pytest.raises(ValueError, match="non-finite"):
        clamp_step({"a": 0.0}, {"a": bad}, {"a": 1.0})


@pytest.mark.parametrize("cap", [0.0, -1.0, math.inf])
def test_non_positive_or_infinite_cap_is_refused(cap: float) -> None:
    with pytest.raises(ValueError, match="cap"):
        clamp_step({"a": 0.0}, {"a": 1.0}, {"a": cap})


def test_shipped_limits_carry_the_table_8a_s6_caps() -> None:
    cfg = LimitsConfig.from_yaml(LIMITS)
    assert cfg.loop_hz == 30
    assert cfg.caps_for(State.TELEOP_RECORD, ARM)["shoulder_pan"] == 5.0
    assert cfg.caps_for(State.AUTONOMOUS_SUPERVISED, ARM)["elbow_flex"] == 3.0
    assert cfg.caps_for(State.PARKING, ARM)["wrist_flex"] == 1.0
    assert cfg.caps_for(State.RECOVERY, ARM)["wrist_roll"] == 1.0
    assert {
        cfg.caps_for(s, ["gripper"])["gripper"] for s in (State.TELEOP_RECORD, State.PARKING)
    } == {5.0}


def test_shadow_uses_teleop_caps_and_bimanual_names_work() -> None:
    cfg = LimitsConfig.from_yaml(LIMITS)
    caps = cfg.caps_for(State.SHADOW, ["left_gripper.pos", "right_elbow_flex.pos"])
    assert caps == {"left_gripper.pos": 5.0, "right_elbow_flex.pos": 5.0}


def test_states_without_streaming_have_no_caps() -> None:
    cfg = LimitsConfig.from_yaml(LIMITS)
    for state in (State.IDLE, State.READY, State.HOLD, State.E_STOP_ACTIVE):
        with pytest.raises(ValueError, match="streams no new targets"):
            cfg.caps_for(state, ARM)


def test_shipped_rest_pose_is_tbd_measure() -> None:
    cfg = LimitsConfig.from_yaml(LIMITS)
    with pytest.raises(NotMeasuredError, match="rest_pose.follower_left.shoulder_pan"):
        cfg.park.rest_for("follower_left", ARM)


def test_every_mode_must_be_present() -> None:
    data = load_yaml(LIMITS)
    del data["modes"]["RECOVERY"]
    with pytest.raises(ValidationError, match="modes must be exactly"):
        LimitsConfig.model_validate(data)
```

**Step 6: Run it to verify it fails**

Run: `uv run pytest tests/unit/test_safety_limiter.py -v`

Expected: FAIL at collection: `E   ModuleNotFoundError: No module named 'kedalion.safety.limiter'`, summary line `1 error`.

**Step 7: Write the limits config**

Every number cites its appendix row on the same line or is `TBD-measure` (Task 5.15 enforces this).

`configs/safety/limits.yaml`:

```yaml
# Supervisor motion limits (plan group G5). Units are LeRobot units: degrees for the arm
# joints, 0-100 of the calibrated range for the gripper. Every number cites its appendix
# row or is TBD-measure; code raises NotMeasuredError when it needs a TBD-measure value.
schema_version: 1
loop_hz: 30  # Table 5 design rule: fps = 30 end to end
modes:  # max step per tick against the last SENT target (Table 8a S6; values labelled experience)
  TELEOP:
    arm: 5.0  # Table 8a S6: TELEOP 5 deg/tick (150 deg/s)
    gripper: 5.0  # Table 8a S6: gripper 5 units/tick
  AUTONOMOUS:
    arm: 3.0  # Table 8a S6: AUTONOMOUS 3 deg/tick (90 deg/s)
    gripper: 5.0  # Table 8a S6: gripper 5 units/tick
  PARK:
    arm: 1.0  # Table 8a S6: PARK 1 deg/tick; Table 8b PARK_THEN_RELEASE 0.5-1 deg/tick
    gripper: 5.0  # Table 8a S6: gripper 5 units/tick
  RECOVERY:
    arm: 1.0  # Table 8a S6: RECOVERY 1 deg/tick (operator jog step 0.5 deg/tick, Table 8c)
    gripper: 5.0  # Table 8a S6: gripper 5 units/tick
clamp_monitor:
  saturation_consecutive_ticks: 10  # Table 8b class A: >= 10 consecutive clamped ticks
  saturation_window_s: 1.0  # Table 8b class A: > 50 % of ticks in 1 s
  saturation_window_fraction: 0.5  # Table 8b class A: > 50 % of ticks in 1 s
  warning_clamped_ticks_in_window: TBD-measure  # Table 8c SOFT_CLAMP_WARNING; set from the pilot
hold:
  max_s: 60.0  # Table 8b HOLD: time-bounded (<= 60 s) then PARK
park:
  rest_tolerance_arm_deg: 3.0  # Table 8b: every joint within 3 deg of rest
  rest_tolerance_gripper: TBD-measure  # Table 8b states degrees only; the gripper is in 0-100 units
  still_s: 0.5  # Table 8b: still for 0.5 s before torque off
  still_max_step_arm_deg: TBD-measure  # Table 8b "abs(velocity) ~ 0"; noise at rest, Block 1
  still_max_step_gripper: TBD-measure  # Table 8b, gripper units, Block 1
  timeout_s: 10.0  # Table 8b and Table 8c: TIMEOUT_10s, then HOLD
  rest_pose:  # Table 8b documented low-energy rest pose, per unit, LeRobot degrees, Block 1
    follower_left:
      shoulder_pan: TBD-measure  # Table 8b; read at the rest fixture in Block 1
      shoulder_lift: TBD-measure  # Table 8b; model value -0.25 rad needs the per-unit mapping
      elbow_flex: TBD-measure  # Table 8b; model value -1.29 rad needs the per-unit mapping
      wrist_flex: TBD-measure  # Table 8b; read at the rest fixture in Block 1
      wrist_roll: TBD-measure  # Table 8b; read at the rest fixture in Block 1
      gripper: TBD-measure  # Table 8b; read at the rest fixture in Block 1
    follower_right:
      shoulder_pan: TBD-measure  # Table 8b; read at the rest fixture in Block 1
      shoulder_lift: TBD-measure  # Table 8b; model value -0.25 rad needs the per-unit mapping
      elbow_flex: TBD-measure  # Table 8b; model value -1.29 rad needs the per-unit mapping
      wrist_flex: TBD-measure  # Table 8b; read at the rest fixture in Block 1
      wrist_roll: TBD-measure  # Table 8b; read at the rest fixture in Block 1
      gripper: TBD-measure  # Table 8b; read at the rest fixture in Block 1
# Version string of the measured values; every freeze bumps it (plan Task 7.38).
config_version: "limits-v0.1.0"
```

**Step 8: Write the limiter and the limits schema**

`src/kedalion/safety/limiter.py`:

```python
"""Per-motor slew limiter and the configs/safety/limits.yaml schema.

The cap applies to the step from the last SENT target (design 3.10 S6, Table 8a S6).
LeRobot's own max_relative_target clamps against the present position instead
(LeRobot v0.6.1 src/lerobot/robots/so_follower/so_follower.py:223-226); that is a
different rule and is not used.
"""

import math
from collections.abc import Iterable
from pathlib import Path
from typing import Literal

from pydantic import Field, PositiveFloat, PositiveInt, field_validator

from kedalion.safety.config import FrozenModel, MaybePositive, load_yaml, measured
from kedalion.safety.states import State

MODES = ("TELEOP", "AUTONOMOUS", "PARK", "RECOVERY")
# States that stream new targets, and the cap set each uses. SHADOW is human teleop
# (Table 8c SHADOW row). States not listed send no new targets (HOLD re-sends one).
MODE_FOR_STATE = {
    State.TELEOP_RECORD: "TELEOP",
    State.SHADOW: "TELEOP",
    State.AUTONOMOUS_SUPERVISED: "AUTONOMOUS",
    State.SOFT_CLAMP_WARNING: "AUTONOMOUS",
    State.PARKING: "PARK",
    State.RECOVERY: "RECOVERY",
}


def is_gripper(motor: str) -> bool:
    return motor.removesuffix(".pos").endswith("gripper")


class ModeCaps(FrozenModel):
    arm: PositiveFloat
    gripper: PositiveFloat


class ClampMonitorConfig(FrozenModel):
    saturation_consecutive_ticks: PositiveInt
    saturation_window_s: PositiveFloat
    saturation_window_fraction: float = Field(gt=0.0, lt=1.0)
    warning_clamped_ticks_in_window: PositiveInt | Literal["TBD-measure"]


class HoldConfig(FrozenModel):
    max_s: PositiveFloat


class ParkConfig(FrozenModel):
    rest_tolerance_arm_deg: PositiveFloat
    rest_tolerance_gripper: MaybePositive
    still_s: PositiveFloat
    still_max_step_arm_deg: MaybePositive
    still_max_step_gripper: MaybePositive
    timeout_s: PositiveFloat
    rest_pose: dict[str, dict[str, float | Literal["TBD-measure"]]]

    def rest_for(self, arm: str, motors: Iterable[str]) -> dict[str, float]:
        pose = self.rest_pose[arm]
        return {m: measured(pose[m], f"park.rest_pose.{arm}.{m}") for m in motors}

    def tolerance(self, motor: str) -> float:
        if is_gripper(motor):
            return measured(self.rest_tolerance_gripper, "park.rest_tolerance_gripper")
        return self.rest_tolerance_arm_deg

    def still_step(self, motor: str) -> float:
        if is_gripper(motor):
            return measured(self.still_max_step_gripper, "park.still_max_step_gripper")
        return measured(self.still_max_step_arm_deg, "park.still_max_step_arm_deg")


class LimitsConfig(FrozenModel):
    schema_version: Literal[1]
    loop_hz: PositiveInt
    modes: dict[str, ModeCaps]
    clamp_monitor: ClampMonitorConfig
    hold: HoldConfig
    park: ParkConfig
    config_version: str = Field(min_length=1)  # bumped by every freeze (plan Task 7.38)

    @field_validator("modes")
    @classmethod
    def _all_modes(cls, value: dict[str, ModeCaps]) -> dict[str, ModeCaps]:
        if set(value) != set(MODES):
            raise ValueError(f"modes must be exactly {MODES}")
        return value

    @classmethod
    def from_yaml(cls, path: Path) -> "LimitsConfig":
        return cls.model_validate(load_yaml(path))

    def ticks(self, seconds: float) -> int:
        return round(seconds * self.loop_hz)

    def caps_for(self, state: State, motors: Iterable[str]) -> dict[str, float]:
        if state not in MODE_FOR_STATE:
            raise ValueError(f"{state} streams no new targets")
        caps = self.modes[MODE_FOR_STATE[state]]
        return {m: caps.gripper if is_gripper(m) else caps.arm for m in motors}


def clamp_step(
    last_sent: dict[str, float],
    proposed: dict[str, float],
    caps: dict[str, float],
) -> tuple[dict[str, float], set[str]]:
    """Limit each motor's step from the last sent target; return (targets, clamped motors)."""
    if not (proposed.keys() == last_sent.keys() == caps.keys()):
        raise ValueError("last_sent, proposed and caps must name the same motors")
    targets: dict[str, float] = {}
    clamped: set[str] = set()
    for motor, goal in proposed.items():
        start, cap = last_sent[motor], caps[motor]
        if not (math.isfinite(goal) and math.isfinite(start)):
            raise ValueError(f"non-finite target for {motor}")
        if not (math.isfinite(cap) and cap > 0.0):
            raise ValueError(f"cap for {motor} must be finite and > 0")
        step = goal - start
        if abs(step) > cap:
            targets[motor] = start + math.copysign(cap, step)
            clamped.add(motor)
        else:
            targets[motor] = goal
    return targets, clamped
```

**Step 9: Run both tests to verify they pass**

Run: `uv run pytest tests/unit/test_safety_config.py tests/unit/test_safety_limiter.py -v`

Expected: PASS, summary line `18 passed`. (3 config, 15 limiter).

**Step 10: Lint**

Run: `uv run ruff check src/kedalion/safety tests/unit/test_safety_config.py tests/unit/test_safety_limiter.py`

Expected: `All checks passed!`

Run: `uv run ruff format --check src/kedalion/safety tests/unit/test_safety_config.py tests/unit/test_safety_limiter.py`

Expected: `8 files already formatted`

**Step 11: Commit**

```bash
git add src/kedalion/safety/config.py configs/safety/limits.yaml src/kedalion/safety/limiter.py tests/unit/test_safety_config.py tests/unit/test_safety_limiter.py
git commit -m "feat(safety): slew limiter against the last sent target and limits config"
```

### Task 5.5: Clamp monitor: soft-clamp warning and saturation

Derives the supervisor events CLAMP_COUNTER, COUNTER_CLEAR and CLAMP_SATURATED (design 3.10 ownership paragraph). The warning threshold stays `TBD-measure` until the 10-episode pilot gives a clamp rate, so the shipped config refuses to build a monitor; the test supplies a test-only value.

**Files:**
- Create: `src/kedalion/safety/clamp_monitor.py`
- Test: `tests/unit/test_safety_clamp_monitor.py`

**Step 1: Write the failing test**

`tests/unit/test_safety_clamp_monitor.py`:

```python
from pathlib import Path

import pytest

from kedalion.safety.clamp_monitor import ClampMonitor
from kedalion.safety.config import NotMeasuredError
from kedalion.safety.limiter import ClampMonitorConfig, LimitsConfig
from kedalion.safety.states import Event

REPO = Path(__file__).resolve().parents[2]
SHIPPED = LimitsConfig.from_yaml(REPO / "configs" / "safety" / "limits.yaml")
# Test-only warning threshold; the shipped value stays TBD-measure.
CFG = SHIPPED.clamp_monitor.model_copy(update={"warning_clamped_ticks_in_window": 3})
HZ = SHIPPED.loop_hz  # 30 -> a 30-tick window


def run(monitor: ClampMonitor, pattern: list[tuple[bool, float]]) -> list[Event | None]:
    return [monitor.observe({"a"} if hit else set(), gap) for hit, gap in pattern]


def test_shipped_config_refuses_to_build_a_monitor() -> None:
    with pytest.raises(NotMeasuredError, match="warning_clamped_ticks_in_window"):
        ClampMonitor(SHIPPED.clamp_monitor, HZ)


def test_warning_fires_once_then_clears_when_the_window_empties() -> None:
    m = ClampMonitor(CFG, HZ)
    events = run(m, [(True, 1.0), (False, 0.0)] * 3)
    assert events == [None, None, None, None, Event.CLAMP_COUNTER, None]
    events = run(m, [(False, 0.0)] * 30)
    assert events.count(Event.COUNTER_CLEAR) == 1
    assert events[-1] is None


def test_ten_consecutive_clamps_with_a_growing_gap_saturate() -> None:
    m = ClampMonitor(CFG, HZ)
    events = run(m, [(True, 1.0 + 0.1 * i) for i in range(10)])
    assert events[-1] is Event.CLAMP_SATURATED
    assert Event.CLAMP_SATURATED not in events[:-1]


def test_ten_consecutive_clamps_with_a_shrinking_gap_do_not_saturate() -> None:
    m = ClampMonitor(CFG, HZ)
    events = run(m, [(True, 5.0 - 0.1 * i) for i in range(10)])
    assert Event.CLAMP_SATURATED not in events


def test_more_than_half_of_a_one_second_window_saturates() -> None:
    m = ClampMonitor(CFG, HZ)
    pattern = [(True, 5.0), (True, 4.0), (False, 0.0)] * 8
    events = run(m, pattern)
    assert events[-1] is Event.CLAMP_SATURATED  # 16 of the last 24 ticks > 0.5 * 30
    assert Event.CLAMP_SATURATED not in events[:-2]


def test_reset_clears_window_and_warning() -> None:
    m = ClampMonitor(CFG, HZ)
    run(m, [(True, 1.0)] * 3)
    m.reset()
    assert run(m, [(False, 0.0)]) == [None]


def test_config_rejects_a_fraction_outside_zero_one() -> None:
    with pytest.raises(ValueError):
        ClampMonitorConfig(
            saturation_consecutive_ticks=10,
            saturation_window_s=1.0,
            saturation_window_fraction=1.5,
            warning_clamped_ticks_in_window=3,
        )
```

**Step 2: Run the test to verify it fails**

Run: `uv run pytest tests/unit/test_safety_clamp_monitor.py -v`

Expected: FAIL at collection: `E   ModuleNotFoundError: No module named 'kedalion.safety.clamp_monitor'`, summary line `1 error`.

**Step 3: Write the implementation**

`src/kedalion/safety/clamp_monitor.py`:

```python
"""Derives CLAMP_COUNTER, COUNTER_CLEAR and CLAMP_SATURATED from per-tick clamp results.

Saturation (Table 8b class A): >= N consecutive clamped ticks while the action-to-position
gap abs(a - q) has not decreased since the run began, or more than a fraction of the ticks
in a 1 s window clamped. The warning counter is windowed, not per cycle, to avoid chatter
(Table 8c SOFT_CLAMP_WARNING row); its threshold is TBD-measure until the pilot sets it.
"""

from collections import deque

from kedalion.safety.config import measured
from kedalion.safety.limiter import ClampMonitorConfig
from kedalion.safety.states import Event


class ClampMonitor:
    def __init__(self, cfg: ClampMonitorConfig, loop_hz: int) -> None:
        self._window: deque[bool] = deque(maxlen=round(cfg.saturation_window_s * loop_hz))
        self._run_needed = cfg.saturation_consecutive_ticks
        self._fraction = cfg.saturation_window_fraction
        self._warn_at = measured(
            cfg.warning_clamped_ticks_in_window,
            "clamp_monitor.warning_clamped_ticks_in_window",
        )
        self.reset()

    def reset(self) -> None:
        """Call on every entry to AUTONOMOUS_SUPERVISED."""
        self._window.clear()
        self._run = 0
        self._run_start_gap = 0.0
        self._warning = False

    def observe(self, clamped: set[str], gap: float) -> Event | None:
        """gap = max over motors of abs(proposed action - measured position) this tick."""
        hit = bool(clamped)
        self._window.append(hit)
        if hit:
            if self._run == 0:
                self._run_start_gap = gap
            self._run += 1
        else:
            self._run = 0
        count = sum(self._window)
        stuck = self._run >= self._run_needed and gap >= self._run_start_gap
        if stuck or count > self._fraction * self._window.maxlen:
            return Event.CLAMP_SATURATED
        if not self._warning and count >= self._warn_at:
            self._warning = True
            return Event.CLAMP_COUNTER
        if self._warning and count == 0:
            self._warning = False
            return Event.COUNTER_CLEAR
        return None
```

**Step 4: Run the test to verify it passes**

Run: `uv run pytest tests/unit/test_safety_clamp_monitor.py -v`

Expected: PASS, summary line `7 passed`.

**Step 5: Lint**

Run: `uv run ruff check src/kedalion/safety/clamp_monitor.py tests/unit/test_safety_clamp_monitor.py`

Expected: `All checks passed!`

Run: `uv run ruff format --check src/kedalion/safety/clamp_monitor.py tests/unit/test_safety_clamp_monitor.py`

Expected: `2 files already formatted`

**Step 6: Commit**

```bash
git add src/kedalion/safety/clamp_monitor.py tests/unit/test_safety_clamp_monitor.py
git commit -m "feat(safety): clamp monitor for soft-clamp warning and saturation"
```

### Task 5.6: Liveness config and monitor (Table 5)

One `observe()` per supervisor tick; the strongest reaction wins and `reasons` keeps its reason codes (`READ_FAIL:<motor>`, `DEADLINE_MISS:slot_overruns`, `DEADLINE_MISS:policy`, `FRAME_STALE:<camera>`). A non-finite camera age counts as FAULT. Windows use the full window length as denominator, so a partly filled 5 s window cannot trip on its first overrun.

**Files:**
- Create: `configs/safety/liveness.yaml`
- Create: `src/kedalion/safety/liveness.py`
- Test: `tests/unit/test_safety_liveness.py`

**Step 1: Write the failing test**

`tests/unit/test_safety_liveness.py`:

```python
import math
from pathlib import Path

import pytest
from pydantic import ValidationError

from kedalion.safety.config import load_yaml
from kedalion.safety.liveness import (
    LivenessConfig,
    LivenessMonitor,
    LivenessTick,
    Reaction,
    serial_timeout_s,
)

REPO = Path(__file__).resolve().parents[2]
LIVENESS = REPO / "configs" / "safety" / "liveness.yaml"
CFG = LivenessConfig.from_yaml(LIVENESS)


def feed(ticks: list[LivenessTick]) -> list[Reaction]:
    monitor = LivenessMonitor(CFG)
    return [monitor.observe(t) for t in ticks]


def test_shipped_config_carries_table_5_values() -> None:
    assert (CFG.motor_absent_hold_ticks, CFG.motor_absent_fault_ticks) == (2, 5)
    assert (CFG.camera_skip_inference_s, CFG.camera_hold_s, CFG.camera_fault_s) == (
        0.05,
        0.15,
        1.0,
    )
    assert (
        CFG.overrun_window_s,
        CFG.overrun_max_fraction,
        CFG.overrun_consecutive_hold,
    ) == (5.0, 0.02, 3)


def test_serial_timeout_is_the_floor_or_three_times_p999() -> None:
    assert serial_timeout_s(CFG, 0.002) == pytest.approx(0.010)
    assert serial_timeout_s(CFG, 0.005) == pytest.approx(0.015)


@pytest.mark.parametrize(
    ("age", "reaction"),
    [
        (0.049, Reaction.NONE),
        (0.050, Reaction.SKIP_INFERENCE),
        (0.150, Reaction.SKIP_INFERENCE),
        (0.151, Reaction.HOLD),
        (1.000, Reaction.HOLD),
        (1.001, Reaction.FAULT),
        (math.nan, Reaction.FAULT),
    ],
)
def test_camera_age_bands(age: float, reaction: Reaction) -> None:
    assert feed([LivenessTick(camera_age_s={"wrist_left": age})]) == [reaction]


def test_absent_motor_holds_at_two_ticks_and_faults_at_five() -> None:
    absent = LivenessTick(motors_absent=frozenset({"right_gripper"}))
    assert feed([absent] * 5) == [
        Reaction.NONE,
        Reaction.HOLD,
        Reaction.HOLD,
        Reaction.HOLD,
        Reaction.FAULT,
    ]


def test_a_motor_that_answers_again_resets_its_count() -> None:
    absent = LivenessTick(motors_absent=frozenset({"m"}))
    assert feed([absent, LivenessTick(), absent]) == [Reaction.NONE] * 3


def test_three_consecutive_overruns_hold() -> None:
    late = LivenessTick(overrun=True)
    assert feed([late, late, late]) == [Reaction.NONE, Reaction.NONE, Reaction.HOLD]


def test_more_than_two_percent_of_a_five_second_window_holds() -> None:
    sparse = ([LivenessTick(overrun=True)] + [LivenessTick()] * 9) * 4
    reactions = feed(sparse)
    assert reactions[30] is Reaction.HOLD  # 4th overrun: 4 > 0.02 * 150
    assert set(reactions[:30]) == {Reaction.NONE}


def test_policy_deadline_miss_beyond_two_ticks_holds() -> None:
    assert feed([LivenessTick(policy_stall_ticks=n) for n in (1, 2, 3)]) == [
        Reaction.NONE,
        Reaction.NONE,
        Reaction.HOLD,
    ]


def test_strongest_reaction_wins_and_its_reasons_are_kept() -> None:
    monitor = LivenessMonitor(CFG)
    tick = LivenessTick(camera_age_s={"top": 2.0, "wrist": 0.2}, policy_stall_ticks=9)
    assert monitor.observe(tick) is Reaction.FAULT
    assert monitor.reasons == ("FRAME_STALE:top",)


def test_thresholds_must_be_ordered() -> None:
    data = load_yaml(LIVENESS)
    data["camera_hold_s"] = 0.01
    with pytest.raises(ValidationError, match="skip < hold < fault"):
        LivenessConfig.model_validate(data)
```

**Step 2: Run the test to verify it fails**

Run: `uv run pytest tests/unit/test_safety_liveness.py -v`

Expected: FAIL at collection: `E   ModuleNotFoundError: No module named 'kedalion.safety.liveness'`, summary line `1 error`.

**Step 3: Write the liveness config**

`configs/safety/liveness.yaml`:

```yaml
# Host-side liveness rules (plan group G5). The STS3215 has no bus watchdog register, so
# the supervisor watches the bus, its own loop and the cameras (Table 5, "Bus liveness and
# deadlines"; thresholds there are labelled experience). Durations are in seconds.
schema_version: 1
loop_hz: 30  # Table 5 design rule: fps = 30 end to end
serial_timeout_floor_s: 0.010  # Table 5: serial timeout = max(10 ms, 3 x healthy p99.9)
serial_timeout_p999_factor: 3.0  # Table 5: serial timeout = max(10 ms, 3 x healthy p99.9)
motor_absent_hold_ticks: 2  # Table 5: any motor absent 2 consecutive ticks -> HOLD both arms
motor_absent_fault_ticks: 5  # Table 5: absent 5 consecutive ticks -> FAULT_LATCHED
overrun_window_s: 5.0  # Table 5: slot_overruns > 2 % in any 5 s window -> HOLD
overrun_max_fraction: 0.02  # Table 5: slot_overruns > 2 % in any 5 s window -> HOLD
overrun_consecutive_hold: 3  # Table 5: 3 consecutive overruns -> HOLD
camera_skip_inference_s: 0.050  # Table 5: camera age 50-150 ms -> skip inference
camera_hold_s: 0.150  # Table 5: camera age > 150 ms -> HOLD
camera_fault_s: 1.0  # Table 5: camera age > 1 s -> FAULT_LATCHED via HOLD
policy_deadline_miss_ticks: 2  # Table 8b class A: deadline miss > 2 ticks; Table 8e row 4
```

**Step 4: Write the monitor**

`src/kedalion/safety/liveness.py`:

```python
"""Host-side liveness monitor: bus, loop deadline, camera age, policy deadline (Table 5).

observe() is called once per supervisor tick and returns the strongest reaction:
FAULT > HOLD > SKIP_INFERENCE > NONE. It never promotes state; demote() applies it.
"""

import math
from collections import deque
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, PositiveFloat, PositiveInt, model_validator

from kedalion.safety.config import FrozenModel, load_yaml
from kedalion.safety.states import Signal


class Reaction(StrEnum):
    NONE = "NONE"
    SKIP_INFERENCE = "SKIP_INFERENCE"
    HOLD = "HOLD"
    FAULT = "FAULT"


_RANK = {
    Reaction.NONE: 0,
    Reaction.SKIP_INFERENCE: 1,
    Reaction.HOLD: 2,
    Reaction.FAULT: 3,
}


class LivenessConfig(FrozenModel):
    schema_version: Literal[1]
    loop_hz: PositiveInt
    serial_timeout_floor_s: PositiveFloat
    serial_timeout_p999_factor: PositiveFloat
    motor_absent_hold_ticks: PositiveInt
    motor_absent_fault_ticks: PositiveInt
    overrun_window_s: PositiveFloat
    overrun_max_fraction: float = Field(gt=0.0, lt=1.0)
    overrun_consecutive_hold: PositiveInt
    camera_skip_inference_s: PositiveFloat
    camera_hold_s: PositiveFloat
    camera_fault_s: PositiveFloat
    policy_deadline_miss_ticks: PositiveInt

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if not self.camera_skip_inference_s < self.camera_hold_s < self.camera_fault_s:
            raise ValueError("camera thresholds must satisfy skip < hold < fault")
        if not self.motor_absent_hold_ticks < self.motor_absent_fault_ticks:
            raise ValueError("motor_absent_hold_ticks must be < motor_absent_fault_ticks")
        return self

    @classmethod
    def from_yaml(cls, path: Path) -> "LivenessConfig":
        return cls.model_validate(load_yaml(path))


def serial_timeout_s(cfg: LivenessConfig, healthy_p999_s: float) -> float:
    """Table 5: max(floor, factor x the measured healthy p99.9 bus round trip)."""
    return max(cfg.serial_timeout_floor_s, cfg.serial_timeout_p999_factor * healthy_p999_s)


@dataclass(frozen=True)
class LivenessTick:
    motors_absent: frozenset[str] = frozenset()
    overrun: bool = False
    camera_age_s: Mapping[str, float] = field(default_factory=dict)
    policy_stall_ticks: int = 0


class LivenessMonitor:
    def __init__(self, cfg: LivenessConfig) -> None:
        self._cfg = cfg
        self._absent: dict[str, int] = {}
        self._overruns: deque[bool] = deque(maxlen=round(cfg.overrun_window_s * cfg.loop_hz))
        self._overrun_run = 0
        self.reasons: tuple[str, ...] = ()

    def observe(self, tick: LivenessTick) -> Reaction:
        cfg = self._cfg
        found: list[tuple[Reaction, str]] = []
        self._absent = {m: self._absent.get(m, 0) + 1 for m in tick.motors_absent}
        for motor, count in sorted(self._absent.items()):
            if count >= cfg.motor_absent_fault_ticks:
                found.append((Reaction.FAULT, f"{Signal.READ_FAIL}:{motor}"))
            elif count >= cfg.motor_absent_hold_ticks:
                found.append((Reaction.HOLD, f"{Signal.READ_FAIL}:{motor}"))
        self._overruns.append(tick.overrun)
        self._overrun_run = self._overrun_run + 1 if tick.overrun else 0
        too_many = sum(self._overruns) > cfg.overrun_max_fraction * self._overruns.maxlen
        if self._overrun_run >= cfg.overrun_consecutive_hold or too_many:
            found.append((Reaction.HOLD, f"{Signal.DEADLINE_MISS}:slot_overruns"))
        for camera, age in sorted(tick.camera_age_s.items()):
            if not math.isfinite(age) or age > cfg.camera_fault_s:
                found.append((Reaction.FAULT, f"{Signal.FRAME_STALE}:{camera}"))
            elif age > cfg.camera_hold_s:
                found.append((Reaction.HOLD, f"{Signal.FRAME_STALE}:{camera}"))
            elif age >= cfg.camera_skip_inference_s:
                found.append((Reaction.SKIP_INFERENCE, f"{Signal.FRAME_STALE}:{camera}"))
        if tick.policy_stall_ticks > cfg.policy_deadline_miss_ticks:
            found.append((Reaction.HOLD, f"{Signal.DEADLINE_MISS}:policy"))
        reaction = max((r for r, _ in found), key=_RANK.__getitem__, default=Reaction.NONE)
        self.reasons = tuple(reason for r, reason in found if r is reaction)
        return reaction
```

**Step 5: Run the test to verify it passes**

Run: `uv run pytest tests/unit/test_safety_liveness.py -v`

Expected: PASS, summary line `16 passed`.

**Step 6: Lint**

Run: `uv run ruff check src/kedalion/safety/liveness.py tests/unit/test_safety_liveness.py`

Expected: `All checks passed!`

Run: `uv run ruff format --check src/kedalion/safety/liveness.py tests/unit/test_safety_liveness.py`

Expected: `2 files already formatted`

**Step 7: Commit**

```bash
git add configs/safety/liveness.yaml src/kedalion/safety/liveness.py tests/unit/test_safety_liveness.py
git commit -m "feat(safety): liveness monitor with the Table 5 rules"
```

### Task 5.7: Demote liveness reactions through the machine

The watchdog may only demote (design 3.5). HOLD uses whichever edge the current state has (FAULT from READY and ARMED, CLASS_A_FAULT from the active states); FAULT reaches FAULT_LATCHED via HOLD (Table 5). The tests rehearse Table 8e rows 5 and 6 without hardware: a frozen camera reaches HOLD at tick 5 (167 ms, before LeRobot's 500 ms `read_latest` timeout) and FAULT_LATCHED at tick 31; a lost servo reaches HOLD in 2 ticks and FAULT_LATCHED in 5. These are sim-free unit rehearsals, not the Table 8e verification itself, which needs the rig.

**Files:**
- Create: `src/kedalion/safety/demote.py`
- Test: `tests/unit/test_safety_demote.py`

**Step 1: Write the failing test**

`tests/unit/test_safety_demote.py`:

```python
"""Hardware-free rehearsals of Table 8e rows 5 and 6 (camera freeze, servo loss)."""

from pathlib import Path

from kedalion.safety.demote import demote
from kedalion.safety.liveness import (
    LivenessConfig,
    LivenessMonitor,
    LivenessTick,
    Reaction,
)
from kedalion.safety.machine import SupervisorMachine
from kedalion.safety.states import Event, State

REPO = Path(__file__).resolve().parents[2]
CFG = LivenessConfig.from_yaml(REPO / "configs" / "safety" / "liveness.yaml")


def drive(machine: SupervisorMachine, ticks: list[LivenessTick]) -> list[State]:
    monitor = LivenessMonitor(CFG)
    states = []
    for tick in ticks:
        demote(machine, monitor.observe(tick), monitor.reasons)
        states.append(machine.state)
    return states


def test_frozen_camera_holds_before_the_500_ms_timeout_then_latches() -> None:
    machine = SupervisorMachine(State.AUTONOMOUS_SUPERVISED)
    frozen = [LivenessTick(camera_age_s={"wrist_left": k / CFG.loop_hz}) for k in range(40)]
    states = drive(machine, frozen)
    first_hold = states.index(State.HOLD)
    assert first_hold == 5  # age 5/30 s = 167 ms > 150 ms; Table 8e: 150 ms + 1 tick
    assert first_hold / CFG.loop_hz < 0.5
    assert states.index(State.FAULT_LATCHED) == 31  # age 31/30 s > 1 s
    latch = machine.records[-1]
    assert (latch.event, latch.reason_code, latch.reaction_class) == (
        Event.LATCH_FAULT,
        "FRAME_STALE:wrist_left",
        "A",
    )


def test_servo_loss_holds_in_two_ticks_and_latches_in_five() -> None:
    machine = SupervisorMachine(State.TELEOP_RECORD)
    lost = [LivenessTick(motors_absent=frozenset({"elbow_flex"}))] * 5
    assert drive(machine, lost) == [
        State.TELEOP_RECORD,
        State.HOLD,
        State.HOLD,
        State.HOLD,
        State.FAULT_LATCHED,
    ]
    assert [r.event for r in machine.records] == [
        Event.CLASS_A_FAULT,
        Event.LATCH_FAULT,
    ]


def test_ready_uses_the_fault_edge() -> None:
    machine = SupervisorMachine(State.READY)
    demote(machine, Reaction.HOLD, ["READ_FAIL:gripper"])
    assert machine.state is State.HOLD
    assert machine.records[-1].event is Event.FAULT


def test_fault_from_an_active_state_passes_through_hold() -> None:
    machine = SupervisorMachine(State.SHADOW)
    demote(machine, Reaction.FAULT, ["FRAME_STALE:top"])
    assert [(r.source, r.target) for r in machine.records] == [
        (State.SHADOW, State.HOLD),
        (State.HOLD, State.FAULT_LATCHED),
    ]


def test_skip_inference_and_none_change_nothing() -> None:
    machine = SupervisorMachine(State.AUTONOMOUS_SUPERVISED)
    assert demote(machine, Reaction.SKIP_INFERENCE, ["FRAME_STALE:top"]) == []
    assert demote(machine, Reaction.NONE, []) == []
    assert machine.state is State.AUTONOMOUS_SUPERVISED


def test_parking_and_idle_are_left_alone() -> None:
    for state in (State.PARKING, State.IDLE, State.PARKED, State.E_STOP_ACTIVE):
        machine = SupervisorMachine(state)
        assert demote(machine, Reaction.FAULT, ["READ_FAIL:m"]) == []
        assert machine.state is state
```

**Step 2: Run the test to verify it fails**

Run: `uv run pytest tests/unit/test_safety_demote.py -v`

Expected: FAIL at collection: `E   ModuleNotFoundError: No module named 'kedalion.safety.demote'`, summary line `1 error`.

**Step 3: Write the implementation**

`src/kedalion/safety/demote.py`:

```python
"""Apply a liveness reaction to the state machine. Demote only (design 3.5: "demote only").

HOLD enters HOLD through the edge the current state has (FAULT from READY or ARMED,
CLASS_A_FAULT from the active states). FAULT goes to FAULT_LATCHED via HOLD (Table 5).
States without such an edge are left alone; for example PARKING keeps parking until
AT_REST or TIMEOUT_10s, exactly as the design 3.10 diagram allows.
"""

from collections.abc import Sequence

from kedalion.safety.liveness import Reaction
from kedalion.safety.machine import SupervisorMachine, TransitionRecord
from kedalion.safety.states import Event, Owner


def demote(
    machine: SupervisorMachine, reaction: Reaction, reasons: Sequence[str]
) -> list[TransitionRecord]:
    reason = ";".join(reasons)
    records: list[TransitionRecord] = []
    if reaction in (Reaction.HOLD, Reaction.FAULT):
        for event in (Event.FAULT, Event.CLASS_A_FAULT):
            if machine.can_fire(event):
                records.append(
                    machine.fire(event, Owner.SUPERVISOR, reason_code=reason, reaction_class="A")
                )
                break
    if reaction is Reaction.FAULT and machine.can_fire(Event.LATCH_FAULT):
        records.append(
            machine.fire(
                Event.LATCH_FAULT,
                Owner.SUPERVISOR,
                reason_code=reason,
                reaction_class="A",
            )
        )
    return records
```

**Step 4: Run the test to verify it passes**

Run: `uv run pytest tests/unit/test_safety_demote.py -v`

Expected: PASS, summary line `6 passed`.

**Step 5: Lint**

Run: `uv run ruff check src/kedalion/safety/demote.py tests/unit/test_safety_demote.py`

Expected: `All checks passed!`

Run: `uv run ruff format --check src/kedalion/safety/demote.py tests/unit/test_safety_demote.py`

Expected: `2 files already formatted`

**Step 6: Commit**

```bash
git add src/kedalion/safety/demote.py tests/unit/test_safety_demote.py
git commit -m "feat(safety): demote liveness reactions through the state machine"
```

### Task 5.8: MotorBus protocol and FakeBus

Raw register integers under LeRobot register names. FakeBus models the two bus behaviours the supervisor depends on: a read from an absent motor raises `ConnectionError`, and a sync write to an absent motor is lost without an error.

**Files:**
- Create: `src/kedalion/hardware/__init__.py`
- Create: `src/kedalion/hardware/bus.py`
- Test: `tests/unit/test_hardware_bus.py`

**Step 1: Write the failing test**

`tests/unit/test_hardware_bus.py`:

```python
import pytest

from kedalion.hardware.bus import FakeBus, MotorBus


def make_bus(**kwargs: bool) -> FakeBus:
    return FakeBus(
        {"Present_Position": {"a": 2048, "b": 1000}, "Torque_Enable": {"a": 1, "b": 1}},
        **kwargs,
    )


def test_fake_bus_satisfies_the_protocol() -> None:
    bus: MotorBus = make_bus()
    assert bus.sync_read("Present_Position", ["a"]) == {"a": 2048}


def test_reads_and_writes_are_recorded_in_order() -> None:
    bus = make_bus()
    bus.sync_read("Present_Position", ["a", "b"])
    bus.sync_write("Goal_Position", {"a": 2050})
    assert bus.calls == [
        ("read", "Present_Position", {"a": 2048, "b": 1000}),
        ("write", "Goal_Position", {"a": 2050}),
    ]
    assert bus.writes("Goal_Position") == [{"a": 2050}]


def test_absent_motor_read_raises_connection_error() -> None:
    bus = make_bus()
    bus.absent.add("b")
    with pytest.raises(ConnectionError, match="no status packet from b"):
        bus.sync_read("Present_Position", ["a", "b"])


def test_write_to_an_absent_motor_is_silently_lost() -> None:
    bus = make_bus()
    bus.absent.add("b")
    bus.sync_write("Torque_Enable", {"a": 0, "b": 0})
    assert bus.registers["Torque_Enable"] == {"a": 0, "b": 1}


def test_track_goal_moves_present_position() -> None:
    bus = make_bus(track_goal=True)
    bus.sync_write("Goal_Position", {"a": 2100})
    assert bus.sync_read("Present_Position", ["a"]) == {"a": 2100}


def test_without_track_goal_present_position_stays() -> None:
    bus = make_bus()
    bus.sync_write("Goal_Position", {"a": 2100})
    assert bus.sync_read("Present_Position", ["a"]) == {"a": 2048}
```

**Step 2: Run the test to verify it fails**

Run: `uv run pytest tests/unit/test_hardware_bus.py -v`

Expected: FAIL at collection: `E   ModuleNotFoundError: No module named 'kedalion.hardware'`, summary line `1 error`.

**Step 3: Write the package marker and the module**

G5 creates this package; G7 adds its adapters to it.

`src/kedalion/hardware/__init__.py`:

```python
"""Hardware adapters: MotorBus protocol, guarded bus, USB-serial port binding."""
```

`src/kedalion/hardware/bus.py`:

```python
"""MotorBus protocol and an in-memory FakeBus for hardware-free tests.

Values are raw register integers under LeRobot v0.6.1 register names
(src/lerobot/motors/feetech/tables.py:41-101). The G7 adapter maps this onto
FeetechMotorsBus.sync_read/sync_write with normalize=False. A failed read raises
ConnectionError, as FeetechMotorsBus does (src/lerobot/motors/motors_bus.py:1173-1197);
a sync write gets no status packet, so a write to an absent motor is silently lost, as
on the real bus (Table 5: "a lost packet goes unnoticed").
"""

from collections.abc import Mapping, Sequence
from typing import Protocol


class MotorBus(Protocol):
    def sync_read(self, register: str, motors: Sequence[str]) -> dict[str, int]: ...

    def sync_write(self, register: str, values: dict[str, int]) -> None: ...


class FakeBus:
    """Registers in a dict; with track_goal, Present_Position follows Goal_Position at once."""

    def __init__(
        self, registers: Mapping[str, Mapping[str, int]], *, track_goal: bool = False
    ) -> None:
        self.registers = {name: dict(values) for name, values in registers.items()}
        self.track_goal = track_goal
        self.absent: set[str] = set()
        self.calls: list[tuple[str, str, dict[str, int]]] = []

    def sync_read(self, register: str, motors: Sequence[str]) -> dict[str, int]:
        missing = sorted(set(motors) & self.absent)
        if missing:
            raise ConnectionError(f"no status packet from {', '.join(missing)} reading {register}")
        values = {motor: self.registers[register][motor] for motor in motors}
        self.calls.append(("read", register, dict(values)))
        return values

    def sync_write(self, register: str, values: dict[str, int]) -> None:
        self.calls.append(("write", register, dict(values)))
        delivered = {m: v for m, v in values.items() if m not in self.absent}
        self.registers.setdefault(register, {}).update(delivered)
        if self.track_goal and register == "Goal_Position":
            self.registers.setdefault("Present_Position", {}).update(delivered)

    def writes(self, register: str) -> list[dict[str, int]]:
        return [values for kind, name, values in self.calls if kind == "write" and name == register]
```

**Step 4: Run the test to verify it passes**

Run: `uv run pytest tests/unit/test_hardware_bus.py -v`

Expected: PASS, summary line `6 passed`.

**Step 5: Lint**

Run: `uv run ruff check src/kedalion/hardware tests/unit/test_hardware_bus.py`

Expected: `All checks passed!`

Run: `uv run ruff format --check src/kedalion/hardware tests/unit/test_hardware_bus.py`

Expected: `3 files already formatted`

**Step 6: Commit**

```bash
git add src/kedalion/hardware/__init__.py src/kedalion/hardware/bus.py tests/unit/test_hardware_bus.py
git commit -m "feat(hardware): MotorBus protocol and FakeBus"
```

### Task 5.9: Register manifest and read-back diff (Table 2)

The manifest is the READY guard `registers_match_manifest` and ARMED guard 7 (Table 8d). Values that Table 2 gives as a range or a measurement rule are `TBD-measure`, and `diff_readback` reports them as `unmeasured`, so the shipped manifest cannot pass until commissioning fills them. `Torque_Limit` (addr 48, SRAM) is listed per motor at its power-up value, the copy of `Max_Torque_Limit` that Table 2 states and that the read-back after a power cycle sees; the per-mode session caps that G7 writes after every `connect()` live in G7's `session_modes` section. The file's `config_version` string is bumped by every G7 freeze of measured values (Task 7.38). Calibration-owned registers (Min/Max_Position_Limit, Homing_Offset) come from the LeRobot calibration JSON through `with_calibration`. Note for G7: LeRobot rewrites gripper Max_Torque_Limit 500, Protection_Current 250 and Overload_Torque 25 at every connect (LeRobot v0.6.1 `so_follower.py:159-171`), so the post-connect read-back of the gripper differs from the lab values unless the lab re-writes them after connect.

**Files:**
- Create: `configs/safety/registers.yaml`
- Create: `src/kedalion/safety/registers.py`
- Test: `tests/unit/test_safety_registers.py`

**Step 1: Write the failing test for the register manifest model**

A small inline manifest: the digest is stable and value-sensitive, and a per-motor entry for an unknown motor is refused.

Create `tests/unit/test_safety_registers.py`:

```python
from pathlib import Path

import pytest

from kedalion.safety.registers import (
    RegisterManifest,
)

REPO = Path(__file__).resolve().parents[2]
REGISTERS = REPO / "configs" / "safety" / "registers.yaml"
MOTORS = [
    "shoulder_pan",
    "shoulder_lift",
    "elbow_flex",
    "wrist_flex",
    "wrist_roll",
    "gripper",
]
# Table 8d guard 7: registers 13, 16, 19, 28, 34, 35, 36, 38, 48 (9/11/31 come from calibration).
GUARD_7 = {
    "Max_Temperature_Limit",
    "Max_Torque_Limit",
    "Unloading_Condition",
    "Protection_Current",
    "Protective_Torque",
    "Protection_Time",
    "Overload_Torque",
    "Over_Current_Protection_Time",
    "Torque_Limit",
}
CALIBRATION = {
    m: {
        "id": i + 1,
        "drive_mode": 0,
        "homing_offset": -12 + i,
        "range_min": 700,
        "range_max": 3300,
    }
    for i, m in enumerate(MOTORS)
}

SMALL = """\
schema_version: 1
motors: [a, b]
write_policy: {torque_enable_allowed: [0, 1, 2], eeprom_registers: [Max_Torque_Limit]}
roles:
  follower:
    all_motors: {Max_Voltage_Limit: 140}
    per_motor:
      a: {Max_Torque_Limit: 800}
      b: {Max_Torque_Limit: 500, Overload_Torque: TBD-measure}
"""


@pytest.fixture
def small(tmp_path: Path) -> RegisterManifest:
    path = tmp_path / "registers.yaml"
    path.write_text(SMALL, encoding="utf-8")
    return RegisterManifest.from_yaml(path, "follower")


def test_digest_is_stable_and_value_sensitive(small: RegisterManifest) -> None:
    again = RegisterManifest(
        role="follower", expected={k: dict(v) for k, v in small.expected.items()}
    )
    assert again.digest() == small.digest()
    changed = RegisterManifest(
        role="follower", expected={**small.expected, "a": {"Max_Voltage_Limit": 141}}
    )
    assert changed.digest() != small.digest()


def test_unknown_per_motor_name_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "registers.yaml"
    path.write_text(SMALL.replace("      a: {", "      z: {"), encoding="utf-8")
    with pytest.raises(ValueError, match="unknown motors"):
        RegisterManifest.from_yaml(path, "follower")
```

**Step 2: Run it to verify it fails**

```bash
uv run pytest tests/unit/test_safety_registers.py -v
```

Expected: FAIL at collection with `E   ModuleNotFoundError: No module named 'kedalion.safety.registers'` and the summary line `1 error`.

**Step 3: Implement the register manifest model**

Create `src/kedalion/safety/registers.py`:

```python
"""Register manifest (appendix Table 2) and the read-back diff behind the READY guard.

Mismatch kinds: "changed" (value differs), "missing" (expected, not read back),
"unmeasured" (the manifest still says TBD-measure), "unexpected" (a motor the manifest
does not name). Any mismatch refuses READY (Table 2 rule; Table 8d guard 7).
"""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from kedalion.evidence.canonical import canonical_digest
from kedalion.safety.config import FrozenModel, load_yaml

Expected = int | Literal["TBD-measure"]


class _RoleSpec(FrozenModel):
    all_motors: dict[str, Expected]
    per_motor: dict[str, dict[str, Expected]]


@dataclass(frozen=True)
class RegisterManifest:
    role: str
    expected: Mapping[str, Mapping[str, Expected]]  # motor -> register -> value

    @classmethod
    def from_yaml(cls, path: Path, role: str) -> "RegisterManifest":
        data = load_yaml(path)
        spec = _RoleSpec.model_validate(data["roles"][role])
        motors = [str(m) for m in data["motors"]]
        unknown = sorted(set(spec.per_motor) - set(motors))
        if unknown:
            raise ValueError(f"per_motor names unknown motors: {unknown}")
        expected = {m: {**spec.all_motors, **spec.per_motor.get(m, {})} for m in motors}
        return cls(role=role, expected=expected)

    def with_calibration(self, calibration: Mapping[str, Mapping[str, int]]) -> "RegisterManifest":
        """Add Min/Max_Position_Limit and Homing_Offset (Table 2 addr 9/11/31) from a
        LeRobot calibration JSON: {motor: {id, drive_mode, homing_offset, range_min, range_max}}.
        """
        if set(calibration) != set(self.expected):
            raise ValueError("calibration motors differ from the manifest motors")
        expected = {
            motor: {
                **values,
                "Min_Position_Limit": int(calibration[motor]["range_min"]),
                "Max_Position_Limit": int(calibration[motor]["range_max"]),
                "Homing_Offset": int(calibration[motor]["homing_offset"]),
            }
            for motor, values in self.expected.items()
        }
        return RegisterManifest(role=self.role, expected=expected)

    def registers(self) -> list[str]:
        return sorted({register for values in self.expected.values() for register in values})

    def digest(self) -> str:
        plain = {m: dict(v) for m, v in self.expected.items()}
        return canonical_digest({"role": self.role, "expected": plain})
```

**Step 4: Run the tests to verify they pass**

```bash
uv run pytest tests/unit/test_safety_registers.py -v
```

Expected: PASS, summary line `2 passed`.

```bash
uv run ruff check src/kedalion/safety/registers.py tests/unit/test_safety_registers.py
uv run ruff format --check src/kedalion/safety/registers.py tests/unit/test_safety_registers.py
```

Expected: `All checks passed!` and `2 files already formatted`.

**Step 5: Commit**

```bash
git add src/kedalion/safety/registers.py tests/unit/test_safety_registers.py
git commit -m "feat(safety): register manifest model"
```

**Step 6: Write the failing test for the shipped Table 2 manifest and the write policy**

The shipped follower and leader manifests carry Table 2's values, the follower manifest covers Table 8d guard 7 once the calibration registers are added, and the write policy lists the `Torque_Enable` whitelist and the EEPROM names.

In `tests/unit/test_safety_registers.py`, replace these lines:

```python
from kedalion.safety.registers import (
    RegisterManifest,
)
```

with:

```python
from kedalion.safety.registers import (
    RegisterManifest,
    load_write_policy,
)
```

In `tests/unit/test_safety_registers.py`, replace these lines:

```python
def test_digest_is_stable_and_value_sensitive(small: RegisterManifest) -> None:
```

with:

```python
def test_shipped_follower_manifest_carries_table_2_values() -> None:
    m = RegisterManifest.from_yaml(REGISTERS, "follower")
    assert m.expected["shoulder_lift"]["Max_Torque_Limit"] == 800
    assert m.expected["elbow_flex"]["Max_Torque_Limit"] == 800
    assert m.expected["shoulder_pan"]["Max_Torque_Limit"] == 700
    assert m.expected["gripper"]["Max_Torque_Limit"] == 500
    assert m.expected["gripper"]["Protective_Torque"] == 0
    assert {m.expected[x]["Max_Voltage_Limit"] for x in MOTORS} == {140}
    assert {m.expected[x]["Min_Voltage_Limit"] for x in MOTORS} == {80}
    assert {m.expected[x]["Unloading_Condition"] for x in MOTORS} == {44}


def test_shipped_leader_manifest_carries_table_2_values() -> None:
    m = RegisterManifest.from_yaml(REGISTERS, "leader")
    assert {m.expected[x]["Max_Voltage_Limit"] for x in MOTORS} == {85}
    assert {m.expected[x]["Unloading_Condition"] for x in MOTORS} == {45}


def test_follower_manifest_covers_table_8d_guard_7() -> None:
    m = RegisterManifest.from_yaml(REGISTERS, "follower").with_calibration(CALIBRATION)
    assert GUARD_7 | {
        "Min_Position_Limit",
        "Max_Position_Limit",
        "Homing_Offset",
    } <= set(m.registers())


def test_with_calibration_adds_the_three_calibration_registers() -> None:
    m = RegisterManifest.from_yaml(REGISTERS, "follower").with_calibration(CALIBRATION)
    assert m.expected["gripper"]["Homing_Offset"] == -7
    assert m.expected["gripper"]["Min_Position_Limit"] == 700
    assert m.expected["gripper"]["Max_Position_Limit"] == 3300


def test_with_calibration_refuses_other_motors() -> None:
    m = RegisterManifest.from_yaml(REGISTERS, "follower")
    with pytest.raises(ValueError, match="calibration motors differ"):
        m.with_calibration({"shoulder_pan": CALIBRATION["shoulder_pan"]})


def test_digest_is_stable_and_value_sensitive(small: RegisterManifest) -> None:
```

Append to the end of `tests/unit/test_safety_registers.py`:

```python
def test_write_policy_loads_whitelist_and_eeprom_names() -> None:
    policy = load_write_policy(REGISTERS)
    assert policy.torque_enable_allowed == frozenset({0, 1, 2})
    assert "Max_Torque_Limit" in policy.eeprom_registers
    assert "Goal_Position" not in policy.eeprom_registers
    assert "Torque_Limit" not in policy.eeprom_registers
```

**Step 7: Run it to verify it fails**

```bash
uv run pytest tests/unit/test_safety_registers.py -v
```

Expected: FAIL at collection with `E   ImportError: cannot import name 'load_write_policy' from 'kedalion.safety.registers'` and the summary line `1 error`.

**Step 8: Implement the shipped Table 2 manifest and the write policy**

In `src/kedalion/safety/registers.py`, replace these lines:

```python
@dataclass(frozen=True)
```

with:

```python
@dataclass(frozen=True)
class WritePolicy:
    torque_enable_allowed: frozenset[int]
    eeprom_registers: frozenset[str]


def load_write_policy(path: Path) -> WritePolicy:
    policy = load_yaml(path)["write_policy"]
    return WritePolicy(
        torque_enable_allowed=frozenset(int(v) for v in policy["torque_enable_allowed"]),
        eeprom_registers=frozenset(str(r) for r in policy["eeprom_registers"]),
    )


@dataclass(frozen=True)
```

`configs/safety/registers.yaml`:

```yaml
# STS3215 register manifest (plan group G5), from appendix Table 2 "Recommended lab value".
# Names are LeRobot 0.6.1 register names; values are raw register units. Every EEPROM
# value is written once with torque off and Lock 0, read back after a power cycle, and
# verified read-only at every READY entry (Table 2 rule). A TBD-measure entry is reported
# as "unmeasured" by diff_readback, so READY stays refused until it is filled.
schema_version: 1
# Version string of the measured values; every freeze bumps it (plan Task 7.38).
config_version: "registers-v0.1.0"
# Motor names and IDs 1-6: LeRobot v0.6.1 src/lerobot/robots/so_follower/so_follower.py:50-62
motors: [shoulder_pan, shoulder_lift, elbow_flex, wrist_flex, wrist_roll, gripper]
write_policy:
  torque_enable_allowed: [0, 1, 2]  # Table 2 addr 40; 128 only inside the calibration tool
  eeprom_registers:  # Table 2 Area column = EPROM
    - ID
    - Baud_Rate
    - Return_Delay_Time
    - Min_Position_Limit
    - Max_Position_Limit
    - Max_Temperature_Limit
    - Max_Voltage_Limit
    - Min_Voltage_Limit
    - Max_Torque_Limit
    - Phase
    - Unloading_Condition
    - P_Coefficient
    - D_Coefficient
    - I_Coefficient
    - Protection_Current
    - Homing_Offset
    - Operating_Mode
    - Protective_Torque
    - Protection_Time
    - Overload_Torque
    - Over_Current_Protection_Time
roles:
  follower:
    all_motors:
      Return_Delay_Time: 0  # Table 2 addr 7: 0 (LeRobot writes 0 at every connect)
      Max_Temperature_Limit: 70  # Table 2 addr 13: keep 70 until the F14 bench test
      Max_Voltage_Limit: 140  # Table 2 addr 14: followers 140 (14.0 V)
      Min_Voltage_Limit: 80  # Table 2 addr 15: followers 80 (8.0 V)
      Unloading_Condition: 44  # Table 2 addr 19: followers 44, never add the voltage bit
      P_Coefficient: 16  # Table 2 addr 21: keep LeRobot's 16
      D_Coefficient: 32  # Table 2 addr 22: keep LeRobot's 32
      I_Coefficient: 0  # Table 2 addr 23: keep LeRobot's 0
      Operating_Mode: 0  # Table 2 addr 33: 0 (position)
      Over_Current_Protection_Time: 100  # Table 2 addr 38: 100 (1 s) all joints
    per_motor:
      shoulder_pan:
        Max_Torque_Limit: 700  # Table 2 addr 16: pan 700
        Torque_Limit: 700  # Table 2 addr 48: power-up copy of addr 16; sessions write their cap
        Protection_Current: TBD-measure  # Table 2 addr 28: arm joints 300-350
        Protective_Torque: TBD-measure  # Table 2 addr 34: arm joints 20-35
        Protection_Time: 100  # Table 2 addr 35: arm joints 100 (1 s)
        Overload_Torque: TBD-measure  # Table 2 addr 36: arm joints 60-70
      shoulder_lift:
        Max_Torque_Limit: 800  # Table 2 addr 16: shoulder_lift 800
        Torque_Limit: 800  # Table 2 addr 48: power-up copy of addr 16; sessions write their cap
        Protection_Current: TBD-measure  # Table 2 addr 28: arm joints 300-350
        Protective_Torque: TBD-measure  # Table 2 addr 34: arm joints 20-35
        Protection_Time: 100  # Table 2 addr 35: arm joints 100 (1 s)
        Overload_Torque: TBD-measure  # Table 2 addr 36: arm joints 60-70
      elbow_flex:
        Max_Torque_Limit: 800  # Table 2 addr 16: elbow_flex 800
        Torque_Limit: 800  # Table 2 addr 48: power-up copy of addr 16; sessions write their cap
        Protection_Current: TBD-measure  # Table 2 addr 28: arm joints 300-350
        Protective_Torque: TBD-measure  # Table 2 addr 34: arm joints 20-35
        Protection_Time: 100  # Table 2 addr 35: arm joints 100 (1 s)
        Overload_Torque: TBD-measure  # Table 2 addr 36: arm joints 60-70
      wrist_flex:
        Max_Torque_Limit: 700  # Table 2 addr 16: wrists 700
        Torque_Limit: 700  # Table 2 addr 48: power-up copy of addr 16; sessions write their cap
        Protection_Current: TBD-measure  # Table 2 addr 28: arm joints 300-350
        Protective_Torque: TBD-measure  # Table 2 addr 34: arm joints 20-35
        Protection_Time: 100  # Table 2 addr 35: arm joints 100 (1 s)
        Overload_Torque: TBD-measure  # Table 2 addr 36: arm joints 60-70
      wrist_roll:
        Max_Torque_Limit: 700  # Table 2 addr 16: wrists 700
        Torque_Limit: 700  # Table 2 addr 48: power-up copy of addr 16; sessions write their cap
        Protection_Current: TBD-measure  # Table 2 addr 28: arm joints 300-350
        Protective_Torque: TBD-measure  # Table 2 addr 34: arm joints 20-35
        Protection_Time: 100  # Table 2 addr 35: arm joints 100 (1 s)
        Overload_Torque: TBD-measure  # Table 2 addr 36: arm joints 60-70
      gripper:
        Max_Torque_Limit: 500  # Table 2 addr 16: gripper 500 (LeRobot writes 500 at every connect)
        Torque_Limit: 500  # Table 2 addr 48: power-up copy of addr 16; sessions write their cap
        Protection_Current: TBD-measure  # Table 2 addr 28: ceil(1.3 x p95 grasp), [140, 415]
        Protective_Torque: 0  # Table 2 addr 34: gripper 0 under D-07 pinch-release
        Protection_Time: TBD-measure  # Table 2 addr 35: gripper 30-100 per D-07
        Overload_Torque: TBD-measure  # Table 2 addr 36: ceil(1.3 x p95 measured grasp duty)
  leader:
    all_motors:
      Return_Delay_Time: 0  # Table 2 addr 7: 0 (LeRobot writes 0 at every connect)
      Max_Temperature_Limit: 70  # Table 2 addr 13: keep 70
      Max_Voltage_Limit: 85  # Table 2 addr 14: leaders 85
      Min_Voltage_Limit: 40  # Table 2 addr 15: leaders 40
      Unloading_Condition: 45  # Table 2 addr 19: leaders 45
      Operating_Mode: 0  # Table 2 addr 33: 0 (position)
    per_motor: {}
```

**Step 9: Run the tests to verify they pass**

```bash
uv run pytest tests/unit/test_safety_registers.py -v
```

Expected: PASS, summary line `8 passed`.

```bash
uv run ruff check src/kedalion/safety/registers.py tests/unit/test_safety_registers.py
uv run ruff format --check src/kedalion/safety/registers.py tests/unit/test_safety_registers.py
```

Expected: `All checks passed!` and `2 files already formatted`.

**Step 10: Commit**

```bash
git add configs/safety/registers.yaml src/kedalion/safety/registers.py tests/unit/test_safety_registers.py
git commit -m "feat(safety): Table 2 register manifest and write policy"
```

**Step 11: Write the failing test for the read-back diff**

Changed, missing, unexpected and unmeasured entries are reported; the shipped manifest never passes while any value is `TBD-measure`; `read_registers` does one sync read per register.

In `tests/unit/test_safety_registers.py`, replace these lines:

```python
from kedalion.safety.registers import (
    RegisterManifest,
    load_write_policy,
)
```

with:

```python
from kedalion.hardware.bus import FakeBus
from kedalion.safety.registers import (
    Mismatch,
    RegisterManifest,
    diff_readback,
    load_write_policy,
    read_registers,
)
```

In `tests/unit/test_safety_registers.py`, replace these lines:

```python
def test_with_calibration_adds_the_three_calibration_registers() -> None:
```

with:

```python
def test_matching_readback_reports_only_unmeasured_entries(
    small: RegisterManifest,
) -> None:
    readback = {
        "Max_Voltage_Limit": {"a": 140, "b": 140},
        "Max_Torque_Limit": {"a": 800, "b": 500},
    }
    assert diff_readback(small, readback) == [
        Mismatch("b", "Overload_Torque", "TBD-measure", None, "unmeasured")
    ]


def test_changed_missing_and_unexpected_are_reported(small: RegisterManifest) -> None:
    readback = {
        "Max_Voltage_Limit": {"a": 80, "c": 140},
        "Max_Torque_Limit": {"a": 800, "b": 500},
    }
    assert diff_readback(small, readback) == [
        Mismatch("a", "Max_Voltage_Limit", 140, 80, "changed"),
        Mismatch("b", "Max_Voltage_Limit", 140, None, "missing"),
        Mismatch("b", "Overload_Torque", "TBD-measure", None, "unmeasured"),
        Mismatch("c", "Max_Voltage_Limit", None, 140, "unexpected"),
    ]


def test_shipped_manifest_never_passes_until_measured() -> None:
    m = RegisterManifest.from_yaml(REGISTERS, "follower")
    perfect: dict[str, dict[str, int]] = {}
    for motor, values in m.expected.items():
        for register, value in values.items():
            if value != "TBD-measure":
                perfect.setdefault(register, {})[motor] = value
    assert {mismatch.kind for mismatch in diff_readback(m, perfect)} == {"unmeasured"}


def test_with_calibration_adds_the_three_calibration_registers() -> None:
```

In `tests/unit/test_safety_registers.py`, replace these lines:

```python
def test_digest_is_stable_and_value_sensitive(small: RegisterManifest) -> None:
```

with:

```python
def test_read_registers_does_one_sync_read_per_register(
    small: RegisterManifest,
) -> None:
    bus = FakeBus(
        {
            "Max_Voltage_Limit": {"a": 140, "b": 140},
            "Max_Torque_Limit": {"a": 800, "b": 500},
            "Overload_Torque": {"b": 25},
        }
    )
    readback = read_registers(bus, small)
    assert [name for _, name, _ in bus.calls] == [
        "Max_Torque_Limit",
        "Max_Voltage_Limit",
        "Overload_Torque",
    ]
    assert readback["Overload_Torque"] == {"b": 25}


def test_digest_is_stable_and_value_sensitive(small: RegisterManifest) -> None:
```

**Step 12: Run it to verify it fails**

```bash
uv run pytest tests/unit/test_safety_registers.py -v
```

Expected: FAIL at collection with `E   ImportError: cannot import name 'Mismatch' from 'kedalion.safety.registers'` and the summary line `1 error`.

**Step 13: Implement the read-back diff**

In `src/kedalion/safety/registers.py`, replace these lines:

```python
from typing import Literal

from kedalion.evidence.canonical import canonical_digest
from kedalion.safety.config import FrozenModel, load_yaml
```

with:

```python
from typing import TYPE_CHECKING, Literal

from kedalion.evidence.canonical import canonical_digest
from kedalion.safety.config import TBD, FrozenModel, load_yaml
```

In `src/kedalion/safety/registers.py`, replace these lines:

```python
Expected = int | Literal["TBD-measure"]
```

with:

```python
if TYPE_CHECKING:
    from kedalion.hardware.bus import MotorBus

Expected = int | Literal["TBD-measure"]
```

In `src/kedalion/safety/registers.py`, replace these lines:

```python
@dataclass(frozen=True)
class RegisterManifest:
```

with:

```python
@dataclass(frozen=True)
class Mismatch:
    motor: str
    register: str
    expected: int | str | None
    observed: int | None
    kind: Literal["changed", "missing", "unmeasured", "unexpected"]


@dataclass(frozen=True)
class RegisterManifest:
```

Append to the end of `src/kedalion/safety/registers.py`:

```python
def read_registers(bus: "MotorBus", manifest: RegisterManifest) -> dict[str, dict[str, int]]:
    """One sync_read per register over the motors that carry it."""
    readback: dict[str, dict[str, int]] = {}
    for register in manifest.registers():
        motors = sorted(m for m, values in manifest.expected.items() if register in values)
        readback[register] = bus.sync_read(register, motors)
    return readback


def diff_readback(
    manifest: RegisterManifest, readback: Mapping[str, Mapping[str, int]]
) -> list[Mismatch]:
    mismatches: list[Mismatch] = []
    for motor in sorted(manifest.expected):
        for register, want in sorted(manifest.expected[motor].items()):
            got = readback.get(register, {}).get(motor)
            if want == TBD:
                mismatches.append(Mismatch(motor, register, want, got, "unmeasured"))
            elif got is None:
                mismatches.append(Mismatch(motor, register, want, None, "missing"))
            elif got != want:
                mismatches.append(Mismatch(motor, register, want, got, "changed"))
    for register, values in sorted(readback.items()):
        for motor in sorted(set(values) - set(manifest.expected)):
            mismatches.append(Mismatch(motor, register, None, values[motor], "unexpected"))
    return mismatches
```

**Step 14: Run the tests to verify they pass**

```bash
uv run pytest tests/unit/test_safety_registers.py -v
```

Expected: PASS, summary line `12 passed`.

```bash
uv run ruff check src/kedalion/safety/registers.py tests/unit/test_safety_registers.py
uv run ruff format --check src/kedalion/safety/registers.py tests/unit/test_safety_registers.py
```

Expected: `All checks passed!` and `2 files already formatted`.

**Step 15: Commit**

```bash
git add src/kedalion/safety/registers.py tests/unit/test_safety_registers.py
git commit -m "feat(safety): register read-back diff"
```


### Task 5.10: Guarded bus: Torque_Enable whitelist and the EEPROM window

Enforces two Table 2 rules on supervisor-owned buses: `Torque_Enable` only takes {0, 1, 2} (128 silently re-centres the position and belongs to the calibration tool), and EEPROM registers are writable only inside `commissioning()`, which first reads back torque off and Lock 0. A fault handler therefore cannot write EEPROM.

**Files:**
- Create: `src/kedalion/hardware/guarded_bus.py`
- Test: `tests/unit/test_hardware_guarded_bus.py`

**Step 1: Write the failing test**

`tests/unit/test_hardware_guarded_bus.py`:

```python
from pathlib import Path

import pytest

from kedalion.hardware.bus import FakeBus
from kedalion.hardware.guarded_bus import GuardedBus, WriteRefused
from kedalion.safety.registers import load_write_policy

REPO = Path(__file__).resolve().parents[2]
POLICY = load_write_policy(REPO / "configs" / "safety" / "registers.yaml")


def make(torque: int = 0, lock: int = 0) -> tuple[FakeBus, GuardedBus]:
    inner = FakeBus(
        {
            "Torque_Enable": {"a": torque, "b": 0},
            "Lock": {"a": lock, "b": 0},
            "Max_Torque_Limit": {"a": 1000, "b": 1000},
        }
    )
    return inner, GuardedBus(inner, POLICY)


@pytest.mark.parametrize("value", [0, 1, 2])
def test_whitelisted_torque_values_pass(value: int) -> None:
    inner, bus = make()
    bus.sync_write("Torque_Enable", {"a": value})
    assert inner.writes("Torque_Enable") == [{"a": value}]


def test_torque_enable_128_never_reaches_the_bus() -> None:
    inner, bus = make()
    with pytest.raises(WriteRefused, match=r"\[128\] are outside the whitelist \[0, 1, 2\]"):
        bus.sync_write("Torque_Enable", {"a": 1, "b": 128})
    assert inner.writes("Torque_Enable") == []


def test_eeprom_write_outside_commissioning_is_refused() -> None:
    inner, bus = make()
    with pytest.raises(WriteRefused, match="only inside commissioning"):
        bus.sync_write("Max_Torque_Limit", {"a": 800})
    assert inner.writes("Max_Torque_Limit") == []


def test_commissioning_with_torque_off_and_lock_zero_allows_eeprom_writes() -> None:
    inner, bus = make()
    with bus.commissioning(["a", "b"]):
        bus.sync_write("Max_Torque_Limit", {"a": 800, "b": 700})
    assert inner.registers["Max_Torque_Limit"] == {"a": 800, "b": 700}
    with pytest.raises(WriteRefused):
        bus.sync_write("Max_Torque_Limit", {"a": 800})


@pytest.mark.parametrize(("torque", "lock"), [(1, 0), (0, 1)])
def test_commissioning_refuses_torque_on_or_lock_set(torque: int, lock: int) -> None:
    _, bus = make(torque=torque, lock=lock)
    with pytest.raises(WriteRefused, match="not on a"), bus.commissioning(["a", "b"]):
        pass


def test_an_exception_inside_commissioning_closes_the_window() -> None:
    _, bus = make()
    with pytest.raises(RuntimeError), bus.commissioning(["a"]):
        raise RuntimeError("bench aborted")
    with pytest.raises(WriteRefused):
        bus.sync_write("Max_Torque_Limit", {"a": 800})


def test_sram_goal_writes_pass_and_reads_pass_through() -> None:
    inner, bus = make()
    bus.sync_write("Goal_Position", {"a": 2048})
    assert inner.writes("Goal_Position") == [{"a": 2048}]
    assert bus.sync_read("Lock", ["a"]) == {"a": 0}
```

**Step 2: Run the test to verify it fails**

Run: `uv run pytest tests/unit/test_hardware_guarded_bus.py -v`

Expected: FAIL at collection: `E   ModuleNotFoundError: No module named 'kedalion.hardware.guarded_bus'`, summary line `1 error`.

**Step 3: Write the implementation**

`src/kedalion/hardware/guarded_bus.py`:

```python
"""A MotorBus wrapper that enforces the Table 2 write rules on supervisor-owned buses.

- Torque_Enable writes are limited to the whitelist (Table 2 addr 40: {0, 1, 2}; the
  value 128 re-centres the position and belongs only to the calibration tool).
- EEPROM registers are writable only inside commissioning(), which first reads back
  Torque_Enable == 0 and Lock == 0 on every target motor ("every EEPROM write happens
  once, with torque off and Lock = 0"; "never write EEPROM from a fault handler").
"""

from collections.abc import Iterator, Sequence
from contextlib import contextmanager

from kedalion.hardware.bus import MotorBus
from kedalion.safety.registers import WritePolicy


class WriteRefused(PermissionError):
    """The write breaks a Table 2 rule; nothing reached the bus."""


class GuardedBus:
    def __init__(self, inner: MotorBus, policy: WritePolicy) -> None:
        self._inner = inner
        self._policy = policy
        self._eeprom_open = False

    def sync_read(self, register: str, motors: Sequence[str]) -> dict[str, int]:
        return self._inner.sync_read(register, motors)

    def sync_write(self, register: str, values: dict[str, int]) -> None:
        if register == "Torque_Enable":
            bad = sorted(
                {v for v in values.values() if v not in self._policy.torque_enable_allowed}
            )
            if bad:
                allowed = sorted(self._policy.torque_enable_allowed)
                raise WriteRefused(
                    f"Torque_Enable values {bad} are outside the whitelist {allowed}"
                )
        if register in self._policy.eeprom_registers and not self._eeprom_open:
            raise WriteRefused(
                f"{register} is an EEPROM register; write it only inside commissioning()"
            )
        self._inner.sync_write(register, values)

    @contextmanager
    def commissioning(self, motors: Sequence[str]) -> Iterator[None]:
        torque = self._inner.sync_read("Torque_Enable", motors)
        lock = self._inner.sync_read("Lock", motors)
        not_ready = sorted(m for m in motors if torque[m] != 0 or lock[m] != 0)
        if not_ready:
            raise WriteRefused(
                f"EEPROM writes need Torque_Enable 0 and Lock 0; not on {', '.join(not_ready)}"
            )
        self._eeprom_open = True
        try:
            yield
        finally:
            self._eeprom_open = False
```

**Step 4: Run the test to verify it passes**

Run: `uv run pytest tests/unit/test_hardware_guarded_bus.py -v`

Expected: PASS, summary line `10 passed`.

**Step 5: Lint**

Run: `uv run ruff check src/kedalion/hardware/guarded_bus.py tests/unit/test_hardware_guarded_bus.py`

Expected: `All checks passed!`

Run: `uv run ruff format --check src/kedalion/hardware/guarded_bus.py tests/unit/test_hardware_guarded_bus.py`

Expected: `2 files already formatted`

**Step 6: Commit**

```bash
git add src/kedalion/hardware/guarded_bus.py tests/unit/test_hardware_guarded_bus.py
git commit -m "feat(hardware): guarded bus for the Torque_Enable whitelist and EEPROM window"
```

### Task 5.11: Raw steps to LeRobot units

The stop actions reason in LeRobot units (degrees, gripper 0-100) because Table 8b states its tolerances in degrees, while MotorBus carries raw steps. The codec mirrors LeRobot's normalization and refuses targets a servo cannot reach instead of clipping them. Only `drive_mode` 0 is accepted; the SO-101 calibration writes 0, and any other value stops the codec rather than guessing its sign convention.

**Files:**
- Create: `src/kedalion/safety/units.py`
- Test: `tests/unit/test_safety_units.py`

**Step 1: Write the failing test**

`tests/unit/test_safety_units.py`:

```python
import pytest

from kedalion.safety.units import JointCalibration, RawCodec

CODEC = RawCodec(
    {
        "elbow_flex": JointCalibration(0, 4095, degrees=True),
        "gripper": JointCalibration(1000, 3000, degrees=False),
    }
)


def test_degrees_follow_the_lerobot_formula() -> None:
    assert CODEC.decode({"elbow_flex": 3071}) == {
        "elbow_flex": pytest.approx((3071 - 2047.5) * 360 / 4095)
    }


def test_gripper_is_zero_to_hundred_over_the_calibrated_range() -> None:
    assert CODEC.decode({"gripper": 1000}) == {"gripper": 0.0}
    assert CODEC.decode({"gripper": 2000}) == {"gripper": 50.0}
    assert CODEC.decode({"gripper": 3000}) == {"gripper": 100.0}


def test_gripper_decode_clamps_like_lerobot() -> None:
    assert CODEC.decode({"gripper": 900}) == {"gripper": 0.0}
    assert CODEC.decode({"gripper": 3100}) == {"gripper": 100.0}


def test_every_raw_step_round_trips() -> None:
    for raw in range(4096):
        assert CODEC.encode(CODEC.decode({"elbow_flex": raw})) == {"elbow_flex": raw}
    for raw in range(1000, 3001):
        assert CODEC.encode(CODEC.decode({"gripper": raw})) == {"gripper": raw}


def test_targets_a_servo_cannot_reach_are_refused() -> None:
    with pytest.raises(ValueError, match="outside 0-4095"):
        CODEC.encode({"elbow_flex": 181.0})
    with pytest.raises(ValueError, match="outside 0-100"):
        CODEC.encode({"gripper": 100.5})


def test_from_lerobot_calibration_marks_only_the_gripper_as_range() -> None:
    data = {
        "wrist_roll": {
            "id": 5,
            "drive_mode": 0,
            "homing_offset": 0,
            "range_min": 0,
            "range_max": 4095,
        },
        "gripper": {
            "id": 6,
            "drive_mode": 0,
            "homing_offset": 0,
            "range_min": 1200,
            "range_max": 2800,
        },
    }
    codec = RawCodec.from_lerobot_calibration(data)
    assert codec.joints["wrist_roll"].degrees is True
    assert codec.joints["gripper"].degrees is False


def test_drive_mode_one_is_refused() -> None:
    data = {
        "gripper": {
            "id": 6,
            "drive_mode": 1,
            "homing_offset": 0,
            "range_min": 1,
            "range_max": 9,
        }
    }
    with pytest.raises(ValueError, match="drive_mode 1"):
        RawCodec.from_lerobot_calibration(data)


def test_empty_or_inverted_range_is_refused() -> None:
    with pytest.raises(ValueError, match="range_min < range_max"):
        JointCalibration(2000, 2000, degrees=True)
```

**Step 2: Run the test to verify it fails**

Run: `uv run pytest tests/unit/test_safety_units.py -v`

Expected: FAIL at collection: `E   ModuleNotFoundError: No module named 'kedalion.safety.units'`, summary line `1 error`.

**Step 3: Write the implementation**

`src/kedalion/safety/units.py`:

```python
"""Raw STS3215 steps <-> LeRobot units, mirroring LeRobot 0.6.1 normalization.

LeRobot v0.6.1 src/lerobot/motors/motors_bus.py:854-911: DEGREES = (raw - mid) * 360 / 4095 with
mid = (range_min + range_max) / 2, not clamped; the gripper uses RANGE_0_100 over the
calibrated range, clamped. Table 1.11: 12-bit encoder, "0.088 deg (360 deg / 4095)".
Encoding refuses anything a servo cannot be commanded to, instead of clipping it.
"""

from collections.abc import Mapping
from dataclasses import dataclass

RESOLUTION = 4095  # LeRobot's DEGREES divisor and the top raw step (Table 1.11)


@dataclass(frozen=True)
class JointCalibration:
    range_min: int
    range_max: int
    degrees: bool  # False: RANGE_0_100 (the gripper)

    def __post_init__(self) -> None:
        if not 0 <= self.range_min < self.range_max <= RESOLUTION:
            raise ValueError(f"need 0 <= range_min < range_max <= {RESOLUTION}")


class RawCodec:
    def __init__(self, joints: Mapping[str, JointCalibration]) -> None:
        self.joints = dict(joints)

    @classmethod
    def from_lerobot_calibration(
        cls, data: Mapping[str, Mapping[str, int]], gripper: str = "gripper"
    ) -> "RawCodec":
        joints = {}
        for motor, entry in data.items():
            if entry.get("drive_mode", 0) != 0:
                raise ValueError(f"{motor}: drive_mode {entry['drive_mode']} is not supported")
            joints[motor] = JointCalibration(
                int(entry["range_min"]),
                int(entry["range_max"]),
                degrees=motor != gripper,
            )
        return cls(joints)

    def decode(self, raw: Mapping[str, int]) -> dict[str, float]:
        out: dict[str, float] = {}
        for motor, value in raw.items():
            j = self.joints[motor]
            if j.degrees:
                out[motor] = (value - (j.range_min + j.range_max) / 2) * 360 / RESOLUTION
            else:
                bounded = min(max(value, j.range_min), j.range_max)
                out[motor] = (bounded - j.range_min) / (j.range_max - j.range_min) * 100
        return out

    def encode(self, units: Mapping[str, float]) -> dict[str, int]:
        out: dict[str, int] = {}
        for motor, value in units.items():
            j = self.joints[motor]
            if j.degrees:
                raw = round(value * RESOLUTION / 360 + (j.range_min + j.range_max) / 2)
            else:
                if not 0.0 <= value <= 100.0:
                    raise ValueError(f"{motor}: {value} is outside 0-100")
                raw = round(j.range_min + value / 100 * (j.range_max - j.range_min))
            if not 0 <= raw <= RESOLUTION:
                raise ValueError(f"{motor}: {value} maps to raw {raw}, outside 0-{RESOLUTION}")
            out[motor] = raw
        return out
```

**Step 4: Run the test to verify it passes**

Run: `uv run pytest tests/unit/test_safety_units.py -v`

Expected: PASS, summary line `8 passed`.

**Step 5: Lint**

Run: `uv run ruff check src/kedalion/safety/units.py tests/unit/test_safety_units.py`

Expected: `All checks passed!`

Run: `uv run ruff format --check src/kedalion/safety/units.py tests/unit/test_safety_units.py`

Expected: `2 files already formatted`

**Step 6: Commit**

```bash
git add src/kedalion/safety/units.py tests/unit/test_safety_units.py
git commit -m "feat(safety): raw step to LeRobot unit codec"
```

### Task 5.12: Stop actions HOLD and PARK_THEN_RELEASE

One call per supervisor tick, so the supervisor keeps its own 30 Hz loop, liveness checks and transition log in charge. `park_tick` walks the target from the latched HOLD target toward the rest pose at the PARK cap; it reports AT_REST after 0.5 s of stillness within tolerance, and only then may the caller fire AT_REST and call `release()`, which refuses outside PARKED, IDLE and E_STOP_ACTIVE. On TIMED_OUT the caller fires TIMEOUT_10s and HOLDs the last target, as Table 8b requires. With the shipped config (rest pose `TBD-measure`) `park_tick` raises before any bus I/O. The tests use test-only rest-pose and stillness values.

**Files:**
- Create: `src/kedalion/safety/stop_actions.py`
- Test: `tests/unit/test_safety_stop_actions.py`

**Step 1: Write the failing test**

`tests/unit/test_safety_stop_actions.py`:

```python
from pathlib import Path

import pytest

from kedalion.hardware.bus import FakeBus
from kedalion.safety.config import NotMeasuredError, load_yaml
from kedalion.safety.limiter import LimitsConfig
from kedalion.safety.machine import SupervisorMachine
from kedalion.safety.states import Event, Owner, State
from kedalion.safety.stop_actions import (
    ParkOutcome,
    ParkRun,
    TorqueOffRefused,
    hold,
    hold_expired,
    park_tick,
    release,
)
from kedalion.safety.units import JointCalibration, RawCodec

REPO = Path(__file__).resolve().parents[2]
LIMITS_PATH = REPO / "configs" / "safety" / "limits.yaml"
ARM = [
    "shoulder_pan",
    "shoulder_lift",
    "elbow_flex",
    "wrist_flex",
    "wrist_roll",
    "gripper",
]
CODEC = RawCodec(
    {m: JointCalibration(0, 4095, degrees=True) for m in ARM[:5]}
    | {"gripper": JointCalibration(1000, 3000, degrees=False)}
)
START = {
    "shoulder_pan": 20.0,
    "shoulder_lift": 30.0,
    "elbow_flex": -40.0,
    "wrist_flex": 10.0,
    "wrist_roll": 0.0,
    "gripper": 50.0,
}
# Test-only rest pose and stillness values; the shipped file keeps them TBD-measure.
REST = {
    "shoulder_pan": 0.0,
    "shoulder_lift": -15.0,
    "elbow_flex": 70.0,
    "wrist_flex": 0.0,
    "wrist_roll": 0.0,
    "gripper": 10.0,
}


def measured_limits() -> LimitsConfig:
    data = load_yaml(LIMITS_PATH)
    data["clamp_monitor"]["warning_clamped_ticks_in_window"] = 3
    data["park"]["rest_pose"] = {"follower_left": REST}
    data["park"]["rest_tolerance_gripper"] = 2.0
    data["park"]["still_max_step_arm_deg"] = 0.1
    data["park"]["still_max_step_gripper"] = 0.1
    return LimitsConfig.model_validate(data)


LIMITS = measured_limits()


def bus_at(pose: dict[str, float], *, track_goal: bool) -> FakeBus:
    return FakeBus(
        {
            "Present_Position": CODEC.encode(pose),
            "Torque_Enable": dict.fromkeys(ARM, 1),
        },
        track_goal=track_goal,
    )


def test_hold_resends_the_latched_target_and_never_reads() -> None:
    latched = CODEC.encode(START)
    bus = bus_at(START, track_goal=False)
    for sag in (0, 5, 10):
        bus.registers["Present_Position"]["shoulder_lift"] = latched["shoulder_lift"] - sag
        hold(bus, latched)
    assert bus.calls == [("write", "Goal_Position", latched)] * 3


def test_hold_expires_after_sixty_seconds_of_ticks() -> None:
    assert not hold_expired(60 * 30 - 1, LIMITS)
    assert hold_expired(60 * 30, LIMITS)


def test_park_walks_to_rest_at_the_park_cap_then_reports_at_rest() -> None:
    bus = bus_at(START, track_goal=True)
    run = ParkRun(arm="follower_left", target=dict(START))
    outcomes = []
    while (outcome := park_tick(bus, CODEC, run, LIMITS)) is ParkOutcome.MOVING:
        outcomes.append(outcome)
    assert outcome is ParkOutcome.AT_REST
    goals = [CODEC.decode(g) for g in bus.writes("Goal_Position")]
    for before, after in zip([START, *goals], goals, strict=False):
        for m in ARM:
            cap = 5.0 if m == "gripper" else 1.0
            assert abs(after[m] - before[m]) <= cap + 0.1, m
    final = CODEC.decode(bus.registers["Present_Position"])
    assert all(abs(final[m] - REST[m]) <= 0.1 for m in ARM)
    assert len(outcomes) == 110 + 15  # elbow 110 deg at 1 deg/tick, then 0.5 s still
    assert bus.writes("Torque_Enable") == []


def test_release_only_after_the_machine_reaches_parked() -> None:
    bus = bus_at(REST, track_goal=True)
    machine = SupervisorMachine(State.PARKING)
    with pytest.raises(TorqueOffRefused, match="PARKING"):
        release(bus, ARM, machine.state)
    machine.fire(
        Event.AT_REST,
        Owner.SUPERVISOR,
        {"within_rest_tolerance": True, "still_for_dwell": True},
    )
    release(bus, ARM, machine.state)
    assert bus.calls[-1] == ("write", "Torque_Enable", dict.fromkeys(ARM, 0))


def test_a_stuck_arm_times_out_without_torque_off_and_holds_the_last_target() -> None:
    bus = bus_at(START, track_goal=False)
    run = ParkRun(arm="follower_left", target=dict(START))
    outcomes = [park_tick(bus, CODEC, run, LIMITS) for _ in range(301)]
    assert outcomes[:300] == [ParkOutcome.MOVING] * 300
    assert outcomes[300] is ParkOutcome.TIMED_OUT
    assert bus.writes("Torque_Enable") == []
    machine = SupervisorMachine(State.PARKING)
    machine.fire(Event.TIMEOUT_10S, Owner.SUPERVISOR, {})
    hold(bus, CODEC.encode(run.target))
    assert machine.state is State.HOLD
    assert bus.calls[-1] == ("write", "Goal_Position", CODEC.encode(run.target))


def test_a_read_failure_during_park_writes_nothing() -> None:
    bus = bus_at(START, track_goal=True)
    bus.absent.add("elbow_flex")
    run = ParkRun(arm="follower_left", target=dict(START))
    with pytest.raises(ConnectionError):
        park_tick(bus, CODEC, run, LIMITS)
    assert bus.writes("Goal_Position") == []


def test_shipped_limits_refuse_to_park_before_any_bus_io() -> None:
    bus = bus_at(START, track_goal=True)
    run = ParkRun(arm="follower_left", target=dict(START))
    with pytest.raises(NotMeasuredError, match="rest_pose"):
        park_tick(bus, CODEC, run, LimitsConfig.from_yaml(LIMITS_PATH))
    assert bus.calls == []
```

**Step 2: Run the test to verify it fails**

Run: `uv run pytest tests/unit/test_safety_stop_actions.py -v`

Expected: FAIL at collection: `E   ModuleNotFoundError: No module named 'kedalion.safety.stop_actions'`, summary line `1 error`.

**Step 3: Write the implementation**

`src/kedalion/safety/stop_actions.py`:

```python
"""Stop actions over a MotorBus (appendix Table 8b), one supervisor tick per call.

HOLD re-sends the latched last applied target and never re-samples Present_Position,
which would ratchet the arm down under P-only control. PARK_THEN_RELEASE walks the target
to the rest pose at the PARK cap; torque goes off only after the machine is in a
torque-off state (Table 8c: PARKED, IDLE or E_STOP_ACTIVE). CUT is hardware-only.
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from kedalion.safety.limiter import LimitsConfig, clamp_step
from kedalion.safety.states import State
from kedalion.safety.units import RawCodec

if TYPE_CHECKING:
    from kedalion.hardware.bus import MotorBus

TORQUE_OFF_STATES = frozenset({State.PARKED, State.IDLE, State.E_STOP_ACTIVE})


class TorqueOffRefused(RuntimeError):
    """Torque off was asked for outside PARKED, IDLE or E_STOP_ACTIVE."""


class ParkOutcome(StrEnum):
    MOVING = "MOVING"
    AT_REST = "AT_REST"
    TIMED_OUT = "TIMED_OUT"


@dataclass
class ParkRun:
    """State of one PARK move. target starts as the latched HOLD target (LeRobot units)."""

    arm: str
    target: dict[str, float]
    ticks: int = 0
    still_ticks: int = 0
    previous: dict[str, float] | None = None


def hold(bus: "MotorBus", last_applied: dict[str, int]) -> None:
    """One HOLD tick: re-send the latched target. Touches no other register."""
    bus.sync_write("Goal_Position", dict(last_applied))


def hold_expired(ticks_in_hold: int, limits: LimitsConfig) -> bool:
    """True when HOLD has lasted hold.max_s (the supervisor then fires T_HOLD_60s)."""
    return ticks_in_hold >= limits.ticks(limits.hold.max_s)


def park_tick(bus: "MotorBus", codec: RawCodec, run: ParkRun, limits: LimitsConfig) -> ParkOutcome:
    """One PARKING tick. AT_REST: fire Event.AT_REST, then call release().
    TIMED_OUT: fire Event.TIMEOUT_10S and HOLD codec.encode(run.target).
    A bus read failure propagates as ConnectionError before anything is written."""
    park = limits.park
    motors = sorted(run.target)
    rest = park.rest_for(run.arm, motors)
    if run.ticks >= limits.ticks(park.timeout_s):
        return ParkOutcome.TIMED_OUT
    present = codec.decode(bus.sync_read("Present_Position", motors))
    at_rest = all(abs(present[m] - rest[m]) <= park.tolerance(m) for m in motors)
    still = run.previous is not None and all(
        abs(present[m] - run.previous[m]) <= park.still_step(m) for m in motors
    )
    run.still_ticks = run.still_ticks + 1 if at_rest and still else 0
    run.previous = present
    if run.still_ticks >= limits.ticks(park.still_s):
        return ParkOutcome.AT_REST
    run.target, _ = clamp_step(run.target, rest, limits.caps_for(State.PARKING, motors))
    bus.sync_write("Goal_Position", codec.encode(run.target))
    run.ticks += 1
    return ParkOutcome.MOVING


def release(bus: "MotorBus", motors: list[str], state: State) -> None:
    """Torque off, only in a Table 8c torque-off state."""
    if state not in TORQUE_OFF_STATES:
        raise TorqueOffRefused(f"torque off is not permitted in {state}")
    bus.sync_write("Torque_Enable", dict.fromkeys(motors, 0))
```

**Step 4: Run the test to verify it passes**

Run: `uv run pytest tests/unit/test_safety_stop_actions.py -v`

Expected: PASS, summary line `7 passed`. The PARK test moves the elbow 110 deg at 1 deg/tick and then waits 15 still ticks (125 MOVING ticks, `computed`).

**Step 5: Lint**

Run: `uv run ruff check src/kedalion/safety/stop_actions.py tests/unit/test_safety_stop_actions.py`

Expected: `All checks passed!`

Run: `uv run ruff format --check src/kedalion/safety/stop_actions.py tests/unit/test_safety_stop_actions.py`

Expected: `2 files already formatted`

**Step 6: Commit**

```bash
git add src/kedalion/safety/stop_actions.py tests/unit/test_safety_stop_actions.py
git commit -m "feat(safety): HOLD and PARK_THEN_RELEASE stop actions over MotorBus"
```

### Task 5.13: USB-serial port binding (Table 1.27)

`resolve_port` is pure: it takes the `comports()` list, so the tests use fake ports and need no pyserial. Adapters without a unique serial cannot be bound. Serials in `ports.yaml` must be quoted, because YAML would turn an all-digit serial such as 0001 into the integer 1; the loader refuses an unquoted one.

**Files:**
- Create: `configs/robots/ports.yaml`
- Create: `src/kedalion/hardware/ports.py`
- Test: `tests/unit/test_hardware_ports.py`

**Step 1: Write the failing test**

`tests/unit/test_hardware_ports.py`:

```python
from dataclasses import dataclass
from pathlib import Path

import pytest

from kedalion.hardware.ports import (
    PortBindingError,
    PortIdentity,
    load_port_identities,
    resolve_all,
    resolve_port,
)
from kedalion.safety.config import NotMeasuredError

REPO = Path(__file__).resolve().parents[2]
VID, PID = 0x1A86, 0x55D3  # Table 1.27 values, used here as test data


@dataclass(frozen=True)
class FakePort:
    device: str
    vid: int | None
    pid: int | None
    serial_number: str | None


PORTS = [
    FakePort("/dev/cu.usbmodem5A7A0001", VID, PID, "5A7A000111"),
    FakePort("/dev/cu.usbmodem5A7A0002", VID, PID, "5A7A000222"),
    FakePort("/dev/cu.Bluetooth-Incoming-Port", None, None, None),
]
LEFT = PortIdentity(VID, PID, "5A7A000111")
RIGHT = PortIdentity(VID, PID, "5A7A000222")


def test_unique_match_resolves_to_its_device() -> None:
    assert resolve_port(LEFT, PORTS) == "/dev/cu.usbmodem5A7A0001"


def test_no_match_is_refused() -> None:
    with pytest.raises(PortBindingError, match="found 0"):
        resolve_port(PortIdentity(VID, PID, "NOPE"), PORTS)


def test_two_devices_with_one_identity_are_refused() -> None:
    twins = [*PORTS, FakePort("/dev/cu.usbmodem9", VID, PID, "5A7A000111")]
    with pytest.raises(PortBindingError, match="found 2"):
        resolve_port(LEFT, twins)


def test_wrong_pid_does_not_match() -> None:
    assert not PortIdentity(VID, 0x7523, "5A7A000111").matches(PORTS[0])


def test_adapter_without_serial_cannot_be_bound() -> None:
    with pytest.raises(ValueError, match="unique serial"):
        PortIdentity(VID, PID, "")


def test_resolve_all_maps_each_bus() -> None:
    assert resolve_all({"follower_right": RIGHT, "follower_left": LEFT}, iter(PORTS)) == {
        "follower_left": "/dev/cu.usbmodem5A7A0001",
        "follower_right": "/dev/cu.usbmodem5A7A0002",
    }


def test_two_buses_with_one_identity_are_refused() -> None:
    with pytest.raises(PortBindingError, match="share one identity"):
        resolve_all({"follower_left": LEFT, "leader_left": LEFT}, PORTS)


def test_shipped_ports_config_needs_the_week_0_serials() -> None:
    with pytest.raises(NotMeasuredError, match="follower_left"):
        load_port_identities(REPO / "configs" / "robots" / "ports.yaml")


def test_filled_config_parses_hex_ids(tmp_path: Path) -> None:
    path = tmp_path / "ports.yaml"
    path.write_text(
        "schema_version: 1\nbuses:\n"
        "  follower_left: {vid: 0x1A86, pid: 0x55D3, serial: '5A7A000111'}\n",
        encoding="utf-8",
    )
    assert load_port_identities(path) == {"follower_left": LEFT}


def test_unquoted_numeric_serial_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "ports.yaml"
    path.write_text(
        "schema_version: 1\nbuses:\n  follower_left: {vid: 0x1A86, pid: 0x55D3, serial: 0001}\n",
        encoding="utf-8",
    )
    with pytest.raises(TypeError, match="quote the serial"):
        load_port_identities(path)
```

**Step 2: Run the test to verify it fails**

Run: `uv run pytest tests/unit/test_hardware_ports.py -v`

Expected: FAIL at collection: `E   ModuleNotFoundError: No module named 'kedalion.hardware.ports'`, summary line `1 error`.

**Step 3: Write the bus identity config**

`configs/robots/ports.yaml`:

```yaml
# USB-serial identity of each servo bus (plan group G5). Bind by (vid, pid, unique serial)
# and resolve the /dev/cu.* node at every start; refuse to start on 0 or > 1 matches
# (Table 1.27). The serials are recorded in the Week-0 serial-binding step; quote each
# one (serial: '5A7A000111') so YAML keeps it a string.
schema_version: 1
buses:
  follower_left:
    vid: 0x1A86  # Table 1.27: CH343 vid 0x1A86
    pid: 0x55D3  # Table 1.27: CH343 pid 0x55D3 default; unverified on the delivered boards
    serial: TBD-measure  # Table 1.27 CH343 unique serial; Week-0 serial binding
  follower_right:
    vid: 0x1A86  # Table 1.27: CH343 vid 0x1A86
    pid: 0x55D3  # Table 1.27: CH343 pid 0x55D3 default; unverified on the delivered boards
    serial: TBD-measure  # Table 1.27 CH343 unique serial; Week-0 serial binding
  leader_left:
    vid: 0x1A86  # Table 1.27: CH343 vid 0x1A86
    pid: 0x55D3  # Table 1.27: CH343 pid 0x55D3 default; unverified on the delivered boards
    serial: TBD-measure  # Table 1.27 CH343 unique serial; Week-0 serial binding
  leader_right:
    vid: 0x1A86  # Table 1.27: CH343 vid 0x1A86
    pid: 0x55D3  # Table 1.27: CH343 pid 0x55D3 default; unverified on the delivered boards
    serial: TBD-measure  # Table 1.27 CH343 unique serial; Week-0 serial binding
```

**Step 4: Write the implementation**

`src/kedalion/hardware/ports.py`:

```python
"""Bind each servo bus to its USB-serial adapter by (vid, pid, serial) (appendix Table 1.27).

Pure: callers pass the comports() list (pyserial ListPortInfo or any object with
device, vid, pid and serial_number). On macOS, device is the /dev/cu.* callout node
(pyserial 3.5 serial/tools/list_ports_osx.py:270). Adapters without a unique serial
cannot be bound and are refused.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from kedalion.safety.config import TBD, NotMeasuredError, load_yaml


class PortBindingError(RuntimeError):
    """Zero or several ports match one identity, or two buses share an identity."""


@dataclass(frozen=True)
class PortIdentity:
    vid: int
    pid: int
    serial: str

    def __post_init__(self) -> None:
        if not self.serial:
            raise ValueError("serial must be non-empty: bind only adapters with a unique serial")

    def matches(self, port: Any) -> bool:
        return (port.vid, port.pid, port.serial_number) == (
            self.vid,
            self.pid,
            self.serial,
        )

    def describe(self) -> str:
        return f"vid=0x{self.vid:04x} pid=0x{self.pid:04x} serial={self.serial}"


def resolve_port(expected: PortIdentity, comports: Iterable[Any]) -> str:
    devices = sorted({port.device for port in comports if expected.matches(port)})
    if len(devices) != 1:
        raise PortBindingError(
            f"expected exactly one port for {expected.describe()}, found {len(devices)}: {devices}"
        )
    return devices[0]


def resolve_all(expected: Mapping[str, PortIdentity], comports: Iterable[Any]) -> dict[str, str]:
    if len(set(expected.values())) != len(expected):
        raise PortBindingError("two buses share one identity")
    ports = list(comports)
    return {name: resolve_port(identity, ports) for name, identity in sorted(expected.items())}


def load_port_identities(path: Path) -> dict[str, PortIdentity]:
    identities = {}
    for name, spec in load_yaml(path)["buses"].items():
        if TBD in (spec["vid"], spec["pid"], spec["serial"]):
            raise NotMeasuredError(
                f"{name}: vid, pid or serial is TBD-measure (Week-0 serial binding)"
            )
        if not isinstance(spec["serial"], str):
            raise TypeError(f"{name}: quote the serial so YAML keeps it a string (0001 != 1)")
        identities[name] = PortIdentity(int(spec["vid"]), int(spec["pid"]), spec["serial"])
    return identities
```

**Step 5: Run the test to verify it passes**

Run: `uv run pytest tests/unit/test_hardware_ports.py -v`

Expected: PASS, summary line `10 passed`.

**Step 6: Lint**

Run: `uv run ruff check src/kedalion/hardware/ports.py tests/unit/test_hardware_ports.py`

Expected: `All checks passed!`

Run: `uv run ruff format --check src/kedalion/hardware/ports.py tests/unit/test_hardware_ports.py`

Expected: `2 files already formatted`

**Step 7: Commit**

```bash
git add configs/robots/ports.yaml src/kedalion/hardware/ports.py tests/unit/test_hardware_ports.py
git commit -m "feat(hardware): USB-serial port binding by vid, pid and serial"
```

### Task 5.14: `kedalion ports list|check`

`list` prints every serial port with vid, pid, serial and location, for the Week-0 serial-binding step (G7) to copy into `configs/robots/ports.yaml`; `check` resolves every configured bus to exactly one device and exits 2 otherwise. Both read USB descriptors only. pyserial ships with the `robot` extra, so on the core install the command exits 2 with an install hint instead of a traceback.

**Files:**
- Create: `src/kedalion/hardware/ports_cli.py`
- Modify: `src/kedalion/cli.py`
- Test: `tests/unit/test_hardware_ports_cli.py`

**Step 1: Write the failing test**

`tests/unit/test_hardware_ports_cli.py`:

```python
import json
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest

from kedalion import cli
from kedalion.hardware import ports_cli

REPO = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class FakePort:
    device: str
    vid: int | None
    pid: int | None
    serial_number: str | None
    location: str | None = None


PORTS = [
    FakePort("/dev/cu.usbmodem5A7A0002", 0x1A86, 0x55D3, "5A7A000222", "1-1.2"),
    FakePort("/dev/cu.debug-console", None, None, None),
]


@pytest.fixture
def fake_ports(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ports_cli, "system_comports", lambda: list(PORTS))


def write_config(tmp_path: Path, serial: str) -> Path:
    path = tmp_path / "ports.yaml"
    path.write_text(
        "schema_version: 1\nbuses:\n"
        f"  follower_left: {{vid: 0x1A86, pid: 0x55D3, serial: '{serial}'}}\n",
        encoding="utf-8",
    )
    return path


@pytest.mark.usefixtures("fake_ports")
def test_list_prints_every_port_sorted_with_hex_ids(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert ports_cli.main(["ports", "list"]) == 0
    rows = json.loads(capsys.readouterr().out)
    assert [r["device"] for r in rows] == [
        "/dev/cu.debug-console",
        "/dev/cu.usbmodem5A7A0002",
    ]
    assert rows[1] == {
        "device": "/dev/cu.usbmodem5A7A0002",
        "location": "1-1.2",
        "pid": "0x55d3",
        "serial": "5A7A000222",
        "vid": "0x1a86",
    }


@pytest.mark.usefixtures("fake_ports")
def test_check_prints_the_binding(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    config = write_config(tmp_path, "5A7A000222")
    assert ports_cli.main(["ports", "check", "--config", str(config)]) == 0
    assert json.loads(capsys.readouterr().out) == {"follower_left": "/dev/cu.usbmodem5A7A0002"}


@pytest.mark.usefixtures("fake_ports")
def test_check_refuses_a_missing_adapter(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = write_config(tmp_path, "OTHER")
    assert ports_cli.main(["ports", "check", "--config", str(config)]) == 2
    assert "found 0" in capsys.readouterr().err


@pytest.mark.usefixtures("fake_ports")
def test_check_with_the_shipped_config_asks_for_week_0_serials(
    capsys: pytest.CaptureFixture[str],
) -> None:
    shipped = REPO / "configs" / "robots" / "ports.yaml"
    assert ports_cli.main(["ports", "check", "--config", str(shipped)]) == 2
    assert "TBD-measure" in capsys.readouterr().err


def test_missing_pyserial_is_a_clear_error(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setitem(sys.modules, "serial", None)
    assert ports_cli.main(["ports", "list"]) == 2
    assert "uv sync --extra robot" in capsys.readouterr().err


@pytest.mark.usefixtures("fake_ports")
def test_kedalion_cli_dispatches_ports(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["ports", "list"]) == 0
    assert "/dev/cu.debug-console" in capsys.readouterr().out
```

**Step 2: Run the test to verify it fails**

Run: `uv run pytest tests/unit/test_hardware_ports_cli.py -v`

Expected: FAIL at collection: `E   ImportError: cannot import name 'ports_cli' from 'kedalion.hardware'`, summary line `1 error`.

**Step 3: Write the command module**

`src/kedalion/hardware/ports_cli.py`:

```python
"""`kedalion ports list|check`: show USB-serial ports and bind the configured buses.

Reads USB descriptors through pyserial's comports(); it opens no port and sends nothing
to any servo. pyserial comes with the `robot` extra and is imported only when the
command runs, so the core install (CI) imports this module without it.
"""

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from kedalion.hardware.ports import load_port_identities, resolve_all

DEFAULT_CONFIG = Path("configs/robots/ports.yaml")


def system_comports() -> list[Any]:
    try:
        from serial.tools import list_ports
    except ModuleNotFoundError as exc:
        raise RuntimeError("pyserial is not installed; run `uv sync --extra robot`") from exc
    return list(list_ports.comports())


def _hex(value: int | None) -> str | None:
    return None if value is None else f"0x{value:04x}"


def _row(port: Any) -> dict[str, Any]:
    return {
        "device": port.device,
        "vid": _hex(port.vid),
        "pid": _hex(port.pid),
        "serial": port.serial_number,
        "location": getattr(port, "location", None),
    }


def run(args: argparse.Namespace) -> int:
    try:
        ports = system_comports()
        if args.ports_command == "list":
            rows = [_row(p) for p in sorted(ports, key=lambda p: p.device)]
            print(json.dumps(rows, indent=2, sort_keys=True))
            return 0
        mapping = resolve_all(load_port_identities(args.config), ports)
    except (
        RuntimeError,
        TypeError,
        ValueError,
    ) as exc:  # PortBindingError, NotMeasuredError
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(mapping, indent=2, sort_keys=True))
    return 0


def add_parser(subparsers: Any) -> None:
    parser = subparsers.add_parser(
        "ports", help="list USB-serial ports or bind the configured buses"
    )
    sub = parser.add_subparsers(dest="ports_command", required=True)
    sub.add_parser("list", help="print every serial port with vid, pid, serial and location")
    check = sub.add_parser("check", help="resolve each configured bus to exactly one device")
    check.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.set_defaults(func=run)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="kedalion")
    add_parser(parser.add_subparsers(dest="command", required=True))
    args = parser.parse_args(argv)
    return int(args.func(args))
```

**Step 4: Run the test to see the dispatch test fail**

Run: `uv run pytest tests/unit/test_hardware_ports_cli.py -v`

Expected: `FAILED tests/unit/test_hardware_ports_cli.py::test_kedalion_cli_dispatches_ports` with `kedalion: error: argument <command>: invalid choice: 'ports' (choose from verify, prereg, gate, qa)` and `SystemExit: 2`; summary line `1 failed, 5 passed`.

**Step 5: Register the subcommand**

In `src/kedalion/cli.py`, replace:

```python
    "kedalion.gates.qa_cli:register",
)
```

with:

```python
    "kedalion.gates.qa_cli:register",
    "kedalion.hardware.ports_cli:add_parser",
)
```

`ports_cli.add_parser` is a G1 registrar: it adds the one `ports` subcommand and sets `func`. `ports_cli` imports pyserial only inside `system_comports()`, so importing it from `build_parser()` keeps `kedalion --help` working on the core install.

**Step 6: Run the test to verify it passes**

Run: `uv run pytest tests/unit/test_hardware_ports_cli.py -v`

Expected: PASS, summary line `6 passed`.

**Step 7: Check the installed entry point**

Run: `uv run kedalion ports list`

Expected: on the core install (no `robot` extra) stderr ``error: pyserial is not installed; run `uv sync --extra robot` `` and exit code 2. After `uv sync --extra robot` it prints a JSON list of this machine's serial ports and exits 0; do not paste that output into committed files, because device names can carry personal names. With the `robot` extra, `uv run kedalion ports check` exits 2 with `error: follower_left: vid, pid or serial is TBD-measure (Week-0 serial binding)` until the Week-0 step fills the serials.

**Step 8: Lint**

Run: `uv run ruff check src/kedalion/hardware/ports_cli.py src/kedalion/cli.py tests/unit/test_hardware_ports_cli.py`

Expected: `All checks passed!`

Run: `uv run ruff format --check src/kedalion/hardware/ports_cli.py src/kedalion/cli.py tests/unit/test_hardware_ports_cli.py`

Expected: `3 files already formatted`

**Step 9: Commit**

```bash
git add src/kedalion/hardware/ports_cli.py src/kedalion/cli.py tests/unit/test_hardware_ports_cli.py
git commit -m "feat(cli): kedalion ports list and check"
```

### Task 5.15: Every G5 config number cites its source

Brief rule 3 as a test over the four G5 config files: a value line with a number must carry a same-line comment naming an appendix table or LeRobot v0.6.1, or be `TBD-measure`. It also checks that the two configs that state the loop rate agree. This is a guard over files from Tasks 5.4, 5.6, 5.9 and 5.13, so it passes as soon as it is written; Step 3 proves that it bites.

**Files:**
- Test: `tests/unit/test_safety_configs_cited.py`

**Step 1: Write the test**

`tests/unit/test_safety_configs_cited.py`:

```python
"""Brief rule 3 for the G5 configs: every number cites an appendix row or is TBD-measure."""

import re
from pathlib import Path

import pytest

from kedalion.safety.config import load_yaml

REPO = Path(__file__).resolve().parents[2]
CONFIGS = [
    REPO / "configs" / "safety" / "limits.yaml",
    REPO / "configs" / "safety" / "liveness.yaml",
    REPO / "configs" / "safety" / "registers.yaml",
    REPO / "configs" / "robots" / "ports.yaml",
]
VALUE_LINE = re.compile(r"^\s*(?:- )?[\w-]+:\s*([^#\s].*?)\s*(?:#.*)?$")
NUMBER = re.compile(r"(?<![\w.])-?\d")
CITATION = re.compile(r"#.*(Table \d|LeRobot v0\.6\.1)")


def uncited_lines(text: str) -> list[str]:
    uncited = []
    for number, line in enumerate(text.splitlines(), start=1):
        match = VALUE_LINE.match(line)
        if match is None or line.lstrip().startswith("schema_version:"):
            continue
        value = match.group(1)
        if "TBD-measure" not in value and NUMBER.search(value) and not CITATION.search(line):
            uncited.append(f"{number}: {line.strip()}")
    return uncited


@pytest.mark.parametrize("path", CONFIGS, ids=lambda p: p.name)
def test_every_numeric_value_cites_a_source_or_is_tbd(path: Path) -> None:
    assert uncited_lines(path.read_text(encoding="utf-8")) == []


def test_the_checker_flags_planted_uncited_numbers() -> None:
    planted = (
        "schema_version: 1\nhold:\n  max_s: 60.0\n  ok_s: 1.0  # Table 8b\n"
        "  x: TBD-measure\n  v: [1, 2]\n"
    )
    assert uncited_lines(planted) == ["3: max_s: 60.0", "6: v: [1, 2]"]


def test_limits_and_liveness_agree_on_the_loop_rate() -> None:
    limits = load_yaml(REPO / "configs" / "safety" / "limits.yaml")
    liveness = load_yaml(REPO / "configs" / "safety" / "liveness.yaml")
    assert limits["loop_hz"] == liveness["loop_hz"]
```

**Step 2: Run the test**

Run: `uv run pytest tests/unit/test_safety_configs_cited.py -v`

Expected: PASS, summary line `6 passed`.

**Step 3: Prove the guard bites, then restore**

Delete the comment from line 25 of `configs/safety/limits.yaml` so it reads `  max_s: 60.0`, then run `uv run pytest tests/unit/test_safety_configs_cited.py -v`.

Expected: `FAILED tests/unit/test_safety_configs_cited.py::test_every_numeric_value_cites_a_source_or_is_tbd[limits.yaml]` with `AssertionError: assert ['25: max_s: 60.0'] == []`; summary line `1 failed, 5 passed`. Restore the file with `git checkout -- configs/safety/limits.yaml` and re-run: `6 passed`.

**Step 4: Run the whole group**

Run: `uv run pytest tests/unit/test_safety_*.py tests/unit/test_hardware_*.py -v`

Expected: PASS, summary line `150 passed` (the 17 G5 test files).

**Step 5: Lint**

Run: `uv run ruff check tests/unit/test_safety_configs_cited.py`

Expected: `All checks passed!`

Run: `uv run ruff format --check tests/unit/test_safety_configs_cited.py`

Expected: `1 file already formatted`

**Step 6: Commit**

```bash
git add tests/unit/test_safety_configs_cited.py
git commit -m "test(safety): every G5 config number cites its source"
```

### Open items for the owner and for G7 (each with the check that settles it)

1. **Table 8b vs Table 5 on read failures.** Table 8b lists "single read failure" under class A (HOLD); Table 5 says "any motor absent for 2 consecutive ticks -> HOLD". This group follows Table 5 (`motor_absent_hold_ticks: 2`). Table 8e also requires "zero goal writes after the first failed read"; the monitor cannot stop a write, so G7's loop must skip the goal write in any tick whose read failed. Check: owner decision; G7 test with FakeBus `absent`.
2. **Table 2 Torque_Limit (addr 48) is internally inconsistent.** It lists AUTONOMOUS 600 and also "shoulder/elbow never below ~650 with <= 150 g payload". Settled by G7 Task 7.40: each mode's cap is raised to the measured hold requirement (ceil(1.3 x the largest worst-pose `Present_Load`), never below the computed 499 with 150 g), following Table 8b HOLD ("never below the gravity requirement"). The manifest lists Torque_Limit per motor at its power-up value (the copy of `Max_Torque_Limit`); the read-back after a power cycle confirms that copy, which facts-lerobot.md lists as unverified.
3. **Unloading_Condition (addr 19) is in the LeRobot 0.6.1 STS3215 control table** as `(19, 1)` (doc-stated: lerobot v0.6.1 `src/lerobot/motors/feetech/tables.py:57`, mapped for `sts3215` at line 180), so `FeetechMotorsBus.sync_read("Unloading_Condition", ...)` reads it by name; no raw read of address 19 is needed.
4. **Homing_Offset read-back sign.** The manifest compares the read-back with the calibration JSON value, as LeRobot's `is_calibrated` does (LeRobot v0.6.1 `feetech.py:227-266`). Doc-stated: `sync_read` decodes the sign before the `normalize` branch (LeRobot v0.6.1 `motors_bus.py:1165-1171`, `feetech.py:317-325`; `Homing_Offset` sign bit 11, `tables.py:209`), so `normalize=False` returns the same signed value `read_calibration` compares with the JSON; a bench read of a motor with a negative offset remains a cheap confirmation.
5. **PARKING has no fault edge in the diagram.** Table 8b says PARK_THEN_RELEASE should "fall back to HOLD on I/O failure", but the 3.10 diagram has only AT_REST and TIMEOUT_10s out of PARKING; `demote` follows the diagram, and `park_tick` raises `ConnectionError` to the caller. Check: owner decision whether to add `PARKING --> HOLD: CLASS_A_FAULT / supervisor` to the diagram (then this table and its fixture change together).
6. **RECOVERY manual hand-guiding sub-mode** (Table 8c allows torque off there) is not modelled; `release()` refuses in RECOVERY. Check: owner decision when the RECOVERY jog tool is specified.
7. **ARMED guard 8 applies only to EVAL_ROLLOUT.** The guard is named `spec_frozen_if_eval_rollout`; the caller passes True for a non-EVAL_ROLLOUT session and records why in its guard evidence. Check: G3/G7 wiring review.
8. **CH343 pid 0x55D3** on the delivered adapters is `unverified` (Table 1.27). Check: `uv run kedalion ports list` with each adapter plugged in during the Week-0 serial-binding step.
9. **G1 interfaces assumed:** `build_parser()` with a `subparsers` variable and `args.func` dispatch; G1's local-path boundary test must accept `/dev/cu.*` device names, which appear in G5 tests, docstrings and `ports.yaml` comments. **G2 interface assumed:** `canonical_json_bytes` with Hermes semantics (the pinned digest of Task 5.2 depends on it). Check: run the full suite after G1, G2 and G5 land.
10. **TBD-measure values introduced here** (filled from Block-1 evidence files before any powered run): clamp warning threshold (no runtime consumer yet); gripper rest tolerance, arm and gripper stillness steps and both follower rest poses (12 values), all frozen by G7 Task 7.41; gripper Protection_Current and Overload_Torque, frozen by G7 Task 7.42; arm Protection_Current, Protective_Torque and Overload_Torque and the gripper Protection_Time, which are Table 2 ranges for the owner to choose, not measurements (G7 open item 26); the four bus serials.
