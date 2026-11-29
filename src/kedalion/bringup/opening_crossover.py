"""Compare first-frame forecasts after exchanging the unseen suffix of a generated clip."""

import numpy as np


def summarize_opening(groups, episode_ids, targets, natural, swapped, changed_pixels):
    gs = np.asarray(groups)
    ids, truth, direct, crossed, pixels = map(
        np.asarray, (episode_ids, targets, natural, swapped, changed_pixels)
    )
    if (
        gs.ndim != 1
        or not gs.size
        or gs.dtype.kind not in "iu"
        or np.any(gs < 0)
        or np.any(gs[1:] <= gs[:-1])
        or ids.dtype.kind not in "iu"
        or not np.array_equal(ids, np.column_stack((2 * gs, 2 * gs + 1)).ravel())
    ):
        raise ValueError("expected ordered original twin episode identities")
    n = len(gs)
    if (
        direct.shape != (2 * n, 4, 12)
        or crossed.shape != direct.shape
        or truth.shape != (2 * n, 12)
        or pixels.shape != (n,)
        or pixels.dtype != bool
        or any(x.dtype.kind != "f" or not np.isfinite(x).all() for x in (direct, crossed, truth))
    ):
        raise ValueError("incorrect forecast, original action or pixel-change inventory")
    pairs = direct.reshape(n, 2, 4, 12)
    if not np.array_equal(crossed.reshape(pairs.shape), pairs[:, ::-1]):
        raise ValueError("exchanging input twins did not exchange the frozen forecasts")
    difference = pairs[:, 1].astype(float) - pairs[:, 0].astype(float)
    changed = np.any(difference != 0, axis=(1, 2))
    if np.any(changed & ~pixels):
        raise ValueError("different output recorded on identical observations")
    truth = truth.astype(float)
    natural_mae = abs(direct[:, 0, :3] - truth[:, :3]).reshape(n, 2, 3).mean(axis=(1, 2))
    swapped_mae = abs(crossed[:, 0, :3] - truth[:, :3]).reshape(n, 2, 3).mean(axis=(1, 2))
    delta = natural_mae - swapped_mae
    target_difference = truth[1::2, :3] - truth[::2, :3]
    alignment = np.sum(difference[:, 0, :3] * target_difference, axis=1)
    return {
        "groups": gs.tolist(),
        "changed_output_groups": gs[changed].tolist(),
        "changed_pixels": int(pixels.sum()),
        "changed_output_given_changed_pixels": int((changed & pixels).sum()),
        "donor_natural_minus_swapped_mae_deg": delta.tolist(),
        "donor_direction_signs": np.sign(alignment).astype(int).tolist(),
        "mean_abs_output_difference": np.abs(difference).mean(axis=0).tolist(),
        "max_abs_output_difference": np.abs(difference).max(axis=0).tolist(),
    }
