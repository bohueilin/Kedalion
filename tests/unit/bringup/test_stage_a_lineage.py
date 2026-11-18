"""Join genuine locally written attempt receipts to the pinned numeric checkpoint layout."""

import json
from pathlib import Path

import pytest

from tests.unit.bringup.test_checkpoint_selection import digest, plant, write
from tests.unit.bringup.test_stage_a_coverage import archive as archive
from tests.unit.bringup.test_stage_a_coverage import changed_metadata
from tests.unit.bringup.test_stage_a_train import job as job
from tests.unit.bringup.test_stage_a_train import launch
from tests.unit.bringup.test_training_view import inputs as inputs


@pytest.fixture
def sources(job, tmp_path):
    job["seed"] = 1000
    changed_metadata(job, lambda m: m.update(dataset_repo_id="fixture/selected"))

    def train(command, log, env):
        log.write(b"partial or complete synthetic captured stdout\n")
        return 0

    assert launch(job, train) == 0
    attempt = job["output_dir"].with_name("stage-a.attempt")
    rule, run, ck, frozen, spec = plant(tmp_path / "archived", step=5000, total=20000, freq=5000)
    tp = ck / "pretrained_model/train_config.json"
    data = json.loads(tp.read_bytes())
    data["dataset"].update(
        root=str(job["dataset_root"]), episodes=list(range(1, 101)), eval_split=0.0
    )
    data["policy"].update(
        chunk_size=50,
        n_action_steps=25,
        push_to_hub=False,
        pretrained_backbone_weights="ResNet18_Weights.IMAGENET1K_V1",
        pretrained_path=None,
    )
    data.update(output_dir=str(job["output_dir"]), wandb={"enable": False})
    write(tp, data)
    write(ck / "pretrained_model/config.json", data["policy"])
    kwargs = {
        "attempt_dir": attempt,
        "attempt_sha256": digest(attempt / "attempt.json"),
        "result_sha256": digest(attempt / "result.json"),
        "rule": rule,
        "expected_rule_sha256": digest(rule),
        "run_dir": run,
        "spec": frozen,
        "expected_spec_digest": spec.digest(),
    }
    return kwargs, tp


def run(a):
    from kedalion.bringup.stage_a_lineage import lineage

    return lineage(**a)


def test_observed_process_pinned_checkpoint_and_complete_historical_request(sources):
    a, tp = sources
    result = run(a)
    assert result["comparison_status"] == "RECORDED_FIELDS_MATCH"
    assert not result["missing_checkpoint_fields"]
    assert (
        result["checkpoint"]["step"] == 5000
        and result["selection_evidence"] == "FIXED_STEP_AND_WEIGHTS_LINKED"
    )
    assert (
        result["process"]["outcome"] == "PROCESS_RETURNED" and result["process"]["returncode"] == 0
    )
    assert result["selected_episode_ids"] == list(range(1, 101))
    assert result["paths"]["run_archive_matches_invocation_location"] is False
    assert result["paths"]["checkpoint_output_matches_invocation"] is True
    assert result["paths"]["checkpoint_dataset_root_matches_invocation"] is True
    assert result["actual_batch_consumption"] == "UNVERIFIED"
    assert (
        result["receipt_schema"] == "kedalion.selected-training-view.v1"
        or result["receipt_schema"] == "kedalion.selected-training-view.v2"
    )
    assert str(a["run_dir"].parent.parent) not in json.dumps(result)


@pytest.mark.parametrize(
    "key,value",
    [
        ("dataset.episodes", list(reversed(range(1, 101)))),
        ("dataset.root", "/other/training"),
        ("output_dir", "/other/checkpoints"),
        ("policy.n_action_steps", 10),
        ("policy.chunk_size", 24),
        ("policy.device", "cpu"),
        ("policy.pretrained_backbone_weights", None),
        ("policy.pretrained_path", "other"),
        ("seed", 3),
        ("steps", 40000),
        ("job_name", "different"),
        ("dataset.eval_split", False),
        ("resume", True),
        ("wandb.enable", True),
        ("policy.push_to_hub", True),
    ],
)
def test_identical_selected_weights_with_different_saved_training_settings_refuse(
    sources, key, value
):
    a, tp = sources
    data = json.loads(tp.read_bytes())
    words = key.split(".")
    (data if len(words) == 1 else data[words[0]])[words[-1]] = value
    write(tp, data)
    with pytest.raises(ValueError):
        run(a)


