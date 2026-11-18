"""Offline checkpoint selection uses the 0.6.1 writer layout and an explicit prior rule pin."""

import json
import struct

import pytest

from kedalion.bringup.shadow import checkpoint_sha256
from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from kedalion.experiments.spec import freeze
from tests.unit.test_experiment_freeze import _spec


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(canonical_json_line(data))


def digest(path):
    return sha256_hex(path.read_bytes())


def plant(root, *, step=7, total=21, freq=7, kind="fixed_training_step", spec_rule=None):
    rule = root / "owner-rule.json"
    write(
        rule,
        {
            "schema_id": "kedalion.checkpoint-selection.v1",
            "kind": kind,
            "experiment_id": "stage-a-task1-act",
            "step": step,
            "training_seed": 1000,
            "job_name": "stage-a",
            "policy_type": "act",
            "dataset_repo_id": "fixture/selected",
        },
    )
    run = root / "original-run"
    checkpoint = run / "checkpoints" / f"{step:0{max(6, len(str(total)))}d}"
    pretrained = checkpoint / "pretrained_model"
    pretrained.mkdir(parents=True)
    # A complete single-scalar F32 safetensors file. No policy load or device use.
    header = json.dumps({"weight": {"dtype": "F32", "shape": [1], "data_offsets": [0, 4]}}).encode()
    header += b" " * (-len(header) % 8)
    (pretrained / "model.safetensors").write_bytes(
        struct.pack("<Q", len(header)) + header + struct.pack("<f", 1)
    )
    write(pretrained / "config.json", {"type": "act", "device": "mps"})
    write(
        pretrained / "train_config.json",
        {
            "job_name": "stage-a",
            "output_dir": "private/training/folder",
            "seed": 1000,
            "steps": total,
            "save_freq": freq,
            "save_checkpoint": True,
            "batch_size": 8,
            "resume": False,
            "policy": {"type": "act", "device": "mps"},
            "dataset": {
                "repo_id": "fixture/selected",
                "root": "private/dataset/folder",
                "episodes": [8, 2],
            },
        },
    )
    write(
        checkpoint / "training_state/training_step.json",
        {"step": step, "batch_size": 8, "num_processes": 1},
    )
    (run / "checkpoints/last").symlink_to(checkpoint.name, target_is_directory=True)
    spec = _spec(
        checkpoint_digest=checkpoint_sha256(pretrained),
        checkpoint_rule=spec_rule or "fixed_training_step sha256:" + digest(rule),
    )
    frozen = root / "frozen.json"
    freeze(spec, frozen)
    return rule, run, checkpoint, frozen, spec


def execute(rule, run, frozen, *, rule_digest=None, spec_digest=None, spec):
    from kedalion.bringup.checkpoint_selection import main

    return main(
        [
            "--rule",
            str(rule),
            "--expected-rule-sha256",
            rule_digest or digest(rule),
            "--run-dir",
            str(run),
            "--spec",
            str(frozen),
            "--expected-spec-digest",
            spec_digest or spec.digest(),
        ]
    )


