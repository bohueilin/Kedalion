"""Account for actual complete native train batches and per-epoch excluded anchors."""

import pytest


def test_shuffled_full_batches_half_epoch_and_original_omissions_are_observed():
    from kedalion.bringup.broader_rgb_exposure import epoch_exposure

    r = epoch_exposure([[0, 2], [4, 1], [2, 3]], source_frames=5, batch_size=2, updates=3)
    assert r["sampled_anchors"] == 6 and r["unique_anchors"] == 5
    assert r["epochs"] == [
        {
            "epoch": 0,
            "complete": True,
            "first_update": 1,
            "last_update": 2,
            "observed_anchors": 4,
            "unseen_original_indices": [3],
        },
        {
            "epoch": 1,
            "complete": False,
            "first_update": 3,
            "last_update": 3,
            "observed_anchors": 2,
            "unseen_original_indices": [0, 1, 4],
        },
    ]
    assert r["complete_epoch_omissions"] == 1 and r["unfinished_epoch_unseen"] == 3


@pytest.mark.parametrize(
    "rows,n,b,k",
    [
        ([[0, 1], [1, 2]], 5, 2, 2),
        ([[0, 1], [2]], 5, 2, 2),
        ([[0, True]], 5, 2, 1),
        ([[0, 5]], 5, 2, 1),
        ([[0, 1]], 5, 2, 2),
        ([[0, 1]], 1, 2, 1),
    ],
)
def test_refuses_short_duplicate_cross_population_and_incomplete_exposures(rows, n, b, k):
    from kedalion.bringup.broader_rgb_exposure import epoch_exposure

    with pytest.raises(ValueError):
        epoch_exposure(rows, source_frames=n, batch_size=b, updates=k)
