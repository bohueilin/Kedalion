"""The portable project map directs a new reviewer to current research and its boundaries."""

import re
from pathlib import Path

import pytest

PROJECT = Path(__file__).resolve().parents[3]
BRIEF = PROJECT / "docs/plans/CURRENT_STATE.md"


@pytest.mark.parametrize(
    "target",
    [
        "src/kedalion/sim/training_coverage.py",
        "src/kedalion/sim/anchored_refit.py",
        "src/kedalion/bringup/opening_crossover.py",
        "docs/protocols/registration-uncertainty-screen.md",
        "docs/protocols/decoded-presentation.md",
        "docs/protocols/registered-aperture-witness.md",
        "src/kedalion/sim/sampled_joint_target.py",
        "src/kedalion/sim/training_leverage.py",
        "src/kedalion/sim/trajectory_comparison.py",
        "docs/protocols/storage-restore-rehearsal.md",
        "docs/protocols/learned-visible-motion-study.json",
        "src/kedalion/sim/cue_motion_regression.py",
        "docs/protocols/equal-ink-spatial-results.md",
        "src/kedalion/sim/spatial_cue.py",
        "src/kedalion/sim/cue_feedback.py",
        "docs/protocols/card-abstention-results.md",
        "docs/protocols/codec-card-results.md",
        "src/kedalion/sim/codec_card_study.py",
        "src/kedalion/sim/card_abstention_study.py",
    ],
)
def test_new_reviewer_can_reach_each_research_contract_from_the_current_map(target):
    body = BRIEF.read_text().split("## November 28 software-only evidence")[0]
    links = re.findall(r"\]\(([^)#]+)\)", body)
    assert (PROJECT / target).resolve() in {(BRIEF.parent / name).resolve() for name in links}
    assert (PROJECT / target).is_file()


def test_project_map_keeps_the_owner_and_computation_decisions_separate():
    text = BRIEF.read_text()
    opening = text.split("## November 28 software-only evidence")[0].casefold()
    assert all(term in opening for term in ("owner step 1", "one ssd", "verified restore"))
    assert all(term in opening for term in ("own observations", "teacher", "original start"))
    assert "continue with training on a larger disjoint rgb cohort" not in text.casefold()


def test_map_distinguishes_a_copied_mark_from_a_moved_aperture():
    text = BRIEF.read_text().lower()
    assert "copied mark at the other aperture" in text
    assert "abstained on all 24 moved-aperture cases" in text
