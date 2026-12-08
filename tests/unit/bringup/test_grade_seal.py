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
from kedalion.bringup.grade_seal import main as verify_main
from kedalion.evidence.canonical import canonical_json_bytes, sha256_hex
from tests.unit.bringup.test_eval_cli import write_returned_slots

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
    write_returned_slots(folder)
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


@pytest.mark.parametrize("sealed", [True, False])
def test_unblinding_binds_exact_reconciled_bytes_with_or_without_seals(evidence, sealed):
    original = rows(evidence, set())
    replacement = rows(evidence, set(range(27)))
    if sealed:
        for label, grades in (("grader-a", original), ("grader-b", replacement)):
            seal_grades(evidence, label, grades, sealed_at_utc=STAMP)
    path = write_jsonl(evidence.parent / "grades.jsonl", original)
    record_unblinding(
        evidence, at_utc=UNBLINDED, reconciled_grades_sha256=sha256_hex(path.read_bytes())
    )
    assert verify_grade_seals(evidence, path).status == ("SEALED" if sealed else "LEGACY_UNSEALED")
    write_jsonl(path, replacement)
    result = verify_grade_seals(evidence, path)
    assert result.status == "INVALID"
    assert any("reconciled_grades_sha256" in reason for reason in result.failures)
    assert verify_grade_seals(evidence).status == "INVALID"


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


# Run 8 N4: malformed grading inputs give a structured refusal (INVALID or exit 2), never a
# traceback; times are parsed as strict UTC stamps and compared as instants.

STAMP = "2026-11-17T10:00:00Z"
UNBLINDED = "2026-11-17T11:00:00Z"


def _sealed(folder, sealed_at=STAMP):
    seal_grades(folder, "grader-a", rows(folder, set()), sealed_at_utc=sealed_at)
    return folder / GRADES_DIR / "grader-a.json"


def _rewrite(path, change):
    seal = json.loads(path.read_bytes())
    change(seal)
    path.write_bytes(canonical_json_bytes(seal) + b"\n")


def _bound(folder):
    seal = folder / GRADES_DIR / "grader-a.json"
    return {"grade_seals": {seal.name: sha256_hex(seal.read_bytes())}}


UNBLINDING_RECORDS = {
    "not json": lambda bound: b"{not json",
    "not an object": lambda bound: b"[]",
    "seals not a mapping": lambda bound: canonical_json_bytes(
        {"unblinded_at_utc": UNBLINDED, "grade_seals": list(bound["grade_seals"])}
    ),
    "digest not a string": lambda bound: canonical_json_bytes(
        {"unblinded_at_utc": UNBLINDED, "grade_seals": dict.fromkeys(bound["grade_seals"], 7)}
    ),
    "no unblinding time": lambda bound: canonical_json_bytes(bound),
    "duplicate key": lambda bound: (
        b'{"unblinded_at_utc":"2026-11-17T09:00:00Z",'
        + canonical_json_bytes(bound | {"unblinded_at_utc": UNBLINDED})[1:]
    ),
    "unexpected key": lambda bound: canonical_json_bytes(
        bound | {"unblinded_at_utc": UNBLINDED, "note": "added later"}
    ),
    "entry outside grades/": lambda bound: canonical_json_bytes(
        {
            "unblinded_at_utc": UNBLINDED,
            "grade_seals": bound["grade_seals"] | {"../schedule.json": "0" * 64},
        }
    ),
}


@pytest.mark.parametrize("case", sorted(UNBLINDING_RECORDS))
def test_malformed_unblinding_record_is_invalid_without_traceback(evidence, capsys, case):
    _sealed(evidence)
    (evidence / UNBLINDING).write_bytes(UNBLINDING_RECORDS[case](_bound(evidence)))
    report = verify_grade_seals(evidence)
    assert report.status == "INVALID"
    assert any(UNBLINDING in f for f in report.failures)
    capsys.readouterr()
    assert verify_main(["--evidence-dir", str(evidence)]) == 1
    assert capsys.readouterr().out.startswith("INVALID")
    before = (evidence / UNBLINDING).read_bytes()
    write_jsonl(evidence.parent / "grades.jsonl", rows(evidence, set()))  # equals the seal
    assert summarize(evidence) == 2  # a retry refuses; the record is left as found
    assert "NOT UNBLINDED unblinding.json" in capsys.readouterr().out
    assert (evidence / UNBLINDING).read_bytes() == before


@pytest.mark.parametrize(
    ("sealed_at", "after"),
    [
        ("2026-11-17T11:00:00.5Z", True),  # lexically before 11:00:00Z, an instant after it
        ("2026-11-17T11:00:00.000Z", False),  # the same instant, written differently
        ("2026-11-17T10:59:59.999999Z", False),
    ],
)
def test_seal_time_is_compared_as_an_instant(evidence, sealed_at, after):
    _sealed(evidence, sealed_at)
    record_unblinding(evidence, at_utc=UNBLINDED)
    report = verify_grade_seals(evidence)
    assert (report.status, any("sealed after" in f for f in report.failures)) == (
        "INVALID" if after else "SEALED",
        after,
    )


