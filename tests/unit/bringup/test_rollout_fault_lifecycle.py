"""Hardware-free coverage from a refused refill through shutdown and launcher evidence."""

# ruff: noqa: F811 -- imported pytest fixtures are also function parameter names

import io
import json
import shutil
import sys
from contextlib import nullcontext
from types import SimpleNamespace

import pytest

from kedalion.bringup import eval_bundle, eval_cli, rt_clock
from kedalion.bringup.chunk_provenance import verify_chunk_log
from kedalion.bringup.supervision import open_session
from kedalion.evidence.canonical import sha256_hex
from kedalion.lerobot_adapters import session_end
from kedalion.lerobot_adapters.guarded_robot import GuardedRobot
from kedalion.safety.machine import ARMED_GUARDS, READY_GUARDS, SupervisorMachine
from kedalion.safety.states import State
from kedalion.sim.feed_fault_bench import KEYS, MOTORS, make_session
from tests.unit.bringup.test_eval_bundle import CKPT, REPO
from tests.unit.bringup.test_eval_bundle import root as evaluation_root  # noqa: F401
from tests.unit.bringup.test_rollout_driver import driver  # noqa: F401
from tests.unit.bringup.test_slot_clock import archived


@pytest.mark.parametrize(
    "errors", [("policy.close",), ("save",), ("finalize",), ("policy.close", "save", "disconnect")]
)
def test_independent_cleanup_runs_on_released_robot_and_preserves_first_error(driver, errors):
    calls = []

    def do(name):
        calls.append(name)
        if name in errors:
            raise RuntimeError(name)

    policy = SimpleNamespace(close=lambda: do("policy.close"))
    dataset = SimpleNamespace(
        has_pending_frames=lambda: True,
        save_episode=lambda: do("save"),
        finalize=lambda: do("finalize"),
    )
    robot = SimpleNamespace(
        state=State.PARKED,
        torque_released=True,
        is_connected=True,
        link=SimpleNamespace(paused=nullcontext),
        disconnect=lambda: do("disconnect"),
    )
    with pytest.raises(RuntimeError) as exc:
        driver._finish(robot, policy, dataset)
    assert str(exc.value) == errors[0]
    assert calls == ["policy.close", "save", "finalize", "disconnect"]
    for later in errors[1:]:
        assert later in " ".join(exc.value.__notes__)


@pytest.mark.parametrize(
    "confirmation", ["tty_error", "tty_eof", "monitor_error", "unknown_relay", "contact", "latched"]
)
def test_held_robot_needs_observed_cut_before_save_or_disconnect(driver, monkeypatch, confirmation):
    calls = []
    relay = SimpleNamespace(
        paused=nullcontext,
        monitor_closed=confirmation not in {"contact", "monitor_error"},
        armed=confirmation in {"tty_error", "tty_eof"},
        relay=("LATCHED", "HB_TIMEOUT") if confirmation == "latched" else None,
    )

    def tty(*args, **kwargs):
        if confirmation == "tty_error":
            raise OSError("terminal unavailable")
        return io.StringIO()

    def check_estop():
        calls.append("check_estop")
        if confirmation == "monitor_error":
            raise OSError("monitor unavailable")

    monkeypatch.setattr(driver, "open", tty, raising=False)
    robot = SimpleNamespace(
        state=State.HOLD,
        is_connected=True,
        link=relay,
        session_end_park_attempted=True,
        check_estop=check_estop,
        disconnect=lambda: calls.append("disconnect"),
    )
    dataset = SimpleNamespace(
        has_pending_frames=lambda: False, finalize=lambda: calls.append("finalize")
    )

    def close():
        raise RuntimeError("policy close failed")

    with pytest.raises(RuntimeError, match="policy close failed") as exc:
        driver._finish(robot, SimpleNamespace(close=close), dataset)
    if confirmation in {"contact", "latched"}:
        assert calls == ["check_estop", "finalize", "disconnect"]
    else:
        assert "finalize" not in calls and "disconnect" not in calls
        assert exc.value.__notes__, "preserve the independent shutdown confirmation failure"
        if confirmation == "monitor_error":
            assert calls == ["check_estop"]


