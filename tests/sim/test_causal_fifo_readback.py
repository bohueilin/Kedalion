import numpy as np
import pytest

from kedalion.sim.causal_fifo_readback import verify_fifo_readback


def example():
    rng = np.random.default_rng(42)
    state = rng.normal(size=(4, 3, 12)).astype(np.float32)
    moving = state[:, :, [0, 1, 2, 6, 7, 8]]
    delta = np.zeros_like(moving)
    delta[1:] = np.diff(moving, axis=0)
    normalized = rng.normal(size=(2, 3, 4, 12)).astype(np.float32)
    scale = np.arange(12, dtype=np.float32) + np.float32(0.3)
    eps = 1e-8
    decoded = state[::2, :, None] + normalized * (scale + np.float32(eps))
    selected = np.stack([decoded[t // 2, :, t % 2] for t in range(4)])
    return [state, delta, normalized, decoded, selected, scale, eps]


def test_original_observations_issued_targets_and_both_heads_match():
    assert verify_fifo_readback(*example()) == {
        "episode_ticks": 12,
        "issued_scalars": 288,
        "selected_scalars": 144,
    }


@pytest.mark.parametrize(
    ("error", "message"),
    [
        ("previous", "previous realized read"),
        ("scale", "action scale or issue anchor"),
        ("delayed", "selected head or issue anchor"),
        ("shape", "inventory"),
        ("type", "float32"),
        ("inf", "finite"),
    ],
)
def test_refuses_spliced_or_unusable_readback(error, message):
    fields = example()
    if error == "previous":
        active = [0, 1, 2, 6, 7, 8]
        fields[1][2, 0] = fields[0][2, 0, active] - fields[0][0, 0, active]
    if error == "scale":
        fields[5][0] *= 2
    if error == "delayed":
        fields[4][1] += fields[0][1] - fields[0][0]
    if error == "shape":
        fields[2] = fields[2][:-1]
    if error == "type":
        fields[1] = fields[1].astype(np.float64)
    if error == "inf":
        fields[3][0, 0, 0, 0] = np.inf
    with pytest.raises(ValueError, match=message):
        verify_fifo_readback(*fields)
