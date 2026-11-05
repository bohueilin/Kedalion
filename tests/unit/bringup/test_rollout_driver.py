"""Rollout cleanup with the actual supervisor and fake robot surfaces."""

import importlib.util
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

from kedalion.bringup.supervision import Supervisor, SupervisorConfig, open_session
from kedalion.lerobot_adapters.guarded_robot import GuardedRobot
from kedalion.safety.limiter import LimitsConfig
from kedalion.safety.liveness import LivenessConfig
from kedalion.safety.machine import ARMED_GUARDS, READY_GUARDS, SupervisorMachine
from kedalion.safety.states import State

REPO = Path(__file__).resolve().parents[3]


@pytest.fixture
def driver(monkeypatch):
    monkeypatch.setitem(sys.modules, "serial", SimpleNamespace(Serial=None))
    monkeypatch.setitem(sys.modules, "serial.tools", SimpleNamespace(list_ports=None))
    monkeypatch.setitem(
        sys.modules,
        "lerobot.utils.constants",
        SimpleNamespace(ACTION="action", OBS_STR="observation"),
    )
    monkeypatch.setitem(
        sys.modules, "lerobot.utils.feature_utils", SimpleNamespace(build_dataset_frame=None)
    )
    spec = importlib.util.spec_from_file_location(
        "rollout_driver_under_test", REPO / "src/kedalion/lerobot_adapters/rollout_driver.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_slot_releases_after_parked_without_any_later_goal(
    driver, monkeypatch, tmp_path, fake_bimanual
):
    limits = LimitsConfig.from_yaml(REPO / "configs/safety/limits.yaml")
    limits = limits.model_copy(
        update={
            "park": limits.park.model_copy(
                update={
                    "rest_pose": {"follower_left": {"shoulder_pan": 0.0, "gripper": 10.0}},
                    "rest_tolerance_gripper": 1.0,
                    "still_max_step_arm_deg": 0.1,
                    "still_max_step_gripper": 0.1,
                }
            )
        }
    )
    live = LivenessConfig.from_yaml(REPO / "configs/safety/liveness.yaml")
    machine = SupervisorMachine(log_path=tmp_path / "transitions.jsonl")
    open_session(
        machine, State.AUTONOMOUS_SUPERVISED, dict.fromkeys(READY_GUARDS | ARMED_GUARDS, True)
    )
    supervisor = Supervisor(
        machine, SupervisorConfig.from_yaml(REPO / "configs/safety/supervisor.yaml"), limits, live
    )
    released = []
    fake_bimanual.open_sidecar = lambda *args: None
    fake_bimanual.close_sidecar = lambda: None
    robot = GuardedRobot(
        fake_bimanual,
        dict.fromkeys(fake_bimanual.action_features, 3.0),
        supervisor=supervisor,
        release=lambda state: released.append((state, len(fake_bimanual.sent))),
    )
    robot.rollout_index = 0
    monkeypatch.setattr(driver, "Pacer", lambda *args: SimpleNamespace(wait=lambda: None))
    args = SimpleNamespace(episode_time_s=0.0, fps=live.loop_hz, session_dir=str(tmp_path))
    driver._slot(robot, None, None, args, live.loop_hz)(threading.Event())
    assert machine.state is State.PARKED
    assert released == [(State.PARKED, len(fake_bimanual.sent))]
    sent = len(fake_bimanual.sent)
    robot.hold_tick()
    assert len(fake_bimanual.sent) == sent and len(released) == 1
