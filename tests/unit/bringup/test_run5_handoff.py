"""Run 5 owner procedures preserve explicit measurement and permission gaps."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def test_tracking_floor_and_profile_stop_replace_sub_encoder_refusal():
    notes = (ROOT / "docs/plans/IMPLEMENTATION_NOTES.md").read_text()
    handoff = notes.split("### Owner procedures in dependency order", 1)[1].split("## Run 3", 1)[0]
    commissioning = (ROOT / "docs/protocols/commissioning.md").read_text()
    assert "sub-encoder static error" not in notes.splitlines()[0]
    assert "Static error below one encoder step refuses" not in commissioning
    assert "refuses the tracking freeze" not in handoff
    for text in (handoff, commissioning):
        assert "static_below_step" in text
        assert "Acceleration 254" in text and "Acceleration 100" in text
        assert "AUTONOMOUS-profile in-motion error" in text and "D-G" in text
