"""Read-only comparison of a pinned Stage A attempt and the selected numeric ACT checkpoint."""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path

from kedalion.bringup.checkpoint_selection import audit
from kedalion.bringup.training_view import _open, _path, _read
from kedalion.evidence.canonical import canonical_json_line, sha256_hex, strict_json_loads

INPUTS = {"training-view.json", "cell-plan.json", "session_metadata.json", "coverage.json"}
INTEGER_FLAGS = {
    "seed",
    "steps",
    "batch_size",
    "save_freq",
    "policy.chunk_size",
    "policy.n_action_steps",
}
BOOL_FLAGS = {"wandb.enable", "policy.push_to_hub"}
STRING_FLAGS = {
    "output_dir",
    "dataset.root",
    "dataset.repo_id",
    "job_name",
    "policy.device",
    "policy.type",
}


def _document(path, pin):
    if not isinstance(pin, str) or not re.fullmatch("[0-9a-f]{64}", pin):
        raise ValueError(f"missing or invalid SHA-256 for {path.name}")
    data = _read(path)
    if sha256_hex(data) != pin:
        raise ValueError(f"{path.name} differs from its pinned digest")
    result = strict_json_loads(data)
    if not isinstance(result, dict):
        raise ValueError(f"expected an object in {path.name}")
    return result


def _process(folder, attempt_pin, result_pin, unfinished, log_pin):
    terminal = folder / "result.json"
    if bool(result_pin) == unfinished:
        raise ValueError("supply a result SHA-256 or explicitly identify an unfinished attempt")
    if unfinished:
        if terminal.exists() or terminal.is_symlink():
            raise ValueError("the retained result needs its independent pin")
        outcome, code, exc = "RESULT_UNAVAILABLE", None, None
    else:
        result = _document(terminal, result_pin)
        outcome, code, exc = (
            result.get("outcome"),
            result.get("returncode"),
            result.get("exception_type"),
        )
        if (
            result.get("schema_id") != "kedalion.stage-a-result.v1"
            or result.get("attempt_sha256") != attempt_pin
            or outcome not in ("PROCESS_RETURNED", "LAUNCHER_EXCEPTION")
            or "returncode" not in result
            or (outcome == "PROCESS_RETURNED" and type(code) is not int)
            or (outcome == "LAUNCHER_EXCEPTION" and (code is not None or not isinstance(exc, str)))
        ):
            raise ValueError("result is inconsistent with the pinned attempt")
        if log_pin is not None and result.get("log_sha256") != log_pin:
            raise ValueError("independent log digest differs from result")
        log_pin = result["log_sha256"]
        if outcome == "PROCESS_RETURNED" and log_pin is None:
            raise ValueError("returned process must bind its trainer log")
    log = folder / "trainer.log"
    digest = None
    if log.exists() or log.is_symlink():
        with _open(log) as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != log_pin:
        raise ValueError("missing, changed or unpinned trainer log")
    return {
        "outcome": outcome,
        "returncode": code,
        "exception_type": exc,
        "result_sha256": result_pin,
        "log_sha256": digest,
    }


def _requested(attempt, docs):
    argv = attempt["argv"]
    if (
        not isinstance(argv, list)
        or len(argv) < 8
        or not all(isinstance(v, str) for v in argv)
        or argv[1:5] != ["-m", "kedalion.lerobot_adapters.local_act_train", "train", "--expect"]
        or argv[5] != attempt["backbone"]["sha256"]
        or argv[6] != "--"
    ):
        raise ValueError("unrecognized Stage A invocation or inconsistent backbone pin")
    options = {}
    for opt in argv[7:]:
        key, sep, value = opt.partition("=")
        key = key.removeprefix("--")
        if not sep or not opt.startswith("--") or key in options:
            raise ValueError("malformed or duplicate training argument")
        options[key] = value
    if options.keys() != INTEGER_FLAGS | BOOL_FLAGS | STRING_FLAGS | {
        "dataset.episodes",
        "dataset.eval_split",
    }:
        raise ValueError("unsupported Stage A arguments")
    for key in INTEGER_FLAGS:
        options[key] = int(options[key])
    for key in BOOL_FLAGS | {"dataset.episodes", "dataset.eval_split"}:
        options[key] = strict_json_loads(options[key])
    ids = options["dataset.episodes"]
    view, report, plan, meta = (
        docs[n]
        for n in ("training-view.json", "coverage.json", "cell-plan.json", "session_metadata.json")
    )
    pins = attempt["input_sha256"]
    summarized = report["training_view"]
    if any(
        canonical_json_line(summarized[k]) != canonical_json_line(view[k])
        for k in ("selected_episode_ids", "source_index_sha256", "stats_sha256", "mode")
    ) or any(view[k] != report[k] for k in ("ledger_sha256", "photometric_lock_sha256")):
        raise ValueError("recorded training view conflicts with retained coverage")
    if view["schema_id"] == "kedalion.selected-training-view.v2" and (
        view.get("dense_validation") != "selected-action-state-counts-and-finite-frame-vectors.v1"
        or summarized.get("schema_id") != view["schema_id"]
        or summarized.get("dense_validation") != view.get("dense_validation")
    ):
        raise ValueError("recorded view assurance fields differ")
    if (
        not isinstance(ids, list)
        or not ids
        or any(type(i) is not int or i < 0 for i in ids)
        or ids != sorted(set(ids))
        or ids != view["selected_episode_ids"]
        or ids != report["selected_episode_ids"]
        or report.get("meets_coverage") is not True
        or report.get("training_view", {}).get("receipt_sha256") != pins["training-view.json"]
        or report.get("cell_plan_sha256") != pins["cell-plan.json"]
        or report.get("session_metadata_sha256") != pins["session_metadata.json"]
        or not (
            view["session_id"] == report["session_id"] == plan["session_id"] == meta["session_id"]
        )
        or options["dataset.repo_id"] != meta["dataset_repo_id"]
        or options["seed"] != attempt["seed"]
        or options["steps"] != attempt["steps"]
    ):
        raise ValueError("retained inputs disagree with the Stage A invocation")
    if not all(Path(options[k]).is_absolute() for k in ("dataset.root", "output_dir")):
        raise ValueError("the Stage A invocation must identify absolute historical paths")
    return options | {
        "resume": False,
        "policy.pretrained_path": None,
        "policy.pretrained_backbone_weights": attempt["backbone"]["weights"],
    }


