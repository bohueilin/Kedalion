"""Simulated proximal receiver targets use the previous sent target even when the plant lags."""

from pathlib import Path

import numpy as np
import pytest

from kedalion.safety.limiter import LimitsConfig
from kedalion.sim.receiver_slew import ReceiverSlew

ROOT = Path(__file__).resolve().parents[2]


def make(label, increment):
    cfg = LimitsConfig.from_yaml(ROOT / "configs/safety/limits.yaml")
    ranges = np.deg2rad(np.array([[-180.0, 180.0]] * 3))
    return ReceiverSlew(
        lambda obs: np.broadcast_to(np.deg2rad(increment), (len(obs["paired"]), 3)),
        cfg,
        label,
        ranges,
    )


def obs(q):
    return {"paired": np.deg2rad(np.array([[0, 0, 0, q, q, q, 0, 0, 0, 0, 0, 0]], dtype=float))}


def test_lagging_state_keeps_last_sent_target_and_latches_prior_goal_on_saturation():
    studied = make("teleop", 90.0)
    received = []
    for _ in range(12):
        received.append(float(np.rad2deg(studied(obs(0.0)))[0, 0]))
    assert received[:9] == pytest.approx(np.arange(1, 10) * 5.0)
    assert received[9:] == pytest.approx([45.0, 45.0, 45.0])
    assert [i for i, row in enumerate(studied.records) if row["new_hold"][0]] == [9]
    assert studied.records[9]["candidate_deg"][0, 0] == pytest.approx(50.0)
    assert not studied.records[-1]["active_before"][0]


def test_three_degree_prior_is_cap_only_and_never_claims_a_warning_or_autonomy():
    studied = make("autonomous_cap_only", 20.0)
    for _ in range(12):
        studied(obs(0.0))
    assert studied.records[0]["sent_deg"][0, 0] == pytest.approx(3.0)
    assert not any(row["new_hold"][0] for row in studied.records)
    assert studied.records[-1]["active_before"][0]
    assert "warning" not in studied.records[-1]


def test_model_box_updates_the_actual_sent_target_after_clamping():
    cfg = LimitsConfig.from_yaml(ROOT / "configs/safety/limits.yaml")
    studied = ReceiverSlew(
        lambda obs: np.full((1, 3), 2.0), cfg, "teleop", np.deg2rad([[-4.0, 4.0]] * 3)
    )
    studied(obs(0.0))
    studied(obs(0.0))
    assert studied.records[1]["last_sent_deg"][0, 0] == pytest.approx(4.0)


def test_invalid_regime_and_changed_batch_refuse():
    with pytest.raises(ValueError, match="regime"):
        make("AUTONOMOUS_SUPERVISED", 2.0)
    s = make("teleop", 2.0)
    s(obs(0.0))
    with pytest.raises(ValueError, match="batch"):
        s({"paired": np.repeat(obs(0.0)["paired"], 2, axis=0)})


def test_missing_receiver_coordinates_raise_a_data_error_before_policy_is_called():
    studied = make("teleop", 2.0)
    with pytest.raises(ValueError, match="receiver coordinates"):
        studied({"paired": np.zeros(6)})
