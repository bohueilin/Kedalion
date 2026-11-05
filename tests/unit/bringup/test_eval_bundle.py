import hashlib
import json
import shutil
from pathlib import Path

import pytest

from kedalion.bringup import eval_cli
from kedalion.bringup.eval_bundle import (
    rig_calibration_hash,
)
from kedalion.evidence.canonical import canonical_json_bytes
from kedalion.gates.gate2_thresholds import DEFAULT_THRESHOLDS_PATH, Gate2Thresholds

REPO = Path(__file__).resolve().parents[3]
THRESHOLDS = Gate2Thresholds.from_yaml(REPO / DEFAULT_THRESHOLDS_PATH)
WEIGHTS = b"fixture checkpoint weights"  # stands in for a checkpoint's model.safetensors
CKPT = hashlib.sha256(WEIGHTS).hexdigest()
CKPT_PATH = "runs/a/checkpoints/last/pretrained_model"
ICS = [f"ic-{k:02d}" for k in range(20)]
TIMEOUT_S = 90.0  # fixture spec: median demo 30 s x timeout factor 3


@pytest.fixture
def root(tmp_path, monkeypatch):
    for rel in (
        "tools/verify_bundle.py",
        "configs/bringup/block1.yaml",
        str(DEFAULT_THRESHOLDS_PATH),
    ):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, tmp_path / rel)
    (tmp_path / "calibration").mkdir()
    snapshot = {"kd_follower_left": "1" * 64, "kd_follower_right": "2" * 64}
    (tmp_path / "calibration/manifest.json").write_bytes(canonical_json_bytes(snapshot) + b"\n")
    (tmp_path / "hw_session.json").write_text("{}")
    (tmp_path / CKPT_PATH).mkdir(parents=True)
    (tmp_path / CKPT_PATH / "model.safetensors").write_bytes(WEIGHTS)
    monkeypatch.chdir(tmp_path)  # the launch plan's checkpoint paths are relative to the cwd
    monkeypatch.setattr(eval_cli, "arming_failures", lambda **guards: [])  # guards: Task 7.30
    return tmp_path


def schedule(root, name, checkpoints, n):
    # Arming is stubbed; supply the selected task/digest scope consumed by the launcher.
    scope = root / "experiments/launch-spec-fixture.json"
    scope.parent.mkdir(exist_ok=True)
    scope.write_text(
        json.dumps(
            {"task": "task1-portafilter-replica", "checkpoint_digest": checkpoints[0]["sha256"]}
        )
    )
    plan = {
        "experiment_spec": "experiments/launch-spec-fixture.json",
        "experiment_spec_sha256": "0" * 64,
        "condition": "ID",
        "task": "hand over the replica",
        "ic_ids": ICS,
        "n_per_alias": n,
        "schedule_seed": 11,
        "alias_seed": 12,
        "checkpoints": checkpoints,
        "repo_id": "local/rollout_stage_a",
        "dataset_root": "data/rollout_stage_a",
        "fps": 30,
        "episode_time_s": TIMEOUT_S,
        "criterion": "block1-08-stage-a-id" if len(checkpoints) == 1 else "block1-07-aa-floor",
    }
    (root / f"{name}.json").write_text(json.dumps(plan))
    evidence = root / "archive" / name
    eval_cli.main(
        ["schedule", "--plan", str(root / f"{name}.json"), "--evidence-dir", str(evidence)]
    )
    return evidence, json.loads((evidence / "schedule.json").read_bytes())


def fake_rollout(session, temp_c=45, flags=()):
    """Stands in for the rollout driver: KedalionGuarded writes the slot's sidecar, exit 0."""

    def launch(command, log):
        path = eval_cli.next_rollout_sidecar(session)
        path.parent.mkdir(parents=True, exist_ok=True)
        ticks = [
            {"tick": 0, "telemetry": {"Present_Temperature": {"left/elbow_flex": temp_c}}},
            {"tick": 1, "telemetry": None, "flags": list(flags)},
        ]
        path.write_text("".join(json.dumps(t) + "\n" for t in ticks))
        return 0

    return launch


def slot_args(root, evidence, k, session):
    return eval_cli.argparse.Namespace(
        root=str(root),
        evidence_dir=str(evidence),
        slot=k,
        session_dir=str(session),
        session_id="sess-1",
        supervising_human="R. Roe",
        promotion_verdict_file=str(root / "promotion/verdict.json"),
        hw_session=str(root / "hw_session.json"),
    )


def run_all(root, evidence, slots, session, launch=None):
    for k in range(len(slots)):
        args = slot_args(root, evidence, k, session)
        assert eval_cli.run_slot(args, launch=launch or fake_rollout(session)) == 0


def test_run_slot_writes_the_per_rollout_record(root):
    evidence, slots = schedule(root, "stage-a-1", [{"path": CKPT_PATH, "sha256": CKPT}], 30)
    session = root / "sessions" / "sess-1"
    run_all(root, evidence, slots[:1], session, fake_rollout(session, 52, ["HOLD_READ_FAIL"]))
    record = json.loads((evidence / "rollouts/slot_000.json").read_bytes())
    assert (record["ic_id"], record["alias"], record["checkpoint_sha256"]) == (
        slots[0]["ic_id"],
        "alias-a",
        CKPT,
    )
    assert (record["sidecar"], record["max_motor_temp_c"]) == ("rollout_000000.jsonl", 52.0)
    assert record["hold_flags"] == ["HOLD_READ_FAIL"] and record["exit_code"] == 0
    assert record["calibration_hash"] == rig_calibration_hash(root)
    armed = json.loads((evidence / "logs/slot_000.armed.json").read_bytes())
    assert armed["session_id"] == "sess-1" and set(armed["guards"]) == eval_cli.LAUNCHER_GUARDS
    parked = fake_rollout(session, 45, ["PARK", "READ_FAIL", "NO_ACTION"])
    assert eval_cli.run_slot(slot_args(root, evidence, 1, session), launch=parked) == 0
    record = json.loads((evidence / "rollouts/slot_001.json").read_bytes())
    assert record["hold_flags"] == ["PARK", "READ_FAIL"]  # a parked slot is fault-terminated


def test_run_slot_refuses_weights_that_differ_from_the_sealed_digest(root, capsys):
    evidence, _ = schedule(root, "stage-a-1", [{"path": CKPT_PATH, "sha256": "d" * 64}], 30)
    launched = []
    args = slot_args(root, evidence, 0, root / "sessions" / "sess-1")
    assert eval_cli.run_slot(args, launch=lambda c, log: launched.append(c) or 0) == 2
    assert "NOT ARMED the sealed checkpoint" in capsys.readouterr().out  # path not printed
    assert launched == [] and not (evidence / "logs").exists()
