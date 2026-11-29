"""Evaluate the frozen cue learner on its own history with or without pixel abstention."""

import numpy as np

from kedalion.sim.bimanual_alignment import _groups
from kedalion.sim.card_abstention import apply_card_decisions, classify_card
from kedalion.sim.card_interventions import make_card
from kedalion.sim.cue_feedback import cue_rollout
from kedalion.sim.relative_motion import teacher_increment
from kedalion.sim.visible_motion_task import read_cue


def abstention_rollout(plant, model, groups, task, family, policy, *, images=None):
    """Return one matched cell, including unmodified proposals and post-limit motion."""
    if policy not in ("raw", "guarded", "hold", "component"):
        raise ValueError("unknown abstention study policy")
    groups = _groups(groups)
    if images is None:
        images = [make_card(g, d, task, family) for g in groups for d in (-1, 1)]
    elif len(images) != 2 * len(groups):
        raise ValueError("expected one observed image or absence per signed trajectory")
    present = np.array([im is not None for im in images])
    # The fixed experiment assigns one observation family to the whole batch.
    if np.any(present) and not np.all(present):
        raise ValueError("each cell requires uniform observation availability")
    cards = np.stack(images) if present.all() else None
    decision = np.array([classify_card(im) for im in images])
    component = np.array(
        [
            (read_cue(b"P5\n64 48\n255\n" + im.tobytes()) or 0) if im is not None else 0
            for im in images
        ]
    )
    donor0, receiver0, _ = plant._starts(groups, 61200)
    left0, right0, _ = plant._measure(donor0, receiver0)
    no_proposal = np.full_like(receiver0, np.nan)
    proposals = [no_proposal]

    def decide(history, observed):
        proposal = no_proposal
        if policy in ("raw", "guarded") and observed is not None:
            proposal = model.predict(history, observed)
        proposals.append(proposal.copy())
        if policy == "guarded":
            return apply_card_decisions(decision, proposal)
        if policy == "raw" and observed is not None:
            return proposal
        if policy == "component" and np.any(component):
            current = history[:, 1]
            left, right, jac = plant._measure(current[:, :3], current[:, 3:])
            desired = component[:, None] * (left - left0) - (right - right0)
            return np.rad2deg(
                np.stack(
                    [
                        teacher_increment(j, delta) if sign else np.zeros(3)
                        for j, delta, sign in zip(jac, desired, component, strict=True)
                    ]
                )
            )
        return np.zeros_like(receiver0)

    trace = cue_rollout(plant, groups, task, cards, decide)
    first = trace["history_rad"][:, 1, 1]
    left, _, jac = plant._measure(first[:, :3], first[:, 3:])
    target = task * np.rad2deg(
        np.stack([teacher_increment(j, delta) for j, delta in zip(jac, left - left0, strict=True)])
    )
    receiver = trace["receiver_after_rad"]
    donor = trace["donor_after_rad"]
    # Measure receiver displacement directly. Task tracking error also includes donor motion.
    offsets = np.empty_like(receiver)
    for tick in range(receiver.shape[1]):
        _, site, _ = plant._measure(donor[:, tick], receiver[:, tick])
        offsets[:, tick] = site - right0
    return trace | {
        "card": cards if cards is not None else np.empty((len(images), 0), dtype=np.uint8),
        "present": present,
        "decision": decision,
        "component": component,
        "raw_deg": np.stack(proposals, axis=1),
        "executed_deg": np.rad2deg(receiver - trace["history_rad"][:, :, 1, 3:]),
        "receiver_offset_m": offsets,
        "target_deg": target,
    }
