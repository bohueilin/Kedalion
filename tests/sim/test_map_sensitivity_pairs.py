"""Paired study comparisons must preserve refusals and the accepted intersection."""

import copy

import pytest

from kedalion.sim import joint_map_sensitivity as runs


@pytest.fixture(scope="module")
def scenario(repo_root):
    return runs.run_study(
        repo_root, seed=17, trials=3, audit_poses=2, noise_sd_mm=0, bias_mm=[0, 0, 0], max_poses=54
    )


def refused(row):
    row.update(
        acceptance="refused", reason="position_residual", audit_max_mm=None, validation_max_mm=16.0
    )


def counts(doc):
    from collections import Counter

    rows = doc["trial_results"]
    doc["counts"] = {
        "requested": len(rows),
        "eligible": sum(r["eligible"] for r in rows),
        "accepted": sum(r["acceptance"] == "accepted" for r in rows),
        "refused_by_reason": dict(
            Counter(r["reason"] for r in rows if r["acceptance"] == "refused")
        ),
    }


def test_keeps_both_directions_of_selection_and_uses_only_the_accepted_intersection(scenario):
    from kedalion.sim.map_sensitivity_pairs import compare

    a, b = copy.deepcopy(scenario), copy.deepcopy(scenario)
    refused(a["trial_results"][0])
    refused(b["trial_results"][1])
    for r in b["trial_results"]:
        if r["audit_max_mm"] is not None:
            r["audit_max_mm"]["gripperframe"] = 21.0
    b["model"]["shared_translation_mm"] = [4, 0, 0]
    counts(a)
    counts(b)
    result = compare(a, b)
    assert result["outcomes"] == {
        "both_accepted": 1,
        "only_first": 1,
        "only_second": 1,
        "both_refused": 0,
    }
    assert result["accepted_intersection"]["n_trials"] == 1
    assert result["accepted_intersection"]["crossed_above_reference"] == 1
    assert result["accepted_intersection"]["median_delta_worst_mm"] == pytest.approx(21)
    assert [r["trial"] for r in result["pairs"] if r["delta_worst_mm"] is None] == [0, 1]


@pytest.mark.parametrize(
    "change", ["seed", "posture", "n", "engine", "index", "counts", "negative", "missing_point"]
)
def test_rejects_unpaired_or_invalid_sources(scenario, change):
    from kedalion.sim.map_sensitivity_pairs import compare

    second = copy.deepcopy(scenario)
    row = second["trial_results"][0]
    if change == "seed":
        second["seed"] += 1
    elif change == "posture":
        row["audit_posture_sha256"] = "a" * 64
    elif change == "n":
        second["trial_results"].pop()
    elif change == "engine":
        second["model"]["numpy"] = "different"
    elif change == "index":
        row["trial"] = 1
    elif change == "counts":
        second["counts"]["accepted"] = 0
    elif change == "negative":
        row["audit_max_mm"]["gripperframe"] = -1
    elif change == "missing_point":
        row["audit_max_mm"].pop("gripperframe")
    with pytest.raises(ValueError):
        compare(scenario, second)


def test_no_jointly_accepted_trials_have_no_conditional_delta(scenario):
    from kedalion.sim.map_sensitivity_pairs import compare

    b = copy.deepcopy(scenario)
    for row in b["trial_results"]:
        refused(row)
    counts(b)
    out = compare(scenario, b)
    assert out["outcomes"]["only_first"] == 3
    assert out["accepted_intersection"]["median_delta_worst_mm"] is None


def test_same_seed_model_and_error_inputs_cannot_pair_different_measurement_draws(scenario):
    from kedalion.sim.map_sensitivity_pairs import compare

    other = copy.deepcopy(scenario)
    other["trial_results"][2]["measured_xyz_sha256"] = "d" * 64
    with pytest.raises(ValueError, match="measurement"):
        compare(scenario, other)


def test_cli_carries_both_input_byte_hashes(scenario, tmp_path, capsys):
    import hashlib
    import json

    from kedalion.sim.map_sensitivity_pairs import main

    a, b = tmp_path / "first.json", tmp_path / "second.json"
    a.write_text(json.dumps(scenario))
    b.write_text(json.dumps(scenario, indent=2))
    assert main([str(a), str(b)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["source_sha256"] == {
        key: hashlib.sha256(path.read_bytes()).hexdigest()
        for key, path in (("first", a), ("second", b))
    }
    assert result["outcomes"]["both_accepted"] == 3
