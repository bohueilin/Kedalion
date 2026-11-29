"""A first grade can carry a portable, ordered whole-presentation identity."""

import pytest

from kedalion.evidence.canonical import canonical_json_line, strict_json_loads
from tests.unit.bringup import test_task1_milestones as fixture


def make(tmp_path, monkeypatch, *, change=None, historic=(), varied=False):
    from kedalion.bringup.task1_clip_review import FIELD, bind_rows

    media = tmp_path / "exports"
    media.mkdir()
    for n, data in (("first.mp4", b"first"), ("renamed.mp4", b"first"), ("other.mp4", b"other")):
        (media / n).write_bytes(data)
    seal = fixture.seal_grades

    def bind(block, grader, rows, **kw):
        slots = strict_json_loads((block / "schedule.json").read_bytes())
        names = ["first.mp4", "renamed.mp4", "other.mp4"]
        second_role = "left_wrist"
        inv = []
        for s, name in zip(slots, names, strict=True):
            views = [{"role": "overhead", "file": name}, {"role": second_role, "file": "other.mp4"}]
            if name == "other.mp4":
                views[1]["file"] = "first.mp4"
            if varied and name == "renamed.mp4":
                views.reverse()
            inv.append({"order": s["order"], "alias": s["alias"], "views": views})
        new = bind_rows(block, grader, rows, inv, media, tmp_path / "rubric.json")
        assert FIELD not in rows[0]
        if grader == "ada" and change:
            change(new[0][FIELD])
        for i in historic:
            del new[i][FIELD]
        return seal(block, grader, new, **kw)

    monkeypatch.setattr(fixture, "seal_grades", bind)
    return fixture.prepare(tmp_path), media


def report(ctx):
    from kedalion.bringup.task1_clip_review import clip_report

    (repo, block, rubric, commit), media = ctx
    return clip_report(block, repo, commit, rubric, media)


def test_interrater_and_duplicate_stimulus_have_separate_denominators(tmp_path, monkeypatch):
    ctx = make(tmp_path, monkeypatch)
    got = report(ctx)
    assert got["first_votes"] == {"declared_and_verified": 6}
    same = got["distinct_slots_same_grader"]
    assert (same["possible_pairs"], same["comparable_pairs"], same["disagreements"]) == (6, 2, 2)
    assert {tuple(p["orders"]) for p in same["pairs"]} == {(0, 1)}
    assert {p["grader"] for p in same["pairs"]} == {"ada", "bea"}
    assert got["same_slot_different_graders"]["possible_pairs"] == 3
    assert got["same_slot_different_graders"]["comparable_pairs"] == 3
    assert got["same_slot_different_graders"]["disagreements"] == 2
    assert set(got["sources_sha256"]) >= {"rubric", "grades/ada.json", "unblinding.json"}
    assert got["scheduled_slots"] == 3


def test_view_sequence_is_part_of_identity(tmp_path, monkeypatch):
    got = report(make(tmp_path, monkeypatch, varied=True))
    assert got["distinct_slots_same_grader"]["comparable_pairs"] == 0
    assert got["same_slot_different_graders"]["comparable_pairs"] == 3


@pytest.mark.parametrize(
    "tamper,expected", [("missing", "media_missing"), ("changed", "media_changed")]
)
def test_archived_media_loss_preserves_the_denominator(tmp_path, monkeypatch, tamper, expected):
    ctx = make(tmp_path, monkeypatch, historic=[2])
    path = ctx[1] / "first.mp4"
    if tamper == "missing":
        path.unlink()
    else:
        path.write_bytes(b"new recording")
    got = report(ctx)
    assert got["first_votes"] == {expected: 2, "declared_and_verified": 2, "legacy_unbound": 2}
    assert got["distinct_slots_same_grader"]["comparable_pairs"] == 0


@pytest.mark.parametrize(
    "key,value", [("order", 1), ("alias", "other"), ("rubric_sha256", "0" * 64)]
)
def test_first_grade_declaration_cannot_move_between_slots_or_rubrics(
    tmp_path, monkeypatch, key, value
):
    got = report(make(tmp_path, monkeypatch, change=lambda binding: binding.update({key: value})))
    assert got["first_votes"]["invalid_declaration"] == 1
    assert got["distinct_slots_same_grader"]["comparable_pairs"] == 1


def test_legacy_seal_cannot_be_enriched_after_the_fact(tmp_path):
    from kedalion.bringup.task1_clip_review import bind_rows

    ctx = fixture.prepare(tmp_path)
    got = report((ctx, tmp_path))
    assert got["first_votes"] == {"legacy_unbound": 6}
    assert got["distinct_slots_same_grader"]["possible_pairs"] == 6
    assert got["distinct_slots_same_grader"]["comparable_pairs"] == 0
    with pytest.raises(ValueError, match="unblinding"):
        bind_rows(ctx[1], "extra", [], [], tmp_path, ctx[2])


