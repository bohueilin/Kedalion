"""Gate 1 motion metrics: wrist_roll unwrap, velocity spikes, idle trim, end hold."""

import pytest

from kedalion.gates.qa_metrics import (
    WRAP_PERIOD_DEG,
    end_hold_s,
    idle_trim_start,
    joint_matches,
    pooled_p999,
    step_magnitudes,
    unwrap_deg,
    velocity_spikes,
)

T30 = [i / 30 for i in range(60)]


def test_wrap_period_is_one_revolution_in_lerobot_degrees():
    assert WRAP_PERIOD_DEG == pytest.approx(360.0879, abs=1e-4)


def test_unwrap_removes_the_wrist_roll_seam():
    steps = step_magnitudes(unwrap_deg([178.0, 180.0, -178.0, -176.0]))
    assert steps == pytest.approx([2.0, 2.0879, 2.0], abs=1e-4)


def test_unwrap_keeps_ordinary_motion():
    assert unwrap_deg([10.0, 20.0, -150.0]) == [10.0, 20.0, -150.0]
    assert unwrap_deg([]) == []


def test_velocity_spike_uses_the_table6_prior_per_tick():
    limit_deg_s = 1.25 * 270.3  # Table 6 prior at 12 V: 11.3 deg/tick at 30 Hz
    assert velocity_spikes([0.0, 11.0, 22.5], T30[:3], limit_deg_s) == [2]
    assert velocity_spikes([0.0, 20.0], [0.0, 0.1], limit_deg_s) == []  # late tick, real dt


def test_long_leading_idle_is_trimmed_to_the_last_still_tick():
    q = {"elbow_flex": [0.0] * 20 + [float(k) for k in range(1, 41)]}
    assert idle_trim_start(q, T30, 0.5, 0.5) == 19  # idle span 19/30 s > 0.5 s


def test_short_leading_idle_is_kept():
    q = {"elbow_flex": [0.0] * 10 + [float(k) for k in range(1, 51)]}
    assert idle_trim_start(q, T30, 0.5, 0.5) == 0  # idle span 9/30 s


def test_end_hold_is_the_trailing_still_segment():
    q = {"elbow_flex": [float(k) for k in range(30)] + [29.0] * 30}
    assert end_hold_s(q, T30, 0.5) == pytest.approx(1.0)


def test_pooled_p999_and_joint_matching():
    assert pooled_p999([[1.0, 2.0], [3.0]]) == 3.0
    assert joint_matches("left_wrist_roll", ["wrist_roll"])
    assert joint_matches("wrist_roll", ["wrist_roll"])
    assert not joint_matches("left_gripper", ["wrist_roll"])
    assert not joint_matches("xwrist_roll", ["wrist_roll"])
