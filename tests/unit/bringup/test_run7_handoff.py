"""Run 7 P1: joint-map handoff wording, refusal re-runs and the D-R engine pin."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def raw_notes():
    return (ROOT / "docs/plans/IMPLEMENTATION_NOTES.md").read_text()


def raw_step(number):
    return re.split(rf"(?m)^{number + 1}\. \*\*", raw_notes().split(f"\n{number}. **", 1)[1])[0]


def flat(text):
    return " ".join(text.split())


def step16():
    return flat(raw_step(16))


def section():
    text = (ROOT / "docs/protocols/commissioning.md").read_text()
    body = text.split("## Passive joint-map identification and cage acceptance", 1)[1]
    return flat(body.split("\n## ", 1)[0])


def observation_file():
    text = (ROOT / "docs/protocols/commissioning.md").read_text()
    body = text.split("### Passive per-unit joint-map observation file", 1)[1]
    return flat(re.split(r"\n#{2,3} ", body, maxsplit=1)[0])


D_Q = (
    "Use at least 8 fit + 8 held-out poses (D-Q owner minimum from sim-only trials; "
    "pose content per D-P)"
)

SHARED = (
    D_Q,
    # Error budget.
    "reading error, pose-reproduction error between measurement and capture, and base-datum "
    "(origin and axes) transfer error",
    "A datum origin offset shifts every target equally, and the gate has no check for it.",
    "In the owner's sim-only run-6 review (8 fit + 8 held-out), 3 mm per-axis error at each "
    "pose plus a 5 mm origin offset gave accepted maps up to about 16–17 mm at unseen "
    "keypoints; datum rotation error was not modelled.",
    "Establish the datum once per follower, photograph it, and measure every pose from that "
    "same datum.",
    # After PASS.
    "In the owner's sim-only run-6 review (8 fit + 8 held-out, 3 mm per-axis error), 1/1,395 "
    "passing maps (Wilson 95% 0.01–0.40%) exceeded 15 mm at an unseen keypoint, reaching "
    "17.5 mm at a jaw tip.",
    "Step 25 later measures only the gripperframe, at three or more fresh poses per follower, "
    "with the frozen map and no refit.",
    "neither bounds unsampled poses, and neither measures the jaw-tip or camera keypoints. "
    "Supervision stays in force.",
    # Diversity rules.
    "`validate_captured_postures` refuses for diversity in three cases only",
    "(a) one of the four fitted joints reads exactly the same at every held-out pose",
    "(b) no three fit extensions have pairwise different `shoulder_pan` readings",
    "(c) two captured postures agree within one encoder step (Table 1.11) on all five arm "
    "joints. The jaw is not compared.",
    "None of these checks measures geometric spread.",
    "It never checks that a labelled pose is a full horizontal extension, so label each pose "
    "truthfully.",
    # Sign refusals.
    "A sign refusal can happen even when every fit and held-out residual of the best "
    "candidate is within 15 mm.",
    "refitted predictions lie within 2 × 15 mm of the best candidate's predictions at every "
    "fit pose",
    "including `shoulder_pan` when the fit pan readings differ by only a few encoder steps",
    "Adding only held-out poses does not clear the first kind, because it depends only on the "
    "fit poses. The remedy is to add the listed poses: fit poses that move the named joints, "
    "plus held-out poses that move them too.",
    "each added fit pose also needs an added held-out pose",
    # Refusal record.
    "A refusal after capture seals the captures and diagnostics and writes no exit record.",
    "new `--evidence-dir` (the command refuses an existing one) and captures every pose again",
    "the code does not check run-id reuse",
)


def test_joint_map_wording_is_in_step16_and_commissioning():
    for text in (step16(), section()):
        for phrase in SHARED:
            assert phrase in text, phrase
        assert "Plan 8 fit + 8 held-out poses (D-P)" not in text


def test_step16_only_wording_and_rerun_command():
    text = step16()
    assert "Flag every held-out pose" in text and "Flag the eight held-out poses" not in text
    assert (
        "No two captured postures may agree within one encoder step on all five arm joints; "
        "the jaw is not compared." in text
    )
    assert "on every joint." not in text
    assert (
        "Missing measurements or a FAIL are a STOP. A refusal after capture is not a STOP: "
        "change the pose set as the refusal message says (for a sign or excitation refusal, "
        "add the listed poses), then re-run with a new `--evidence-dir` and `--run-id` using "
        "the re-run command in this step." in text
    )
    assert "rejected map are a STOP" not in text
    commands = [line.strip() for line in raw_step(16).splitlines() if "joint-map --bus" in line]
    first = next(c for c in commands if "map-left-1" in c)
    rerun = first.replace('"$ARCHIVE/joint-map-left"', '"$ARCHIVE/joint-map-left-2"').replace(
        "--run-id map-left-1", "--run-id map-left-2"
    )
    assert rerun != first and rerun in commands


def test_commissioning_only_wording():
    text = section()
    assert (
        "No pair may share a captured posture within one encoder step on all five arm joints "
        "(the jaw is not compared)" in text
    )
    assert "on all joints" not in text
    assert "change FAIL to PASS" in text and "change REFUSE to PASS" not in text
    assert "15.085336 mm residual (FAIL) to 14.914175 mm (PASS); it is not a refusal" in text
    observed = observation_file()
    assert (
        "each containing `name`, `gripper_position_m` (three measured coordinates) and the "
        "explicit booleans `validation` (true for every held-out pose) and `extension` "
        "(owner label)" in observed
    )
    assert (
        "supply at least 8 fit + 8 held-out poses (D-Q owner minimum from sim-only trials; "
        "pose content per D-P)" in observed
    )
    assert "additional distinct poses can resolve insufficient excitation" not in observed
    whole = flat((ROOT / "docs/protocols/commissioning.md").read_text())
    assert "every pose name, fit or validation, must be distinct" in whole
    assert "validation names must be distinct" not in whole


def test_step2_engine_note_and_step13_indent():
    assert (
        "Engine: `mujoco==3.17.0` for steps 1–44 (D-R, ADR-0005). Prefer holding macOS updates "
        "until step 44: Table 5 timing is anchored on macOS 26.5.2, and the engine record names "
        "the OS." in flat(raw_step(2))
    )
    assert "\n   Engine: `mujoco==3.17.0`" in raw_step(2)
    thirteen = raw_step(13).splitlines()
    for start in ("ioreg -p IOUSB", "test -s ssd_link.txt"):
        line = next(x for x in thirteen if x.strip().startswith(start))
        assert line.startswith("    " + start)
    one = raw_step(1).splitlines()
    for start in ("ioreg -p IOUSB", "test -s ssd_link.txt"):
        line = next(x for x in one if x.strip().startswith(start))
        assert line.startswith("   " + start) and not line.startswith("    ")


def test_engine_pin_adr_is_accepted_and_dated():
    text = (ROOT / "docs/decisions/ADR-0005-engine-pin.md").read_text(encoding="utf-8")
    lines = text.splitlines()
    assert lines[0] == "# ADR-0005: MuJoCo engine pin for Block 1"
    assert "Status: accepted" in lines
    assert any(re.fullmatch(r"Date: \d{4}-\d{2}-\d{2}", line) for line in lines)
    assert "mujoco.__version__" in text and "never inside it" in text
