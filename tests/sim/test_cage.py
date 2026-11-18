"""Software cage S9 via mj_geomDistance: graded OK / SLOW / HOLD (appendix Table 8a). Sim-only."""

import numpy as np
import pytest

from kedalion.sim.cage import CageChecker, CageConfig
from kedalion.sim.model import bimanual_model, load_arm

DIVE = np.array([0.0, 1.7, 0.0, 1.6, 0.0, 0.0])  # computed: fixed jaw 80 mm below the table plane


@pytest.fixture(scope="module")
def cage_config(cage_yaml):
    return CageConfig.from_yaml(cage_yaml)


@pytest.fixture(scope="module")
def one_arm(so101_xml, cage_config):
    return CageChecker(load_arm(so101_xml), cage_config)


@pytest.fixture(scope="module")
def two_arms(so101_xml, cage_config):
    return CageChecker(bimanual_model(so101_xml, (0.0, -0.4, 0.0)), cage_config)


def _pan(rad: float) -> np.ndarray:
    """+pan on the left arm and -pan on the right swing the grippers together (computed)."""
    q = np.zeros(12)
    q[0], q[6] = rad, -rad
    return q


def test_slow_band_is_twice_the_threshold_and_jaw_band_stays_open(cage_config):
    assert cage_config.slow_m("table_link") == pytest.approx(2 * cage_config.table_link_hold_m)
    assert cage_config.slow_m("table_jaw") > cage_config.hold_m("table_jaw")


def test_gripper_gripper_uses_inter_arm_rule_until_demos_are_measured(cage_config):
    assert cage_config.gripper_gripper_min_observed_m is None
    assert cage_config.hold_m("gripper_gripper") == cage_config.inter_arm_hold_m
    margin, floor = cage_config.gripper_gripper_demo_margin_m, cage_config.gripper_gripper_floor_m
    measured = cage_config.model_copy(update={"gripper_gripper_min_observed_m": 4 * margin})
    assert measured.hold_m("gripper_gripper") == pytest.approx(3 * margin)
    tight = cage_config.model_copy(update={"gripper_gripper_min_observed_m": margin + floor / 2})
    assert tight.hold_m("gripper_gripper") == floor


def test_model_zero_pose_is_ok(one_arm):
    result = one_arm.check(np.zeros(6))
    assert (result.response, result.violations) == ("OK", [])
    assert set(result.min_distance_m) == {"table_link", "table_jaw"}


def test_link_inside_the_slow_band_is_slow_not_hold(one_arm, cage_config):
    q = np.radians([0.0, 20.0, 60.0, -60.0, 0.0, 0.0])  # computed: link 24.5 mm, jaw 11.4 mm up
    result = one_arm.check(q)
    assert (result.response, result.violations) == ("SLOW", [])
    distance = result.min_distance_m["table_link"]
    assert cage_config.hold_m("table_link") <= distance < cage_config.slow_m("table_link")


def test_gripper_driven_into_the_table_is_hold(one_arm):
    result = one_arm.check(DIVE)
    assert result.response == "HOLD"
    assert "table_jaw:fixed_jaw_box1|table" in result.violations
    assert result.min_distance_m["table_jaw"] < 0


def test_every_check_recomputes_the_kinematics(one_arm):
    assert one_arm.check(DIVE).response == "HOLD"
    assert one_arm.check(np.zeros(6)).response == "OK"


def test_wrong_qpos_length_is_rejected(one_arm):
    with pytest.raises(ValueError, match="qpos shape"):
        one_arm.check(np.zeros(12))


def test_two_arms_add_the_inter_arm_classes(two_arms):
    assert two_arms.classes == ("table_link", "table_jaw", "inter_arm", "gripper_gripper")
    assert two_arms.check(np.zeros(12)).response == "OK"


def test_arms_swung_together_go_slow_then_hold(two_arms, cage_config):
    slow = two_arms.check(_pan(0.45))  # computed: 56 mm between the arms
    assert (slow.response, slow.violations) == ("SLOW", [])
    hold = two_arms.check(_pan(0.60))  # computed: the fixed jaws interpenetrate
    assert hold.response == "HOLD"
    assert any(v.startswith("gripper_gripper:") for v in hold.violations)
    assert hold.min_distance_m["gripper_gripper"] < cage_config.hold_m("gripper_gripper")


@pytest.mark.parametrize(
    ("offset", "yaw"), [((0.0, -0.4, 0.0), 0.0), ((0.03, -0.38, 0.0), np.pi / 5)]
)
def test_sphere_prefilter_matches_all_pairs_at_seeded_and_boundary_poses(
    so101_xml, cage_config, offset, yaw
):
    model = bimanual_model(so101_xml, offset, yaw)
    reference = CageChecker(model, cage_config, prefilter=False)
    filtered = CageChecker(model, cage_config, prefilter=True)
    rng = np.random.default_rng(20261110)
    poses = list(rng.uniform(model.jnt_range[:, 0], model.jnt_range[:, 1], (1000, model.nq)))
    if yaw == 0:
        # Bracket and bisect the jaw HOLD threshold and first contact. Include both sides.
        for threshold in (cage_config.hold_m("gripper_gripper"), 0.0):
            lo, hi = 0.45, 0.70

            def clearance(angle):
                return reference.check(_pan(angle)).min_distance_m["gripper_gripper"]

            assert clearance(lo) > threshold >= clearance(hi)
            for _ in range(32):
                mid = (lo + hi) / 2
                if clearance(mid) > threshold:
                    lo = mid
                else:
                    hi = mid
            poses.extend((_pan(lo), _pan(hi)))
    for q in poses:
        assert filtered.check(q) == reference.check(q)


def test_prefilter_reduces_distance_calls_and_preserves_plane_pairs(
    so101_xml, cage_config, monkeypatch
):
    import mujoco

    model = bimanual_model(so101_xml, (0.0, -0.4, 0.0))
    checker = CageChecker(model, cage_config)
    original = mujoco.mj_geomDistance
    calls = []

    def observed(m, d, a, b, distmax, segment):
        calls.append((a, b))
        return original(m, d, a, b, distmax, segment)

    monkeypatch.setattr(mujoco, "mj_geomDistance", observed)
    checker.check(np.zeros(model.nq))
    all_pairs = [(a, b) for _, a, b in checker._pairs]
    assert 0 < len(calls) < len(all_pairs)
    assert all(pair in calls for pair in all_pairs if checker.table_id in pair)
