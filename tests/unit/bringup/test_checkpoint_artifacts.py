"""Local inventories distinguish ACT weights, processor states and dataset feature order."""

import json
import shutil
import struct
from pathlib import Path

import pytest

from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from kedalion.evidence.sidecar_bus import MOTOR_NAMES

NAMES = [f"{arm}_{name}.pos" for arm in ("left", "right") for name in MOTOR_NAMES]
PRE = "policy_preprocessor.json"
POST = "policy_postprocessor.json"
STATE = "policy_preprocessor_step_0_normalizer_processor.safetensors"
UNSTATE = "policy_postprocessor_step_0_unnormalizer_processor.safetensors"


def write(path, value):
    path.write_bytes(canonical_json_line(value))
    return sha256_hex(path.read_bytes())


def tensor(path, value):
    # A genuine one-element float32 safetensor; the auditor never deserializes it.
    header = b'{"mean":{"dtype":"F32","shape":[1],"data_offsets":[0,4]}}'
    header += b" " * (-len(header) % 8)
    path.write_bytes(struct.pack("<Q", len(header)) + header + struct.pack("<f", value))


def plant(root):
    root.mkdir()
    shape = [len(NAMES)]
    write(
        root / "config.json",
        {
            "type": "act",
            "input_features": {"observation.state": {"type": "STATE", "shape": shape}},
            "output_features": {"action": {"type": "ACTION", "shape": shape}},
        },
    )
    for pipe, state, registry in (
        (PRE, STATE, "normalizer_processor"),
        (POST, UNSTATE, "unnormalizer_processor"),
    ):
        write(
            root / pipe,
            {
                "name": pipe[:-5],
                "steps": [
                    {"registry_name": registry, "config": {}, "state_file": state},
                    {"class": "example.IdentityProcessor", "config": {}},
                ],
            },
        )
        tensor(root / state, 2.5)
    tensor(root / "model.safetensors", 4)
    return root


def info(path, action=NAMES, position=NAMES):
    return write(
        path,
        {
            "codebase_version": "v3.0",
            "features": {
                key: {"shape": [len(NAMES)], "dtype": "float32", "names": names}
                for key, names in (("action", action), ("observation.state", position))
            },
        },
    )


def test_hashes_original_bytes_and_ordered_state_refs_without_loading_weights(
    tmp_path, monkeypatch
):
    from kedalion.bringup.checkpoint_artifacts import inventory

    policy = plant(tmp_path / "snapshot")
    i = tmp_path / "info.json"
    sha = info(i)
    total = {
        p.name: {"sha256": sha256_hex(p.read_bytes()), "bytes": p.stat().st_size}
        for p in policy.iterdir()
    }
    original = Path.read_bytes

    def metadata_only(self):
        assert self.suffix != ".safetensors", "tensor inventories must stream raw file bytes"
        return original(self)

    monkeypatch.setattr(Path, "read_bytes", metadata_only)
    result = inventory(policy, i, sha)
    assert result["files"] == total
    assert result["state_files"] == {
        PRE: [{"step": 0, "file": STATE}],
        POST: [{"step": 0, "file": UNSTATE}],
    }
    assert result["feature_orders"] == {
        "info_sha256": sha,
        "action": NAMES,
        "observation.state": NAMES,
    }
    assert result["actual_loaded_bytes"] == "UNVERIFIED"
    digest = result["inventory_sha256"]
    assert inventory(policy, i, sha, expected=digest)["inventory_sha256"] == digest
    with pytest.raises(ValueError, match="inventory digest"):
        inventory(policy, i, sha, expected="f" * 64)
    assert str(tmp_path) not in json.dumps(result)


def test_comparison_identifies_same_weights_different_normalizer_and_switched_names(
    tmp_path, capsys
):
    from kedalion.bringup.checkpoint_artifacts import main

    a = plant(tmp_path / "A")
    b = tmp_path / "B"
    shutil.copytree(a, b)
    tensor(b / STATE, 7)
    i, j = tmp_path / "a.json", tmp_path / "b.json"
    args = [
        str(a),
        "--dataset-info",
        str(i),
        "--info-sha256",
        info(i),
        "--compare",
        str(b),
        "--compare-dataset-info",
        str(j),
        "--compare-info-sha256",
        info(j, NAMES[::-1]),
    ]
    assert main(args) == 0
    r = json.loads(capsys.readouterr().out)
    comp = r["comparison"]
    assert comp["weights_bytes"] == "SAME" and comp["policy_config_bytes"] == "SAME"
    assert comp["processor_json_bytes"] == {PRE: "SAME", POST: "SAME"}
    assert comp["state_files"] == {"added": [], "removed": [], "changed": [STATE]}
    assert comp["feature_order"] == {"action": "DIFFERENT", "observation.state": "SAME"}
    assert comp["info_bytes"] == "DIFFERENT" and comp["behavior"] == "UNVERIFIED"


