"""A factor checkpoint has to carry its original transform and decode units."""

import numpy as np
import pytest


def fixture(cell="both"):
    pins = {
        x: str(i % 10) * 64
        for i, x in enumerate(
            (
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
            ),
            1,
        )
    }
    sd = np.arange(12, dtype=np.float32)
    vel = np.arange(6, dtype=np.float32)
    rms = sd + 1
    scales = {"velocity_rms": vel.tolist(), "action_rms": rms.tolist()}
    h = cell in ("both", "history")
    r = cell in ("both", "scale")
    c = {
        "schema": "kedalion.sim.causal-scale-residual.v1",
        "scope": "SIMULATION_ONLY",
        "representation": "GENERATED_FACTOR_RESIDUAL",
        "seed": 1904,
        "cohort": "broad",
        "cell": cell,
        "steps": 768,
        "uses_causal_history": h,
        "uses_residual_rms": r,
        "eps": 1e-8,
        "absolute_std_f32": sd.tolist(),
        "velocity_rms_f32": vel.tolist(),
        "effective_action_scale_f32": (rms if r else sd).tolist(),
        **pins,
    }
    return c, cell, 1904, 768, pins, scales, sd, 1e-8


@pytest.mark.parametrize("cell", ["history", "scale", "both"])
def test_resolves_original_units_from_bound_sources(cell):
    from kedalion.bringup.causal_residual_contract import resolve_scales

    args = fixture(cell)
    a, v = resolve_scales(*args)
    assert np.array_equal(a, np.arange(12, dtype=np.float32) + (cell != "history"))
    assert np.array_equal(v, np.arange(6, dtype=np.float32))


@pytest.mark.parametrize(
    "fault",
    [
        "base",
        "other_seed",
        "false_role",
        "wrong_pin",
        "missing_pin",
        "wrong_eps",
        "altered_effective",
        "tampered_std",
        "tampered_history",
        "wrong_flag",
        "output_decode_state",
    ],
)
def test_refuses_missing_or_wrong_conditional_decode(fault):
    from kedalion.bringup.causal_residual_contract import resolve_scales

    args = fixture()
    c = args[0]
    if fault == "base":
        c["schema"] = "kedalion.sim.issue_anchor_residual.v1"
    if fault == "other_seed":
        c["seed"] = 1905
    if fault == "false_role":
        c["cohort"] = "compact"
    if fault == "wrong_pin":
        c["policy_sha256"] = "a" * 64
    if fault == "missing_pin":
        del args[4]["attempt_sha256"]
    if fault == "wrong_eps":
        c["eps"] = 0.001
    if fault == "altered_effective":
        c["effective_action_scale_f32"][4] += 1
    if fault == "tampered_std":
        c["absolute_std_f32"][7] += 1
    if fault == "tampered_history":
        c["velocity_rms_f32"][1] += 1
    if fault == "wrong_flag":
        c["uses_causal_history"] = 1
    if fault == "output_decode_state":
        c["representation"] = "ABSOLUTE"
    with pytest.raises(ValueError):
        resolve_scales(*args)
