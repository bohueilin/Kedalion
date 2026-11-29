"""Only complete members of the declared two-tone glyph family may pass a proposal."""

import numpy as np
import pytest


def glyph(left=10, right=18, *, twin=False, vertical=False):
    pixels = np.full((48, 64), 13, dtype=np.uint8)
    canvas = pixels.T if vertical else pixels
    canvas[15:18, left:right] = 212
    if twin:
        canvas[15:18, right + 4 : 2 * right - left + 4] = 212
    return pixels


@pytest.mark.parametrize("vertical", [False, True])
def test_geometry_preserves_shift_orientation_and_contrast_polarity(vertical):
    from kedalion.sim.card_abstention import classify_card

    assert classify_card(255 - glyph(3, 19, vertical=vertical)) == "follow"
    assert classify_card(glyph(9, 16, twin=True, vertical=vertical)) == "mirror"


def test_component_count_alone_cannot_validate_a_card():
    from kedalion.sim.card_abstention import classify_card

    defects = []
    hole = glyph()
    hole[16, 13] = 13
    defects.append(hole)
    wrong_color = glyph()
    wrong_color[16, 13] = 51
    defects.append(wrong_color)
    defects.append(glyph(0, 8))
    defects.append(glyph(3, 6))
    defects.append(glyph(3, 10))
    twin = glyph(twin=True)
    unequal = twin.copy()
    unequal[15:18, 29] = 13
    defects.append(unequal)
    staggered = twin.copy()
    staggered[15:19, 22:30] = np.roll(staggered[15:19, 22:30], 1, axis=0)
    defects.append(staggered)
    odd_gap = twin.copy()
    odd_gap[15:18, 21:30] = np.roll(odd_gap[15:18, 21:30], -1, axis=1)
    defects.append(odd_gap)
    for image in defects:
        assert classify_card(image) == "malformed"


def test_blank_and_missing_are_distinct_and_a_wrong_raster_is_refused():
    from kedalion.sim.card_abstention import classify_card

    assert classify_card(np.full((48, 64), 192, np.uint8)) == "blank"
    assert classify_card(None) == "missing"
    with pytest.raises(ValueError):
        classify_card(np.zeros((48, 64), float))
    with pytest.raises(ValueError):
        classify_card(np.zeros((64, 48), np.uint8))


def test_holds_only_declined_rows_without_touching_original_proposals():
    from kedalion.sim.card_abstention import apply_card_decisions

    proposals = np.array([[-0.0, -3, 2], [4, 0, -8], [7, -6, 1], [-8, 2, 2], [np.nan] * 3])
    labels = ["mirror", "malformed", "follow", "blank", "missing"]
    original = proposals.copy()
    issued = apply_card_decisions(labels, proposals)
    assert issued[[0, 2]].tobytes() == original[[0, 2]].tobytes()
    np.testing.assert_array_equal(issued[[1, 3, 4]], 0)
    assert not np.shares_memory(issued, proposals)
    np.testing.assert_array_equal(proposals, original)


@pytest.mark.parametrize(
    ("labels", "raw"),
    [
        (["unexpected"], [[0, 0, 0]]),
        (["follow", "missing"], [[0, 0, 0]]),
        (["missing"], [[0, 0, 0]]),
        (["missing"], [[np.nan, 0, np.nan]]),
        (["mirror"], [[0, np.nan, 2]]),
        (["malformed"], [[0, np.inf, 2]]),
        (["blank"], [[0, 0]]),
        (["follow"], [[1 + 1j, 1, 2]]),
    ],
)
def test_invalid_decisions_or_corrupt_proposals_are_visible_errors(labels, raw):
    from kedalion.sim.card_abstention import apply_card_decisions

    with pytest.raises(ValueError):
        apply_card_decisions(labels, raw)
