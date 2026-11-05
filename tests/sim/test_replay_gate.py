"""Replay gate: k of N frames violating, per reason (appendix Table 9 Deliverable 1). Sim-only."""

import pytest

from kedalion.sim.cage import CageChecker, CageConfig
from kedalion.sim.model import MOTORS, JointMapping, load_arm, load_unit_maps
from kedalion.sim.replay_gate import (
    ReplayLimits,
    ReplaySettings,
    limits_from_calibration,
    replay_episode,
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


def test_clean_episode_has_zero_violating_frames(checker, make_limits):
    frames = [_frame(), _frame(shoulder_pan=10.0), _frame(shoulder_pan=20.0)]
    report = replay_episode(frames, checker, make_limits())
    assert (report.n_frames, report.k_violating, report.first_violation_frame) == (3, 0, None)
    assert report.scope == "SIMULATION_ONLY"
    assert report.responses == {"OK": 3}
    assert report.mapping_status == {"single": "identity-assumption"}


def test_violations_count_per_reason_with_the_first_frame(checker, make_limits):
    frames = [_frame(), _frame(**DIVE), _frame(**DIVE), _frame()]
    report = replay_episode(frames, checker, make_limits())
    assert (report.k_violating, report.first_violation_frame) == (2, 1)
    assert report.by_reason["cage:table_jaw"] == 2
    assert report.by_reason["contact:table"] == 2
    assert report.frames_by_family["cage"] == 2
    assert report.responses == {"HOLD": 2, "OK": 2}


def test_frame_outside_the_recorded_calibration_range(checker, make_limits, full_turn_calibration):
    narrow = full_turn_calibration | {"shoulder_pan": {"range_min": 1500, "range_max": 2595}}
    report = replay_episode([_frame(shoulder_pan=60.0)], checker, make_limits(calibration=narrow))
    assert report.by_reason == {"calib_range:shoulder_pan.pos": 1}  # range is +/-48.1 deg


def test_frame_inside_calibration_but_outside_the_model_range(checker, make_limits):
    report = replay_episode([_frame(wrist_roll=170.0)], checker, make_limits())
    assert report.by_reason == {"model_range:wrist_roll": 1}  # so101.xml wrist_roll max 162.79 deg


def test_payload_at_the_grasp_point_adds_gravity_torque(checker, make_limits, cage_yaml):
    rated = ReplaySettings.from_yaml(cage_yaml).rated_torque_nm
    bare = replay_episode([_frame()], checker, make_limits(payload_kg=0.0))
    loaded = replay_episode([_frame()], checker, make_limits(payload_kg=0.150))  # S5 cap as input
    assert bare.by_reason == {}
    assert bare.max_abs_torque_nm["shoulder_lift"] < rated
    assert loaded.max_abs_torque_nm["shoulder_lift"] > rated
    assert loaded.by_reason == {"gravity_torque:shoulder_lift": 1}


def test_replay_is_deterministic(checker, make_limits):
    frames = [_frame(), _frame(**DIVE), _frame(shoulder_pan=20.0)]
    first = replay_episode(frames, checker, make_limits()).model_dump_json()
    assert replay_episode(frames, checker, make_limits()).model_dump_json() == first
