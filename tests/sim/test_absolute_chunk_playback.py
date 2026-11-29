"""Execute native absolute action chunks in the generated receiving arm's model frame."""

import numpy as np
import pytest


def observations(positions):
    return {
        "paired": np.column_stack(
            [np.zeros_like(positions), positions, np.zeros((len(positions), 6))]
        )
    }


def test_queued_absolute_targets_are_compared_to_the_realized_receiving_pose():
    from kedalion.sim.absolute_chunk_playback import AbsoluteChunkPlayback

    calls = []
    chunks = []

    def propose(current):
        calls.append(current["paired"].copy())
        pred = np.full((2, 4, 12), 70.0, dtype=np.float32)
        pred[:, :, 6:9] = np.array([10.0, 22.0, -44.0, -66.0])[None, :, None]
        chunks.append(pred)
        return pred

    player = AbsoluteChunkPlayback(propose, actions_per_request=2)
    q0 = np.zeros((2, 3))
    d0 = player(observations(q0))
    q1 = q0 + d0 / 2
    chunks[0][:] = 97  # The predictor's scratch buffer is reused between calls.
    d1 = player(observations(q1))
    q2 = q1 + d1 / 2
    d2 = player(observations(q2))
    for target, q, delta in [(10, q0, d0), (22, q1, d1), (10, q2, d2)]:
        np.testing.assert_allclose(np.rad2deg(q + delta), target)
    assert len(calls) == 2
    assert np.array_equal(calls[1][:, 3:6], q2)
    assert [(r.issue_tick, r.horizon) for r in player.steps] == [(0, 0), (0, 1), (2, 0)]
    assert player.chunks[0].shape == (2, 4, 12)
    assert player.chunks[0][0, 1, 6] == 22


@pytest.mark.parametrize("actions", [0, -1, 1.5, True])
def test_nonpositive_or_noninteger_refill_refuses(actions):
    from kedalion.sim.absolute_chunk_playback import AbsoluteChunkPlayback

    with pytest.raises(ValueError):
        AbsoluteChunkPlayback(lambda _: None, actions_per_request=actions)


@pytest.mark.parametrize("failure", ["axes", "short", "nonfinite", "rows", "broken_pose"])
def test_invalid_issue_keeps_the_tick_available_for_a_retry(failure):
    from kedalion.sim.absolute_chunk_playback import AbsoluteChunkPlayback

    q = np.zeros((2, 3))
    good = np.zeros((2, 4, 12), dtype=np.float32)
    bad = good.copy()
    if failure == "axes":
        bad = bad[:, :, :11]
    if failure == "short":
        bad = bad[:, :1]
    if failure == "nonfinite":
        bad[1, 3, 11] = np.inf
    if failure == "rows":
        bad = bad[:1]
    results = iter([good] if failure == "broken_pose" else [bad, good])
    player = AbsoluteChunkPlayback(lambda _: next(results), actions_per_request=2)
    with pytest.raises(ValueError):
        player(
            observations(q) if failure != "broken_pose" else {"paired": np.full((2, 12), np.nan)}
        )
    assert not player.steps and not player.chunks
    np.testing.assert_array_equal(player(observations(q)), q)
    assert player.steps[0].issue_tick == 0


def test_changed_batch_on_queued_tick_refuses_before_consuming_the_next_head():
    from kedalion.sim.absolute_chunk_playback import AbsoluteChunkPlayback

    player = AbsoluteChunkPlayback(lambda _: np.zeros((2, 4, 12)), actions_per_request=2)
    player(observations(np.zeros((2, 3))))
    with pytest.raises(ValueError):
        player(observations(np.zeros((1, 3))))
    player(observations(np.zeros((2, 3))))
    assert [r.horizon for r in player.steps] == [0, 1]
