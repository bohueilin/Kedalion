"""Fit updates to a prior motion clone along a spectrum derived from its training rows."""

import numpy as np


def anchored_path(features, teacher_deg, prior):
    """Return receiver-increment coefficients; unsupported feature directions keep the prior."""
    x, y, w = (np.asarray(a, dtype=float) for a in (features, teacher_deg, prior))
    if (
        x.ndim != 2
        or min(x.shape) < 1
        or y.shape != (len(x), 3)
        or w.shape != (x.shape[1], 3)
        or any(not np.isfinite(a).all() for a in (x, y, w))
    ):
        raise ValueError("expected complete finite training and prior arrays")
    peak = np.max(abs(x), axis=0)
    peak[peak == 0] = 1
    relative = x / peak
    rms = np.linalg.norm(relative, axis=0)
    rms[rms == 0] = 1
    u, s, vt = np.linalg.svd(relative / rms, full_matrices=False)
    keep = s > s[0] * max(x.shape) * np.finfo(float).eps
    if not np.any(keep):
        raise ValueError("no observed feature direction")
    s = s[keep]
    residual = y - np.einsum("ij,jk->ik", x, w, optimize=False)
    projected = np.einsum("ij,ik->jk", u[:, keep], residual, optimize=False)
    spectrum = s**2
    penalties = {
        "prior": None,
        "strongest": float(spectrum[0]),
        "middle": float(np.median(spectrum)),
        "weakest": float(spectrum[-1]),
        "unpenalized": 0.0,
    }
    coefficients = {"prior": w.copy()}
    for name, value in penalties.items():
        if value is None:
            continue
        directions = (s / (spectrum + value))[:, None] * projected
        update = np.einsum("ij,ik->jk", vt[keep], directions, optimize=False)
        fitted = w + update / rms[:, None] / peak[:, None]
        if not np.isfinite(fitted).all():
            raise ValueError("nonfinite anchored fit")
        coefficients[name] = fitted
    return {"rank": len(s), "singular": s, "penalty": penalties, "coefficients": coefficients}
