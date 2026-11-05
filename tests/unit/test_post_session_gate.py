from pathlib import Path

import pytest
from pydantic import ValidationError

from kedalion.gates.gate2_thresholds import Gate2Thresholds
from kedalion.gates.planted_gate2 import (
    post_session_content,
    write_post_session,
)
from kedalion.gates.post_session import (
    POST_SESSION_FILES,
    AARecord,
    RolloutRecord,
    SessionHeader,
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


def test_fixture_rows_parse_as_post_session_records(thresholds: Gate2Thresholds) -> None:
    content = post_session_content(thresholds)
    assert content.rollouts is not None and content.aa_rows is not None
    assert sorted(POST_SESSION_FILES) == [
        "aa_block.jsonl",
        "eval_spec.json",
        "rollouts.jsonl",
        "session.json",
    ]
    SessionHeader.model_validate(content.session)
    rollouts = [RolloutRecord.model_validate(row) for row in content.rollouts]
    assert [r.condition for r in rollouts].count("ID") == 30
    assert {AARecord.model_validate(row).alias for row in content.aa_rows} == {"AA_1", "AA_2"}
    with pytest.raises(ValidationError):
        RolloutRecord.model_validate({**content.rollouts[0], "operator": "P1"})
