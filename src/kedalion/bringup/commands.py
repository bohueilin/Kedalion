"""Command lines for lerobot-train (flags per facts-lerobot.md section 4.3) and the rollout driver.

Every command runs with the Hugging Face Hub blocked (push is an outward-facing action):
HF_HUB_OFFLINE=1, no HF_TOKEN, and every push flag set false explicitly; the rollout driver has
no push call at all.
"""

from __future__ import annotations

import sys
from collections.abc import Mapping, Sequence

from kedalion.bringup.trainlog import Table4cConfig


def offline_env(base: Mapping[str, str]) -> dict[str, str]:
    env = {k: v for k, v in base.items() if k not in {"HF_TOKEN", "HUGGING_FACE_HUB_TOKEN"}}
    env["HF_HUB_OFFLINE"] = "1"
    return env


def train_command(
    cfg: Table4cConfig,
    *,
    repo_id: str,
    dataset_root: str,
    output_dir: str,
    job_name: str,
    seed: int,
    episodes: Sequence[int] | None = None,
    steps: int | None = None,
    save_checkpoint: bool = False,
    extra: Sequence[str] = (),
) -> list[str]:
    """Table 4c item 1 by default; Stage A training passes steps, save_checkpoint and extra."""
    command = [
        "lerobot-train",
        f"--policy.type={cfg.policy_type}",
        f"--policy.device={cfg.device}",
        "--policy.push_to_hub=false",
        "--wandb.enable=false",
        f"--dataset.repo_id={repo_id}",
        f"--dataset.root={dataset_root}",
        f"--batch_size={cfg.batch_size}",
        f"--steps={steps if steps is not None else cfg.steps}",
        f"--log_freq={cfg.log_freq}",
        f"--num_workers={cfg.num_workers}",
        f"--save_checkpoint={'true' if save_checkpoint else 'false'}",
        f"--output_dir={output_dir}",
        f"--job_name={job_name}",
        f"--seed={seed}",
    ]
    if episodes is not None:
        command.append(f"--dataset.episodes=[{','.join(str(k) for k in episodes)}]")
    return command + list(extra)


def rollout_command(
    *,
    policy_path: str,
    checkpoint_sha256: str,
    repo_id: str,
    dataset_root: str,
    task: str,
    fps: int,
    episode_time_s: float,
    session_args: Sequence[str],
) -> list[str]:
    """One supervised slot through Kedalion's rollout driver (Table 7c launcher; design 3.5:
    the supervisor owns the follower ports and the ACT policy runs in its own process)."""
    if not repo_id.split("/", 1)[-1].startswith("rollout_"):
        raise ValueError(
            "rollout dataset names start with 'rollout_' (kept apart from teleop data)"
        )
    return [
        sys.executable,
        "-m",
        "kedalion.lerobot_adapters.rollout_driver",
        f"--policy-path={policy_path}",
        f"--checkpoint-sha256={checkpoint_sha256}",
        f"--repo-id={repo_id}",
        f"--dataset-root={dataset_root}",
        f"--task={task}",
        f"--fps={fps}",
        f"--episode-time-s={episode_time_s}",
        *session_args,
    ]
