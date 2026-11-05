import json
from pathlib import Path

import pytest

from kedalion.cli import main
from kedalion.gates.gate2_thresholds import Gate2Thresholds
from kedalion.gates.planted_gate2 import (
    POST_SESSION_PLANTED,
    PROMOTION_PLANTED,
    build_post_session_bundle,
    build_promotion_bundle,
)

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "gates" / "promotion.yaml"
THRESHOLDS = Gate2Thresholds.from_yaml(CONFIG)


def _planted(registry: tuple, name: str) -> object:
    return next(p for p in registry if p.name == name)


def _run(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, dict]:
    code = main(["gate", *argv, "--thresholds", str(CONFIG)])
    return code, json.loads(capsys.readouterr().out)


def test_promotion_proven_exits_0(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, verdict = _run(capsys, "promotion", str(build_promotion_bundle(tmp_path, THRESHOLDS)))
    assert (code, verdict["verdict"]) == (0, "PROVEN")


def test_promotion_conditional_still_admits(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    bundle = build_promotion_bundle(
        tmp_path, THRESHOLDS, _planted(PROMOTION_PLANTED, "shadow_divergence")
    )
    code, verdict = _run(capsys, "promotion", str(bundle))
    assert (code, verdict["verdict"]) == (0, "CONDITIONAL")


def test_promotion_not_proven_exits_1(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    bundle = build_promotion_bundle(tmp_path, THRESHOLDS, _planted(PROMOTION_PLANTED, "slow_p99"))
    code, verdict = _run(capsys, "promotion", str(bundle))
    assert (code, verdict["driving_finding"]) == (1, "latency.p99")


def test_post_session_proven_exits_0(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, verdict = _run(
        capsys, "post-session", str(build_post_session_bundle(tmp_path, THRESHOLDS))
    )
    assert (code, verdict["verdict"]) == (0, "PROVEN")


def test_post_session_invalid_exits_1(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    bundle = build_post_session_bundle(
        tmp_path, THRESHOLDS, _planted(POST_SESSION_PLANTED, "aa_setup_drift")
    )
    code, verdict = _run(capsys, "post-session", str(bundle))
    assert (code, verdict["verdict"]) == (1, "INVALID_EVIDENCE")


def test_unreadable_thresholds_exit_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = main(
        [
            "gate",
            "promotion",
            str(tmp_path),
            "--thresholds",
            str(tmp_path / "absent.yaml"),
        ]
    )
    assert code == 2
    assert "unreadable thresholds absent.yaml" in capsys.readouterr().err
