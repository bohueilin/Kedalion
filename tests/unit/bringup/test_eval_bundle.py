import hashlib
import json
import shutil
from pathlib import Path

import pytest

from kedalion.bringup import eval_cli
from kedalion.bringup.eval_bundle import (
    aa_rows,
    rig_calibration_hash,
    rollout_rows,
    write_eval_bundle,
)
from kedalion.evidence.bundle import write_manifest, write_sha256sums
from kedalion.evidence.canonical import canonical_json_bytes
from kedalion.experiments.spec import ExperimentSpec, freeze, load_spec
from kedalion.gates.gate2_thresholds import DEFAULT_THRESHOLDS_PATH, Gate2Thresholds
from kedalion.gates.post_session import evaluate_post_session

REPO = Path(__file__).resolve().parents[3]
THRESHOLDS = Gate2Thresholds.from_yaml(REPO / DEFAULT_THRESHOLDS_PATH)
WEIGHTS = b"fixture checkpoint weights"  # stands in for a checkpoint's model.safetensors
CKPT = hashlib.sha256(WEIGHTS).hexdigest()
CKPT_PATH = "runs/a/checkpoints/last/pretrained_model"
ICS = [f"ic-{k:02d}" for k in range(20)]
TIMEOUT_S = 90.0  # fixture spec: median demo 30 s x timeout factor 3


@pytest.fixture
def root(tmp_path, monkeypatch, hw_packet):
    for rel in (
        "tools/verify_bundle.py",
        "configs/bringup/block1.yaml",
        "configs/gates/episode_qa.yaml",
        str(DEFAULT_THRESHOLDS_PATH),
    ):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, tmp_path / rel)
    (tmp_path / "calibration").mkdir()
    snapshot = {"kd_follower_left": "1" * 64, "kd_follower_right": "2" * 64}
    (tmp_path / "calibration/manifest.json").write_bytes(canonical_json_bytes(snapshot) + b"\n")
    hw_packet["authorization"]["checkpoint_digest"] = CKPT
    (tmp_path / "hw_session.json").write_text(json.dumps(hw_packet["authorization"]))
    (tmp_path / "provenance_fixture.json").write_text(json.dumps(hw_packet))
    (tmp_path / CKPT_PATH).mkdir(parents=True)
    (tmp_path / CKPT_PATH / "model.safetensors").write_bytes(WEIGHTS)
    monkeypatch.chdir(tmp_path)  # the launch plan's checkpoint paths are relative to the cwd
    monkeypatch.setattr(eval_cli, "arming_failures", lambda **guards: [])  # guards: Task 7.30
    return tmp_path


def drafted_ics(root, n=30, checkpoints=None, name="draft"):
    """The documented handoff: draw a draft plan into scratch evidence and copy its ICs."""
    scratch = root / "scratch" / name
    if not scratch.exists():
        ckpt = {"path": CKPT_PATH, "sha256": CKPT}
        draft = root / f"{name}-plan.json"
        draft.write_text(json.dumps(base_plan(checkpoints or [ckpt], n)))
        eval_cli.main(["schedule", "--plan", str(draft), "--evidence-dir", str(scratch)])
    slots = json.loads((scratch / "schedule.json").read_bytes())
    return [s["ic_id"] for s in slots if s["alias"] == "alias-a"]


def base_plan(checkpoints, n):
    return {
        "experiment_spec": "experiments/draft-not-frozen.json",
        "experiment_spec_sha256": "0" * 64,
        "condition": "ID",
        "task": "hand over the replica",
        "ic_ids": ICS,
        "n_per_alias": n,
        "schedule_seed": 11,
        "alias_seed": 12,
        "checkpoints": checkpoints,
        "repo_id": "local/rollout_stage_a",
        "dataset_root": "data/rollout_stage_a",
        "fps": 30,
        "episode_time_s": TIMEOUT_S,
        "criterion": "block1-08-stage-a-id" if len(checkpoints) == 1 else "block1-07-aa-floor",
    }


def schedule(root, name, checkpoints, n, spec=None, **changes):
    # Arming is stubbed; the launcher reads the frozen ExperimentSpec the plan names (Run 8 N5).
    if spec is None:
        digest = checkpoints[0]["sha256"]
        named = "stage-a-task1" if digest == CKPT else "stage-a-other"
        spec = frozen_spec(root, drafted_ics(root), checkpoint=digest, name=named)
    plan = base_plan(checkpoints, n) | {
        "experiment_spec": spec.relative_to(root).as_posix(),
        "experiment_spec_sha256": hashlib.sha256(spec.read_bytes()).hexdigest(),
    }
    (root / f"{name}.json").write_text(json.dumps(plan | changes))
    evidence = root / "archive" / name
    eval_cli.main(
        ["schedule", "--plan", str(root / f"{name}.json"), "--evidence-dir", str(evidence)]
    )
    return evidence, json.loads((evidence / "schedule.json").read_bytes())


def fake_rollout(session, temp_c=45, flags=()):
    """Stands in for the rollout driver: KedalionGuarded writes the slot's sidecar, exit 0."""

    def launch(command, log):
        path = eval_cli.next_rollout_sidecar(session)
        path.parent.mkdir(parents=True, exist_ok=True)
        ticks = [
            {"tick": 0, "telemetry": {"Present_Temperature": {"left/elbow_flex": temp_c}}},
            {"tick": 1, "telemetry": None, "flags": list(flags)},
        ]
        path.write_text("".join(json.dumps(t) + "\n" for t in ticks))
        source = next(
            p / "provenance_fixture.json"
            for p in session.parents
            if (p / "provenance_fixture.json").is_file()
        )
        shutil.copy(source, session / "provenance.json")
        return 0

    return launch


def slot_args(root, evidence, k, session):
    session.mkdir(parents=True, exist_ok=True)
    if not (session / "provenance.json").exists():
        shutil.copy(root / "provenance_fixture.json", session / "provenance.json")
    return eval_cli.argparse.Namespace(
        root=str(root),
        evidence_dir=str(evidence),
        slot=k,
        session_dir=str(session),
        session_id="sess-1",
        supervising_human="R. Roe",
        promotion_verdict_file=str(root / "promotion/verdict.json"),
        hw_session=str(root / "hw_session.json"),
    )


def run_all(root, evidence, slots, session, launch=None, exit_codes=None):
    for k in range(len(slots)):
        args = slot_args(root, evidence, k, session)
        assert eval_cli.run_slot(args, launch=launch or fake_rollout(session)) == (
            exit_codes or {}
        ).get(k, 0)


def test_run_slot_writes_the_per_rollout_record(root):
    evidence, slots = schedule(root, "stage-a-1", [{"path": CKPT_PATH, "sha256": CKPT}], 30)
    session = root / "sessions" / "sess-1"
    run_all(root, evidence, slots[:1], session, fake_rollout(session, 52, ["HOLD_READ_FAIL"]))
    record = json.loads((evidence / "rollouts/slot_000.json").read_bytes())
    assert (record["ic_id"], record["alias"], record["checkpoint_sha256"]) == (
        slots[0]["ic_id"],
        "alias-a",
        CKPT,
    )
    assert (record["sidecar"], record["max_motor_temp_c"]) == ("rollout_000000.jsonl", 52.0)
    assert record["hold_flags"] == ["HOLD_READ_FAIL"] and record["exit_code"] == 0
    assert record["calibration_hash"] == rig_calibration_hash(root)
    armed = json.loads((evidence / "logs/slot_000.armed.json").read_bytes())
    assert armed["session_id"] == "sess-1" and set(armed["guards"]) == eval_cli.LAUNCHER_GUARDS
    parked = fake_rollout(session, 45, ["PARK", "READ_FAIL", "NO_ACTION"])
    assert eval_cli.run_slot(slot_args(root, evidence, 1, session), launch=parked) == 0
    record = json.loads((evidence / "rollouts/slot_001.json").read_bytes())
    assert record["hold_flags"] == ["PARK", "READ_FAIL"]  # a parked slot is fault-terminated


def test_run_slot_refuses_weights_that_differ_from_the_sealed_digest(root, capsys):
    evidence, _ = schedule(root, "stage-a-1", [{"path": CKPT_PATH, "sha256": "d" * 64}], 30)
    launched = []
    args = slot_args(root, evidence, 0, root / "sessions" / "sess-1")
    assert eval_cli.run_slot(args, launch=lambda c, log: launched.append(c) or 0) == 2
    assert "NOT ARMED the sealed checkpoint" in capsys.readouterr().out  # path not printed
    assert launched == [] and not (evidence / "logs").exists()


