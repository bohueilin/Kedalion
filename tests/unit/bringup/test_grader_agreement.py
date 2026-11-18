"""Agreement between first sealed votes in one synthetic scheduled block (design §3.7)."""

import json

import pytest

from kedalion.bringup.grade_seal import OUTCOME_FIELDS, record_unblinding, seal_grades
from kedalion.evidence.canonical import canonical_json_line, sha256_hex


def report(directory, reconciled=None):
    from kedalion.bringup.grader_agreement import grader_agreement

    return grader_agreement(directory, reconciled)


def prepare(directory, graders=("ada", "bea"), n=4, unblind=True):
    schedule = [dict(order=i, alias=["left", "right"][i % 2]) for i in range(n)]
    (directory / "schedule.json").write_bytes(canonical_json_line(schedule))
    for label in graders:
        votes = []
        for s in schedule:
            i = s["order"]
            votes.append(
                dict(
                    **s,
                    success=(i < 2 if label == "ada" else i == 0),
                    intervened=(i % 2 == int(label == "bea")),
                    fault=False,
                    timed_out=(label == "ada"),
                    duration_s=2.0,
                )
            )
        # The matching slot id, not the file row position, pairs independent votes.
        seal_grades(
            directory,
            label,
            list(reversed(votes)) if label == "bea" else votes,
            sealed_at_utc="2030-01-01T01:00:00Z",
        )
    reconciled = directory / "grades.jsonl"
    first = (
        json.loads((directory / "grades" / f"{graders[0]}.json").read_bytes())["rows"]
        if graders
        else []
    )
    reconciled.write_bytes(b"".join(canonical_json_line(row) for row in first))
    if unblind:
        record_unblinding(
            directory,
            at_utc="2030-01-02T01:00:00Z",
            reconciled_grades_sha256=sha256_hex(reconciled.read_bytes()),
        )
    return reconciled


def test_named_pairs_read_original_seals_and_report_observed_and_expected(tmp_path):
    prepare(tmp_path)
    before = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    result = report(tmp_path)
    assert result["seal_status"] == "SEALED"
    assert result["status"] == "REPORTED"
    assert result["scheduled_slots"] == 4
    assert sorted(result["sources_sha256"]) == [
        "grades.jsonl",
        "grades/ada.json",
        "grades/bea.json",
        "schedule.json",
        "unblinding.json",
    ]
    assert result["sources_sha256"] == {
        p.relative_to(tmp_path).as_posix(): sha256_hex(content) for p, content in before.items()
    }
    (pair,) = result["pairs"]
    assert pair["graders"] == ["ada", "bea"]
    fields = pair["all_slots"]
    assert set(fields) == set(OUTCOME_FIELDS)
    assert fields["success"]["counts"] == {
        "false_false": 2,
        "false_true": 0,
        "true_false": 1,
        "true_true": 1,
    }
    assert fields["success"]["agree"] == 3 and fields["success"]["n"] == 4
    assert fields["success"]["agreement_percent"] == 75.0
    assert fields["success"]["expected_agreement"] == 0.5
    assert fields["success"]["cohen_kappa"] == 0.5
    assert (
        fields["success"]["agreement_wilson95"][0]
        < 0.75
        < fields["success"]["agreement_wilson95"][1]
    )
    assert fields["intervened"]["cohen_kappa"] == -1.0
    assert fields["fault"]["cohen_kappa"] is None
    assert fields["fault"]["kappa_unavailable"] == "constant_identical_labels"
    assert fields["fault"]["agreement_percent"] == 100.0
    assert fields["timed_out"]["cohen_kappa"] == 0.0
    by_alias = pair["by_alias"]
    assert by_alias["left"]["success"]["n"] == by_alias["right"]["success"]["n"] == 2
    assert by_alias["left"]["success"]["cohen_kappa"] == 1.0
    assert by_alias["right"]["success"]["cohen_kappa"] == 0.0
    assert before == {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}