def test_lost_device_connection_does_not_confirm_cut_on_a_supervised_slot(driver):
    calls = []
    link = SimpleNamespace(
        armed=False,
        relay=None,
        monitor_closed=None,
        paused=nullcontext,
        close=lambda: calls.append("relay.close"),
    )
    robot = SimpleNamespace(
        state=State.HOLD,
        is_connected=False,
        link=link,
        check_estop=lambda: calls.append("check"),
        inner=SimpleNamespace(close_sidecar=lambda: calls.append("sidecar")),
    )
    dataset = SimpleNamespace(
        has_pending_frames=lambda: False, finalize=lambda: calls.append("finalize")
    )
    dataset.writer = SimpleNamespace(image_writer=None, close_writer=lambda: calls.append("data"))
    dataset.meta = SimpleNamespace(finalize=lambda: calls.append("metadata"))
    with pytest.raises(RuntimeError, match="shutdown unconfirmed"):
        driver._finish(robot, None, dataset)
    assert calls == ["check", "sidecar", "data", "metadata"]


def rows(path):
    return [json.loads(line) for line in path.read_bytes().splitlines()]


@pytest.mark.parametrize("failure", [None, "recording", "release", "release_then_cut"])
def test_refused_refill_exits_slot_parks_and_binds_launcher_evidence(
    evaluation_root, driver, monkeypatch, failure
):
    interrupted = failure == "recording"
    exit_code = int(failure in {"recording", "release"})
    evidence, folder, args = archived(evaluation_root)
    bench = make_session(REPO, "refused_chunk", 13)
    policy, follower, side, supervisor = (
        bench.feed.link,
        bench.follower,
        bench.side,
        bench.supervisor,
    )
    sidepath = folder / "sidecar/rollout_000000.jsonl"
    edges = folder / "transitions/rollout_000000.jsonl"
    calls, released_at, frames, worker_errors = [], [], [], []
    relay = SimpleNamespace(
        paused=nullcontext,
        monitor_closed=True,
        armed=True,
        close=lambda: calls.append("relay.close"),
    )
    # Simulated measured rest/velocity inputs. The shipped configuration remains TBD.
    park = supervisor.limits.park.model_copy(
        update={
            "rest_pose": {
                f"follower_{arm}": {m: follower.positions[f"{arm}_{m}.pos"] for m in MOTORS}
                for arm in ("left", "right")
            },
            "rest_tolerance_gripper": 1.0,
            "still_max_step_arm_deg": 0.1,
            "still_max_step_gripper": 0.1,
        }
    )
    supervisor.limits = supervisor.limits.model_copy(update={"park": park})

    def release(state):
        if failure in {"release", "release_then_cut"}:
            calls.append("release failed")
            if failure == "release_then_cut":
                relay.monitor_closed = False  # independent fake monitoring contact opens
            raise ConnectionError("simulated torque write failure")
        released_at.append((state, len(follower.sent)))
        calls.append("release")

    class FixtureRobot(driver.KedalionGuarded):
        def __init__(self, config):
            self.config, self.rollout_index, self.link = config, 0, relay
            side.open_sidecar(sidepath, "rollout", 0)
            GuardedRobot.__init__(
                self,
                side,
                bench.robot.caps,
                liveness=bench.monitor,
                slot_ns=supervisor.slot_ns,
                commissioning_profile="AUTONOMOUS",
                clock=bench.clock,
            )

        def connect(self):
            edges.parent.mkdir(parents=True)
            supervisor.machine = SupervisorMachine(log_path=edges)
            open_session(
                supervisor.machine,
                State.AUTONOMOUS_SUPERVISED,
                dict.fromkeys(READY_GUARDS | ARMED_GUARDS, True),
            )
            self.supervise(supervisor, release, estop_open=lambda: not relay.monitor_closed)

    def close_policy():
        calls.append("policy.close")
        if interrupted:
            raise RuntimeError("secondary policy cleanup failed")

    def record(frame):
        frames.append(frame)
        if interrupted and len(frames) == 14:
            raise RuntimeError("primary recording failed")

    def launch(command, _log):
        # Mirror the subprocess exit code while keeping its exception available to the test.
        try:
            return driver.main(command[3:])
        except (OSError, RuntimeError) as error:
            if not (folder / "provenance.json").is_file():
                raise
            worker_errors.append(error)
            return 1

    follower.disconnect = lambda: calls.append("follower.disconnect")
    policy.wait_ready = lambda: {"checkpoint_sha256": CKPT, "n_action_steps": 25}
    policy.close = close_policy
    dataset = SimpleNamespace(
        features={"action": {"names": KEYS}},
        add_frame=record,
        has_pending_frames=lambda: bool(frames),
        save_episode=lambda: calls.append("save"),
        finalize=lambda: calls.append("finalize"),
    )
    dest = evaluation_root / "configs/data/sidecar.yaml"
    dest.parent.mkdir(exist_ok=True)
    shutil.copy(REPO / "configs/data/sidecar.yaml", dest)
    monkeypatch.setitem(
        sys.modules, "lerobot.utils.utils", SimpleNamespace(init_logging=lambda: None)
    )
    monkeypatch.setattr(
        sys.modules["lerobot.utils.feature_utils"],
        "build_dataset_frame",
        lambda features, data, prefix: {prefix: dict(data)},
    )
    monkeypatch.setattr(
        "kedalion.lerobot_adapters.policy_payload.observation_payload", lambda _: dict
    )
    monkeypatch.setattr(driver, "KedalionGuarded", FixtureRobot)
    monkeypatch.setattr(driver, "_dataset", lambda *_: dataset)
    monkeypatch.setattr(driver, "load_recording_config", lambda _: None)
    monkeypatch.setattr(driver, "_prepare_episode", lambda *_: None)
    monkeypatch.setattr(driver, "PolicyLink", lambda *_: policy)
    monkeypatch.setattr(driver, "follower_ranges", lambda _: bench.feed.ranges)
    monkeypatch.setattr(driver, "_operator_notice", lambda _: None)
    pacer = SimpleNamespace(wait=bench.clock.advance)
    monkeypatch.setattr(driver, "Pacer", lambda *args: pacer)
    monkeypatch.setattr(session_end, "Pacer", lambda *args, **kwargs: pacer)
    monkeypatch.setattr(rt_clock, "time_constraint", lambda *_: True)

    def unavailable_tty(*args, **kwargs):
        raise OSError("simulated terminal unavailable")

    monkeypatch.setattr(driver, "open", unavailable_tty, raising=False)
    assert eval_cli.run_slot(args, launch) == exit_code
    if interrupted:
        assert str(worker_errors[0]) == "primary recording failed"
        assert "secondary policy cleanup failed" in str(worker_errors[0].__notes__)
    elif failure == "release":
        assert "terminal unavailable" in str(worker_errors[0])
    else:
        assert worker_errors == []
    if failure == "release":
        assert released_at == [] and calls == ["release failed", "policy.close"]
    else:
        failed_release = failure == "release_then_cut"
        assert released_at == ([] if failed_release else [(State.PARKED, len(follower.sent))])
        assert calls == [
            "release failed" if failed_release else "release",
            "policy.close",
            "save",
            "finalize",
            "follower.disconnect",
            "relay.close",
        ]
    rollout = rows(sidepath)
    assert len(rollout) == len(frames) == 14
    assert [f["action"] for f in frames] == [r["a_clamped"] for r in rollout]
    assert "HOLD_CAGE_HIT" in rollout[-1]["flags"]
    assert rollout[-1]["a_raw"] != rollout[-1]["a_clamped"] == rollout[-2]["a_clamped"]
    chunkpath = sidepath.with_name("chunks_000000.jsonl")
    header, *body = rows(chunkpath)
    assert header["slot_end"] == ("interrupted" if interrupted else "supervisor_stopped")
    assert [(r["source_tick"], r["disposition"]) for r in body if r["kind"] == "delivery"] == [
        (0, "committed"),
        (12, "refused"),
    ]
    assert body[-1]["issue_outcome"] == "held" and body[-1]["sources"][0]["source_tick"] == 0
    assert verify_chunk_log(chunkpath, sidepath) == {r["tick"]: r["a_raw"] for r in rollout}
    shutdown = rows(sidepath.with_name("park_000000.jsonl"))
    assert all(
        r["phase"] == "shutdown" and r["episode_index"] is None for r in shutdown if "tick" in r
    )
    assert any("PARK" in r["flags"] for r in shutdown)
    if failure == "release_then_cut":
        assert supervisor.state is State.E_STOP_ACTIVE
        assert any(r["event"] == "ESTOP_PRESSED" and r["accepted"] for r in rows(edges))
    else:
        assert supervisor.state is State.PARKED
    assert any(r["event"] == "AT_REST" and r["accepted"] for r in rows(edges))
    record = json.loads((evidence / "rollouts/slot_000.json").read_bytes())
    assert record["exit_code"] == exit_code and "HOLD_CAGE_HIT" in record["hold_flags"]
    assert record["sidecar_sha256"] == header["sidecar_sha256"] == sha256_hex(sidepath.read_bytes())
    assert record["transitions_sha256"] == sha256_hex(edges.read_bytes())
    assert eval_bundle._observed_sidecar(record, folder.parent) == sidepath.read_bytes()
    attempt = json.loads((evidence / "logs/slot_000.attempt.json").read_bytes())
    assert (attempt["status"], attempt["exit_code"]) == ("RETURNED", exit_code)
    receipt_bytes = (evidence / "logs/slot_000.execution.json").read_bytes()
    assert (
        attempt["execution_receipt_sha256"]
        == record["execution_receipt_sha256"]
        == sha256_hex(receipt_bytes)
    )
    artifacts = json.loads(receipt_bytes)["artifacts"]
    assert artifacts["shutdown"]["status"] == "unavailable"
    for role in ("rollout", "park", "chunks", "transitions"):
        assert artifacts[role]["status"] == "observed"
        assert artifacts[role]["sha256"] == sha256_hex(
            (folder / artifacts[role]["path"]).read_bytes()
        )

    from kedalion.bringup.execution_bundle import export_attempt, main, verify_attempt

    out = evaluation_root / "portable-slot"
    pin = export_attempt(evidence, 0, folder.parent, out)
    report = verify_attempt(out, pin)
    assert report["status"] == ("partial" if interrupted else "verified")
    assert main(["verify-attempt", str(out), pin]) == (2 if interrupted else 0)


