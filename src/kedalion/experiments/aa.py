"""A/A noise floor (appendix Table 7b): one checkpoint, aliases AA_1 / AA_2, same IC list.

Rule (design 3.7, Table 7b, master prompt section 7.4): the observed |k1/n - k2/n| is compared with
the exact binomial band at the pooled A/A rate. Beyond the band is setup drift, not policy merit.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal

from pydantic import BaseModel, ConfigDict

from kedalion.experiments.spec import Identifier
from kedalion.stats import aa_band, mcnemar_exact_p


class AAFloor(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    aa_floor_id: Identifier
    n_pairs: int
    k_aa1: int
    k_aa2: int
    delta_abs: float
    pooled_rate: float
    quantile: float
    band: float
    discordant_aa1_only: int
    discordant_aa2_only: int
    mcnemar_p: float
    status: Literal["WITHIN_BAND", "SETUP_DRIFT"]


def compute_aa_floor(
    aa_floor_id: str, outcomes: Mapping[str, tuple[bool, bool]], quantile: float
) -> AAFloor:
    """outcomes maps IC id -> (AA_1 success, AA_2 success); each IC was run once per alias."""
    n = len(outcomes)
    if n == 0:
        raise ValueError("an A/A block needs at least one paired IC")
    k1 = sum(1 for first, _ in outcomes.values() if first)
    k2 = sum(1 for _, second in outcomes.values() if second)
    b = sum(1 for first, second in outcomes.values() if first and not second)
    c = sum(1 for first, second in outcomes.values() if second and not first)
    pooled = (k1 + k2) / (2 * n)
    band = aa_band(pooled, n, quantile)
    gap = abs(k1 - k2)
    return AAFloor(
        aa_floor_id=aa_floor_id,
        n_pairs=n,
        k_aa1=k1,
        k_aa2=k2,
        delta_abs=gap / n,
        pooled_rate=pooled,
        quantile=quantile,
        band=band,
        discordant_aa1_only=b,
        discordant_aa2_only=c,
        mcnemar_p=mcnemar_exact_p(b, c),
        status="WITHIN_BAND" if gap <= round(band * n) else "SETUP_DRIFT",
    )
