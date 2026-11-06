"""Run 6 operator instructions retain evidence scope and executable source selection."""

import re
import shlex
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def notes():
    return (ROOT / "docs/plans/IMPLEMENTATION_NOTES.md").read_text()


def step(number):
    return re.split(rf"(?m)^{number + 1}\. \*\*", notes().split(f"\n{number}. **", 1)[1])[0]


def test_position_acceptance_instructions_keep_datums_and_measured_marks():
    procedure = (ROOT / "docs/protocols/commissioning.md").read_text()
    for text in (step(16), procedure):
        for phrase in (
            "8 fit + 8 held-out",
            "extension: true",
            "3 mm per-axis",
            "5 mm",
            "not a bound",
            "add the listed poses",
            "D-P",
            "D-M",
            "protractor",
            "reproducible",
            "0.0388353",
            "0.098127",
        ):
            assert phrase in text
        assert "bounded offset" not in text
        assert "Offset ambiguity uses the owner-approved per-joint" not in text


def test_pilot_mismatch_requires_a_new_session_and_peak_command_uses_kept_pilot():
    procedure = (ROOT / "docs/protocols/commissioning.md").read_text()
    for text in (step(30), step(32), procedure):
        assert "register mismatch" in text
        assert "new session directory" in text
        assert "sealed mismatch" in text
    command = next(line for line in procedure.splitlines() if "commissioned_peak measure" in line)
    args = shlex.split(command)
    assert "--sidecar" not in args
    assert args[args.index("--session-dir") + 1] == "$ARCHIVE/sessions/$PILOT_SESSION"
    assert args[args.index("--review") + 1] == "$ARCHIVE/sessions/$PILOT_SESSION/review.json"
    assert "kept non-commissioning pilot" in procedure
    peak = procedure.split("## Commissioned follower peak and row-2 sources", 1)[1].split(
        "After Tasks 7.50", 1
    )[0]
    assert "--sidecar" not in peak and "From the completed commissioning teleop" not in peak


def test_camera_measurement_is_diagnostic_and_deferred_without_render_method():
    text = (ROOT / "docs/protocols/camera-latency.md").read_text()
    for body in (text, step(6)):
        assert "gates nothing" in body
        assert "deferred until a render-delay method" in body
        assert "upper bound" in body and "one capture iteration of display dwell" in body
    assert "render-delay" not in notes().splitlines()[0]


def test_runtime_observation_limits_remain_explicit():
    text = notes()
    unverified = text.split("Unverified — ready for the owner", 1)[1].split("Every evidence", 1)[0]
    assert "reply error-byte bits" in unverified and "Overload_Torque 25" in unverified
    assert "SHADOW chunk-turnaround tail" in unverified and "0.417 s" in unverified
    assert "missed row-2 trial" in step(36) and "FK boundaries" in step(36)
