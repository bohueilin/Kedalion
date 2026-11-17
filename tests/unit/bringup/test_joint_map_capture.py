"""Joint-map evidence binds each follower, calibration and every owner-placed pose."""

import json
import shutil
import sys
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from kedalion.sim.model import load_unit_maps
from tests.sim.test_joint_map_identification import planted as planted
from tests.sim.test_joint_map_identification import roll_marks
from tests.unit.bringup.test_torque_caps import CALIBRATION

REPO = Path(__file__).resolve().parents[3]


@pytest.fixture
def root(tmp_path):
    for rel in (
        "configs/sim/joint_mapping.yaml",
        "configs/sim/cage.yaml",
        "configs/robots/rig.yaml",
        "configs/bringup/joint_map.yaml",
        "configs/robots/ports.yaml",
        "configs/safety/limits.yaml",
        "tools/verify_bundle.py",
    ):
        target = tmp_path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, target)
    (tmp_path / "third_party").symlink_to(REPO / "third_party", target_is_directory=True)
    ports = tmp_path / "configs/robots/ports.yaml"
    ports.write_text(ports.read_text().replace("serial: TBD-measure", "serial: fixture-serial"))
    for side in ("left", "right"):
        path = tmp_path / "calibration" / f"kd_follower_{side}.json"
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(CALIBRATION))
    return tmp_path


@pytest.fixture
def measured(root, planted):
    from kedalion.bringup.joint_map import record_map

    _, _, unit, poses = planted
    source = root / "owner_measurements.json"
    source.write_text(
        json.dumps(
            {
                "unit": "follower_left",
                "frame": "arm_base",
                "method": "tape",
                "poses": [{k: v for k, v in p.items() if k != "q"} for p in poses],
                "gripper_endpoints_rad": unit.gripper.model_dump(),
                "wrist_roll_marks_deg": roll_marks(unit),
            }
        )
    )
    record, _, report = record_map(
        root,
        "follower_left",
        source,
        [p["q"] for p in poses],
        root / "evidence",
        "map-left",
        "Supervisor",
    )
    return source, record, report


def test_measurement_produces_pass_and_the_matching_unit_map(root, measured):
    from kedalion.bringup.joint_map import require_identified_unit

    _, record, report = measured
    assert record.outcome == "PASS"
    assert record.measured_value == max(report["residuals_mm"])
    assert record.measurements == {
        key: report[key] for key in ("fit_residuals_mm", "validation_residuals_mm")
    }
    units = load_unit_maps(root / "configs/sim/joint_mapping.yaml")
    require_identified_unit(root, "left", units["left"])
    assert units["left"].status == "identified"
    assert units["right"].status == "identity-assumption"
    assert units["left"].evidence == "exit/block1-17-joint-map-left.json"
    assert report["binding"]["arm_id"] == "kd_follower_left"
    assert report["binding"]["port_identity"]["serial"] == "fixture-serial"


@pytest.mark.parametrize("damage", ["record", "calibration", "mapping", "wrong-unit", "evidence"])
def test_consumer_refuses_missing_stale_or_wrong_unit_evidence(root, measured, damage):
    from kedalion.bringup.joint_map import require_identified_unit

    units = load_unit_maps(root / "configs/sim/joint_mapping.yaml")
    unit = units["left"]
    if damage == "record":
        (root / unit.evidence).unlink()
    elif damage == "calibration":
        (root / "calibration/kd_follower_left.json").write_text("{}")
    elif damage == "mapping":
        changed = unit.model_dump()
        changed["wrist_roll"]["scale"] *= -1
        unit = type(unit).model_validate(changed)
    elif damage == "wrong-unit":
        with pytest.raises(ValueError, match="joint.map"):
            require_identified_unit(root, "right", unit)
        return
    else:
        (root / "evidence/owner_measurements.json").write_text("{}")
    with pytest.raises(ValueError, match="joint.map"):
        require_identified_unit(root, "left", unit)


