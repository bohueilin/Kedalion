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
    for index, pan in enumerate((0.0, 30.0, -35.0, 45.0, 60.0, -60.0)):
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
                name="horizontal" if index == 0 else f"extension-{index}",
                validation=bool(index % 2),
                extension=True,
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
        )


def test_rank_deficient_refusal_marks_candidate_order_uninformative(planted):
    # Run 7 item 5: the candidate order of a degenerate fit is engine-sensitive, so only
    # the class, the message before the candidate and `candidate_order` are checked.
    from kedalion.sim.identification import JointMapUnidentifiable, fit_body_map

    model, initial, unit, poses = planted
    repeated = [
        dict(p, q=poses[0]["q"], gripper_position_m=poses[0]["gripper_position_m"]) for p in poses
    ]
    with pytest.raises(JointMapUnidentifiable) as caught:
        fit_body_map(
            model,
            repeated,
            initial,
            wrist_roll_marks_deg=roll_marks(unit),
            max_residual_mm=15.0,
        )
    prefix = str(caught.value).partition("; second-best candidate=")[0]
    assert prefix == "insufficient reference-pose excitation (degenerate input)"
    assert (
        caught.value.report["candidate_order"]
        == "tie-broken by floating-point rounding; not informative"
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
    )
    assert len(result["fit_residuals_mm"]) == len(result["validation_residuals_mm"]) == 15
    assert max(result["fit_residuals_mm"] + result["validation_residuals_mm"]) <= 15
    assert max(result["second_best_candidate"]["residuals_mm"]) > 15
    assert result["body_map"]["wrist_roll"] == unit.wrist_roll.model_dump()


def test_validation_poses_are_not_fit_and_need_at_least_equal_count(planted):
    from kedalion.sim.identification import fit_body_map

    model, initial, unit, poses = planted
    kwargs = dict(wrist_roll_marks_deg=roll_marks(unit), max_residual_mm=15.0)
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
    )
    assert result["body_map"]["wrist_roll"] == unit.wrist_roll.model_dump()
    assert max(result["residuals_mm"]) < 1e-6


def test_short_lever_offsets_are_reported_without_an_acceptance_bound(planted):
    from kedalion.sim.identification import fit_body_map

    model, initial, unit, poses = planted
    # D-P supersedes D-O: retain all original random poses and accept position evidence.
    result = fit_body_map(
        model,
        poses[:24],
        initial,
        wrist_roll_marks_deg=roll_marks(unit),
        max_residual_mm=15.0,
    )
    assert max(result["residuals_mm"]) < 1e-6
    report = result["offset_report"]
    assert report["not_a_bound"] is True
    assert set(report["feasible_ranges_deg"]) == set(MOTORS[:4])
    assert any(
        max(abs(lo), abs(hi)) > 2 for lo, hi in report["feasible_ranges_deg"]["shoulder_pan"]
    )


def eight_plus_eight(poses):
    fitting = [p for p in poses if not p["validation"]]
    validation = [p for p in poses if p["validation"]]
    return fitting[:5] + fitting[-3:] + validation[:5] + validation[-3:]


def test_eight_plus_eight_with_three_fit_extensions_tolerates_three_mm_per_axis(planted):
    from kedalion.sim.identification import fit_body_map

    model, initial, unit, poses = planted
    poses = eight_plus_eight(poses)
    rng = np.random.default_rng(7)
    for pose in poses:
        pose["gripper_position_m"] = (
            np.asarray(pose["gripper_position_m"]) + rng.choice((-0.003, 0.003), 3)
        ).tolist()
    report = fit_body_map(
        model,
        poses,
        initial,
        wrist_roll_marks_deg=roll_marks(unit),
        max_residual_mm=15.0,
    )
    assert len(report["fit_residuals_mm"]) == len(report["validation_residuals_mm"]) == 8
    assert max(report["residuals_mm"]) <= 15
    assert report["offset_report"]["not_a_bound"] is True
    assert len([p for p in poses if not p["validation"] and p.get("extension")]) == 3


