import numpy as np
import pytest


@pytest.mark.parametrize("family", ["vertical", "horizontal"])
def test_pixel_decoder_reads_both_tasks_and_abstains_on_blank(family):
    from kedalion.sim.visible_motion_task import read_cue, render_cue

    for sign in [-1, 1]:
        pixels = render_cue(sign, family, (7, 5))
        swapped = render_cue(-sign, family, (7, 5))
        blank = render_cue(0, family, (7, 5))
        assert read_cue(pixels) == sign
        assert read_cue(swapped) == -sign
        assert read_cue(blank) is None
        assert pixels.startswith(b"P5\n64 48\n255\n")
        with pytest.raises(ValueError, match="PGM"):
            read_cue(pixels[:-1])


def test_balanced_history_bound_is_attainable_and_opposite_actions_are_original_degrees():
    from kedalion.sim.visible_motion_task import task_actions

    rad = np.deg2rad([2.0, -3.0, 1.0])
    opening = np.zeros(3)
    ranges = np.array([[-1.0, 1.0]] * 3)
    plus, minus, bound = task_actions(rad, opening, ranges)
    np.testing.assert_allclose(plus, [2, -3, 1])
    np.testing.assert_array_equal(plus, -minus)
    for output in (np.zeros(3), np.array([1.0, -1.0, 0.0]), np.ones(3) * 300.0):
        assert (np.mean(abs(plus - output)) + np.mean(abs(minus - output))) / 2 >= bound - 1e-12
    assert bound == pytest.approx(2)
    with pytest.raises(ValueError, match="joint range"):
        task_actions(rad, np.array([0.99, 0, 0]), ranges)
