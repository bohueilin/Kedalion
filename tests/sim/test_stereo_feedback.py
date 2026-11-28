"""Causal virtual stereo to a structured controller on generated paired observations."""

import numpy as np
import pytest

from kedalion.sim.temporal_pixels import FrameStamp
from kedalion.sim.virtual_stereo import VirtualCamera


def cameras():
    return tuple(
        VirtualCamera.look_at([x, 0, 0], [0, 0, 2], [0, 1, 0], (120, 90), (80, 80), (59.5, 44.5))
        for x in [-0.5, 0.5]
    )


def scene():
    return np.array([[[-0.1, 0, 2], [0.1, 0, 2]], [[-0.1, 0.1, 2], [0.1, 0.2, 2]]])


def test_setup_anchor_is_separate_from_online_exposures_and_future_arrivals():
    from kedalion.sim.stereo_feedback import StereoSequence, project_named

    cams = cameras()
    x = scene()
    sensor = StereoSequence(cams, len(x))
    anchor = sensor.setup(tuple(project_named(cam, x) for cam in cams))
    assert anchor.valid.tolist() == [True, True]
    none = sensor.read(0, "online_latest")
    assert none.reasons == ["NO_ARRIVAL"] * 2
    changed = x.copy()
    changed[:, 0, 0] += 0.25
    for view, cam in enumerate(cams):
        sensor.record(
            view, FrameStamp("a" + str(view), 0, 2 * view, True), project_named(cam, changed)
        )
    missing = sensor.read(1, "online_latest")
    assert missing.reasons == ["NO_ARRIVAL"] * 2
    live = sensor.read(2, "online_latest")
    assert live.valid.tolist() == [True, True]
    np.testing.assert_allclose(live.error, [[0.25, 0, 0], [0.25, 0, 0]], rtol=0, atol=1e-13)
    assert live.supports[1]["capture_h"] == [0] and live.supports[1]["arrival_h"] == [2]
    with pytest.raises(ValueError, match="online"):
        sensor.read(2, "retrospective_linear")


def test_unmatched_stamp_and_invalid_interpolation_input_refuse_then_reacquire():
    from kedalion.sim.stereo_feedback import StereoSequence, project_named

    cams = cameras()
    s = StereoSequence(cams, 2)
    orig = [project_named(cam, scene()) for cam in cams]
    s.setup(orig)
    for i in (0, 1):
        at0 = orig[i].copy()
        if i == 1:
            at0[0, 0, 0] = -2
        s.record(i, FrameStamp("a", 0, 0, True), at0)
        s.record(i, FrameStamp("b", 2, 2, True), orig[i])
    r = s.read(3, "online_linear")
    assert r.valid.tolist() == [False, True]
    assert r.reasons[0] == "PIXEL_UNAVAILABLE"
    for i in (0, 1):
        s.record(i, FrameStamp("c", 4, 4, i == 0), orig[i])
    assert s.read(4, "online_latest").reasons == ["UNMATCHED_RETURN"] * 2
    for i in (0, 1):
        s.record(i, FrameStamp("d", 6, 6, True), orig[i])
    assert s.read(6, "online_latest").valid.all()


def test_partial_anchor_loss_never_reads_truth_for_controller_or_changes_batch_order():
    from kedalion.sim.stereo_feedback import StereoSequence, project_named, structured_action

    cams = cameras()
    s = StereoSequence(cams, 2)
    p = [project_named(cam, scene()) for cam in cams]
    a = [v.copy() for v in p]
    a[1][0, 1] = np.nan
    assert s.setup(a).valid.tolist() == [False, True]
    for i, view in enumerate(p):
        s.record(i, FrameStamp("a", 0, 0, True), view)
    ob = s.read(0, "online_latest")
    assert ob.reasons == ["ANCHOR_UNAVAILABLE", "AVAILABLE"]
    receiver = np.array([[999, 999, 999], [1, 2, 3.0]])

    def predict(x):
        assert x.shape == (1, 12)
        np.testing.assert_array_equal(x[0, :3], receiver[1])
        np.testing.assert_allclose(x[0, 3:6], 0)
        np.testing.assert_array_equal(x[0, 6:], 0)
        return np.array([[0.1, 0.2, 0.3]])

    np.testing.assert_array_equal(
        structured_action(receiver, ob, predict), [[0, 0, 0], [0.1, 0.2, 0.3]]
    )
    missing = s.read(0, "online_latest")
    missing.valid[:] = False
    np.testing.assert_array_equal(
        structured_action(receiver, missing, lambda x: pytest.fail("fabricated input")), 0
    )


def test_cannot_overwrite_recorded_frame_or_reset_anchor_to_later_pose():
    from kedalion.sim.stereo_feedback import StereoSequence, project_named

    cams = cameras()
    s = StereoSequence(cams, 2)
    p = [project_named(c, scene()) for c in cams]
    s.setup(p)
    with pytest.raises(ValueError, match="anchor"):
        s.setup(p)
    s.record(0, FrameStamp("a", 0, 0, True), p[0])
    with pytest.raises(ValueError, match="frame"):
        s.record(0, FrameStamp("a", 0, 4, True), p[0] + 0.1)


def test_distinguishes_emitted_pending_frames_and_first_acquisition_from_reacquisition():
    from kedalion.sim.stereo_feedback import availability_counts

    # Three online queries at h=0,2,4; an image delivered at h=5 stays out of the receipt count.
    frames = [FrameStamp("before", 0, 0, True), FrameStamp("pending", 3, 5, True)]
    report = availability_counts(
        np.array([[False, True, True], [True, False, True], [False, False, False]]),
        frames,
        last_query_h=4,
    )
    assert report["generated_exposures"] == 2
    assert report["arrived_by_last_query"] == 1 and report["arrivals_after_last_query"] == 1
    assert report["episodes_without_estimate"] == 1
    assert report["first_available_ticks"] == [1, 0, None]
    assert report["reacquisitions_after_prior_availability"] == 1
    assert report["initial_acquisitions_after_t0"] == 1
