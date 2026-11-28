"""Compare decoders using identical RGB input and reveal object membership only at scoring."""

import numpy as np
import pytest

PALETTE = {"magenta": [244, 37, 201], "amber": [253, 166, 27]}
TRUTH = {"A": [172, 83, 59], "B": [91, 209, 76]}


def scene(shared, touching=False):
    image = np.zeros((5, 8, 3), np.uint8)
    truth = image.copy()
    a, b = (2, 2), (2, 3 if touching else 6)
    image[a] = PALETTE["magenta"]
    image[b] = PALETTE["magenta" if shared else "amber"]
    truth[a], truth[b] = TRUTH.values()
    return image, truth


@pytest.mark.parametrize("touching", [True, False])
def test_distinct_codes_are_decoded_from_same_image_and_truth_only_scores(touching):
    from kedalion.sim import marker_identity as mid

    image, truth = scene(False, touching)
    outcomes = mid.decode(image, PALETTE)
    assert set(outcomes) == {"pooled", "legend", "both_codes"}
    for mode in ("legend", "both_codes"):
        assert outcomes[mode]["status"] == "ACCEPTED"
        assert outcomes[mode]["uv"] == [2, 2]
        assert mid.source_role(image, truth, PALETTE, TRUTH, outcomes[mode]) == "A"
    if touching:
        assert outcomes["pooled"]["uv"] == [2.5, 2.0]
        assert mid.source_role(image, truth, PALETTE, TRUTH, outcomes["pooled"]) == "mixed"
    else:
        assert outcomes["pooled"]["status"] == "AMBIGUOUS"
        assert mid.source_role(image, truth, PALETTE, TRUTH, outcomes["pooled"]) is None


def test_same_color_twins_leave_no_role_evidence_even_when_both_markers_visible():
    from kedalion.sim import marker_identity as mid

    image, truth = scene(True, True)
    o = mid.decode(image, PALETTE)
    assert o["both_codes"]["status"] == "SECOND_CODE_MISSING"
    for mode in ("pooled", "legend"):
        component = mid.source_role(image, truth, PALETTE, TRUTH, o[mode])
        assert component == "mixed"
        assert mid.disposition("A", [component, component], True) == "mixed"
        assert mid.disposition("B", [component, component], True) == "mixed"


@pytest.mark.parametrize(
    ("claimed", "observed", "reconstructed", "expected"),
    [
        ("B", ["A", "A"], True, "wrong_object"),
        ("A", ["A", "A"], True, "correct"),
        ("B", ["A", "B"], True, "cross_view"),
        ("A", [None, "mixed"], False, "abstained"),
        ("A", ["A", "A"], False, "abstained"),
    ],
)
def test_wrong_and_missing_associations_have_separate_denominators(
    claimed, observed, reconstructed, expected
):
    from kedalion.sim import marker_identity as mid

    assert mid.disposition(claimed, observed, reconstructed) == expected


def test_unknown_pixel_source_cannot_be_silently_scored_as_a_known_role():
    from kedalion.sim import marker_identity as mid

    image, truth = scene(False)
    truth[2, 2] = 0
    with pytest.raises(ValueError, match="unknown source"):
        mid.source_role(image, truth, PALETTE, TRUTH, mid.decode(image, PALETTE)["legend"])
