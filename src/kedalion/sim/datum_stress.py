"""Synthetic gripperframe observation interventions for the anchored relative-motion study."""

import numpy as np

# Appendix Table 9 kill criterion 1 supplies these illustrative stress inputs.
# Only the sampled gripperframe positions participate in the real map acceptance.
POINT_M = 0.015
BASE_RAD = np.deg2rad(2)
BASIS = np.array([[0.0, -1, 0], [1, 0, 0], [0, 0, 1]])
CASES = (
    "exact",
    "translation_donor",
    "translation_receiver",
    "translation_both",
    "basis_consistent",
    "basis_misread",
    "wrong_sign",
    *(
        f"{family}_{arm}_{axis}_{direction}"
        for family in ("body", "base")
        for arm in ("donor", "receiver", "opposed")
        for axis in "xyz"
        for direction in ("plus", "minus")
    ),
)


def _rotation(axis, angle):
    x, y, z = axis
    skew = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + np.sin(angle) * skew + (1 - np.cos(angle)) * (skew @ skew)


def measure_points(case, xyz, orientations, base_centres):
    """Return donor and receiver points in the observation's coordinate frame, in metres."""
    if case not in CASES:
        raise ValueError("unknown observation stress case")
    xyz, orientations, base_centres = (
        np.asarray(v, dtype=float) for v in (xyz, orientations, base_centres)
    )
    if (
        xyz.ndim != 3
        or xyz.shape[1:] != (2, 3)
        or orientations.shape != (*xyz.shape, 3)
        or base_centres.shape != (2, 3)
        or not all(np.isfinite(v).all() for v in (xyz, orientations, base_centres))
    ):
        raise ValueError("expected finite two-arm point, site rotation and base geometry")
    observed = xyz.copy()
    if case.startswith("translation_"):
        if case in ("translation_donor", "translation_both"):
            observed[:, 0, 0] += POINT_M
        if case in ("translation_receiver", "translation_both"):
            observed[:, 1, 1] -= POINT_M
    elif case.startswith("basis_"):
        observed = xyz @ BASIS.T
    elif case.startswith(("body_", "base_")):
        family, role, axis_name, direction = case.split("_")
        axis = np.eye(3)["xyz".index(axis_name)]
        signs = {"donor": (1, 0), "receiver": (0, 1), "opposed": (1, -1)}[role]
        for i, sign in enumerate(signs):
            if sign == 0:
                continue
            sense = sign if direction == "plus" else -sign
            if family == "body":
                observed[:, i] += orientations[:, i] @ (sense * axis * POINT_M)
            else:
                turn = _rotation(axis, sense * BASE_RAD)
                observed[:, i] = base_centres[i] + (xyz[:, i] - base_centres[i]) @ turn.T
    return observed


def points_in_model_frame(case, observed):
    """Evaluate absolute point errors after restoring world coordinates for a basis change."""
    if case not in CASES:
        raise ValueError("unknown observation stress case")
    return observed @ BASIS if case.startswith("basis_") else observed


def relative_signal(case, current, anchor):
    """Restore the trained control coordinates except in the deliberately misread case."""
    if case not in CASES:
        raise ValueError("unknown observation stress case")
    current, anchor = np.asarray(current), np.asarray(anchor)
    if current.shape != anchor.shape:
        raise ValueError("expected a paired anchor for every current observation")
    drift = current - anchor
    if drift.ndim != 3 or drift.shape[1:] != (2, 3) or not np.isfinite(drift).all():
        raise ValueError("expected paired current and anchor point geometry")
    relative = drift[:, 0] - drift[:, 1]
    if case == "basis_consistent":
        return relative @ BASIS
    return -relative if case == "wrong_sign" else relative
