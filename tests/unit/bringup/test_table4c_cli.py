import argparse
import json
import shutil
from pathlib import Path

import pytest

from kedalion.bringup import table4c_cli

HERE = Path(__file__).resolve()
REPO = HERE.parents[3]
LOG = (HERE.parents[2] / "fixtures/bringup/train_log_sample.txt").read_text()


@pytest.fixture
def root(tmp_path):
    for rel in ("tools/verify_bundle.py", "configs/bringup/table4c.yaml"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, tmp_path / rel)
    ledger = tmp_path / "gate1_ledger.jsonl"
    ledger.write_text(
        "".join(
            json.dumps({"episode_index": k, "verdict": v}) + "\n"
            for k, v in enumerate(["PASS"] * 5 + ["HOLD"] + ["PASS"])
        )
    )
    return tmp_path


def args(root):
    return argparse.Namespace(
        repo_id="local/kd_task1",
        dataset_root="data/kd_task1",
        ledger=str(root / "gate1_ledger.jsonl"),
        view_receipt=str(root / "receipt.json"),
        view_receipt_sha256="a" * 64,
        backbone_sha256="b" * 64,
        runs_dir=str(root / "runs"),
        evidence_dir=str(root / "archive/t4c-1"),
        run_id="block1-t4c-1",
        seed=1000,
        root=str(root),
    )


def test_two_runs_write_two_records(root, capsys, monkeypatch):
    view = {"selected_episode_ids": [0, 1, 2, 3, 4, 6], "receipt_sha256": "a" * 64}
    monkeypatch.setattr(table4c_cli, "verify_view", lambda *args, **kwargs: view)
    commands = []

    def fake_runner(command, log_path):
        commands.append(command)
        log_path.write_text(LOG)
        return 0

    assert table4c_cli.run(args(root), runner=fake_runner) == 0
    assert json.loads((root / "archive/t4c-1/table4c.json").read_bytes())["training_view"] == view
    assert all(
        command[1:7]
        == ["-m", "kedalion.lerobot_adapters.local_act_train", "train", "--expect", "b" * 64, "--"]
        for command in commands
    )
    assert (
        json.loads((root / "archive/t4c-1/table4c.json").read_bytes())["backbone_sha256"]
        == "b" * 64
    )
    assert len(commands) == 2
    assert commands[0][-1] == "--dataset.episodes=[0,1,2,3,4,6]"
    out = capsys.readouterr().out
    assert "RECORDED exit/block1-03-act-step-time.json 0.8420" in out
    assert "RECORDED exit/block1-04-act-step-time-aa.json 0.0000" in out


def test_refuses_with_too_few_admitted_episodes(root, capsys):
    (root / "gate1_ledger.jsonl").write_text(
        json.dumps({"episode_index": 0, "verdict": "PASS"}) + "\n"
    )
    assert table4c_cli.run(args(root), runner=lambda c, p: 0) == 1
    assert "needs 5" in capsys.readouterr().out


def test_missing_stats_receipt_refuses_before_first_training_process(root, capsys):
    options = args(root)
    options.view_receipt = root / "missing.json"
    options.view_receipt_sha256 = "d" * 64
    assert table4c_cli.run(options, runner=lambda *_: pytest.fail("unverified training")) == 2
    assert "training view" in capsys.readouterr().out
    assert not (root / "runs").exists()


def test_changed_view_between_paired_runs_never_launches_b_or_seals(root, monkeypatch, capsys):
    options = args(root)
    options.view_receipt = root / "receipt.json"
    options.view_receipt_sha256 = "a" * 64
    calls = []

    def verify(dataset, ledger, receipt, pin, *, require_dense):
        assert require_dense
        assert (dataset, ledger, receipt, pin) == (
            Path(options.dataset_root),
            Path(options.ledger),
            options.view_receipt,
            options.view_receipt_sha256,
        )
        if calls:
            raise ValueError("dataset bytes changed")
        return {"selected_episode_ids": [0, 1, 2, 3, 4, 6], "receipt_sha256": pin}

    def runner(command, path):
        calls.append(command)
        path.write_text(LOG)
        return 0

    monkeypatch.setattr(table4c_cli, "verify_view", verify, raising=False)
    assert table4c_cli.run(options, runner=runner) == 2
    assert len(calls) == 1 and "--job_name=t4c-a" in calls[0]
    assert "dataset bytes changed" in capsys.readouterr().out
    assert not Path(options.evidence_dir).exists()


def test_handoff_requires_verified_stats_for_both_training_paths():
    notes = (REPO / "docs/plans/IMPLEMENTATION_NOTES.md").read_text()
    step = notes.split("38. **Table 4c", 1)[1].split("39. **", 1)[0]
    commands = [line.strip() for line in step.splitlines()]
    assert any("kedalion.bringup.training_view prepare " in line for line in commands)
    paired = next(line for line in commands if "kedalion.bringup.table4c_cli " in line)
    assert '--view-receipt-sha256 "$VIEW_SHA"' in paired and '"$VIEW_ROOT"' in paired
    stage = next(line for line in commands if "kedalion.bringup.stage_a_train " in line)
    for flag in (
        '--dataset-root "$VIEW_ROOT"',
        '--receipt-sha256 "$VIEW_SHA"',
        '--cell-plan-sha256 "$CELL_PLAN_SHA"',
        '--metadata-sha256 "$CELL_METADATA_SHA"',
        '--backbone-sha256 "$BACKBONE_SHA"',
        '--steps "$TRAIN_STEPS"',
        '--seed "$TRAIN_SEED"',
    ):
        assert flag in stage
    assert '--backbone-sha256 "$BACKBONE_SHA"' in paired
    assert all("EPISODES=$(" not in line for line in commands)
    collecting = notes.split("34. **Task 1 admitted dataset", 1)[1].split("35. **", 1)[0]
    assert collecting.index("CELL_PLAN_SHA") < collecting.index("record_driver record")
    assert collecting.index("CELL_METADATA_SHA") > collecting.index("record_driver record")


def test_mismatched_verified_selection_keeps_both_processes_closed(root, monkeypatch, capsys):
    monkeypatch.setattr(
        table4c_cli,
        "verify_view",
        lambda *args, **kwargs: {"selected_episode_ids": [0, 1, 2, 3, 4, 5]},
    )
    assert table4c_cli.run(args(root), runner=lambda *_: pytest.fail("wrong episodes")) == 2
    assert "membership differs" in capsys.readouterr().out
    assert not Path(args(root).runs_dir).exists()


def test_no_table4c_process_can_start_from_a_historical_view(root, monkeypatch, capsys):
    opts = args(root)

    def historical(*args, require_dense=False):
        if require_dense:
            raise ValueError("historical receipt; re-prepare")
        return {"selected_episode_ids": [0, 1, 2, 3, 4, 6]}

    monkeypatch.setattr(table4c_cli, "verify_view", historical)
    commands = []
    assert table4c_cli.run(opts, runner=lambda *a: commands.append(a) or 1) == 2
    assert not commands and "re-prepare" in capsys.readouterr().out