def test_run_slot_refuses_a_slot_out_of_the_frozen_order(root, capsys):
    evidence, _ = schedule(root, "stage-a-1", [{"path": CKPT_PATH, "sha256": CKPT}], 30)
    session = root / "sessions" / "sess-1"
    launched = []
    skip = slot_args(root, evidence, 1, session)
    assert eval_cli.run_slot(skip, launch=lambda c, log: launched.append(c) or 0) == 2
    assert "NOT ARMED slot 001" in capsys.readouterr().out
    assert launched == [] and not (evidence / "logs").exists()
    assert eval_cli.run_slot(slot_args(root, evidence, 0, session), fake_rollout(session)) == 0
    again = slot_args(root, evidence, 0, session)
    assert eval_cli.run_slot(again, launch=lambda c, log: launched.append(c) or 0) == 2
    assert launched == []


def test_swapped_launcher_records_are_refused(root):
    blocks, ics = evaluated_blocks(root)
    spec = load_spec(frozen_spec(root, ics))
    rollouts = blocks["evidence_dir"] / "rollouts"
    first, second = rollouts / "slot_000.json", rollouts / "slot_001.json"
    a, b = json.loads(first.read_bytes()), json.loads(second.read_bytes())
    assert a["ic_id"] != b["ic_id"]
    first.write_bytes(canonical_json_bytes(b) + b"\n")
    second.write_bytes(canonical_json_bytes(a) + b"\n")
    with pytest.raises(ValueError, match="slot 000"):
        rollout_rows(blocks["evidence_dir"], blocks["grades_path"], spec)


def grades(root, name, slots, wins):
    path = root / f"{name}_grades.jsonl"
    rows = [
        {
            "order": s["order"],
            "alias": s["alias"],
            "success": s["order"] in wins,
            "intervened": False,
            "fault": False,
            "timed_out": False,
            "duration_s": 50.0,
            "grader": "g1",
        }
        for s in slots
    ]
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))
    return path


def frozen_spec(root, ics, checkpoint=CKPT, name="stage-a-task1", aa=None):
    draft = {
        "experiment_id": "stage-a-task1",
        "decision_owner": "AUTHOR_SELF_TEST",
        "question": "Fixture: does the checkpoint meet its preregistered ID rule?",
        "task": "task1-portafilter-replica",
        "variation_axis": "condition:ID",
        "conditions": [{"name": "ID", "schedule": ics}],
        "success_k_min": 21,
        "checkpoint_digest": checkpoint,
        "checkpoint_rule": "checkpoints/last at the preregistered step",
        "calibration_hash": rig_calibration_hash(root),
        "median_demo_s": 30.0,
        "timeout_factor": 3.0,
        "seeds": {"ic_order_seed": 11, "alias_seed": 12, "training_seeds": [1000]},
        "ic_template_digest": "3" * 64,
        "rubric_sha256": "4" * 64,
        "power_statement": "Fixture power statement.",
        "aa_floor_id": "fixture-aa",
        "blinding_statement": "single alias, blinded launcher",
        "gate_thresholds_digest": THRESHOLDS.digest(),
        "frozen_at_utc": "2026-01-01T00:00:00Z",
    }
    if aa is not None:
        draft["aa_schedule"] = aa
    path = root / "experiments" / f"{name}.json"
    freeze(ExperimentSpec.model_validate_json(canonical_json_bytes(draft)), path)
    return path


def evaluated_blocks(root, spec=None, rollout=fake_rollout, aa_exit_codes=None):
    """A/A block (one checkpoint, two aliases, 20 ICs) and Stage A (30 ID slots), graded."""
    session = root / "sessions" / "sess-1"
    ckpt = {"path": "runs/a/checkpoints/last/pretrained_model", "sha256": CKPT}
    aa, aa_slots = schedule(root, "aa-1", [ckpt, ckpt], 20, spec=spec)
    run_all(root, aa, aa_slots, session, rollout(session), aa_exit_codes)
    aa_wins = [s["order"] for s in aa_slots if s["alias"] == "alias-a"][:16]
    aa_wins += [s["order"] for s in aa_slots if s["alias"] == "alias-b"][:15]
    stage, slots = schedule(root, "stage-a-1", [ckpt], 30, spec=spec)
    run_all(root, stage, slots, session, rollout(session))
    return {
        "evidence_dir": stage,
        "grades_path": grades(root, "stage-a-1", slots, wins=set(range(27))),
        "aa_evidence_dir": aa,
        "aa_grades_path": grades(root, "aa-1", aa_slots, wins=set(aa_wins)),
    }, [s["ic_id"] for s in slots]


def test_rollout_and_aa_rows_follow_the_grades(root):
    blocks, ics = evaluated_blocks(root)
    spec = load_spec(frozen_spec(root, ics))
    rows = rollout_rows(blocks["evidence_dir"], blocks["grades_path"], spec)
    assert [row["episode_ix"] for row in rows] == list(range(30))
    assert sum(row["success"] for row in rows) == 27
    assert {row["checkpoint_digest"] for row in rows} == {CKPT}
    aa = aa_rows(blocks["aa_evidence_dir"], blocks["aa_grades_path"])
    assert {row["alias"] for row in aa} == {"AA_1", "AA_2"}
    assert sum(row["success"] for row in aa) == 16 + 15


def test_clean_27_of_30_run_gives_a_proven_post_session_bundle(root):
    blocks, ics = evaluated_blocks(root)
    spec = frozen_spec(root, ics)
    bundle = root / "bundle"
    verdict = write_eval_bundle(
        bundle, session_id="stage-a-1", spec_path=spec, thresholds=THRESHOLDS, **blocks
    )
    assert (verdict["verdict"], verdict["driving_finding"]) == ("PROVEN", "all_criteria_passed")
    fresh = evaluate_post_session(bundle, THRESHOLDS)
    assert fresh.to_json_dict() == json.loads((bundle / "verdict.json").read_bytes())
    stats = fresh.measurements["conditions"]["ID"]
    assert (stats["k"], stats["n"]) == (27, 30)
    assert fresh.measurements["aa_floor"]["status"] == "WITHIN_BAND"
    assert fresh.measurements["checkpoint_digest"] == CKPT
    for name in ("env.json", "hardware_snapshot.json", "trust.json"):
        assert (bundle / name).is_file()
    decision = json.loads((root / "bundle.decision.json").read_bytes())
    assert (
        decision["record"]["bundle_manifest_sha256"]
        == hashlib.sha256((bundle / "manifest.json").read_bytes()).hexdigest()
    )
    assert "27/30 ID rollouts" in decision["claim"]


def test_d03_summary_matches_bundle_for_ten_launcher_faults_graded_success(root, capsys):
    """Fake-device slots: ten launcher faults remove ten of the grader's 27 successes."""
    from kedalion.bringup.eval_bundle import main as bundle_main

    session = root / "sessions/sess-1"
    checkpoint = {"path": CKPT_PATH, "sha256": CKPT}
    aa, aa_slots = schedule(root, "aa-1", [checkpoint, checkpoint], 20)
    run_all(root, aa, aa_slots, session)
    aa_wins = {s["order"] for s in aa_slots if s["alias"] == "alias-a"}
    aa_wins = set(sorted(aa_wins)[:16]) | set(
        [s["order"] for s in aa_slots if s["alias"] == "alias-b"][:15]
    )
    aa_grades = grades(root, "aa-1", aa_slots, aa_wins)
    stage, slots = schedule(root, "stage-a-1", [checkpoint], 30)

    def faulted(command, log):
        fake_rollout(session, flags=["HOLD_READ_FAIL"])(command, log)
        return 1

    for slot in slots:
        fault = slot["order"] < 10
        launch = faulted if fault else fake_rollout(session)
        assert eval_cli.run_slot(slot_args(root, stage, slot["order"], session), launch) == int(
            fault
        )
    grade_file = grades(root, "stage-a-1", slots, set(range(27)))
    original_grades = grade_file.read_bytes()
    args = ["--evidence-dir", str(stage), "--grades", str(grade_file)]
    assert eval_cli.main(["seal-grades", *args, "--grader-id", "g1"]) == 0
    original_seal = (stage / "grades/g1.json").read_bytes()
    capsys.readouterr()
    assert eval_cli.main(["summarize", *args, "--run-id", "d03", "--root", str(root)]) == 0
    summary_output = capsys.readouterr().out
    archive = stage.parent / "stage-a-1-sealed"
    summary = json.loads((archive / "summary.json").read_bytes())["alias-a"]
    exit_record = json.loads((root / "exit/block1-08-stage-a-id.json").read_bytes())
    spec = frozen_spec(root, [s["ic_id"] for s in slots])
    bundle = root / "bundle-d03"
    assert (
        bundle_main(
            [
                "--session-id",
                "stage-a-1",
                "--spec",
                str(spec),
                *args,
                "--aa-evidence-dir",
                str(aa),
                "--aa-grades",
                str(aa_grades),
                "--bundle-dir",
                str(bundle),
                "--root",
                str(root),
            ]
        )
        == 1
    )
    verdict = json.loads((bundle / "verdict.json").read_bytes())
    stats = verdict["measurements"]["conditions"]["ID"]
    assert verdict["verdict"] == "NOT_PROVEN"
    assert {key: stats[key] for key in ("k", "n", "fault_terminated")} == {
        "k": 17,
        "n": 30,
        "fault_terminated": 10,
    }
    assert "alias-a: 17/30" in summary_output
    assert summary_output.strip().endswith("FAIL exit/block1-08-stage-a-id.json")
    assert {key: summary[key] for key in ("k", "n", "fault_terminated")} == {
        key: stats[key] for key in ("k", "n", "fault_terminated")
    }
    assert (exit_record["measured_value"], exit_record["outcome"]) == (17.0, "FAIL")
    assert grade_file.read_bytes() == original_grades
    assert (stage / "grades/g1.json").read_bytes() == original_seal
    assert json.loads((archive / "grades.json").read_bytes()) == [
        json.loads(line) for line in original_grades.splitlines()
    ]


