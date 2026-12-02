"""A timeout read and its immediately following HOLD resend are two durable source lines."""

import json
from itertools import count
from types import SimpleNamespace

import pytest

from kedalion.bringup.supervision import Supervisor, open_session, resume_session
from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from kedalion.lerobot_adapters.guarded_robot import GuardedRobot
from kedalion.lerobot_adapters.sidecar_robot import SidecarRobot
from kedalion.safety.machine import SupervisorMachine
from kedalion.safety.states import Event, Owner, State
from kedalion.sim.model import MOTORS
from kedalion.sim.replay_segments import JOINTS, TELEMETRY, segment_episode
from tests.sim.test_replay_study_inputs import Fixture
from tests.unit.bringup.test_guarded_supervision import CFG, GUARDS, LIMITS, LIVENESS


def captured(base, draft):
    archive = Fixture(base, draft, "TELEOP_RECORD")
    name = "s-held"
    folder = archive.directory / name
    refs = archive.index["sessions"][name]
    sidecar = folder / "sidecar/episode_000000.jsonl"
    trans = folder / "transitions" / (archive.stem + ".jsonl")
    sidecar.unlink()
    trans.unlink()
    now = count(10000).__next__
    machine = SupervisorMachine(
        log_path=trans, mono_ns=now, wall=lambda: "2030-01-02T12:34:56+00:00"
    )
    open_session(machine, State.TELEOP_RECORD, GUARDS)

    class Bus:
        def __init__(self):
            self.motors = {m: SimpleNamespace(id=i) for i, m in enumerate(MOTORS, 1)}
            self.packet_handler = SimpleNamespace(readRx=lambda *_: ([0], 0, 0))

        def sync_read(self, register, **kwargs):
            for motor in self.motors.values():
                self.packet_handler.readRx(None, motor.id, 1)
            return dict.fromkeys(
                self.motors, {"Present_Voltage": 120, "Present_Temperature": 25}.get(register, 0)
            )

    class Follower:
        left_arm = SimpleNamespace(bus=Bus())
        right_arm = SimpleNamespace(bus=Bus())
        fail = False

        def get_observation(self):
            for arm in (self.left_arm, self.right_arm):
                arm.bus.sync_read("Present_Position")
            if self.fail:
                raise TimeoutError("fixture camera timeout")
            return dict.fromkeys(JOINTS, 0.0)

        def send_action(self, a):
            return dict(a)

    f = Follower()
    inner = SidecarRobot(f, 30, 30, sorted(TELEMETRY), clock=now)
    robot = GuardedRobot(
        inner,
        dict.fromkeys(JOINTS, 1.0),
        supervisor=Supervisor(machine, CFG, LIMITS, LIVENESS),
        clock=now,
    )
    inner.open_sidecar(sidecar, "record", 0)
    q = robot.get_observation()
    robot.send_action(q)
    f.fail = True
    assert robot.get_observation() == q
    first = sidecar.read_bytes().splitlines()
    assert json.loads(first[-1])["flags"] == ["READ_FAIL"]
    robot.send_action(dict.fromkeys(JOINTS, 1.0))
    f.fail = False
    resume_session(machine, State.TELEOP_RECORD, GUARDS)
    robot.resume()
    robot.send_action(robot.get_observation())
    inner.close_sidecar()
    machine.fire(Event.ESTOP_PRESSED, Owner.HARDWARE)
    rows = [json.loads(line) for line in sidecar.read_bytes().splitlines()]
    assert [r.get("tick") for r in rows] == [0, 1, None, 3]
    assert "HOLD_FRAME_STALE" in rows[2]["flags"]
    refs["transitions_sha256"][trans.name] = sha256_hex(trans.read_bytes())
    refs["episodes"][0].update(
        sidecar_sha256=sha256_hex(sidecar.read_bytes()), free_space_ticks=[[0, 3]]
    )
    return archive, sidecar, rows


