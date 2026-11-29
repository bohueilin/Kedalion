"""Generated policy fixtures bind interpretation and role to the saved numeric checkpoint."""

import copy
import hashlib
import json

import pytest


def digest(b):
    return hashlib.sha256(b).hexdigest()


def setup(tmp_path, residual):
    folder = tmp_path / "pretrained_model"
    folder.mkdir()
    train = {"seed": 1904, "steps": 768, "dataset": {"episodes": list(range(4))}}
    processor = {
        "steps": [
            {
                "registry_name": "normalizer_processor",
                "state_file": "scale.safetensors",
                "config": {"eps": 1e-8},
            }
        ]
    }
    payloads = {
        "model.safetensors": b"model",
        "scale.safetensors": b"scale",
        "train_config.json": json.dumps(train).encode(),
        "policy_preprocessor.json": json.dumps(processor).encode(),
    }
    for k, v in payloads.items():
        (folder / k).write_bytes(v)
    members = {"pretrained_model/" + k: digest(v) for k, v in payloads.items()}
    checks = json.dumps({"000768": members}).encode()
    pins = {
        k: digest(k.encode())
        for k in ("study", "budget", "amendment", "residual_study", "scale", "encoder")
    }
    pins["std_f32"] = [1.0] * 12
    a = {
        "phase": "training",
        "cohort": "compact",
        "seed": 1904,
        "steps": 768,
        "scope": "SIMULATION_ONLY",
        "study_sha256": pins["study"],
        "budget_sha256": pins["budget"],
        "batch_amendment_sha256": pins["amendment"],
    }
    if residual:
        a.update(
            representation="ISSUE_ANCHOR_RESIDUAL",
            residual_study_sha256=pins["residual_study"],
            transform_sha256=pins["encoder"],
        )
    attempt = json.dumps(a).encode()
    c = {
        "schema": "kedalion.sim.issue_anchor_residual.v1",
        "scope": "SIMULATION_ONLY",
        "representation": "ISSUE_ANCHOR_RESIDUAL",
        "seed": 1904,
        "cohort": "compact",
        "steps": 768,
        "attempt_sha256": digest(attempt),
        "checkpoints_sha256": digest(checks),
        "encoder_sha256": pins["encoder"],
        "residual_study_sha256": pins["residual_study"],
        "common_scale_source_sha256": pins["scale"],
        "action_std_f32": [1.0] * 12,
        "eps": 1e-8,
        "scale_tensor_file": "scale.safetensors",
        "scale_tensor_sha256": digest(b"scale"),
        "policy_sha256": digest(b"model"),
        "processor_sha256": digest(payloads["policy_preprocessor.json"]),
    }
    return folder, checks, attempt, c, pins


@pytest.mark.parametrize("residual", [False, True])
def test_interpretation_bound_to_checkpoint_and_requested_arm(tmp_path, residual):
    from kedalion.bringup.generated_checkpoint_contract import verify_arm

    folder, checks, attempt, c, pins = setup(tmp_path, residual)
    result = verify_arm(
        folder,
        checks,
        attempt,
        role="compact",
        seed=1904,
        steps=768,
        groups=2,
        expected=pins,
        residual=c if residual else None,
    )
    assert result["representation"] == ("ISSUE_ANCHOR_RESIDUAL" if residual else "ABSOLUTE")
    assert result["members"]["model.safetensors"] == digest(b"model")


@pytest.mark.parametrize(
    "attack",
    [
        "swapped_names",
        "extra",
        "wrong_role",
        "wrong_seed",
        "missing_contract",
        "abs_as_residual",
        "scale_file",
        "wrong_eps",
        "tampered_scale",
        "positive_wrong_scale",
        "wrong_study",
        "wrong_episodes",
        "wrong_step",
        "missing_member",
        "forged_attempt",
    ],
)
def test_semantic_mixups_refused(tmp_path, attack):
    from kedalion.bringup.generated_checkpoint_contract import verify_arm

    folder, checks, attempt, c, pins = setup(tmp_path, attack != "abs_as_residual")
    n = json.loads(checks)
    options = dict(
        role="compact", seed=1904, steps=768, groups=2, expected=pins, residual=copy.deepcopy(c)
    )
    if attack == "swapped_names":
        a, b = "pretrained_model/model.safetensors", "pretrained_model/scale.safetensors"
        n["000768"][a], n["000768"][b] = n["000768"][b], n["000768"][a]
        checks = json.dumps(n).encode()
    elif attack == "extra":
        (folder / "other").write_bytes(b"extra")
    elif attack == "wrong_role":
        options["role"] = "broad"
    elif attack == "wrong_seed":
        options["seed"] += 1
    elif attack == "missing_contract":
        options["residual"] = None
    elif attack == "scale_file":
        options["residual"]["scale_tensor_file"] = "../scale.safetensors"
    elif attack == "wrong_eps":
        options["residual"]["eps"] = 0.5
    elif attack == "tampered_scale":
        options["residual"]["action_std_f32"][0] = -1
    elif attack == "positive_wrong_scale":
        options["residual"]["action_std_f32"][1] = 2.0
    elif attack == "wrong_study":
        options["expected"] = pins | {"budget": "0" * 64}
    elif attack == "wrong_episodes":
        options["groups"] = 96
    elif attack == "wrong_step":
        options["steps"] = 769
    elif attack == "missing_member":
        (folder / "scale.safetensors").unlink()
    elif attack == "forged_attempt":
        options["residual"]["attempt_sha256"] = "f" * 64
    with pytest.raises(ValueError):
        verify_arm(folder, checks, attempt, **options)
