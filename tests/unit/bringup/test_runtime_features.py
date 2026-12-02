"""Prospective ACT column and camera evidence on the real payload/launcher paths."""

# ruff: noqa: F811 -- pytest resolves imported fixtures by their argument names.

import json
import sys
from types import SimpleNamespace

import numpy as np
import pytest

from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from kedalion.evidence.sidecar_bus import MOTOR_NAMES
from tests.unit.bringup.test_eval_bundle import root as evaluation_root  # noqa: F401
from tests.unit.bringup.test_record_driver import driver as driver
from tests.unit.bringup.test_record_empty_dataset import cli as cli
from tests.unit.bringup.test_rollout_driver import driver as rollout_driver  # noqa: F401

NAMES = [f"{arm}_{joint}.pos" for arm in ("left", "right") for joint in MOTOR_NAMES]
WEIGHTS = "a" * 64
CAM = "observation.images.wrist_left"


def features():
    return {
        "action": {"dtype": "float32", "shape": [12], "names": NAMES[:]},
        "observation.state": {"dtype": "float32", "shape": [12], "names": NAMES[:]},
        CAM: {"dtype": "video", "shape": [4, 8, 3], "names": ["height", "width", "channels"]},
    }


def policy(names):
    from kedalion.lerobot_adapters.act_policy import feature_mapper

    config = SimpleNamespace(
        input_features={"observation.state": SimpleNamespace(shape=(12,))},
        image_features={CAM: SimpleNamespace(shape=(3, 4, 8))},
    )
    return {"checkpoint_sha256": WEIGHTS, "runtime_features": feature_mapper(config, names)}


def observed(monkeypatch, *, state=None, camera_shape=(4, 8, 3)):
    from kedalion.lerobot_adapters.policy_payload import feature_payload

    actual = features()
    if state is not None:
        actual["observation.state"]["names"] = state

    def build(ft, obs, *, prefix):
        return {
            "observation.state": np.array([obs[n] for n in ft["observation.state"]["names"]]),
            CAM: obs["wrist_left"],
        }

    monkeypatch.setitem(
        sys.modules,
        "lerobot.utils.constants",
        SimpleNamespace(
            **(
                vars(sys.modules.get("lerobot.utils.constants", SimpleNamespace()))
                | {"OBS_STR": "observation"}
            )
        ),
    )
    monkeypatch.setitem(
        sys.modules,
        "lerobot.utils.feature_utils",
        SimpleNamespace(
            **(
                vars(sys.modules.get("lerobot.utils.feature_utils", SimpleNamespace()))
                | {"build_dataset_frame": build}
            )
        ),
    )
    payload = feature_payload(actual)
    assert payload.first_frame is None
    rgb = np.zeros(camera_shape, dtype="uint8")
    result = payload(dict(zip(NAMES, range(12), strict=True)) | {"wrist_left": rgb})
    assert result[CAM] is rgb
    return payload


def pinned(tmp_path, name, doc):
    p = tmp_path / name
    p.write_bytes(canonical_json_line(doc))
    return p, sha256_hex(p.read_bytes())


def analyse(tmp_path, record, *, sidecar=None):
    from kedalion.bringup.runtime_features import analyze

    ref = pinned(tmp_path, "info.json", {"codebase_version": "v3.0", "features": features()})
    return analyze(*pinned(tmp_path, "report.json", record), *ref, sidecar=sidecar)


def test_shadow_same_shaped_motor_swaps_and_observed_camera_shape(monkeypatch, tmp_path):
    from kedalion.bringup.runtime_features import attach_shadow

    swap = NAMES[:]
    swap[0], swap[1] = swap[1], swap[0]
    payload = observed(monkeypatch, state=swap, camera_shape=(8, 4, 3))
    record = {
        "execution": {"session_id": "s-1"},
        "checkpoint_sha256": WEIGHTS,
        "ticks": [{"tick": 1}],
        "chunks": [],
        "human": [],
    }
    attach_shadow(record, payload, policy(swap))
    comparison = analyse(tmp_path, record)
    assert comparison["binding"] == "SHADOW_RECORD"
    assert comparison["comparison"] == {
        "action": "DIFFERENT",
        "observation.state": "DIFFERENT",
        "payload_cameras": "DIFFERENT",
        "policy_cameras": "SAME",
        "policy_state_shape": "SAME",
    }
    assert comparison["features"]["payload"]["cameras_hwc"] == [{"key": CAM, "shape": [8, 4, 3]}]
    assert comparison["weights_sha256"] == WEIGHTS
    record["ticks"][0]["tick"] = 2
    with pytest.raises(ValueError, match="trace"):
        analyse(tmp_path, record)