def test_keeps_durable_failed_read_and_followup_hold_outside_replay(tmp_path, residual_draft):
    archive, _, rows = captured(tmp_path, residual_draft)
    episode = archive.load().sessions[-1].episodes[0]
    assert [r["tick"] for r in episode.rows] == [0, 1, 3]
    assert episode.rows[1]["read_error"].startswith("TimeoutError:")
    assert episode.rows[1]["q_follower"] is None and episode.rows[1]["t_send_end"] is None
    assert episode.rows[1]["replay_followup_hold_write"] == rows[2]
    scored = segment_episode(episode.rows, "TELEOP_RECORD", [[0, 3]], 1)
    assert scored.missing_ticks == 0 and scored.excluded["failed_read"] == 1
    assert [[r["tick"] for r in run] for run in scored.segments] == [[0], [3]]


@pytest.mark.parametrize(
    "bad",
    [
        "changed_hold",
        "not_hold",
        "bus_loss",
        "orphan",
        "overlap",
        "wrong_retry",
        "outside_hold",
        "extra_field",
    ],
)
def test_refuses_unexplained_anonymous_writes(tmp_path, residual_draft, bad):
    archive, sidecar, rows = captured(tmp_path, residual_draft)
    if bad == "changed_hold":
        rows[2]["a_clamped"][next(iter(JOINTS))] += 0.25
    elif bad == "not_hold":
        rows[2]["flags"] = []
    elif bad == "bus_loss":
        rows[1]["read_error"] = "ConnectionError: lost bus"
    elif bad == "orphan":
        rows.pop(1)
    elif bad == "overlap":
        rows[2]["t_send_end"] = rows[3]["t_bus_read_end"]
    elif bad == "wrong_retry":
        rows[2]["read_retry_count"] = {"left": 3}
    elif bad == "outside_hold":
        rows[2]["t_send_start"] = rows[1]["t_bus_read_end"]
    else:
        rows[2]["extra_field"] = "unrecognized"
    sidecar.write_bytes(b"".join(canonical_json_line(r) for r in rows))
    archive.index["sessions"]["s-held"]["episodes"][0]["sidecar_sha256"] = sha256_hex(
        sidecar.read_bytes()
    )
    with pytest.raises(ValueError):
        archive.load()


@pytest.mark.parametrize("case", ["covered", "after_log", "wrong_state"])
def test_terminal_after_read_requires_transition_coverage_through_failure(
    tmp_path, residual_draft, case
):
    archive = Fixture(tmp_path, residual_draft, "AUTONOMOUS_SUPERVISED")
    folder = archive.directory / "s-held"
    sidecar = folder / "sidecar/rollout_000000.jsonl"
    log = folder / "transitions/rollout_000000.jsonl"
    end = json.loads(log.read_bytes().splitlines()[-1])["t_mono_ns"]
    rows = [json.loads(line) for line in sidecar.read_bytes().splitlines()]
    retry = {"left": 0, "right": 0}
    rows[-1].update(
        flags=["READ_FAIL"],
        q_follower=None,
        a_raw={},
        a_clamped={},
        t_send_start=None,
        t_send_end=None,
        read_retry_count=retry,
        read_error="ConnectionError: fixture read",
    )
    state = "PARKED" if case == "wrong_state" else "E_STOP_ACTIVE"
    rows.append(
        dict(
            kind="terminal_after_read",
            rollout_read={"phase": "rollout", "episode_index": 0, "tick": 2},
            selected_proposal={},
            release_error="ConnectionError: fixture readback",
            flags=[f"TORQUE_OFF_{state}", "TORQUE_RELEASE_UNCONFIRMED"],
            t_terminal_ns=end + 1 if case == "after_log" else end - 1,
            t_send_start=None,
            t_send_end=None,
            a_raw={},
            a_clamped={},
            clamped=[],
            read_retry_count=retry,
            release_retry_count=retry,
        )
    )
    sidecar.write_bytes(b"".join(canonical_json_line(row) for row in rows))
    archive.index["sessions"]["s-held"]["episodes"][0]["sidecar_sha256"] = sha256_hex(
        sidecar.read_bytes()
    )
    if case == "covered":
        assert archive.load().sessions[-1].episodes[0].rows[-1]["replay_state"] == "E_STOP_ACTIVE"
    else:
        with pytest.raises(ValueError, match="transition"):
            archive.load()
