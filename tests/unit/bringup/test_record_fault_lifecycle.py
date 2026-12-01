"""Recording CLI fault paths use fake devices, real guarded PARK and the video manager contract."""

# ruff: noqa: F811 -- imported pytest fixtures are also function parameter names

import sys
from contextlib import nullcontext
from types import SimpleNamespace

import pytest

from kedalion.bringup.supervision import Supervisor, SupervisorConfig, open_session
from kedalion.lerobot_adapters import session_end
from kedalion.lerobot_adapters.guarded_robot import GuardedRobot
from kedalion.safety.limiter import LimitsConfig
from kedalion.safety.liveness import LivenessConfig
from kedalion.safety.machine import READY_GUARDS, SupervisorMachine
from kedalion.safety.states import State
from tests.unit.bringup.test_record_driver import REPO, driver  # noqa: F401
from tests.unit.bringup.test_record_empty_dataset import (
    Writer,
    cli,  # noqa: F401
)


@pytest.mark.parametrize(
    "failure",
    [
        "release_terminal",
        "release_cut",
        "first_read",
        "episode_save",
        "video_finalize",
        "read_and_video",
    ],
)
def test_recording_exits_video_only_after_confirmed_shutdown(
    driver, cli, fake_bimanual, monkeypatch, tmp_path, failure
):
    calls = []
    link = SimpleNamespace(
        monitor_closed=True,
        armed=True,
        relay=("RUNNING", "fixture"),
        paused=nullcontext,
        feed=lambda: None,
        close=lambda: calls.append("relay.close"),
    )
    monkeypatch.setattr(driver, "heartbeat", lambda _: link)
    limits = LimitsConfig.from_yaml(REPO / "configs/safety/limits.yaml")
    park = limits.park.model_copy(
        update={
            "rest_pose": {"follower_left": {"shoulder_pan": 0.0, "gripper": 10.0}},
            "rest_tolerance_gripper": 1.0,
            "still_max_step_arm_deg": 0.1,
            "still_max_step_gripper": 0.1,
        }
    )
    limits = limits.model_copy(update={"park": park})
    machine = SupervisorMachine(log_path=tmp_path / "edges.jsonl")
    open_session(machine, State.TELEOP_RECORD, dict.fromkeys(READY_GUARDS, True))
    supervisor = Supervisor(
        machine,
        SupervisorConfig.from_yaml(REPO / "configs/safety/supervisor.yaml"),
        limits,
        LivenessConfig.from_yaml(REPO / "configs/safety/liveness.yaml"),
    )
    monkeypatch.setattr(driver, "start_supervisor", lambda *_: supervisor)
    monkeypatch.setattr(driver, "_park_on_exit", session_end._park_on_exit)
    monkeypatch.setattr(session_end, "Pacer", lambda *a, **kw: SimpleNamespace(wait=lambda: None))
    fake_bimanual.positions["left_shoulder_pan.pos"] = 0.0
    fake_bimanual.connect = lambda **kw: None
    fake_bimanual.disconnect = lambda: calls.append("follower.disconnect")
    robot = GuardedRobot(fake_bimanual, dict.fromkeys(fake_bimanual.action_features, 3.0))
    monkeypatch.setattr(driver, "GuardedRobot", lambda *a, **kw: robot)

    def release(state):
        calls.append("release")
        assert state is State.PARKED
        if failure.startswith("release_"):
            raise ConnectionError("simulated failed release")

    def prompt(message):
        if "e-stop" in message:
            calls.append("cut requested")
            if failure == "release_terminal":
                raise EOFError("terminal closed")
            link.monitor_closed = False
        return "100"

    monkeypatch.setattr(driver, "releaser", lambda _: release)
    monkeypatch.setattr("builtins.input", prompt)
    if failure in {"first_read", "read_and_video"}:

        def read(*a, **kw):
            raise RuntimeError("first read failed")

        monkeypatch.setattr(driver, "_thermal_baseline", read)
    if failure == "episode_save":

        def save(_):
            raise RuntimeError("episode save failed")

        monkeypatch.setattr(Writer, "save_episode", save)

    original_manager = sys.modules["lerobot.datasets"].VideoEncodingManager

    class Manager(original_manager):
        def __exit__(self, kind, error, tb):
            calls.append(("video.exit", type(error).__name__ if error else None))
            if failure in {"video_finalize", "read_and_video"}:
                raise OSError("video finalize failed")
            return super().__exit__(kind, error, tb)

    monkeypatch.setattr(sys.modules["lerobot.datasets"], "VideoEncodingManager", Manager)
    if failure == "release_cut":
        assert cli.run(early=True) == 0
    else:
        message = {
            "release_terminal": "terminal closed",
            "first_read": "first read failed",
            "read_and_video": "first read failed",
            "episode_save": "episode save failed",
            "video_finalize": "video finalize failed",
        }[failure]
        with pytest.raises((RuntimeError, OSError, EOFError), match=message) as exc:
            cli.run(early=failure != "episode_save")
        if failure == "read_and_video":
            assert "video finalize failed" in " ".join(exc.value.__notes__)
    if failure == "release_terminal":
        assert calls == ["release", "cut requested"]
        assert not cli.created[0].finalized
    else:
        expected_error = (
            "RuntimeError" if failure in {"first_read", "episode_save", "read_and_video"} else None
        )
        expected = ["release", "cut requested"] if failure == "release_cut" else ["release"]
        assert calls == [
            *expected,
            ("video.exit", expected_error),
            "follower.disconnect",
            "relay.close",
        ]
        assert robot.state is (State.E_STOP_ACTIVE if failure == "release_cut" else State.PARKED)