def test_three_graders_each_have_a_named_pair(tmp_path):
    prepare(tmp_path, ("c", "bea", "ada"))
    assert [p["graders"] for p in report(tmp_path)["pairs"]] == [
        ["ada", "bea"],
        ["ada", "c"],
        ["bea", "c"],
    ]


def test_solo_and_no_seals_have_no_agreement_estimate(tmp_path):
    prepare(tmp_path, ("solo",))
    solo = report(tmp_path)
    assert solo["status"] == "SOLO_FALLBACK" and solo["graders"] == ["solo"]
    assert solo["pairs"] == []
    legacy = tmp_path / "historical"
    legacy.mkdir()
    (legacy / "schedule.json").write_bytes((tmp_path / "schedule.json").read_bytes())
    legacy_result = report(legacy)
    assert legacy_result["status"] == "LEGACY_UNSEALED"
    assert legacy_result["scheduled_slots"] == 4 and legacy_result["pairs"] == []


def test_empty_schedule_has_no_percent_or_kappa(tmp_path):
    prepare(tmp_path, n=0)
    scores = report(tmp_path)["pairs"][0]["all_slots"]["success"]
    assert scores["n"] == 0
    assert (
        scores["agreement_percent"] is scores["expected_agreement"] is scores["cohen_kappa"] is None
    )
    assert scores["agreement_wilson95"] is None
    assert scores["kappa_unavailable"] == "zero_slots"


@pytest.mark.parametrize(
    "problem",
    [
        "changed_vote",
        "changed_reconciled",
        "missing_reconciled",
        "lost_seal",
        "pre_unblind",
        "aggregate_dir",
    ],
)
def test_refuses_invalid_block_without_statistics(tmp_path, capsys, problem):
    from kedalion.bringup.grader_agreement import main

    grades = prepare(tmp_path, unblind=problem != "pre_unblind")
    if problem == "changed_vote":
        path = tmp_path / "grades/bea.json"
        row = json.loads(path.read_bytes())
        row["rows"][0]["success"] = not row["rows"][0]["success"]
        path.write_bytes(canonical_json_line(row))
    elif problem == "changed_reconciled":
        grades.write_bytes(grades.read_bytes() + b"\n")
    elif problem == "missing_reconciled":
        grades.unlink()
    elif problem == "lost_seal":
        (tmp_path / "grades/bea.json").unlink()
    directory = tmp_path if problem != "aggregate_dir" else tmp_path / "parent-bundle"
    if problem == "aggregate_dir":
        (directory / "grading/evaluation").mkdir(parents=True)
    assert main(["--evidence-dir", str(directory)]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "REFUSED" in captured.err


def test_cli_accepts_external_reconciliation_and_freezes_no_outcome(tmp_path, capsys):
    from kedalion.bringup.grader_agreement import main

    evidence = tmp_path / "evaluation"
    evidence.mkdir()
    grades = prepare(evidence).rename(tmp_path / "owner-joined.jsonl")
    assert main(["--evidence-dir", str(evidence), "--grades", str(grades)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert len(result["pairs"]) == 1
    assert "verdict" not in result


def test_attribution_in_first_vote_must_match_the_personal_seal(tmp_path):
    grade = dict(
        order=0,
        alias="alias-a",
        success=True,
        intervened=False,
        fault=False,
        timed_out=False,
        grader="reconciled",
    )
    (tmp_path / "schedule.json").write_bytes(
        canonical_json_line([{"order": 0, "alias": "alias-a"}])
    )
    for grader in ("observer-a", "observer-b"):
        seal_grades(tmp_path, grader, [grade], sealed_at_utc="2030-01-01T00:00:00Z")
    record_unblinding(tmp_path, at_utc="2030-01-02T00:00:00Z")
    with pytest.raises(ValueError, match="grader"):
        report(tmp_path)
