"""Compare contacts at all integrated poses with contacts at model control boundaries."""

import numpy as np


def summarize_contacts(substeps, boundaries):
    counts, end = np.asarray(substeps), np.asarray(boundaries)
    if (
        counts.ndim != 4
        or not counts.shape[0]
        or not counts.shape[1]
        or counts.shape[2:] != (10, 3)
        or counts.dtype.kind not in "iu"
        or end.dtype.kind not in "iu"
        or np.any(counts < 0)
        or not np.array_equal(end, counts[:, :, -1])
    ):
        raise ValueError("incomplete contact tape or changed decision-boundary observations")
    active = (counts > 0).any(axis=2)
    boundary = end > 0
    only_by_class = active & ~boundary
    any_interval = active.any(axis=2)
    boundary_interval = boundary.any(axis=2)
    only = any_interval & ~boundary_interval
    return {
        "decision_intervals": int(any_interval.size),
        "post_integration_samples": int(np.prod(counts.shape[:3])),
        "any_interval": int(any_interval.sum()),
        "boundary_interval": int(boundary_interval.sum()),
        "substep_only_interval": int(only.sum()),
        "episodes_with_substep_only_interval": int(only.any(axis=1).sum()),
        "substep_only_interval_by_class": only_by_class.sum(axis=(0, 1)).tolist(),
        "episodes_with_substep_only_class": only_by_class.any(axis=1).sum(axis=0).tolist(),
    }
