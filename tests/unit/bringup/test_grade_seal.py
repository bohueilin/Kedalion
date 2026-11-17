"""F-06 grades: per-grader, per-slot grades sealed before unblinding, checked offline.

Local ordering only: these checks show which files existed, with which bytes, when the
unblinding record was written. They do not show that two graders are different people or that
a grader never saw the assignment (human independence stays a procedural, disclosed matter).
"""

import json
import shutil
from pathlib import Path

import pytest

from kedalion.bringup import eval_cli
from kedalion.bringup.grade_seal import (
    GRADES_DIR,
    UNBLINDING,
    GradeSealError,
    record_unblinding,
    seal_grades,
    verify_grade_seals,
)

REPO = Path(__file__).resolve().parents[3]


@pytest.fixture
def evidence(tmp_path):
    for rel in ("configs/bringup/block1.yaml", "configs/gates/episode_qa.yaml"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, tmp_path / rel)
    plan = tmp_path / "launch_plan.json"
    plan.write_text(
        json.dumps(
            {
                "experiment_spec": "experiments/stage-a-task1.json",
                "experiment_spec_sha256": "0" * 64,
                "condition": "ID",
                "task": "hand over the replica",
                "ic_ids": [f"ic-{k:02d}" for k in range(20)],
                "n_per_alias": 30,
                "schedule_seed": 11,
                "alias_seed": 12,
                "checkpoints": [{"path": "runs/a/pretrained_model", "sha256": "e" * 64}],
                "repo_id": "local/rollout_stage_a",
                "dataset_root": "data/rollout_stage_a",
                "fps": 30,
                "episode_time_s": 90.0,
                "criterion": "block1-08-stage-a-id",
            }
        )
    )
    folder = tmp_path / "archive/stage-a-1"
    assert eval_cli.main(["schedule", "--plan", str(plan), "--evidence-dir", str(folder)]) == 0
    return folder


def rows(folder, wins):
    return [
        {
            "order": s["order"],
            "alias": s["alias"],
            "success": s["order"] in wins,
            "intervened": False,
            "fault": False,
            "timed_out": False,
            "duration_s": 50.0,
        }
        for s in json.loads((folder / "schedule.json").read_bytes())
    ]


def write_jsonl(path, items, grader="reconciled"):
    path.write_text("".join(json.dumps(item | {"grader": grader}) + "\n" for item in items))
    return path


def summarize(folder):
    reconciled = folder.parent / "grades.jsonl"
    if not reconciled.exists():
        write_jsonl(reconciled, rows(folder, set(range(27))))
    root = folder.parent.parent
    args = ["--grades", str(reconciled), "--run-id", "r1", "--root", str(root)]
    return eval_cli.main(["summarize", "--evidence-dir", str(folder), *args])


def test_two_graders_sealed_before_unblinding_verify(evidence, capsys):
    for grader in ("grader-a", "grader-b"):
        own = write_jsonl(evidence.parent / f"{grader}.jsonl", rows(evidence, set(range(27))))
        argv = ["seal-grades", "--evidence-dir", str(evidence), "--grader-id", grader]
        assert eval_cli.main([*argv, "--grades", str(own)]) == 0
    assert summarize(evidence) == 0
    report = verify_grade_seals(evidence, evidence.parent / "grades.jsonl")
    assert (report.status, report.failures, report.graders) == (
        "SEALED",
        [],
        ["grader-a", "grader-b"],
    )
    assert report.solo_fallback is False
    assert "not" in report.independence  # ordering is shown, human independence is not


def test_seal_after_the_unblinding_record_is_refused_and_detected(evidence):
    early = rows(evidence, set(range(27)))
    seal_grades(evidence, "grader-a", early, sealed_at_utc="2026-11-17T10:00:00Z")
    record_unblinding(evidence, at_utc="2026-11-17T11:00:00Z")
    with pytest.raises(GradeSealError, match="after unblinding"):
        seal_grades(evidence, "grader-b", early)
    # A seal planted by hand after the unblinding record is not bound by it.
    planted = json.loads((evidence / GRADES_DIR / "grader-a.json").read_bytes())
    planted |= {"grader_id": "grader-b", "sealed_at_utc": "2026-11-17T12:00:00Z"}
    (evidence / GRADES_DIR / "grader-b.json").write_text(json.dumps(planted))
    report = verify_grade_seals(evidence)
    assert report.status == "INVALID"
    assert any("grader-b" in f and "unblinding" in f for f in report.failures)


def test_seal_stamped_after_unblinding_time_is_invalid(evidence):
    seal_grades(evidence, "grader-a", rows(evidence, set()), sealed_at_utc="2026-11-17T12:00:00Z")
    record_unblinding(evidence, at_utc="2026-11-17T11:00:00Z")
    report = verify_grade_seals(evidence)
    assert report.status == "INVALID"
    assert any("sealed after" in f for f in report.failures)


def test_altered_sealed_grade_fails_its_digest(evidence):
    seal_grades(evidence, "grader-a", rows(evidence, set()), sealed_at_utc="2026-11-17T10:00:00Z")
    record_unblinding(evidence, at_utc="2026-11-17T11:00:00Z")
    path = evidence / GRADES_DIR / "grader-a.json"
    sealed = json.loads(path.read_bytes())
    sealed["rows"][0]["success"] = True
    path.write_text(json.dumps(sealed))
    report = verify_grade_seals(evidence)
    assert report.status == "INVALID"
    assert any("digest" in f for f in report.failures)


def test_reconciled_grade_absent_from_every_seal_is_invalid(evidence):
    graded = rows(evidence, set(range(27)))
    for grader in ("grader-a", "grader-b"):
        seal_grades(evidence, grader, graded, sealed_at_utc="2026-11-17T10:00:00Z")
    record_unblinding(evidence, at_utc="2026-11-17T11:00:00Z")
    altered = [dict(row) for row in graded]
    altered[-1]["success"] = not altered[-1]["success"]
    reconciled = write_jsonl(evidence.parent / "grades.jsonl", altered)
    report = verify_grade_seals(evidence, reconciled)
    assert report.status == "INVALID"
    assert any("success" in f for f in report.failures)


def test_solo_fallback_is_flagged_and_legacy_reads_as_unsealed(evidence, tmp_path):
    legacy = tmp_path / "legacy"
    shutil.copytree(evidence, legacy)
    report = verify_grade_seals(legacy)
    assert (report.status, report.failures, report.graders) == ("LEGACY_UNSEALED", [], [])
    seal_grades(evidence, "grader-a", rows(evidence, set()), sealed_at_utc="2026-11-17T10:00:00Z")
    record_unblinding(evidence, at_utc="2026-11-17T11:00:00Z")
    solo = verify_grade_seals(evidence)
    assert (solo.status, solo.failures, solo.solo_fallback) == ("SEALED", [], True)


def test_seal_must_cover_each_scheduled_slot_once_with_its_alias(evidence):
    graded = rows(evidence, set())
    with pytest.raises(GradeSealError, match="slot"):
        seal_grades(evidence, "grader-a", graded[:-1])
    graded[0]["alias"] = "alias-z"
    with pytest.raises(GradeSealError, match="alias"):
        seal_grades(evidence, "grader-a", graded)
    with pytest.raises(GradeSealError, match="grader id"):
        seal_grades(evidence, "../grader", rows(evidence, set()))
    assert not (evidence / UNBLINDING).exists()