def test_missing_legacy_optional_fields_are_unverified_and_a_matching_archive_can_be_located(
    sources,
):
    a, tp = sources
    info = json.loads(tp.read_bytes())
    for name in ("eval_split", "root"):
        info["dataset"].pop(name)
    info.pop("wandb")
    write(tp, info)
    target = Path(info["output_dir"])
    a["run_dir"].rename(target)
    a["run_dir"] = target
    r = run(a)
    assert r["comparison_status"] == "CHECKPOINT_FIELDS_UNAVAILABLE"
    assert set(r["missing_checkpoint_fields"]) == {
        "dataset.eval_split",
        "dataset.root",
        "wandb.enable",
    }
    assert r["paths"]["checkpoint_dataset_root_matches_invocation"] is None
    assert r["paths"]["run_archive_matches_invocation_location"] is True


def test_saved_checkpoint_can_be_examined_after_interruption_without_a_result(sources):
    a, _ = sources
    terminal = a["attempt_dir"] / "result.json"
    terminal.unlink()
    del a["result_sha256"]
    with pytest.raises(ValueError):
        run(a)
    a["unfinished"] = True
    with pytest.raises(ValueError, match="log"):
        run(a)
    a["log_sha256"] = digest(a["attempt_dir"] / "trainer.log")
    result = run(a)
    assert (
        result["process"]["outcome"] == "RESULT_UNAVAILABLE"
        and result["process"]["returncode"] is None
    )
    assert (
        result["checkpoint"]["step"] == 5000 and result["process"]["log_sha256"] == a["log_sha256"]
    )


@pytest.mark.parametrize(
    "target",
    [
        "rule",
        "spec",
        "attempt.json",
        "result.json",
        "training-view.json",
        "cell-plan.json",
        "session_metadata.json",
        "coverage.json",
        "trainer.log",
    ],
)
def test_all_independent_pins_and_bound_inputs_are_checked(sources, target):
    a, _ = sources
    path = a[target] if target in ("rule", "spec") else a["attempt_dir"] / target
    path.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(ValueError):
        run(a)


def test_existing_result_cannot_be_omitted_as_unfinished(sources):
    a, _ = sources
    del a["result_sha256"]
    a.update(unfinished=True, log_sha256=digest(a["attempt_dir"] / "trainer.log"))
    with pytest.raises(ValueError):
        run(a)


def test_preserves_a_nonzero_process_exit_independently_of_valid_saved_weights(sources):
    a, _ = sources
    path = a["attempt_dir"] / "result.json"
    data = json.loads(path.read_bytes())
    write(path, data | {"returncode": 7})
    a["result_sha256"] = digest(path)
    assert run(a)["process"]["returncode"] == 7


def test_separately_saved_policy_must_also_match_the_runtime_request(sources):
    a, tp = sources
    path = tp.with_name("config.json")
    saved = json.loads(path.read_bytes())
    write(path, saved | {"chunk_size": 32})
    with pytest.raises(ValueError, match="chunk_size"):
        run(a)


def test_reports_matched_actual_parameter_values_and_stable_digests(sources):
    a, _ = sources
    r = run(a)
    assert (
        r["requested_settings"]["steps"] == 20000 and r["requested_settings"]["save_freq"] == 5000
    )
    assert r["requested_settings"]["policy.chunk_size"] == 50
    assert r["requested_settings"]["policy.n_action_steps"] == 25
    assert r["requested_settings"]["seed"] == 1000 and r["requested_settings"]["batch_size"] == 8


def test_process_return_requires_the_digest_of_an_actual_log(sources):
    a, _ = sources
    folder = a["attempt_dir"]
    path = folder / "result.json"
    write(path, json.loads(path.read_bytes()) | {"log_sha256": None})
    a["result_sha256"] = digest(path)
    (folder / "trainer.log").unlink()
    with pytest.raises(ValueError, match="log"):
        run(a)


def test_malformed_nested_checkpoint_configuration_is_conflicting_not_missing(sources):
    a, tp = sources
    write(tp, json.loads(tp.read_bytes()) | {"wandb": False})
    with pytest.raises(ValueError, match="wandb"):
        run(a)


