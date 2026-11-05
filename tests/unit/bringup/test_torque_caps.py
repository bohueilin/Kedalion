import json
import shutil
from pathlib import Path

import pytest

from kedalion.bringup.evidence import record_measurement, seal_measurement
from kedalion.bringup.freeze import FREEZE_LOG, RULES, FreezeRefused
from kedalion.bringup.measure import ceil_times, grip_capture, lift_capture
from kedalion.bringup.session_registers import SessionModes
from kedalion.bringup.torque_caps import (
    FORCE,
    HOLD,
    REGISTERS,
    VELOCITY,
    freeze_torque,
    freeze_velocity,
    gripper_cap,
    session_torque,
)
from kedalion.hardware.bus import FakeBus
from kedalion.safety.config import load_yaml
from kedalion.safety.registers import WritePolicy
from kedalion.safety.units import RawCodec

MOTORS = ["shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper"]
POLICY = WritePolicy(torque_enable_allowed=frozenset({0, 1, 2}), eeprom_registers=frozenset())
CALIBRATION = {
    m: {"id": i + 1, "drive_mode": 0, "homing_offset": 0, "range_min": 1000, "range_max": 3000}
    for i, m in enumerate(MOTORS)
}


def test_lift_and_grip_captures_on_fakebus():
    present = dict.fromkeys(MOTORS, 2000)
    bus = FakeBus(
        {
            "Present_Position": present,
            "Present_Load": dict.fromkeys(MOTORS, -120),
            "Present_Current": dict.fromkeys(MOTORS, 90),
            "Status": dict.fromkeys(MOTORS, 0),
        },
        track_goal=True,
    )
    assert ceil_times(1.3, 500) == 650  # decimal arithmetic: not 651
    codec = RawCodec.from_lerobot_calibration(CALIBRATION)
    capture = lift_capture(
        bus, POLICY, codec, MOTORS, {"shoulder_lift": 2.5}, 1.0, 3, 0.0, sleep=lambda s: None
    )
    assert bus.writes("Torque_Enable") == [dict.fromkeys(MOTORS, 1), dict.fromkeys(MOTORS, 0)]
    goals = [g["shoulder_lift"] for g in bus.writes("Goal_Position")]
    lifted = 2000 + round(2.5 * 4095 / 360)  # Table 1.11: 4095 steps per turn
    assert goals[0] == 2000 and max(goals) == lifted and goals[-1] == 2000
    assert capture["load"] == [dict.fromkeys(MOTORS, -120)] * 3
    assert capture["position"] == [capture["lifted"]] * 3
    assert capture["calibration"]["gripper"]["range_max"] == 3000
    from kedalion.safety.limiter import clamp_step

    seen = []

    def checked_clamp(last, proposed, caps):
        assert set(last) == set(MOTORS) == set(proposed)
        seen.append(dict(last))
        return clamp_step(last, proposed, caps)

    before = len(bus.writes("Goal_Position"))
    samples = grip_capture(
        bus,
        POLICY,
        2900,
        400,
        4,
        0.0,
        sleep=lambda s: None,
        codec=codec,
        cap=5.0,
        clamp=checked_clamp,
    )
    grip_goals = bus.writes("Goal_Position")[before:]
    assert seen
    assert all(set(g) == {"gripper"} for g in grip_goals)
    assert (
        max(
            abs(b["gripper"] - a["gripper"])
            for a, b in zip(grip_goals, grip_goals[1:], strict=False)
        )
        <= 100
    )

    assert bus.writes("Torque_Limit") == [{"gripper": 400}]
    assert bus.writes("Torque_Enable")[-2:] == [{"gripper": 1}, {"gripper": 0}]
    assert bus.writes("Goal_Position")[-4:] == [{"gripper": 2900}] * 4
    assert samples[0] == {
        "Present_Current": {"gripper": 90},
        "Present_Load": {"gripper": -120},
        "Status": {"gripper": 0},
    }


REPO = Path(__file__).resolve().parents[3]
RULE = load_yaml(REPO / RULES)["torque_limit"]
MAX_TORQUE = dict(zip(MOTORS, (700, 800, 800, 700, 700, 500), strict=True))  # registers.yaml
# Synthetic test data: peak |Present_Load| per motor at the worst pose, and scale readings.
PEAK = dict(zip(MOTORS, (40, 520, 300, 90, 10, 80), strict=True))


def readings(forces):
    """setting -> three forces (one per S7 distance), the same on both grippers."""
    return [
        {"arm": arm, "setting": s, "distance_mm": d, "force_n": f}
        for arm in ("follower_left", "follower_right")
        for s, values in forces.items()
        for d, f in zip(RULE["scale_distances_mm"], values, strict=True)
    ]


def test_session_torque_follows_table_2_and_the_measured_hold():
    out = session_torque(PEAK, MAX_TORQUE, 400, RULE)
    assert out["TELEOP"] == {
        "elbow_flex": 800,
        "gripper": 400,
        "shoulder_lift": 800,
        "shoulder_pan": 700,
        "wrist_flex": 700,
        "wrist_roll": 700,
    }
    # shoulder_lift needs ceil(1.3 x 520) = 676 > 600 and 500; elbow_flex sits on the floor 499
    assert out["AUTONOMOUS"] | {"gripper": 0} == {
        "elbow_flex": 600,
        "gripper": 0,
        "shoulder_lift": 676,
        "shoulder_pan": 600,
        "wrist_flex": 600,
        "wrist_roll": 600,
    }
    assert (out["PARK"]["shoulder_lift"], out["PARK"]["elbow_flex"]) == (676, 500)
    assert (out["RECOVERY"]["shoulder_lift"], out["RECOVERY"]["elbow_flex"]) == (780, 500)
    with pytest.raises(FreezeRefused, match="Max_Torque_Limit 800"):
        session_torque(PEAK | {"shoulder_lift": 700}, MAX_TORQUE, 400, RULE)