@pytest.mark.parametrize(
    "bad", ["escape", "link", "empty", "slice", "role", "file", "alias", "order"]
)
def test_bind_rejects_unreviewable_media_or_wrong_slot(tmp_path, bad):
    from kedalion.bringup.task1_clip_review import bind_rows

    block = tmp_path / "block"
    block.mkdir()
    (block / "schedule.json").write_bytes(canonical_json_line([{"order": 0, "alias": "blind"}]))
    clip = tmp_path / "clip.mp4"
    clip.write_bytes(b"synthetic")
    rubric = tmp_path / "rubric.json"
    rubric.write_bytes(canonical_json_line(fixture.RUBRIC))
    views = [{"role": "overhead", "file": "clip.mp4"}]
    slots = [{"order": 0, "alias": "blind", "views": views}]
    if bad == "escape":
        views[0]["file"] = "../clip.mp4"
    if bad == "link":
        (tmp_path / "link.mp4").symlink_to(clip)
        views[0]["file"] = "link.mp4"
    if bad == "empty":
        clip.write_bytes(b"")
    if bad == "slice":
        views[0]["start_s"] = 2.5
    if bad in ("role", "file"):
        (tmp_path / "copy.mp4").write_bytes(b"other")
        views.append(
            {
                "role": "wrist" if bad == "file" else "overhead",
                "file": "clip.mp4" if bad == "file" else "copy.mp4",
            }
        )
    if bad == "order":
        slots[0]["order"] = False
    if bad == "alias":
        slots[0]["alias"] = "unrelated"
    with pytest.raises(ValueError):
        bind_rows(block, "ada", [{"order": 0, "alias": "blind"}], slots, tmp_path, rubric)


def test_cli_exclusive_output_and_malformed_inventory_leave_original_input(tmp_path):
    from kedalion.bringup.task1_clip_review import main

    block = tmp_path / "block"
    block.mkdir()
    row = {"order": 0, "alias": "a"}
    (block / "schedule.json").write_bytes(canonical_json_line([row]))
    grades = tmp_path / "first.jsonl"
    original = canonical_json_line(row)
    grades.write_bytes(original)
    rubric = tmp_path / "rubric"
    rubric.write_bytes(canonical_json_line(fixture.RUBRIC))
    bundle = tmp_path / "inventory.json"
    bundle.write_bytes(
        canonical_json_line([row | {"views": [{"role": "overhead", "file": "view.mp4"}]}])
    )
    out = tmp_path / "prepared.jsonl"
    args = [
        "bind",
        "--block",
        str(block),
        "--grader",
        "a",
        "--grades",
        str(grades),
        "--inventory",
        str(bundle),
        "--media-root",
        str(tmp_path),
        "--rubric",
        str(rubric),
        "--out",
        str(out),
    ]
    assert main(args) == 2
    assert not out.exists()
    (tmp_path / "view.mp4").write_bytes(b"test-movie-bytes")
    assert main(args) == 0
    saved = out.read_bytes()
    assert main(args) == 2
    assert out.read_bytes() == saved
    assert grades.read_bytes() == original


def test_declared_stimulus_lower_bound_counts_votes_in_each_grader_group(tmp_path, monkeypatch):
    report_data = report(make(tmp_path, monkeypatch))
    bounds = report_data["agreement_with_declared_media"]
    assert bounds["sealed_first_votes"] == 6
    assert bounds["eligible_first_votes"] == 6
    assert bounds["minimum_score_mismatches"] == 2
    assert bounds["grader_stimulus_groups"] == 4
    assert bounds["mixed_score_groups"] == 2
    assert bounds["votes_in_mixed_groups"] == 4
    assert bounds["minimum_stage_mismatches"] == {
        "grasp": 0,
        "handover_accepted": 1,
        "seated": 2,
        "rotated_past_mark": 1,
    }
    assert {g["grader"]: g["minimum_score_mismatches"] for g in bounds["graders"]} == {
        "ada": 1,
        "bea": 1,
    }


def test_no_bound_when_legacy_grade_or_unavailable_milestones(tmp_path, monkeypatch):
    ctx = make(tmp_path, monkeypatch, historic=[0, 1, 2])
    summary = report(ctx)["agreement_with_declared_media"]
    assert summary["eligible_first_votes"] == 0
    assert summary["minimum_score_mismatches"] is None
    assert all(v is None for v in summary["minimum_stage_mismatches"].values())
    assert summary["sealed_first_votes"] == 6


def test_malformed_milestone_is_reported_as_missing_for_bound(tmp_path, monkeypatch):
    from kedalion.bringup.task1_clip_review import bind_rows

    def incomplete(block, grader, rows, inventory, media_root, rubric):
        rows = bind_rows(block, grader, rows, inventory, media_root, rubric)
        if grader == "ada":
            rows[0]["task1_milestones"]["seated"] = True
            rows[0]["task1_milestones"]["grasp"] = False
        return rows

    monkeypatch.setattr("kedalion.bringup.task1_clip_review.bind_rows", incomplete)
    got = report(make(tmp_path, monkeypatch))
    assert got["first_votes"] == {"declared_and_verified": 6}
    assert got["agreement_with_declared_media"]["eligible_first_votes"] == 5
    assert got["agreement_with_declared_media"]["minimum_score_mismatches"] == 1
    assert got["distinct_slots_same_grader"]["comparable_pairs"] == 1
