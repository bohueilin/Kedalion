"""Replay gate: k of N frames violating, per reason (appendix Table 9 Deliverable 1). Sim-only."""

import pytest

from kedalion.sim.cage import CageChecker, CageConfig
from kedalion.sim.model import MOTORS, JointMapping, load_arm, load_unit_maps
from kedalion.sim.replay_gate import (
    ReplayLimits,
    ReplaySettings,
    limits_from_calibration,
)

DIVE = {"shoulder_lift": 97.4, "wrist_flex": 91.67}  # = (1.7, 1.6) rad: jaw below the table


def _frame(**deg: float) -> dict[str, float]:
    return {f"{m}.pos": deg.get(m, 0.0) for m in MOTORS}


@pytest.fixture(scope="module")
def checker(so101_xml, cage_yaml):
    return CageChecker(load_arm(so101_xml), CageConfig.from_yaml(cage_yaml))


@pytest.fixture
def make_limits(mapping_yaml, cage_yaml, full_turn_calibration):
    unit = load_unit_maps(mapping_yaml)["left"]
    settings = ReplaySettings.from_yaml(cage_yaml)

    def make(payload_kg: float = 0.0, calibration=None, prefix: str = "") -> ReplayLimits:
        return ReplayLimits(
            joint_mapping=JointMapping.single(unit),
            calib_range=limits_from_calibration(calibration or full_turn_calibration, prefix),
            rated_torque_nm=settings.rated_torque_nm,
            torque_joints=settings.torque_joints,
            grasp_site=settings.grasp_site,
            payload_kg=payload_kg,
        )

    return make


def test_calibration_degrees_follow_lerobot_normalization(full_turn_calibration):
    calibration = full_turn_calibration | {"shoulder_pan": {"range_min": 1000, "range_max": 3000}}
    limits = limits_from_calibration(calibration, prefix="left_")
    half = 1000 * 360 / 4095  # (raw - mid) * 360 / 4095 at raw = range_max
    assert limits["left_shoulder_pan.pos"] == pytest.approx((-half, half))
    assert limits["left_wrist_roll.pos"] == pytest.approx((-180.0, 180.0))
    assert limits["left_gripper.pos"] == (0.0, 100.0)


def test_inverted_calibration_range_is_rejected(full_turn_calibration):
    calibration = full_turn_calibration | {"elbow_flex": {"range_min": 3000, "range_max": 1000}}
    with pytest.raises(ValueError, match="elbow_flex: range_max"):
        limits_from_calibration(calibration)


def test_payload_is_tbd_until_the_object_is_weighed(cage_yaml):
    assert ReplaySettings.from_yaml(cage_yaml).payload_kg is None


def test_limits_must_cover_exactly_the_mapping_keys(make_limits):
    with pytest.raises(ValueError, match="calib_range keys"):
        make_limits(prefix="left_")  # a single-arm mapping uses unprefixed keys