def test_numeric_checkpoint_writer_metadata_and_both_independent_pins(tmp_path, capsys):
    rule, run, ck, frozen, spec = plant(tmp_path)
    # An unrelated last cannot affect the numeric choice.
    (run / "checkpoints/last").unlink()
    (run / "checkpoints/last").symlink_to("999999", target_is_directory=True)
    assert execute(rule, run, frozen, spec=spec) == 0
    r = json.loads(capsys.readouterr().out)
    assert r["selection_evidence"] == "FIXED_STEP_AND_WEIGHTS_LINKED"
    assert r["rule"]["sha256"] == digest(rule)
    assert r["spec"]["canonical_digest"] == spec.digest()
    assert r["spec"]["file_sha256"] == digest(frozen)
    assert r["spec"]["explicit_rule_digest_reference"] is True
    assert r["checkpoint"]["directory"] == ck.name == "000007"
    assert r["checkpoint"]["step"] == 7
    assert r["checkpoint"]["weights_sha256"] == spec.checkpoint_digest
    assert r["checkpoint"]["training_state_sha256"] == digest(
        ck / "training_state/training_step.json"
    )
    assert r["checkpoint"]["train_config_sha256"] == digest(
        ck / "pretrained_model/train_config.json"
    )
    assert r["checkpoint"]["policy_config_sha256"] == digest(ck / "pretrained_model/config.json")
    assert r["training"]["declared_episode_selection"] == [8, 2]
    assert r["training"]["num_processes_recorded"] == 1
    assert r["chronology"] == "UNVERIFIED"
    assert r["rule_pin_independence"] == "UNVERIFIED"
    assert "private/" not in json.dumps(r) and str(tmp_path) not in json.dumps(r)


def test_terminal_step_can_be_off_grid_and_directory_width_depends_on_total(tmp_path, capsys):
    rule, run, ck, frozen, spec = plant(tmp_path, step=1_000_001, total=1_000_001, freq=0)
    assert execute(rule, run, frozen, spec=spec) == 0
    assert json.loads(capsys.readouterr().out)["checkpoint"]["directory"] == ck.name == "1000001"


def test_legacy_prose_can_only_link_actual_weights_not_the_rule(tmp_path, capsys):
    rule, run, _, frozen, spec = plant(tmp_path, spec_rule="last at owner-selected step seven")
    assert execute(rule, run, frozen, spec=spec) == 0
    r = json.loads(capsys.readouterr().out)
    assert r["selection_evidence"] == "WEIGHTS_MATCH_RULE_UNLINKED"
    assert r["spec"]["explicit_rule_digest_reference"] is False
    assert r["checkpoint"]["weights_sha256"] == spec.checkpoint_digest


def test_optional_training_state_fields_can_be_absent(tmp_path, capsys):
    rule, run, ck, frozen, spec = plant(tmp_path)
    write(ck / "training_state/training_step.json", {"step": 7})
    assert execute(rule, run, frozen, spec=spec) == 0
    training = json.loads(capsys.readouterr().out)["training"]
    assert (
        training["num_processes_recorded"] is None and training["state_batch_size_recorded"] is None
    )


