"""F-04 retrospective geometry from real sidecar and machine writers on software stand-ins."""

import itertools
import json
from types import SimpleNamespace

import pytest
import yaml

from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from kedalion.lerobot_adapters.sidecar_robot import SidecarRobot
from kedalion.safety.machine import ARMED_GUARDS, AT_REST_GUARDS, READY_GUARDS, SupervisorMachine
from kedalion.safety.states import Event, Owner
from kedalion.sim.model import MOTORS
from tests.sim.test_replay_residual_setup import calibrated as calibrated
from tests.sim.test_replay_residual_setup import identified as identified
from tests.sim.test_replay_residual_setup import planted as planted
from tests.sim.test_replay_residual_setup import root as root


def digest(p):
    return sha256_hex(p.read_bytes())


def setup_packet(root, s):
    config = root / "configs/sim/cage.yaml"
    cfg = yaml.safe_load(config.read_bytes())
    cfg["model"].update(right_base_offset_m=[0.42, 0.0, 0.0], right_base_yaw_rad=0.0)
    config.write_text(yaml.safe_dump(cfg))
    cal = root / "calibration/manifest.json"
    snap = {
        "calibration_manifest": {"sha256": digest(cal), "value": json.loads(cal.read_bytes())},
        "configs": {
            name: {"sha256": digest(root / name)}
            for name in ["configs/sim/cage.yaml", "configs/sim/joint_mapping.yaml"]
        },
    }
    packet = s / "provenance.json"
    packet.write_bytes(canonical_json_line({"session_id": s.name, "hardware_snapshot": snap}))
    return packet


def archives(s, name="park_000000.jsonl"):
    s.mkdir()
    side = s / "sidecar" / name
    td = s / "transitions"
    td.mkdir()
    trans = td / ("rollout_000000.jsonl" if "000000" in name else name.removeprefix("shutdown_"))
    clock = itertools.count(100).__next__
    machine = SupervisorMachine(log_path=trans, mono_ns=clock)
    guards = dict.fromkeys(READY_GUARDS | ARMED_GUARDS, True)
    for e in (Event.ARM, Event.ARM_AUTO, Event.START_AUTO):
        machine.fire(e, Owner.OPERATOR, guards)
    machine.fire(Event.CLASS_A_FAULT, Owner.SUPERVISOR, reason_code="ENABLE_RELEASED")
    q = {f"{side}_{m}.pos": 0.0 for side in ("left", "right") for m in MOTORS}
    goal = q | {"right_shoulder_pan.pos": 75.0}
    fake = SimpleNamespace(
        cameras={}, get_observation=lambda: dict(q), send_action=lambda a: dict(a)
    )
    recorder = SidecarRobot(fake, 30, 30, (), clock=clock)
    recorder.open_sidecar(side, "shutdown", None)
    recorder.get_observation()
    recorder.note(raw={}, flags=["HOLD_ENABLE_RELEASED"])
    recorder.send_action(q)
    machine.fire(Event.T_HOLD_60S, Owner.SUPERVISOR, reason_code="HOLD bound")
    recorder.get_observation()
    recorder.note(raw={}, flags=["PARK"])
    recorder.send_action(goal)
    recorder.get_observation()
    recorder.finish_without_action(["HOLD_READ_FAIL"])

    def dead():
        raise TimeoutError("fixture read")

    fake.get_observation = dead
    with pytest.raises(TimeoutError):
        recorder.get_observation()
    recorder.note(raw={}, flags=["HOLD_FRAME_STALE"])
    recorder.send_action(goal)
    machine.fire(Event.AT_REST, Owner.SUPERVISOR, dict.fromkeys(AT_REST_GUARDS, True))
    recorder.close_sidecar()
    return side, trans


def test_real_writer_preserves_two_independent_geometry_counts_and_cleanup_uncertainty(
    root, identified
):
    from kedalion.sim.park_diagnostic import analyse

    session = root / "s-test"
    side, log = archives(session)
    packet = setup_packet(root, session)
    result = analyse(root, session, side.name, digest(side), digest(log), packet, digest(packet))
    assert result["scope"] == "RETROSPECTIVE_SAMPLED_MODEL_GEOMETRY"
    assert result["inputs"]["transitions_name"] == "rollout_000000.jsonl"
    assert result["coverage"]["keyed_ticks"] == 4 and result["coverage"]["unkeyed_rows"] == 1
    assert result["coverage"]["measured_scored"] == 3 and result["coverage"]["goals_scored"] == 2
    assert result["coverage"]["unkeyed_completed_send_intervals"] == 1
    rows = result["rows"]
    assert rows[0]["measured"]["state_at_end"] == "HOLD"
    assert rows[1]["goal"]["state_at_end"] == "PARKING"
    assert set(rows[1]["measured"]["geometry"]["classes"]) == {
        "table_link",
        "table_jaw",
        "inter_arm",
        "gripper_gripper",
    }
    assert rows[1]["measured"]["geometry"] != rows[1]["goal"]["geometry"]
    assert (
        rows[2]["goal"]["status"] == "suppressed_read_fail"
        and rows[3]["measured"]["status"] == "read_failed"
    )
    assert rows[4]["goal"]["status"] == "unkeyed"
    assert any(e["to"] == "PARKED" and e["window"] == "after" for e in result["transition_events"])
    assert result["observed_physical_release"] is None
    assert result["setup"]["right_base_offset_m"] == [0.42, 0.0, 0.0]
    assert result["setup"]["units"]["left"]["calibration_sha256"]