@pytest.mark.parametrize("block", ["evidence_dir", "aa_evidence_dir"])
@pytest.mark.parametrize(
    "field,value",
    [
        ("session_id", "other-session"),
        ("checkpoint_digest", "d" * 64),
        ("task", "other-task"),
        ("ic_set", ["other-ic"]),
        ("supervising_human", "Other supervisor"),
        ("issued_at", "2098-01-01T00:00:00Z"),
        ("expires_at", "launch-start"),
    ],
)
def test_bundle_refuses_foreign_or_out_of_scope_provenance_before_mkdir(root, block, field, value):
    blocks, ics = evaluated_blocks(root)
    folder = blocks[block]
    packet_path = folder / "logs/slot_000.provenance.json"
    packet = json.loads(packet_path.read_bytes())
    if field == "session_id":
        packet[field] = value
    else:
        if value == "launch-start":
            value = json.loads((folder / "rollouts/slot_000.json").read_bytes())["started_at_utc"]
        packet["authorization"][field] = value
        # Matching copies are still invalid when the permission does not cover the actual slot.
        armed_path = folder / "logs/slot_000.armed.json"
        armed = json.loads(armed_path.read_bytes())
        armed["authorization"][field] = value
        armed_path.write_text(json.dumps(armed))
    packet_path.write_text(json.dumps(packet))
    bundle = root / "refused-provenance"
    with pytest.raises(ValueError, match="provenance"):
        write_eval_bundle(
            bundle,
            session_id="stage-a-1",
            spec_path=frozen_spec(root, ics),
            thresholds=THRESHOLDS,
            **blocks,
        )
    assert not bundle.exists()


def test_bundle_accepts_authorization_valid_at_launch_after_it_expires(root):
    blocks, ics = evaluated_blocks(root)
    for key in ("evidence_dir", "aa_evidence_dir"):
        folder = blocks[key]
        for record_path in (folder / "rollouts").glob("slot_*.json"):
            record = json.loads(record_path.read_bytes())
            record["started_at_utc"] = "2026-01-02T00:00:00Z"
            record_path.write_text(json.dumps(record))
            for suffix in ("provenance", "armed"):
                path = folder / "logs" / f"{record_path.stem}.{suffix}.json"
                packet = json.loads(path.read_bytes())
                packet["authorization"]["expires_at"] = "2026-01-03T00:00:00Z"
                path.write_text(json.dumps(packet))
    verdict = write_eval_bundle(
        root / "historical-bundle",
        session_id="stage-a-1",
        spec_path=frozen_spec(root, ics),
        thresholds=THRESHOLDS,
        **blocks,
    )
    assert verdict["verdict"] == "PROVEN"


def test_tampered_incomplete_or_foreign_checkpoint_bundle_is_invalid_evidence(root):
    blocks, ics = evaluated_blocks(root)
    bundle = root / "bundle"
    write_eval_bundle(
        bundle,
        session_id="stage-a-1",
        spec_path=frozen_spec(root, ics),
        thresholds=THRESHOLDS,
        **blocks,
    )
    incomplete = shutil.copytree(bundle, root / "incomplete")
    rollouts = bundle / "rollouts.jsonl"
    rollouts.write_bytes(rollouts.read_bytes().replace(b'"success":false', b'"success":true', 1))
    (incomplete / "aa_block.jsonl").unlink()
    write_manifest(incomplete)
    write_sha256sums(incomplete)
    foreign = root / "foreign"
    other_spec = frozen_spec(root, ics, checkpoint="f" * 64, name="other")
    write_eval_bundle(
        foreign, session_id="stage-a-1", spec_path=other_spec, thresholds=THRESHOLDS, **blocks
    )
    expected = {
        bundle: "evidence.integrity",
        incomplete: "evidence.topology",
        foreign: "rollouts.checkpoint",
    }
    for path, finding in expected.items():
        result = evaluate_post_session(path, THRESHOLDS)
        assert (result.verdict, result.driving_finding) == ("INVALID_EVIDENCE", finding)


def test_missing_grade_and_inconsistent_timeout_are_refused(root):
    blocks, ics = evaluated_blocks(root)
    spec = frozen_spec(root, ics)
    lines = blocks["grades_path"].read_text().splitlines()
    blocks["grades_path"].write_text("\n".join(lines[1:]) + "\n")
    with pytest.raises(ValueError, match="launcher record or grade missing"):
        write_eval_bundle(
            root / "b1", session_id="s", spec_path=spec, thresholds=THRESHOLDS, **blocks
        )
    late = json.loads(lines[0]) | {"duration_s": TIMEOUT_S + 1.0}
    blocks["grades_path"].write_text("\n".join([json.dumps(late), *lines[1:]]) + "\n")
    with pytest.raises(ValueError, match="timed_out disagrees"):
        write_eval_bundle(
            root / "b2", session_id="s", spec_path=spec, thresholds=THRESHOLDS, **blocks
        )
    assert not (root / "b1").exists() and not (root / "b2").exists()


def test_grade_seals_are_hashed_in_and_a_post_unblinding_seal_is_refused(root):
    # F-06: per-grader seals and the unblinding record become bundle inputs; a seal planted
    # after unblinding (not bound by it) refuses the bundle before its directory exists.
    from kedalion.bringup.grade_seal import GRADES_DIR, UNBLINDING, record_unblinding, seal_grades

    blocks, ics = evaluated_blocks(root)
    spec = frozen_spec(root, ics)
    stage = blocks["evidence_dir"]
    rows = [json.loads(line) for line in blocks["grades_path"].read_text().splitlines()]
    seal_grades(stage, "grader-a", rows, sealed_at_utc="2026-11-17T10:00:00Z")
    record_unblinding(stage, at_utc="2026-11-17T11:00:00Z")
    write_eval_bundle(root / "b1", session_id="s", spec_path=spec, thresholds=THRESHOLDS, **blocks)
    steps = (root / "b1" / "steps.jsonl").read_text()
    assert f"{GRADES_DIR}/grader-a.json" in steps and UNBLINDING in steps
    late = json.loads((stage / GRADES_DIR / "grader-a.json").read_bytes()) | {
        "grader_id": "grader-b"
    }
    (stage / GRADES_DIR / "grader-b.json").write_text(json.dumps(late))
    with pytest.raises(ValueError, match="grade seals"):
        write_eval_bundle(
            root / "b2", session_id="s", spec_path=spec, thresholds=THRESHOLDS, **blocks
        )
    assert not (root / "b2").exists()