def test_config_and_step_reference_change_and_missing_order_reported_separately(tmp_path):
    from kedalion.bringup.checkpoint_artifacts import compare, inventory

    a = plant(tmp_path / "A")
    b = tmp_path / "B"
    shutil.copytree(a, b)
    (b / "config.json").write_bytes((b / "config.json").read_bytes() + b"\n")
    pipe = json.loads((b / PRE).read_bytes())
    pipe["steps"][0]["state_file"] = "new.safetensors"
    write(b / PRE, pipe)
    (b / STATE).rename(b / "new.safetensors")
    (b / "orphan.safetensors").write_bytes(b"not a declared dependency")
    i = tmp_path / "order.json"
    ri = info(i, position=None)
    ra, rb = inventory(a), inventory(b, i, ri)
    assert ra["feature_orders"] == {"info_sha256": None, "action": None, "observation.state": None}
    assert (
        rb["feature_orders"]["action"] == NAMES
        and rb["feature_orders"]["observation.state"] is None
    )
    c = compare(ra, rb)
    assert c["feature_order"] == {"action": "UNVERIFIED", "observation.state": "UNVERIFIED"}
    assert c["info_bytes"] == "UNVERIFIED" and c["policy_config_bytes"] == "DIFFERENT"
    assert c["state_files"] == {"added": ["new.safetensors"], "removed": [STATE], "changed": []}
    assert c["processor_json_bytes"][PRE] == "DIFFERENT"
    assert "orphan.safetensors" not in rb["files"]


@pytest.mark.parametrize(
    "damage",
    [
        "missing_state",
        "state_link",
        "state_escape",
        "state_absolute",
        "state_directory",
        "redirect_checkpoint",
        "missing_post",
        "duplicate_step_key",
        "empty_weight",
        "wrong_policy",
        "unpaired_info",
        "wrong_info_pin",
        "bad_order",
        "foreign_motor",
        "unpaired_comparison",
    ],
)
def test_refuses_incomplete_or_redirected_evidence_without_a_partial_report(
    tmp_path, capsys, damage
):
    from kedalion.bringup.checkpoint_artifacts import main

    policy = plant(tmp_path / "snapshot")
    args = [str(policy)]
    state = policy / STATE
    if damage == "missing_state":
        state.unlink()
    elif damage == "state_link":
        state.unlink()
        state.symlink_to(policy / UNSTATE)
    elif damage in ("state_escape", "state_absolute"):
        p = json.loads((policy / PRE).read_bytes())
        p["steps"][0]["state_file"] = (
            "../snapshot/" + STATE if damage == "state_escape" else str(state)
        )
        write(policy / PRE, p)
    elif damage == "state_directory":
        state.unlink()
        state.mkdir()
    elif damage == "redirect_checkpoint":
        alias = tmp_path / "last"
        alias.symlink_to(policy, target_is_directory=True)
        args[0] = str(alias)
    elif damage == "missing_post":
        (policy / POST).unlink()
    elif damage == "duplicate_step_key":
        (policy / PRE).write_bytes(b'{"name":"p","steps":[],"steps":[]}')
    elif damage == "empty_weight":
        (policy / "model.safetensors").write_bytes(b"")
    elif damage == "wrong_policy":
        write(policy / "config.json", {"type": "other"})
    elif damage in ("bad_order", "foreign_motor", "wrong_info_pin", "unpaired_info"):
        i = tmp_path / "info.json"
        names = (
            NAMES[:]
            if damage not in ("bad_order", "foreign_motor")
            else [*NAMES[:-1], NAMES[0] if damage == "bad_order" else "unregistered"]
        )
        pin = info(i, names)
        args += ["--dataset-info", str(i)]
        if damage != "unpaired_info":
            args += ["--info-sha256", "a" * 64 if damage == "wrong_info_pin" else pin]
    else:
        args += ["--compare-expect", "0" * 64]
    assert main(args) == 2
    out = capsys.readouterr()
    assert "refused" in out.err and not out.out


def test_replacement_after_hashing_does_not_publish_a_mixed_checkpoint(tmp_path, monkeypatch):
    from kedalion.bringup import checkpoint_artifacts as artifacts

    policy = plant(tmp_path / "snapshot")
    original = artifacts._read

    def replace_after_read(path, seen, **kwargs):
        entry = original(path, seen, **kwargs)
        if path.name == POST:
            replacement = tmp_path / "replacement"
            replacement.write_bytes((policy / "model.safetensors").read_bytes())
            replacement.replace(policy / "model.safetensors")
        return entry

    monkeypatch.setattr(artifacts, "_read", replace_after_read)
    with pytest.raises(ValueError, match="changed during inventory"):
        artifacts.inventory(policy)


def test_different_weights_and_equal_feature_order_with_distinct_info_bytes(tmp_path):
    from kedalion.bringup.checkpoint_artifacts import compare, inventory

    a, b = plant(tmp_path / "A"), plant(tmp_path / "B")
    tensor(b / "model.safetensors", -1)
    i, j = tmp_path / "first.json", tmp_path / "second.json"
    sha = info(i)
    j.write_bytes(i.read_bytes() + b"\n")
    c = compare(inventory(a, i, sha), inventory(b, j, sha256_hex(j.read_bytes())))
    assert c["weights_bytes"] == "DIFFERENT" and c["policy_config_bytes"] == "SAME"
    assert c["feature_order"] == {"action": "SAME", "observation.state": "SAME"}
    assert c["info_bytes"] == "DIFFERENT" and c["behavior"] == "UNVERIFIED"
