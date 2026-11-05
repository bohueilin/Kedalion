from pathlib import Path

import pytest

from kedalion.gates.gate2_thresholds import Gate2Thresholds
from kedalion.gates.planted_gate2 import (
    post_session_content,
    write_post_session,
)

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "gates" / "promotion.yaml"


@pytest.fixture(scope="module")
def thresholds() -> Gate2Thresholds:
    return Gate2Thresholds.from_yaml(CONFIG)


def test_fixture_bundle_holds_the_post_session_files(
    tmp_path: Path, thresholds: Gate2Thresholds
) -> None:
    bundle = write_post_session(tmp_path, post_session_content(thresholds))
    names = sorted(path.name for path in bundle.iterdir())
    assert names == ["aa_block.jsonl", "eval_spec.json", "rollouts.jsonl", "session.json"]
    assert len((bundle / "rollouts.jsonl").read_text().splitlines()) == 30 + 10
    assert len((bundle / "aa_block.jsonl").read_text().splitlines()) == 2 * 20