def test_both_limiter_and_cage_refuse_a_hand_edited_identified_status(root, monkeypatch):
    from kedalion.sim.commissioning import build_commissioning_limiter

    path = root / "configs/sim/joint_mapping.yaml"
    path.write_text(path.read_text().replace("status: identity-assumption", "status: identified"))
    with pytest.raises(ValueError, match="PASS"):
        build_commissioning_limiter(root, "follower_left")
    monkeypatch.setitem(sys.modules, "serial", SimpleNamespace(Serial=None))
    monkeypatch.setitem(sys.modules, "serial.tools", SimpleNamespace(list_ports=None))
    from kedalion.lerobot_adapters.kedalion_guarded import build_cage_check

    cage = root / "configs/sim/cage.yaml"
    data = yaml.safe_load(cage.read_text())
    data["model"].update(right_base_offset_m=[0, -0.4, 0], right_base_yaw_rad=0)
    cage.write_text(yaml.safe_dump(data))
    with pytest.raises(ValueError, match="PASS"):
        build_cage_check(root)


@pytest.mark.parametrize(
    "bad",
    ["too-few", "missing-reference", "missing-jaw", "missing-roll", "wrong-unit", "no-validation"],
)
def test_measurement_refusals_leave_mapping_unchanged(root, planted, bad):
    from kedalion.bringup.joint_map import record_map

    _, _, unit, poses = planted
    original = (root / "configs/sim/joint_mapping.yaml").read_bytes()
    source = root / "owner.json"
    owner = {
        "unit": "follower_left",
        "frame": "arm_base",
        "method": "fiducial",
        "poses": [{k: v for k, v in p.items() if k != "q"} for p in poses],
        "gripper_endpoints_rad": unit.gripper.model_dump(),
        "wrist_roll_marks_deg": roll_marks(unit),
    }
    if bad == "too-few":
        owner["poses"] = owner["poses"][:2]
    elif bad == "missing-reference":
        next(p for p in owner["poses"] if p["name"] == "horizontal")["name"] = "arbitrary"
    elif bad == "missing-jaw":
        owner.pop("gripper_endpoints_rad")
    elif bad == "missing-roll":
        owner.pop("wrist_roll_marks_deg")
    elif bad == "no-validation":
        for p in owner["poses"]:
            p.pop("validation", None)
    else:
        owner["unit"] = "follower_right"
    source.write_text(json.dumps(owner))
    with pytest.raises(ValueError):
        record_map(
            root,
            "follower_left",
            source,
            [p["q"] for p in poses],
            root / "evidence",
            "map-left",
            "Supervisor",
        )
    assert (root / "configs/sim/joint_mapping.yaml").read_bytes() == original


@pytest.mark.parametrize("torque", [0, 1])
def test_capture_reads_calibrated_positions_with_torque_off_and_never_writes(
    root, planted, monkeypatch, torque
):
    monkeypatch.setitem(sys.modules, "serial", SimpleNamespace(Serial=None))
    monkeypatch.setitem(sys.modules, "serial.tools", SimpleNamespace(list_ports=None))
    from kedalion.lerobot_adapters import block1_hw as target
    from kedalion.safety.units import RawCodec

    _, _, unit, poses = planted
    source = root / "owner.json"
    source.write_text(
        json.dumps(
            {
                "unit": "follower_left",
                "frame": "arm_base",
                "method": "tape",
                "poses": [{k: v for k, v in p.items() if k != "q"} for p in poses],
                "gripper_endpoints_rad": unit.gripper.model_dump(),
                "wrist_roll_marks_deg": roll_marks(unit),
            }
        )
    )
    args = SimpleNamespace(
        root=str(root),
        bus="follower_left",
        measurements=str(source),
        evidence_dir=str(root / "evidence"),
        run_id="map-left",
        session_dir=str(root / "session"),
        session_id="s1",
        supervising_human="Supervisor",
    )
    events = []
    measurement_reads = []
    original_read = Path.read_bytes

    def read(path):
        if path == source:
            measurement_reads.append(path)
        return original_read(path)

    monkeypatch.setattr(Path, "read_bytes", read)
    monkeypatch.setattr(target, "require_energize", lambda *a, **kw: events.append(kw["tier"]))
    codec = RawCodec.from_lerobot_calibration(CALIBRATION)

    class Bus:
        index = 0

        def sync_read(self, register, motors):
            events.append(register)
            if register == "Torque_Enable":
                return dict.fromkeys(motors, torque)
            value = codec.encode(
                {k.removesuffix(".pos"): v for k, v in poses[self.index]["q"].items()}
            )
            self.index += 1
            return value

        def sync_write(self, *a, **kw):
            pytest.fail("joint-map is strictly read-only")

    @contextmanager
    def paused():
        yield

    @contextmanager
    def beating(_):
        yield SimpleNamespace(paused=paused)

    monkeypatch.setattr(target, "beating", beating)
    monkeypatch.setattr(
        target,
        "_joint_map_follower",
        lambda *a: (
            SimpleNamespace(disconnect=lambda **kw: events.append("disconnect")),
            Bus(),
            codec,
        ),
        raising=False,
    )
    monkeypatch.setattr("builtins.input", lambda *a: "")
    if torque:
        with pytest.raises(ValueError, match="torque off"):
            target.joint_map(args)
        assert "Present_Position" not in events
        assert not (root / "evidence").exists()
        assert events[-1] == "disconnect"
        return
    assert target.joint_map(args) == 0
    assert measurement_reads == [source]  # the capture and seal use the one parsed input
    assert events[0] == "acceptance"
    assert events.count("Present_Position") == len(poses)
    assert events.count("Torque_Enable") >= 2 * len(poses)
    assert events[-1] == "disconnect"


