"""Replay an observed first-decision policy on its own simulated follow or mirror trajectory."""

import math

import numpy as np

from kedalion.sim.bimanual_alignment import _groups
from kedalion.sim.relative_motion import teacher_increment


def cue_rollout(plant, group_ids, task, cards, policy, *, ticks=32, seed_base=61200):
    """Use the held-first-tick protocol, fixed card and ideal full position response.

    The learner receives only two realized six-joint poses and the observed image.
    It issues three receiver increments in degrees. The signed geometry is available
    only to the teacher and scorer. None delivers an absent observation to the callback.
    The 32-slot sine is the original donor program.
    """
    groups = _groups(group_ids)
    if type(task) is not int or task not in (-1, 1):
        raise ValueError("task must be the follow or mirror sign")
    if type(ticks) is not int or ticks <= 0:
        raise ValueError("ticks must be a positive integer")
    if not callable(policy) and policy not in ("hold", "teacher"):
        raise ValueError("unknown feedback control")
    if cards is not None:
        cards = np.asarray(cards)
        if cards.shape != (2 * len(groups), 48, 64) or cards.dtype != np.uint8:
            raise ValueError("expected one byte image per signed trajectory")

    donor0, receiver, amplitude = plant._starts(groups, seed_base)
    donor = donor0.copy()
    left0, right0, _ = plant._measure(donor, receiver)
    previous = np.column_stack((donor, receiver))
    low, high = plant.receiver_ranges.T
    rows = {}
    for tick in range(ticks):
        current = np.column_stack((donor, receiver))
        history = np.stack((previous, current), axis=1)
        if tick == 0 or policy == "hold":
            issued = np.zeros_like(receiver)
        elif policy == "teacher":
            left, right, jac = plant._measure(donor, receiver)
            desired = task * (left - left0) - (right - right0)
            issued = np.rad2deg(
                np.stack([teacher_increment(j, d) for j, d in zip(jac, desired, strict=True)])
            )
        else:
            observed = None if cards is None else cards.copy()
            issued = np.array(policy(history.copy(), observed), dtype=float, copy=True)
        if issued.shape != receiver.shape or not np.isfinite(issued).all():
            raise ValueError("prediction must contain three finite increments per trajectory")
        target = receiver + np.deg2rad(issued)
        receiver = np.clip(target, low, high)
        previous = current
        donor = donor0 + amplitude * math.sin(math.tau * (tick + 1) / 32)
        left, right, _ = plant._measure(donor, receiver)
        frame = {
            "history_rad": history,
            "issued_deg": issued,
            "receiver_after_rad": receiver,
            "donor_after_rad": donor,
            "next_error_m": task * (left - left0) - (right - right0),
            "clipped": target != receiver,
        }
        for name, value in frame.items():
            rows.setdefault(name, []).append(value)
    return {key: np.stack(values, axis=1) for key, values in rows.items()} | {
        "group": np.repeat(groups, 2),
        "direction": np.tile([-1, 1], len(groups)),
    }