@pytest.mark.parametrize("change", ["mixture", "duration"])
def test_bundle_refuses_reconciled_grades_matching_no_single_seal(root, change):
    # Run 8 N2: two disagreeing graders; the reconciled row takes success from one and
    # intervened from the other (a record neither sealed), or alters the sealed duration.
    from kedalion.bringup.grade_seal import record_unblinding, seal_grades

    blocks, ics = evaluated_blocks(root)
    spec = frozen_spec(root, ics)
    stage = blocks["evidence_dir"]
    rows = [json.loads(line) for line in blocks["grades_path"].read_text().splitlines()]
    first = [dict(row) for row in rows]
    first[0] |= {"success": True, "intervened": True}
    second = [dict(row) for row in rows]
    second[0] |= {"success": False, "intervened": False}
    seal_grades(stage, "grader-a", first, sealed_at_utc="2026-11-17T10:00:00Z")
    seal_grades(stage, "grader-b", second, sealed_at_utc="2026-11-17T10:00:00Z")
    record_unblinding(stage, at_utc="2026-11-17T11:00:00Z")
    reconciled = [dict(row) for row in second]
    if change == "mixture":
        reconciled[0] |= {"success": True}
    else:
        reconciled[0] |= {"duration_s": 20.0}  # within the timeout, so timed_out stays false
    blocks["grades_path"].write_text("".join(json.dumps(row) + "\n" for row in reconciled))
    with pytest.raises(ValueError, match="no single sealed grade"):
        write_eval_bundle(
            root / "b1", session_id="s", spec_path=spec, thresholds=THRESHOLDS, **blocks
        )
    assert not (root / "b1").exists()


def test_rollout_timing_is_reported_per_tick_class_and_replayable_from_the_bundle(root):
    # F-05: report-only latency per tick class from the rollout's own sidecar; no gate reads it.
    from kedalion.bringup.eval_bundle import rollout_record
    from kedalion.stats import percentile_nearest_rank

    sidecar = root / "session/sidecar/rollout_000000.jsonl"
    sidecar.parent.mkdir(parents=True)
    temps = {"Present_Temperature": {"left/elbow_flex": 40}}

    def tick(k, ms, refill, telemetry):
        row = {"tick": k, "t_loop_start": k * 33_000_000, "telemetry": telemetry, "flags": []}
        row |= {} if ms is None else {"t_send_end": k * 33_000_000 + ms * 1_000_000}
        return row | ({} if refill is None else {"refill_requested": refill})

    ticks = [tick(0, 9, True, temps), tick(1, 4, False, None), tick(2, 5, False, None)]
    ticks += [tick(3, 7, True, None), tick(4, 6, False, temps), tick(5, None, False, None)]
    ticks += [tick(6, 3, None, None)]  # a legacy tick without the refill mark
    sidecar.write_text("".join(json.dumps(t) + "\n" for t in ticks))
    slot = {"order": 0, "bundle": 0, "ic_id": "ic-00", "alias": "alias-a"}
    timing = rollout_record(root, slot, CKPT, "s", "2026-01-01T00:00:00Z", 0, sidecar)["timing"]
    assert timing["report_only"] is True and timing["ticks"] == 7
    assert timing["unknown"] == {"no_refill_mark": 1, "no_telemetry_field": 0, "no_timing": 1}
    classes = timing["classes"]
    assert {c: classes[c]["latency_ns"] for c in classes} == {
        "plain": [4_000_000, 5_000_000],
        "refill": [7_000_000],
        "telemetry": [6_000_000],
        "both": [9_000_000],
    }
    assert (classes["plain"]["p50_ms"], classes["plain"]["p99_ms"]) == (4.0, 5.0)
    assert sum(c["n"] for c in classes.values()) + sum(timing["unknown"].values()) == 7

    blocks, ics = evaluated_blocks(root)
    path = blocks["evidence_dir"] / "rollouts/slot_000.json"
    saved = json.loads(path.read_bytes())
    # Run 8 N6: timing from another sidecar is accepted only as a legacy (pre-N6) cached
    # report, i.e. a record without the retained observations that would expose it as stale.
    legacy = {k: v for k, v in saved.items() if k not in ("timing_observations", "timing_source")}
    path.write_text(json.dumps(legacy | {"timing": timing}))
    bundle = root / "timing-bundle"
    verdict = write_eval_bundle(
        bundle,
        session_id="stage-a-1",
        spec_path=frozen_spec(root, ics),
        thresholds=THRESHOLDS,
        **blocks,
    )
    assert verdict["verdict"] == "PROVEN"  # reporting does not alter G3's rule
    rows = [json.loads(line) for line in (bundle / "rollout_timing.jsonl").read_text().splitlines()]
    first = next(r for r in rows if (r["block"], r["order"]) == ("evaluation", 0))
    assert first["sidecar_sha256"] == saved["sidecar_sha256"]
    assert (first["timing_source"], first["timing_observations"]) == ("LEGACY_CACHED", None)
    from kedalion.bringup.eval_bundle import verify_bundle_timing

    assert verify_bundle_timing(bundle) | {"failures": []} == {
        "rederived": 69,
        "legacy_cached": 1,
        "absent": 0,
        "failures": [],
    }
    for name, cls in first["timing"]["classes"].items():  # a verifier rederives the tails
        assert cls["p99_ms"] == percentile_nearest_rank(cls["latency_ns"], 0.99) / 1e6, name
    others = [r for r in rows if r is not first]
    assert others and all(r["timing"]["classes"]["both"]["p99_ms"] is None for r in others)
    assert "rollout_timing.jsonl" in (bundle / "SHA256SUMS").read_text()  # sealed with the rest


def timed_rollout(session):
    """fake_rollout whose sidecar carries the tick timing, refill marks and telemetry fields."""
    base = fake_rollout(session)

    def launch(command, log):
        path = eval_cli.next_rollout_sidecar(session)
        code = base(command, log)
        temps = {"Present_Temperature": {"left/elbow_flex": 45}}
        ticks = [  # classes: both, plain, telemetry
            {"tick": 0, "t_loop_start": 0, "t_send_end": 9_000_000, "telemetry": temps},
            {"tick": 1, "t_loop_start": 33_000_000, "t_send_end": 37_000_000, "telemetry": None},
            {"tick": 2, "t_loop_start": 66_000_000, "t_send_end": 72_000_000, "telemetry": temps},
        ]
        for tick, refill in zip(ticks, (True, False, False), strict=True):
            tick |= {"refill_requested": refill, "flags": []}
        path.write_text("".join(json.dumps(t) + "\n" for t in ticks))
        return code

    return launch


def timing_rows(bundle):
    return [json.loads(line) for line in (bundle / "rollout_timing.jsonl").read_text().splitlines()]


def test_timing_without_new_markers_replays_old_report_and_counts_unknowns():
    from kedalion.bringup.eval_bundle import rollout_timing, timing_failures, timing_observations

    old = {"t_loop_start": 1, "t_send_end": 8, "refill_requested": False, "telemetry": None}
    ticks = [old, old | {"chunk_arrived": False}, old | {"poll_attempted": True}, {}]
    report = rollout_timing(ticks)
    assert report["arrival"]["unknown"] == {"no_arrival_mark": 2, "no_poll_mark": 1, "no_timing": 1}
    assert sum(v["n"] for v in report["arrival"]["classes"].values()) == 0
    assert report == rollout_timing(timing_observations(ticks))

    # N6 observed rows and cached bytes predate the arrival view.
    n6_report = rollout_timing([old])
    del n6_report["arrival"]
    record = {
        "timing_source": "OBSERVED",
        "timing_observations": timing_observations([old]),
        "timing": n6_report,
    }
    assert timing_failures(record) == []
    record["timing_observations"][0].update(chunk_arrived=True, poll_attempted=False)
    assert timing_failures(record)  # a marked stream cannot omit the new report


