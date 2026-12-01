"""Editorial checks keep the retained examples, units and reader tasks tied to source."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DESIGN = ROOT / "docs/design"
BRIEF = DESIGN / "website-design-review.md"


def test_revised_lossless_table_preserves_every_reported_condition():
    text = BRIEF.read_text()
    table = json.loads(re.search(r"^\x60{3}json\n(.+?)\n\x60{3}$", text, re.M | re.S)[1])
    reference = (BRIEF.parent / table["source"]).read_text()
    names = {
        line.split("|")[1].strip()
        for line in reference.splitlines()
        if re.search(r"\| \d+/128 \|", line)
    }
    assert {row[0] for row in table["rows"]} == names
    assert table["observation_state"]["Blank image"]["source_level_at_27884"] == 20
    assert table["observation_state"]["Missing observation"]["raw_proposal"] is None


def test_geometry_and_scope_discrepancies_are_visible_in_the_brief():
    text = BRIEF.read_text()
    scope = (
        (ROOT / "docs/trust-boundary.md")
        .read_text()
        .split("## Scope sentence")[1]
        .split("> ")[1]
        .strip()
    )
    assert scope in text.split("## Replay")[0]
    for term in (
        "10 px wide × 2 px tall",
        "2 px wide × 14 px tall",
        "no wall-clock duration",
        "78.585",
        "88.33",
        "10.00",
        "5/32",
        "27/32",
        "No arrow: Gate 2 does not authorize HW_SESSION",
    ):
        assert term in text
    assert "[Play]" not in text
    assert "Lab · Queue · Replay · Questions · Trace · Readiness" in text


def test_hallway_session_has_prompts_and_observable_answers_for_both_readers():
    text = (DESIGN / "prototype-hallway-test.md").read_text()
    for term in (
        "5 seconds",
        "newcomer",
        "analyst",
        "figure alone",
        "slot 1",
        "78.59",
        "6.18",
        "19.57",
        "32",
        "verified restore",
        "Pass",
        "not observed",
    ):
        assert term.casefold() in text.casefold()


def test_hallway_scorecard_matches_separate_unprompted_sessions():
    script = (DESIGN / "prototype-hallway-test.md").read_text()
    prompts, scorecard = script.split("**Observation sheet**")
    assert "separate sessions" in prompts and "What did you learn?" in prompts
    assert "within the time limit" not in prompts
    prompt_ids = re.findall(r"^\| ([NA]\d+) \|", prompts, re.M)
    row_ids = re.findall(r"^\| ([NA]\d+) \|", scorecard, re.M)
    assert len(prompt_ids) == len(set(prompt_ids)) >= 8
    assert row_ids == prompt_ids