def test_gripper_cap_is_the_largest_complete_setting_within_20_n():
    forces = {300: (9.0, 12.0, 15.0), 400: (13.0, 17.0, 19.5), 500: (16.0, 21.0, 25.0)}
    assert gripper_cap(readings(forces), RULE) == (400, 19.5)
    assert gripper_cap(readings(forces)[1:], RULE) == (400, 19.5)  # 300 lost one reading
    partial = [r for r in readings(forces) if not (r["setting"] == 400 and r["distance_mm"] == 80)]
    assert gripper_cap(partial, RULE) == (300, 15.0)
    assert gripper_cap(readings({300: (21.0, 22.0, 23.0)}), RULE) == (None, 23.0)


def test_gripper_cap_requires_both_followers():
    left_only = [r for r in readings({400: (13.0, 17.0, 19.5)}) if r["arm"] == "follower_left"]
    assert gripper_cap(left_only, RULE)[0] is None


def test_gripper_cap_never_selects_an_unconfigured_setting():
    assert gripper_cap(readings({999: (13.0, 17.0, 19.5)}), RULE)[0] is None


@pytest.fixture
def root(tmp_path):
    for rel in ("tools/verify_bundle.py", REGISTERS, RULES):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, tmp_path / rel)
    return tmp_path


def sealed(root, criterion, payloads, value, threshold="TBD-measure", comparator="record"):
    evidence = root / "archive" / criterion
    seal_measurement(evidence, payloads)
    record_measurement(
        root,
        evidence,
        criterion=criterion,
        threshold=threshold,
        comparator=comparator,
        unit="test",
        label="TBD-measure synthetic" if threshold == "TBD-measure" else "doc-stated test",
        measured_value=value,
        run_id="test-1",
        supervising_human="R. Roe" if criterion.startswith("8e-row") else None,
    )
    return evidence


def test_freeze_velocity_and_torque_into_session_modes(root):
    velocity = sealed(root, VELOCITY, {"velocity_unit.json": {"ratio": 1.0}}, 1.0)
    freeze_velocity(root, velocity, "Owner Name")
    loads = {
        arm: {"load": [{m: -PEAK[m] for m in MOTORS}]}
        for arm in ("follower_left", "follower_right")
    }
    hold = sealed(root, HOLD, {"hold_load.json": loads}, 520.0)
    forces = {300: (9.0, 12.0, 15.0), 400: (13.0, 17.0, 19.5), 500: (16.0, 21.0, 25.0)}
    tip = {"tip_force.json": {"readings": readings(forces)}}
    failed = sealed(root, FORCE, tip, 25.0, threshold=20.0, comparator="<=")
    with pytest.raises(FreezeRefused, match="outcome FAIL"):
        freeze_torque(root, hold, failed, "R. Roe")
    shutil.rmtree(failed)
    force = sealed(root, FORCE, tip, 19.5, threshold=20.0, comparator="<=")
    entry = freeze_torque(root, hold, force, "R. Roe")
    assert entry["version"] == ["registers-v0.2.0", "registers-v0.3.0"]
    modes = SessionModes.from_yaml(root / REGISTERS)
    values = modes.values("AUTONOMOUS", MOTORS)
    assert values["Goal_Velocity"]["elbow_flex"] == 1024  # Table 2 addr 46
    assert values["Torque_Limit"] == session_torque(PEAK, MAX_TORQUE, 400, RULE)["AUTONOMOUS"]
    assert len((root / FREEZE_LOG).read_text().splitlines()) == 2
    assert json.loads((root / FREEZE_LOG).read_text().splitlines()[1])["records"] == {
        FORCE: entry["records"][FORCE],
        HOLD: entry["records"][HOLD],
    }


@pytest.mark.parametrize("missing", ["arm", "samples", "motor"])
def test_freeze_torque_refuses_incomplete_hold_evidence(root, missing):
    loads = {
        arm: {"load": [{m: PEAK[m] for m in MOTORS}]} for arm in ("follower_left", "follower_right")
    }
    if missing == "arm":
        del loads["follower_right"]
    elif missing == "samples":
        loads["follower_right"]["load"] = []
    else:
        del loads["follower_right"]["load"][0]["shoulder_lift"]
    hold = sealed(root, HOLD, {"hold_load.json": loads}, 520.0)
    force = sealed(
        root,
        FORCE,
        {"tip_force.json": {"readings": readings({400: (13.0, 17.0, 19.5)})}},
        19.5,
        threshold=20.0,
        comparator="<=",
    )
    before = (root / REGISTERS).read_bytes()
    with pytest.raises(FreezeRefused, match="hold loads.*both followers.*every motor"):
        freeze_torque(root, hold, force, "R. Roe")
    assert (root / REGISTERS).read_bytes() == before
    assert not (root / FREEZE_LOG).exists()


def test_lift_capture_times_only_the_held_segment():
    now = [0]
    bus = FakeBus(
        {
            "Present_Position": dict.fromkeys(MOTORS, 2000),
            "Present_Load": dict.fromkeys(MOTORS, 100),
        },
        track_goal=True,
    )

    def sleep(seconds):
        now[0] += round(seconds * 1_000_000_000)

    capture = lift_capture(
        bus,
        POLICY,
        RawCodec.from_lerobot_calibration(CALIBRATION),
        MOTORS,
        {"shoulder_lift": 2.5},
        1.0,
        3,
        0.1,
        sleep=sleep,
        clock=lambda: now[0],
    )
    assert capture["hold_elapsed_s"] == 0.3
    assert now[0] > 300_000_000  # ramp time is not credited to the held interval
