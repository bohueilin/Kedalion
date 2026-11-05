"""Exact McNemar against appendix Table 7b ("6-0, p = 0.031" and "8-1 (p = 0.039)")."""

import pytest

from kedalion.stats import mcnemar_exact_p


def test_six_to_zero_matches_table_7b() -> None:
    p = mcnemar_exact_p(6, 0)
    assert p == 2 / 64
    assert round(p, 3) == 0.031


def test_eight_to_one_matches_table_7b() -> None:
    p = mcnemar_exact_p(8, 1)
    assert p == 20 / 512
    assert round(p, 3) == 0.039


def test_symmetric_in_b_and_c() -> None:
    assert mcnemar_exact_p(1, 8) == mcnemar_exact_p(8, 1)


def test_no_discordant_pairs_gives_one() -> None:
    assert mcnemar_exact_p(0, 0) == 1.0


def test_balanced_discordance_is_capped_at_one() -> None:
    assert mcnemar_exact_p(3, 3) == 1.0


def test_rejects_negative_counts() -> None:
    with pytest.raises(ValueError, match=">= 0"):
        mcnemar_exact_p(-1, 2)
