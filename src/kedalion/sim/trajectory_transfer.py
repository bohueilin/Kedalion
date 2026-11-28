"""Frozen-path interventions on the generated free-space relative-motion benchmark."""

import math

import numpy as np

from kedalion.sim.bimanual_alignment import _groups
from kedalion.sim.relative_motion import teacher_increment

SHAPES = ("sine", "triangle", "dwell", "harmonics")


def donor_wave(shape):
    """Normalized proximal-joint excursions at each of the 33 boundaries in the 32-tick task."""
    ticks = np.arange(33)
    if shape in ("sine", "harmonics"):
        harmonics = (1, 1, 1) if shape == "sine" else (1, 2, 3)
        return np.array([[math.sin(math.tau * int(t) / 32 * n) for n in harmonics] for t in ticks])
    if shape == "triangle":
        wave = np.interp(ticks, [0, 8, 16, 24, 32], [0, 1, 0, -1, 0])
    elif shape == "dwell":
        wave = np.interp(ticks, [0, 4, 12, 20, 28, 32], [0, 1, 1, -1, -1, 0])
    else:
        raise ValueError("unknown donor waveform")
    return np.repeat(wave[:, None], 3, axis=1)


def rollout_path(plant, groups, policy, *, shape, response):
    """Execute a predefined donor path and independently evolving receiving policy per twin."""
    groups = _groups(groups)
    wave = donor_wave(shape)
    if not np.isfinite(response) or not 0 < response <= 1:
        raise ValueError("expected response in (0, 1]")
    if not callable(policy) and policy not in ("hold", "teacher"):
        raise ValueError("expected hold, teacher or a feedback callback")

    donor0, receiver0, amplitude = plant._starts(groups, 61200)
    donor, receiver = donor0.copy(), receiver0.copy()
    initial_l, initial_r, jac = plant._measure(donor, receiver)
    left, right = initial_l, initial_r
    low, high = plant.receiver_ranges.T
    rows = {}
    for tick in range(32):
        error = (left - initial_l) - (right - initial_r)
        zeros = np.zeros_like(receiver)
        observations = {
            "paired": np.column_stack([donor, receiver, donor0, receiver0]),
            "structured": np.column_stack([receiver, error, zeros, zeros]),
            "receiver": np.column_stack([receiver, receiver0, zeros, zeros]),
        }
        teacher = np.stack([teacher_increment(j, e) for j, e in zip(jac, error, strict=True)])
        labels = np.clip(receiver + teacher, low, high) - receiver
        if callable(policy):
            proposal = np.asarray(
                policy({k: v.copy() for k, v in observations.items()}), dtype=float
            )
        else:
            proposal = teacher if policy == "teacher" else zeros
        if proposal.shape != receiver.shape or not np.isfinite(proposal).all():
            raise ValueError("policy must return three finite increments per episode")
        target = receiver + proposal
        if not np.isfinite(target).all():
            raise ValueError("expected finite policy target")
        bounded = np.clip(target, low, high)
        applied = bounded - receiver
        receiver = receiver + response * applied
        donor = donor0 + amplitude * wave[tick + 1]
        left, right, jac = plant._measure(donor, receiver)
        frame = observations | {
            "current_error_m": error,
            "next_error_m": (left - initial_l) - (right - initial_r),
            "labels": labels,
            "proposed": proposal,
            "applied": applied,
            "right_after": receiver,
            "clipped": bounded != target,
        }
        for key, value in frame.items():
            rows.setdefault(key, []).append(value.copy())
    return {key: np.stack(values, axis=1) for key, values in rows.items()} | {
        "group": np.repeat(groups, 2),
        "direction": np.tile([-1, 1], len(groups)),
    }
