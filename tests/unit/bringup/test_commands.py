from pathlib import Path

import pytest

from kedalion.bringup.commands import offline_env, rollout_command, train_command
from kedalion.bringup.trainlog import Table4cConfig

CFG = Table4cConfig.from_yaml(Path(__file__).resolve().parents[3] / "configs/bringup/table4c.yaml")


def test_offline_env_blocks_the_hub():
    env = offline_env({"PATH": "/usr/bin", "HF_TOKEN": "x", "HF_HUB_OFFLINE": "0"})
    assert env == {"PATH": "/usr/bin", "HF_HUB_OFFLINE": "1"}


def test_table4c_train_command():
    command = train_command(
        CFG,
        repo_id="local/kd_task1",
        dataset_root="data/kd_task1",
        output_dir="runs/t4c-a",
        job_name="t4c-a",
        seed=1000,
        episodes=[0, 2, 3],
    )
    assert command[:5] == [
        "lerobot-train",
        "--policy.type=act",
        "--policy.device=mps",
        "--policy.push_to_hub=false",
        "--wandb.enable=false",
    ]
    assert "--steps=1500" in command and "--batch_size=8" in command
    assert "--save_checkpoint=false" in command
    assert command[-1] == "--dataset.episodes=[0,2,3]"


def test_rollout_command_runs_the_rollout_driver_and_requires_the_prefix():
    command = rollout_command(
        policy_path="runs/a/checkpoints/last/pretrained_model",
        checkpoint_sha256="e" * 64,
        repo_id="local/rollout_stage_a",
        dataset_root="data/rollout_stage_a",
        task="hand over the replica",
        fps=30,
        episode_time_s=90.0,
        session_args=["--session-id=sess-1"],
    )
    assert command[1:3] == ["-m", "kedalion.lerobot_adapters.rollout_driver"]
    assert f"--checkpoint-sha256={'e' * 64}" in command and command[-1] == "--session-id=sess-1"
    with pytest.raises(ValueError, match="rollout_"):
        rollout_command(
            policy_path="p",
            checkpoint_sha256="e" * 64,
            repo_id="local/eval_a",
            dataset_root="d",
            task="t",
            fps=30,
            episode_time_s=1.0,
            session_args=[],
        )
