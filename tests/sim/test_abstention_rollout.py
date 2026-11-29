"""Test what the receiver actually did under the observed instruction."""

from pathlib import Path

import numpy as np
import pytest

from kedalion.sim.relative_motion import RelativeMotionPlant

XML = Path(__file__).resolve().parents[2] / "third_party/menagerie/robotstudio_so101/so101.xml"


class Increment:
    def predict(self, history, images):
        # Vary with the receiver's own movement so a teacher-forced replay is observable.
        return 1 + np.abs(np.rad2deg(history[:, 1, 3:] - history[:, 0, 3:]))


@pytest.fixture
def plant():
    return RelativeMotionPlant.from_xml(XML)


def test_model_is_evaluated_on_its_own_history_and_forwarded_on_valid_pixels(plant):
    from kedalion.sim.abstention_rollout import abstention_rollout

    args = (plant, Increment(), [12], 1, "clean")
    raw = abstention_rollout(*args, "raw")
    kept = abstention_rollout(*args, "guarded")
    for key in ("history_rad", "issued_deg", "executed_deg", "next_error_m", "receiver_offset_m"):
        np.testing.assert_array_equal(raw[key], kept[key])
    np.testing.assert_array_equal(kept["issued_deg"][:, 1], 1.0)
    np.testing.assert_allclose(kept["issued_deg"][:, 2], 2.0)
    assert np.any(kept["clipped"])
    assert not np.allclose(kept["issued_deg"], kept["executed_deg"])
    assert np.isnan(kept["raw_deg"][:, 0]).all()


@pytest.mark.parametrize("family", ["blank", "notch"])
def test_declined_present_image_has_raw_proposals_and_no_receiver_motion(plant, family):
    from kedalion.sim.abstention_rollout import abstention_rollout

    trace = abstention_rollout(plant, Increment(), [11], 1, family, "guarded")
    assert trace["present"].all()
    np.testing.assert_array_equal(trace["raw_deg"][:, 1:], 1)
    np.testing.assert_array_equal(trace["executed_deg"], 0)
    np.testing.assert_array_equal(trace["receiver_offset_m"], 0)
    assert np.any(trace["next_error_m"])


def test_absent_image_has_no_pixels_or_raw_model_inference(plant):
    from kedalion.sim.abstention_rollout import abstention_rollout

    class Unavailable:
        def predict(self, *_):
            pytest.fail("missing observation reached the learner")

    for policy in ("raw", "guarded", "component", "hold"):
        trace = abstention_rollout(plant, Unavailable(), [15], -1, "missing", policy)
        assert trace["card"].shape == (2, 0)
        assert not trace["present"].any()
        assert np.isnan(trace["raw_deg"]).all()
        np.testing.assert_array_equal(trace["decision"], "missing")
        np.testing.assert_array_equal(trace["issued_deg"], 0)


def test_component_reference_uses_the_displayed_sign_and_scores_requested_sign(plant):
    from kedalion.sim.abstention_rollout import abstention_rollout

    follow = abstention_rollout(plant, None, [8], 1, "clean", "component")
    swapped = abstention_rollout(plant, None, [8], -1, "swap", "component")
    np.testing.assert_array_equal(swapped["component"], 1)
    np.testing.assert_array_equal(follow["issued_deg"], swapped["issued_deg"])
    np.testing.assert_array_equal(follow["target_deg"], -swapped["target_deg"])
    assert not np.array_equal(follow["next_error_m"], swapped["next_error_m"])
