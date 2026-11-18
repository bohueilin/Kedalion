"""Follow the real PARK command limiter through synthetic S9 responses."""

from pathlib import Path

import pytest

from kedalion.sim.cage import CageResult


def simple(values):
    x = values["joint"]
    return CageResult(
        {"inter_arm": x - 1}, ["inter_arm:a|b"] if x == 1 else [], "HOLD" if x == 1 else "OK"
    )


def test_clear_endpoints_can_hide_an_intermediate_hold_and_keep_its_location():
    from kedalion.sim.park_path_study import command_path

    samples = command_path({"joint": 0.0}, {"joint": 2.0}, {"joint": 1.0}, 5, simple)
    assert [r["tick"] for r in samples] == [0, 1, 2]
    assert [r["goal"]["joint"] for r in samples] == [0.0, 1.0, 2.0]
    assert [r["response"] for r in samples] == ["OK", "HOLD", "OK"]
    assert samples[1]["min_distance_m"] == {"inter_arm": 0.0}


def test_timeout_tick_does_not_add_an_unsent_target():
    from kedalion.sim.park_path_study import command_path

    rows = command_path({"joint": 0.0}, {"joint": 2.0}, {"joint": 1.0}, 2, simple)
    assert [r["goal"]["joint"] for r in rows] == [0, 1]
    still = command_path({"joint": 2.0}, {"joint": 2.0}, {"joint": 1.0}, 3, simple)
    assert len(still) == 1


def test_pinned_model_report_preserves_all_draws_and_keeps_physical_claims_open():
    from kedalion.sim.park_path_study import study

    result = study(Path(__file__).resolve().parents[2], seed=1904, starts=6)
    assert result["scope"] == "SIMULATION_ONLY" and result["deployment_permission"] == "NONE"
    assert result["setup"]["mapping_status"] == {
        "left": "identity-assumption",
        "right": "identity-assumption",
    }
    assert len(result["runs"]) == 6 and [row["draw"] for row in result["runs"]] == list(range(6))
    assert (
        result["counts"]["draws"]
        == result["counts"]["excluded_start_hold"] + result["counts"]["eligible_starts"]
    )
    assert result["counts"]["eligible_starts"] == sum(
        result["counts"][key]
        for key in ("completed_with_interior_hold", "completed_without_interior_hold", "timed_out")
    )
    assert set(result["config_sha256"]) == {
        "configs/safety/limits.yaml",
        "configs/sim/cage.yaml",
        "configs/sim/joint_mapping.yaml",
    }
    assert result["engine"]["mujoco_version"] == "3.17.0"
    witness = result["runs"][5]
    assert witness["outcome"] == "CROSSED_HOLD" and witness["all_pairs_reproduced"]
    assert "table_link" in witness["first_interior_hold"]["hold_classes"]
    for row in result["runs"]:
        assert len(row["start"]) == 12
        if row["outcome"] == "START_HOLD":
            assert row["commands_checked"] == 0 and row["first_interior_hold"] is None
        if row["first_interior_hold"] is not None:
            sample = row["first_interior_hold"]
            assert 0 < sample["tick"] <= row["commands_checked"]
            assert sample["response"] == "HOLD" and sample["hold_classes"]
            assert len(sample["goal"]) == 12


def test_refuses_an_empty_study():
    from kedalion.sim.park_path_study import study

    with pytest.raises(ValueError, match="positive"):
        study(Path("."), seed=0, starts=0)
