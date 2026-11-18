"""Synthetic replay observations and an independent direct-stepping reference."""

from copy import deepcopy
from math import degrees, radians

import mujoco
import numpy as np
import pytest
from mujoco import rollout

from kedalion.sim.model import MOTORS, BodyJointMap, GripperMap, UnitMap, load_arm
from kedalion.sim.replay_residual_spec import BODY_KEYS


@pytest.fixture(scope="module")
def model(so101_xml):
    return load_arm(so101_xml)


@pytest.fixture
def units():
    default = BodyJointMap(scale=1, offset_rad=0)
    jaw = GripperMap(model_rad_at_0=-0.1, model_rad_at_100=1.5)
    body = dict.fromkeys(MOTORS[:-1], default)
    return {
        "left": UnitMap(status="identified", gripper=jaw, **body),
        "right": UnitMap(
            status="identified",
            gripper=GripperMap(model_rad_at_0=1, model_rad_at_100=0.1),
            **(body | {"wrist_roll": BodyJointMap(scale=-1, offset_rad=0.2)}),
        ),
    }


def pose(**updates):
    frame = {
        f"{arm}_{joint}.pos": (35.0 if joint == "gripper" else 0.0)
        for arm in ("left", "right")
        for joint in MOTORS
    }
    return frame | {f"{key}.pos": value for key, value in updates.items()}


def trace():
    # Epoch is intentionally above double's consecutive integer range. Times below are ns.
    origin = 2**55 + 13
    schedule = [
        (0, 0),
        (10_000_000, 10_000_001),  # read at grid 3, send just after it
        (13_333_333, 14_000_000),  # read just before grid 4
        (26_666_667, 30_000_000),  # send exactly at grid 9
        (40_000_000, 40_000_001),
    ]
    return [
        {
            "t_bus_read_end": origin + read,
            "t_send_end": origin + send,
            "q_follower": pose(left_elbow_flex=2, right_wrist_roll=7),
            "a_clamped": pose(
                left_wrist_flex=i + 5, right_wrist_roll=-15 - i, right_gripper=63 + i
            ),
        }
        for i, (read, send) in enumerate(schedule)
    ]


def joint_radians(frame, arm, joint, unit):
    value = frame[f"{arm}_{joint}.pos"]
    if joint == "gripper":
        lo, hi = unit.gripper.model_rad_at_0, unit.gripper.model_rad_at_100
        return lo + value * (hi - lo) / 100
    mapping = getattr(unit, joint)
    return radians(value) * mapping.scale + mapping.offset_rad


def direct_step_reference(model, units, rows):
    # This oracle evaluates the actual rational time at every step start, independent of
    # the replay implementation's send/observation indices and batched rollout.
    origin = rows[0]["t_bus_read_end"]
    output = [{} for _ in rows]
    for arm in units:
        unit = units[arm]
        data = mujoco.MjData(model)

        for joint in MOTORS:
            data.joint(joint).qpos[0] = joint_radians(rows[0]["q_follower"], arm, joint, unit)
        n = 0
        for i, obs in enumerate(rows):
            while (n + 1) * 10**9 <= (obs["t_bus_read_end"] - origin) * 300:
                control = rows[0]["q_follower"]
                for sent in rows:
                    if (sent["t_send_end"] - origin) * 300 <= n * 10**9:
                        control = sent["a_clamped"]
                for joint in MOTORS:
                    data.actuator(joint).ctrl[0] = joint_radians(control, arm, joint, unit)
                mujoco.mj_step(model, data)
                n += 1
            for joint in MOTORS[:-1]:
                mapping = getattr(unit, joint)
                output[i][f"{arm}_{joint}.pos"] = degrees(
                    (data.joint(joint).qpos[0] - mapping.offset_rad) / mapping.scale
                )
    return output


def test_matches_per_arm_direct_stepping_at_causal_grid_boundaries(model, units, monkeypatch):
    from kedalion.sim import replay_plant

    rows = trace()
    monkeypatch.setattr(replay_plant, "_BLOCK_STEPS", 2)  # exercise state continuation
    actual = replay_plant.predict_segment(model, units, rows)
    expected = direct_step_reference(model, units, rows)
    assert len(actual) == len(expected)
    for obs, oracle in zip(actual, expected, strict=True):
        assert set(obs) == set(BODY_KEYS)
        assert obs == pytest.approx(oracle, abs=1e-10)
    assert actual[-1]["right_wrist_roll.pos"] != actual[0]["right_wrist_roll.pos"]


