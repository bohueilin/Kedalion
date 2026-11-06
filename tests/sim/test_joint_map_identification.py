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
    for index in range(24):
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
                "validation": index >= 12,
                "gripper_position_m": data.site("gripperframe").xpos.tolist(),
            }
        )
    # Retain all random observations; the old random pose was incorrectly called horizontal.
    poses[0]["name"] = "random-0"
    for index, pan in enumerate((0.0, 30.0)):
        model_deg = dict(zip(MOTORS, (pan, 76.032, -73.82, 1.4004, -29.194, 0), strict=True))
        q = {
            m: (model_deg[m] - math.degrees(getattr(unit, m).offset_rad)) / getattr(unit, m).scale
            for m in MOTORS[:-1]
        }
        q["gripper"] = 50.0
        q = {name: round(v / (360 / 4095)) * (360 / 4095) for name, v in q.items()}
        frame = {name + ".pos": v for name, v in q.items()}
        data.qpos[:] = lerobot_to_model(frame, JointMapping.single(unit))
        mujoco.mj_forward(model, data)
        poses.append(
            dict(
                name="horizontal" if index == 0 else "validation-horizontal",
                validation=bool(index),
                q=frame,
                gripper_position_m=data.site("gripperframe").xpos.tolist(),
            )
        )
    return model, identity, unit, poses


def test_fit_recovers_body_signs_offsets_and_reports_every_pose(planted):
    from kedalion.sim.identification import fit_body_map

    model, initial, expected, poses = planted
    report = fit_body_map(
        model,
        poses,
        initial,
        wrist_roll_marks_deg=roll_marks(expected),
        max_residual_mm=15.0,
        proximal_offset_deg=2.0,
    )
    assert len(report["residuals_mm"]) == len(poses)
    assert max(report["residuals_mm"]) < 1e-6
    for name in MOTORS[:-1]:
        assert report["body_map"][name]["scale"] == getattr(expected, name).scale
        assert math.remainder(
            report["body_map"][name]["offset_rad"] - getattr(expected, name).offset_rad, 2 * math.pi
        ) == pytest.approx(0, abs=1e-7)


def test_fit_refuses_unobservable_pose_set(planted):
    from kedalion.sim.identification import fit_body_map

    model, initial, unit, poses = planted
    repeated = [
        dict(p, q=poses[0]["q"], gripper_position_m=poses[0]["gripper_position_m"]) for p in poses
    ]
    with pytest.raises(ValueError, match="excitation"):
        fit_body_map(
            model,
            repeated,
            initial,
            wrist_roll_marks_deg=roll_marks(unit),
            max_residual_mm=15.0,
            proximal_offset_deg=2.0,
        )


@pytest.mark.parametrize("field", ["q", "gripper_position_m"])
def test_fit_refuses_nonfinite_measurements(planted, field):
    from kedalion.sim.identification import fit_body_map

    model, initial, unit, poses = planted
    if field == "q":
        poses[0][field]["shoulder_pan.pos"] = math.nan
    else:
        poses[0][field][0] = math.inf
    with pytest.raises(ValueError, match="finite"):
        fit_body_map(
            model,
            poses,
            initial,
            wrist_roll_marks_deg=roll_marks(unit),
            max_residual_mm=15.0,
            proximal_offset_deg=2.0,
        )


def roll_marks(unit):
    roll = unit.wrist_roll
    return {
        "neutral": math.degrees(-roll.offset_rad / roll.scale),
        "positive_90": math.degrees((math.pi / 2 - roll.offset_rad) / roll.scale),
    }


def reproject(model, unit, poses):
    data = mujoco.MjData(model)
    for pose in poses:
        data.qpos[:] = lerobot_to_model(pose["q"], JointMapping.single(unit))
        mujoco.mj_forward(model, data)
        pose["gripper_position_m"] = data.site("gripperframe").xpos.tolist()


@pytest.mark.parametrize("fixed", [("shoulder_pan", "wrist_roll"), ("shoulder_lift", "elbow_flex")])
def test_sign_ties_refuse_even_with_exact_in_sample_residuals(planted, fixed):
    from kedalion.sim.identification import fit_body_map

    model, initial, unit, poses = planted
    if fixed == ("shoulder_pan", "wrist_roll"):
        poses = poses[:3] + poses[12:15]
    for pose in poses:
        for key in fixed:
            pose["q"][key + ".pos"] = poses[0]["q"][key + ".pos"]
    reproject(model, unit, poses)
    with pytest.raises(ValueError, match="sign unidentifiable|excitation"):
        fit_body_map(
            model,
            poses,
            initial,
            wrist_roll_marks_deg=roll_marks(unit),
            max_residual_mm=15.0,
            proximal_offset_deg=2.0,
        )


