"""Torque-off joint-map fitting on the pinned model, with planted owner observations."""

import math

import mujoco
import numpy as np
import pytest

from kedalion.sim.model import MOTORS, JointMapping, lerobot_to_model, load_arm, load_unit_maps


@pytest.fixture
def planted():
    model = load_arm("third_party/menagerie/robotstudio_so101/so101.xml")
    identity = load_unit_maps("configs/sim/joint_mapping.yaml")["left"]
    raw = identity.model_dump()
    for index, name in enumerate(MOTORS[:-1]):
        raw[name] = {"scale": -1.0 if index == 2 else 1.0, "offset_rad": (index - 2) / 100}
    unit = type(identity).model_validate(raw)
    data = mujoco.MjData(model)
    rng = np.random.default_rng(23)
    poses = []
    for index in range(12):
        q = dict(zip(MOTORS, rng.uniform(-70, 70, len(MOTORS)), strict=True))
        q["gripper"] = 50.0
        if index in (1, 2):
            q["wrist_flex"] = 90.0 if index == 1 else -90.0
        # Table 1.11 encoder quantization, not a noiseless floating target.
        q = {name: round(v / (360 / 4095)) * (360 / 4095) for name, v in q.items()}
        frame = {name + ".pos": v for name, v in q.items()}
        data.qpos[:] = lerobot_to_model(frame, JointMapping.single(unit))
        mujoco.mj_forward(model, data)
        poses.append(
            {
                "name": ["horizontal", "wrist_positive_90", "wrist_negative_90"][index]
                if index < 3
                else f"reference-{index}",
                "q": frame,
                "gripper_position_m": data.site("gripperframe").xpos.tolist(),
            }
        )
    return model, identity, unit, poses


def test_fit_recovers_body_signs_offsets_and_reports_every_pose(planted):
    from kedalion.sim.identification import fit_body_map

    model, initial, expected, poses = planted
    report = fit_body_map(model, poses, initial)
    assert len(report["residuals_mm"]) == len(poses)
    assert max(report["residuals_mm"]) < 1e-6
    for name in MOTORS[:-1]:
        assert report["body_map"][name]["scale"] == getattr(expected, name).scale
        assert math.remainder(
            report["body_map"][name]["offset_rad"] - getattr(expected, name).offset_rad, 2 * math.pi
        ) == pytest.approx(0, abs=1e-7)


def test_fit_refuses_unobservable_pose_set(planted):
    from kedalion.sim.identification import fit_body_map

    model, initial, _, poses = planted
    repeated = [
        dict(p, q=poses[0]["q"], gripper_position_m=poses[0]["gripper_position_m"]) for p in poses
    ]
    with pytest.raises(ValueError, match="excitation"):
        fit_body_map(model, repeated, initial)


@pytest.mark.parametrize("field", ["q", "gripper_position_m"])
def test_fit_refuses_nonfinite_measurements(planted, field):
    from kedalion.sim.identification import fit_body_map

    model, initial, _, poses = planted
    if field == "q":
        poses[0][field]["shoulder_pan.pos"] = math.nan
    else:
        poses[0][field][0] = math.inf
    with pytest.raises(ValueError, match="finite"):
        fit_body_map(model, poses, initial)