def test_future_observations_and_last_command_never_affect_open_loop_prediction(model, units):
    from kedalion.sim.replay_plant import predict_segment

    rows = trace()
    original = predict_segment(model, units, rows)
    for row in rows[1:]:
        row["q_follower"] = pose(left_elbow_flex=-45, right_gripper=70)
    rows[-1]["a_clamped"] = pose(right_wrist_roll=80)
    assert predict_segment(model, units, rows) == original
    rows[0]["q_follower"] = pose(left_shoulder_lift=12)
    assert predict_segment(model, units, rows)[-1] != original[-1]


def test_holds_initial_pose_command_until_first_send_completes(model, units):
    from kedalion.sim.replay_plant import predict_segment

    rows = trace()
    rows[0]["t_send_end"] = rows[1]["t_bus_read_end"]
    actual = predict_segment(model, units, rows)
    expected = direct_step_reference(model, units, rows)
    assert actual[1] == pytest.approx(expected[1], abs=1e-10)
    assert actual[2] == pytest.approx(expected[2], abs=1e-10)
    assert predict_segment(model, units, rows[:1]) == [actual[0]]


@pytest.mark.parametrize(
    "change,reason",
    [
        ("earlier_read", "order"),
        ("overlap", "order"),
        ("early_send", "order"),
        ("float_stamp", "nanosecond"),
        ("budget", "budget"),
        ("huge", "budget"),
        ("unidentified", "identified"),
        ("nan", "finite"),
        ("bad_map", "scale"),
        ("flat_jaw", "gripper"),
    ],
)
def test_invalid_inputs_refuse_before_rollout(model, units, change, reason, monkeypatch):
    from kedalion.sim.replay_plant import predict_segment

    rows = trace()
    kwargs = {}
    if change == "earlier_read":
        rows[1]["t_bus_read_end"] = rows[0]["t_bus_read_end"]
    if change == "overlap":
        rows[0]["t_send_end"] = rows[1]["t_bus_read_end"] + 1
    if change == "early_send":
        rows[0]["t_send_end"] -= 1
    if change == "float_stamp":
        rows[0]["t_send_end"] = float(rows[0]["t_send_end"])
    if change == "budget":
        kwargs["max_substeps"] = 11  # exact fixture needs 12
    if change == "huge":
        rows[-1]["t_bus_read_end"] = rows[-1]["t_send_end"] = 2**90
    if change == "unidentified":
        units["left"] = units["left"].model_copy(update={"status": "identity-assumption"})
    if change == "nan":
        rows[1]["a_clamped"]["right_wrist_roll.pos"] = float("nan")
    if change == "bad_map":
        units["left"] = units["left"].model_copy(
            update={"shoulder_pan": BodyJointMap(scale=0, offset_rad=0)}
        )
    if change == "flat_jaw":
        units["left"] = units["left"].model_copy(
            update={"gripper": GripperMap(model_rad_at_0=0.3, model_rad_at_100=0.3)}
        )
    monkeypatch.setattr(
        rollout, "rollout", lambda *a, **k: pytest.fail("invalid trace reached engine")
    )
    with pytest.raises(ValueError, match=reason):
        predict_segment(model, units, rows, **kwargs)


@pytest.mark.parametrize("damage", ["frozen_time", "nan_in_velocity"])
def test_native_rollout_divergence_refuses(model, units, monkeypatch, damage):
    from kedalion.sim.replay_plant import predict_segment

    native = rollout.rollout

    def corrupt(*args, **kwargs):
        states, sensors = native(*args, **kwargs)
        if damage == "frozen_time":
            states[:, -1, 0] = states[:, -2, 0]
        else:
            states[:, -1, -1] = np.nan
        return states, sensors

    monkeypatch.setattr(rollout, "rollout", corrupt)
    with pytest.raises(ValueError, match="diverged"):
        predict_segment(model, units, deepcopy(trace()))
