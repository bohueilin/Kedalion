"""Clopper-Pearson intervals and the one-sided LCB rules of appendix Table 7b."""

from statistics import NormalDist

import pytest

from kedalion.stats import clopper_pearson, wilson_interval

Z_ONE_SIDED_95 = NormalDist().inv_cdf(0.95)  # one-sided 95 % LCB = lower end of a two-sided 90 %


def test_cp_8_of_10_matches_table_7b() -> None:
    lo, hi = clopper_pearson(8, 10)
    assert (round(lo, 3), round(hi, 3)) == (0.444, 0.975)
    assert lo == pytest.approx(0.443905, abs=1e-6)
    assert hi == pytest.approx(0.974789, abs=1e-6)


def test_cp_10_of_10_lower_bound_matches_table_7b() -> None:
    lo, hi = clopper_pearson(10, 10)
    assert round(lo, 3) == 0.692
    assert lo == pytest.approx(0.025 ** (1 / 10), abs=1e-12)
    assert hi == 1.0


def test_cp_zero_successes_has_zero_lower_bound() -> None:
    assert clopper_pearson(0, 10)[0] == 0.0


# Table 7b: "LCB >= 50% needs 9/10, 15/20, 20/30, 32/50 (Clopper-Pearson) or 8/10, 14/20, 20/30,
# 31/50 (Wilson); LCB >= 70% needs 10/10, 18/20, 26/30, 41/50 (CP); LCB >= 80% ... needs 20/20 (CP)
# or 19/20 (Wilson), 28/30, 45/50."
CP_RULES = [
    (0.5, [(9, 10), (15, 20), (20, 30), (32, 50)]),
    (0.7, [(10, 10), (18, 20), (26, 30), (41, 50)]),
    (0.8, [(20, 20), (28, 30), (45, 50)]),
]
WILSON_RULES = [
    (0.5, [(8, 10), (14, 20), (20, 30), (31, 50)]),
    (0.8, [(19, 20), (28, 30), (45, 50)]),
]


@pytest.mark.parametrize(("bound", "rules"), CP_RULES)
def test_cp_one_sided_lcb_rules(bound: float, rules: list[tuple[int, int]]) -> None:
    for k_min, n in rules:
        assert clopper_pearson(k_min, n, alpha=0.10)[0] >= bound
        assert clopper_pearson(k_min - 1, n, alpha=0.10)[0] < bound


@pytest.mark.parametrize(("bound", "rules"), WILSON_RULES)
def test_wilson_one_sided_lcb_rules(bound: float, rules: list[tuple[int, int]]) -> None:
    for k_min, n in rules:
        assert wilson_interval(k_min, n, z=Z_ONE_SIDED_95)[0] >= bound
        assert wilson_interval(k_min - 1, n, z=Z_ONE_SIDED_95)[0] < bound


def test_lcb_80_unreachable_at_n_10() -> None:
    # Table 7b: "10/10 -> 74.1% CP / 78.7% Wilson".
    assert round(clopper_pearson(10, 10, alpha=0.10)[0], 3) == 0.741
    assert round(wilson_interval(10, 10, z=Z_ONE_SIDED_95)[0], 3) == 0.787


@pytest.mark.parametrize("alpha", [0.0, 1.0, -0.1])
def test_cp_rejects_bad_alpha(alpha: float) -> None:
    with pytest.raises(ValueError, match="alpha"):
        clopper_pearson(5, 10, alpha=alpha)
