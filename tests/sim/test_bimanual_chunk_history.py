import numpy as np
import pytest


def fixture(mode):
    obs = np.arange(2 * 5 * 12, dtype=float).reshape(2, 5, 12)
    step = 1 if mode == "fresh0" else 3
    issue = np.arange(0, 5, step)
    ticks = np.arange(5)
    h = ticks % 3 if mode == "fifo3" else np.zeros(5, dtype=int)
    chunks = np.arange(2 * len(issue) * 3 * 3, dtype=float).reshape(2, len(issue), 3, 3)
    return dict(
        mode=mode,
        observations=obs,
        issue_ticks=issue,
        issue_observations=obs[:, issue].copy(),
        chunks=chunks,
        used_issue_tick=issue[ticks // step],
        horizon=h,
        selected=chunks[:, ticks // step, h].copy(),
    )


@pytest.mark.parametrize(
    "mode,heads", [("fresh0", [10, 0, 0]), ("repeat0", [10, 0, 0]), ("fifo3", [4, 4, 2])]
)
def test_bimanual_history_credits_only_reached_heads_in_short_final_chunk(mode, heads):
    from kedalion.sim.bimanual_chunk_history import history_report

    result = history_report(**fixture(mode))
    assert result["uses_by_horizon"] == heads
    assert result["uses"] == 10
    assert result["unconsumed_final_fifo_heads"] == (1 if mode == "fifo3" else 0)


@pytest.mark.parametrize("fault", ["stale", "reuse", "late", "action"])
def test_bimanual_ledger_catches_wrong_issue_or_action(fault):
    from kedalion.sim.bimanual_chunk_history import history_report

    item = fixture("fifo3")
    if fault == "stale":
        item["issue_observations"][:, 1] = item["observations"][:, 2]
    elif fault == "reuse":
        item["horizon"][2] = 1
    elif fault == "late":
        item["used_issue_tick"][2] = 3
    else:
        item["selected"][:, 4] += 1
    with pytest.raises(ValueError):
        history_report(**item)


def test_same_path_signed_staleness_and_head_terms_can_cancel():
    from kedalion.sim.bimanual_chunk_history import fifo_terms

    x = fixture("fifo3")
    ticks = np.arange(5)
    b = ticks // 3
    ref = x["chunks"][:, b, 0].copy()
    ref[:, 1] = x["selected"][:, 1]
    terms, stats = fifo_terms(x["chunks"], ref)
    np.testing.assert_array_equal(terms["head_rad"][:, 1], -terms["stale_rad"][:, 1])
    np.testing.assert_array_equal(terms["total_rad"][:, 1], 0)
    np.testing.assert_array_equal(terms["total_rad"], x["selected"] - ref)
    assert [k["steps"] for k in stats] == [4, 4, 2]
    assert stats[0]["mean_head_l2_rad"] == 0


def test_final_donor_state_comes_from_post_update_plant_measurement():
    from kedalion.sim.bimanual_chunk_history import donor_transitions

    snapshots = np.arange(36, dtype=float).reshape(6, 2, 3)
    observed = snapshots[:-1].transpose(1, 0, 2).copy()
    after = donor_transitions(observed, snapshots)
    np.testing.assert_array_equal(after[:, -1], snapshots[-1])
    with pytest.raises(ValueError, match="plant measurements"):
        donor_transitions(observed, snapshots[:-1])
    with pytest.raises(ValueError, match="plant measurements"):
        donor_transitions(observed, snapshots[::-1])
