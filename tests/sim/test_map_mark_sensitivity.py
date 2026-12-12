"""Paired synthetic errors in measured joint-map references; all truth stays fixed."""

import math
from pathlib import Path

import pytest

from kedalion.sim import joint_map_sensitivity as base
from kedalion.sim.hygiene import ModelSettings
from kedalion.sim.model import file_sha256, load_arm

ROOT = Path(__file__).resolve().parents[2]
OPTIONS = dict(seed=1904, trials=1, audit_poses=4, max_poses=20, noise_sd_mm=0.0, bias_mm=[0, 0, 0])


def test_marks_use_signed_calibrated_degrees_and_model_jaw_radians():
    from kedalion.sim.identification import roll_map
    from kedalion.sim.map_mark_sensitivity import mark_readings

    settings = ModelSettings.from_yaml(ROOT / base.MODEL)
    _, truth = base._maps(load_arm(ROOT / settings.xml))
    reversed_roll = truth.model_copy(
        update={"wrist_roll": truth.wrist_roll.model_copy(update={"scale": -1.0})}
    )
    neutral = math.degrees(reversed_roll.wrist_roll.offset_rad)
    refs = mark_readings(reversed_roll, [4, -3, -5, 9])
    assert refs["wrist_roll_marks_deg"] == pytest.approx(
        {"neutral": neutral + 4, "positive_90": neutral - 90 - 3}
    )
    assert roll_map(refs["wrist_roll_marks_deg"])["scale"] == -1
    flipped = mark_readings(reversed_roll, [0, 180, 0, 0])
    assert roll_map(flipped["wrist_roll_marks_deg"])["scale"] == 1
    assert refs["gripper_endpoints_rad"] == pytest.approx(
        {
            "model_rad_at_0": truth.gripper.model_rad_at_0 - math.radians(5),
            "model_rad_at_100": truth.gripper.model_rad_at_100 + math.radians(9),
        }
    )


def test_pinned_fk_jaw_only_mark_changes_moving_tips_and_preserves_other_points():
    from kedalion.sim import map_mark_sensitivity as study

    r = study.run(ROOT, {"jaw": [0, 0, 0, 10], "roll_span": [0, 10, 0, 0]}, **OPTIONS)
    control = r["control"]
    # Legacy producer (and its seed stream) is the independently reproducible control.
    assert control == base.run_study(ROOT, **OPTIONS)
    jaw = r["scenarios"]["jaw"]
    raw = jaw["study"]["trial_results"][0]
    c = control["trial_results"][0]
    assert len(raw["audit_max_mm"]) == 23
    for key in ("capture_posture_sha256", "audit_posture_sha256", "measured_xyz_sha256"):
        assert raw[key] == c[key]
    assert jaw["study"]["model"]["map_truth"] == control["model"]["map_truth"]
    # These are two independent numerical fits; like the audit below, they may differ at roundoff.
    roundoff_mm = 4 * 1000 * math.ulp(1.0)
    assert abs(raw["fit_max_mm"] - c["fit_max_mm"]) <= roundoff_mm
    assert abs(raw["validation_max_mm"] - c["validation_max_mm"]) <= roundoff_mm
    for name, error in raw["audit_max_mm"].items():
        if name.startswith("moving_jaw"):
            assert error > 0.1  # planted model effect in mm, not an acceptance criterion
        else:
            # Independent numerical fits can differ at floating-point roundoff.
            assert abs(error - c["audit_max_mm"][name]) <= 4 * 1000 * math.ulp(1.0)
    assert set(jaw["paired"]["common_landmarks"]) == set(raw["audit_max_mm"])
    assert jaw["paired"]["all_accepted"]["candidate"]["landmark_max_mm"] == raw["audit_max_mm"]
    assert jaw["paired"]["all_accepted"]["control"]["n"] == 1
    assert jaw["paired"]["outcomes"] == {
        "both_accepted": 1,
        "control_only": 0,
        "candidate_only": 0,
        "both_refused": 0,
    }
    assert jaw["paired"]["groups"]["moving_jaw"]["n_common"] == 1
    assert r["scenarios"]["roll_span"]["study"]["trial_results"] == control["trial_results"]
    assert r["producer_sha256"] == file_sha256(study.__file__)
    assert jaw["owner_inputs"]["gripper_endpoints_rad"]["model_rad_at_100"] == pytest.approx(
        control["model"]["map_truth"]["gripper"]["model_rad_at_100"] + math.radians(10)
    )


