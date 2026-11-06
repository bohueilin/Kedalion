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