def test_cached_timing_is_rederived_from_its_retained_observations(root):
    # Run 8 N6: the launcher retains the minimal per-tick observations it classified, so the
    # bundle and a standalone verifier recompute classes, denominators and tails from them.
    from kedalion.bringup.eval_bundle import rollout_timing, timing_failures, verify_bundle_timing

    blocks, ics = evaluated_blocks(root, rollout=timed_rollout)
    record = json.loads((blocks["evidence_dir"] / "rollouts/slot_000.json").read_bytes())
    assert record["timing_source"] == "OBSERVED" and len(record["timing_observations"]) == 3
    assert record["timing"] == rollout_timing(record["timing_observations"])
    assert {c: v["n"] for c, v in record["timing"]["classes"].items()} == {
        "plain": 1,
        "refill": 0,
        "telemetry": 1,
        "both": 1,
    }
    sidecar = root / "sessions/sess-1/sidecar" / record["sidecar"]
    assert timing_failures(record, sidecar.read_bytes()) == []
    # The same session sidecar with one refill mark changed is not the sidecar the record names.
    changed = sidecar.read_bytes().replace(
        b'"refill_requested": false', b'"refill_requested": true'
    )
    assert any("sidecar" in failure for failure in timing_failures(record, changed))
    # A record whose digest was copied from those bytes still keeps the old refill mark.
    copied = record | {"sidecar_sha256": hashlib.sha256(changed).hexdigest()}
    assert timing_failures(copied, changed) == [
        "retained timing observations differ from the named sidecar"
    ]
    write_eval_bundle(
        root / "staging",
        session_id="stage-a-1",
        spec_path=frozen_spec(root, ics),
        thresholds=THRESHOLDS,
        **blocks,
    )
    bundle = shutil.move(root / "staging", root / "moved")
    for folder in ("archive", "sessions"):
        shutil.rmtree(root / folder)
    report = verify_bundle_timing(bundle)
    assert report == {"rederived": 70, "legacy_cached": 0, "absent": 0, "failures": []}
    rows = timing_rows(bundle)
    assert {row["timing_source"] for row in rows} == {"OBSERVED"}
    rows[0]["timing"]["classes"]["plain"]["p99_ms"] = 1.0  # a cached tail no longer derived
    (bundle / "rollout_timing.jsonl").write_bytes(
        b"".join(canonical_json_bytes(row) + b"\n" for row in rows)
    )
    assert len(verify_bundle_timing(bundle)["failures"]) == 1


@pytest.mark.parametrize("change", ["stale_timing", "refill_mark", "missing_telemetry_tick"])
def test_bundle_refuses_cached_timing_its_observations_do_not_give(root, change):
    # Run 8 N6: a launcher record whose cached timing differs from a recomputation over its
    # own retained observations is refused before the bundle directory exists.
    blocks, ics = evaluated_blocks(root, rollout=timed_rollout)
    path = blocks["evidence_dir"] / "rollouts/slot_000.json"
    record = json.loads(path.read_bytes())
    if change == "stale_timing":  # the cached p99 of another stream
        record["timing"]["classes"]["plain"]["p99_ms"] = 1.0
    elif change == "refill_mark":
        record["timing_observations"][1]["refill_requested"] = True
    else:
        del record["timing_observations"][2]
    path.write_bytes(canonical_json_bytes(record) + b"\n")
    bundle = root / "refused-timing"
    with pytest.raises(ValueError, match="timing"):
        write_eval_bundle(
            bundle,
            session_id="stage-a-1",
            spec_path=frozen_spec(root, ics),
            thresholds=THRESHOLDS,
            **blocks,
        )
    assert not bundle.exists()


@pytest.mark.parametrize("which", ["evaluation", "aa"])
def test_writer_checks_observations_against_named_slot_sidecar(root, which):
    blocks, ics = evaluated_blocks(root, rollout=timed_rollout)
    evidence = blocks["evidence_dir" if which == "evaluation" else "aa_evidence_dir"]
    path = evidence / "rollouts/slot_000.json"
    record = json.loads(path.read_bytes())
    source = root / "sessions" / record["session_id"] / "sidecar" / record["sidecar"]
    changed = source.read_bytes().replace(b'"refill_requested": false', b'"refill_requested": true')
    assert changed != source.read_bytes()
    source.write_bytes(changed)
    record["sidecar_sha256"] = hashlib.sha256(changed).hexdigest()
    path.write_bytes(canonical_json_bytes(record))
    bundle = root / "refused"
    with pytest.raises(ValueError, match=which + "/slot_000.*observations differ"):
        write_eval_bundle(
            bundle,
            session_id="run-id",
            spec_path=frozen_spec(root, ics),
            thresholds=THRESHOLDS,
            **blocks,
        )
    assert not bundle.exists()


@pytest.mark.parametrize("field", ["sidecar", "session_id"])
def test_timing_source_name_must_stay_in_its_session(root, field):
    blocks, ics = evaluated_blocks(root)
    path = blocks["evidence_dir"] / "rollouts/slot_000.json"
    record = json.loads(path.read_bytes())
    record[field] = "../" + record[field]
    path.write_bytes(canonical_json_bytes(record))
    with pytest.raises(ValueError, match="timing.*source"):
        write_eval_bundle(
            root / "bad",
            session_id="s",
            spec_path=frozen_spec(root, ics),
            thresholds=THRESHOLDS,
            **blocks,
        )
    assert not (root / "bad").exists()


def test_assembly_uses_explicit_sessions_archive_and_refuses_missing_observed_source(root, capsys):
    from kedalion.bringup import eval_bundle

    blocks, ics = evaluated_blocks(root, rollout=timed_rollout)
    sessions = (root / "sessions").rename(root / "relocated-sessions")
    argv = [
        "--session-id",
        "eval-result",
        "--spec",
        str(frozen_spec(root, ics)),
        "--evidence-dir",
        str(blocks["evidence_dir"]),
        "--grades",
        str(blocks["grades_path"]),
        "--aa-evidence-dir",
        str(blocks["aa_evidence_dir"]),
        "--aa-grades",
        str(blocks["aa_grades_path"]),
        "--sessions-dir",
        str(sessions),
    ]
    assert eval_bundle.main([*argv, "--bundle-dir", str(root / "ok")]) == 0
    from kedalion.bringup.execution_bundle import verify_execution_bundle

    status = verify_execution_bundle(root / "ok")["status"]
    assert f"execution status: {status}" in capsys.readouterr().out
    rec = json.loads((blocks["aa_evidence_dir"] / "rollouts/slot_000.json").read_bytes())
    (sessions / rec["session_id"] / "sidecar" / rec["sidecar"]).unlink()
    assert eval_bundle.main([*argv, "--bundle-dir", str(root / "refused")]) == 2
    assert not (root / "refused").exists()


def test_slot_clamp_metrics_and_transition_digest_reach_bundle(root):
    from kedalion.bringup.eval_bundle import rollout_record

    session = root / "session"
    sidecar = session / "sidecar/rollout_000000.jsonl"
    sidecar.parent.mkdir(parents=True)
    stream = {"a_raw": {"joint.pos": 1}, "t_send_end": 3}
    ticks = [stream | {"flags": flags} for flags in (["SLEW_CLAMP"], [], [], [])]
    ticks += [stream | {"flags": ["PARK"]}, stream | {"flags": ["HOLD_TEST"]}]
    sidecar.write_text("".join(json.dumps(t) + "\n" for t in ticks))
    transitions = session / "transitions" / sidecar.name
    transitions.parent.mkdir()
    transitions.write_text(
        "".join(
            json.dumps(t) + "\n"
            for t in (
                {"event": "CLAMP_COUNTER", "accepted": True},
                {"event": "CLAMP_COUNTER", "accepted": False},
                {"event": "RESUME", "accepted": True},
            )
        )
    )
    slot = {"order": 0, "bundle": 0, "ic_id": "ic-00", "alias": "alias-a"}
    record = rollout_record(
        root,
        slot,
        CKPT,
        "s",
        "2026-01-01T00:00:00Z",
        0,
        sidecar,
        transition_capture={
            "status": "observed",
            "path": f"transitions/{sidecar.name}",
            "sha256": hashlib.sha256(transitions.read_bytes()).hexdigest(),
        },
    )
    assert record["clamp_rate"] == 0.25
    assert record["clamped"] is True
    assert record["soft_clamp_warnings"] == 1
    assert record["transitions_sha256"] == hashlib.sha256(transitions.read_bytes()).hexdigest()

    blocks, ics = evaluated_blocks(root)
    path = blocks["evidence_dir"] / "rollouts/slot_000.json"
    saved = json.loads(path.read_bytes())
    for key in (
        "clamp_rate",
        "clamped",
        "soft_clamp_warnings",
        "transitions",
        "transitions_sha256",
    ):
        saved[key] = record[key]
    path.write_text(json.dumps(saved))
    bundle = root / "metrics-bundle"
    verdict = write_eval_bundle(
        bundle,
        session_id="stage-a-1",
        spec_path=frozen_spec(root, ics),
        thresholds=THRESHOLDS,
        **blocks,
    )
    assert verdict["verdict"] == "PROVEN"  # reporting does not alter G3's rule
    first = json.loads((bundle / "rollouts.jsonl").read_text().splitlines()[0])
    assert (first["clamp_rate"], first["clamped"], first["soft_clamp_warnings"]) == (0.25, True, 1)
    steps = [json.loads(line) for line in (bundle / "steps.jsonl").read_text().splitlines()]
    assert any(step.get("sha256") == record["transitions_sha256"] for step in steps)


