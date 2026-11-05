"""Every planted post-session regression MUST produce its named verdict and driving finding."""

from pathlib import Path

import pytest

from kedalion.gates.gate2_thresholds import Gate2Thresholds
from kedalion.gates.planted_gate2 import (
    POST_SESSION_PLANTED,
    Planted,
    build_post_session_bundle,
)
from kedalion.gates.post_session import evaluate_post_session
from kedalion.gates.verdicts import Gate2Verdict

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "gates" / "promotion.yaml"
THRESHOLDS = Gate2Thresholds.from_yaml(CONFIG)


@pytest.mark.parametrize("planted", POST_SESSION_PLANTED, ids=lambda p: p.name)
def test_planted_regression_flips_the_clean_control(tmp_path: Path, planted: Planted) -> None:
    bundle = build_post_session_bundle(tmp_path, THRESHOLDS, planted)
    result = evaluate_post_session(bundle, THRESHOLDS)
    assert (result.verdict, result.driving_finding) == (
        planted.expected_verdict,
        planted.expected_finding,
    )


def test_registry_never_expects_proven() -> None:
    assert all(p.expected_verdict is not Gate2Verdict.PROVEN for p in POST_SESSION_PLANTED)
    assert len({p.name for p in POST_SESSION_PLANTED}) == len(POST_SESSION_PLANTED)


def test_setup_drift_keeps_the_measurements(tmp_path: Path) -> None:
    drift = next(p for p in POST_SESSION_PLANTED if p.name == "aa_setup_drift")
    result = evaluate_post_session(
        build_post_session_bundle(tmp_path, THRESHOLDS, drift), THRESHOLDS
    )
    assert result.measurements["aa_floor"]["delta_abs"] == 0.5
