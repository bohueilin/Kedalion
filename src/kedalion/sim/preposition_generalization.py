"""Preserve geometry attrition and select a route before observing any actuator response."""

import numpy as np


def screen(poses, observe, hold_m):
    """Evaluate the sampled prefix through its first geometry or native-contact refusal."""
    q = np.asarray(poses, dtype=float)
    thresholds = np.asarray(hold_m, dtype=float)
    if (
        q.ndim != 2
        or not len(q)
        or thresholds.shape != (4,)
        or not np.isfinite(q).all()
        or not np.isfinite(thresholds).all()
    ):
        raise ValueError("expected finite model poses and four family thresholds")
    records = []
    first = None
    for pose in q:
        s = observe(pose)
        records.append(s)
        if s.denied:
            first = {
                "response": s.response,
                "violations": list(s.cage_pairs),
                "penetrations": list(s.contact_pairs),
                "native_counts": list(s.native_counts),
                "minimum_m": list(s.minimum_m),
            }
            break
    ds = np.array([s.minimum_m for s in records])
    raw = {
        "qpos": q[: len(ds)],
        "minimum_m": ds,
        "native_counts": np.array([s.native_counts for s in records], dtype=np.uint16),
        "response": np.array(
            [{"OK": 0, "SLOW": 1, "HOLD": 2}[s.response] for s in records], dtype=np.uint8
        ),
    }
    return {
        "complete": first is None,
        "examined": len(ds),
        "scheduled": len(q),
        "first_denied": len(ds) - 1 if first else None,
        "first_witness": first,
        "margin_m": float((ds - thresholds).min()),
    }, raw


def winner(successful_fine_routes):
    """Maximize the least family margin; break ties by the original branch and route order."""
    if not successful_fine_routes:
        return None
    if any(not np.isfinite(margin) for _, _, margin in successful_fine_routes):
        raise ValueError("expected finite geometry margins")
    branch, order, _ = min(successful_fine_routes, key=lambda x: (-x[2], x[0], x[1]))
    return branch, order


def rotation_counts(rows):
    """Preserve tip-level counts and count all or any successes per distinct source rotation."""
    groups = {}
    for rotation, tip, success in rows:
        tips = groups.setdefault(rotation, {})
        if tip in tips:
            raise ValueError("duplicate tip and orientation in cohort")
        tips[tip] = bool(success)
    return {
        "rotations": len(groups),
        "all_tips": sum(all(x.values()) for x in groups.values()),
        "any_tip": sum(any(x.values()) for x in groups.values()),
        "tip_cases": sum(len(x) for x in groups.values()),
        "tip_successes": sum(sum(x.values()) for x in groups.values()),
    }
