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


@pytest.mark.parametrize("substitute", [False, True])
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
    if substitute:
        (evidence / eval_cli.SEALED).write_text(
            json.dumps({slot["alias"]: {"path": "runs/b/pretrained_model", "sha256": "f" * 64}})
        )
    authorization = {
        **HW,
        "task": spec.task,
        "ic_set": [slot["ic_id"]],
        "checkpoint_digest": "f" * 64 if substitute else checkpoint["sha256"],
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

    def launch(command, log):
        launched.append(command)
        packet = {
            "session_id": "sess-1",
            "authorization": authorization,
            "env": {"python": "fixture"},
            "hardware_snapshot": {},
        }
        (session / "provenance.json").write_text(json.dumps(packet))
        return 0

    result = eval_cli.run_slot(args, launch=launch)
    if substitute:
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
