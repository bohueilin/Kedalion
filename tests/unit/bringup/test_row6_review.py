"""Read-only F-03 diagnostics on a genuine scored row-6 archive with in-memory devices."""

import json
import shutil

import pytest

from kedalion.bringup.checks import p999_criterion
from kedalion.bringup.injection_logs import record_row
from kedalion.bringup.supervision import Supervisor, open_session
from kedalion.evidence.bundle import write_manifest, write_sha256sums
from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from kedalion.exit_criteria import ExitRecord, write_exit_record
from kedalion.lerobot_adapters.guarded_robot import GuardedRobot
from kedalion.lerobot_adapters.sidecar_robot import SidecarRobot
from kedalion.safety.liveness import LivenessMonitor
from kedalion.safety.machine import SupervisorMachine
from kedalion.safety.states import State
from tests.unit.bringup.test_guarded_supervision import CFG, GUARDS, LIMITS, LIVENESS, REPO, SLOT


@pytest.fixture
def archive(tmp_path, fake_bimanual, step_clock):
    root = tmp_path / "repo"
    for name in (
        "tools/verify_bundle.py",
        "configs/gates/promotion.yaml",
        "configs/safety/liveness.yaml",
        "configs/bringup/block1.yaml",
    ):
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO / name, root / name)
    for bus in ("follower_left", "follower_right"):
        write_exit_record(
            root,
            ExitRecord(
                criterion=p999_criterion(bus),
                threshold="TBD-measure",
                unit="ms",
                label="TBD-measure fixture",
                measured_value=1.0,
                run_id="sim",
                sha256sums_digest="a" * 64,
                verifier_exit_code=0,
            ),
        )
    work = tmp_path / "work"
    work.mkdir()
    side = work / "sidecar_hold_20260101T102030.jsonl"
    edges = work / "transitions_hold_20260101T102030.jsonl"
    machine = SupervisorMachine(log_path=edges, mono_ns=step_clock)
    open_session(machine, State.TELEOP_RECORD, GUARDS)
    writer = SidecarRobot(fake_bimanual, 30, 30, ["Present_Temperature"], clock=step_clock)
    writer.open_sidecar(side, "selftest", None)
    opened = [False]
    robot = GuardedRobot(
        writer,
        dict.fromkeys(fake_bimanual.positions, 3.0),
        supervisor=Supervisor(machine, CFG, LIMITS, LIVENESS),
        liveness=LivenessMonitor(LIVENESS),
        slot_ns=SLOT,
        clock=step_clock,
        estop_open=lambda: opened[0],
    )
    fake_bimanual.cameras["wrist_left"].latest_timestamp = step_clock.now / 1_000_000_000
    robot.get_observation()
    robot.send_action(dict(fake_bimanual.positions))
    assert machine.state is State.TELEOP_RECORD, [
        (e["to"], e["reason_code"]) for e in map(json.loads, edges.read_bytes().splitlines())
    ]
    fake_bimanual.obs_error = ConnectionError("no packets from fixture")
    for _ in range(LIVENESS.motor_absent_fault_ticks + 1):
        robot.get_observation()
        robot.send_action(dict(fake_bimanual.positions))
    assert machine.state is State.FAULT_LATCHED and len(fake_bimanual.sent) == 1
    opened[0] = True
    robot.check_estop()
    writer.close_sidecar()

    def seal(*, later=False):
        if later:
            fake_bimanual.obs_error = None
            follow = work / "sidecar_shutdown_20260101T102031.jsonl"
            writer.open_sidecar(follow, "shutdown", None)
            writer.get_observation()
            writer.send_action(dict(fake_bimanual.positions))
            writer.close_sidecar()
            partial = json.loads(follow.read_bytes())
            start = partial["t_send_end"] + 1
            partial.update(
                tick=1,
                t_loop_start=start,
                t_bus_read_start=start,
                t_bus_read_end=start + 1,
                t_send_start=start + 2,
                t_send_end=None,
                a_clamped={},
            )
            with follow.open("ab") as f:
                f.write(canonical_json_line(partial))
        bundle = tmp_path / "sealed"
        record_row(
            root,
            6,
            [side],
            bundle,
            transitions=[edges],
            session_dir=tmp_path / "sessions",
            session_id="aggregate",
            supervising_human="Fixture",
            run_id="record",
        )
        return bundle, sha256_hex((bundle / "SHA256SUMS").read_bytes())

    return seal


def test_reconstructs_host_timeline_from_actual_guarded_writer_and_row6_seal(archive):
    from kedalion.bringup.row6_review import examine

    bundle, digest = archive()
    out = examine(bundle, digest, 0)
    assert out["recorded_trial"]["missed"] is False, (
        out["recorded_trial"],
        out["accepted_edges_after_failure"],
    )
    assert out["first_failure"]["kind"] == "OBSERVATION_READ_ERROR"
    assert (
        out["first_failure"]["tick"] == 1 and out["last_returned_goal_before_failure"]["tick"] == 0
    )
    assert (
        out["completed_goal_calls_after_failure"] == []
        and out["partial_goal_markers_after_failure"] == []
    )
    assert [e["to"] for e in out["accepted_edges_after_failure"]] == [
        "HOLD",
        "FAULT_LATCHED",
        "E_STOP_ACTIVE",
    ]
    assert len(out["monitor_contact_open_edges"]) == 1
    assert out["physical_observations"] == dict.fromkeys(
        ("heartbeat_edges", "relay_drive", "distal_motor_power", "settling"), None
    )
    assert out["sources"]["primary_aliases"] == ["session_000_sidecar_hold_20260101T102030.jsonl"]
    assert out["coverage"]["keyed_observations"] == LIVENESS.motor_absent_fault_ticks + 2