def test_residual_above_fifteen_mm_records_fail_without_identifying(root, planted):
    from kedalion.bringup.joint_map import record_map

    _, _, unit, poses = planted
    source = root / "owner_bad.json"
    observations = [{k: v for k, v in p.items() if k != "q"} for p in poses]
    observations[0]["gripper_position_m"] = [4.0, 4.0, 4.0]
    source.write_text(
        json.dumps(
            {
                "unit": "follower_left",
                "frame": "arm_base",
                "method": "tape",
                "poses": observations,
                "gripper_endpoints_rad": unit.gripper.model_dump(),
                "wrist_roll_marks_deg": roll_marks(unit),
            }
        )
    )
    before = (root / "configs/sim/joint_mapping.yaml").read_bytes()
    record, _, report = record_map(
        root,
        "follower_left",
        source,
        [p["q"] for p in poses],
        root / "evidence",
        "map-bad",
        "Supervisor",
    )
    assert record.outcome == "FAIL"
    assert report["label"].startswith("computed position validation failed:")
    assert record.label == report["label"]
    assert max(report["residuals_mm"]) > 15
    assert (root / "configs/sim/joint_mapping.yaml").read_bytes() == before


def test_opposite_wrist_references_are_checked_from_captured_positions(root, planted):
    from kedalion.bringup.joint_map import record_map

    _, _, unit, poses = planted
    owner = dict(
        unit="follower_left",
        frame="arm_base",
        method="tape",
        poses=[{k: v for k, v in p.items() if k != "q"} for p in poses],
        gripper_endpoints_rad=unit.gripper.model_dump(),
        wrist_roll_marks_deg=roll_marks(unit),
    )
    positions = [dict(p["q"]) for p in poses]
    positions[2]["wrist_flex.pos"] = positions[1]["wrist_flex.pos"]
    with pytest.raises(ValueError, match="opposite sides"):
        record_map(root, "follower_left", owner, positions, root / "bad", "bad", "Supervisor")
    assert not (root / "bad").exists()


def test_record_map_accepts_parsed_measurements_and_seals_exact_used_values(root, planted):
    from kedalion.bringup.joint_map import record_map

    _, _, unit, poses = planted
    owner = dict(
        unit="follower_left",
        frame="arm_base",
        method="tape",
        poses=[{k: v for k, v in p.items() if k != "q"} for p in poses],
        gripper_endpoints_rad=unit.gripper.model_dump(),
        wrist_roll_marks_deg=roll_marks(unit),
    )
    record, _, report = record_map(
        root, "follower_left", owner, [p["q"] for p in poses], root / "good", "good", "Supervisor"
    )
    assert record.outcome == "PASS"
    assert json.loads((root / "good/owner_measurements.json").read_bytes()) == owner
    assert report["wrist_flex_references_deg"] == {
        p["name"]: p["q"]["wrist_flex.pos"]
        for p in poses
        if p["name"] in ("wrist_positive_90", "wrist_negative_90")
    }
    assert len(report["fit_residuals_mm"]) == len(report["validation_residuals_mm"])


def owner_input(unit, poses):
    return dict(
        unit="follower_left",
        frame="arm_base",
        method="tape",
        poses=[{k: v for k, v in p.items() if k != "q"} for p in poses],
        gripper_endpoints_rad=unit.gripper.model_dump(),
        wrist_roll_marks_deg=roll_marks(unit),
    )


