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


def parked_robot(driver, monkeypatch, tmp_path, fake_bimanual):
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
    monkeypatch.setattr(driver, "_operator_notice", lambda message: None)
    monkeypatch.setattr(driver, "Pacer", lambda *args: SimpleNamespace(wait=lambda: None))
    monkeypatch.setattr("time.sleep", lambda seconds: None)
    return robot, machine, released, live


@pytest.mark.parametrize("held", [False, True])
def test_slot_releases_after_parked_without_any_later_goal(
    driver, monkeypatch, tmp_path, fake_bimanual, held
):
    from kedalion.bringup.supervision import Level

    robot, machine, released, live = parked_robot(driver, monkeypatch, tmp_path, fake_bimanual)
    if held:
        robot.supervisor.react(Level.HOLD, "ENABLE_RELEASED", 0)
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


@pytest.mark.parametrize("reason", ["thermal", "authorization"])
def test_post_connect_refusal_parks_before_finish_without_estop_prompt(
    driver, monkeypatch, tmp_path, fake_bimanual, reason
):
    import builtins
    from contextlib import nullcontext

    from kedalion.bringup.gate1_sidecar import BASELINE_S, NS_PER_S, TEMPERATURE

    robot, machine, released, _ = parked_robot(driver, monkeypatch, tmp_path, fake_bimanual)
    robot.config = SimpleNamespace(session_dir=str(tmp_path))
    calls = []
    robot.link = SimpleNamespace(
        paused=nullcontext,
        monitor_closed=True,
        armed=True,
        close=lambda: calls.append("relay stop"),
    )
    fake_bimanual.disconnect = lambda: calls.append("disconnect")
    fake_bimanual.telemetry_log = [(0, {TEMPERATURE: {"left/shoulder_pan": 40}})]
    fake_bimanual.read_telemetry = lambda: {
        TEMPERATURE: {"left/shoulder_pan": 41 if reason == "thermal" else 39}
    }
    monkeypatch.setattr("time.perf_counter_ns", lambda: BASELINE_S * NS_PER_S)

    def authority():
        if reason == "authorization":
            raise RuntimeError("HW_SESSION expired")

    robot._armed_guards = authority
    original = builtins.open

    def no_prompt(path, *args, **kwargs):
        if str(path) == "/dev/tty":
            raise AssertionError("refusal dropped through to e-stop without PARK")
        return original(path, *args, **kwargs)

    monkeypatch.setattr(builtins, "open", no_prompt)
    dataset = SimpleNamespace(
        has_pending_frames=lambda: False, finalize=lambda: calls.append("save")
    )
    with pytest.raises((ValueError, RuntimeError), match="thermal|HW_SESSION"):
        try:
            driver._prepare_episode(robot, 1.0)
        finally:
            driver._finish(robot, None, dataset)
    assert machine.state is State.PARKED
    assert released == [(State.PARKED, len(fake_bimanual.sent))]
    assert calls == ["save", "disconnect"]


def test_selftest_close_parks_a_held_session(driver, monkeypatch, tmp_path, fake_bimanual):
    from contextlib import nullcontext

    from kedalion.bringup.supervision import Level
    from kedalion.lerobot_adapters.selftest import _close

    robot, machine, released, _ = parked_robot(driver, monkeypatch, tmp_path, fake_bimanual)
    robot.supervisor.react(Level.HOLD, "FRAME_STALE", 0)
    calls = []
    fake_bimanual.disconnect = lambda: calls.append("disconnect")
    link = SimpleNamespace(
        paused=nullcontext,
        monitor_closed=True,
        armed=True,
        close=lambda: calls.append("relay stop"),
    )

    def no_prompt(*args):
        raise AssertionError("held self-test skipped PARK")

    monkeypatch.setattr("builtins.input", no_prompt)
    _close(robot, robot.supervisor, link, None)
    assert machine.state is State.PARKED
    assert released == [(State.PARKED, len(fake_bimanual.sent))]
    assert calls == ["disconnect", "relay stop"]


