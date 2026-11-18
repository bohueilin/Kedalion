"""Table 7d reports use a committed rubric reference and independently sealed cumulative votes."""

import json
import os
import subprocess
from dataclasses import asdict

import pytest

from kedalion.bringup.evaluation import derive_schedule
from kedalion.bringup.grade_seal import record_unblinding, seal_grades
from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from kedalion.experiments.spec import freeze
from tests.unit.test_experiment_freeze import _spec

STAGES = ["grasp", "handover_accepted", "seated", "rotated_past_mark"]
RUBRIC = {
    "schema_id": "kedalion.task1-milestone-rubric.v1",
    "task": "task1-portafilter-replica",
    "stages": STAGES,
    "seated_tolerance_deg": 15,
    "grading_instructions": "Fixture rubric.",
}


def grade(progress):
    return dict(zip(STAGES, [i < progress for i in range(4)], strict=True))


def prepare(root, *, change=None, aa=False):
    repo, block = root / "checkout", root / "block"
    repo.mkdir()
    block.mkdir()
    rubric = root / "rubric.json"
    rubric.write_bytes(canonical_json_line(RUBRIC))
    if change == "unrecognized_rubric":
        rubric.write_text("some other rubric")
    plan = {
        "experiment_spec": "experiments/task1.json",
        "condition": "ID",
        "checkpoints": [{"sha256": "c" * 64}] * (2 if aa else 1),
        "ic_ids": ["ic-00", "ic-01", "ic-02"],
        "n_per_alias": 3,
        "schedule_seed": 1,
        "alias_seed": 2,
    }
    _, draw = derive_schedule(plan)
    slots = [asdict(s) for s in draw]
    ics = [s["ic_id"] for s in slots if s["alias"] == "alias-a"]
    digest = sha256_hex(rubric.read_bytes())
    spec = _spec(
        rubric_sha256=digest,
        conditions=[dict(name="ID", schedule=ics)],
        aa_schedule=ics if aa else None,
        frozen_at_utc="2030-01-04T04:00:00Z" if change == "late_spec" else "2030-01-01T04:00:00Z",
    )
    frozen = repo / plan["experiment_spec"]
    freeze(spec, frozen)

    def git(*args, **kwargs):
        return subprocess.check_output(["git", "-C", str(repo), *args], **kwargs).decode().strip()

    git("init", "-q")
    git("add", "--", plan["experiment_spec"])
    stamp = "2030-01-04T05:00:00Z" if change == "late_commit" else "2030-01-01T05:00:00Z"
    env = os.environ | {"GIT_COMMITTER_DATE": stamp, "GIT_AUTHOR_DATE": stamp}
    git(
        "-c",
        "user.name=Fixture",
        "-c",
        "user.email=test@example.org",
        "commit",
        "--no-gpg-sign",
        "-qm",
        "freeze",
        env=env,
    )
    oid = git("rev-parse", "HEAD")
    plan["experiment_spec_sha256"] = (
        spec.digest() if change == "semantic_file_digest" else sha256_hex(frozen.read_bytes())
    )
    (block / "plan.json").write_bytes(canonical_json_line(plan))
    (block / "schedule.json").write_bytes(canonical_json_line(slots))
    votes = {}
    for g in ("ada", "bea"):
        votes[g] = []
        for index, slot in enumerate(slots):
            value = [2 if g == "ada" else 1, 4 if g == "ada" else 3, 0][index % 3]
            row = dict(
                order=slot["order"],
                alias=slot["alias"],
                success=value == 4,
                intervened=False,
                fault=False,
                timed_out=False,
                duration_s=3.0,
                grader=g,
            )
            row["task1_milestones"] = grade(value)
            if change in {"legacy", "missing"} and (
                change == "legacy" or g == "bea" and index == 0
            ):
                del row["task1_milestones"]
            if g == "ada" and index == 1:
                if change == "invalid_tuple":
                    row["task1_milestones"]["grasp"] = False
                if change == "inconsistent_success":
                    row["task1_milestones"]["rotated_past_mark"] = False
            votes[g].append(row)
        seal_grades(block, g, votes[g], sealed_at_utc="2030-01-03T01:00:00Z")
    rolls = block / "rollouts"
    rolls.mkdir()
    for slot in slots:
        i = slot["order"]
        (rolls / f"slot_{i:03d}.json").write_bytes(
            canonical_json_line(
                dict(
                    **slot,
                    started_at_utc=f"2030-01-02T01:{i:02d}:00Z",
                    ended_at_utc=f"2030-01-02T01:{i:02d}:15Z",
                    checkpoint_sha256="c" * 64,
                )
            )
        )
    merged = [dict(row) for row in votes["ada"]]
    if change == "mixed":
        # B's milestones in A's record; binary fields of slot 1 differ between graders.
        merged[1]["task1_milestones"] = votes["bea"][1]["task1_milestones"]
    if change == "missing_final":
        merged[0].pop("task1_milestones")
    output = block / "grades.jsonl"
    output.write_bytes(b"".join(canonical_json_line(row) for row in merged))
    record_unblinding(
        block,
        at_utc="2030-01-04T01:00:00Z",
        reconciled_grades_sha256=None
        if change == "unbound_join"
        else sha256_hex(output.read_bytes()),
    )
    return repo, block, rubric, oid


