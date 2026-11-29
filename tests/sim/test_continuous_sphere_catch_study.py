import numpy as np
import pytest

from kedalion.sim import continuous_sphere_catch_study as study
from kedalion.sim import custody_seating_observer as obs


def planted():
    n = 600
    dt = 0.005
    t = np.arange(1, n + 1) * 5000000
    xyz = np.zeros((n, 7))
    xyz[:, 3] = 1.0
    v = np.zeros((n, 6))
    loads = np.zeros((n, 4))
    loads[:100, :2] = 1
    loads[50:200, 2:] = 1
    up = np.stack((loads[:, :2].sum(axis=1), loads[:, 2:].sum(axis=1)), axis=1)
    f = np.zeros((n, 2))
    f[200:, 0] = 1
    xyz[200:, 2] = study.D / 2
    a = np.full(n, np.deg2rad(-7.5))
    a[300:] = np.deg2rad(7.5)
    xyz[200:, 3] = np.cos(a[200:] / 2)
    xyz[200:, 6] = np.sin(a[200:] / 2)
    raw = dict(
        qpos=xyz,
        qvel=v,
        time_ns=t,
        pad_normal=loads,
        pad_up=up,
        interface_N=f,
        subject=np.zeros(n, dtype=int),
        applied_torque_z_Nm=np.zeros(n),
    )
    ref = {k: x[:200].copy() for k, x in raw.items()}
    ref["pad_normal"][100:] = 0
    ref["pad_up"][100:] = 0
    ref["qpos"][100:, 2] = -1
    return raw, ref, np.zeros(3), 0.0, dt


def test_census_keeps_all_cadences_controls_and_one_original_subject():
    raw, neutral, origin, floor, dt = planted()
    index, readings, arrays = study.interpret("demo", raw, neutral, origin, floor, dt)
    assert index["prefix"] == [obs.WITNESSED, obs.WITNESSED]
    assert len(readings) == 12
    for r in readings:
        assert r["subject"] == "demo"
        assert sum(r["coverage"].values()) == r["samples"]
        assert r["raw"] == [obs.WITNESSED] * 4
        assert r["cumulative"] == [True] * 4
    assert {r["samples"] for r in readings} == {2, 21, 400}
    assert arrays["height_px"].shape == (400,)


def test_refuses_discontinuous_clock_and_mismatched_counterfactual():
    raw, neutral, origin, floor, dt = planted()
    raw["time_ns"][200] = raw["time_ns"][199]
    with pytest.raises(ValueError, match="clock"):
        study.interpret("demo", raw, neutral, origin, floor, dt)
    raw, neutral, origin, floor, dt = planted()
    neutral["qpos"][3, 0] = 1
    with pytest.raises(ValueError, match="shared"):
        study.interpret("demo", raw, neutral, origin, floor, dt)


def test_wrong_source_identity_and_no_partial_publication(tmp_path):
    p = tmp_path / "sources"
    p.mkdir()
    (p / "gauge.json").write_text("{}")
    with pytest.raises(ValueError, match="source"):
        study.generate(p, tmp_path / "run")
    assert not (tmp_path / "run").exists()