@pytest.mark.parametrize(
    "scenario",
    [
        "cage_error",
        "heartbeat_error",
        "dataset_error",
        "features_error",
        "policy_refused",
        "energize_refused",
        "partial_unknown",
        "partial_cut",
    ],
)
def test_partial_follower_connect_needs_cut_while_preconnect_refusals_close_normally(
    driver, monkeypatch, tmp_path, fake_bimanual, scenario
):
    """Run the driver through actual composite connect, stopped at the second fake arm."""
    module = sys.modules[driver.KedalionGuarded.__module__]
    calls = []
    relay = SimpleNamespace(
        paused=nullcontext,
        monitor_closed=False if scenario == "partial_cut" else None,
        armed=False,
        relay=None,
        close=lambda: calls.append("relay.close"),
    )
    fake_bimanual.is_connected = False
    fake_bimanual.left_arm.is_connected = False

    for arm in (fake_bimanual.left_arm, fake_bimanual.right_arm):
        arm.bus.is_connected = False
        arm.cameras = {}
    camera = SimpleNamespace(is_connected=False, disconnect=lambda: calls.append("camera.close"))
    fake_bimanual.left_arm.cameras["first"] = camera
    fake_bimanual.left_arm.bus.disconnect = lambda disable_torque: calls.append(
        ("bus.close", disable_torque)
    )

    def connect(calibrate):
        fake_bimanual.left_arm.bus.is_connected = camera.is_connected = True
        fake_bimanual.left_arm.is_connected = True
        calls.append("left.connect")
        raise ConnectionError("right follower failed")

    def energize(*args, **kwargs):
        if scenario == "energize_refused":
            raise RuntimeError("energize refused")

    fake_bimanual.connect = connect
    monkeypatch.setitem(
        sys.modules,
        "lerobot.robots",
        SimpleNamespace(make_robot_from_config=lambda _: fake_bimanual),
    )
    monkeypatch.setitem(
        sys.modules, "lerobot.utils.utils", SimpleNamespace(init_logging=lambda: None)
    )
    monkeypatch.setattr(module, "preflight", lambda *_: None)
    monkeypatch.setattr(module.RigConfig, "from_yaml", lambda _: None)
    monkeypatch.setattr(module, "bind_ports", lambda *_: {})
    monkeypatch.setattr(module, "load_port_identities", lambda *_: {})
    monkeypatch.setattr(module, "list_ports", SimpleNamespace(comports=lambda: []))
    monkeypatch.setattr(module, "build_configs", lambda *_: (None,))

    def fail(label):
        raise RuntimeError(label)

    def heartbeat(_):
        calls.append("heartbeat")
        if scenario == "heartbeat_error":
            fail("heartbeat_error")
        return relay

    sides = []
    make_side = module.SidecarRobot

    def sidecar(*args):
        side = make_side(*args)
        sides.append(side)
        return side

    monkeypatch.setattr(module, "SidecarRobot", sidecar)
    monkeypatch.setattr(module, "heartbeat", heartbeat)
    monkeypatch.setattr(
        module, "build_cage_check", lambda _: fail(scenario) if scenario == "cage_error" else None
    )
    monkeypatch.setattr(module, "require_energize", energize)
    monkeypatch.setattr(driver.KedalionGuarded, "_armed_guards", lambda _: {})
    monkeypatch.setattr(driver, "load_recording_config", lambda _: None)
    dataset = SimpleNamespace(
        features={} if scenario == "features_error" else {"action": {"names": []}},
        has_pending_frames=lambda: False,
        finalize=lambda: calls.append("finalize"),
    )
    monkeypatch.setattr(
        driver, "_dataset", lambda *_: fail(scenario) if scenario == "dataset_error" else dataset
    )
    policy = SimpleNamespace(
        wait_ready=lambda: {
            "checkpoint_sha256": "other" if scenario == "policy_refused" else CKPT,
            "n_action_steps": 25,
        },
        close=lambda: calls.append("policy.close"),
    )
    monkeypatch.setattr(driver, "PolicyLink", lambda *_: policy)
    robots = []
    real_device = driver.KedalionGuarded

    def make_device(config):
        robot = real_device(config)
        robots.append(robot)
        return robot

    monkeypatch.setattr(driver, "KedalionGuarded", make_device)
    argv = [
        f"--root={REPO}",
        f"--session-dir={tmp_path}",
        "--session-id=fixture",
        "--supervising-human=fixture",
        "--armed-guards=unused",
        "--policy-path=unused",
        f"--checkpoint-sha256={CKPT}",
        "--fps=30",
        "--episode-time-s=1",
        "--task=fixture",
        "--repo-id=local/fixture",
        "--dataset-root=unused",
    ]
    try:
        if scenario in {"cage_error", "heartbeat_error", "dataset_error", "features_error"}:
            with pytest.raises(KeyError if scenario == "features_error" else RuntimeError):
                driver.main(argv)
            assert not fake_bimanual.left_arm.is_connected
            assert sides[0]._file is None
            assert (
                calls
                == {
                    "cage_error": [],
                    "heartbeat_error": ["heartbeat"],
                    "dataset_error": ["heartbeat", "relay.close"],
                    "features_error": ["heartbeat", "finalize", "relay.close"],
                }[scenario]
            )
            return
        if scenario == "policy_refused":
            assert driver.main(argv) == 2
        elif scenario == "energize_refused":
            with pytest.raises(RuntimeError, match="energize refused"):
                driver.main(argv)
        else:
            with pytest.raises(ConnectionError, match="right follower failed") as exc:
                driver.main(argv)
            assert fake_bimanual.left_arm.is_connected and not robots[0].is_connected
            assert robots[0].state is None
            if scenario == "partial_unknown":
                assert robots[0].inner._file is None
                assert calls == ["heartbeat", "left.connect", "policy.close"]
                assert "shutdown unconfirmed" in " ".join(exc.value.__notes__)
            else:
                assert calls == [
                    "heartbeat",
                    "left.connect",
                    "policy.close",
                    "finalize",
                    ("bus.close", False),
                    "camera.close",
                    "relay.close",
                ]
                assert robots[0].inner._file is None

        if scenario in {"policy_refused", "energize_refused"}:
            assert calls == ["heartbeat", "policy.close", "finalize", "relay.close"]
        assert robots[0].connect_attempted is scenario.startswith("partial_")
    finally:
        for robot in robots:
            robot.inner.close_sidecar()


