"""Exercise the offline D-V draft commands without any recording or owner choices."""

import json

import pytest

from kedalion.sim import replay_prereg


def test_template_exposes_all_choices_without_selecting_owner_values(
    tmp_path, capsys, residual_draft
):
    assert replay_prereg.main(["template"]) == 0
    template = json.loads(capsys.readouterr().out)
    assert template.keys() == residual_draft.keys()
    assert template["thresholds"].keys() == residual_draft["thresholds"].keys()
    assert all(
        t == {"rms_deg": None, "basis": None, "reference": None}
        for t in template["thresholds"].values()
    )
    assert template["min_scored_ticks"] is None
    assert template["held_out_sessions"] == []
    path = tmp_path / "draft.json"
    path.write_text(json.dumps(template))
    assert replay_prereg.main(["validate", str(path)]) == 2
    assert list(tmp_path.iterdir()) == [path]


def test_complete_spec_validates_without_freezing(tmp_path, capsys, residual_draft):
    path = tmp_path / "draft.json"
    path.write_text(json.dumps(residual_draft))
    assert replay_prereg.main(["validate", str(path)]) == 0
    assert "VALID" in capsys.readouterr().out
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("regime", "contact"),
        ("action_field", "a_raw"),
        ("state_field", "a_clamped"),
        ("recording_mode", "TELEOP"),
        ("register_profile", "TELEOP_RECORD"),
        ("alignment_rule", "TBD-measure"),
        ("source_rule", "  "),
        ("segment_rule", None),
        ("min_segment_ticks", True),
        ("min_held_out_segments", 0),
        ("min_scored_ticks", -1),
        ("min_held_out_sessions", 2),
        ("development_sessions", ["s-held"]),
        ("held_out_sessions", ["s-held", "s-held"]),
        ("development_sessions", ["s-dev", "s-dev"]),
        ("held_out_sessions", []),
        ("frozen_at_utc", "2000-01-01T00:00:00Z"),
    ],
)
def test_refuses_unresolved_or_inconsistent_choices(tmp_path, residual_draft, field, value):
    residual_draft[field] = value
    path = tmp_path / "draft.json"
    path.write_text(json.dumps(residual_draft))
    assert replay_prereg.main(["validate", str(path)]) == 2


@pytest.mark.parametrize("problem", ["missing", "jaw", "bool", "zero", "basis", "reference", "nan"])
def test_each_body_joint_requires_a_supported_positive_bound(tmp_path, residual_draft, problem):
    thresholds = residual_draft["thresholds"]
    key = "right_wrist_roll.pos"
    if problem == "missing":
        del thresholds[key]
    elif problem == "jaw":
        thresholds["right_gripper.pos"] = thresholds[key]
    elif problem == "basis":
        thresholds[key]["basis"] = "unknown"
    elif problem == "reference":
        thresholds[key]["reference"] = "TBD-measure"
    else:
        thresholds[key]["rms_deg"] = {"bool": True, "zero": 0, "nan": float("nan")}[problem]
    path = tmp_path / "draft.json"
    path.write_text(json.dumps(residual_draft))
    assert replay_prereg.main(["validate", str(path)]) == 2


def test_duplicate_json_field_refuses_even_if_values_agree(tmp_path, residual_draft):
    path = tmp_path / "draft.json"
    data = json.dumps(residual_draft)
    path.write_text('{"action_field":"a_clamped",' + data[1:])
    assert replay_prereg.main(["validate", str(path)]) == 2


def test_rms_threshold_must_exceed_the_encoder_quantization_floor(tmp_path, capsys, residual_draft):
    from math import sqrt

    from kedalion.safety.units import RESOLUTION

    residual_draft["thresholds"]["left_elbow_flex.pos"]["rms_deg"] = 360 / RESOLUTION / sqrt(12)
    path = tmp_path / "draft.json"
    path.write_text(json.dumps(residual_draft))
    assert replay_prereg.main(["validate", str(path)]) == 2
    assert "rms_deg" in capsys.readouterr().err


def test_scorer_rules_are_opt_in_and_leave_every_owner_choice_blank(tmp_path, capsys):
    from kedalion.sim.replay_study_inputs import ALIGNMENT_RULE, SEGMENT_RULE, SOURCE_RULE

    assert replay_prereg.main(["template"]) == 0
    blank = json.loads(capsys.readouterr().out)
    rules = {
        "source_rule": SOURCE_RULE,
        "segment_rule": SEGMENT_RULE,
        "alignment_rule": ALIGNMENT_RULE,
    }
    assert all(blank[field] is None for field in rules)
    assert replay_prereg.main(["template", "--scorer-rules"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result == blank | rules
    path = tmp_path / "draft.json"
    path.write_text(json.dumps(result))
    assert replay_prereg.main(["validate", str(path)]) == 2
    assert list(tmp_path.iterdir()) == [path]
