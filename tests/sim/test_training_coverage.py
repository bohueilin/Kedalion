"""Count distinct training starts and keep each signed trajectory intact."""

import numpy as np
import pytest

from kedalion.sim.training_coverage import nested_training_groups, paired_episode_rows


def test_nested_groups_sample_starts_without_replacement_and_canonicalize_complete_pool():
    pool = [8, 3, 9, 1, 4, 2, 0, 5]
    counts = [2, 4, 8]
    first = nested_training_groups(pool, counts, heldout=[10, 11], seed=2791)
    repeat = nested_training_groups(pool[::-1], counts, heldout=[10, 11], seed=2791)
    other = nested_training_groups(pool, counts, heldout=[10, 11], seed=2792)
    assert first == repeat
    assert set(first[2]) < set(first[4]) < set(first[8])
    assert first[2] != other[2]
    assert first[8] == other[8] == tuple(sorted(pool))
    assert nested_training_groups(pool, counts, heldout=[10], seed=None)[4] == (0, 1, 2, 3)


@pytest.mark.parametrize(
    ("pool", "counts", "heldout"),
    [
        ([1, 1], [1], [9]),
        ([1, 2], [3], [9]),
        ([1, 2], [2, 1], [9]),
        ([1, 2], [1], [2]),
        ([1, 2], [1], []),
        ([True, 2], [1], [9]),
    ],
)
def test_refuses_invalid_rosters_or_leakage(pool, counts, heldout):
    with pytest.raises(ValueError):
        nested_training_groups(pool, counts, heldout=heldout, seed=1)


def test_pair_selection_joins_original_groups_and_signs_in_canonical_order():
    group = np.array([9, 4, 8, 9, 8, 4])
    sign = np.array([1, 1, -1, -1, 1, -1])
    assert paired_episode_rows([4, 9], group, sign).tolist() == [5, 1, 3, 0]
    with pytest.raises(ValueError, match="twin"):
        paired_episode_rows([4, 9], group, np.ones_like(sign))
    with pytest.raises(ValueError, match="twin"):
        paired_episode_rows([99], group, sign)
