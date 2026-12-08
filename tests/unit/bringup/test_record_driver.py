"""Driver regressions using fake observations and clocks; no device access."""

import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from kedalion.bringup.gate1_sidecar import BASELINE_S, NS_PER_S, TEMPERATURE
from kedalion.lerobot_adapters import session_end

REPO = Path(__file__).resolve().parents[3]


@pytest.fixture
def driver(monkeypatch):
    monkeypatch.setitem(sys.modules, "serial", SimpleNamespace(Serial=None))
    monkeypatch.setitem(sys.modules, "serial.tools", SimpleNamespace(list_ports=None))
    spec = importlib.util.spec_from_file_location(
        "record_driver_under_test", REPO / "src/kedalion/lerobot_adapters/record_driver.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_record_refuses_low_space_before_device_setup(driver, monkeypatch, tmp_path, capsys):
    from kedalion.bringup import storage

    path = tmp_path / "readback.json"
    path.touch()
    monkeypatch.setattr(driver, "require_energize", lambda *args, **kwargs: None)
    monkeypatch.setattr(driver, "exit_record_path", lambda *args: path)
    monkeypatch.setattr(
        driver, "load_exit_record", lambda _: SimpleNamespace(outcome="PASS", run_id="session")
    )
    monkeypatch.setattr(driver, "preflight", lambda *args: None)
    monkeypatch.setattr(driver, "load_recording_config", lambda _: SimpleNamespace(fps=30))
    monkeypatch.setattr(storage.shutil, "disk_usage", lambda _: SimpleNamespace(free=1))

    def unexpected_setup(*args):
        pytest.fail("device configuration was reached after the space refusal")

    monkeypatch.setattr(driver.RigConfig, "from_yaml", unexpected_setup)
    result = driver.main(
        [
            "record",
            "--session-dir",
            str(tmp_path),
            "--session-id",
            "session",
            "--supervising-human",
            "Test",
            "--repo-id",
            "local/test",
            "--dataset-root",
            str(tmp_path / "dataset"),
            "--task",
            "fixture",
            "--episodes",
            "1",
            "--episode-time-s",
            "1",
        ]
    )
    assert result == 2
    assert "1 bytes available, 260046848 bytes required" in capsys.readouterr().out


def test_driver_routes_buffered_cadence_without_replaying_before_save(driver, monkeypatch):
    from contextlib import nullcontext

    from kedalion.lerobot_adapters import buffered_recording

    monkeypatch.setattr(driver, "_align_leader", lambda *_: None)
    report = object()
    clock, sidecar = object(), object()

    def candidate(**kwargs):
        assert kwargs["defer_replay"] is True
        assert kwargs["sidecar"] is sidecar and kwargs["clock_runner"] is clock
        return report

    monkeypatch.setattr(buffered_recording, "buffered_record_loop", candidate)

    def stock(**kwargs):
        pytest.fail("opt-in cadence reached stock capture")

    assert (
        driver._aligned_record_loop(
            stock,
            robot=object(),
            teleop=object(),
            link=object(),
            guarded=object(),
            timing=nullcontext(lambda **fields: None),
            cadence="absolute-time-constraint",
            sidecar=sidecar,
            clock_runner=clock,
            dataset=SimpleNamespace(fps=30, features={}, add_frame=lambda _: None),
        )
        is report
    )


@pytest.mark.parametrize("current", [41, 50])
def test_episode_refuses_rising_temperature_below_absolute_limit(driver, monkeypatch, current):
    now = BASELINE_S * NS_PER_S
    log = [(0, {TEMPERATURE: {"left/shoulder_pan": 40}})]

    def read():
        values = {TEMPERATURE: {"left/shoulder_pan": current}}
        log.append((now, values))
        return values

    sidecar = SimpleNamespace(telemetry_log=log, read_telemetry=read)
    monkeypatch.setattr(driver.time, "perf_counter_ns", lambda: now)
    with pytest.raises(ValueError, match="thermal baseline.*rising"):
        driver._thermal_baseline(sidecar, 1.0)


@pytest.mark.parametrize("current", [39, 40])
def test_episode_accepts_non_rising_thermal_baseline(driver, monkeypatch, current):
    now = BASELINE_S * NS_PER_S
    log = [(0, {TEMPERATURE: {"left/shoulder_pan": 40}})]

    def read():
        values = {TEMPERATURE: {"left/shoulder_pan": current}}
        log.append((now, values))
        return values

    sidecar = SimpleNamespace(telemetry_log=log, read_telemetry=read)
    monkeypatch.setattr(driver.time, "perf_counter_ns", lambda: now)
    driver._thermal_baseline(sidecar, 1.0)


@pytest.mark.parametrize("start", ["TELEOP_RECORD", "SHADOW"])
@pytest.mark.parametrize("measured_rest", [True, False])
def test_session_end_parks_before_release_or_leaves_hold(
    driver, monkeypatch, tmp_path, fake_bimanual, start, measured_rest
):
    from kedalion.bringup.supervision import Supervisor, SupervisorConfig, open_session
    from kedalion.lerobot_adapters.guarded_robot import GuardedRobot
    from kedalion.safety.limiter import LimitsConfig
    from kedalion.safety.liveness import LivenessConfig
    from kedalion.safety.machine import READY_GUARDS, SupervisorMachine
    from kedalion.safety.states import State

    limits = LimitsConfig.from_yaml(REPO / "configs/safety/limits.yaml")
    if measured_rest:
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
    liveness = LivenessConfig.from_yaml(REPO / "configs/safety/liveness.yaml")
    machine = SupervisorMachine(log_path=tmp_path / "transitions.jsonl")
    open_session(machine, State(start), dict.fromkeys(READY_GUARDS, True))
    supervisor = Supervisor(
        machine,
        SupervisorConfig.from_yaml(REPO / "configs/safety/supervisor.yaml"),
        limits,
        liveness,
    )
    released = []
    robot = GuardedRobot(
        fake_bimanual,
        dict.fromkeys(fake_bimanual.action_features, 5.0),
        supervisor=supervisor,
        release=lambda state: released.append((state, len(fake_bimanual.sent))),
    )
    monkeypatch.setattr(driver.time, "sleep", lambda seconds: None)
    session_end._park_at_end(robot, supervisor, 1.0 / liveness.loop_hz)
    if measured_rest:
        assert machine.state is State.PARKED
        assert released == [(State.PARKED, len(fake_bimanual.sent))]
    else:
        assert machine.state is State.HOLD
        assert released == []
    assert fake_bimanual.sent
    assert all(action == fake_bimanual.positions for action in fake_bimanual.sent)


@pytest.mark.parametrize("failed_operation", ["finalize", "open_shutdown_log"])
def test_storage_failure_does_not_bypass_shutdown_park(
    driver, monkeypatch, tmp_path, failed_operation
):
    calls = []
    robot, supervisor = object(), object()

    def open_log(*args):
        calls.append("open")
        if failed_operation == "open_shutdown_log":
            raise OSError("disk full while opening shutdown log")

    sidecar = SimpleNamespace(open_sidecar=open_log, close_sidecar=lambda: calls.append("close"))
    monkeypatch.setattr(session_end, "_park_at_end", lambda *args, **kwargs: calls.append("park"))

    def finalize():
        with session_end._park_on_exit(
            robot, sidecar, supervisor, tmp_path / "shutdown.jsonl", 1 / 30
        ):
            calls.append("finalize")
            if failed_operation == "finalize":
                raise OSError("disk full while finalizing dataset")

    if failed_operation == "finalize":
        with pytest.raises(OSError, match="finalizing dataset"):
            finalize()
    else:
        finalize()
    assert calls == ["finalize", "open", "park", "close"]


def test_transient_bus_loss_ends_shutdown_in_hold_for_the_estop_fallback(
    driver, monkeypatch, tmp_path, fake_bimanual
):
    from kedalion.safety.states import State
    from tests.unit.bringup.test_guarded_supervision import LIMITS, session

    robot, machine, _ = session(tmp_path, fake_bimanual)
    robot.send_action(dict(fake_bimanual.positions))
    fake_bimanual.obs_error = ConnectionError("one failed read")
    robot.get_observation()
    fake_bimanual.obs_error = None
    waits = []

    def wait(seconds):
        waits.append(seconds)
        assert len(waits) <= LIMITS.ticks(LIMITS.hold.max_s), "shutdown kept feeding forever"

    monkeypatch.setattr(driver.time, "sleep", wait)
    session_end._park_at_end(robot, robot.supervisor, 1.0 / LIMITS.loop_hz)
    assert machine.state is State.HOLD
    assert len(fake_bimanual.sent) == 1


def test_leader_jump_during_pause_sends_nothing_until_aligned(
    driver, monkeypatch, tmp_path, fake_bimanual
):
    from contextlib import contextmanager

    from kedalion.safety.states import State
    from tests.unit.bringup.test_guarded_supervision import session

    robot, machine, _ = session(tmp_path, fake_bimanual)
    robot.send_action(dict(fake_bimanual.positions))
    before = len(fake_bimanual.sent)
    positions = dict(robot.last_applied)
    actions = iter(
        [positions | {"left_gripper.pos": 100.0}, positions | {"left_gripper.pos": 30.0}, positions]
    )
    paused, prompts = [], []

    @contextmanager
    def pause():
        paused.append(True)
        yield
        paused.pop()

    def align(prompt):
        assert paused and len(fake_bimanual.sent) == before
        assert machine.state is State.TELEOP_RECORD
        prompts.append(prompt)

    monkeypatch.setattr("builtins.input", align)
    loops = []

    def loop(**kwargs):
        assert len(prompts) == 2 and len(fake_bimanual.sent) == before
        loops.append(kwargs)

    driver._aligned_record_loop(
        loop,
        robot=robot,
        guarded=robot,
        teleop=SimpleNamespace(get_action=lambda: next(actions)),
        link=SimpleNamespace(paused=pause),
    )
    assert len(loops) == 1
    assert len(prompts) == 2
    assert len(fake_bimanual.sent) == before
    assert robot.hold_reason is None
    robot.get_observation()
    robot.send_action(positions)
    assert machine.state is State.TELEOP_RECORD
    assert not any("CLAMP_SATURATED" in r["reason"] for r in robot.supervisor.reactions)


@pytest.mark.parametrize("current", [None, {}])
def test_missing_temperature_refuses_without_an_endless_baseline_wait(driver, monkeypatch, current):
    sidecar = SimpleNamespace(telemetry_log=[], read_telemetry=lambda: {TEMPERATURE: current})

    def no_wait(seconds):
        raise AssertionError("missing baseline kept waiting")

    monkeypatch.setattr(driver.time, "sleep", no_wait)
    with pytest.raises(ValueError, match="thermal baseline"):
        driver._thermal_baseline(sidecar, 1.0)


def test_adapter_provenance_requires_live_matching_authorization(tmp_path, monkeypatch, hw_packet):
    from kedalion.lerobot_adapters import provenance

    monkeypatch.setattr(provenance, "utc_now", lambda: "2026-01-01T12:00:00Z")
    monkeypatch.setattr(provenance, "version", lambda name: "fixture-version")
    session = tmp_path / "session"
    session.mkdir()
    auth = hw_packet["authorization"]
    packet = provenance.write_session_provenance(
        tmp_path, session, "sess-1", auth, "R. Roe", "c" * 64
    )
    assert json.loads((session / "provenance.json").read_bytes()) == packet
    from kedalion.sim.engine import engine_record

    assert packet["env"]["engine"] == engine_record()
    assert packet["env"]["torch"] == "fixture-version"
    assert packet["captured_at_utc"] == "2026-01-01T12:00:00Z"
    for change in (
        {"expires_at": "2026-01-01T01:00:00Z"},
        {"checkpoint_digest": "d" * 64},
        {"supervising_human": "Different"},
    ):
        with pytest.raises(ValueError):
            provenance.write_session_provenance(
                tmp_path, session, "sess-1", auth | change, "R. Roe", "c" * 64
            )


def test_shadow_authorization_refuses_another_task_before_capture(tmp_path, monkeypatch, hw_packet):
    from kedalion.lerobot_adapters import provenance

    monkeypatch.setattr(provenance, "utc_now", lambda: "2026-01-01T12:00:00Z")
    auth = hw_packet["authorization"]
    with pytest.raises(ValueError, match="HW_SESSION.*task"):
        provenance.validate_authorization(auth, "R. Roe", "c" * 64, task="other-task")
    with pytest.raises(ValueError, match="HW_SESSION.*task"):
        provenance.write_session_provenance(
            tmp_path, tmp_path, "sess-1", auth, "R. Roe", "c" * 64, task="other-task"
        )
    assert not (tmp_path / "provenance.json").exists()


def test_session_start_alignment_reports_signed_errors_and_caps(
    driver, monkeypatch, tmp_path, fake_bimanual
):
    from contextlib import nullcontext

    from tests.unit.bringup.test_guarded_supervision import session

    robot, _, _ = session(tmp_path, fake_bimanual)
    actions = iter(
        [
            dict(fake_bimanual.positions)
            | {"left_gripper.pos": 100.0, "left_shoulder_pan.pos": -12.0},
            dict(fake_bimanual.positions),
        ]
    )
    prompts = []

    def answer(prompt):
        assert fake_bimanual.sent == []
        prompts.append(prompt)

    monkeypatch.setattr("builtins.input", answer)
    driver._align_leader(
        robot,
        SimpleNamespace(get_action=lambda: next(actions)),
        SimpleNamespace(paused=nullcontext),
    )
    assert fake_bimanual.sent == []
    assert "left_gripper.pos: +90.0 (cap 5.0)" in prompts[0]
    assert "left_shoulder_pan.pos: -12.0 (cap 5.0)" in prompts[0]