def test_shutdown_sibling_reveals_completed_goal_and_unfinished_marker_separately(archive):
    from kedalion.bringup.row6_review import examine

    bundle, digest = archive(later=True)
    out = examine(bundle, digest, 0)
    assert (
        out["recorded_trial"]["missed"] and out["recorded_trial"]["goal_writes_after_failure"] == 2
    )
    assert [r["tick"] for r in out["completed_goal_calls_after_failure"]] == [0]
    assert [r["kind"] for r in out["partial_goal_markers_after_failure"]] == ["START_ONLY"]
    assert (
        out["completed_goal_calls_after_failure"][0]["file"]
        == "session_000_sidecar_shutdown_20260101T102031.jsonl"
    )


@pytest.mark.parametrize(
    "change", ["tamper", "wrong_pin", "wrong_trial", "unchained", "bad_summary", "primary_alias"]
)
def test_refuses_unverifiable_sources_or_inconsistent_identity(archive, change):
    from kedalion.bringup.row6_review import examine

    bundle, digest = archive()
    if change == "wrong_pin":
        digest = "0" * 64
    if change == "tamper":
        path = bundle / "transitions_000.jsonl"
        path.write_bytes(path.read_bytes() + b"\n")
    if change in ("unchained", "bad_summary", "primary_alias"):
        if change == "unchained":
            (bundle / "transitions_000.jsonl").write_bytes(
                canonical_json_line({"accepted": True, "to": "HOLD", "t_mono_ns": 13})
            )
        elif change == "bad_summary":
            path = bundle / "summary.json"
            s = json.loads(path.read_bytes())
            s["bus_loss_trials"][0]["deadline_tick"] += 1
            path.write_bytes(canonical_json_line(s))
        else:
            (bundle / "sidecar_000.jsonl").write_bytes(b"{}\n")
        write_manifest(bundle)
        write_sha256sums(bundle)
        digest = sha256_hex((bundle / "SHA256SUMS").read_bytes())
    with pytest.raises(ValueError):
        examine(bundle, digest, 12 if change == "wrong_trial" else 0)


def test_selected_injection_row_must_match_the_selected_summary(archive):
    from kedalion.bringup.row6_review import examine

    bundle, _ = archive()
    path = bundle / "injections.jsonl"
    row = json.loads(path.read_bytes())
    path.write_bytes(canonical_json_line(row | {"reaction": None}))
    write_manifest(bundle)
    write_sha256sums(bundle)
    with pytest.raises(ValueError, match="injection"):
        examine(bundle, sha256_hex((bundle / "SHA256SUMS").read_bytes()), 0)


@pytest.mark.parametrize(
    "change,expected",
    [
        ("timeout", "OBSERVATION_TIMEOUT"),
        ("register", "STATUS_REGISTER_ERROR"),
        ("telemetry", "TELEMETRY_REGISTER_ERROR"),
    ],
)
def test_failure_kind_preserves_which_observer_failed(archive, change, expected):
    from kedalion.bringup.row6_review import examine

    bundle, _ = archive()
    path = bundle / "sidecar_000.jsonl"
    rows = [json.loads(s) for s in path.read_bytes().splitlines()]
    if change == "timeout":
        rows[1]["read_error"] = "TimeoutError: camera frame too old"
    else:
        rows[1]["read_error"] = None
        if change == "register":
            rows[1]["status_byte"] = "ConnectionError: fixture"
        else:
            rows[1]["telemetry"] = {"Present_Current": "ConnectionError: fixture"}
    payload = b"".join(canonical_json_line(row) for row in rows)
    path.write_bytes(payload)
    (bundle / "session_000_sidecar_hold_20260101T102030.jsonl").write_bytes(payload)
    write_manifest(bundle)
    write_sha256sums(bundle)
    out = examine(bundle, sha256_hex((bundle / "SHA256SUMS").read_bytes()), 0)
    assert out["first_failure"]["kind"] == expected


def test_cli_emits_report_only_and_explicitly_refuses_a_foreign_seal(archive, capsys):
    from kedalion.bringup.row6_review import main

    bundle, digest = archive()
    capsys.readouterr()
    args = ["--bundle", str(bundle), "--trial", "0", "--sha256", digest]
    assert main(args) == 0 and json.loads(capsys.readouterr().out)["report_only"]
    assert main([*args[:-1], "a" * 64]) == 2 and "digest" in capsys.readouterr().err


def test_recorded_fault_tick_must_have_its_transition_in_the_same_read_window(archive):
    from kedalion.bringup.row6_review import examine

    bundle, _ = archive()
    path = bundle / "summary.json"
    summary = json.loads(path.read_bytes())
    summary["bus_loss_trials"][0]["fault_tick"] += 1
    path.write_bytes(canonical_json_line(summary))
    write_manifest(bundle)
    write_sha256sums(bundle)
    with pytest.raises(ValueError, match="reaction"):
        examine(bundle, sha256_hex((bundle / "SHA256SUMS").read_bytes()), 0)
