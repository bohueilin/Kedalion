"""Per-mode slew caps for LeRobot action keys from configs/safety/limits.yaml (G5).

G5's LimitsConfig reads modes.<MODE>.arm and modes.<MODE>.gripper (appendix Table 8a S6) for
MODE in TELEOP / AUTONOMOUS / PARK / RECOVERY; G5's is_gripper picks the cap per key.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from kedalion.safety.limiter import LimitsConfig


def caps_for_mode(limits_path: Path, mode: str, action_keys: Iterable[str]) -> dict[str, float]:
    return LimitsConfig.from_yaml(Path(limits_path)).caps_for_mode(mode, action_keys)