def portable_sealed_bundle(root):
    """Run 8 N3: both blocks sealed by one grader, bundled, moved, sources removed."""
    from kedalion.bringup.grade_seal import record_unblinding, seal_grades

    blocks, ics = evaluated_blocks(root)
    for folder, grades_path in (
        (blocks["evidence_dir"], blocks["grades_path"]),
        (blocks["aa_evidence_dir"], blocks["aa_grades_path"]),
    ):
        rows = [json.loads(line) for line in grades_path.read_text().splitlines()]
        seal_grades(folder, "grader-a", rows, sealed_at_utc="2026-11-17T10:00:00Z")
        digest = hashlib.sha256(grades_path.read_bytes()).hexdigest()
        record_unblinding(folder, at_utc="2026-11-17T11:00:00Z", reconciled_grades_sha256=digest)
    spec = frozen_spec(root, ics)
    write_eval_bundle(
        root / "staging", session_id="stage-a-1", spec_path=spec, thresholds=THRESHOLDS, **blocks
    )
    moved = Path(shutil.move(root / "staging", root / "elsewhere" / "moved"))
    for source in (root / "archive", root / "sessions"):
        shutil.rmtree(source)
    blocks["grades_path"].unlink()
    blocks["aa_grades_path"].unlink()
    return moved


def reseal(bundle):
    """A writer recomputes every local digest after an edit (no authenticity is claimed)."""
    from kedalion.evidence.trace import CHAIN_FIELDS, write_chain

    path = bundle / "steps.jsonl"
    steps = [json.loads(line) for line in path.read_text().splitlines()]
    payloads = []
    for step in steps:
        step = {key: value for key, value in step.items() if key not in CHAIN_FIELDS}
        retained = bundle / step.get("retained", "\n")
        if "retained" in step and retained.is_file():
            step["sha256"] = hashlib.sha256(retained.read_bytes()).hexdigest()
        payloads.append(step)
    path.unlink()
    write_chain(path, payloads)
    (bundle / "verdict.json").unlink()
    write_manifest(bundle)
    write_sha256sums(bundle)


def test_portable_bundle_retains_and_reverifies_the_grading_proof(root, capsys):
    from kedalion.bringup.grade_seal import verify_grade_seals
    from kedalion.cli import main as kedalion_main

    bundle = portable_sealed_bundle(root)
    assert not (root / "archive").exists()
    for block in ("evaluation", "aa"):
        folder = bundle / "grading" / block
        for name in ("schedule.json", "grades.jsonl", "grades/grader-a.json", "unblinding.json"):
            assert (folder / name).is_file(), (block, name)
        assert verify_grade_seals(folder, folder / "grades.jsonl").status == "SEALED"
    steps = [json.loads(line) for line in (bundle / "steps.jsonl").read_text().splitlines()]
    retained = {step["retained"]: step["sha256"] for step in steps if "retained" in step}
    assert (
        retained["grading/evaluation/grades/grader-a.json"]
        == hashlib.sha256(
            (bundle / "grading/evaluation/grades/grader-a.json").read_bytes()
        ).hexdigest()
    )
    result = evaluate_post_session(bundle, THRESHOLDS)
    assert (result.verdict, result.driving_finding) == ("PROVEN", "all_criteria_passed")
    grading = result.measurements["grading"]
    assert {block: grading["blocks"][block]["status"] for block in ("evaluation", "aa")} == {
        "evaluation": "SEALED",
        "aa": "SEALED",
    }
    assert grading["blocks"]["evaluation"]["graders"] == ["grader-a"]
    assert kedalion_main(["gate", "post-session", str(bundle)]) == 0
    assert '"verdict":"PROVEN"' in capsys.readouterr().out


def test_bundle_writer_refuses_switch_to_another_sealed_grader_after_unblinding(root):
    from kedalion.bringup.grade_seal import record_unblinding, seal_grades

    blocks, ics = evaluated_blocks(root)
    folder, grades_path = blocks["evidence_dir"], blocks["grades_path"]
    favorable = [json.loads(line) for line in grades_path.read_bytes().splitlines()]
    original = [row | {"success": False} for row in favorable]
    for label, grades in (("grader-a", original), ("grader-b", favorable)):
        seal_grades(folder, label, grades, sealed_at_utc="2026-11-17T10:00:00Z")
    original_bytes = b"".join(canonical_json_bytes(row) + b"\n" for row in original)
    record_unblinding(
        folder,
        at_utc="2026-11-17T11:00:00Z",
        reconciled_grades_sha256=hashlib.sha256(original_bytes).hexdigest(),
    )
    bundle = root / "bundle"
    with pytest.raises(ValueError, match="reconciled_grades_sha256"):
        write_eval_bundle(
            bundle,
            session_id="stage-a-1",
            spec_path=frozen_spec(root, ics),
            thresholds=THRESHOLDS,
            **blocks,
        )
    assert not bundle.exists()


def test_portable_gate_compares_reconciled_bytes_even_after_rehashing(root):
    bundle = portable_sealed_bundle(root)
    grades = bundle / "grading/evaluation/grades.jsonl"
    grades.write_bytes(b" " + grades.read_bytes())  # Same rows, different bound bytes.
    reseal(bundle)
    result = evaluate_post_session(bundle, THRESHOLDS)
    assert (result.verdict, result.driving_finding) == ("INVALID_EVIDENCE", "grading.seals")


def test_unsealed_block_retains_and_verifies_reconciliation_binding(root):
    from kedalion.bringup.grade_seal import record_unblinding

    blocks, ics = evaluated_blocks(root)
    digest = hashlib.sha256(blocks["grades_path"].read_bytes()).hexdigest()
    record_unblinding(blocks["evidence_dir"], reconciled_grades_sha256=digest)
    bundle = root / "bundle"
    result = write_eval_bundle(
        bundle,
        session_id="stage-a-1",
        spec_path=frozen_spec(root, ics),
        thresholds=THRESHOLDS,
        **blocks,
    )
    assert result["verdict"] == "PROVEN"
    standalone = evaluate_post_session(bundle, THRESHOLDS)
    assert standalone.measurements["grading"]["blocks"]["evaluation"]["status"] == "LEGACY_UNSEALED"
    grades = bundle / "grading/evaluation/grades.jsonl"
    grades.write_bytes(b" " + grades.read_bytes())
    reseal(bundle)
    assert evaluate_post_session(bundle, THRESHOLDS).driving_finding == "grading.seals"


def _rebind_seal(folder, change):
    seal_path = folder / "grades/grader-a.json"
    seal = json.loads(seal_path.read_bytes())
    change(seal)
    seal_path.write_bytes(canonical_json_bytes(seal) + b"\n")
    record = json.loads((folder / "unblinding.json").read_bytes())
    record["grade_seals"]["grader-a.json"] = hashlib.sha256(seal_path.read_bytes()).hexdigest()
    (folder / "unblinding.json").write_bytes(canonical_json_bytes(record) + b"\n")


def _flip_first_seal_row(seal):
    seal["rows"][0]["success"] = not seal["rows"][0]["success"]


@pytest.mark.parametrize(
    "tamper,finding",
    [
        ("mismatched_seal", "grading.seals"),
        ("late_seal", "grading.seals"),
        ("removed_unblinding", "grading.layout"),
        ("removed_seal", "grading.layout"),
        ("removed_grading", "grading.layout"),
        ("dropped_marker", "grading.layout"),
        ("rollout_row", "grading.rows"),
        ("aa_row", "grading.rows"),
    ],
)
def test_portable_bundle_refuses_tampered_grading_proof_after_rehashing(root, tamper, finding):
    bundle = portable_sealed_bundle(root)
    folder = bundle / "grading" / "evaluation"
    if tamper == "mismatched_seal":
        _rebind_seal(folder, _flip_first_seal_row)
    elif tamper == "late_seal":
        _rebind_seal(folder, lambda seal: seal.update(sealed_at_utc="2026-11-17T12:00:00Z"))
    elif tamper == "removed_unblinding":
        (folder / "unblinding.json").unlink()
    elif tamper == "removed_seal":
        (folder / "grades/grader-a.json").unlink()
    elif tamper == "removed_grading":
        shutil.rmtree(bundle / "grading")
    elif tamper == "dropped_marker":
        session = json.loads((bundle / "session.json").read_bytes())
        session.pop("grading_layout")
        (bundle / "session.json").write_bytes(canonical_json_bytes(session) + b"\n")
    else:
        name = "rollouts.jsonl" if tamper == "rollout_row" else "aa_block.jsonl"
        rows = bundle / name
        rows.write_bytes(rows.read_bytes().replace(b'"success":false', b'"success":true', 1))
    reseal(bundle)
    result = evaluate_post_session(bundle, THRESHOLDS)
    assert (result.verdict, result.driving_finding) == ("INVALID_EVIDENCE", finding)


