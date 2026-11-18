"""Trace a Table 7c fixed-step rule to a LeRobot 0.6.1 checkpoint and a frozen spec."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from kedalion.bringup.shadow import checkpoint_sha256
from kedalion.evidence.canonical import canonical_json_bytes, sha256_hex, strict_json_loads
from kedalion.experiments.spec import ExperimentSpec, Identifier, spec_file_bytes

_RULE_PREFIX = "fixed_training_step sha256:"
Name = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")]


class FixedStepRule(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    schema_id: Literal["kedalion.checkpoint-selection.v1"]
    kind: Literal["fixed_training_step"]
    experiment_id: Identifier
    job_name: Name
    policy_type: Name
    dataset_repo_id: Annotated[str, Field(pattern=r"^[A-Za-z0-9_.-]+(/[A-Za-z0-9_.-]+)?$")]
    training_seed: int
    step: Annotated[int, Field(gt=0)]


def _normal(path, *, directory=False):
    if path.is_symlink():
        raise ValueError(f"redirected checkpoint or input: {path.name}")
    if not (path.is_dir() if directory else path.is_file()):
        raise ValueError(f"missing checkpoint or input: {path.name}")
    return path


def _document(path):
    raw = _normal(path).read_bytes()
    parsed = strict_json_loads(raw)
    if not isinstance(parsed, dict):
        raise ValueError(f"expected an object in {path.name}")
    return parsed, sha256_hex(raw)


def _integer(data, key, *, positive=False):
    value = data.get(key)
    if type(value) is not int or (positive and value <= 0):
        raise ValueError(f"invalid or missing {key} in checkpoint metadata")
    return value


def _numeric_checkpoint(run, step):
    folder = _normal(_normal(run, directory=True) / "checkpoints", directory=True)
    # Width depends on total_steps, which lives in the chosen checkpoint. Require
    # an unambiguous match first, then check the writer's exact padded name.
    matching = [
        p for p in folder.iterdir() if re.fullmatch("[0-9]+", p.name) and int(p.name) == step
    ]
    if len(matching) != 1:
        raise ValueError(f"missing or ambiguous numeric checkpoint for step {step}")
    return _normal(matching[0], directory=True)


def audit(rule_path, expected_rule_sha256, run, spec_path, expected_spec_digest):
    rule_json, rule_sha = _document(rule_path)
    if rule_sha != expected_rule_sha256:
        raise ValueError("rule file differs from supplied rule digest")
    if rule_json.get("kind") != "fixed_training_step":
        raise ValueError(
            "unsupported checkpoint rule; this report accepts only fixed_training_step"
        )
    rule = FixedStepRule.model_validate(rule_json)

    spec_raw = _normal(spec_path).read_bytes()
    spec = ExperimentSpec.model_validate_json(spec_raw)
    if spec_file_bytes(spec) != spec_raw or spec.digest() != expected_spec_digest:
        raise ValueError("spec differs from its frozen bytes or supplied canonical spec digest")
    if rule.experiment_id != spec.experiment_id:
        raise ValueError("rule and spec experiment identities differ")
    if rule.training_seed not in spec.seeds.training_seeds:
        raise ValueError("rule training seed is absent from the frozen spec")
    linked = spec.checkpoint_rule == _RULE_PREFIX + rule_sha
    if spec.checkpoint_rule.startswith(_RULE_PREFIX) and not linked:
        raise ValueError("frozen spec references a different or malformed rule digest")

    ck = _numeric_checkpoint(run, rule.step)
    model = _normal(ck / "pretrained_model", directory=True)
    state_dir = _normal(ck / "training_state", directory=True)
    state, state_sha = _document(state_dir / "training_step.json")
    train, train_sha = _document(model / "train_config.json")
    policy, policy_sha = _document(model / "config.json")
    if _integer(state, "step", positive=True) != rule.step:
        raise ValueError("recorded training step differs from fixed step")
    total = _integer(train, "steps", positive=True)
    freq = _integer(train, "save_freq")
    if ck.name != f"{rule.step:0{max(6, len(str(total)))}d}":
        raise ValueError("numeric directory name differs from LeRobot 0.6.1 step identifier")
    if (
        train.get("save_checkpoint") is not True
        or rule.step > total
        or not (rule.step == total or freq > 0 and rule.step % freq == 0)
    ):
        raise ValueError("fixed step inconsistent with recorded save cadence")
    if train.get("peft") is not None:
        raise ValueError("adapter checkpoint selection is unsupported for a full weights digest")
    resume = train.get("resume")
    if resume is not None and type(resume) is not bool:
        raise ValueError("invalid resume flag in training config")
    if train.get("job_name") != rule.job_name:
        raise ValueError("training job differs from fixed rule")
    if _integer(train, "seed") != rule.training_seed:
        raise ValueError("training seed differs from fixed rule")
    train_policy, dataset = train.get("policy"), train.get("dataset")
    if not isinstance(train_policy, dict) or not (
        train_policy.get("type") == policy.get("type") == rule.policy_type
    ):
        raise ValueError("training or saved policy type differs from fixed rule")
    if not isinstance(dataset, dict) or dataset.get("repo_id") != rule.dataset_repo_id:
        raise ValueError("training dataset differs from fixed rule")
    episodes = dataset.get("episodes")
    if episodes is not None and not (
        isinstance(episodes, list)
        and all(type(i) is int and i >= 0 for i in episodes)
        and len(set(episodes)) == len(episodes)
    ):
        raise ValueError("invalid episode selection in saved training dataset config")
    batch = _integer(train, "batch_size", positive=True)
    state_batch = _integer(state, "batch_size", positive=True) if "batch_size" in state else None
    if state_batch is not None and batch != state_batch:
        raise ValueError("training config and state batch_size disagree")
    world = _integer(state, "num_processes", positive=True) if "num_processes" in state else None
    weights = _normal(model / "model.safetensors")
    if (
        weights.stat().st_size == 0
        or (weights_sha := checkpoint_sha256(model)) != spec.checkpoint_digest
    ):
        raise ValueError("checkpoint weights empty or differ from selected spec digest")
    return {
        "schema_id": "kedalion.checkpoint-selection-report.v1",
        "selection_evidence": "FIXED_STEP_AND_WEIGHTS_LINKED"
        if linked
        else "WEIGHTS_MATCH_RULE_UNLINKED",
        "reference_writer_version": "0.6.1",
        "actual_writer_version": "UNVERIFIED",
        "rule": rule.model_dump() | {"sha256": rule_sha},
        "spec": {
            "canonical_digest": spec.digest(),
            "file_sha256": sha256_hex(spec_raw),
            "explicit_rule_digest_reference": linked,
            "checkpoint_digest": spec.checkpoint_digest,
        },
        "checkpoint": {
            "directory": ck.name,
            "step": rule.step,
            "weights_sha256": weights_sha,
            "training_state_sha256": state_sha,
            "train_config_sha256": train_sha,
            "policy_config_sha256": policy_sha,
        },
        "training": {
            "total_steps_configured": total,
            "save_freq_configured": freq,
            "batch_size_configured": batch,
            "state_batch_size_recorded": state_batch,
            "num_processes_recorded": world,
            "declared_episode_selection": episodes,
            "resume_configured": resume,
            "parent_checkpoint_lineage": "UNVERIFIED",
        },
        "chronology": "UNVERIFIED",
        "rule_pin_independence": "UNVERIFIED",
        "training_execution_and_original_dataset_bytes": "UNVERIFIED",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rule", type=Path, required=True)
    parser.add_argument("--expected-rule-sha256", required=True)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--spec", type=Path, required=True)
    parser.add_argument("--expected-spec-digest", required=True)
    args = parser.parse_args(argv)
    try:
        result = audit(
            args.rule, args.expected_rule_sha256, args.run_dir, args.spec, args.expected_spec_digest
        )
        print(canonical_json_bytes(result).decode("utf-8"))
    except (ValueError, OSError) as error:
        print(f"checkpoint selection refused: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
