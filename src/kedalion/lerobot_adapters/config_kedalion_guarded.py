"""Settings of one guarded rollout process (KedalionGuarded), built by the rollout driver.

A plain dataclass: Stage A no longer runs lerobot-rollout, whose loop calls the policy in the
control thread (lerobot rollout/inference/sync.py:97-115), so nothing registers a lerobot robot
type. kedalion.lerobot_adapters.rollout_driver fills it from eval_cli's command line.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class KedalionGuardedConfig:
    root: str = "."
    mode: str = "AUTONOMOUS"
    session_dir: str = ""
    session_id: str = ""
    supervising_human: str = ""
    armed_guards: str = ""  # eval_cli's Table 8d guard results for this session and slot
    checkpoint_sha256: str = ""  # actual policy weights required by the AUTONOMOUS launch
