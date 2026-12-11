import json
import shutil
from pathlib import Path

import pytest

from kedalion.bringup import eval_cli

REPO = Path(__file__).resolve().parents[3]


@pytest.fixture
def root(tmp_path):
    for rel in (
        "tools/verify_bundle.py",
        "configs/bringup/block1.yaml",
        "configs/gates/episode_qa.yaml",
    ):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, tmp_path / rel)
    return tmp_path


def plan(root, criterion, checkpoints, n):
    path = root / "launch_plan.json"
    path.write_text(
        json.dumps(
            {
                "experiment_spec": "experiments/stage-a-task1.json",
                "experiment_spec_sha256": "0" * 64,
                "condition": "ID",
                "task": "hand over the replica",
                "ic_ids": [f"ic-{k:02d}" for k in range(20)],
                "n_per_alias": n,
                "schedule_seed": 11,
                "alias_seed": 12,
                "checkpoints": checkpoints,
                "repo_id": "local/rollout_stage_a",
                "dataset_root": "data/rollout_stage_a",
                "fps": 30,
                "episode_time_s": 90.0,
                "criterion": criterion,
            }
        )
    )
    return path


def grades(root, schedule, wins):
    path = root / "grades.jsonl"
    path.write_text(
        "".join(
            json.dumps(
                {
                    "order": s["order"],
                    "alias": s["alias"],
                    "success": s["order"] in wins,
                    "intervened": False,
                    "fault": False,
                    "timed_out": False,
                    "grader": "g1",
                }
            )
            + "\n"
            for s in schedule
        )
    )
    return path


def write_returned_slots(evidence):
    """Paired launcher/attempt records in the pre-receipt format for grading unit tests."""
    assignments = json.loads((evidence / eval_cli.SEALED).read_bytes())
    (evidence / "logs").mkdir(exist_ok=True)
    (evidence / eval_cli.ROLLOUTS).mkdir(exist_ok=True)
    for slot in json.loads((evidence / "schedule.json").read_bytes()):
        name = f"slot_{slot['order']:03d}"
        common = dict(alias=slot["alias"], ic_id=slot["ic_id"], session_id="fixture", exit_code=0)
        record = slot | common
        record["checkpoint_sha256"] = assignments[slot["alias"]]["sha256"]
        record["hold_flags"] = []
        attempt = dict(common, slot=slot["order"], status="RETURNED")
        (evidence / eval_cli.ROLLOUTS / f"{name}.json").write_text(json.dumps(record))
        (evidence / "logs" / f"{name}.attempt.json").write_text(json.dumps(attempt))


