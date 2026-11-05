import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from kedalion.gates.gate2_thresholds import Gate2Thresholds
from kedalion.gates.planted_gate2 import (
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
    _latency,
)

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