# Run 8 N5: the normal producer path against the spec an owner freezes, launch binding and
# attempt reservation.


def owner_spec(root):
    """The documented handoff: draft draws give the ID order and the A/A ICs; then freeze."""
    ckpt = {"path": CKPT_PATH, "sha256": CKPT}
    aa = drafted_ics(root, 20, [ckpt, ckpt], name="aa-draft")
    return frozen_spec(root, drafted_ics(root), aa=aa)


def test_normal_workflow_with_a_frozen_aa_schedule_gives_a_proven_bundle(root):
    spec = owner_spec(root)
    blocks, ics = evaluated_blocks(root, spec=spec)
    frozen = load_spec(spec)
    assert tuple(ics) == frozen.condition("ID").schedule
    assert len(set(ics)) < len(ics) and ics[:20] != sorted(ics[:20])  # repeats, seeded order
    aa_slots = json.loads((blocks["aa_evidence_dir"] / "schedule.json").read_bytes())
    assert tuple(s["ic_id"] for s in aa_slots if s["alias"] == "alias-a") == frozen.aa_schedule
    verdict = write_eval_bundle(
        root / "bundle", session_id="stage-a-1", spec_path=spec, thresholds=THRESHOLDS, **blocks
    )
    assert (verdict["verdict"], verdict["driving_finding"]) == ("PROVEN", "all_criteria_passed")


def _swap_first_two_bundles(evidence):
    path = evidence / "schedule.json"
    slots = json.loads(path.read_bytes())
    first = {s["bundle"]: s["ic_id"] for s in slots}
    if first[0] == first[1]:
        pytest.skip("fixture draw repeats the first IC")
    for s in slots:
        if s["bundle"] in (0, 1):
            s["ic_id"] = first[1 - s["bundle"]]
    path.write_bytes(canonical_json_bytes(slots) + b"\n")


@pytest.mark.parametrize(
    "change", ["ic_order", "seed", "aa_extent", "aa_schedule_tamper", "stage_schedule_tamper"]
)
def test_run_slot_refuses_a_schedule_that_leaves_the_frozen_spec(root, change, capsys):
    spec = owner_spec(root)
    ckpt = {"path": CKPT_PATH, "sha256": CKPT}
    if change == "ic_order":
        evidence, _ = schedule(root, "stage-a-1", [ckpt], 30, spec=spec, ic_ids=ICS[::-1])
    elif change == "seed":
        evidence, _ = schedule(root, "aa-1", [ckpt, ckpt], 20, spec=spec, schedule_seed=13)
    elif change == "aa_extent":
        evidence, _ = schedule(root, "aa-1", [ckpt, ckpt], 10, spec=spec)
    elif change == "aa_schedule_tamper":
        evidence, _ = schedule(root, "aa-1", [ckpt, ckpt], 20, spec=spec)
        _swap_first_two_bundles(evidence)
    else:
        evidence, _ = schedule(root, "stage-a-1", [ckpt], 30, spec=spec)
        _swap_first_two_bundles(evidence)
    launched = []
    args = slot_args(root, evidence, 0, root / "sessions" / "sess-1")
    assert eval_cli.run_slot(args, launch=lambda c, log: launched.append(c) or 0) == 2
    assert "NOT ARMED" in capsys.readouterr().out
    assert launched == [] and not (evidence / "logs").exists()


def test_bundle_refuses_a_truncated_aa_block(root):
    blocks, ics = evaluated_blocks(root)  # a spec without aa_schedule: only the plan sets n
    folder = blocks["aa_evidence_dir"]
    slots = json.loads((folder / "schedule.json").read_bytes())
    (folder / "schedule.json").write_bytes(canonical_json_bytes(slots[:-2]) + b"\n")
    for s in slots[-2:]:
        name = f"slot_{s['order']:03d}"
        (folder / "rollouts" / f"{name}.json").unlink()
        for path in (folder / "logs").glob(f"{name}.*"):
            path.unlink()
    lines = blocks["aa_grades_path"].read_text().splitlines()[:-2]
    blocks["aa_grades_path"].write_text("".join(line + "\n" for line in lines))
    with pytest.raises(ValueError, match="schedule"):
        write_eval_bundle(
            root / "truncated",
            session_id="stage-a-1",
            spec_path=frozen_spec(root, ics),
            thresholds=THRESHOLDS,
            **blocks,
        )
    assert not (root / "truncated").exists()


def test_interrupted_launch_keeps_its_attempt_and_is_not_relaunched(root, capsys):
    evidence, _ = schedule(root, "stage-a-1", [{"path": CKPT_PATH, "sha256": CKPT}], 30)
    session = root / "sessions" / "sess-1"
    launched = []

    def interrupted(command, log):
        launched.append(command)
        raise KeyboardInterrupt  # the operator or the host stops the driver mid-rollout

    with pytest.raises(KeyboardInterrupt):
        eval_cli.run_slot(slot_args(root, evidence, 0, session), launch=interrupted)
    attempt = json.loads((evidence / "logs/slot_000.attempt.json").read_bytes())
    assert (attempt["slot"], attempt["status"]) == (0, "INTERRUPTED")
    assert eval_cli.run_slot(slot_args(root, evidence, 0, session), fake_rollout(session)) == 2
    assert "unresolved" in capsys.readouterr().out
    assert len(launched) == 1 and not (evidence / "rollouts").exists()
    assert json.loads((evidence / "logs/slot_000.attempt.json").read_bytes()) == attempt


def test_a_simultaneous_attempt_on_the_same_slot_is_refused(root):
    evidence, _ = schedule(root, "stage-a-1", [{"path": CKPT_PATH, "sha256": CKPT}], 30)
    session = root / "sessions" / "sess-1"
    driver, second = fake_rollout(session), []

    def never(command, log):
        pytest.fail("a second process launched the same slot")

    def first(command, log):  # while slot 0 runs, a second launcher tries the same slot
        second.append(eval_cli.run_slot(slot_args(root, evidence, 0, session), launch=never))
        return driver(command, log)

    assert eval_cli.run_slot(slot_args(root, evidence, 0, session), launch=first) == 0
    assert second == [2]
    attempt = json.loads((evidence / "logs/slot_000.attempt.json").read_bytes())
    assert (attempt["status"], attempt["exit_code"]) == ("RETURNED", 0)
    assert eval_cli.run_slot(slot_args(root, evidence, 1, session), fake_rollout(session)) == 0


@pytest.mark.parametrize("bound", [None, False])
def test_portable_grade_seal_map_must_be_an_object(root, bound):
    bundle = portable_sealed_bundle(root)
    path = bundle / "grading/evaluation/unblinding.json"
    record = json.loads(path.read_bytes())
    path.write_bytes(canonical_json_bytes(record | {"grade_seals": bound}))
    reseal(bundle)
    result = evaluate_post_session(bundle, THRESHOLDS)
    assert result.verdict == "INVALID_EVIDENCE"
    assert result.driving_finding.startswith("grading.")


@pytest.mark.parametrize("change", ["duplicate", "alias", "extra"])
def test_unsealed_reconciliation_must_match_schedule_after_bundle_moves(root, change):
    blocks, ics = evaluated_blocks(root)
    bundle = root / "bundle"
    assert (
        write_eval_bundle(
            bundle,
            session_id="stage-a-1",
            spec_path=frozen_spec(root, ics),
            thresholds=THRESHOLDS,
            **blocks,
        )["verdict"]
        == "PROVEN"
    )
    folder = bundle / "grading/aa"
    path = folder / "grades.jsonl"
    rows = [json.loads(line) for line in path.read_bytes().splitlines()]
    if change == "duplicate":
        rows.insert(0, rows[0] | {"success": not rows[0]["success"]})
    elif change == "alias":
        rows[0]["alias"] = "unassigned"
    else:
        rows.append(rows[0] | {"order": len(rows)})
    path.write_bytes(b"".join(canonical_json_bytes(row) + b"\n" for row in rows))
    reseal(bundle)
    result = evaluate_post_session(bundle, THRESHOLDS)
    assert (result.verdict, result.driving_finding) == ("INVALID_EVIDENCE", "grading.seals")