@pytest.mark.parametrize(
    "damage,match",
    [
        ("rule_pin", "rule"),
        ("spec_pin", "spec"),
        ("weights", "weights"),
        ("explicit_other_pin", "rule digest"),
        ("step", "step"),
        ("bool_step", "step"),
        ("negative_step", "step"),
        ("seed", "seed"),
        ("job", "job"),
        ("policy", "policy"),
        ("dataset", "dataset"),
        ("batch", "batch_size"),
        ("cadence", "save"),
        ("off", "save"),
        ("wrong_width", "directory"),
        ("duplicate", "ambiguous"),
        ("alias_only", "numeric"),
        ("linked_weights", "redirect"),
        ("linked_step", "redirect"),
        ("copied_status", "step"),
        ("spec_format", "frozen"),
        ("other_experiment", "experiment"),
        ("spec_seed", "seed"),
        ("held_out", "unsupported"),
        ("nonfinite", "nonfinite"),
        ("key_repeat", "duplicate"),
    ],
)
def test_contradictory_or_missing_provenance_refuses(tmp_path, damage, match, capsys):
    rule, run, ck, frozen, spec = plant(tmp_path)
    expect = {}
    train = ck / "pretrained_model/train_config.json"
    state = ck / "training_state/training_step.json"
    if damage == "rule_pin":
        expect["rule_digest"] = "a" * 64
    elif damage == "spec_pin":
        expect["spec_digest"] = "b" * 64
    elif damage == "weights":
        (ck / "pretrained_model/model.safetensors").write_bytes(b"another set of weights")
    elif damage in ("explicit_other_pin", "spec_seed", "other_experiment"):
        extra = {
            "explicit_other_pin": {"checkpoint_rule": "fixed_training_step sha256:" + "c" * 64},
            "spec_seed": {"seeds": {"ic_order_seed": 1, "alias_seed": 2, "training_seeds": [7]}},
            "other_experiment": {"experiment_id": "other"},
        }
        spec = _spec(checkpoint_digest=spec.checkpoint_digest, checkpoint_rule=spec.checkpoint_rule)
        from kedalion.experiments.spec import ExperimentSpec

        spec = ExperimentSpec.model_validate_json(
            json.dumps(spec.model_dump(mode="json") | extra[damage])
        )
        frozen.unlink()
        freeze(spec, frozen)
    elif damage in ("step", "bool_step", "batch", "copied_status"):
        write(
            state,
            {
                "step": True if damage == "bool_step" else 6 if damage == "step" else 7,
                "batch_size": 9 if damage == "batch" else 8,
            }
            if damage != "copied_status"
            else {"iteration": 7},
        )
    elif damage in ("seed", "job", "dataset", "cadence", "off"):
        changes = {
            "seed": {"seed": 7},
            "job": {"job_name": "other"},
            "dataset": {"dataset": {"repo_id": "other"}},
            "cadence": {"save_freq": 6},
            "off": {"save_checkpoint": False},
        }
        write(train, json.loads(train.read_bytes()) | changes[damage])
    elif damage == "policy":
        write(ck / "pretrained_model/config.json", {"type": "other"})
    elif damage == "wrong_width":
        ck.rename(ck.with_name("0000007"))
    elif damage == "duplicate":
        (ck.parent / "0000007").mkdir()
    elif damage == "alias_only":
        ck.rename(ck.with_name("last-preserved"))
        (ck.parent / "last").unlink()
        (ck.parent / "last").symlink_to("last-preserved", target_is_directory=True)
    elif damage == "linked_weights":
        file = ck / "pretrained_model/model.safetensors"
        file.rename(tmp_path / "other-weights")
        file.symlink_to(tmp_path / "other-weights")
    elif damage == "linked_step":
        ck.rename(tmp_path / "other-step")
        ck.symlink_to(tmp_path / "other-step", target_is_directory=True)
    elif damage == "spec_format":
        frozen.write_bytes(frozen.read_bytes() + b"\n")
    elif damage in ("negative_step", "held_out"):
        replacement = {"step": -7} if damage == "negative_step" else {"kind": "held_out_loss"}
        write(rule, json.loads(rule.read_bytes()) | replacement)
    elif damage == "nonfinite":
        train.write_text(train.read_text().replace('"steps":21', '"steps":NaN'))
    elif damage == "key_repeat":
        state.write_text('{"step":6,"step":7}')
    assert execute(rule, run, frozen, spec=spec, **expect) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert match in captured.err


def test_resumed_run_reports_unknown_writer_version_and_lineage(tmp_path, capsys):
    rule, run, ck, frozen, spec = plant(tmp_path)
    train = ck / "pretrained_model/train_config.json"
    write(train, json.loads(train.read_bytes()) | {"resume": True})
    assert execute(rule, run, frozen, spec=spec) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["training"]["resume_configured"] is True
    assert report["training"]["parent_checkpoint_lineage"] == "UNVERIFIED"
    assert report["reference_writer_version"] == "0.6.1"
    assert report["actual_writer_version"] == "UNVERIFIED"


def test_adapter_only_checkpoint_config_cannot_establish_full_model_weights(tmp_path, capsys):
    rule, run, ck, frozen, spec = plant(tmp_path)
    train = ck / "pretrained_model/train_config.json"
    write(train, json.loads(train.read_bytes()) | {"peft": {"method": "lora"}})
    assert execute(rule, run, frozen, spec=spec) == 2
    assert "adapter" in capsys.readouterr().err