@pytest.mark.parametrize(
    "name,log",
    [
        ("park_000000.jsonl", "rollout_000000.jsonl"),
        ("shutdown_000000.jsonl", "rollout_000000.jsonl"),
        ("shutdown_20261117T132430.jsonl", "20261117T132430.jsonl"),
    ],
)
def test_real_archive_pairing_and_empty_cleanup_explicit_unknown(tmp_path, name, log):
    from kedalion.sim.park_diagnostic import coverage_report, load_cleanup

    s = tmp_path / "s-test"
    side, t = archives(s, name)
    side.write_bytes(b"")
    data = load_cleanup(s, side.name, digest(side), digest(t))
    assert data["transitions_name"] == log
    result = coverage_report(data, lambda q: pytest.fail("empty archive scored a pose"))
    assert result["coverage"]["rows"] == 0 and result["coverage"]["goals_scored"] == 0
    assert result["transition_events"] and all(
        e["window"] == "unknown" for e in result["transition_events"]
    )
    assert result["observed_physical_release"] is None


@pytest.mark.parametrize(
    "bad",
    [
        "side-digest",
        "transition-digest",
        "foreign-phase",
        "other-episode",
        "redirect",
        "bad-chain",
        "wrong-filename",
    ],
)
def test_broken_sources_refuse(tmp_path, bad):
    from kedalion.sim.park_diagnostic import coverage_report, load_cleanup

    s = tmp_path / "s-test"
    side, log = archives(s)
    name = side.name
    if bad in ("foreign-phase", "other-episode"):
        rows = [json.loads(line) for line in side.read_bytes().splitlines()]
        rows[0]["phase" if bad == "foreign-phase" else "episode_index"] = (
            "episode" if bad == "foreign-phase" else 0
        )
        side.write_bytes(b"".join(canonical_json_line(r) for r in rows))
    if bad == "bad-chain":
        log.write_bytes(log.read_bytes().replace(b"ENABLE_RELEASED", b"ENABLE_DELETED"))
    if bad == "redirect":
        backup = side.with_suffix(".saved")
        side.rename(backup)
        side.symlink_to(backup)
    if bad == "wrong-filename":
        name = "rollout_000000.jsonl"
    with pytest.raises(ValueError):
        inputs = load_cleanup(
            s,
            name,
            "a" * 64 if bad == "side-digest" else digest(side),
            "a" * 64 if bad == "transition-digest" else digest(log),
        )
        coverage_report(inputs, lambda _: {})


def test_unstamped_or_incomplete_poses_are_not_filled(tmp_path):
    from kedalion.sim.park_diagnostic import coverage_report, load_cleanup

    s = tmp_path / "s-test"
    side, log = archives(s)
    rows = [json.loads(line) for line in side.read_bytes().splitlines()]
    del rows[0]["q_follower"]["right_gripper.pos"]
    rows[1]["t_send_end"] = None
    side.write_bytes(b"".join(canonical_json_line(r) for r in rows))
    report = coverage_report(
        load_cleanup(s, side.name, digest(side), digest(log)),
        lambda _: {"response": "OK", "classes": {}},
    )
    assert report["rows"][0]["measured"]["status"] == "incomplete_pose"
    assert report["rows"][1]["goal"]["status"] == "incomplete_send_interval"
    assert report["coverage"]["goals_scored"] == 1


def test_frozen_placement_and_session_provenance_required(root, identified):
    from kedalion.sim.park_diagnostic import analyse

    s = root / "s-test"
    side, log = archives(s)
    packet = setup_packet(root, s)

    def run():
        return analyse(root, s, side.name, digest(side), digest(log), packet, digest(packet))

    src = json.loads(packet.read_bytes())
    src["session_id"] = "other"
    packet.write_bytes(canonical_json_line(src))
    with pytest.raises(ValueError, match="session"):
        run()
    src["session_id"] = s.name
    config = root / "configs/sim/cage.yaml"
    cfg = yaml.safe_load(config.read_bytes())
    cfg["model"]["right_base_yaw_rad"] = "TBD-measure"
    config.write_text(yaml.safe_dump(cfg))
    packet.write_bytes(canonical_json_line(src))
    with pytest.raises(ValueError, match="config|snapshot"):
        run()
    src["hardware_snapshot"]["configs"]["configs/sim/cage.yaml"]["sha256"] = digest(config)
    packet.write_bytes(canonical_json_line(src))
    with pytest.raises(ValueError, match="base|TBD"):
        run()


def test_wrong_connection_clock_and_post_terminal_attribution_are_explicit(tmp_path):
    from kedalion.sim.park_diagnostic import coverage_report, load_cleanup

    s = tmp_path / "s-test"
    side, log = archives(s)
    rows = [json.loads(line) for line in side.read_bytes().splitlines()]
    # A real final AT_REST can occur before SidecarRobot completes the last PARK goal.
    end = json.loads(log.read_bytes().splitlines()[-1])["t_mono_ns"]
    r = rows[1].copy()
    r["tick"] = 0
    r.update(t_bus_read_start=end - 2, t_bus_read_end=end - 1, t_send_start=end, t_send_end=end + 1)
    side.write_bytes(canonical_json_line(r))

    def read():
        return coverage_report(
            load_cleanup(s, side.name, digest(side), digest(log)),
            lambda _: {"response": "OK", "classes": {}},
        )

    out = read()
    assert out["rows"][0]["goal"]["state_at_end"] == "PARKED"
    assert out["rows"][0]["goal"]["state_time_coverage"] == "after_last_logged_event"
    assert out["coverage"]["completed_goals_ending_in_logged_torque_off_state"] == 1
    assert out["observed_physical_release"] is None
    r.update(t_bus_read_start=1, t_bus_read_end=2, t_send_start=3, t_send_end=4)
    side.write_bytes(canonical_json_line(r))
    with pytest.raises(ValueError, match="predates"):
        read()