def test_rollout_launcher_binds_receipt_to_session_weights_and_actual_sidecar(
    monkeypatch, tmp_path, evaluation_root
):
    from kedalion.bringup.eval_bundle import rollout_record
    from kedalion.bringup.runtime_features import persist_rollout

    session = tmp_path / "s"
    sidecar = session / "sidecar/rollout_000000.jsonl"
    sidecar.parent.mkdir(parents=True)
    sidecar.write_bytes(canonical_json_line({"phase": "rollout", "episode": 0, "tick": 0}))
    payload = observed(monkeypatch)
    persist_rollout(session, 0, "s-1", payload, policy(NAMES))
    slot = {"order": 1, "bundle": "A", "ic_id": "one", "alias": "x"}

    def launcher(sid="s-1", weights=WEIGHTS):
        return rollout_record(evaluation_root, slot, weights, sid, "fixture", 0, sidecar)

    record = launcher()
    report = analyse(tmp_path, record, sidecar=sidecar)
    assert report["binding"] == "ROLLOUT_SIDECAR"
    assert set(report["comparison"].values()) == {"SAME"}
    with pytest.raises(ValueError, match="session"):
        analyse(tmp_path, launcher(sid="s-2"), sidecar=sidecar)
    with pytest.raises(ValueError, match="checkpoint"):
        analyse(tmp_path, launcher(weights="b" * 64), sidecar=sidecar)
    sidecar.write_bytes(b"{}\n")
    with pytest.raises(ValueError, match="sidecar"):
        analyse(tmp_path, record, sidecar=sidecar)


def test_absent_legacy_sources_or_unused_payload_never_compare_as_equal(tmp_path, monkeypatch):
    from kedalion.bringup.runtime_features import attach_shadow

    legacy = {"ticks": [], "chunks": [], "human": [], "checkpoint_sha256": WEIGHTS}
    assert analyse(tmp_path, legacy)["binding"] == "UNVERIFIED"
    assert set(analyse(tmp_path, legacy)["comparison"].values()) == {"UNVERIFIED"}
    sample = observed(monkeypatch)
    from kedalion.lerobot_adapters.policy_payload import feature_payload

    unused = feature_payload(features())
    current = legacy | {"execution": {"session_id": "s-1"}}
    attach_shadow(current, unused, policy(NAMES))
    result = analyse(tmp_path, current)
    assert result["comparison"]["payload_cameras"] == "UNVERIFIED"
    assert result["comparison"]["observation.state"] == "UNVERIFIED"
    assert sample.first_frame != unused.first_frame


def test_offline_cli_refuses_bad_independent_pin(tmp_path, capsys):
    from kedalion.bringup.runtime_features import main

    data, pin = pinned(tmp_path, "record.json", {})
    assert (
        main(
            [
                "--record",
                str(data),
                "--record-sha256",
                "b" * 64,
                "--training-info",
                str(data),
                "--info-sha256",
                pin,
            ]
        )
        == 2
    )
    assert "digest" in capsys.readouterr().err


def test_shadow_predictor_uses_the_actual_training_metadata_builder(monkeypatch, driver):
    record_driver = driver
    var = NAMES[::-1]
    dummy = observed(monkeypatch, state=var)
    f = features()
    f["observation.state"]["names"] = var
    monkeypatch.setitem(
        sys.modules,
        "lerobot.datasets",
        SimpleNamespace(
            LeRobotDatasetMetadata=lambda *a, **kw: SimpleNamespace(
                features=f, robot_type="fixture"
            )
        ),
    )

    class Link:
        def __init__(self, name, kw):
            self.info = policy(kw["action_names"])

        def wait_ready(self):
            return self.info

        def call(self, data):
            assert data["observation.state"].tolist() == list(reversed(range(12)))
            return []

    monkeypatch.setattr(record_driver, "PolicyLink", Link)
    predict, link = record_driver._policy_predictor("local", "training", "fixture", "task")
    assert (
        predict(dict(zip(NAMES, range(12), strict=True)) | {"wrist_left": np.zeros((4, 8, 3))})
        == []
    )
    assert predict.payload.first_frame["state_names"] == dummy.first_frame["state_names"]
    assert link.info["runtime_features"]["action_names"] == NAMES


def test_real_shadow_cli_attaches_its_completed_trace_and_policy_fields(
    cli, driver, monkeypatch, tmp_path
):
    from kedalion.bringup.shadow import shadow_record

    payload = observed(monkeypatch)
    predict = SimpleNamespace(payload=payload)
    monkeypatch.setattr(
        driver,
        "_policy_predictor",
        lambda *a: (predict, SimpleNamespace(info=policy(NAMES), close=lambda: None)),
    )
    # The recorder fixture's shadow tap is a stand-in, but the actual recorder writes and
    # hashes its completed SHADOW record. The predictor/real payload path has separate coverage.
    monkeypatch.setattr(driver, "shadow_record", shadow_record)
    assert cli.run(mode="shadow") == 0
    report = json.loads((cli.session / "shadow.json").read_bytes())
    assert analyse(tmp_path, report)["binding"] == "SHADOW_RECORD"