@pytest.mark.parametrize(
    "bad", ["missing-fit-extension", "missing-validation-extension", "nonboolean-extension"]
)
def test_owner_extension_labels_are_required_before_capture(root, planted, bad):
    from kedalion.bringup.joint_map import owner_measurements

    _, _, unit, poses = planted
    owner = owner_input(unit, poses)
    for pose in owner["poses"]:
        if bad == "missing-fit-extension" and not pose["validation"]:
            pose.pop("extension", None)
        elif bad == "missing-validation-extension" and pose["validation"]:
            pose.pop("extension", None)
        elif bad == "nonboolean-extension":
            pose["extension"] = "true"
    with pytest.raises(ValueError, match="extension"):
        owner_measurements(root, "follower_left", owner)


@pytest.mark.parametrize("motor", ["shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex"])
def test_validation_requires_each_fitted_motor_to_vary(root, planted, motor):
    from kedalion.bringup.joint_map import record_map

    _, _, unit, poses = planted
    for pose in poses:
        if pose["validation"]:
            pose["q"][motor + ".pos"] = 0.0
    with pytest.raises(ValueError, match="validation.*vary"):
        record_map(
            root,
            "follower_left",
            owner_input(unit, poses),
            [p["q"] for p in poses],
            root / "bad",
            "bad",
            "Supervisor",
        )
    assert not (root / "bad").exists()


@pytest.mark.parametrize("difference", [0.0, 0.5 * 360 / 4095, 360 / 4095])
def test_postures_within_one_encoder_step_cannot_be_relabeled_as_distinct(
    root, planted, difference
):
    from kedalion.bringup.joint_map import record_map

    _, _, unit, poses = planted
    poses[12]["q"] = {key: value + difference for key, value in poses[0]["q"].items()}
    poses[12]["q"]["gripper.pos"] = poses[0]["q"]["gripper.pos"] + difference / (360 / 4095) * 0.05
    with pytest.raises(ValueError, match="duplicate.*Table 1.11"):
        record_map(
            root,
            "follower_left",
            owner_input(unit, poses),
            [p["q"] for p in poses],
            root / "bad",
            "bad",
            "Supervisor",
        )
    assert not (root / "bad").exists()


def test_three_fit_extensions_need_pairwise_different_captured_pan(root, planted):
    from kedalion.bringup.joint_map import record_map

    _, _, unit, poses = planted
    for pose in poses:
        if not pose["validation"] and pose.get("extension"):
            pose["q"]["shoulder_pan.pos"] = 0.0
    with pytest.raises(ValueError, match="extension.*pan"):
        record_map(
            root,
            "follower_left",
            owner_input(unit, poses),
            [p["q"] for p in poses],
            root / "bad",
            "bad",
            "Supervisor",
        )
    assert not (root / "bad").exists()


def test_position_evidence_label_is_sealed_and_used_by_exit_record(root, measured):
    _, record, report = measured
    label = (
        "computed position-validated map: ≤ 15 mm at 15 fit and 15 held-out poses "
        "(Table 9), cage keypoints reported"
    )
    assert report["label"] == record.label == label
    assert json.loads((root / "evidence/joint_map.json").read_bytes())["label"] == label


@pytest.mark.parametrize("gripper_range", [100, 2000, 4000])
def test_duplicate_jaw_comparison_uses_its_calibrated_encoder_step(root, planted, gripper_range):
    from kedalion.bringup.joint_map import record_map

    _, _, unit, poses = planted
    calibration_path = root / "calibration/kd_follower_left.json"
    calibration = json.loads(calibration_path.read_bytes())
    calibration["gripper"].update(range_min=0, range_max=gripper_range)
    calibration_path.write_text(json.dumps(calibration))
    poses[12]["q"] = dict(poses[0]["q"])
    poses[12]["q"]["gripper.pos"] += 100 / gripper_range
    with pytest.raises(ValueError, match="duplicate.*Table 1.11"):
        record_map(
            root,
            "follower_left",
            owner_input(unit, poses),
            [p["q"] for p in poses],
            root / "bad",
            "bad",
            "Supervisor",
        )
    assert not (root / "bad").exists()


