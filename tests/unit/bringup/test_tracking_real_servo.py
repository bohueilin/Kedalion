"""D-F: lagging, quantized followers and an object-blocked jaw; no device I/O."""

import pytest

from kedalion.lerobot_adapters.sidecar_robot import SidecarRobot
from kedalion.safety.states import State
from kedalion.safety.units import RESOLUTION
from tests.unit.bringup.conftest import FakeBimanual
from tests.unit.bringup.test_guarded_supervision import KEYS, LIMITS, session

STEP = 360 / RESOLUTION


class LagFollower(FakeBimanual):
    def __init__(self):
        super().__init__()
        self.goal = dict(self.positions)
        self.stalled = False

    def get_observation(self):
        if not self.stalled:
            key = KEYS[0]
            self.positions[key] += (self.goal[key] - self.positions[key]) / 2
            self.positions[key] = round(self.positions[key] / STEP) * STEP
        # The jaw is blocked by an object at 10; the target can close past it.
        return super().get_observation()

    def send_action(self, action):
        self.goal = dict(action)
        return super().send_action(action)


def test_unfrozen_tracking_logs_arm_error_without_holding(tmp_path):
    inner = SidecarRobot(LagFollower(), 30, 30, ())
    inner.open_sidecar(tmp_path / "ticks.jsonl", "episode", 0)
    robot, machine, _ = session(tmp_path, inner)
    robot.send_action({KEYS[0]: 4.0, KEYS[1]: 0.0})
    robot.get_observation()
    robot.send_action({KEYS[0]: 5.0, KEYS[1]: 0.0})
    assert machine.state is State.TELEOP_RECORD
    assert "TRACKING_ERROR" in inner.last_tick["flags"]
    assert set(inner.last_tick["tracking_error"]) == {KEYS[0]}
    assert inner.last_tick["tracking_error"][KEYS[0]] > 0
    inner.close_sidecar()


def test_lag_and_blocked_jaw_run_but_stalled_arm_holds(tmp_path):
    limits = LIMITS.model_copy(update={"tracking_error": {"left_shoulder_pan": 1.5}})
    inner = LagFollower()
    robot, machine, _ = session(tmp_path, inner, limits=limits)
    for tick in range(1, 31):
        robot.get_observation()
        robot.send_action({KEYS[0]: tick * 0.5, KEYS[1]: 0.0})
        assert machine.state is State.TELEOP_RECORD
    inner.stalled = True
    for tick in range(31, 40):
        robot.get_observation()
        robot.send_action({KEYS[0]: tick * 0.5, KEYS[1]: 0.0})
        if machine.state is State.HOLD:
            break
    assert machine.state is State.HOLD
    assert robot.hold_reason == "TRACKING_ERROR"


@pytest.mark.parametrize("fraction", [0.1, 0.49, 0.51, 0.9])
def test_encoder_quantization_of_float_goals_does_not_hold(tmp_path, fraction):
    limits = LIMITS.model_copy(update={"tracking_error": {"left_shoulder_pan": STEP}})
    robot, machine, _ = session(tmp_path, LagFollower(), limits=limits)
    for _ in range(20):
        robot.get_observation()
        robot.send_action({KEYS[0]: fraction * STEP, KEYS[1]: 0.0})
    assert machine.state is State.TELEOP_RECORD


def test_fk_reduction_is_distinguishable_from_nominal_slew(tmp_path):
    from kedalion.safety.limiter import clamp_step

    def fk(last, action, caps):
        target, clamped = clamp_step(last, action, caps)
        target = {k: last[k] + (v - last[k]) / 2 for k, v in target.items()}
        return target, clamped | set(target)

    inner = SidecarRobot(LagFollower(), 30, 30, ())
    robot, _, _ = session(tmp_path, inner, clamp=fk)
    robot.send_action({KEYS[0]: 4.0, KEYS[1]: 10.0})
    assert "COMMISSIONING_FK" in inner.last_tick["flags"]
    assert robot.commissioning_reduced is True