def run(files):
    from kedalion.bringup.task1_milestones import milestone_report

    repo, block, rubric, oid = files
    return milestone_report(block, repo, oid, rubric)


def test_counts_stages_from_each_first_seal_and_explicit_join(tmp_path):
    files = prepare(tmp_path)
    result = run(files)
    assert result["condition"] == "ID" and result["status"] == "REPORTED"
    provenance = result["prospectivity"]
    assert provenance["freeze_commit"] == files[3]
    assert provenance["rubric_sha256"] == sha256_hex(files[2].read_bytes())
    assert provenance["spec_file_sha256"] != provenance["spec_semantic_sha256"]
    assert provenance["scope"] == "supplied_block_only"
    individual = result["individual"]
    a = individual["ada"]["alias-a"]
    assert a["scheduled"] == 3 and a["graded"] == 3
    assert a["stage_counts"] == dict(zip(STAGES, [2, 2, 1, 1], strict=True))
    assert individual["bea"]["alias-a"]["stage_counts"] == dict(
        zip(STAGES, [2, 1, 1, 0], strict=True)
    )
    assert result["adjudicated"]["alias-a"] == a
    assert result["slots"][1]["final"]["supporting_graders"] == ["ada"]
    assert result["slots"][2]["final"]["score_0_to_4"] == 0


@pytest.mark.parametrize(
    "change",
    [
        "missing",
        "invalid_tuple",
        "inconsistent_success",
        "mixed",
        "missing_final",
        "unbound_join",
        "legacy",
    ],
)
def test_missing_or_untraceable_votes_do_not_become_zeros(tmp_path, change):
    result = run(prepare(tmp_path, change=change))
    if change == "missing":
        assert result["individual"]["bea"]["alias-a"]["graded"] == 2
    elif change in {"invalid_tuple", "inconsistent_success"}:
        assert result["individual"]["ada"]["alias-a"]["graded"] == 2
        assert result["adjudicated"]["alias-a"]["graded"] == 2
    elif change == "legacy":
        assert result["individual"]["ada"]["alias-a"]["graded"] == 0
        assert result["status"] == "UNAVAILABLE"
        assert result["adjudicated"]["alias-a"]["stage_counts"] == dict.fromkeys(STAGES, None)
    else:
        assert result["adjudicated"]["alias-a"]["graded"] == (0 if change == "unbound_join" else 2)
    assert result["status"] != "REPORTED"
    assert any(
        x["final"]["reason"] or any(g["reason"] for g in x["votes"].values())
        for x in result["slots"]
    )


def test_aa_reports_two_aliases_without_pooling(tmp_path):
    result = run(prepare(tmp_path, aa=True))
    assert result["block_kind"] == "A/A"
    assert {k: v["scheduled"] for k, v in result["adjudicated"].items()} == {
        "alias-a": 3,
        "alias-b": 3,
    }


@pytest.mark.parametrize(
    "change",
    [
        "late_spec",
        "late_commit",
        "semantic_file_digest",
        "unrecognized_rubric",
        "changed_rubric",
        "wrong_commit",
        "swapped_record",
        "postdated_grades",
    ],
)
def test_refuses_unsupported_or_posthoc_evidence(tmp_path, change):
    repo, block, rubric, oid = prepare(tmp_path, change=change)
    if change == "changed_rubric":
        rubric.write_bytes(rubric.read_bytes() + b"\n")
    if change == "wrong_commit":
        oid = "HEAD"
    if change in {"swapped_record", "postdated_grades"}:
        path = block / "rollouts/slot_000.json"
        row = json.loads(path.read_bytes())
        if change == "swapped_record":
            row["alias"] = "other"
        else:
            row["ended_at_utc"] = "2030-01-10T00:00:00Z"
        path.write_bytes(canonical_json_line(row))
    with pytest.raises(ValueError):
        run((repo, block, rubric, oid))


def test_template_and_real_cli_flags(tmp_path, capsys):
    from kedalion.bringup.task1_milestones import main

    assert main(["template"]) == 0
    template = json.loads(capsys.readouterr().out)
    assert template.keys() == RUBRIC.keys()
    assert template["stages"] == STAGES and template["seated_tolerance_deg"] == 15
    repo, block, rubric, oid = prepare(tmp_path)
    assert (
        main(
            [
                "report",
                "--evidence-dir",
                str(block),
                "--repo",
                str(repo),
                "--freeze-commit",
                oid,
                "--rubric",
                str(rubric),
            ]
        )
        == 0
    )
    assert json.loads(capsys.readouterr().out)["status"] == "REPORTED"
