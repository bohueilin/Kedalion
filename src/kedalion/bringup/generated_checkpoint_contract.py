"""Verify a numeric generated-study checkpoint before interpreting its native action units."""

from pathlib import Path

import numpy as np

from kedalion.evidence.canonical import sha256_hex, strict_json_loads


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def verify_arm(folder, checkpoints, attempt, *, role, seed, steps, groups, expected, residual=None):
    """Check role, exact named files, native training population and action interpretation."""
    a = strict_json_loads(attempt)
    inv = strict_json_loads(checkpoints)
    _require(
        a.get("scope") == "SIMULATION_ONLY"
        and a.get("phase") == "training"
        and a.get("cohort") == role
        and a.get("seed") == seed
        and a.get("steps") == steps
        and a.get("study_sha256") == expected["study"]
        and a.get("budget_sha256") == expected["budget"]
        and a.get("batch_amendment_sha256") == expected["amendment"],
        "training arm or prospective budget mismatch",
    )
    _require(list(inv) == [f"{steps:06d}"], "unexpected numeric checkpoint")
    members = {
        k.removeprefix("pretrained_model/"): v
        for k, v in inv[f"{steps:06d}"].items()
        if k.startswith("pretrained_model/")
    }
    folder = Path(folder)
    entries = list(folder.iterdir())
    _require(all(p.is_file() and not p.is_symlink() for p in entries), "invalid policy directory")
    actual = {p.name: sha256_hex(p.read_bytes()) for p in entries}
    _require(
        actual == members
        and {"model.safetensors", "train_config.json", "policy_preprocessor.json"}
        <= members.keys(),
        "policy directory differs from the exact named checkpoint members",
    )
    cfg = strict_json_loads((folder / "train_config.json").read_bytes())
    _require(
        cfg.get("seed") == seed
        and cfg.get("steps") == steps
        and cfg.get("dataset", {}).get("episodes") == list(range(2 * groups)),
        "saved training configuration has a different population, step or seed",
    )
    representation = a.get("representation", "ABSOLUTE")
    result = {"representation": representation, "members": members}
    if residual is None:
        _require(representation == "ABSOLUTE", "missing residual interpretation")
        return result

    _require(
        representation == residual.get("representation") == "ISSUE_ANCHOR_RESIDUAL"
        and residual.get("scope") == "SIMULATION_ONLY"
        and residual.get("schema") == "kedalion.sim.issue_anchor_residual.v1"
        and residual.get("cohort") == role
        and residual.get("seed") == seed
        and residual.get("steps") == steps
        and residual.get("attempt_sha256") == sha256_hex(attempt)
        and residual.get("checkpoints_sha256") == sha256_hex(checkpoints)
        and residual.get("residual_study_sha256")
        == a.get("residual_study_sha256")
        == expected["residual_study"]
        and residual.get("encoder_sha256") == a.get("transform_sha256") == expected["encoder"]
        and residual.get("common_scale_source_sha256") == expected["scale"]
        and residual.get("policy_sha256") == members["model.safetensors"]
        and residual.get("processor_sha256") == members["policy_preprocessor.json"],
        "wrong residual study, action interpretation or training identity",
    )
    cfg = strict_json_loads((folder / "policy_preprocessor.json").read_bytes())
    normals = [s for s in cfg["steps"] if s["registry_name"] == "normalizer_processor"]
    _require(len(normals) == 1, "expected one native normalizer")
    saved = normals[0]["state_file"]
    std = np.asarray(residual.get("action_std_f32"))
    _require(
        saved in members
        and saved == residual.get("scale_tensor_file")
        and members[saved] == residual.get("scale_tensor_sha256")
        and 0 < residual.get("eps", 0) == normals[0]["config"]["eps"]
        and std.shape == (12,)
        and std.dtype.kind in "fi"
        and np.isfinite(std).all()
        and np.all(std >= 0)
        and np.array_equal(std, expected["std_f32"]),
        "residual scale differs from original units or saved processor",
    )
    return result
