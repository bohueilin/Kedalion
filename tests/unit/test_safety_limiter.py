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