def _compare(settings, requested, *, prefix=""):
    missing = []
    for name, expected in requested.items():
        doc = settings
        for component in name.split("."):
            if not isinstance(doc, dict):
                raise ValueError(f"checkpoint {prefix}{name} has a malformed parent field")
            if component not in doc:
                missing.append(prefix + name)
                break
            doc = doc[component]
        else:
            # LeRobot writes eval_split as a float although the launcher supplies zero.
            if (
                name == "dataset.eval_split"
                and type(doc) in (float, int)
                and type(expected) in (float, int)
            ):
                matches = doc == expected
            else:
                matches = type(doc) is type(expected) and doc == expected
            if not matches:
                raise ValueError(f"checkpoint {prefix}{name} conflicts with attempt")
    return missing


def lineage(
    *,
    attempt_dir,
    attempt_sha256,
    rule,
    expected_rule_sha256,
    run_dir,
    spec,
    expected_spec_digest,
    result_sha256=None,
    unfinished=False,
    log_sha256=None,
):
    folder, run_dir, rule, spec = map(_path, (attempt_dir, run_dir, rule, spec))
    attempt = _document(folder / "attempt.json", attempt_sha256)
    if (
        attempt.get("schema_id") != "kedalion.stage-a-attempt.v1"
        or set(attempt["input_sha256"]) != INPUTS
    ):
        raise ValueError("unknown Stage A attempt or missing input receipts")
    docs = {name: _document(folder / name, attempt["input_sha256"][name]) for name in INPUTS}
    process = _process(folder, attempt_sha256, result_sha256, unfinished, log_sha256)
    requested = _requested(attempt, docs)
    selection = audit(rule, expected_rule_sha256, run_dir, spec, expected_spec_digest)
    checkpoint = selection["checkpoint"]
    model = run_dir / "checkpoints" / checkpoint["directory"] / "pretrained_model"
    train = _document(model / "train_config.json", checkpoint["train_config_sha256"])
    saved = _document(model / "config.json", checkpoint["policy_config_sha256"])
    missing = _compare(train, requested)
    policy_fields = {
        k.removeprefix("policy."): v for k, v in requested.items() if k.startswith("policy.")
    }
    missing += _compare(saved, policy_fields, prefix="saved_policy.")
    view = docs["training-view.json"]
    receipt_schema = view["schema_id"]
    if receipt_schema not in (
        "kedalion.selected-training-view.v1",
        "kedalion.selected-training-view.v2",
    ):
        raise ValueError("unknown retained training view")
    return {
        "schema_id": "kedalion.stage-a-lineage.v1",
        "attempt_sha256": attempt_sha256,
        "process": process,
        "comparison_status": "CHECKPOINT_FIELDS_UNAVAILABLE"
        if missing
        else "RECORDED_FIELDS_MATCH",
        "missing_checkpoint_fields": sorted(missing),
        "paths": {
            "run_archive_matches_invocation_location": str(run_dir) == requested["output_dir"],
            "attempt_archive_matches_invocation_location": str(folder)
            == requested["output_dir"] + ".attempt",
            "checkpoint_output_matches_invocation": None if "output_dir" in missing else True,
            "checkpoint_dataset_root_matches_invocation": None
            if "dataset.root" in missing
            else True,
            "invocation_output_text_sha256": sha256_hex(requested["output_dir"].encode()),
            "invocation_dataset_root_text_sha256": sha256_hex(requested["dataset.root"].encode()),
        },
        "selected_episode_ids": requested["dataset.episodes"],
        "dataset_repo_id": requested["dataset.repo_id"],
        "session_id": view["session_id"],
        "input_sha256": attempt["input_sha256"],
        "receipt_schema": receipt_schema,
        "dense_validation_as_recorded": view.get("dense_validation")
        if receipt_schema.endswith(".v2")
        else None,
        "source_index_sha256": view["source_index_sha256"],
        "selected_stats_sha256": view["stats_sha256"],
        "backbone_at_launch": attempt["backbone"],
        "checkpoint": checkpoint,
        "matched_training_fields": sorted(k for k in requested if k not in missing),
        "requested_settings": {
            k: v
            for k, v in requested.items()
            if k not in {"output_dir", "dataset.root", "dataset.episodes"}
        },
        "selection_evidence": selection["selection_evidence"],
        "rule_sha256": selection["rule"]["sha256"],
        "frozen_spec_digest": selection["spec"]["canonical_digest"],
        "actual_batch_consumption": "UNVERIFIED",
        "checkpoint_produced_by_this_process": "UNVERIFIED",
        "pin_custody_and_chronology": "UNVERIFIED",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("attempt-dir", "rule", "run-dir", "spec"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("attempt-sha256", "expected-rule-sha256", "expected-spec-digest"):
        parser.add_argument("--" + name, required=True)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--result-sha256")
    group.add_argument("--unfinished", action="store_true")
    parser.add_argument("--log-sha256")
    try:
        print(canonical_json_line(lineage(**vars(parser.parse_args(argv)))).decode().rstrip())
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(f"Stage A lineage refused: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
