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
