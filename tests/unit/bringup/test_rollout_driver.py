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


@pytest.mark.parametrize(
    ("current", "authorization_expired", "allowed"),
    [(41, False, False), (55, False, False), (39, True, False), (39, False, True)],
)
def test_rollout_preflight_checks_thermal_trend_limit_and_authorization_after_wait(
    driver, monkeypatch, tmp_path, current, authorization_expired, allowed
):
    from contextlib import nullcontext

    from kedalion.bringup.gate1_sidecar import BASELINE_S, NS_PER_S, TEMPERATURE
    from kedalion.lerobot_adapters import record_driver

    now = BASELINE_S * NS_PER_S
    log = [(0, {TEMPERATURE: {"left/shoulder_pan": 40}})]
    calls = []

    def read():
        values = {TEMPERATURE: {"left/shoulder_pan": current}}
        log.append((now, values))
        return values

    def authority():
        calls.append("authorization")
        if authorization_expired:
            raise RuntimeError("HW_SESSION expired during baseline")

    supervisor = Supervisor(
        SupervisorMachine(log_path=tmp_path / "transitions.jsonl"),
        SupervisorConfig.from_yaml(REPO / "configs/safety/supervisor.yaml"),
        LimitsConfig.from_yaml(REPO / "configs/safety/limits.yaml"),
        LivenessConfig.from_yaml(REPO / "configs/safety/liveness.yaml"),
    )
    robot = SimpleNamespace(
        inner=SimpleNamespace(telemetry_log=log, read_telemetry=read),
        link=SimpleNamespace(paused=nullcontext),
        episode_start_refusal=supervisor.episode_start_refusal,
        _armed_guards=authority,
        idle=lambda: calls.append("idle"),
    )
    monkeypatch.setattr(record_driver.time, "perf_counter_ns", lambda: now)
    if allowed:
        driver._prepare_episode(robot, 1.0)
        assert calls == ["authorization", "idle"]
    else:
        with pytest.raises((ValueError, RuntimeError), match="thermal|TEMP_HI|HW_SESSION"):
            driver._prepare_episode(robot, 1.0)
        assert "idle" not in calls
