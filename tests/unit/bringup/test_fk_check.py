from pathlib import Path

import mujoco
import numpy as np
import pytest

from kedalion.bringup.fk_check import gripper_points, max_residual_mm

XML = Path(__file__).resolve().parents[3] / "third_party/menagerie/robotstudio_so101/so101.xml"


def test_fk_matches_the_recorded_sim_vectors():
    model = mujoco.MjModel.from_xml_path(str(XML))
    zero, bent = gripper_points(model, [[0.0] * 6, [0.0, -1.0, 1.0, 0.0, 0.0, 0.0]])
    assert np.allclose(zero, [0.391361, -0.000979, 0.246345], atol=1e-6)
    assert np.allclose(bent, [0.283766, -0.000979, 0.218158], atol=1e-6)


def test_max_residual_mm():
    fk = [np.array([0.0, 0.0, 0.0]), np.array([0.1, 0.0, 0.0])]
    assert max_residual_mm(fk, [[0.0, 0.0, 0.003], [0.1, 0.012, 0.0]]) == pytest.approx(12.0)
    with pytest.raises(ValueError):
        max_residual_mm(fk, [[0.0, 0.0, 0.0]])


def test_cage_acceptance_writes_residuals_and_engine_in_one_report(tmp_path, monkeypatch, capsys):
    import csv
    import json

    from kedalion.bringup import fk_check, joint_map
    from kedalion.sim.engine import engine_record
    from kedalion.sim.hygiene import ModelSettings
    from kedalion.sim.model import MOTORS

    # Focus on the fresh pose calculation. Unit-map evidence is checked by its own tests.
    seen = []
    monkeypatch.setattr(
        joint_map, "require_identified_unit", lambda root, side, unit: seen.append(side)
    )
    paths = {}
    for side, mm in (("left", 3), ("right", 7)):
        path = tmp_path / (side + ".csv")
        paths[side] = path
        with path.open("w", newline="") as out:
            writer = csv.writer(out)
            writer.writerow([*(m + ".pos" for m in MOTORS), "x_m", "y_m", "z_m"])
            for pan in (-30, 0, 30):
                degrees = [pan, 0, 0, 0, 0, 0]
                (xyz,) = gripper_points(
                    mujoco.MjModel.from_xml_path(str(XML)), [np.deg2rad(degrees)]
                )
                writer.writerow([*degrees, *(xyz + [0, 0, mm / 1000])])
    assert fk_check.main(["--left", str(paths["left"]), "--right", str(paths["right"])]) == 0
    report = json.loads(capsys.readouterr().out)
    assert seen == ["left", "right"]
    assert report["engine"] == engine_record()
    settings = ModelSettings.from_yaml("configs/sim/cage.yaml")
    assert report["xml_sha256"] == settings.xml_sha256
    assert report["per_unit_max_mm"] == pytest.approx({"left": 3, "right": 7})
    assert report["max_residual_mm"] == pytest.approx(7)


def test_cage_handoff_seals_the_same_report_as_the_recorded_residual():
    repo = XML.parents[3]
    for name in ("docs/plans/IMPLEMENTATION_NOTES.md", "docs/protocols/commissioning.md"):
        text = (repo / name).read_text()
        assert (
            "kedalion.bringup.fk_check --left poses_left.csv --right poses_right.csv"
            " > cage_acceptance.json" in text
        )
        assert "--attach cage_acceptance.json" in text
        assert "json.load(open('cage_acceptance.json'))['max_residual_mm']" in text
