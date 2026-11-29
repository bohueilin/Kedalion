"""The policy and reporter must consume the actual decoded bytes for every signed start."""

from pathlib import Path

import numpy as np
import pytest

from kedalion.sim.abstention_rollout import abstention_rollout
from kedalion.sim.card_interventions import make_card
from kedalion.sim.relative_motion import RelativeMotionPlant

XML = Path(__file__).resolve().parents[2] / "third_party/menagerie/robotstudio_so101/so101.xml"


def test_actual_pixels_override_the_source_family_in_the_policy_and_record():
    plant = RelativeMotionPlant.from_xml(XML)
    groups = [11]
    images = [make_card(11, d, 1, "clean") for d in (-1, 1)]
    images[1][:] = 139

    class CheckImage:
        def predict(self, history, observed):
            np.testing.assert_array_equal(observed, images)
            return np.full((len(history), 3), 0.75)

    trace = abstention_rollout(plant, CheckImage(), groups, 1, "clean", "guarded", images=images)
    np.testing.assert_array_equal(trace["decision"], ["follow", "blank"])
    np.testing.assert_array_equal(trace["raw_deg"][:, 1:], 0.75)
    np.testing.assert_array_equal(trace["issued_deg"][0, 1:], 0.75)
    np.testing.assert_array_equal(trace["receiver_offset_m"][1], 0)
    np.testing.assert_array_equal(trace["card"], images)


def test_explicit_absence_is_never_rendered_from_the_nominal_label():
    plant = RelativeMotionPlant.from_xml(XML)
    trace = abstention_rollout(plant, None, [8], -1, "clean", "raw", images=[None, None])
    assert trace["card"].shape == (2, 0)
    assert not np.any(trace["present"])
    assert np.isnan(trace["raw_deg"]).all()
    np.testing.assert_array_equal(trace["issued_deg"], 0)
    with pytest.raises(ValueError, match="signed"):
        abstention_rollout(plant, None, [8], -1, "clean", "hold", images=[None])
