import numpy as np
import pytest

from kedalion.bringup.motion_sensitivity import score_history_intervention


def fixture():
    ids = np.array([(e, t) for e in (8, 9, 10, 11) for t in range(5)], np.int64)
    old = np.zeros((20, 6), np.float32)
    x = old.reshape(4, 5, 6)
    x[:, 1, :3] = 1
    x[:, 2, 3:] = -2
    original = np.arange(20, dtype=np.float32)[:, None] * np.ones((1, 12), np.float32)
    true = np.broadcast_to(original[:, None], (20, 4, 12)).copy()
    alt = true.copy()
    for j, axis in enumerate((0, 1, 2, 6, 7, 8)):
        alt[:, :, axis] += 2 * old[:, j, None]
    return ids, original, old, true, alt, [4, 5]


def test_signed_effects_sizes_and_original_horizon_labels():
    r = score_history_intervention(*fixture())
    left, right = (r["population"][0][a] for a in ("left", "right"))
    assert left["opening"]["frames"] == 4
    assert left["opening"]["output_change_mae_deg"] == 0
    assert left["opening"]["slope_along_previous"] is None
    assert left["moving"]["frames"] == 8
    assert left["stationary_after_opening"]["frames"] == 8
    assert left["arm_moving"]["output_change_mae_deg"] == 2
    assert right["arm_moving"]["output_change_mae_deg"] == 4
    assert right["arm_moving"]["changed_coordinates"] == 12
    assert right["arm_moving"]["slope_along_previous"] == 2
    assert right["arm_moving"]["label_mae_change_deg"] == 4
    assert r["population"][2]["left"]["all"]["true_label_mae_deg"] == 2
    assert r["population"][3]["right"]["arm_moving"]["frames"] == 0
    assert r["population"][3]["right"]["arm_moving"]["altered_label_mae_deg"] is None
    assert r["by_group"]["5"][0]["left"]["all"]["frames"] == 10


@pytest.mark.parametrize("case", ["pointer", "opening", "dtype", "shape", "nonfinite"])
def test_refuses_invalid_trajectory_or_intervention(case):
    fields = list(fixture())
    if case == "pointer":
        fields[0][7, 0] = 0
    if case == "opening":
        fields[2][5, 0] = 12
    if case == "dtype":
        fields[2] = fields[2].astype(np.float64)
    if case == "shape":
        fields[4] = fields[4][:-1]
    if case == "nonfinite":
        fields[3][0, 0, 0] = np.nan
    with pytest.raises(ValueError):
        score_history_intervention(*fields)
