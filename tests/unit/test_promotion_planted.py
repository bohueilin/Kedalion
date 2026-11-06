"""Every planted promotion regression MUST produce its named verdict and driving finding."""

from pathlib import Path

import pytest

from kedalion.gates.gate2_thresholds import Gate2Thresholds
from kedalion.gates.planted_gate2 import (
    PROMOTION_PLANTED,
    Planted,
    build_promotion_bundle,
)
from kedalion.gates.promotion import evaluate_promotion
from kedalion.gates.verdicts import Gate2Verdict

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "gates" / "promotion.yaml"
THRESHOLDS = Gate2Thresholds.from_yaml(CONFIG)


@pytest.mark.parametrize("planted", PROMOTION_PLANTED, ids=lambda p: p.name)
@pytest.mark.parametrize("version", [1, 2, 3])
def test_planted_regression_flips_the_clean_control(
    tmp_path: Path, planted: Planted, version: int
) -> None:
    thresholds = THRESHOLDS.model_copy(update={"gate_thresholds_version": version})
    result = evaluate_promotion(build_promotion_bundle(tmp_path, thresholds, planted), thresholds)
    assert (result.verdict, result.driving_finding) == (
        planted.expected_verdict,
        planted.expected_finding,
    )


def test_registry_never_expects_proven() -> None:
    assert all(p.expected_verdict is not Gate2Verdict.PROVEN for p in PROMOTION_PLANTED)
    assert len({p.name for p in PROMOTION_PLANTED}) == len(PROMOTION_PLANTED)
