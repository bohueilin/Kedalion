import numpy as np
import pytest

from kedalion.sim.relative_motion import RelativeMotionPlant


@pytest.fixture
def plant(so101_xml):
    return RelativeMotionPlant.from_xml(so101_xml)


def run(plant, task, policy):
    from kedalion.sim.cue_feedback import cue_rollout

    cards = np.full((4, 48, 64), 128, dtype=np.uint8)
    return cue_rollout(plant, [6, 9], task, cards, policy, ticks=5)


@pytest.mark.parametrize("policy", ["hold", "teacher"])
def test_follow_reproduces_original_plant(plant, policy):
    original = plant.rollout([6, 9], policy, ticks=5)
    actual = run(plant, 1, policy)
    np.testing.assert_allclose(actual["receiver_after_rad"], original["right_after"], atol=1e-15)
    np.testing.assert_allclose(actual["next_error_m"], original["next_error_m"], atol=1e-15)
    np.testing.assert_array_equal(actual["group"], original["group"])
    np.testing.assert_array_equal(actual["direction"], original["direction"])


def test_mirror_changes_the_goal_but_preserves_forcing(plant):
    mirror, follow = (run(plant, sign, "teacher") for sign in (-1, 1))
    np.testing.assert_array_equal(mirror["donor_after_rad"], follow["donor_after_rad"])
    np.testing.assert_allclose(mirror["issued_deg"][:, 1], -follow["issued_deg"][:, 1], atol=1e-12)
    for row in range(4):
        donor0, receiver0 = np.split(mirror["history_rad"][row, 0, 0], 2)
        left0, right0, _ = plant.geometry(donor0, receiver0)
        for tick in range(5):
            left, right, _ = plant.geometry(
                mirror["donor_after_rad"][row, tick], mirror["receiver_after_rad"][row, tick]
            )
            expected = left0 - left - (right - right0)
            np.testing.assert_allclose(mirror["next_error_m"][row, tick], expected, atol=1e-15)


def test_learner_only_sees_its_own_two_poses_and_the_card(plant):
    calls = []

    def predict(history, cards):
        assert history.shape == (4, 2, 6) and cards.shape == (4, 48, 64)
        np.testing.assert_array_equal(cards, 128)
        calls.append(history.copy())
        history.fill(123)
        cards.fill(1)
        return np.ones((4, 3))

    actual = run(plant, -1, predict)
    assert len(calls) == 4
    np.testing.assert_array_equal(actual["issued_deg"][:, 0], 0)
    np.testing.assert_array_equal(actual["issued_deg"][:, 1:], 1)
    np.testing.assert_array_equal(np.stack(calls, axis=1), actual["history_rad"][:, 1:])
    np.testing.assert_allclose(calls[1][:, 1, 3:] - calls[0][:, 1, 3:], np.deg2rad(1))
    other = run(plant, 1, predict)
    np.testing.assert_array_equal(actual["receiver_after_rad"], other["receiver_after_rad"])
    assert not np.array_equal(actual["next_error_m"], other["next_error_m"])


def test_refuses_wrong_task_or_malformed_prediction(plant):
    with pytest.raises(ValueError, match="task"):
        run(plant, 0, "hold")
    with pytest.raises(ValueError, match="prediction"):
        run(plant, 1, lambda history, cards: np.full((4, 3), np.nan))
