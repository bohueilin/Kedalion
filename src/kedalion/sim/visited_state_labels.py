"""Original-frame joins for offline teacher queries on generated, policy-visited states."""

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class LabelledVisits:
    groups: list[int]
    ticks: int
    episode_frame: np.ndarray
    features: np.ndarray
    teacher_deg: np.ndarray


def fit_visited(blocks, *, evaluation_groups):
    """Fit received-joint corrections from complete, disjoint training populations."""
    if (
        not blocks
        or not evaluation_groups
        or any(type(g) is not int or g < 0 for g in evaluation_groups)
    ):
        raise ValueError("expected named training and evaluation groups")
    used = set(evaluation_groups)
    if len(used) != len(evaluation_groups):
        raise ValueError("duplicate evaluation groups")
    x_rows, y_rows = [], []
    for b in blocks:
        if (
            not b.groups
            or any(type(g) is not int or g < 0 for g in b.groups)
            or b.groups != sorted(set(b.groups))
            or used.intersection(b.groups)
            or type(b.ticks) is not int
            or b.ticks < 1
        ):
            raise ValueError("source groups must be complete, distinct and held out of evaluation")
        ids = np.asarray([(2 * g + s, t) for g in b.groups for s in (0, 1) for t in range(b.ticks)])
        x, y = np.asarray(b.features), np.asarray(b.teacher_deg)
        observed_ids = np.asarray(b.episode_frame)
        if observed_ids.dtype.kind not in "iu" or not np.array_equal(observed_ids, ids):
            raise ValueError("original source episode and tick coverage changed")
        if (
            x.ndim != 2
            or x.shape[0] != len(ids)
            or x.shape[1] < 1
            or (x_rows and x.shape[1] != x_rows[0].shape[1])
            or y.shape != (len(ids), 3)
            or any(a.dtype.kind != "f" or not np.isfinite(a).all() for a in (x, y))
        ):
            raise ValueError("expected finite feature rows and three original-unit teacher labels")
        used.update(b.groups)
        x_rows.append(x)
        y_rows.append(y)
    w, _, rank, singular = np.linalg.lstsq(np.vstack(x_rows), np.vstack(y_rows), rcond=None)
    return {
        "coefficients": w,
        "rank": int(rank),
        "singular": singular,
        "rows_per_source": [len(x) for x in x_rows],
    }
