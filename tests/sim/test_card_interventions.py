"""Pixel-only controls for simulated card abstention."""

import numpy as np
import pytest

from kedalion.sim.equal_ink_cards import card_family, render_card


def source(group, direction, task, treatment="clean"):
    params = card_family(group, direction, held_out=True)
    pgm = render_card(task, treatment, **params)
    return np.frombuffer(pgm.split(b"\n", 3)[3], np.uint8).reshape(48, 64)


def crop(mask):
    yy, xx = np.where(mask)
    return mask[yy.min() : yy.max() + 1, xx.min() : xx.max() + 1]


def test_existing_controls_preserve_original_pixels_and_missing_is_distinct():
    from kedalion.sim.card_interventions import make_card

    for task in (-1, 1):
        for family in ("clean", "blank", "swap", "scramble"):
            actual = make_card(8, 1, task, family)
            assert actual.shape == (48, 64) and actual.dtype == np.uint8
            np.testing.assert_array_equal(actual, source(8, 1, task, family))
        assert make_card(8, 1, task, "missing") is None
    np.testing.assert_array_equal(make_card(8, 1, 1, "swap"), make_card(8, 1, -1, "clean"))


def test_style_preserves_rotated_glyph_and_reverses_polarity_at_a_new_center():
    from kedalion.sim.card_interventions import make_card

    for group in range(10):
        for task in (-1, 1):
            original = source(group, -1, task)
            altered = make_card(group, -1, task, "style")
            a = original != original[0, 0]
            b = altered != altered[0, 0]
            np.testing.assert_array_equal(crop(b), np.rot90(crop(a)))
            np.testing.assert_array_equal(np.unique(altered), np.unique(255 - original))
            # Integer placement of a transposed half-pixel centroid can shift by half a pixel.
            displacement = np.argwhere(b).mean(axis=0) - np.argwhere(a).mean(axis=0)
            np.testing.assert_allclose(displacement, [-2, 2], atol=0.5)
            assert not (b[[0, -1]].any() or b[:, [0, -1]].any())


def test_notch_and_third_tone_are_single_pixel_defects_inside_a_bar():
    from kedalion.sim.card_interventions import make_card

    for task in (-1, 1):
        original = source(7, -1, task)
        bg = original[0, 0]
        mask = original != bg
        vertical = crop(mask).shape[0] > crop(mask).shape[1]
        for family in ("notch", "multitone"):
            altered = make_card(7, -1, task, family)
            ((y, x),) = np.argwhere(altered != original)
            assert mask[y, x]
            if family == "notch":
                assert altered[y, x] == bg
                neighbors = (
                    mask[y - 1, x] and mask[y + 1, x]
                    if vertical
                    else (mask[y, x - 1] and mask[y, x + 1])
                )
                assert neighbors
            else:
                assert min(bg, original[y, x]) < altered[y, x] < max(bg, original[y, x])


def test_off_axis_keeps_the_ink_and_splits_bar_centers_by_one_pixel():
    from kedalion.sim.card_interventions import make_card

    for group in range(6):
        original = source(group, -1, -1)
        altered = make_card(group, -1, -1, "off_axis")
        np.testing.assert_array_equal(altered, make_card(group, -1, 1, "off_axis"))
        area = original != original[0, 0]
        mask = altered != altered[0, 0]
        assert area.sum() == mask.sum()
        if crop(area).shape[0] > crop(area).shape[1]:
            mask = mask.T
            area = area.T
        occupied = np.flatnonzero(mask.any(0))
        left, right = np.split(occupied, [len(occupied) // 2])
        assert left[-1] + 1 < right[0]
        np.testing.assert_array_equal(mask[:, left], area[:, left])
        np.testing.assert_array_equal(mask[:, right], np.roll(area[:, right], 1, axis=0))


def test_unknown_family_and_invalid_task_are_refused_even_for_missing_frames():
    from kedalion.sim.card_interventions import make_card

    with pytest.raises(ValueError):
        make_card(10, 1, 1, "unlisted")
    with pytest.raises(ValueError):
        make_card(10, 1, 0, "missing")
