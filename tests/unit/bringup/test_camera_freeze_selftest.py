"""Per-session row-5 tests using real sidecars and supervision, with fake frames only."""

import json
import shutil
from pathlib import Path

import numpy as np
import pytest

from kedalion.bringup.supervision import Supervisor, SupervisorConfig, open_session
from kedalion.lerobot_adapters import selftest
from kedalion.lerobot_adapters.guarded_robot import GuardedRobot
from kedalion.lerobot_adapters.sidecar_robot import SidecarRobot
from kedalion.safety.limiter import LimitsConfig
from kedalion.safety.liveness import LivenessConfig, LivenessMonitor
from kedalion.safety.machine import FAULT_CLEARED, READY_GUARDS, SupervisorMachine
from kedalion.safety.states import State

REPO = Path(__file__).resolve().parents[3]


def setup(tmp_path, fake, policy_fakes):
    live = LivenessConfig.from_yaml(REPO / "configs/safety/liveness.yaml")
    clock = policy_fakes[0](1_000_000_000 // live.loop_hz)
    camera = fake.cameras["wrist_left"]
    camera.latest_timestamp, camera.latest_frame = 0.0, np.zeros((2, 2, 3), dtype=np.uint8)
    observation = fake.get_observation
    fake.get_observation = lambda: observation() | {"wrist_left": camera.latest_frame}
    side = SidecarRobot(fake, 1, 1, ["Present_Temperature", "Present_Voltage"], clock=clock)
    side.open_sidecar(tmp_path / "camera.jsonl", "selftest", None)
    machine = SupervisorMachine(log_path=tmp_path / "transitions.jsonl")
    guards = dict.fromkeys(READY_GUARDS | {FAULT_CLEARED}, True)
    open_session(machine, State.TELEOP_RECORD, guards)
    supervisor = Supervisor(
        machine,
        SupervisorConfig.from_yaml(REPO / "configs/safety/supervisor.yaml"),
        LimitsConfig.from_yaml(REPO / "configs/safety/limits.yaml"),
        live,
    )
    robot = GuardedRobot(
        side,
        dict.fromkeys(fake.action_features, 5.0),
        supervisor=supervisor,
        liveness=LivenessMonitor(live),
        clock=clock,
    )
    robot.ready_registers_match = lambda: True

    def wait():
        clock.tick()
        camera.latest_timestamp = clock.now / 1e9
        camera.latest_frame = np.full((2, 2, 3), clock.now % 255, dtype=np.uint8)

    return side, robot, supervisor, guards, wait


def test_freeze_holds_both_frame_and_timestamp_then_restores(tmp_path, fake_bimanual, policy_fakes):
    side, _, _, _, wait = setup(tmp_path, fake_bimanual, policy_fakes)
    with side.freeze_camera("wrist_left"):
        wait()
        observation = side.get_observation()
        assert np.count_nonzero(observation["wrist_left"]) == 0
        assert side.pending_tick["t_cam_wrist_left"] == 0
    side.get_observation()
    assert side.pending_tick["t_cam_wrist_left"] > 0
    with pytest.raises(ValueError, match="camera"):
        with side.freeze_camera("absent"):
            pass
    side.close_sidecar()


@pytest.mark.parametrize("detect", [True, False])
def test_twenty_freezes_score_actual_liveness_and_resume_one_session(
    tmp_path, fake_bimanual, policy_fakes, detect
):
    side, robot, supervisor, guards, wait = setup(tmp_path, fake_bimanual, policy_fakes)
    if not detect:
        robot._liveness = None  # planted missing detector must not produce PASS trials
    trials = selftest.run_camera_freezes(
        robot, supervisor, guards, "wrist_left", list(range(20)), wait=wait, max_latency=2
    )
    assert len(trials) == 20
    assert all(t["missed"] is not detect for t in trials)
    if detect:
        assert all(0 <= t["reaction_tick"] - t["deadline_tick"] <= 2 for t in trials)
        assert all(t["reaction"] == "HOLD" for t in trials)
        assert len({t["duration_ticks"] for t in trials}) > 1
    assert supervisor.state is State.TELEOP_RECORD
    assert not robot.bus_lost
    assert all(a == fake_bimanual.positions for a in fake_bimanual.sent)
    side.close_sidecar()


def test_row5_record_requires_twenty_and_binds_session_identity(tmp_path):
    root, session, work = tmp_path / "root", tmp_path / "session", tmp_path / "work"
    for rel in (
        "tools/verify_bundle.py",
        "configs/bringup/block1.yaml",
        "configs/gates/promotion.yaml",
    ):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, root / rel)
    work.mkdir()
    trials = [
        dict(
            row=5,
            injection_class="camera_freeze",
            seed=k,
            deadline_tick=k * 10,
            reaction_tick=k * 10 + 1,
            reaction="HOLD",
            missed=False,
        )
        for k in range(20)
    ]
    for n, expected in ((19, 1), (20, 0)):
        (work / "trials.jsonl").write_text("".join(json.dumps(t) + "\n" for t in trials[:n]))
        evidence = tmp_path / f"evidence-{n}"
        assert (
            selftest.main(
                [
                    "record",
                    "--row",
                    "5",
                    "--root",
                    str(root),
                    "--session-dir",
                    str(session),
                    "--session-id",
                    "s-test",
                    "--supervising-human",
                    "R. Roe",
                    "--work-dir",
                    str(work),
                    "--evidence-dir",
                    str(evidence),
                    "--run-id",
                    f"ignored-{n}",
                ]
            )
            == expected
        )
        record = json.loads((session / "exit/8e-row5-01-camera-freeze.json").read_text())
        assert record["run_id"] == "s-test"
        assert record["measured_value"] == (1 if n == 19 else 0)
        rows = [
            json.loads(line) for line in (evidence / "injections.jsonl").read_text().splitlines()
        ]
        assert len(rows) == n
        assert all(r["injection_class"] == "camera_freeze" for r in rows)
