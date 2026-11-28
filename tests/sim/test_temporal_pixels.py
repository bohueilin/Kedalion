"""Camera exposure and arrival are separate clocks on the synthetic half-tick timeline."""

import numpy as np
import pytest


def stamps():
    from kedalion.sim.temporal_pixels import FrameStamp

    return [FrameStamp(str(i), 2 * i + 1, 2 * i + 3, True) for i in range(5)]


def get(rows, tick, mode):
    from kedalion.sim.temporal_pixels import support

    return support(rows, tick, mode)


def test_online_extrapolation_and_retrospective_interpolation_expose_distinct_receipts():
    from kedalion.sim.temporal_pixels import apply_support

    entries = stamps()
    latest = get(entries, 6, "online_latest")
    online = get(entries, 6, "online_linear")
    retrospective = get(entries, 6, "retrospective_linear")
    assert latest["ids"] == ["1"] and latest["capture_h"] == [3] and latest["arrival_h"] == [5]
    assert latest["weights"] == [1.0] and latest["lookahead_h"] == 0
    assert online["ids"] == ["0", "1"] and online["weights"] == [-1.5, 2.5]
    assert online["arrival_h"] == [3, 5] and online["lookahead_h"] == 0
    assert retrospective["ids"] == ["2", "3"] and retrospective["weights"] == [0.5, 0.5]
    assert retrospective["arrival_h"] == [7, 9] and retrospective["lookahead_h"] == 3
    vals = {str(i): np.array([i**2, i], dtype=float) for i in range(5)}
    np.testing.assert_array_equal(apply_support(online, vals), [2.5, 2.5])
    np.testing.assert_array_equal(apply_support(retrospective, vals), [6.5, 2.5])
    vals["3"] = np.array([100, 4])
    np.testing.assert_array_equal(apply_support(online, vals), [2.5, 2.5])
    np.testing.assert_array_equal(apply_support(retrospective, vals), [52, 3])


def test_warmup_and_retrospective_edges_preserve_attempted_queries():
    entries = stamps()
    assert get(entries, 0, "online_latest")["status"] == "NO_ARRIVAL"
    assert get(entries, 4, "online_linear")["status"] == "NEED_PREVIOUS"
    assert get(entries, 0, "retrospective_linear")["status"] == "NO_BRACKET"
    assert get(entries, 10, "retrospective_linear")["status"] == "NO_BRACKET"
    same = get(entries, 3, "retrospective_linear")
    assert same["ids"] == ["1"] and same["lookahead_h"] == 2


@pytest.mark.parametrize(
    ("capture", "matched", "reason"),
    [
        (None, True, "UNKNOWN_EXPOSURE"),
        (5, False, "UNMATCHED_RETURN"),
        (5, None, "UNMATCHED_RETURN"),
    ],
)
def test_bad_latest_return_keeps_current_exposure_unavailable(capture, matched, reason):
    from kedalion.sim.temporal_pixels import FrameStamp

    rows = stamps()[:2] + [FrameStamp("2", capture, 7, matched)]
    for mode in ("online_latest", "online_linear"):
        result = get(rows, 8, mode)
        assert result["status"] == reason and result["ids"] == []


def test_republish_preserves_original_age_without_creating_new_velocity_support():
    from kedalion.sim.temporal_pixels import FrameStamp

    r = stamps()[:2] + [FrameStamp("1", 3, 7, True)]
    result = get(r, 8, "online_linear")
    assert result["status"] == "AVAILABLE" and result["republished"] is True
    assert result["ids"] == ["0", "1"] and result["capture_h"] == [1, 3]
    assert result["arrival_h"] == [3, 7] and result["newest_capture_age_h"] == 5
    assert result["weights"] == [-2.5, 3.5]


def test_conflicting_returned_identity_never_enters_retrospective_support():
    from kedalion.sim.temporal_pixels import FrameStamp

    with pytest.raises(ValueError, match="same|identity|capture"):
        get(
            [FrameStamp("same", 1, 1, True), FrameStamp("same", 4, 4, True)],
            4,
            "retrospective_linear",
        )
    with pytest.raises(ValueError, match="arrival"):
        get([FrameStamp("same", 9, 8, True)], 8, "online_latest")
    # A future later-malformed record is outside this decision's causal read.
    assert get(
        [FrameStamp("now", 0, 0, True), FrameStamp("later", 9, 8, True)], 0, "online_latest"
    )["ids"] == ["now"]
