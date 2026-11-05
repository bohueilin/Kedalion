import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from kedalion.evidence.bundle import seal_bundle, write_manifest, write_sha256sums
from kedalion.gates.gate2_thresholds import Gate2Thresholds
from kedalion.gates.planted_gate2 import (
    FIXTURE_CHECKPOINT,
    PromotionContent,
    build_promotion_bundle,
    promotion_content,
    write_promotion,
)
from kedalion.gates.promotion import (
    PROMOTION_FILES,
    EnvelopeFrame,
    InjectionRecord,
    PromotionHeader,
    TickRecord,
    _envelope,
    _injections,
    _latency,
    _shadow,
    evaluate_promotion,
)
from kedalion.gates.verdicts import Gate2Verdict, Severity

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "gates" / "promotion.yaml"


@pytest.fixture(scope="module")
def thresholds() -> Gate2Thresholds:
    return Gate2Thresholds.from_yaml(CONFIG)


def test_promotion_fixture_holds_the_four_files(
    tmp_path: Path, thresholds: Gate2Thresholds
) -> None:
    bundle = write_promotion(tmp_path, promotion_content(thresholds))
    names = sorted(path.name for path in bundle.iterdir())
    assert names == ["envelope.jsonl", "injections.jsonl", "promotion.json", "ticks.jsonl"]
    ticks = (bundle / "ticks.jsonl").read_text().splitlines()
    assert len(ticks) == thresholds.promotion.latency.min_ticks


def _records(model: Any, rows: list[dict[str, Any]] | None) -> list[Any]:
    assert rows is not None
    return [model.model_validate_json(json.dumps(row)) for row in rows]


def test_fixture_rows_parse_as_promotion_records(thresholds: Gate2Thresholds) -> None:
    content = promotion_content(thresholds)
    assert sorted(PROMOTION_FILES) == [
        "envelope.jsonl",
        "injections.jsonl",
        "promotion.json",
        "ticks.jsonl",
    ]
    PromotionHeader.model_validate(content.header)
    assert len(_records(TickRecord, content.ticks)) == thresholds.promotion.latency.min_ticks
    assert len(_records(EnvelopeFrame, content.frames)) == 3 * 100
    assert {row.reaction for row in _records(InjectionRecord, content.injections)} >= {"HOLD"}
    with pytest.raises(ValidationError):
        TickRecord.model_validate({"tick": -1, "l_loop_ms": 1.0, "shadow_divergence": False})


def test_latency_and_envelope_checks_name_their_limit(thresholds: Gate2Thresholds) -> None:
    limits = thresholds.promotion
    content = promotion_content(thresholds)
    ticks = _records(TickRecord, content.ticks)
    out: dict[str, Any] = {}
    assert _latency(ticks, limits.latency, out) == []
    assert out["l_loop_p50_ms"] == limits.latency.p50_max_ms / 2
    assert [f.id for f in _latency(ticks[:-1], limits.latency, {})] == ["latency.sample_size"]
    frames = _records(EnvelopeFrame, content.frames)
    assert _envelope(frames, limits.envelope, out) == []
    # max_violating_frames is 0 (Table 8d guard 1): one frame outside the envelope fails.
    hit = [frames[0].model_copy(update={"violations": ("cage",)}), *frames[1:]]
    assert [f.id for f in _envelope(hit, limits.envelope, out)] == ["envelope.violations"]
    assert out["envelope_violations_by_reason"] == {"cage": 1}


def test_injection_and_shadow_checks(thresholds: Gate2Thresholds) -> None:
    limits = thresholds.promotion
    content = promotion_content(thresholds)
    rows = _records(InjectionRecord, content.injections)
    out: dict[str, Any] = {}
    assert _injections(rows, limits.injections, out) == []
    assert out["injections"]["camera_freeze"]["n"] == limits.injections.min_per_class
    missed = [rows[0].model_copy(update={"reaction_tick": None}), *rows[1:]]
    ids = [f.id for f in _injections(missed, limits.injections, {})]
    assert ids == [f"injections.{rows[0].injection_class}.reaction"]
    ticks = _records(TickRecord, content.ticks)
    assert _shadow(ticks, limits.shadow, out) == []
    diverged = [ticks[0].model_copy(update={"shadow_divergence": True}), *ticks[1:]]
    # max_divergence_tick_fraction is TBD-measure (null): any divergence is a soft finding.
    soft = [(f.id, f.severity) for f in _shadow(diverged, limits.shadow, {})]
    assert soft == [("shadow.divergence", Severity.WARNING)]


def test_clean_control_is_proven(tmp_path: Path, thresholds: Gate2Thresholds) -> None:
    result = evaluate_promotion(build_promotion_bundle(tmp_path, thresholds), thresholds)
    assert (result.verdict, result.driving_finding) == (
        Gate2Verdict.PROVEN,
        "all_criteria_passed",
    )
    m = result.measurements
    assert m["checkpoint_digest"] == FIXTURE_CHECKPOINT
    assert m["ticks"] == thresholds.promotion.latency.min_ticks
    assert m["l_loop_p50_ms"] == m["l_loop_p99_ms"] == thresholds.promotion.latency.p50_max_ms / 2
    assert m["envelope_violating_frames"] == 0
    assert m["injections"]["camera_freeze"] == {
        "n": 20,
        "fired_within_limit": 20,
        "max_latency_ticks": 2,
    }


def test_sealed_bundle_regates_byte_identically(
    tmp_path: Path, thresholds: Gate2Thresholds
) -> None:
    bundle = write_promotion(tmp_path, promotion_content(thresholds))
    sealed = seal_bundle(bundle, lambda d: evaluate_promotion(d, thresholds).to_json_dict())
    assert sealed["verdict"] == "PROVEN"
    assert evaluate_promotion(bundle, thresholds).to_json_dict() == sealed


def _spike_last(thresholds: Gate2Thresholds, count: int) -> PromotionContent:
    content = promotion_content(thresholds)
    assert content.ticks is not None
    for row in content.ticks[-count:]:
        row["l_loop_ms"] = thresholds.promotion.latency.p99_max_ms * 2
    return content


def test_p99_uses_nearest_rank(tmp_path: Path, thresholds: Gate2Thresholds) -> None:
    n = thresholds.promotion.latency.min_ticks
    one_percent = n // 100
    inside = write_promotion(tmp_path / "inside", _spike_last(thresholds, one_percent))
    beyond = write_promotion(tmp_path / "beyond", _spike_last(thresholds, one_percent + 1))
    write_manifest(inside)
    write_sha256sums(inside)
    write_manifest(beyond)
    write_sha256sums(beyond)
    assert evaluate_promotion(inside, thresholds).verdict is Gate2Verdict.PROVEN
    result = evaluate_promotion(beyond, thresholds)
    assert (result.verdict, result.driving_finding) == (
        Gate2Verdict.NOT_PROVEN,
        "latency.p99",
    )
