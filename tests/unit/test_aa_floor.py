import pytest

from kedalion.experiments.aa import compute_aa_floor
from kedalion.stats import aa_band


def _outcomes(pairs: list[tuple[bool, bool]]) -> dict[str, tuple[bool, bool]]:
    return {f"ic-{i:02d}": pair for i, pair in enumerate(pairs)}


def test_stable_block_is_within_band() -> None:
    # AA_1 16/20, AA_2 15/20: |delta| = 5 pp, pooled 0.775.
    pairs = [(True, True)] * 14 + [(True, False)] * 2 + [(False, True)] * 1 + [(False, False)] * 3
    floor = compute_aa_floor("aa-1", _outcomes(pairs), quantile=0.95)
    assert (floor.n_pairs, floor.k_aa1, floor.k_aa2) == (20, 16, 15)
    assert floor.delta_abs == pytest.approx(0.05)
    assert floor.pooled_rate == pytest.approx(0.775)
    assert floor.band == aa_band(0.775, 20, 0.95)
    assert (floor.discordant_aa1_only, floor.discordant_aa2_only) == (2, 1)
    assert floor.mcnemar_p == 1.0
    assert floor.status == "WITHIN_BAND"


def test_drifting_block_is_setup_drift() -> None:
    # AA_1 20/20, AA_2 10/20: |delta| = 50 pp, far beyond the band at pooled 0.75.
    pairs = [(True, True)] * 10 + [(True, False)] * 10
    floor = compute_aa_floor("aa-2", _outcomes(pairs), quantile=0.95)
    assert floor.delta_abs == pytest.approx(0.5)
    assert floor.band < 0.5
    assert floor.mcnemar_p == pytest.approx(2 / 1024)
    assert floor.status == "SETUP_DRIFT"


def test_gap_equal_to_band_is_within_band_one_more_is_drift() -> None:
    # Pooled 0.775 at n = 20 has a 25 pp band; 18/20 vs 13/20 is exactly 25 pp -> within.
    equal = [(True, True)] * 13 + [(True, False)] * 5 + [(False, False)] * 2
    floor = compute_aa_floor("aa-3", _outcomes(equal), quantile=0.95)
    assert (floor.k_aa1, floor.k_aa2) == (18, 13)
    assert floor.band == pytest.approx(0.25)
    assert floor.delta_abs == pytest.approx(0.25)
    assert floor.status == "WITHIN_BAND"
    # Pooled 0.8 at n = 20 (Table 7b: 25 pp); 19/20 vs 13/20 is 30 pp -> drift.
    beyond = [(True, True)] * 13 + [(True, False)] * 6 + [(False, False)] * 1
    floor = compute_aa_floor("aa-4", _outcomes(beyond), quantile=0.95)
    assert floor.pooled_rate == pytest.approx(0.8)
    assert floor.band == pytest.approx(0.25)
    assert floor.status == "SETUP_DRIFT"


def test_empty_block_is_rejected() -> None:
    with pytest.raises(ValueError, match="at least one paired IC"):
        compute_aa_floor("aa-5", {}, quantile=0.95)
