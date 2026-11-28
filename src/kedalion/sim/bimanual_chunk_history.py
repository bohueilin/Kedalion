"""Audit the action horizons and issue observations of bimanual simulation runs."""

import numpy as np


def history_report(
    mode, observations, issue_ticks, issue_observations, chunks, used_issue_tick, horizon, selected
):
    """Verify that each actual increment belonged to the requested state and native action head."""
    if mode not in {"fresh0", "repeat0", "fifo3"}:
        raise ValueError("unknown three-action playback mode")
    obs = np.asarray(observations)
    if obs.ndim != 3 or obs.shape[2] != 12 or not all(obs.shape) or not np.isfinite(obs).all():
        raise ValueError("expected finite per-episode 12-coordinate observations")
    episodes, ticks, _ = obs.shape
    interval = 1 if mode == "fresh0" else 3
    wall = np.arange(ticks)
    issues = np.arange(0, ticks, interval)
    indices = wall // interval
    heads = wall % 3 if mode == "fifo3" else np.zeros(ticks, dtype=int)
    for actual, expected in (
        (issue_ticks, issues),
        (used_issue_tick, issues[indices]),
        (horizon, heads),
    ):
        a = np.asarray(actual)
        if a.dtype.kind not in "iu" or not np.array_equal(a, expected):
            raise ValueError("issue tick or horizon differs from execution cadence")
    if not np.array_equal(obs[:, issues], issue_observations):
        raise ValueError("stale or misaligned issue observation")
    chunks = np.asarray(chunks)
    if chunks.shape != (episodes, len(issues), 3, 3) or not np.isfinite(chunks).all():
        raise ValueError("expected three finite receiving-joint increments for every issue head")
    if not np.array_equal(chunks[:, indices, heads], selected):
        raise ValueError("applied request differs from selected chunk head")
    return {
        "issue_batches": len(issues),
        "episode_issues": episodes * len(issues),
        "uses": episodes * ticks,
        "uses_by_horizon": (episodes * np.bincount(heads, minlength=3)).tolist(),
        "unconsumed_final_fifo_heads": (-ticks) % 3 if mode == "fifo3" else 0,
    }


def fifo_terms(chunks, fresh):
    """Compare each actual FIFO action to a fresh horizon-zero prediction on its visited state."""
    fresh = np.asarray(fresh, dtype=float)
    chunks = np.asarray(chunks, dtype=float)
    if (
        fresh.ndim != 3
        or fresh.shape[-1] != 3
        or not all(fresh.shape)
        or chunks.shape != (fresh.shape[0], (fresh.shape[1] + 2) // 3, 3, 3)
        or not np.isfinite(fresh).all()
        or not np.isfinite(chunks).all()
    ):
        raise ValueError(
            "expected a fresh prediction per tick and one three-action issue per refill"
        )
    ticks = np.arange(fresh.shape[1])
    indices, horizons = np.divmod(ticks, 3)
    base = chunks[:, indices, 0]
    actual = chunks[:, indices, horizons]
    head, stale, total = actual - base, base - fresh, actual - fresh
    stats = []
    for h in range(3):
        which = horizons == h
        directions = head[:, which]
        delays = stale[:, which]
        dot = np.sum(directions * delays, axis=-1)
        lengths = np.linalg.norm(directions, axis=-1) * np.linalg.norm(delays, axis=-1)
        defined = lengths > 0
        angles = np.degrees(np.arccos(np.clip(dot[defined] / lengths[defined], -1, 1)))
        stats.append(
            {
                "horizon": h,
                "steps": int(dot.size),
                "mean_head_l2_rad": float(np.linalg.norm(directions, axis=-1).mean())
                if dot.size
                else None,
                "mean_stale_l2_rad": float(np.linalg.norm(delays, axis=-1).mean())
                if dot.size
                else None,
                "mean_total_l2_rad": float(np.linalg.norm(total[:, which], axis=-1).mean())
                if dot.size
                else None,
                "term_angle_support": len(angles),
                "mean_term_angle_deg": float(angles.mean()) if len(angles) else None,
            }
        )
    return {"head_rad": head, "stale_rad": stale, "total_rad": total}, stats


def donor_transitions(observed, plant_measurements):
    """Match each supplied model reading and retain the actual last donor boundary."""
    observed = np.asarray(observed)
    measurements = np.asarray(plant_measurements)
    if (
        observed.ndim != 3
        or not all(observed.shape)
        or observed.shape[-1] != 3
        or measurements.shape != (observed.shape[1] + 1, observed.shape[0], 3)
        or not np.isfinite(measurements).all()
        or not np.array_equal(observed, measurements[:-1].transpose(1, 0, 2))
    ):
        raise ValueError("plant measurements require the observed starts and final donor state")
    return measurements[1:].transpose(1, 0, 2).copy()
