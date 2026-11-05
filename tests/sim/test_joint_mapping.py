"""LeRobot degrees -> model radians, per physical unit (appendix Table 9). Sim-only."""

import math

import numpy as np
import pytest

from kedalion.sim.model import (
    MOTORS,
    BodyJointMap,
    GripperMap,
    JointMapping,
    MappingNotIdentified,
    UnitMap,
    lerobot_to_model,
    load_arm,
    load_unit_maps,
)

IDENTITY = BodyJointMap(scale=1.0, offset_rad=0.0)
JAW = GripperMap(model_rad_at_0=-0.2, model_rad_at_100=1.8)  # test endpoints, not a measurement


def _unit(**joints) -> UnitMap:
    fields = dict.fromkeys(MOTORS[:-1], IDENTITY) | {"gripper": JAW} | joints
    return UnitMap(status="identity-assumption", **fields)


def _frame(prefix: str = "", **values: float) -> dict[str, float]:
    return {f"{prefix}{m}.pos": values.get(m, 0.0) for m in MOTORS}


def test_identity_assumption_is_deg2rad():
    frame = _frame(shoulder_pan=90.0, shoulder_lift=-45.0)
    q = lerobot_to_model(frame, JointMapping.single(_unit()))
    np.testing.assert_allclose(q, [math.pi / 2, -math.pi / 4, 0.0, 0.0, 0.0, -0.2])


def test_scale_and_offset_apply_per_joint():
    unit = _unit(elbow_flex=BodyJointMap(scale=-1.0, offset_rad=0.1))
    q = lerobot_to_model(_frame(elbow_flex=30.0), JointMapping.single(unit))
    assert q[2] == pytest.approx(-math.pi / 6 + 0.1)


def test_gripper_is_affine_between_its_two_endpoints():
    mapping = JointMapping.single(_unit())
    jaw = [lerobot_to_model(_frame(gripper=v), mapping)[5] for v in (0.0, 50.0, 100.0)]
    assert jaw == pytest.approx([-0.2, 0.8, 1.8])


def test_bimanual_order_is_left_then_right():
    mapping = JointMapping.bimanual(_unit(), _unit())
    frame = _frame("left_", shoulder_pan=10.0) | _frame("right_", shoulder_pan=-10.0)
    q = lerobot_to_model(frame, mapping)
    assert q.shape == (12,)
    assert (q[0], q[6]) == pytest.approx((math.radians(10.0), math.radians(-10.0)))
    assert mapping.lerobot_keys()[6] == "right_shoulder_pan.pos"
    assert mapping.status() == {"left": "identity-assumption", "right": "identity-assumption"}


def test_missing_key_is_an_error():
    with pytest.raises(KeyError, match="right_shoulder_pan.pos"):
        lerobot_to_model(_frame("left_"), JointMapping.bimanual(_unit(), _unit()))


def test_tbd_gripper_map_refuses_to_guess():
    unit = _unit(gripper=GripperMap(model_rad_at_0="TBD-measure", model_rad_at_100="TBD-measure"))
    with pytest.raises(MappingNotIdentified, match="gripper"):
        lerobot_to_model(_frame(), JointMapping.single(unit))


def test_committed_map_is_the_labelled_assumption_bounded_by_the_model(mapping_yaml, so101_xml):
    units = load_unit_maps(mapping_yaml)
    assert set(units) == {"left", "right"}
    assert {u.status for u in units.values()} == {"identity-assumption"}
    gripper_range = load_arm(so101_xml).jnt_range[MOTORS.index("gripper")]
    for unit in units.values():
        jaw = (unit.gripper.model_rad_at_0, unit.gripper.model_rad_at_100)
        assert jaw == pytest.approx(tuple(gripper_range), abs=1e-6)