def test_real_rollout_normal_entry_persists_worker_features_after_shutdown(
    evaluation_root, rollout_driver, monkeypatch, tmp_path
):
    from kedalion.bringup import eval_cli
    from tests.unit.bringup.test_eval_bundle import CKPT
    from tests.unit.bringup.test_slot_clock import archived, patch_driver

    driver = rollout_driver
    evidence, session, args = archived(evaluation_root)
    payload = observed(monkeypatch)
    calls = patch_driver(driver, monkeypatch, evaluation_root, session, True, False)
    robot = driver.KedalionGuarded(None)
    robot.rollout_index = 0
    monkeypatch.setattr(driver, "_dataset", lambda *_: SimpleNamespace(features=features()))
    n = driver.Block1Config.from_yaml(
        evaluation_root / "configs/bringup/block1.yaml"
    ).policy_feed.n_action_steps

    def link(_factory, kwargs):
        return SimpleNamespace(
            wait_ready=lambda: (
                policy(kwargs["action_names"]) | {"checkpoint_sha256": CKPT, "n_action_steps": n}
            )
        )

    monkeypatch.setattr(driver, "PolicyLink", link)
    sys.modules["kedalion.lerobot_adapters.policy_payload"].observation_payload = lambda _: payload
    assert eval_cli.run_slot(args, lambda cmd, log: driver.main(cmd[3:])) == 0
    assert "finished" in calls
    record = json.loads(next((evidence / "rollouts").glob("slot_*.json")).read_bytes())
    assert (
        analyse(tmp_path, record, sidecar=session / "sidecar" / record["sidecar"])["binding"]
        == "ROLLOUT_SIDECAR"
    )


def test_empty_rollout_trace_records_layout_as_unknown_and_discloses_digest_source(
    monkeypatch, tmp_path, evaluation_root
):
    from kedalion.bringup.eval_bundle import rollout_record
    from kedalion.bringup.runtime_features import persist_rollout
    from kedalion.lerobot_adapters.policy_payload import feature_payload

    session = tmp_path / "s"
    side = session / "sidecar/rollout_000002.jsonl"
    side.parent.mkdir(parents=True)
    side.touch()
    observed(monkeypatch)
    payload = feature_payload(features())
    persist_rollout(session, 2, "s-1", payload, policy(NAMES))
    record = rollout_record(
        evaluation_root,
        {"order": 2, "alias": "a", "ic_id": "j", "bundle": "b"},
        WEIGHTS,
        "s-1",
        "fixture",
        3,
        side,
    )
    report = analyse(tmp_path, record, sidecar=side)
    assert report["binding"] == "ROLLOUT_SIDECAR"
    assert report["weights_source"] == "ACT_READY_MODEL_SAFETENSORS_FILE"
    assert report["comparison"]["observation.state"] == "UNVERIFIED"


def test_redirected_worker_receipt_stays_unavailable_for_launcher(
    monkeypatch, tmp_path, evaluation_root
):
    from kedalion.bringup.eval_bundle import rollout_record
    from kedalion.bringup.runtime_features import persist_rollout

    session = tmp_path / "s"
    side = session / "sidecar/rollout_000004.jsonl"
    side.parent.mkdir(parents=True)
    side.write_bytes(b"{}\n")
    persist_rollout(session, 4, "s-1", observed(monkeypatch), policy(NAMES))
    receipt = session / "runtime-features/rollout_000004.json"
    other = receipt.rename(tmp_path / "other.json")
    receipt.symlink_to(other)
    record = rollout_record(
        evaluation_root,
        {"order": 2, "alias": "a", "ic_id": "j", "bundle": "b"},
        WEIGHTS,
        "s-1",
        "fixture",
        0,
        side,
    )
    assert record["runtime_feature_receipt"] == {"error": "UNREADABLE"}
    with pytest.raises(ValueError):
        analyse(tmp_path, record, sidecar=side)


def test_shadow_initialization_closes_child_on_ready_failure(monkeypatch, driver):
    observed(monkeypatch)
    monkeypatch.setitem(
        sys.modules,
        "lerobot.datasets",
        SimpleNamespace(
            LeRobotDatasetMetadata=lambda *_a, **_kw: SimpleNamespace(
                features=features(), robot_type="fixture"
            )
        ),
    )
    calls = []

    def wait_ready():
        raise RuntimeError("child exited before ready")

    def close():
        calls.append("close")
        raise OSError("pipe close failed")

    monkeypatch.setattr(
        driver, "PolicyLink", lambda *_: SimpleNamespace(wait_ready=wait_ready, close=close)
    )
    with pytest.raises(RuntimeError, match="child exited before ready") as exc:
        driver._policy_predictor("local", "training", "fixture", "task")
    assert calls == ["close"] and "pipe close failed" in str(exc.value.__notes__)
