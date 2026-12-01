"""Fault evidence must describe the real queue, including motion it fails to stop."""

import hashlib
import importlib
import importlib.util
import json
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def bench():
    name = "kedalion.sim.feed_fault_bench"
    assert importlib.util.find_spec(name) is not None, "production feed fault bench is missing"
    return importlib.import_module(name)


def test_control_uses_moving_production_queue_with_actual_blended_ancestry():
    case = bench().run_case(ROOT, "control", 24, 72)
    rows = case["trace"]
    assert [r["tick"] for r in rows if r["requested"]] == [0, 12, 24, 36, 48, 60]
    assert all(r["supervisor_state"] == "TELEOP_RECORD" for r in rows)
    assert rows[0]["proposal"] == {} and rows[0]["issue_outcome"] == "no_action"
    assert rows[13]["queue_depth"] == 23
    assert [s["source_tick"] for s in rows[13]["source_ancestry"]] == [0, 12]
    assert rows[13]["proposal"]["left_shoulder_pan.pos"] == pytest.approx(0.260168)
    assert rows[13]["applied"] == rows[13]["follower_after"]
    assert case["metrics"]["ticks_to_hold"] is None
    assert case["metrics"]["changed_target_ticks_after_onset"] == 48


def test_stopped_camera_uses_real_monitor_and_preserves_blind_motion():
    case = bench().run_case(ROOT, "camera_stopped", 24, 72)
    rows = case["trace"]
    assert rows[24]["liveness_reaction"] == "NONE"
    assert rows[25]["liveness_reaction"] == "SKIP_INFERENCE"
    assert rows[28]["liveness_reaction"] == "HOLD"
    assert case["metrics"]["ticks_to_hold"] == 4
    assert case["metrics"]["ticks_to_fault"] == 30
    assert case["metrics"]["changed_target_ticks_after_onset"] == 4
    assert all(r["applied"] == rows[27]["applied"] for r in rows[28:])
    assert rows[29]["proposal"] != rows[29]["applied"]
    assert rows[29]["issue_outcome"] == "held"


def test_absent_frame_faults_via_actual_nonfinite_camera_age():
    case = bench().run_case(ROOT, "frame_absent", 24, 72)
    assert case["trace"][24]["camera_age_s"] is None
    assert case["trace"][24]["liveness_reaction"] == "FAULT"
    assert case["metrics"]["ticks_to_fault"] == 0
    assert case["metrics"]["changed_target_ticks_after_onset"] == 0


def test_fresh_stamped_frozen_content_remains_visible_as_undetected():
    control = bench().run_case(ROOT, "control", 24, 72)
    frozen = bench().run_case(ROOT, "frozen_content", 24, 72)
    assert frozen["metrics"]["ticks_to_hold"] is None
    assert frozen["metrics"]["ticks_to_fault"] is None
    assert frozen["metrics"]["identical_hash_run_max_after_onset"] == 49
    assert frozen["metrics"]["changed_target_ticks_after_onset"] == 48
    assert [r["applied"] for r in frozen["trace"]] == [r["applied"] for r in control["trace"]]
    assert len({r["frame_hash"] for r in frozen["trace"][24:]}) == 1


@pytest.mark.parametrize("condition", ["policy_stall", "policy_death"])
def test_missing_policy_delivery_drains_queue_and_retains_deadline_bound(condition):
    case = bench().run_case(ROOT, condition, 24, 84)
    assert case["trace"][36]["proposal"]
    assert case["trace"][37]["proposal"] == {}
    assert case["metrics"]["ticks_to_hold"] == 15
    assert case["metrics"]["ticks_to_fault"] == 43
    assert case["metrics"]["changed_target_ticks_after_onset"] == 13
    assert case["trace"][39]["supervisor_state"] == "HOLD"
    assert case["trace"][67]["supervisor_state"] == "FAULT_LATCHED"


def test_refused_chunk_does_not_replace_existing_queue_or_move_held_target():
    case = bench().run_case(ROOT, "refused_chunk", 24, 72)
    row = case["trace"][25]
    assert row["refused"] and row["delivery"]["disposition"] == "refused"
    assert row["issue_outcome"] == "held"
    assert row["proposal"] != row["applied"]
    assert row["applied"] == case["trace"][24]["applied"]
    assert case["metrics"]["ticks_to_hold"] == 1