def test_post_cut_aggregate_disconnect_error_releases_remaining_open_ports(driver):
    calls = []

    def disconnect():
        calls.append("aggregate.disconnect")
        raise ConnectionError("one arm no longer answers")

    bus = SimpleNamespace(
        is_connected=True,
        disconnect=lambda disable_torque: calls.append(("bus.close", disable_torque)),
    )
    cam = SimpleNamespace(is_connected=True, disconnect=lambda: calls.append("camera.close"))
    inner = SimpleNamespace(
        left_arm=SimpleNamespace(bus=SimpleNamespace(is_connected=False), cameras={}),
        right_arm=SimpleNamespace(bus=bus, cameras={"wrist": cam}),
    )
    side = SimpleNamespace(inner=inner, is_connected=True, disconnect=disconnect)
    robot = object.__new__(driver.KedalionGuarded)
    GuardedRobot.__init__(robot, side, {})
    robot.session_end_park_attempted = True
    robot.link = SimpleNamespace(
        monitor_closed=False, paused=nullcontext, close=lambda: calls.append("relay.close")
    )
    dataset = SimpleNamespace(
        has_pending_frames=lambda: False, finalize=lambda: calls.append("finalize")
    )
    driver._finish(robot, None, dataset)
    assert calls == [
        "finalize",
        "aggregate.disconnect",
        ("bus.close", False),
        "camera.close",
        "relay.close",
    ]