def test_stage_a_schedule_and_summary(root, capsys):
    ckpt = [{"path": "runs/a/checkpoints/last/pretrained_model", "sha256": "e" * 64}]
    evidence = root / "archive/stage-a-1"
    assert (
        eval_cli.main(
            [
                "schedule",
                "--plan",
                str(plan(root, "block1-08-stage-a-id", ckpt, 30)),
                "--evidence-dir",
                str(evidence),
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "runs/a" not in out and out.count("alias-a") == 30
    schedule = json.loads((evidence / "schedule.json").read_bytes())
    write_returned_slots(evidence)
    g = grades(root, schedule, wins=set(range(27)))
    assert (
        eval_cli.main(
            [
                "summarize",
                "--evidence-dir",
                str(evidence),
                "--grades",
                str(g),
                "--run-id",
                "block1-stage-a-1",
                "--root",
                str(root),
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "alias-a: 27/30 (Wilson 95 % 0.744-0.965), ID" in out
    assert out.strip().endswith("PASS exit/block1-08-stage-a-id.json")


def test_aa_floor_is_recorded_not_judged(root, capsys):
    same = {"path": "runs/a/checkpoints/last/pretrained_model", "sha256": "e" * 64}
    evidence = root / "archive/aa-1"
    eval_cli.main(
        [
            "schedule",
            "--plan",
            str(plan(root, "block1-07-aa-floor", [same, same], 20)),
            "--evidence-dir",
            str(evidence),
        ]
    )
    schedule = json.loads((evidence / "schedule.json").read_bytes())
    wins = {s["order"] for s in schedule if s["alias"] == "alias-a"}
    wins |= {s["order"] for s in schedule if s["alias"] == "alias-b"}
    write_returned_slots(evidence)
    g = grades(root, schedule, wins=set(sorted(wins)[:-3]))
    capsys.readouterr()
    eval_cli.main(
        [
            "summarize",
            "--evidence-dir",
            str(evidence),
            "--grades",
            str(g),
            "--run-id",
            "block1-aa-1",
            "--root",
            str(root),
        ]
    )
    assert "RECORDED exit/block1-07-aa-floor.json" in capsys.readouterr().out


@pytest.mark.parametrize("criterion,n", [("block1-08-stage-a-id", 30), ("block1-07-aa-floor", 20)])
@pytest.mark.parametrize("exit_code,hold_flags", [(0, ["HOLD_READ_FAIL"]), (1, [])])
def test_summary_excludes_launcher_faults_for_every_criterion(
    root, capsys, criterion, n, exit_code, hold_flags
):
    checkpoint = {"path": "runs/a/pretrained_model", "sha256": "e" * 64}
    checkpoints = [checkpoint] * (2 if criterion == "block1-07-aa-floor" else 1)
    evidence = root / "archive/launcher-fault"
    assert (
        eval_cli.main(
            [
                "schedule",
                "--plan",
                str(plan(root, criterion, checkpoints, n)),
                "--evidence-dir",
                str(evidence),
            ]
        )
        == 0
    )
    schedule = json.loads((evidence / "schedule.json").read_bytes())
    write_returned_slots(evidence)
    slot = next(s for s in schedule if s["alias"] == "alias-a")
    name = f"slot_{slot['order']:03d}"
    launcher = evidence / eval_cli.ROLLOUTS / f"{name}.json"
    record = json.loads(launcher.read_bytes())
    launcher.write_text(json.dumps(record | {"exit_code": exit_code, "hold_flags": hold_flags}))
    attempt = evidence / "logs" / f"{name}.attempt.json"
    attempt.write_text(json.dumps(json.loads(attempt.read_bytes()) | {"exit_code": exit_code}))
    grade_file = grades(root, schedule, wins={s["order"] for s in schedule})
    original_grades = [json.loads(line) for line in grade_file.read_text().splitlines()]
    capsys.readouterr()
    assert (
        eval_cli.main(
            [
                "summarize",
                "--evidence-dir",
                str(evidence),
                "--grades",
                str(grade_file),
                "--run-id",
                "launcher-fault",
                "--root",
                str(root),
            ]
        )
        == 0
    )
    output = capsys.readouterr().out
    archive = evidence.parent / "launcher-fault-sealed"
    summaries = json.loads((archive / "summary.json").read_bytes())
    assert (summaries["alias-a"]["k"], summaries["alias-a"]["fault_terminated"]) == (n - 1, 1)
    assert f"alias-a: {n - 1}/{n}" in output
    assert json.loads((archive / "grades.json").read_bytes()) == original_grades
    if criterion == "block1-07-aa-floor":
        assert (summaries["alias-b"]["k"], summaries["alias-b"]["fault_terminated"]) == (20, 0)
        exit_record = json.loads((root / "exit" / f"{criterion}.json").read_bytes())
        assert exit_record["measured_value"] == pytest.approx(0.05)
        assert exit_record["outcome"] == "RECORDED"


@pytest.mark.parametrize("damage", ["hold_flags", "exit_code", "unreadable"])
@pytest.mark.parametrize("grade_fault", [False, True])
def test_summary_refuses_incomplete_launcher_before_unblinding(root, capsys, damage, grade_fault):
    checkpoint = {"path": "runs/a/pretrained_model", "sha256": "e" * 64}
    evidence = root / "archive/incomplete-launcher"
    assert (
        eval_cli.main(
            [
                "schedule",
                "--plan",
                str(plan(root, "block1-08-stage-a-id", [checkpoint], 30)),
                "--evidence-dir",
                str(evidence),
            ]
        )
        == 0
    )
    schedule = json.loads((evidence / "schedule.json").read_bytes())
    write_returned_slots(evidence)
    launcher = evidence / eval_cli.ROLLOUTS / "slot_000.json"
    if damage == "unreadable":
        launcher.write_text("{")
    else:
        record = json.loads(launcher.read_bytes())
        del record[damage]
        launcher.write_text(json.dumps(record))
    grade_file = grades(root, schedule, wins=set(range(27)))
    rows = [json.loads(line) for line in grade_file.read_text().splitlines()]
    rows[0]["fault"] = grade_fault
    grade_file.write_text("".join(json.dumps(row) + "\n" for row in rows))
    before = {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    capsys.readouterr()
    assert (
        eval_cli.main(
            [
                "summarize",
                "--evidence-dir",
                str(evidence),
                "--grades",
                str(grade_file),
                "--run-id",
                "incomplete-launcher",
                "--root",
                str(root),
            ]
        )
        == 2
    )
    assert capsys.readouterr().out.startswith("NOT UNBLINDED ")
    assert {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()} == before


def test_run_refuses_until_armed(root, capsys):
    ckpt = [{"path": "runs/a/checkpoints/last/pretrained_model", "sha256": "e" * 64}]
    evidence = root / "archive/stage-a-2"
    eval_cli.main(
        [
            "schedule",
            "--plan",
            str(plan(root, "block1-08-stage-a-id", ckpt, 30)),
            "--evidence-dir",
            str(evidence),
        ]
    )
    (root / "experiments").mkdir()
    (root / "experiments/stage-a-task1.json").write_text("{}")
    (root / "verdict.json").write_text(json.dumps({"verdict": "NOT_PROVEN"}))
    (root / "hw_session.json").write_text("{}")
    capsys.readouterr()
    launched = []
    args = eval_cli.argparse.Namespace(
        root=str(root),
        evidence_dir=str(evidence),
        slot=0,
        session_dir=str(root / "session"),
        session_id="sess-1",
        supervising_human="R. Roe",
        promotion_verdict_file=str(root / "verdict.json"),
        hw_session=str(root / "hw_session.json"),
    )
    assert eval_cli.run_slot(args, launch=lambda c, log: launched.append(c) or 0) == 2
    out = capsys.readouterr().out
    assert "NOT ARMED promotion verdict INVALID_EVIDENCE" in out
    assert launched == []


@pytest.mark.parametrize("substitute", [False, True, "invalid_evidence"])
def test_run_binds_selected_assignment_and_carries_authorization(root, monkeypatch, substitute):
    from datetime import UTC, datetime
    from types import SimpleNamespace

    from kedalion.bringup import evaluation
    from kedalion.evidence.canonical import sha256_hex
    from kedalion.exit_criteria import write_exit_record
    from tests.unit.bringup.test_evaluation import HW, pass_record
    from tests.unit.test_experiment_freeze import _spec

    class FixedTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 1, 12, tzinfo=UTC)

    monkeypatch.setattr(evaluation, "datetime", FixedTime)
    monkeypatch.setattr(
        eval_cli, "evaluate_promotion", lambda bundle, thresholds: SimpleNamespace(verdict="PROVEN")
    )
    threshold = Path(eval_cli.DEFAULT_THRESHOLDS_PATH)
    (root / threshold).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(REPO / threshold, root / threshold)
    weights = b"fixture authorization weights"
    checkpoint = {"path": "runs/a/pretrained_model", "sha256": sha256_hex(weights)}
    weights_path = root / checkpoint["path"] / "model.safetensors"
    weights_path.parent.mkdir(parents=True)
    weights_path.write_bytes(weights)
    (root / "calibration").mkdir()
    (root / "calibration/manifest.json").write_text(json.dumps({"fixture": "1" * 64}))
    monkeypatch.chdir(root)
    launch_plan = plan(root, "block1-08-stage-a-id", [checkpoint], 30)
    data = json.loads(launch_plan.read_bytes())
    # Run 8 N5: run binds the plan's draw to the frozen spec, so the fixture spec preregisters
    # this plan's seeds and realized ID order (it previously listed an unrelated 3-IC schedule).
    _, drawn = evaluation.derive_schedule(data)
    spec = _spec(
        checkpoint_digest=checkpoint["sha256"],
        seeds={"ic_order_seed": 11, "alias_seed": 12, "training_seeds": [1000]},
        conditions=[{"name": "ID", "schedule": [s.ic_id for s in drawn]}],
    )
    spec_path = root / data["experiment_spec"]
    spec_path.parent.mkdir(parents=True)
    spec_path.write_text(spec.model_dump_json())
    data["experiment_spec_sha256"] = sha256_hex(spec_path.read_bytes())
    launch_plan.write_text(json.dumps(data))
    evidence = root / "archive/launch"
    eval_cli.main(["schedule", "--plan", str(launch_plan), "--evidence-dir", str(evidence)])
    slot = json.loads((evidence / "schedule.json").read_bytes())[0]
    if substitute is True:
        (evidence / eval_cli.SEALED).write_text(
            json.dumps({slot["alias"]: {"path": "runs/b/pretrained_model", "sha256": "f" * 64}})
        )
    authorization = {
        **HW,
        "task": spec.task,
        "ic_set": [slot["ic_id"]],
        "checkpoint_digest": "f" * 64 if substitute is True else checkpoint["sha256"],
    }
    (root / "hw_session.json").write_text(json.dumps(authorization))
    (root / "promotion.json").write_text(json.dumps({"checkpoint_digest": checkpoint["sha256"]}))
    session = root / "session"
    for criterion in evaluation.ARMING_RECORDS.values():
        write_exit_record(session, pass_record(criterion, "sess-1"))
    for criterion in evaluation.COMMISSIONING_RECORDS:
        write_exit_record(root, pass_record(criterion, "commissioning"))
    args = eval_cli.argparse.Namespace(
        root=str(root),
        evidence_dir=str(evidence),
        slot=0,
        session_dir=str(session),
        session_id="sess-1",
        supervising_human="R. Roe",
        promotion_verdict_file=str(root / "verdict.json"),
        hw_session=str(root / "hw_session.json"),
    )
    launched = []
    packet = {
        "session_id": "sess-1",
        "authorization": authorization,
        "env": {"python": "fixture"},
        "hardware_snapshot": {},
    }
    (session / "provenance.json").write_text(json.dumps(packet))

    def launch(command, log):
        launched.append(command)
        (session / "provenance.json").write_text(json.dumps(packet))
        if substitute == "invalid_evidence":
            packet["session_id"] = "different"
            (session / "provenance.json").write_text(json.dumps(packet))
        return 0

    result = eval_cli.run_slot(args, launch=launch)
    if substitute == "invalid_evidence":
        from kedalion.bringup.execution_bundle import export_attempt, verify_attempt

        assert result == 2
        assert not (evidence / "rollouts/slot_000.json").exists()
        assert eval_cli.run_slot(args, launch=launch) == 2 and len(launched) == 1
        path = root / "portable"
        pin = export_attempt(evidence, 0, session.parent, path)
        assert verify_attempt(path, pin)["attempt_status"] == "EVIDENCE_INVALID"
    elif substitute is True:
        assert result == 2
        assert launched == []
    else:
        assert result == 0 and len(launched) == 1
        receipt = json.loads((evidence / "logs/slot_000.armed.json").read_bytes())
        assert receipt["authorization"] == authorization
        assert receipt["scope"] == {
            "checkpoint_digest": checkpoint["sha256"],
            "task": spec.task,
            "ic_id": slot["ic_id"],
            "supervising_human": "R. Roe",
        }


@pytest.mark.parametrize(
    "field,value",
    [
        ("ic_ids", []),
        ("ic_ids", None),
        ("ic_ids", "ic-1"),
        ("ic_ids", [3]),
        ("ic_ids", ["bad id"]),
        ("n_per_alias", 0),
        ("n_per_alias", -1),
        ("n_per_alias", True),
        ("n_per_alias", 1.5),
        ("n_per_alias", "2"),
        ("n_per_alias", None),
        ("checkpoints", []),
    ],
)
def test_invalid_schedule_can_retry_same_new_directory(root, monkeypatch, capsys, field, value):
    import random

    # Bound the regression on the previous implementation: the empty block could never grow.
    original = random.Random.shuffle

    def bounded_shuffle(self, block):
        assert block, "attempted to shuffle an empty schedule block"
        return original(self, block)

    if field == "ic_ids" and value == []:
        monkeypatch.setattr(random.Random, "shuffle", bounded_shuffle)
    path = plan(root, "block1-08-stage-a-id", [{"path": "model", "sha256": "e" * 64}], 2)
    original_plan = path.read_bytes()
    evidence = root / "stage-a"
    args = ["schedule", "--plan", str(path), "--evidence-dir", str(evidence)]
    path.write_text(json.dumps(json.loads(original_plan) | {field: value}))
    assert eval_cli.main(args) == 2
    assert field in capsys.readouterr().out
    assert not evidence.exists()
    path.write_bytes(original_plan)
    assert eval_cli.main(args) == 0
    assert len(json.loads((evidence / "schedule.json").read_bytes())) == 2
    saved = {p.name: p.read_bytes() for p in evidence.iterdir()}
    with pytest.raises(FileExistsError):
        eval_cli.main(args)
    assert {p.name: p.read_bytes() for p in evidence.iterdir()} == saved


@pytest.mark.parametrize("duplicate", [False, True])
def test_invalid_schedule_json_leaves_no_output(root, duplicate):
    path = plan(root, "block1-08-stage-a-id", [{"path": "model", "sha256": "e" * 64}], 2)
    evidence = root / "draw"
    path.write_text(path.read_text()[:-1] + ', "n_per_alias": 3}' if duplicate else "not json")
    assert eval_cli.main(["schedule", "--plan", str(path), "--evidence-dir", str(evidence)]) == 2
    assert not evidence.exists()


@pytest.mark.parametrize("operation", ["second_write", "publish"])
def test_interrupted_schedule_publication_can_retry(root, monkeypatch, capsys, operation):
    path = plan(root, "block1-08-stage-a-id", [{"path": "model", "sha256": "e" * 64}], 2)
    archive = root / "archive"
    evidence = archive / "draw"
    args = ["schedule", "--plan", str(path), "--evidence-dir", str(evidence)]
    writes = []
    original_write = Path.write_bytes
    original_rename = Path.rename

    def fail_write(target, data):
        writes.append(target.name)
        if len(writes) == 2:
            # A reader cannot see the first piece of the incomplete draw.
            assert not evidence.exists()
            raise OSError("injected failure writing schedule")
        return original_write(target, data)

    def fail_publish(source, target):
        if target == evidence:
            raise OSError("injected failure publishing schedule")
        return original_rename(source, target)

    with monkeypatch.context() as patched:
        if operation == "second_write":
            patched.setattr(Path, "write_bytes", fail_write)
        else:
            patched.setattr(Path, "rename", fail_publish)
        assert eval_cli.main(args) == 2
    assert "injected failure" in capsys.readouterr().out
    assert list(archive.iterdir()) == []
    assert eval_cli.main(args) == 0
    assert {p.name for p in evidence.iterdir()} == {"plan.json", "schedule.json", eval_cli.SEALED}


def test_schedule_preserves_even_an_empty_existing_directory(root):
    path = plan(root, "block1-08-stage-a-id", [{"path": "model", "sha256": "e" * 64}], 2)
    evidence = root / "draw"
    evidence.mkdir()
    original = evidence.stat()
    with pytest.raises(FileExistsError):
        eval_cli.main(["schedule", "--plan", str(path), "--evidence-dir", str(evidence)])
    assert evidence.stat().st_ino == original.st_ino
    assert not list(evidence.iterdir())