def test_each_pose_reports_predictions_measurements_and_validation_cage_keypoints(planted):
    from kedalion.sim.identification import fit_body_map

    model, initial, unit, poses = planted
    report = fit_body_map(
        model,
        poses,
        initial,
        wrist_roll_marks_deg=roll_marks(unit),
        max_residual_mm=15.0,
    )
    assert len(report["pose_reports"]) == len(poses)
    for pose, row in zip(poses, report["pose_reports"], strict=True):
        assert row["name"] == pose["name"]
        assert row["validation"] == pose["validation"]
        assert row["measured_gripper_position_m"] == pose["gripper_position_m"]
        assert row["predicted_gripper_position_m"] == pytest.approx(
            pose["gripper_position_m"], abs=1e-9
        )
        assert row["residual_mm"] < 1e-6
        if pose["validation"]:
            points = row["cage_keypoints_m"]
            assert points["gripperframe"] == pytest.approx(row["predicted_gripper_position_m"])
            assert all(
                f"{jaw}_jaw_sph_tip{i}" in points for jaw in ("fixed", "moving") for i in (1, 2, 3)
            )
            assert len([name for name in points if name.startswith("camera_box")]) == 16
            assert row["cage_keypoints_report_only"] is True
        else:
            assert "cage_keypoints_m" not in row
    second = report["second_best_candidate"]
    assert len(second["fit_prediction_separation_mm"]) == 15
    assert len(second["validation_residuals_mm"]) == 15


def test_relative_sign_tie_refuses_even_when_tape_error_puts_alternatives_above_fifteen(planted):
    from kedalion.sim.identification import fit_body_map

    model, initial, unit, poses = planted
    for pose in poses:
        pose["q"]["shoulder_pan.pos"] = 0.0
        pose["q"]["wrist_roll.pos"] = 0.0
    reproject(model, unit, poses)
    for index, pose in enumerate(poses):
        pose["gripper_position_m"][1] += 0.020 if index % 2 else -0.020
    with pytest.raises(ValueError, match="sign unidentifiable") as caught:
        fit_body_map(
            model,
            poses,
            initial,
            wrist_roll_marks_deg=roll_marks(unit),
            max_residual_mm=15.0,
        )
    second = caught.value.report["second_best_candidate"]
    assert max(second["residuals_mm"]) > 15
    assert max(second["fit_prediction_separation_mm"]) <= 30
    assert second["fit_prediction_ambiguous"] is True


def test_d_p_refitting_has_a_measured_error_monotonicity_limit(planted):
    """Owner retained D-P: increasing true error can reduce residual to a biased fitted map."""
    import copy

    from kedalion.sim.identification import fit_body_map

    model, initial, unit, poses = planted
    poses = eight_plus_eight(poses)
    truth = np.asarray([p["gripper_position_m"] for p in poses])
    biased_raw = unit.model_dump()
    biased_raw["shoulder_pan"]["offset_rad"] += 0.006
    biased = copy.deepcopy(poses)
    reproject(model, type(unit).model_validate(biased_raw), biased)
    for pose, shifted in zip(poses, biased, strict=True):
        if not pose["validation"]:
            pose["gripper_position_m"] = shifted["gripper_position_m"]
    fitting = [i for i, p in enumerate(poses) if not p["validation"]]
    assert (
        max(
            np.linalg.norm(
                np.asarray([p["gripper_position_m"] for p in poses])[fitting] - truth[fitting],
                axis=1,
            )
        )
        < 0.003
    )
    kwargs = dict(wrist_roll_marks_deg=roll_marks(unit), max_residual_mm=15.0)
    fitted = fit_body_map(model, poses, initial, **kwargs)
    selected = next(i for i, p in enumerate(poses) if p["name"] == "extension-5")
    bias = (
        np.asarray(fitted["pose_reports"][selected]["predicted_gripper_position_m"])
        - truth[selected]
    )
    error = bias.copy()
    error[0] = 0
    error[1] += math.sqrt(0.015**2 - bias[0] ** 2 / 2)
    poses[selected]["gripper_position_m"] = (truth[selected] + error).tolist()
    before = fit_body_map(model, poses, initial, **kwargs)
    assert max(before["residuals_mm"]) == pytest.approx(15.085336, abs=1e-5)
    assert max(before["residuals_mm"]) > 15
    # Perturb each axis of every fit and validation target away from planted truth.
    transitions = []
    for index in range(len(poses)):
        for axis in range(3):
            trial = copy.deepcopy(poses)
            before_error = np.asarray(trial[index]["gripper_position_m"]) - truth[index]
            direction = (
                math.copysign(1, before_error[axis])
                if before_error[axis]
                else math.copysign(1, bias[0])
            )
            trial[index]["gripper_position_m"][axis] += direction * abs(bias[0])
            after_error = np.asarray(trial[index]["gripper_position_m"]) - truth[index]
            assert abs(after_error[axis]) > abs(before_error[axis])
            assert np.linalg.norm(after_error) > np.linalg.norm(before_error)
            try:
                after = fit_body_map(model, trial, initial, **kwargs)
            except ValueError:
                continue
            if max(after["residuals_mm"]) <= 15:
                transitions.append((index, axis))
            if (index, axis) == (selected, 0):
                assert after["residuals_mm"][selected] == pytest.approx(14.914175, abs=1e-5)
                assert np.linalg.norm(before_error) * 1000 == pytest.approx(13.548019, abs=1e-5)
                assert np.linalg.norm(after_error) * 1000 == pytest.approx(13.736214, abs=1e-5)
    assert (selected, 0) in transitions