def test_varied_pose_fit_and_held_out_validation_tolerate_three_mm_tape_noise(planted):
    from kedalion.sim.identification import fit_body_map

    model, initial, unit, poses = planted
    rng = np.random.default_rng(7)
    for pose in poses:
        noise = rng.normal(size=3)
        pose["gripper_position_m"] = (
            np.asarray(pose["gripper_position_m"]) + 0.003 * noise / np.linalg.norm(noise)
        ).tolist()
    result = fit_body_map(
        model,
        poses,
        initial,
        wrist_roll_marks_deg=roll_marks(unit),
        max_residual_mm=15.0,
        proximal_offset_deg=2.0,
    )
    assert len(result["fit_residuals_mm"]) == len(result["validation_residuals_mm"]) == 13
    assert max(result["fit_residuals_mm"] + result["validation_residuals_mm"]) <= 15
    assert max(result["second_best_candidate"]["residuals_mm"]) > 15
    assert result["body_map"]["wrist_roll"] == unit.wrist_roll.model_dump()


def test_validation_poses_are_not_fit_and_need_at_least_equal_count(planted):
    from kedalion.sim.identification import fit_body_map

    model, initial, unit, poses = planted
    kwargs = dict(
        wrist_roll_marks_deg=roll_marks(unit), max_residual_mm=15.0, proximal_offset_deg=2.0
    )
    with pytest.raises(ValueError, match="validation"):
        fit_body_map(model, poses[:-1], initial, **kwargs)
    poses[-1]["gripper_position_m"][0] += 0.1
    result = fit_body_map(model, poses, initial, **kwargs)
    assert max(result["fit_residuals_mm"]) < 1e-6
    assert max(result["validation_residuals_mm"]) > 15


def test_roll_is_identified_from_marks_not_the_xyz_fit(planted):
    from kedalion.sim.identification import fit_body_map

    model, initial, unit, poses = planted
    raw = unit.model_dump()
    raw["wrist_roll"] = {"scale": -1.0, "offset_rad": 0.23}
    unit = type(unit).model_validate(raw)
    reproject(model, unit, poses)
    result = fit_body_map(
        model,
        poses,
        initial,
        wrist_roll_marks_deg=roll_marks(unit),
        max_residual_mm=15.0,
        proximal_offset_deg=2.0,
    )
    assert result["body_map"]["wrist_roll"] == unit.wrist_roll.model_dump()
    assert max(result["residuals_mm"]) < 1e-6


def test_offset_excursion_refuses_short_lever_pose_set(planted):
    from kedalion.sim.identification import fit_body_map

    model, initial, unit, poses = planted
    # The original random-only set has exact residuals but admits a two-degree pan offset.
    with pytest.raises(ValueError, match="offset unidentifiable.*shoulder_pan"):
        fit_body_map(
            model,
            poses[:-2],
            initial,
            wrist_roll_marks_deg=roll_marks(unit),
            max_residual_mm=15.0,
            proximal_offset_deg=2.0,
        )


def test_offset_bounds_are_derived_from_pinned_model_geometry(planted):
    from kedalion.sim.identification import fit_body_map

    model, initial, unit, poses = planted
    result = fit_body_map(
        model,
        poses,
        initial,
        wrist_roll_marks_deg=roll_marks(unit),
        max_residual_mm=15.0,
        proximal_offset_deg=2.0,
    )
    bounds = result["offset_identification"]
    assert bounds["bounds_deg"]["shoulder_pan"] == pytest.approx(2.0)
    assert bounds["bounds_deg"]["wrist_flex"] > 2.0
    chord = bounds["proximal_reference_chord_m"]
    for joint, angle in bounds["bounds_deg"].items():
        assert 2 * bounds["lever_upper_m"][joint] * math.sin(
            math.radians(angle) / 2
        ) == pytest.approx(chord)
        assert all(max(abs(lo), abs(hi)) < angle for lo, hi in bounds["feasible_ranges_deg"][joint])
