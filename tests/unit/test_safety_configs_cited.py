"""Brief rule 3 for the G5 configs: every number cites an appendix row or is TBD-measure."""

import re
from pathlib import Path

import pytest

from kedalion.safety.config import load_yaml

REPO = Path(__file__).resolve().parents[2]
CONFIGS = [
    REPO / "configs" / "safety" / "limits.yaml",
    REPO / "configs" / "safety" / "liveness.yaml",
    REPO / "configs" / "safety" / "registers.yaml",
    REPO / "configs" / "robots" / "ports.yaml",
]
VALUE_LINE = re.compile(r"^\s*(?:- )?[\w-]+:\s*([^#\s].*?)\s*(?:#.*)?$")
NUMBER = re.compile(r"(?<![\w.])-?\d")
CITATION = re.compile(r"#.*(Table \d|LeRobot v0\.6\.1)")


def uncited_lines(text: str) -> list[str]:
    uncited = []
    for number, line in enumerate(text.splitlines(), start=1):
        match = VALUE_LINE.match(line)
        if match is None or line.lstrip().startswith("schema_version:"):
            continue
        value = match.group(1)
        if "TBD-measure" not in value and NUMBER.search(value) and not CITATION.search(line):
            uncited.append(f"{number}: {line.strip()}")
    return uncited


@pytest.mark.parametrize("path", CONFIGS, ids=lambda p: p.name)
def test_every_numeric_value_cites_a_source_or_is_tbd(path: Path) -> None:
    assert uncited_lines(path.read_text(encoding="utf-8")) == []


def test_the_checker_flags_planted_uncited_numbers() -> None:
    planted = (
        "schema_version: 1\nhold:\n  max_s: 60.0\n  ok_s: 1.0  # Table 8b\n"
        "  x: TBD-measure\n  v: [1, 2]\n"
    )
    assert uncited_lines(planted) == ["3: max_s: 60.0", "6: v: [1, 2]"]


def test_limits_and_liveness_agree_on_the_loop_rate() -> None:
    limits = load_yaml(REPO / "configs" / "safety" / "limits.yaml")
    liveness = load_yaml(REPO / "configs" / "safety" / "liveness.yaml")
    assert limits["loop_hz"] == liveness["loop_hz"]
