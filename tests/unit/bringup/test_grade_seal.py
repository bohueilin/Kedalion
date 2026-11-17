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


# Run 8 N1: summarize validates input, coverage and seal consistency before unblinding.


def _outputs(folder):
    """Bytes of the unblinding record, the sealed archive and every exit record."""
    root = folder.parent.parent
    files = [folder / UNBLINDING]
    for tree in (folder.parent / "stage-a-1-sealed", root / "exit"):
        files += [p for p in tree.rglob("*") if p.is_file()]
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in files if p.is_file()}


def test_summarize_refuses_reconciled_grades_absent_from_seals_then_retries(evidence, capsys):
    (evidence.parent.parent / "tools").mkdir()
    shutil.copy(REPO / "tools/verify_bundle.py", evidence.parent.parent / "tools/verify_bundle.py")
    seal_grades(evidence, "grader-a", rows(evidence, set()), sealed_at_utc="2026-11-17T10:00:00Z")
    reconciled = write_jsonl(evidence.parent / "grades.jsonl", rows(evidence, set(range(30))))
    capsys.readouterr()
    assert summarize(evidence) == 2  # sealed 0/30 cannot become a reconciled 30/30 PASS
    assert "NOT UNBLINDED" in capsys.readouterr().out
    assert not (evidence / UNBLINDING).exists()
    assert not (evidence.parent.parent / "exit").exists()
    assert not (evidence.parent / "stage-a-1-sealed").exists()
    write_jsonl(reconciled, rows(evidence, set()))  # corrected retry; the valid seal is kept
    assert summarize(evidence) == 0
    assert "FAIL exit/block1-08-stage-a-id.json" in capsys.readouterr().out
    assert verify_grade_seals(evidence, reconciled).status == "SEALED"


def test_summarize_refuses_malformed_grades_without_consuming_unblinding(evidence, capsys):
    reconciled = evidence.parent / "grades.jsonl"
    good = rows(evidence, set(range(27)))
    reconciled.write_text("".join(json.dumps(r) + "\n" for r in good[:-1]) + "{not json\n")
    assert summarize(evidence) == 2
    reconciled.write_text("".join(json.dumps(r) + "\n" for r in good[:-1]) + "[1, 2]\n")
    assert summarize(evidence) == 2
    assert not (evidence / UNBLINDING).exists()
    write_jsonl(reconciled, good)
    assert summarize(evidence) == 0
    assert (evidence / UNBLINDING).is_file()


def test_summarize_refuses_duplicate_rows_even_on_the_legacy_route(evidence):
    graded = rows(evidence, set(range(27)))
    write_jsonl(evidence.parent / "grades.jsonl", [*graded, graded[0]])  # winning slot twice
    assert summarize(evidence) == 2
    assert not (evidence / UNBLINDING).exists()
    assert verify_grade_seals(evidence).status == "LEGACY_UNSEALED"


def test_seal_verifier_rejects_duplicate_reconciled_rows(evidence):
    graded = rows(evidence, set(range(27)))
    seal_grades(evidence, "grader-a", graded, sealed_at_utc="2026-11-17T10:00:00Z")
    record_unblinding(evidence, at_utc="2026-11-17T11:00:00Z")
    reconciled = write_jsonl(evidence.parent / "grades.jsonl", [*graded, graded[0]])
    report = verify_grade_seals(evidence, reconciled)
    assert report.status == "INVALID"
    assert any("more than once" in f for f in report.failures)


def test_repeat_summarize_over_identical_bytes_is_explicit_and_writes_nothing(evidence, capsys):
    seal_grades(evidence, "grader-a", rows(evidence, set(range(27))))
    assert summarize(evidence) == 0
    before = _outputs(evidence)
    capsys.readouterr()
    assert summarize(evidence) == 0
    assert "ALREADY SUMMARIZED" in capsys.readouterr().out
    assert _outputs(evidence) == before


def test_changed_input_or_record_after_unblinding_is_refused(evidence, capsys):
    reconciled = write_jsonl(evidence.parent / "grades.jsonl", rows(evidence, set(range(27))))
    assert summarize(evidence) == 0
    before = _outputs(evidence)
    write_jsonl(reconciled, rows(evidence, set(range(28))))  # legacy route: a changed grade
    capsys.readouterr()
    assert summarize(evidence) == 2
    assert "NOT UNBLINDED" in capsys.readouterr().out
    assert _outputs(evidence) == before
    write_jsonl(reconciled, rows(evidence, set(range(27))))
    summary = evidence.parent / "stage-a-1-sealed" / "summary.json"
    summary.write_bytes(summary.read_bytes().replace(b'"k":27', b'"k":28'))
    assert summarize(evidence) == 2  # an altered published record refuses


