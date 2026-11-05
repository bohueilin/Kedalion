from pathlib import Path

import pytest

from kedalion.gates.gate2_thresholds import Gate2Thresholds
from kedalion.gates.planted_gate2 import (
    promotion_content,
    write_promotion,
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
