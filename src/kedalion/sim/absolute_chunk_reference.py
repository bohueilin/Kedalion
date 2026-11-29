"""Independent single-arm reconstruction of absolute RGB playback on the fixed relative task."""

import math

import numpy as np

from kedalion.sim.relative_motion_reference import _close


def verify_absolute_trace(trace, reference, groups, response, actions_per_request):
    """Recover the current pose, issued observation, assigned head and outcome for every tick."""
    if not 0 < response <= 1 or type(actions_per_request) is not int or actions_per_request < 1:
        raise ValueError("invalid simulated response or chunk playback period")
    if not groups or len(set(groups)) != len(groups):
        raise ValueError("expected distinct complete starting groups")
    episodes = 2 * len(groups)
    if not np.array_equal(trace["group"], np.repeat(groups, 2)) or not np.array_equal(
        trace["direction"], np.tile([-1, 1], len(groups))
    ):
        raise ValueError("incorrect original twin order")
    ticks = 32  # The generated donor makes one prescribed cycle in 32 ticks.
    issue_rows = range(0, ticks, actions_per_request)
    clocks = np.arange(ticks) % actions_per_request
    expected_heads = np.column_stack([np.arange(ticks) - clocks, clocks])
    chunks = trace["raw_chunk_degrees"]
    poses = trace["live_pose_at_issue"]
    if (
        trace["issue_and_head"].dtype.kind not in "iu"
        or not np.array_equal(trace["issue_and_head"], expected_heads)
        or chunks.shape != (len(issue_rows), episodes, 4, 12)
        or actions_per_request > chunks.shape[2]
        or not np.isfinite(chunks).all()
        or poses.shape != (len(issue_rows), episodes, 6)
    ):
        raise ValueError("wrong issued chunk, selected horizon or observation inventory")
    low, high = reference.model.jnt_range[:3].T
    mid, width = (low + high) / 2, high - low
    norms = np.empty((episodes, ticks))
    for ep, (group, direction) in enumerate(zip(trace["group"], trace["direction"], strict=True)):
        rng = np.random.Generator(np.random.PCG64(61200 + int(group)))
        donor0, q = (rng.uniform(mid - width / 8, mid + width / 8) for _ in range(2))
        q0 = q.copy()
        amplitude = direction * rng.uniform(-1, 1, 3) * width / 32
        anchor = reference._site(donor0) - reference._site(q)
        for tick in range(ticks):
            donor = donor0 + amplitude * math.sin(2 * math.pi * tick / ticks)
            chunk, head = divmod(tick, actions_per_request)
            if head == 0:
                _close(poses[chunk, ep], np.r_[donor, q], "live pose at issue")
            actual = np.deg2rad(chunks[chunk, ep, head, 6:9].astype(np.float64))
            requested = actual - q
            # Reconstruct the plant's addition in binary64 before checking limit flags.
            target = q + requested
            bounded = np.clip(target, low, high)
            nxt = q + response * (bounded - q)
            site, jac = reference._site(q, jacobian=True)
            error = reference._site(donor) - site - anchor
            u, singular, vt = np.linalg.svd(jac)
            teacher = (
                vt.T @ ((singular / (singular**2 + (singular[0] / 10) ** 2)) * (u.T @ error))
                if singular[0] > 0
                else np.zeros(3)
            )
            donor_next = donor0 + amplitude * math.sin(2 * math.pi * (tick + 1) / ticks)
            error_next = reference._site(donor_next) - reference._site(nxt) - anchor
            expected = {
                "paired": np.r_[donor, q, donor0, q0],
                "structured": np.r_[q, error, np.zeros(6)],
                "receiver": np.r_[q, q0, np.zeros(6)],
                "current_error_m": error,
                "next_error_m": error_next,
                "labels": np.clip(q + teacher, low, high) - q,
                "proposed": requested,
                "clipped": bounded != target,
                "applied": bounded - q,
                "right_after": nxt,
            }
            for field, value in expected.items():
                _close(trace[field][ep, tick], value, field)
            norms[ep, tick] = np.linalg.norm(error_next) * 1000
            q = nxt
    return norms
