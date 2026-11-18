"""Exercise the offline parsers on the owner handoff commands before dispatch."""

import argparse
import shlex
from pathlib import Path

import pytest

from kedalion.bringup import data_card, eval_bundle, eval_cli

NOTES = Path(__file__).resolve().parents[3] / "docs/plans/IMPLEMENTATION_NOTES.md"


class Parsed(Exception):
    pass


def test_handoff_seals_each_blocks_grades_before_unblinding(monkeypatch):
    notes = NOTES.read_text()
    original = argparse.ArgumentParser.parse_args

    def stop_after_parsing(parser, *args, **kwargs):
        namespace = original(parser, *args, **kwargs)
        raise Parsed(namespace)

    monkeypatch.setattr(argparse.ArgumentParser, "parse_args", stop_after_parsing)
    for step, block in [(43, "aa"), (44, "stage-a")]:
        section = notes.split(f"\n{step}. **", 1)[1].split("\n### ", 1)[0]
        if step == 43:
            section = section.split("\n44. **", 1)[0]
        commands = []
        for line in section.splitlines():
            if not line.strip().startswith("uv run python -m kedalion.bringup."):
                continue
            words = shlex.split(line.strip().replace("$SLOT", "0"))
            module = words[4].rsplit(".", 1)[-1]
            if module not in ("eval_cli", "data_card", "eval_bundle"):
                continue
            with pytest.raises(Parsed) as result:
                {"eval_cli": eval_cli, "eval_bundle": eval_bundle, "data_card": data_card}[
                    module
                ].main(words[5:])
            ns = result.value.args[0]
            if module == "eval_cli":
                commands.append(words[5])
                assert ns.evidence_dir == f"$ARCHIVE/eval/{block}"
                if words[5] == "seal-grades":
                    assert "$GRADER" in ns.grades and ns.grader_id == "$GRADER"
            if module == "eval_bundle":
                assert str(ns.sessions_dir) == "$ARCHIVE/sessions"
                assert str(ns.spec) == "$FROZEN_SPEC"
        assert commands == ["schedule", "run", "seal-grades", "summarize"]
    assert "verify_bundle_timing" in section


def test_handoff_draws_both_drafts_before_freeze_and_names_pending_decisions():
    notes = NOTES.read_text()
    draft = notes.split("\n42. **", 1)[1].split("\n43. **", 1)[0]
    before_freeze = draft.split("uv run kedalion prereg freeze", 1)[0]
    for block in ("aa", "stage-a"):
        assert f'--plan "$ARCHIVE/eval-plans/{block}-draft.json"' in before_freeze
    assert "aa_schedule" in draft
    brief = (NOTES.parent / "CURRENT_STATE.md").read_text()
    for decision in ("F-02", "F-03", "F-04", "F-07", "D-G", "D-15"):
        assert decision in brief
    assert "SPARC" in brief and "LDLJ" in brief