def test_held_out_sign_tie_checks_alternatives_beyond_the_second_best(planted):
    from kedalion.sim.identification import fit_body_map

    model, initial, unit, poses = planted
    # A different-sign map fitted to the unchanged 15 fitting poses; deliberately
    # use its predictions as held-out observations. Its fitting rank is not second.
    alternate = unit.model_dump()
    for name, sign, offset in zip(
        MOTORS[:4],
        (1.0, -1.0, 1.0, 1.0),
        (-0.0215960205, 2.1781192660, 2.8437763239, -3.2712892521),
        strict=True,
    ):
        alternate[name] = {"scale": sign, "offset_rad": offset}
    reproject(model, type(unit).model_validate(alternate), [p for p in poses if p["validation"]])
    with pytest.raises(ValueError, match="sign unidentifiable") as caught:
        fit_body_map(
            model,
            poses,
            initial,
            wrist_roll_marks_deg=roll_marks(unit),
            max_residual_mm=15.0,
        )
    report = caught.value.report
    assert report["second_best_candidate"]["validation_ambiguous"] is False
    assert all(
        not candidate["fit_prediction_ambiguous"] for candidate in report["alternative_candidates"]
    )
    assert any(candidate["validation_ambiguous"] for candidate in report["alternative_candidates"])


def test_quantized_near_fixed_pan_sign_twin_refuses_across_fifteen_mm_boundary(planted):
    from kedalion.sim.identification import fit_body_map

    model, initial, unit, poses = planted
    for index, pose in enumerate(poses):
        pose["q"]["shoulder_pan.pos"] = (index % 3 - 1) * 2 * (360 / 4095)
        pose["q"]["wrist_roll.pos"] = 0
    reproject(model, unit, poses)
    for index, pose in enumerate(poses):
        if not pose["validation"]:
            pose["gripper_position_m"][1] += 0.0115 if index % 2 else -0.0115
    with pytest.raises(ValueError, match="sign unidentifiable") as caught:
        fit_body_map(
            model,
            poses,
            initial,
            wrist_roll_marks_deg=roll_marks(unit),
            max_residual_mm=15.0,
        )
    report = caught.value.report
    assert max(report["fit_residuals_mm"]) == pytest.approx(14.879347, abs=1e-5)
    assert max(report["validation_residuals_mm"]) == pytest.approx(8.008528, abs=1e-5)
    second = report["second_best_candidate"]
    assert max(second["residuals_mm"]) == pytest.approx(15.755247, abs=1e-5)
    assert max(second["fit_prediction_separation_mm"]) == pytest.approx(3.097782, abs=1e-5)
    assert second["fit_prediction_ambiguous"] is True
