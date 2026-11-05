"""The three foundation decisions are recorded as accepted ADRs (design 4.6)."""

import re
from pathlib import Path

import pytest

DECISIONS = Path(__file__).resolve().parents[2] / "docs" / "decisions"


@pytest.mark.parametrize(
    "name", ["ADR-0001-placement.md", "ADR-0002-name.md", "ADR-0003-contracts.md"]
)
def test_adr_is_accepted_and_dated(name: str) -> None:
    lines = (DECISIONS / name).read_text(encoding="utf-8").splitlines()
    assert lines[0].startswith(f"# {name[:8]}: ")
    assert "Status: accepted" in lines
    assert any(re.fullmatch(r"Date: \d{4}-\d{2}-\d{2}", line) for line in lines)
