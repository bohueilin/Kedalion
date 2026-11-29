import math

import mujoco
import numpy as np
import pytest


def test_a_planar_offset_and_yaw_rotate_about_the_existing_right_base():
    from kedalion.sim.preposition_registration import placements, shifted_points

    q = np.array([[1.0, -0.4, 0.3], [0.0, -0.4, 0.8]])
    out = shifted_points(q, [0, -0.4], [0.015, 0], math.pi / 2)
    np.testing.assert_allclose(out, [[0.015, 0.6, 0.3], [0.015, -0.4, 0.8]], atol=1e-14)
    grid = placements(0.015, math.radians(2))
    assert len(grid) == 27 and len({x[0] for x in grid}) == 27
    assert sum(math.hypot(dx, dy) == 0 for _, dx, dy, _ in grid) == 3


def test_shape_radius_excludes_the_world_mount_offset_and_includes_tool_geometry():
    from kedalion.sim.preposition_registration import root_radii

    xml = (
        '<mujoco><worldbody><body name="right_base" pos="0 -4 0"><body pos=".2 0 0">'
        '<joint/><geom name="tip" type="sphere" pos=".3 0 0" size=".01"/></body></body>'
        '<body name="left_base"><geom name="other" size=".01"/></body></worldbody></mujoco>'
    )
    m = mujoco.MjModel.from_xml_string(xml)
    tip = m.geom("tip").id
    rs = root_radii(m, "right_base", [tip])
    assert 0.51 <= rs[tip] < 0.52
    with pytest.raises(ValueError):
        root_radii(m, "right_base", [m.geom("other").id])


def test_yaw_chord_translation_and_unresolved_table_are_treated_separately():
    from kedalion.sim.preposition_registration import coverage_budget

    margins = {"table_link": 0.02, "table_jaw": 0.08, "inter_arm": 0.03, "gripper_gripper": 0.05}
    radius = {"inter_arm": 0.4, "gripper_gripper": 0.5}
    info = coverage_budget(margins, radius, 0.01, math.radians(1))
    assert info["covered"] and info["pure_translation_m"] == pytest.approx(0.03)
    assert info["pure_yaw_rad"] == pytest.approx(2 * math.asin(0.03 / 0.8))
    assert not coverage_budget(margins, radius, 0.03, 0.0)["covered"]
    assert not coverage_budget(margins, radius, 0.0, math.radians(10))["covered"]
    missing = coverage_budget({**margins, "table_link": -0.0002}, radius, 0.0, 0.0)
    assert (
        not missing["covered"]
        and missing["pure_translation_m"] is None
        and missing["pure_yaw_rad"] is None
    )
    with pytest.raises(ValueError):
        coverage_budget(margins, radius, -0.001, 0)