def test_timed_out_slot_park_is_not_attempted_again_at_finish(
    driver, monkeypatch, tmp_path, fake_bimanual
):
    from contextlib import nullcontext

    robot, machine, released, live = parked_robot(driver, monkeypatch, tmp_path, fake_bimanual)
    robot.supervisor.limits = robot.supervisor.limits.model_copy(
        update={
            "park": robot.supervisor.limits.park.model_copy(
                update={"rest_pose": {"follower_left": {"shoulder_pan": 1000.0, "gripper": 10.0}}}
            )
        }
    )
    robot.config = SimpleNamespace(session_dir=str(tmp_path))
    robot.link = SimpleNamespace(paused=nullcontext, monitor_closed=False, armed=False)
    fake_bimanual.disconnect = lambda: None
    dataset = SimpleNamespace(has_pending_frames=lambda: False, finalize=lambda: None)
    args = SimpleNamespace(episode_time_s=0.0, fps=live.loop_hz, session_dir=str(tmp_path))
    driver._slot(robot, None, None, args, live.loop_hz)(threading.Event())
    assert machine.state is State.HOLD and released == []
    writes = len(fake_bimanual.sent)
    import builtins
    import io

    original = builtins.open
    monkeypatch.setattr(
        builtins,
        "open",
        lambda path, *a, **kw: (
            io.StringIO() if str(path) == "/dev/tty" else original(path, *a, **kw)
        ),
    )
    driver._finish(robot, None, dataset)
    assert len(fake_bimanual.sent) == writes
    events = (tmp_path / "transitions.jsonl").read_text()
    assert events.count('"event":"TIMEOUT_10s"') == 1


def test_held_park_uses_pacer_and_announces_once(driver, monkeypatch, tmp_path, fake_bimanual):
    from kedalion.bringup.supervision import Level
    from kedalion.lerobot_adapters import session_end

    robot, _, _, live = parked_robot(driver, monkeypatch, tmp_path, fake_bimanual)
    robot.supervisor.react(Level.HOLD, "ENABLE_RELEASED", 0)
    elapsed, notices = [0.0], []

    def sleep(seconds):
        elapsed[0] += seconds

    def observe():
        elapsed[0] += 0.01  # 10 ms work, so fixed sleep would add 18 s to the HOLD bound
        return dict(fake_bimanual.positions)

    fake_bimanual.get_observation = observe
    monkeypatch.setattr(session_end.time, "perf_counter_ns", lambda: round(elapsed[0] * 1e9))
    monkeypatch.setattr(session_end.time, "sleep", sleep)
    session_end._park_at_end(robot, robot.supervisor, 1 / live.loop_hz, notice=notices.append)
    assert 60 <= elapsed[0] < 61
    assert notices == [
        "HOLD: PARK motion starts after the Table 8b HOLD bound; "
        "stay outside 0.55 m; e-stop to abort"
    ]


def test_missing_tty_notice_still_reaches_parked(
    driver, monkeypatch, tmp_path, fake_bimanual, capsys
):
    import builtins

    from kedalion.bringup.supervision import Level

    notice = driver._operator_notice
    robot, machine, released, live = parked_robot(driver, monkeypatch, tmp_path, fake_bimanual)
    monkeypatch.setattr(driver, "_operator_notice", notice)
    original = builtins.open

    def no_tty(path, *args, **kwargs):
        if str(path) == "/dev/tty":
            raise OSError("no controlling terminal")
        return original(path, *args, **kwargs)

    monkeypatch.setattr(builtins, "open", no_tty)
    robot.supervisor.react(Level.HOLD, "ENABLE_RELEASED", 0)
    args = SimpleNamespace(episode_time_s=0.0, fps=live.loop_hz, session_dir=str(tmp_path))
    driver._slot(robot, None, None, args, live.loop_hz)(threading.Event())
    assert machine.state is State.PARKED
    assert released == [(State.PARKED, len(fake_bimanual.sent))]
    assert capsys.readouterr().out.count("HOLD: PARK motion starts") == 1
