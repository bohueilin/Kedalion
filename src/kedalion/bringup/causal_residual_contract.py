"""Verify generated causal-history and action-scale checkpoint interpretation on reload."""

from __future__ import annotations

import re

import numpy as np

PINS = (
    "factor_study_sha256",
    "training_scales_sha256",
    "source_arrow_sha256",
    "attempt_sha256",
    "checkpoints_sha256",
    "encoder_sha256",
    "feature_transform_sha256",
    "saved_processor_tensor_sha256",
    "policy_sha256",
    "processor_sha256",
)


def _same(values, expected):
    if not isinstance(values, list) or any(type(v) not in (float, int) for v in values):
        return False
    return expected.shape == (len(values),) and np.array_equal(
        np.asarray(values, np.float64), expected.astype(np.float64)
    )


def resolve_scales(contract, cell, seed, steps, pins, training_scales, saved_std, eps):
    """Return the action and history scales only after binding the policy and source evidence."""
    c = contract
    if (
        cell not in ("history", "scale", "both")
        or type(seed) is not int
        or type(steps) is not int
        or c.get("schema") != "kedalion.sim.causal-scale-residual.v1"
        or c.get("scope") != "SIMULATION_ONLY"
        or c.get("representation") != "GENERATED_FACTOR_RESIDUAL"
        or c.get("cohort") != "broad"
        or c.get("cell") != cell
        or type(c.get("seed")) is not int
        or c["seed"] != seed
        or type(c.get("steps")) is not int
        or c["steps"] != steps
        or c.get("uses_causal_history") is not (cell in ("history", "both"))
        or c.get("uses_residual_rms") is not (cell in ("scale", "both"))
        or type(eps) not in (float, int)
        or not 0 < eps <= np.finfo(np.float32).max
        or c.get("eps") != eps
    ):
        raise ValueError("wrong generated treatment checkpoint, seed, scale mode or native epsilon")
    if set(pins) != set(PINS) or any(
        not isinstance(pins[k], str)
        or not re.fullmatch(r"[0-9a-f]{64}", pins[k])
        or c.get(k) != pins[k]
        for k in PINS
    ):
        raise ValueError("missing or changed checkpoint/transform source")
    standard = np.asarray(saved_std)
    rms = np.asarray(training_scales["action_rms"], np.float32)
    velocity = np.asarray(training_scales["velocity_rms"], np.float32)
    if (
        standard.dtype != np.float32
        or standard.shape != (12,)
        or rms.shape != (12,)
        or velocity.shape != (6,)
        or any(not np.isfinite(v).all() or np.any(v < 0) for v in (standard, rms, velocity))
    ):
        raise ValueError("invalid source residual or velocity scale")
    chosen = rms if cell in ("scale", "both") else standard
    if not (
        _same(c.get("absolute_std_f32"), standard)
        and _same(c.get("effective_action_scale_f32"), chosen)
        and _same(c.get("velocity_rms_f32"), velocity)
    ):
        raise ValueError("checkpoint scale differs from its independently named training source")
    return chosen, velocity