def test_shadow_primary_error_survives_unknown_power_and_independent_cleanup_failures(
    driver, cli, monkeypatch
):
    calls = []
    guard = driver.GuardedRobot(None)
    guard.state, guard.torque_released = State.PARKED, False
    guard.disconnect.side_effect = lambda: calls.append("follower.disconnect")
    link = SimpleNamespace(
        paused=nullcontext,
        feed=lambda: None,
        monitor_closed=None,
        armed=False,
        relay=None,
        close=lambda: calls.append("relay.close"),
    )
    monkeypatch.setattr(driver, "heartbeat", lambda _: link)
    predict, policy = driver._policy_predictor(None, None, None, None)

    def policy_close():
        calls.append("policy.close")
        raise OSError("policy cleanup failed")

    policy.close.side_effect = policy_close
    monkeypatch.setattr(driver, "_policy_predictor", lambda *_: (predict, policy))

    def fail_read(*args):
        raise RuntimeError("primary read failed")

    monkeypatch.setattr(driver, "_thermal_baseline", fail_read)

    def leader_close():
        calls.append("leader.disconnect")
        raise OSError("leader cleanup failed")

    teleop = SimpleNamespace(connect=lambda: None, is_connected=True, disconnect=leader_close)
    monkeypatch.setattr(
        sys.modules["lerobot.teleoperators"], "make_teleoperator_from_config", lambda _: teleop
    )
    _, events = sys.modules["lerobot.utils.keyboard_input"].init_keyboard_listener()
    listener = SimpleNamespace(stop=lambda: calls.append("listener.stop"))
    monkeypatch.setattr(
        sys.modules["lerobot.utils.keyboard_input"],
        "init_keyboard_listener",
        lambda: (listener, events),
    )

    with pytest.raises(RuntimeError, match="primary read failed") as exc:
        cli.run(mode="shadow")
    assert calls == ["policy.close", "leader.disconnect", "listener.stop"]
    notes = " ".join(exc.value.__notes__)
    assert all(
        s in notes
        for s in ("shutdown unconfirmed", "policy cleanup failed", "leader cleanup failed")
    )


@pytest.mark.parametrize("cut", [False, True])
def test_record_partial_follower_waits_for_positive_cut_before_port_cleanup(
    driver, cli, monkeypatch, cut
):
    calls = []
    guard = driver.GuardedRobot(None)
    guard.state, guard.is_connected = None, False
    relay = SimpleNamespace(
        paused=nullcontext,
        monitor_closed=None,
        armed=False,
        relay=("LATCHED", "HB_TIMEOUT") if cut else None,
        close=lambda: calls.append("relay.close"),
    )
    monkeypatch.setattr(driver, "heartbeat", lambda _: relay)
    inner = sys.modules["lerobot.robots"].make_robot_from_config(None)
    bus = SimpleNamespace(
        is_connected=False,
        disconnect=lambda disable_torque: calls.append(("bus.close", disable_torque)),
    )
    camera = SimpleNamespace(is_connected=False, disconnect=lambda: calls.append("camera.close"))
    inner.left_arm = SimpleNamespace(bus=bus, cameras={"first": camera})
    inner.right_arm = SimpleNamespace(bus=SimpleNamespace(is_connected=False), cameras={})

    def partial_connect(**kwargs):
        bus.is_connected = camera.is_connected = True
        raise ConnectionError("partial connect failed")

    guard.connect.side_effect = partial_connect

    with pytest.raises(ConnectionError, match="partial connect failed") as exc:
        cli.run()
    assert cli.created[0].finalized is cut
    assert calls == ([("bus.close", False), "camera.close", "relay.close"] if cut else [])
    if not cut:
        assert "shutdown unconfirmed" in " ".join(exc.value.__notes__)
