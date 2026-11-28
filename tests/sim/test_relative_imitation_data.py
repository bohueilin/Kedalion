"""Split, twin assignment and native target-window controls on generated trajectories."""

import numpy as np
import pytest


def dataset():
    # Deliberately interleave groups and sibling directions.
    group = np.array([8, 10, 8, 9, 10, 9])
    direction = np.array([-1, 1, 1, -1, -1, 1])
    t = np.arange(4)[None, :, None]
    ep = np.arange(6)[:, None, None]
    paired = np.tile(10 * ep + t, (1, 1, 12)).astype(float)
    structured = paired.copy()
    structured[:, :, 6:] = 0
    receiver = structured.copy()
    labels = np.tile(100 * ep + t, (1, 1, 3)).astype(float)
    return dict(
        group=group,
        direction=direction,
        train_mask=group != 10,
        paired=paired,
        structured=structured,
        receiver=receiver,
        labels=labels,
    )


def test_terminal_chunk_repeats_last_frame_and_swaps_only_inside_the_same_training_group():
    from kedalion.sim.relative_imitation_data import RelativeImitationData

    data = RelativeImitationData.from_arrays(dataset())
    src = data.training_batch(np.array([3, 5, 15]), feature="paired", swap_twins=True)
    # Training order is episodes [0,2,3,5]; indices select (episode,frame) (0,3),(2,1),(5,3).
    assert src.episode.tolist() == [0, 2, 5]
    assert src.label_episode.tolist() == [2, 0, 3]
    assert src.frame.tolist() == [3, 1, 3]
    assert src.padding.tolist() == [[False, True, True], [False, False, False], [False, True, True]]
    np.testing.assert_array_equal(
        src.raw_target[:, :, 0], [[203, 203, 203], [1, 2, 3], [303, 303, 303]]
    )
    np.testing.assert_array_equal(src.raw_state[:, 0], [3, 21, 53])
    np.testing.assert_array_equal(data.group[src.episode], data.group[src.label_episode])
    np.testing.assert_array_equal(data.direction[src.episode], -data.direction[src.label_episode])
    assert src.raw_target.dtype == src.raw_state.dtype == np.float32


def test_archived_scaler_is_training_only_and_substitutes_one_for_exact_constant_coordinates():
    from kedalion.sim.relative_imitation_data import RelativeImitationData

    frames = dataset()
    orig = RelativeImitationData.from_arrays(frames)
    sc = orig.scaler("structured")
    assert sc["rows"] == 16
    assert sc["groups"] == [8, 9]
    assert sc["constant_state_coordinates"] == list(range(6, 12))
    assert sc["state_scale"][6:] == [1.0] * 6
    truth = frames["structured"][frames["train_mask"]].astype(np.float64)
    np.testing.assert_array_equal(sc["state_mean"], truth.mean(axis=(0, 1)).astype(np.float32))
    for field in ["paired", "structured", "receiver", "labels"]:
        frames[field][~frames["train_mask"]] += 11111
    changed = RelativeImitationData.from_arrays(frames)
    assert changed.scaler("structured") == sc
    new = changed.training_batch(np.array([3]), feature="structured", swap_twins=False)
    old = orig.training_batch(np.array([3]), feature="structured", swap_twins=False)
    np.testing.assert_array_equal(new.raw_target, old.raw_target)


@pytest.mark.parametrize(
    "case",
    [
        "leaked_twin",
        "duplicate_direction",
        "missing_twin",
        "bad_labels",
        "nonfinite",
        "non_boolean",
    ],
)
def test_invalid_source_split_or_array_is_refused(case):
    from kedalion.sim.relative_imitation_data import RelativeImitationData

    frames = dataset()
    if case == "leaked_twin":
        frames["train_mask"][2] = False
    elif case == "duplicate_direction":
        frames["direction"][2] = -1
    elif case == "missing_twin":
        frames["group"][4] = 123
    elif case == "bad_labels":
        frames["labels"] = frames["labels"][:, :3]
    elif case == "nonfinite":
        frames["paired"][2, 2, 2] = np.nan
    else:
        frames["train_mask"] = frames["train_mask"].astype(np.int64)
    with pytest.raises(ValueError):
        RelativeImitationData.from_arrays(frames)


@pytest.mark.parametrize(
    "bad",
    [np.array([16]), np.array([-1]), np.array([0.5]), np.array([[0]]), np.array([], dtype=int)],
)
def test_invalid_flat_training_rows_refuse(bad):
    from kedalion.sim.relative_imitation_data import RelativeImitationData

    data = RelativeImitationData.from_arrays(dataset())
    with pytest.raises(ValueError, match="rows"):
        data.training_batch(bad, feature="paired", swap_twins=False)


def test_unsigned_native_row_ids_preserve_terminal_frame_indices():
    from kedalion.sim.relative_imitation_data import RelativeImitationData

    data = RelativeImitationData.from_arrays(dataset())
    example = data.training_batch(
        np.array([15], dtype=np.uint64), feature="paired", swap_twins=False
    )
    assert example.raw_target[0, :, 0].tolist() == [503.0, 503.0, 503.0]
