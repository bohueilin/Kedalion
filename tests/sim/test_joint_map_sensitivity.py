"""D-P / D-Q numerical experiment against planted truth; no sealed physical records."""

from pathlib import Path

import pytest

from kedalion.stats import wilson_interval

ROOT = Path(__file__).resolve().parents[2]


def arguments(**changes):
    return (
        dict(
            seed=23, trials=1, audit_poses=4, noise_sd_mm=0.0, bias_mm=(0.0, 0.0, 0.0), max_poses=20
        )
        | changes
    )


def test_exact_control_uses_real_fit_and_reports_independent_audit():
    from kedalion.sim.joint_map_sensitivity import run_study

    first = run_study(ROOT, **arguments())
    assert first == run_study(ROOT, **arguments())
    assert first["scope"] == "SIMULATION_ONLY"
    assert first["counts"] == {
        "requested": 1,
        "eligible": 1,
        "accepted": 1,
        "refused_by_reason": {},
    }
    row = first["trial_results"][0]
    assert row["acceptance"] == "accepted" and row["poses"] == {
        "fit": 8,
        "validation": 8,
        "audit": 4,
    }
    assert row["min_audit_distance_to_capture_steps"] > 1
    assert set(row["audit_max_mm"]) >= {
        "gripperframe",
        "fixed_jaw_sph_tip1",
        "moving_jaw_sph_tip3",
        "camera_box2_corner7",
    }
    assert len(row["audit_max_mm"]) == 23 and max(row["audit_max_mm"].values()) < 1e-5
    stats = first["accepted_audit_any_landmark_above_reference"]
    assert (stats["k"], stats["n"], stats["wilson95"]) == (0, 1, list(wilson_interval(0, 1)))
    assert first["reference_mm"] == 15.0


def test_common_bias_moves_all_measurements_but_not_audit_truth():
    from kedalion.sim.joint_map_sensitivity import run_study

    clean = run_study(ROOT, **arguments())["trial_results"][0]
    biased = run_study(ROOT, **arguments(bias_mm=(4.0, 0.0, 0.0)))["trial_results"][0]
    assert biased["acceptance"] == "accepted"
    assert biased["capture_posture_sha256"] == clean["capture_posture_sha256"]
    assert biased["audit_posture_sha256"] == clean["audit_posture_sha256"]
    assert biased["measured_xyz_sha256"] != clean["measured_xyz_sha256"]
    assert biased["audit_max_mm"]["gripperframe"] > clean["audit_max_mm"]["gripperframe"]


def test_seeded_independent_noise_and_refused_trial_denominators():
    from kedalion.sim.joint_map_sensitivity import run_study

    base = run_study(ROOT, **arguments())
    report = run_study(ROOT, **arguments(noise_sd_mm=1000.0))
    raw = report["trial_results"][0]
    assert raw["measured_xyz_sha256"] != base["trial_results"][0]["measured_xyz_sha256"]
    assert report["counts"]["eligible"] == 1 and report["counts"]["accepted"] == 0
    assert sum(report["counts"]["refused_by_reason"].values()) == 1
    assert raw["audit_max_mm"] is None
    assert report["accepted_audit_any_landmark_above_reference"] == {
        "k": 0,
        "n": 0,
        "rate": None,
        "wilson95": None,
    }
    assert report["model"]["noise_sd_mm_per_axis"] == 1000.0


def test_audit_budget_never_changes_the_points_seen_by_fit():
    from kedalion.sim.joint_map_sensitivity import run_study

    a = run_study(ROOT, **arguments(noise_sd_mm=1.0))["trial_results"][0]
    b = run_study(ROOT, **arguments(noise_sd_mm=1.0, audit_poses=7, max_poses=23))["trial_results"][
        0
    ]
    assert a["fit_max_mm"] == b["fit_max_mm"] and a["validation_max_mm"] == b["validation_max_mm"]
    assert a["measured_xyz_sha256"] == b["measured_xyz_sha256"]
    assert a["audit_posture_sha256"] != b["audit_posture_sha256"]


@pytest.mark.parametrize(
    "override",
    [
        {"max_poses": 19},
        {"seed": -1},
        {"trials": False},
        {"audit_poses": 0},
        {"noise_sd_mm": float("nan")},
        {"noise_sd_mm": -1},
        {"bias_mm": (1.0, 2.0)},
        {"bias_mm": (0.0, 0.0, float("inf"))},
    ],
)
def test_bad_inputs_or_declared_work_limit_fail_before_model_load(override, monkeypatch):
    from kedalion.sim import joint_map_sensitivity as study

    monkeypatch.setattr(study, "load_arm", lambda *_: pytest.fail("invalid work ran the model"))
    with pytest.raises(ValueError):
        study.run_study(ROOT, **arguments(**override))


def test_reproduction_binds_generator_and_production_fit_sources():
    from kedalion.bringup import joint_map
    from kedalion.sim import identification
    from kedalion.sim import joint_map_sensitivity as study
    from kedalion.sim.model import file_sha256

    result = study.run_study(ROOT, **arguments())
    source = result["model"]["source_sha256"]
    for module in (study, identification, joint_map):
        assert source[module.__name__] == file_sha256(module.__file__)