@pytest.mark.parametrize(
    "stamp",
    ["2026-11-17T12:00:00+01:00", "2026-02-30T10:00:00Z", "yesterday", "", None, 1763373600],
)
def test_seal_without_a_strict_utc_stamp_is_invalid(evidence, stamp):
    path = _sealed(evidence)
    if stamp is None:
        _rewrite(path, lambda seal: seal.pop("sealed_at_utc"))
    else:
        _rewrite(path, lambda seal: seal.update(sealed_at_utc=stamp))
    record_unblinding(evidence, at_utc=UNBLINDED)
    report = verify_grade_seals(evidence)
    assert report.status == "INVALID"
    assert any("grader-a.json" in f and "sealed_at_utc" in f for f in report.failures)


def test_writers_refuse_a_stamp_that_is_not_strict_utc(evidence):
    with pytest.raises(GradeSealError, match="sealed_at_utc"):
        _sealed(evidence, "2026-11-17T10:00:00+00:00")
    assert not (evidence / GRADES_DIR / "grader-a.json").exists()
    _sealed(evidence)
    with pytest.raises(GradeSealError, match="unblinded_at_utc"):
        record_unblinding(evidence, at_utc="2026-11-17 11:00")
    assert not (evidence / UNBLINDING).exists()


SEAL_CONTENTS = {
    "not json": lambda content: b"{not json",
    "not an object": lambda content: b"[]",
    "duplicate key": lambda content: b'{"grader_id":"grader-z",' + content[1:],
    "nonfinite duration": lambda content: content.replace(b"50.0", b"NaN", 1),
}


@pytest.mark.parametrize("case", sorted(SEAL_CONTENTS))
def test_malformed_seal_is_invalid_without_traceback(evidence, case):
    path = _sealed(evidence)
    path.write_bytes(SEAL_CONTENTS[case](path.read_bytes()))
    record_unblinding(evidence, at_utc=UNBLINDED)
    report = verify_grade_seals(evidence)
    assert report.status == "INVALID"
    assert any(f.startswith("grader-a.json") for f in report.failures)


def test_seal_with_an_invalid_grader_id_is_invalid(evidence):
    path = _sealed(evidence)
    seal = json.loads(path.read_bytes()) | {"grader_id": 5}
    (path.parent / "5.json").write_bytes(canonical_json_bytes(seal) + b"\n")
    record_unblinding(evidence, at_utc=UNBLINDED)
    report = verify_grade_seals(evidence)
    assert (report.status, report.graders) == ("INVALID", ["grader-a"])
    assert any(f.startswith("5.json") and "grader id" in f for f in report.failures)


def test_unreadable_schedule_is_invalid_without_traceback(evidence):
    _sealed(evidence)
    record_unblinding(evidence, at_utc=UNBLINDED)
    (evidence / "schedule.json").write_bytes(b"{not json")
    report = verify_grade_seals(evidence)
    assert report.status == "INVALID"
    assert any("schedule.json" in f for f in report.failures)


def _duplicate_key_line(row):
    """`success` given twice: a lenient reader keeps the last (the sealed) value."""
    return '{"success": true, ' + json.dumps(row)[1:] + "\n"


@pytest.mark.parametrize("tail", ["{not json\n", "[1, 2]\n", "duplicate key", "missing file"])
def test_malformed_reconciled_grades_are_invalid_offline(evidence, tail):
    graded = rows(evidence, set())
    _sealed(evidence)
    record_unblinding(evidence, at_utc=UNBLINDED)
    path = evidence.parent / "grades.jsonl"
    last = _duplicate_key_line(graded[-1]) if tail == "duplicate key" else tail
    if tail != "missing file":
        path.write_text("".join(json.dumps(r) + "\n" for r in graded[:-1]) + last)
    report = verify_grade_seals(evidence, path)
    assert report.status == "INVALID"
    assert any("grades" in f for f in report.failures)


def test_summarize_refuses_a_duplicate_key_grade_line(evidence):
    graded = rows(evidence, set(range(27)))
    reconciled = evidence.parent / "grades.jsonl"
    reconciled.write_text(
        "".join(json.dumps(r) + "\n" for r in graded[:-1]) + _duplicate_key_line(graded[-1])
    )
    assert summarize(evidence) == 2
    assert not (evidence / UNBLINDING).exists()