def test_unusable_mark_refuses_without_moving_truth_or_dropping_trial():
    from kedalion.sim.map_mark_sensitivity import mark_readings, run

    settings = ModelSettings.from_yaml(ROOT / base.MODEL)
    _, truth = base._maps(load_arm(ROOT / settings.xml))
    baseline = mark_readings(truth, [0, 0, 0, 0])["wrist_roll_marks_deg"]
    # Subtract each original reading from itself. Adding -90 to positive_90 need
    # not yield the neutral reading bit-for-bit for a nonzero planted offset.
    errors = [-baseline["neutral"], -baseline["positive_90"], 0, 0]
    r = run(ROOT, {"coincident_roll": errors}, **OPTIONS)
    scenario = r["scenarios"]["coincident_roll"]
    assert scenario["paired"]["outcomes"]["control_only"] == 1
    assert scenario["study"]["counts"]["refused_by_reason"] == {"owner_reference": 1}
    row = scenario["study"]["trial_results"][0]
    assert row["audit_max_mm"] is None and "distinct" in row["detail"]
    assert scenario["paired"]["groups"]["camera_mount"]["n_common"] == 0


@pytest.mark.parametrize(
    "scenarios",
    [
        {},
        {"control": [0, 0, 0, 0]},
        {"bad": [1, 2]},
        {"bad": [1, 2, float("nan"), 3]},
        {"bad": [True, 0, 0, 0]},
    ],
)
def test_invalid_scenario_settings_refuse_before_study(scenarios, monkeypatch):
    from kedalion.sim import map_mark_sensitivity as study

    monkeypatch.setattr(
        base, "run_study", lambda *a, **k: pytest.fail("a rejected design ran the model")
    )
    with pytest.raises(ValueError):
        study.run(ROOT, scenarios, **OPTIONS)


def test_jaw_endpoint_overrides_leave_gripperframe_at_same_position_for_identical_body_map():
    from kedalion.sim.map_mark_sensitivity import mark_readings

    settings = ModelSettings.from_yaml(ROOT / base.MODEL)
    model = load_arm(ROOT / settings.xml)
    _, truth = base._maps(model)
    refs = mark_readings(truth, [0, 0, -5, 10])
    changed = truth.model_copy(
        update={"gripper": type(truth.gripper)(**refs["gripper_endpoints_rad"])}
    )
    samples = [
        {k + ".pos": v for k, v in zip(base.MOTORS, pose, strict=True)}
        for pose in [[7.0, -31.0, 56.0, 24.0, -2.0, 25.0], [-7.0, 31.0, -56.0, -24.0, 42.0, 81.0]]
    ]
    errors = base._audit(model, truth, changed, samples)
    assert errors["gripperframe"] == 0.0
    assert errors["fixed_jaw_sph_tip1"] == 0.0
    assert errors["moving_jaw_sph_tip1"] > 0


def test_pair_counts_both_selection_directions_and_refusals_with_no_shared_denominator():
    from copy import deepcopy

    from kedalion.sim.map_mark_sensitivity import _paired

    model = {"map_truth": "same pinned truth"}
    ok = {
        "poses": [8, 8, 32],
        "capture_posture_sha256": "q",
        "measured_xyz_sha256": "xyz",
        "audit_posture_sha256": "audit",
        "eligible": True,
        "audit_max_mm": None,
    }
    a = {
        "model": model,
        "seed": 1904,
        "reference_mm": 15,
        "trial_results": [dict(ok, trial=i) for i in range(3)],
    }
    b = deepcopy(a)
    b["model"]["fit_only_owner_reference_inputs"] = {"source": "changed"}
    from kedalion.sim.map_sensitivity_pairs import POINTS

    a["trial_results"][0]["audit_max_mm"] = dict.fromkeys(POINTS, 0.0)
    b["trial_results"][1]["audit_max_mm"] = dict.fromkeys(POINTS, 0.0)
    r = _paired(a, b)
    assert r["outcomes"] == {
        "control_only": 1,
        "candidate_only": 1,
        "both_refused": 1,
        "both_accepted": 0,
    }
    assert r["groups"]["gripperframe"]["median_paired_delta_mm"] is None
    assert r["all_accepted"]["control"]["n"] == r["all_accepted"]["candidate"]["n"] == 1
    b["trial_results"][2]["measured_xyz_sha256"] = "new_xyz"
    with pytest.raises(ValueError, match="differ"):
        _paired(a, b)


def test_cli_accepts_documented_signed_scenario_and_refuses_duplicate_names(capsys, monkeypatch):
    import json

    from kedalion.sim.map_mark_sensitivity import main

    monkeypatch.chdir(ROOT)
    args = [
        "--seed",
        "1904",
        "--trials",
        "1",
        "--audit-poses",
        "4",
        "--max-poses",
        "20",
        "--noise-sd-mm",
        "0",
        "--bias-mm",
        "0",
        "0",
        "0",
    ]
    plant = ["--scenario", "signed", "-10", "-10", "0", "10"]
    assert main(args + plant) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["scope"] == "SIMULATION_ONLY"
    assert result["scenarios"]["signed"]["planted_errors_deg"]["roll_neutral_deg"] == -10
    assert main(args + plant + plant) == 2
    captured = capsys.readouterr()
    assert not captured.out and "duplicate scenario" in captured.err