def test_failure_midway_through_publication_leaves_a_coherent_retry(evidence, monkeypatch):
    from kedalion.bringup import evidence as evidence_module

    write_jsonl(evidence.parent / "grades.jsonl", rows(evidence, set(range(27))))

    def boom(*_args, **_kwargs):
        raise OSError("disk full")

    with monkeypatch.context() as patch:
        patch.setattr(evidence_module, "write_sha256sums", boom)
        with pytest.raises(OSError):
            summarize(evidence)
    unblinding = (evidence / UNBLINDING).read_bytes()
    assert not (evidence.parent / "stage-a-1-sealed").exists()  # no half-written archive
    with monkeypatch.context() as patch:
        patch.setattr(eval_cli, "record_measurement", boom)
        with pytest.raises(OSError):
            summarize(evidence)
    assert (evidence.parent / "stage-a-1-sealed" / "SHA256SUMS").is_file()
    assert not (evidence.parent.parent / "exit").exists()
    assert summarize(evidence) == 0
    assert (evidence / UNBLINDING).read_bytes() == unblinding  # no second timestamp
    assert (evidence.parent.parent / "exit" / "block1-08-stage-a-id.json").is_file()
    assert summarize(evidence) == 0


# Run 8 N2: a reconciled row must equal one whole sealed grade, not a field-wise mixture.


def _disagreeing_seals(folder):
    """grader-a: slot 0 a success with an intervention; grader-b: slot 0 a failure without."""
    first = rows(folder, {0})
    first[0]["intervened"] = True
    seal_grades(folder, "grader-a", first, sealed_at_utc="2026-11-17T10:00:00Z")
    seal_grades(folder, "grader-b", rows(folder, set()), sealed_at_utc="2026-11-17T10:00:00Z")
    return rows(folder, {0})  # success from grader-a, intervened from grader-b


def test_field_wise_mixture_of_two_graders_is_refused_at_summarize(evidence, capsys):
    write_jsonl(evidence.parent / "grades.jsonl", _disagreeing_seals(evidence))
    capsys.readouterr()
    assert summarize(evidence) == 2
    out = capsys.readouterr().out
    assert "NOT UNBLINDED slot 000" in out and "no single sealed grade" in out
    assert not (evidence / UNBLINDING).exists()


def test_field_wise_mixture_and_changed_duration_are_invalid_offline(evidence):
    mixed = _disagreeing_seals(evidence)
    record_unblinding(evidence, at_utc="2026-11-17T11:00:00Z")
    report = verify_grade_seals(evidence, write_jsonl(evidence.parent / "mixed.jsonl", mixed))
    assert report.status == "INVALID"
    assert any("slot 000" in f and "no single sealed grade" in f for f in report.failures)
    shorter = rows(evidence, set())
    shorter[1]["duration_s"] = 12.0  # sealed 50.0 by both graders
    report = verify_grade_seals(evidence, write_jsonl(evidence.parent / "short.jsonl", shorter))
    assert report.status == "INVALID"
    assert any("slot 001" in f and "duration_s" in f for f in report.failures)
    # Each whole sealed record, from either grader, is accepted.
    for name, graded in (("a", _first_seal_rows(evidence)), ("b", rows(evidence, set()))):
        path = write_jsonl(evidence.parent / f"{name}.jsonl", graded)
        assert verify_grade_seals(evidence, path).status == "SEALED"


def _first_seal_rows(folder):
    return json.loads((folder / GRADES_DIR / "grader-a.json").read_bytes())["rows"]


def test_reconciled_row_naming_a_sealed_grader_must_equal_that_graders_row(evidence):
    _disagreeing_seals(evidence)
    record_unblinding(evidence, at_utc="2026-11-17T11:00:00Z")
    # grader-b's whole record, attributed to grader-a: matches a seal, but not the named one.
    path = write_jsonl(evidence.parent / "named.jsonl", rows(evidence, set()), grader="grader-a")
    report = verify_grade_seals(evidence, path)
    assert report.status == "INVALID"
    assert any("slot 000" in f and "grader-a" in f for f in report.failures)
    path = write_jsonl(evidence.parent / "named.jsonl", rows(evidence, set()), grader="grader-b")
    assert verify_grade_seals(evidence, path).status == "SEALED"


@pytest.mark.parametrize("duration", [float("nan"), float("inf"), -1.0, True, "50"])
def test_non_finite_or_non_numeric_duration_is_refused(evidence, duration):
    graded = rows(evidence, set())
    graded[2]["duration_s"] = duration
    with pytest.raises(GradeSealError, match="duration_s"):
        seal_grades(evidence, "grader-a", graded)
    write_jsonl(evidence.parent / "grades.jsonl", graded)
    assert summarize(evidence) == 2  # also on the legacy (unsealed) route
    assert not (evidence / UNBLINDING).exists()