def test_trace_summarizer_uses_actual_issued_targets_not_requested_proposals():
    # Three hand-authored ticks: one +2 issued move, then a discarded +90 proposal.
    rows = []
    for tick, applied, proposal, state in [
        (0, 1.0, 1.0, "TELEOP_RECORD"),
        (1, 3.0, 3.0, "TELEOP_RECORD"),
        (2, 3.0, 90.0, "HOLD"),
    ]:
        rows.append(
            {
                "tick": tick,
                "applied": {"a": applied},
                "proposal": {"a": proposal},
                "follower_before": {"a": 1.0 if tick < 2 else 3.0},
                "follower_after": {"a": applied},
                "supervisor_state": state,
                "source_ancestry": [{"source_tick": 0, "horizon": tick, "commit_seq": 1}],
                "issue_outcome": "held" if tick == 2 else "sent",
                "identical_hash_run": 1,
            }
        )
    metrics = bench().summarize_trace(rows, 1)
    assert metrics["changed_target_ticks_after_onset"] == 1
    assert metrics["max_joint_excursion_after_onset"] == 2.0
    assert metrics["per_joint_total_travel_after_onset"] == {"a": 2.0}
    assert metrics["oldest_source_age_ticks_applied"] == 2
    assert metrics["oldest_source_age_ticks_moving"] == 1
    assert metrics["ticks_to_hold"] == 1


def test_run_rejects_unknown_fault_and_short_or_invalid_onset():
    module = bench()
    for condition, onset, ticks in [("typo", 24, 72), ("control", 0, 72), ("control", 24, 24)]:
        with pytest.raises(ValueError):
            module.run_case(ROOT, condition, onset, ticks)


@pytest.fixture(scope="module")
def matrix(tmp_path_factory):
    module = bench()
    out = tmp_path_factory.mktemp("fault-matrix") / "bench"
    report = module.run_bench(ROOT, out, ROOT / "docs/protocols/feed-fault-bench-v2.json")
    return out, report


def _rehash(out, name):
    manifest = json.loads((out / "manifest.json").read_text())
    manifest["sha256"][name] = hashlib.sha256((out / name).read_bytes()).hexdigest()
    (out / "manifest.json").write_text(json.dumps(manifest))


def test_full_matrix_retains_all_traces_and_reconstructs_every_case(matrix):
    module = bench()
    out, report = matrix
    assert report["scope"] == "SIMULATION_ONLY"
    assert len(report["cases"]) == 175
    assert {v["cases"] for v in report["conditions"].values()} == {25}
    checked = module.verify_bench(out)
    assert checked["cases"] == 175 and checked["ticks"] == 19600
    with pytest.raises(FileExistsError):
        module.run_bench(ROOT, out, ROOT / "docs/protocols/feed-fault-bench-v2.json")


def test_trace_byte_edit_is_rejected(matrix, tmp_path):
    import shutil

    original, report = matrix
    out = tmp_path / "copy"
    shutil.copytree(original, out)
    trace = out / report["cases"][0]["trace_path"]
    trace.write_text(trace.read_text().replace('"tick":0', '"tick":900', 1))
    with pytest.raises(ValueError, match="digest"):
        bench().verify_bench(out)


def test_verifier_requires_declared_source_snapshots_even_if_manifest_is_rewritten(
    matrix, tmp_path
):
    import shutil

    original, _ = matrix
    out = tmp_path / "copy"
    shutil.copytree(original, out)
    name = "inputs/src/kedalion/bringup/policy_feed.py"
    manifest = json.loads((out / "manifest.json").read_text())
    del manifest["sha256"][name]
    (out / name).unlink()
    (out / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="manifest coverage"):
        bench().verify_bench(out)


def test_rehashed_report_metric_must_reconstruct_from_retained_commands(matrix, tmp_path):
    import shutil

    original, _ = matrix
    out = tmp_path / "copy"
    shutil.copytree(original, out)
    report = json.loads((out / "report.json").read_text())
    report["cases"][0]["metrics"]["changed_target_ticks_after_onset"] = 0
    (out / "report.json").write_text(json.dumps(report))
    _rehash(out, "report.json")
    with pytest.raises(ValueError, match="metrics"):
        bench().verify_bench(out)


