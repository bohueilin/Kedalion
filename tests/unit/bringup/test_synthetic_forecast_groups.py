"""The independent native-forecast comparison keeps both signed episodes in each group."""

import numpy as np
import pytest


def fixture():
    groups = [7, 19]
    ticks = 4
    episodes = [14, 15, 38, 39]
    frames = [[e, t] for e in episodes for t in range(ticks)]
    labels = (
        np.asarray(frames, dtype=float)[:, 0, None] * 100
        + np.tile(np.arange(ticks), len(episodes))[:, None]
    )
    target = np.broadcast_to(labels, (len(frames), 3)).copy()
    forecast = np.repeat(target[:, None, :], 2, axis=1)
    return groups, frames, forecast, target


def test_forecast_denominators_and_target_offsets_stop_at_the_episode_end():
    from kedalion.bringup.synthetic_forecast_groups import proximal_error

    g, frames, pred, y = fixture()
    pred[-1, 1, :] = 1e7
    pred[7, 1, :] = -1e7
    n, error = proximal_error(g, frames, pred, y)
    assert n.tolist() == [8, 6]
    np.testing.assert_array_equal(error, [[0, 1], [0, 1]])


@pytest.mark.parametrize("change", ["reorder", "missing_twin", "partial", "nonfinite"])
def test_forecast_refuses_changed_membership_or_invalid_values(change):
    from kedalion.bringup.synthetic_forecast_groups import proximal_error

    g, frames, pred, y = fixture()
    if change == "reorder":
        frames[0], frames[4] = frames[4], frames[0]
    if change == "missing_twin":
        frames[4:8] = frames[:4]
    if change == "partial":
        frames, pred, y = frames[:-1], pred[:-1], y[:-1]
    if change == "nonfinite":
        pred[0, 0, 1] = np.nan
    with pytest.raises(ValueError):
        proximal_error(g, frames, pred, y)


def test_paired_contrast_resamples_intact_groups_and_preserves_direction():
    from kedalion.bringup.synthetic_forecast_groups import paired_degrees

    a = paired_degrees([1, 3, 9], [3, 4, 1], [1, 4, 5])
    assert a["groups"] == [1, 3, 9]
    assert a["delta_deg"] == [2, 0, -4]
    assert a["lower_tie_higher"] == [1, 1, 1]
    assert a["mean_deg"] == pytest.approx(-2 / 3)
    assert a["interval_95_deg"] == [-4, 2]
    assert paired_degrees([1, 3, 9], [0] * 3, [0] * 3)["draw_sha256"] == a["draw_sha256"]
    with pytest.raises(ValueError):
        paired_degrees([9, 1, 9], [3, 4, 1], [1, 4, 5])
