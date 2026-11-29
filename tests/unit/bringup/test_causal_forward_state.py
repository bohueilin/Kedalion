"""Reconstruct the exact normalized state seen at a native optimizer forward."""

import hashlib

import numpy as np
import pytest


def fixture():
    ids = np.array([[e, t] for e in (0, 1) for t in range(4)], np.int64)
    q = np.zeros((8, 12), np.float32)
    a = [0, 1, 2, 6, 7, 8]
    b = [3, 4, 5, 9, 10, 11]
    q[:, a] = (np.arange(8, dtype=np.float32) * 3)[:, None]
    x = q / 2
    v = np.full(6, 3, np.float32)
    x[:, b] = 1
    x[::4, b] = 0
    r = {
        "dtype": "torch.float32",
        "shape": [8, 12],
        "sha256": hashlib.sha256(x.tobytes()).hexdigest(),
    }
    rows = [
        {
            "index": i,
            "episode_index": int(e),
            "frame_index": int(t),
            "raw_observation_state": q[i].tolist(),
        }
        for i, (e, t) in enumerate(ids)
    ]
    return rows, ids, q, np.zeros(12, np.float32), np.full(12, 2, np.float32), v, 1e-8, True, r


def test_independently_reconstructs_normalized_proximal_and_previous_motion_slots():
    from kedalion.bringup.causal_forward_state import verify_factor_state

    x = fixture()
    r = verify_factor_state(*x)
    assert r["source_indices"] == list(range(8)) and r["prior_indices"] == [
        None,
        0,
        1,
        2,
        None,
        4,
        5,
        6,
    ]
    assert r["state_sha256"] == x[-1]["sha256"]


@pytest.mark.parametrize(
    "fault",
    [
        "bad_source",
        "wrong_donor_frame",
        "cross_episode",
        "wrong_scale",
        "wrong_dtype",
        "wrong_receipt",
        "treated_as_control",
    ],
)
def test_wrong_original_prior_frame_or_forward_digest_refuses(fault):
    from kedalion.bringup.causal_forward_state import verify_factor_state

    x = list(fixture())
    if fault == "bad_source":
        x[0][1]["raw_observation_state"][3] = 4
    if fault == "wrong_donor_frame":
        x[0][1]["index"] = 0
    if fault == "cross_episode":
        x[1][0, 0] = 3
    if fault == "wrong_scale":
        x[5][:] = 2
    if fault == "wrong_dtype":
        x[-1]["dtype"] = "torch.float64"
    if fault == "wrong_receipt":
        x[-1]["sha256"] = "0" * 64
    if fault == "treated_as_control":
        x[-2] = False
    with pytest.raises(ValueError):
        verify_factor_state(*x)