def test_one_encoder_step_is_distinct_for_individual_joint_diversity(root, planted):
    from kedalion.bringup.joint_map import RULES, validate_captured_postures
    from kedalion.safety.config import load_yaml

    _, _, _, poses = planted
    step = 360 / 4095
    validation = [p for p in poses if p["validation"]]
    for index, pose in enumerate(validation):
        for motor in ("shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex"):
            pose["q"][motor + ".pos"] = (index % 2) * step
        pose["q"]["wrist_roll.pos"] = index * 2
    extensions = [p for p in poses if not p["validation"] and p.get("extension")]
    for index, pose in enumerate(extensions):
        pose["q"]["shoulder_pan.pos"] = index * step
        pose["q"]["wrist_roll.pos"] = -20 - index * 2
    validate_captured_postures(poses, load_yaml(root / RULES), gripper_step_pct=0.05)


@pytest.mark.parametrize("span", [0, -1])
def test_duplicate_check_refuses_invalid_gripper_calibration_span(root, planted, span):
    from kedalion.bringup.joint_map import record_map

    _, _, unit, poses = planted
    calibration_path = root / "calibration/kd_follower_left.json"
    calibration = json.loads(calibration_path.read_bytes())
    calibration["gripper"].update(range_min=1000, range_max=1000 + span)
    calibration_path.write_text(json.dumps(calibration))
    with pytest.raises(ValueError, match="gripper calibration.*positive"):
        record_map(
            root,
            "follower_left",
            owner_input(unit, poses),
            [p["q"] for p in poses],
            root / "bad",
            "bad",
            "Supervisor",
        )
    assert not (root / "bad").exists()


def seven_plus_seven(poses):
    """The eight_plus_eight split with one fit and one held-out pose fewer (D-Q control)."""
    fitting = [p for p in poses if not p["validation"]]
    validation = [p for p in poses if p["validation"]]
    return fitting[:4] + fitting[-3:] + validation[:4] + validation[-3:]


def test_seven_plus_seven_passes_under_an_explicit_three_pose_minimum(root, planted):
    from kedalion.bringup.joint_map import record_map

    _, _, unit, poses = planted
    poses = seven_plus_seven(poses)
    rules = root / "configs/bringup/joint_map.yaml"
    data = yaml.safe_load(rules.read_text())
    data["min_poses"] = 3
    rules.write_text(yaml.safe_dump(data))
    record, _, report = record_map(
        root,
        "follower_left",
        owner_input(unit, poses),
        [p["q"] for p in poses],
        root / "seven",
        "seven",
        "Supervisor",
    )
    assert record.outcome == "PASS"
    assert "7 fit and 7 held-out poses" in report["label"]


def test_cli_refuses_seven_fit_poses_under_d_q_before_any_device(root, planted, monkeypatch):
    monkeypatch.setitem(sys.modules, "serial", SimpleNamespace(Serial=None))
    monkeypatch.setitem(sys.modules, "serial.tools", SimpleNamespace(list_ports=None))
    from kedalion.lerobot_adapters import block1_hw as target

    _, _, unit, poses = planted
    source = root / "owner.json"
    source.write_text(json.dumps(owner_input(unit, seven_plus_seven(poses))))
    args = SimpleNamespace(
        root=str(root),
        bus="follower_left",
        measurements=str(source),
        evidence_dir=str(root / "evidence"),
        run_id="map-left",
        session_dir=str(root / "session"),
        session_id="s1",
        supervising_human="Supervisor",
    )

    def energize(*a, **kw):
        pytest.fail("D-Q refusal must come before require_energize")

    def follower(*a):
        pytest.fail("D-Q refusal must come before opening the follower")

    monkeypatch.setattr(target, "require_energize", energize)
    monkeypatch.setattr(target, "_joint_map_follower", follower, raising=False)
    with pytest.raises(ValueError, match=r"pose names.*at least 8 fit poses \(D-Q\)"):
        target.joint_map(args)
    assert not (root / "evidence").exists()


def test_eight_plus_eight_records_pass_through_record_map(root, planted):
    from kedalion.bringup.joint_map import record_map
    from tests.sim.test_joint_map_identification import eight_plus_eight

    _, _, unit, poses = planted
    poses = eight_plus_eight(poses)
    record, _, report = record_map(
        root,
        "follower_left",
        owner_input(unit, poses),
        [p["q"] for p in poses],
        root / "eight",
        "eight",
        "Supervisor",
    )
    assert record.outcome == "PASS"
    assert "8 fit and 8 held-out poses" in report["label"]
    assert record.label == report["label"]
