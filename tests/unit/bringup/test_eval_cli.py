import json
import shutil
from pathlib import Path

import pytest

from kedalion.bringup import eval_cli

REPO = Path(__file__).resolve().parents[3]


@pytest.fixture
def root(tmp_path):
    for rel in ("tools/verify_bundle.py", "configs/bringup/block1.yaml"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, tmp_path / rel)
    return tmp_path


def plan(root, criterion, checkpoints, n):
    path = root / "launch_plan.json"
    path.write_text(
        json.dumps(
            {
                "experiment_spec": "experiments/stage-a-task1.json",
                "experiment_spec_sha256": "0" * 64,
                "condition": "ID",
                "task": "hand over the replica",
                "ic_ids": [f"ic-{k:02d}" for k in range(20)],
                "n_per_alias": n,
                "schedule_seed": 11,
                "alias_seed": 12,
                "checkpoints": checkpoints,
                "repo_id": "local/rollout_stage_a",
                "dataset_root": "data/rollout_stage_a",
                "fps": 30,
                "episode_time_s": 90.0,
                "criterion": criterion,
            }
        )
    )
    return path


def grades(root, schedule, wins):
    path = root / "grades.jsonl"
    path.write_text(
        "".join(
            json.dumps(
                {
                    "order": s["order"],
                    "alias": s["alias"],
                    "success": s["order"] in wins,
                    "intervened": False,
                    "fault": False,
                    "timed_out": False,
                    "grader": "g1",
                }
            )
            + "\n"
            for s in schedule
        )
    )
    return path


def test_stage_a_schedule_and_summary(root, capsys):
    ckpt = [{"path": "runs/a/checkpoints/last/pretrained_model", "sha256": "e" * 64}]
    evidence = root / "archive/stage-a-1"
    assert (
        eval_cli.main(
            [
                "schedule",
                "--plan",
                str(plan(root, "block1-08-stage-a-id", ckpt, 30)),
                "--evidence-dir",
                str(evidence),
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "runs/a" not in out and out.count("alias-a") == 30
    schedule = json.loads((evidence / "schedule.json").read_bytes())
    g = grades(root, schedule, wins=set(range(27)))
    assert (
        eval_cli.main(
            [
                "summarize",
                "--evidence-dir",
                str(evidence),
                "--grades",
                str(g),
                "--run-id",
                "block1-stage-a-1",
                "--root",
                str(root),
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "alias-a: 27/30 (Wilson 95 % 0.744-0.965), ID" in out
    assert out.strip().endswith("PASS exit/block1-08-stage-a-id.json")


def test_aa_floor_is_recorded_not_judged(root, capsys):
    same = {"path": "runs/a/checkpoints/last/pretrained_model", "sha256": "e" * 64}
    evidence = root / "archive/aa-1"
    eval_cli.main(
        [
            "schedule",
            "--plan",
            str(plan(root, "block1-07-aa-floor", [same, same], 20)),
            "--evidence-dir",
            str(evidence),
        ]
    )
    schedule = json.loads((evidence / "schedule.json").read_bytes())
    wins = {s["order"] for s in schedule if s["alias"] == "alias-a"}
    wins |= {s["order"] for s in schedule if s["alias"] == "alias-b"}
    g = grades(root, schedule, wins=set(sorted(wins)[:-3]))
    capsys.readouterr()
    eval_cli.main(
        [
            "summarize",
            "--evidence-dir",
            str(evidence),
            "--grades",
            str(g),
            "--run-id",
            "block1-aa-1",
            "--root",
            str(root),
        ]
    )
    assert "RECORDED exit/block1-07-aa-floor.json" in capsys.readouterr().out
