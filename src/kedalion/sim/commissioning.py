"""FK keypoint speed limiting for commissioning (Table 8a S6).

Each arm uses its identified unit map and the pinned arm model. Translation and
base yaw do not change a within-arm displacement, so this needs no cage acceptance.
"""

from __future__ import annotations

from pathlib import Path

import mujoco

from kedalion.safety.limiter import LimitsConfig, commissioning_step
from kedalion.sim.hygiene import ModelSettings
from kedalion.sim.model import JointMapping, lerobot_to_model, load_arm, load_unit_maps


def keypoints(model, data):
    """Copies of link origins, geom centres and named sites, including the jaws."""
    return (
        [tuple(p) for p in data.xpos[1:]]
        + [tuple(p) for p in data.geom_xpos]
        + [tuple(p) for p in data.site_xpos]
    )


def build_commissioning_limiter(root: Path, arm: str | None = None):
    root = Path(root)
    limits = LimitsConfig.from_yaml(root / "configs/safety/limits.yaml")
    settings = ModelSettings.from_yaml(root / "configs/sim/cage.yaml")
    units = load_unit_maps(root / "configs/sim/joint_mapping.yaml")
    names = (arm.removeprefix("follower_"),) if arm else ("left", "right")
    setups = {}
    for name in names:
        if units[name].status != "identified":
            raise ValueError(f"commissioning speed requires the identified {name} joint map")
        model = load_arm(root / settings.xml)
        setups[name] = (model, mujoco.MjData(model), JointMapping.single(units[name]))

    def points(frame):
        out = []
        for name, (model, data, mapping) in setups.items():
            prefix = "" if arm else f"{name}_"
            values = {
                key: frame[prefix + key.removesuffix(".pos")] if arm else frame[prefix + key]
                for key in mapping.lerobot_keys()
            }
            data.qpos[:] = lerobot_to_model(values, mapping)
            mujoco.mj_forward(model, data)
            out.extend(keypoints(model, data))
        return out

    def clamp(last, proposed, caps):
        return commissioning_step(
            last, proposed, caps, points, limits.commissioning_keypoint_m_s / limits.loop_hz
        )

    return clamp
