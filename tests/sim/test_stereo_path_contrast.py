import numpy as np
import pytest


def cell(values, available=None, groups=None, directions=None):
    v = np.array(values, dtype=float)
    return dict(
        group=np.array([3, 3] if groups is None else groups),
        direction=np.array([-1, 1] if directions is None else directions),
        ticks=np.arange(v.shape[1]),
        valid=np.ones(v.shape, dtype=bool)
        if available is None
        else np.array(available, dtype=bool),
        value=v,
    )


def test_four_way_contrast_uses_the_same_ids_and_ticks_even_after_episode_reordering():
    from kedalion.sim.stereo_path_contrast import matched_path_contrast

    a = cell([[0, 1, 3], [0, 1, 9]])
    b = cell([[0, 5, 99], [0, 4, 7]], [[1, 1, 0], [1, 1, 1]])
    c = cell([[0, 5, 3], [0, 3, 2]], directions=[1, -1])  # reverse the episode order
    d = cell([[0, 8, 99], [0, 12, 3]], [[0, 1, 0], [0, 1, 1]])
    out = matched_path_contrast({"A": a, "B": b, "C": c, "D": d})
    assert out["attempted"] == 6 and out["common"] == 3
    assert out["available"] == dict(A=6, B=5, C=6, D=3)
    assert out["cell_means"]["C"] == pytest.approx((3 + 5 + 3) / 3)
    assert out["delta"]["total_D_minus_A"] == pytest.approx((7 + 11 - 6) / 3)
    assert out["delta"]["total_D_minus_A"] == pytest.approx(
        out["delta"]["B_minus_A"] + out["delta"]["D_minus_B"]
    )
    assert out["delta"]["total_D_minus_A"] == pytest.approx(
        out["delta"]["C_minus_A"] + out["delta"]["D_minus_C"]
    )
    assert out["by_group"][0]["group"] == 3 and out["by_group"][0]["common"] == 3


@pytest.mark.parametrize(
    "bad",
    ["different_group", "duplicate_twin", "different_tick", "valid_nan", "different_direction"],
)
def test_refuses_an_inconsistent_population_or_missing_measurement_on_supported_tick(bad):
    from kedalion.sim.stereo_path_contrast import matched_path_contrast

    a = cell([[2, 3], [7, 9]])
    other = cell([[2, 3], [7, 9]])
    if bad == "different_group":
        other["group"][:] = 8
    elif bad == "duplicate_twin":
        other["direction"][:] = 1
    elif bad == "different_tick":
        other["ticks"][1] = 2
    elif bad == "valid_nan":
        other["value"][1, 1] = np.nan
    else:
        other["direction"][0] = 0
    with pytest.raises(ValueError):
        matched_path_contrast(dict(A=a, B=a, C=a, D=other))


def test_empty_common_support_reports_population_without_manufacturing_a_metric():
    from kedalion.sim.stereo_path_contrast import matched_path_contrast

    a = cell([[1, 2], [3, 4]])
    b = cell([[np.nan, np.nan], [np.nan, np.nan]], np.zeros((2, 2)))
    out = matched_path_contrast(dict(A=a, B=b, C=a, D=a))
    assert out["common"] == 0 and out["attempted"] == 4 and out["delta"] is None
    assert out["by_group"] == [
        {"group": 3, "attempted": 4, "common": 0, "cell_means": None, "delta": None}
    ]