@pytest.mark.parametrize(
    "edit",
    [
        "condition",
        "fault_active",
        "diagnostic",
        "hash_run",
        "plant",
        "chunk",
        "ancestry",
        "camera_age",
        "monitor_age",
        "reaction",
        "contradictory_reaction",
        "wrong_reason",
        "worker_origin",
        "worker_end",
        "receipt_time",
        "missing_receipt",
        "stall_request",
        "clock",
        "injection",
    ],
)
def test_rehashed_trace_still_requires_identity_diagnostics_and_plant_contract(
    matrix, tmp_path, edit
):
    import shutil

    original, _ = matrix
    out = tmp_path / "copy"
    shutil.copytree(original, out)
    report = json.loads((out / "report.json").read_text())
    condition = "policy_stall" if edit == "stall_request" else "control"
    case = next(c for c in report["cases"] if c["condition"] == condition and c["onset_tick"] == 24)
    path = out / case["trace_path"]
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    row = rows[25]
    if edit == "camera_age":
        row["camera_age_s"] = -1
    elif edit == "monitor_age":
        row["monitor_camera_age_s"] = -123
    elif edit == "reaction":
        row["liveness_reaction"] = "UNRECOGNIZED"
    elif edit == "contradictory_reaction":
        row["liveness_reaction"] = "FAULT"
    elif edit == "wrong_reason":
        row["liveness_reasons"] = ["FRAME_STALE:wrist_left"]
    elif edit == "worker_origin":
        row["delivery"]["t_start_ns"] = 0
    elif edit == "worker_end":
        row["delivery"]["t_end_ns"] = row["delivery"]["t_start_ns"]
    elif edit == "receipt_time":
        row["delivery"]["t_taken_ns"] = -1
    elif edit == "missing_receipt":
        del row["delivery"]["t_taken_ns"]
    elif edit == "stall_request":
        assert rows[24]["requested"] is True
        rows[24]["requested"] = False  # dead link substituted for the enrolled live stall
    elif edit == "clock":
        row["clock_ns"] = -1
    elif edit == "injection":
        row["frame_hash"] = rows[24]["frame_hash"]
        row["identical_hash_run"] = rows[24]["identical_hash_run"] + 1
    elif edit == "condition":
        row["condition"] = "frozen_content"
    elif edit == "fault_active":
        row["fault_active"] = True
    elif edit == "diagnostic":
        del row["monitor_camera_age_s"]
    elif edit == "hash_run":
        row["identical_hash_run"] = 100
    elif edit == "plant":
        row["follower_before"]["left_shoulder_pan.pos"] += 1
    elif edit == "chunk":
        row["delivery"]["actions"][1]["left_shoulder_pan.pos"] += 0.5
    else:
        row["source_ancestry"][0]["commit_seq"] += 1
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    case["trace_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    # Keep published metrics untouched; validation must reject the changed source fields.
    (out / "report.json").write_text(json.dumps(report))
    _rehash(out, case["trace_path"])
    _rehash(out, "report.json")
    with pytest.raises(ValueError):
        bench().verify_bench(out)


def test_gripper_units_do_not_set_the_arm_degree_excursion():
    rows = []
    for tick in range(3):
        before = {
            "left_shoulder_pan.pos": float(max(0, tick - 1)),
            "left_gripper.pos": float(10 * max(0, tick - 1)),
        }
        after = {"left_shoulder_pan.pos": float(tick), "left_gripper.pos": float(10 * tick)}
        rows.append(
            {
                "tick": tick,
                "applied": after,
                "proposal": after,
                "follower_before": before,
                "follower_after": after,
                "supervisor_state": "TELEOP_RECORD",
                "source_ancestry": [],
                "issue_outcome": "sent",
                "identical_hash_run": 1,
            }
        )
    result = bench().summarize_trace(rows, 1)
    assert result["max_joint_excursion_after_onset"] == 2.0
    assert result["per_joint_excursion_after_onset"]["left_gripper.pos"] == 20.0


def test_control_capture_matches_direct_production_steps():
    module = bench()
    setup = module.make_session(ROOT, "control", 24)
    direct = []
    for _ in range(48):
        step = setup.feed.step(setup.robot)
        direct.append(
            (
                step.tick,
                dict(setup.side.last_tick["a_raw"]),
                dict(setup.side.last_tick["a_clamped"]),
            )
        )
        setup.clock.advance()
    recorded = module.run_case(ROOT, "control", 24, 48)
    assert direct == [(r["tick"], r["proposal"], r["applied"]) for r in recorded["trace"]]


@pytest.mark.parametrize("field,value", [("scope", "HARDWARE"), ("study_id", "unrelated")])
def test_rehashed_report_cannot_relabel_the_protocol(matrix, tmp_path, field, value):
    original, _ = matrix
    out = tmp_path / "copy"
    shutil.copytree(original, out)
    report = json.loads((out / "report.json").read_text())
    report[field] = value
    (out / "report.json").write_text(json.dumps(report))
    _rehash(out, "report.json")
    with pytest.raises(ValueError, match="report identity"):
        bench().verify_bench(out)


def test_bench_cannot_attribute_execution_to_a_different_checkout(tmp_path):
    other = tmp_path / "other"
    for relative in (*bench().CONFIG_PATHS, *bench().SOURCE_PATHS):
        path = other / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / relative, path)
    (other / "src/kedalion/bringup/policy_feed.py").write_text("# different source\n")
    with pytest.raises(ValueError, match="executing checkout"):
        bench().run_bench(other, tmp_path / "out", ROOT / "docs/protocols/feed-fault-bench-v2.json")


def test_current_monitor_writer_refuses_historical_protocol_before_output(tmp_path):
    out = tmp_path / "would-be-v1"
    with pytest.raises(ValueError, match="current|historical"):
        bench().run_bench(ROOT, out, ROOT / "docs/protocols/feed-fault-bench.json")
    assert not out.exists()