def test_assembler_refuses_extra_unsealed_grade_before_creating_bundle(root):
    blocks, ics = evaluated_blocks(root)
    grades_path = blocks["grades_path"]
    rows = grades_path.read_bytes().splitlines()
    extra = json.loads(rows[0]) | {"order": len(rows)}
    with grades_path.open("ab") as handle:
        handle.write(canonical_json_bytes(extra) + b"\n")
    bundle = root / "bundle"
    with pytest.raises(ValueError, match="not in the schedule"):
        write_eval_bundle(
            bundle,
            session_id="stage-a-1",
            spec_path=frozen_spec(root, ics),
            thresholds=THRESHOLDS,
            **blocks,
        )
    assert not bundle.exists()


@pytest.mark.parametrize("reversed_pair", [False, True])
def test_assembler_compares_aa_start_instants_including_fractional_seconds(root, reversed_pair):
    blocks, ics = evaluated_blocks(root)
    times = ("2026-01-02T00:00:00Z", "2026-01-02T00:00:00.500000Z")
    if reversed_pair:
        times = times[::-1]
    paths = sorted((blocks["aa_evidence_dir"] / "rollouts").glob("slot_*.json"))
    for path, stamp in zip(paths[:2], times, strict=True):
        record = json.loads(path.read_bytes()) | {"started_at_utc": stamp}
        path.write_bytes(canonical_json_bytes(record))
    bundle = root / "bundle"
    kwargs = dict(
        session_id="stage-a-1", spec_path=frozen_spec(root, ics), thresholds=THRESHOLDS, **blocks
    )
    if reversed_pair:
        with pytest.raises(ValueError, match="started before"):
            write_eval_bundle(bundle, **kwargs)
        assert not bundle.exists()
    else:
        assert write_eval_bundle(bundle, **kwargs)["verdict"] == "PROVEN"


@pytest.mark.parametrize("stamp", ["2026-02-30T00:00:00Z", "2098-02-03T00:00:00Z"])
def test_portable_gate_refuses_impossible_or_out_of_order_aa_time(root, stamp):
    bundle = portable_sealed_bundle(root)
    path = bundle / "aa_block.jsonl"
    rows = [json.loads(line) for line in path.read_bytes().splitlines()]
    rows[0]["started_at_utc"] = stamp
    path.write_bytes(b"".join(canonical_json_bytes(row) + b"\n" for row in rows))
    reseal(bundle)
    result = evaluate_post_session(bundle, THRESHOLDS)
    assert result.verdict == "INVALID_EVIDENCE"
    assert result.driving_finding in {"rollouts.timestamp", "rollouts.order"}


def test_timing_cache_rejects_boolean_substituted_for_a_numeric_count(root):
    from kedalion.bringup.eval_bundle import verify_bundle_timing

    blocks, ics = evaluated_blocks(root, rollout=timed_rollout)
    bundle = root / "bundle"
    write_eval_bundle(
        bundle,
        session_id="stage-a-1",
        spec_path=frozen_spec(root, ics),
        thresholds=THRESHOLDS,
        **blocks,
    )
    rows = timing_rows(bundle)
    original = rows[0]["timing"]["classes"]["plain"]["n"]
    assert original == 1
    rows[0]["timing"]["classes"]["plain"]["n"] = True
    (bundle / "rollout_timing.jsonl").write_bytes(
        b"".join(canonical_json_bytes(row) + b"\n" for row in rows)
    )
    assert len(verify_bundle_timing(bundle)["failures"]) == 1


@pytest.mark.parametrize("source", ["LEGACY_CACHED", None])
def test_portable_timing_refuses_to_skip_retained_observations(root, source):
    from kedalion.bringup.eval_bundle import verify_bundle_timing

    blocks, ics = evaluated_blocks(root, rollout=timed_rollout)
    bundle = root / "bundle"
    write_eval_bundle(
        bundle,
        session_id="stage-a-1",
        spec_path=frozen_spec(root, ics),
        thresholds=THRESHOLDS,
        **blocks,
    )
    rows = timing_rows(bundle)
    first = rows[0]
    assert first["timing_observations"]
    first["timing_source"] = source
    if source is None:
        first["timing"] = None
    else:
        first["timing"]["classes"]["plain"]["n"] = 0
    (bundle / "rollout_timing.jsonl").write_bytes(
        b"".join(canonical_json_bytes(row) + b"\n" for row in rows)
    )
    report = verify_bundle_timing(bundle)
    assert len(report["failures"]) == 1
    assert report["absent"] == report["legacy_cached"] == 0
    assert report["rederived"] == len(rows) - 1


def test_portable_gate_handles_a_missing_ic_in_unsealed_schedule(root):
    blocks, ics = evaluated_blocks(root)
    bundle = root / "bundle"
    write_eval_bundle(
        bundle,
        session_id="stage-a-1",
        spec_path=frozen_spec(root, ics),
        thresholds=THRESHOLDS,
        **blocks,
    )
    path = bundle / "grading/evaluation/schedule.json"
    slots = json.loads(path.read_bytes())
    del slots[0]["ic_id"]
    path.write_bytes(canonical_json_bytes(slots))
    reseal(bundle)
    assert evaluate_post_session(bundle, THRESHOLDS).verdict == "INVALID_EVIDENCE"


@pytest.mark.parametrize(
    "flag,stopped", [("TORQUE_OFF_E_STOP_ACTIVE", True), ("TORQUE_OFF_PARKED", False)]
)
def test_terminal_estop_affects_stage_a_and_aa_grading_while_normal_parked_does_not(
    root, flag, stopped
):
    blocks, ics = evaluated_blocks(
        root, rollout=lambda session: fake_rollout(session, flags=[flag])
    )
    spec = load_spec(frozen_spec(root, ics))
    stage = rollout_rows(blocks["evidence_dir"], blocks["grades_path"], spec)
    aa = aa_rows(blocks["aa_evidence_dir"], blocks["aa_grades_path"])
    # The graders recorded 27 and 31 successes; both production readers also enumerate stops.
    assert sum(r["success"] for r in stage) == 27
    assert all(r["fault_terminated"] is stopped for r in stage)
    assert sum(r["success"] for r in aa) == (0 if stopped else 31)


@pytest.mark.parametrize(
    "damage",
    [
        "missing-calibration",
        "malformed-calibration",
        "missing-provenance",
        "malformed-provenance",
        "wrong-session",
        "wrong-authorization",
    ],
)
def test_preflight_refuses_without_consuming_slot(root, damage):
    evidence, _ = schedule(root, "stage-a-1", [{"path": CKPT_PATH, "sha256": CKPT}], 30)
    session = root / "sessions/sess-1"
    args = slot_args(root, evidence, 0, session)
    path = (
        root / "calibration/manifest.json"
        if "calibration" in damage
        else session / "provenance.json"
    )
    if damage.startswith("missing"):
        path.unlink()
    elif damage.startswith("malformed"):
        path.write_text("[]")
    else:
        packet = json.loads(path.read_bytes())
        packet["session_id" if damage == "wrong-session" else "authorization"] = "other"
        path.write_text(json.dumps(packet))
    assert eval_cli.run_slot(args, lambda *_: pytest.fail("worker launched")) == 2
    assert not (evidence / "logs").exists()


@pytest.mark.parametrize("damage", ["stale-packet", "wrong-session", "changed-calibration"])
def test_returned_worker_retains_validation_diagnostic(root, damage):
    evidence, _ = schedule(root, "stage-a-1", [{"path": CKPT_PATH, "sha256": CKPT}], 30)
    session = root / "sessions/sess-1"
    args = slot_args(root, evidence, 0, session)

    def launch(command, log):
        if damage == "stale-packet":
            return 0
        fake_rollout(session)(command, log)
        if damage == "changed-calibration":
            (root / "calibration/manifest.json").write_text(json.dumps({"fixture": "3" * 64}))
        else:
            packet = json.loads((session / "provenance.json").read_bytes())
            packet["session_id"] = "other"
            (session / "provenance.json").write_text(json.dumps(packet))
        return 0

    assert eval_cli.run_slot(args, launch) == 2
    attempt = json.loads((evidence / "logs/slot_000.attempt.json").read_bytes())
    assert attempt["status"] == "EVIDENCE_INVALID" and attempt["error_message"].strip()
    assert not (evidence / "rollouts/slot_000.json").exists()
