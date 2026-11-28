"""Test a native free object and pinned jaw geometry under controlled contact interventions."""

import numpy as np
import pytest


def make_scene(xml, mass=0.12):
    from kedalion.sim.jaw_object_support import JawObjectPlant

    return JawObjectPlant(xml, angle=0.55, diameter=0.058, mass=mass)


@pytest.mark.parametrize("mass", [0.12, 0.15])
def test_no_jaws_follows_native_discrete_free_fall_and_zero_gravity_is_stationary(so101_xml, mass):
    scene = make_scene(so101_xml, mass)
    x = np.array([0.0, 0.0, 1.0])
    g = np.array([0.0, 0.0, -9.81])
    for gravity in (g, np.zeros(3)):
        trace = scene.rollout(x, gravity, "neither", friction="native", steps=12)
        t = np.arange(1, 13)[:, None]
        dt = scene.model.opt.timestep
        np.testing.assert_allclose(trace["velocity_after"], t * dt * gravity, atol=2e-14)
        np.testing.assert_allclose(
            trace["center_after"], x + gravity * dt**2 * t * (t + 1) / 2, atol=2e-14
        )
        assert not trace["contact_counts"].any()
        assert not trace["force_world"].any()
        np.testing.assert_allclose(trace["time_after"], t.ravel() * dt)
        assert not trace["enabled"].any()


def test_initial_contact_geometry_is_the_intact_arms_and_rollouts_reset(so101_xml):
    from kedalion.sim.jaw_gauge import GaugeModel

    intact = GaugeModel(so101_xml, diameter_m=0.058)
    geo = intact.tip_geometry(0.55)
    center = (geo["moving_centers_m"][0] + geo["fixed_centers_m"][0]) / 2
    distances = intact.probe_gauge(0.55, center)
    scene = make_scene(so101_xml)
    gathered = scene.initial_distances(center)
    for arm in ("fixed", "moving"):
        assert [d["name"] for d in gathered[arm]] == [d["name"] for d in distances[arm]]
        np.testing.assert_allclose(
            [d["distance_m"] for d in gathered[arm]],
            [d["distance_m"] for d in distances[arm]],
            atol=2e-12,
            rtol=0,
        )
    g = np.array([0, 0, -9.81])
    a = scene.rollout(center, g, "both", friction="native", steps=20)
    b = scene.rollout(center, g, "release_halfway", friction="native", steps=20)
    c = scene.rollout(center, g, "both", friction="native", steps=20)
    for name in a:
        np.testing.assert_array_equal(a[name], c[name])
        np.testing.assert_array_equal(a[name][:10], b[name][:10])
    assert b["enabled"][:10].all() and not b["enabled"][10:].any()
    assert not b["contact_counts"][10:].any()
    assert a["loaded_contact_counts"].sum() > 0
    dv = a["velocity_after"] - a["velocity_before"]
    impulse = scene.model.opt.timestep * (scene.mass * g + a["force_world"].sum(axis=1))
    np.testing.assert_allclose(scene.mass * dv, impulse, rtol=2e-10, atol=2e-12)


def test_mask_and_friction_do_not_carry_between_trials(so101_xml):
    from kedalion.sim.jaw_gauge import GaugeModel

    scene = make_scene(so101_xml)
    other = GaugeModel(so101_xml, diameter_m=0.058)
    center = other.tip_geometry(0.55)["moving_centers_m"][0]
    for side, inactive in [("fixed", 1), ("moving", 0)]:
        trace = scene.rollout(center, np.zeros(3), side, friction="zero_setting", steps=4)
        assert not trace["enabled"][:, inactive].any()
        assert not trace["contact_counts"][:, inactive].any()
    native = scene.rollout(center, np.zeros(3), "both", friction="native", steps=4)
    assert native["enabled"].all()
    assert native["effective_friction_max"].max() > 0


@pytest.mark.parametrize(
    "placement,gravity,mask,friction,steps",
    [
        ([np.nan, 0, 0], [0, 0, 0], "both", "native", 10),
        ([0, 0, 0], [0, 0, np.inf], "both", "native", 10),
        ([0, 0, 0], [0, 0, 0], "guess", "native", 10),
        ([0, 0, 0], [0, 0, 0], "both", "estimate", 10),
        ([0, 0, 0], [0, 0, 0], "release_halfway", "native", 3),
    ],
)
def test_invalid_trial_inputs_refuse(so101_xml, placement, gravity, mask, friction, steps):
    scene = make_scene(so101_xml)
    with pytest.raises(ValueError):
        scene.rollout(placement, gravity, mask, friction=friction, steps=steps)


def test_report_distinguishes_any_touch_loaded_bilateral_support_and_later_motion():
    from kedalion.sim.jaw_object_support import summarize_support

    counts = np.array([[1, 1], [1, 1], [1, 1], [1, 0], [0, 0]])
    loaded = np.array([[1, 0], [1, 1], [1, 1], [1, 0], [0, 0]])
    pos = np.array(
        [[0.0, 0.0, 0.0], [0.0, 0.0, 0.0], [0.0, 0.0, 0.0], [0.0, 0.0, -0.1], [0.0, 0.0, -0.3]]
    )
    trace = {
        "contact_counts": counts,
        "loaded_contact_counts": loaded,
        "center_after": pos,
        "force_world": np.zeros((5, 2, 3)),
        "normal_force": np.ones((5, 2)),
        "velocity_before": np.zeros((5, 3)),
        "velocity_after": np.zeros((5, 3)),
    }
    row = summarize_support(trace, np.zeros(3), np.array([0, 0, -10.0]), mass=1.0, dt=0.1)
    assert row["bilateral_contact_ticks"] == 3 and row["bilateral_loaded_ticks"] == 2
    assert row["first_bilateral_loaded_step"] == 2 and row["last_bilateral_loaded_step"] == 3
    assert row["longest_bilateral_loaded_ticks"] == 2
    assert row["displacement_after_last_bilateral_m"] == pytest.approx(0.3)
    assert row["along_gravity_m"] == pytest.approx(0.3)
    assert row["final_displacement_m"] == pytest.approx(0.3)
    trace["loaded_contact_counts"] = np.zeros_like(loaded)
    row = summarize_support(trace, np.zeros(3), np.zeros(3), mass=1.0, dt=0.1)
    assert row["displacement_after_last_bilateral_m"] is None
    assert row["along_gravity_m"] is None
    trace["loaded_contact_counts"][4] = [2, 2]
    with pytest.raises(ValueError):
        summarize_support(trace, np.zeros(3), np.zeros(3), mass=1.0, dt=0.1)
