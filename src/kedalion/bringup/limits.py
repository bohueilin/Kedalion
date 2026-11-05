"""Per-mode slew caps for LeRobot action keys from configs/safety/limits.yaml (G5).

G5's LimitsConfig reads modes.<MODE>.arm and modes.<MODE>.gripper (appendix Table 8a S6) for
MODE in TELEOP / AUTONOMOUS / PARK / RECOVERY; G5's is_gripper picks the cap per key.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from kedalion.safety.limiter import LimitsConfig, is_gripper


def caps_for_mode(limits_path: Path, mode: str, action_keys: Iterable[str]) -> dict[str, float]:
    modes = LimitsConfig.from_yaml(Path(limits_path)).modes
    if mode not in modes:
        raise KeyError(f"{limits_path}: no caps for mode {mode}")
    caps = modes[mode]
    return {key: caps.gripper if is_gripper(key) else caps.arm for key in action_keys}