def test_retained_coverage_and_view_must_agree_even_if_the_receipt_pins_are_retained(sources):
    a, _ = sources
    f = a["attempt_dir"]
    cov = json.loads((f / "coverage.json").read_bytes())
    cov["training_view"]["stats_sha256"] = "a" * 64
    write(f / "coverage.json", cov)
    att = json.loads((f / "attempt.json").read_bytes())
    att["input_sha256"]["coverage.json"] = digest(f / "coverage.json")
    write(f / "attempt.json", att)
    a["attempt_sha256"] = digest(f / "attempt.json")
    res = json.loads((f / "result.json").read_bytes())
    write(f / "result.json", res | {"attempt_sha256": a["attempt_sha256"]})
    a["result_sha256"] = digest(f / "result.json")
    with pytest.raises(ValueError, match="view"):
        run(a)


def test_older_attempt_cannot_acquire_the_newer_dense_validation_claim(sources):
    # Rebuild this synthetic retained bundle in the original v1 wire format.
    a, _ = sources
    f = a["attempt_dir"]
    view = json.loads((f / "training-view.json").read_bytes())
    view.update(schema_id="kedalion.selected-training-view.v1")
    view.pop("dense_validation", None)
    write(f / "training-view.json", view)
    c = json.loads((f / "coverage.json").read_bytes())
    c["training_view"].pop("dense_validation", None)
    c["training_view"].pop("schema_id", None)
    c["training_view"]["receipt_sha256"] = digest(f / "training-view.json")
    write(f / "coverage.json", c)
    attempt = json.loads((f / "attempt.json").read_bytes())
    for name in ["coverage.json", "training-view.json"]:
        attempt["input_sha256"][name] = digest(f / name)
    write(f / "attempt.json", attempt)
    a["attempt_sha256"] = digest(f / "attempt.json")
    res = json.loads((f / "result.json").read_bytes())
    write(
        f / "result.json",
        res
        | {
            "attempt_sha256": a["attempt_sha256"],
            "outcome": "LAUNCHER_EXCEPTION",
            "exception_type": "KeyboardInterrupt",
            "returncode": None,
        },
    )
    a["result_sha256"] = digest(f / "result.json")
    report = run(a)
    assert report["receipt_schema"] == "kedalion.selected-training-view.v1"
    assert report["dense_validation_as_recorded"] is None
    assert report["process"]["returncode"] is None
    assert report["process"]["exception_type"] == "KeyboardInterrupt"


def test_unsupported_checkpoint_scope_is_visible_if_result_and_log_both_absent(sources):
    a, _ = sources
    (a["attempt_dir"] / "result.json").unlink()
    (a["attempt_dir"] / "trainer.log").unlink()
    del a["result_sha256"]
    a["unfinished"] = True
    r = run(a)
    assert r["process"]["outcome"] == "RESULT_UNAVAILABLE" and r["process"]["log_sha256"] is None
    assert r["checkpoint_produced_by_this_process"] == "UNVERIFIED"


def test_v2_receipt_without_its_declared_dense_rule_cannot_claim_agreement(sources):
    a, _ = sources
    folder = a["attempt_dir"]
    view = json.loads((folder / "training-view.json").read_bytes())
    view.update(schema_id="kedalion.selected-training-view.v2")
    view.pop("dense_validation", None)
    write(folder / "training-view.json", view)
    coverage = json.loads((folder / "coverage.json").read_bytes())
    coverage["training_view"].pop("dense_validation", None)
    coverage["training_view"].update(
        schema_id=view["schema_id"], receipt_sha256=digest(folder / "training-view.json")
    )
    write(folder / "coverage.json", coverage)
    attempt = json.loads((folder / "attempt.json").read_bytes())
    for name in ("coverage.json", "training-view.json"):
        attempt["input_sha256"][name] = digest(folder / name)
    write(folder / "attempt.json", attempt)
    a["attempt_sha256"] = digest(folder / "attempt.json")
    terminal = json.loads((folder / "result.json").read_bytes())
    write(folder / "result.json", terminal | {"attempt_sha256": a["attempt_sha256"]})
    a["result_sha256"] = digest(folder / "result.json")
    with pytest.raises(ValueError, match="assurance"):
        run(a)
