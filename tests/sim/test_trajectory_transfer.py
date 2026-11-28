"""Held-out temporal transfer while preserving the original group and training identities."""

from pathlib import Path

import numpy as np
import pytest

from kedalion.sim.relative_motion import RelativeMotionPlant

XML = Path("third_party/menagerie/robotstudio_so101/so101.xml")


@pytest.fixture(scope="module")
def plant():
    return RelativeMotionPlant.from_xml(XML)


@pytest.mark.parametrize("name", ["sine", "triangle", "dwell", "harmonics"])
def test_complete_matched_excursions_and_distinct_motion(name):
    from kedalion.sim.trajectory_transfer import donor_wave

    waves = donor_wave(name)
    assert waves.shape == (33, 3)
    np.testing.assert_allclose(waves[[0, -1]], 0, atol=1e-14)
    np.testing.assert_equal(waves.max(0), np.ones(3))
    np.testing.assert_equal(waves.min(0), -np.ones(3))
    if name == "dwell":
        np.testing.assert_equal(waves[4:13], np.ones((9, 3)))
        np.testing.assert_equal(waves[20:29], -np.ones((9, 3)))
    if name == "harmonics":
        np.testing.assert_allclose(waves[4], [np.sqrt(0.5), 1, np.sqrt(0.5)])
        np.testing.assert_allclose(waves[8], [1, 0, -1], atol=1e-14)
    if name == "triangle":
        np.testing.assert_equal(waves[[4, 12, 20, 28], 0], [0.5, 0.5, -0.5, -0.5])


@pytest.mark.parametrize("policy,response", [("hold", 1.0), ("teacher", 0.5)])
def test_sine_replays_every_original_observation_and_transition(plant, policy, response):
    from kedalion.sim.trajectory_transfer import rollout_path

    expected = plant.rollout([96, 102], policy, response=response)
    actual = rollout_path(plant, [96, 102], policy, shape="sine", response=response)
    assert set(actual) == set(expected)
    for field in actual:
        assert actual[field].dtype == expected[field].dtype
        assert actual[field].tobytes() == expected[field].tobytes(), field


def test_changed_donor_path_leaves_seeded_anchors_and_policy_information_causal(plant):
    from kedalion.sim.trajectory_transfer import rollout_path

    def responding(obs):
        assert set(obs) == {"paired", "structured", "receiver"}
        # Changes the next state. A feed of expert rows would ignore this intervention.
        return np.full((len(obs["paired"]), 3), 0.001)

    future = rollout_path(plant, [96, 127], responding, shape="dwell", response=0.5)
    sine = plant.rollout([96, 127], "hold")
    np.testing.assert_equal(future["group"], [96, 96, 127, 127])
    np.testing.assert_equal(future["paired"][:, 0], sine["paired"][:, 0])
    np.testing.assert_equal(future["paired"][:, :, 6:], sine["paired"][:, :, 6:])
    np.testing.assert_allclose(future["paired"][:, 1, 3:6], sine["paired"][:, 0, 3:6] + 0.0005)
    np.testing.assert_equal(future["right_after"][:, :-1], future["paired"][:, 1:, 3:6])
    assert not np.array_equal(future["paired"][:, 1, :3], sine["paired"][:, 1, :3])
    amp_minus = future["paired"][::2, 4, :3] - future["paired"][::2, 0, :3]
    amp_plus = future["paired"][1::2, 4, :3] - future["paired"][1::2, 0, :3]
    np.testing.assert_allclose(amp_minus, -amp_plus, atol=1e-15)


def test_invalid_wave_or_nonfinite_policy_refuses(plant):
    from kedalion.sim.trajectory_transfer import donor_wave, rollout_path

    with pytest.raises(ValueError, match="wave"):
        donor_wave("other")
    with pytest.raises(ValueError, match="finite"):
        rollout_path(
            plant, [96], lambda _obs: np.full((2, 3), np.nan), shape="triangle", response=1
        )
