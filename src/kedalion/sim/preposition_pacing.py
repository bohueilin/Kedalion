"""Equal-duration simulation tapes and an observed model-coordinate settling interval."""

import numpy as np


def profiled_tape(path, profile, dwell_ticks=30):
    q = np.asarray(path, dtype=float)
    if (
        q.ndim != 2
        or len(q) != 65
        or not np.isfinite(q).all()
        or type(dwell_ticks) is not int
        or dwell_ticks < 0
    ):
        raise ValueError("expected the 65-pose study path and a nonnegative dwell")
    t = np.arange(161, dtype=float)

    def arrival(time):
        u = (time - 96) / 64
        return np.where(time <= 96, time / 2, 48 + 16 * (2 * u - u * u))

    if profile == "uniform":
        s = t * 64 / 160
    elif profile == "arrival":
        s = arrival(t)
    elif profile == "initial":
        s = 64 - arrival(160 - t)
    elif profile == "both":
        u = (t - 128) / 32
        s = np.where(
            t <= 32,
            8 * (t / 32) ** 2,
            np.where(t <= 128, 8 + (t - 32) / 2, 56 + 8 * (2 * u - u * u)),
        )
    else:
        raise ValueError("unknown preposition timing profile")
    left = np.minimum(s.astype(int), 63)
    poses = q[left] + (s - left)[:, None] * (q[left + 1] - q[left])
    poses[-1] = q[-1]
    raw = np.vstack((poses[1:], np.repeat(q[-1:], dwell_ticks, axis=0), poses[-2::-1]))
    phase = np.repeat(np.array([0, 1, 2], dtype=np.int8), [160, dwell_ticks, 160])
    return raw, phase, s


def settling(
    moving, static, body_columns, band_rad, window_steps, *, reference_complete, dwell_complete
):
    """Require a persistent suffix relative to a separately observed static-terminal model."""
    ref = np.asarray(static, dtype=float)
    body = np.asarray(body_columns)
    if (
        ref.ndim != 2
        or not len(ref)
        or not np.isfinite(ref).all()
        or body.ndim != 1
        or not len(body)
        or not np.issubdtype(body.dtype, np.integer)
        or np.any((body < 0) | (body >= ref.shape[1]))
        or not np.isfinite(band_rad)
        or band_rad <= 0
        or type(window_steps) is not int
        or window_steps < 1
    ):
        raise ValueError("invalid static trace, angular comparison band or observation window")
    stable = bool(
        len(ref) > window_steps
        and np.all(np.abs(ref[-(window_steps + 1) :, body] - ref[-1, body]) <= band_rad)
    )
    rs = "refused" if not reference_complete else ("stable" if stable else "unstable")
    result = {
        "reference_status": rs,
        "onset_substep": None,
        "observed_intervals": 0,
        "final_max_body_error_rad": None,
    }
    if moving is None:
        return {**result, "status": "terminal_not_sent"}
    trajectory = np.asarray(moving, dtype=float)
    if (
        trajectory.ndim != 2
        or trajectory.shape[1] != ref.shape[1]
        or not len(trajectory)
        or not np.isfinite(trajectory).all()
    ):
        raise ValueError("invalid moving trace")
    err = np.max(abs(trajectory[:, body] - ref[-1, body]), axis=1)
    result.update(observed_intervals=len(trajectory) - 1, final_max_body_error_rad=float(err[-1]))
    if not dwell_complete:
        return {**result, "status": "trajectory_incomplete"}
    if rs != "stable":
        return {**result, "status": "no_stable_reference"}
    outside = np.flatnonzero(err > band_rad)
    onset = int(outside[-1] + 1) if len(outside) else 0
    if len(trajectory) - 1 - onset < window_steps:
        return {**result, "status": "right_censored"}
    return {**result, "status": "observed", "onset_substep": onset}