def test_boolean_order_is_not_slot_zero(evidence):
    graded = rows(evidence, set())
    graded[0]["order"] = False
    with pytest.raises(GradeSealError, match="order"):
        seal_grades(evidence, "grader-b", graded)
    assert not (evidence / GRADES_DIR / "grader-b.json").exists()
    _sealed(evidence)
    record_unblinding(evidence, at_utc=UNBLINDED)
    report = verify_grade_seals(evidence, write_jsonl(evidence.parent / "g.jsonl", graded))
    assert report.status == "INVALID"
    assert any("order" in f for f in report.failures)


def test_a_missing_duration_is_not_a_zero_duration(evidence):
    sealed = rows(evidence, set())
    sealed[0]["duration_s"] = 0.0
    del sealed[1]["duration_s"]
    seal_grades(evidence, "grader-a", sealed, sealed_at_utc=STAMP)
    record_unblinding(evidence, at_utc=UNBLINDED)
    kept = verify_grade_seals(evidence, write_jsonl(evidence.parent / "g.jsonl", sealed))
    assert kept.status == "SEALED"
    swapped = [dict(r) for r in sealed]
    del swapped[0]["duration_s"]
    swapped[1]["duration_s"] = 0.0
    report = verify_grade_seals(evidence, write_jsonl(evidence.parent / "s.jsonl", swapped))
    assert report.status == "INVALID"
    assert any("slot 000" in f and "duration_s" in f for f in report.failures)
    assert any("slot 001" in f and "duration_s" in f for f in report.failures)


def _seal_cli(folder, path, grader="grader-a"):
    argv = ["seal-grades", "--evidence-dir", str(folder), "--grader-id", grader]
    return eval_cli.main([*argv, "--grades", str(path)])


@pytest.mark.parametrize("tail", ["{not json\n", "[1, 2]\n", "duplicate key", "missing file"])
def test_seal_grades_cli_refuses_malformed_rows_without_writing(evidence, capsys, tail):
    graded = rows(evidence, set())
    path = evidence.parent / "own.jsonl"
    last = _duplicate_key_line(graded[-1]) if tail == "duplicate key" else tail
    if tail != "missing file":
        path.write_text("".join(json.dumps(r) + "\n" for r in graded[:-1]) + last)
    assert _seal_cli(evidence, path) == 2
    assert "NOT SEALED" in capsys.readouterr().out
    assert not (evidence / GRADES_DIR / "grader-a.json").exists()


def test_seal_grades_cli_refuses_unrepresentable_integer_duration(evidence, capsys):
    graded = rows(evidence, set())
    graded[0]["duration_s"] = 10**400
    path = write_jsonl(evidence.parent / "own.jsonl", graded)
    assert _seal_cli(evidence, path) == 2
    output = capsys.readouterr().out
    assert "NOT SEALED" in output and "duration_s" in output
    assert not (evidence / GRADES_DIR / "grader-a.json").exists()


def test_seal_grades_cli_is_write_once(evidence, capsys):
    path = write_jsonl(evidence.parent / "own.jsonl", rows(evidence, set()))
    assert _seal_cli(evidence, path) == 0
    before = (evidence / GRADES_DIR / "grader-a.json").read_bytes()
    write_jsonl(path, rows(evidence, set(range(30))))
    capsys.readouterr()
    assert _seal_cli(evidence, path) == 2
    assert "NOT SEALED grader-a: already sealed" in capsys.readouterr().out
    assert (evidence / GRADES_DIR / "grader-a.json").read_bytes() == before
    with pytest.raises(GradeSealError, match="already sealed"):
        seal_grades(evidence, "grader-a", rows(evidence, set()))
    assert _seal_cli(evidence, path, grader="../grader") == 2


@pytest.mark.parametrize("operation", ["seal", "summarize"])
def test_interrupted_one_use_write_can_retry_without_a_partial_record(
    evidence, monkeypatch, operation
):
    from contextlib import contextmanager

    grades = rows(evidence, set(range(27)))
    write_jsonl(evidence.parent / "grades.jsonl", grades)
    target = evidence / (UNBLINDING if operation == "summarize" else "grades/grader-a.json")
    original_open = Path.open

    @contextmanager
    def interrupted(handle):
        class ShortWrite:
            def write(self, data):
                handle.write(data[:1])
                raise OSError("interrupted write")

        with handle:
            yield ShortWrite()

    def faulty_open(path, mode="r", *args, **kwargs):
        handle = original_open(path, mode, *args, **kwargs)
        if path.is_relative_to(evidence) and mode in ("xb", "wb"):
            return interrupted(handle)
        return handle

    with monkeypatch.context() as patch:
        patch.setattr(Path, "open", faulty_open)
        with pytest.raises(OSError, match="interrupted write"):
            if operation == "summarize":
                summarize(evidence)
            else:
                seal_grades(evidence, "grader-a", grades)
    assert not target.exists()
    if operation == "summarize":
        assert summarize(evidence) == 0
    else:
        assert seal_grades(evidence, "grader-a", grades) == target
    assert isinstance(json.loads(target.read_bytes()), dict)
