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
        runs_dir=str(root / "runs"),
        evidence_dir=str(root / "archive/t4c-1"),
        run_id="block1-t4c-1",
        seed=1000,
        root=str(root),
    )


def test_two_runs_write_two_records(root, capsys):
    commands = []

    def fake_runner(command, log_path):
        commands.append(command)
        log_path.write_text(LOG)
        return 0

    assert table4c_cli.run(args(root), runner=fake_runner) == 0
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
