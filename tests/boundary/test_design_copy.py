"""The public design copy obeys the redaction rules of design section 7."""

from pathlib import Path

from kedalion.public_text import ALLOW_MARKER

DESIGN = (
    Path(__file__).resolve().parents[2] / "docs" / "plans" / "2026-11-03-manipulation-lab-design.md"
)
NOTE = "> Public copy of design proposal v0.2, redacted under the rules of its section 7"
# Only the quote of the v1.0 wording defect (F27) and the honesty-policy lines H-2, H-8 and
# H-10 may carry the allow marker.
MARKED_LINE_PREFIXES = ("| F27 |", "- H-2 ", "- H-8 ", "- H-10 ")
# Measured workstation state and agent or session references, which section 7 drops.
DROPPED = (
    "diskutil",
    "tmutil",
    "GB free",
    "Time Machine",
    "hermes-dev",
    "this machine",
    "this Mac mini",
    "orchestrator",
    "transcript",
    "every agent",
    "one agent",
)


def test_copy_keeps_the_title_and_opens_with_the_redaction_note() -> None:
    lines = DESIGN.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "# Bimanual manipulation learning lab — design proposal v0.2"
    assert lines[2].startswith(NOTE)


def test_only_the_v1_defect_quote_and_honesty_policy_lines_carry_the_marker() -> None:
    lines = DESIGN.read_text(encoding="utf-8").splitlines()
    marked = [line for line in lines if ALLOW_MARKER in line]
    assert len(marked) == len(MARKED_LINE_PREFIXES)
    assert all(line.startswith(MARKED_LINE_PREFIXES) for line in marked)


def test_workstation_state_and_agent_references_are_dropped() -> None:
    text = DESIGN.read_text(encoding="utf-8")
    assert [token for token in DROPPED if token in text] == []
