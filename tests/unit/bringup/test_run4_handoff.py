"""Run 4 owner procedures describe reachable, evidence-dependent work."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def text(path):
    return (ROOT / path).read_text()


def handoff():
    return (
        text("docs/plans/IMPLEMENTATION_NOTES.md")
        .split("### Owner procedures in dependency order", 1)[1]
        .split("## Run 3 (review findings)", 1)[0]
    )


def step(name):
    return next(
        block
        for block in re.split(r"(?m)^\d+\. \*\*", handoff())[1:]
        if name in block.split("**", 1)[0]
    )


def test_mac_usb_and_ffmpeg_commands_observe_real_device_interfaces():
    for name in ("Storage, BOM", "Close Week 0"):
        block = step(name)
        assert "system_profiler SPUSBHostDataType > ssd_link.txt" in block
        assert "ioreg -p IOUSB -l -w0 > ssd_ioreg.txt" in block
        assert "test -s ssd_link.txt && test -s ssd_ioreg.txt" in block
    assert "--attach ssd_ioreg.txt" in step("Close Week 0")
    assert "brew install ffmpeg" in step("macOS prerequisites")
    assert "ffmpeg -version" in step("macOS prerequisites")
    codec = step("Three-camera codec")
    assert "ffmpeg -encoders | grep svtav1" in codec
    assert 'ffmpeg -f avfoundation -list_devices true -i ""' in codec
    assert "OpenCV indices" in codec
    assert "SPUSBDataType" not in handoff()


def test_recording_camera_receipts_do_not_depend_on_optional_handheld_purchase():
    for name in ("D-05 camera receipt", "Camera identities", "Three-camera codec"):
        block = step(name)
        assert "two wrist D-05 units and the overhead recording camera" in block
    assert "handheld unit only if purchased now" in step("D-05 camera receipt")
    assert "All three D-05 units must arrive" not in handoff()


def test_tracking_peak_and_dry_run_follow_the_kept_pilot_before_dataset():
    names = (
        "Pilot collection",
        "Gate-1 pilot freeze",
        "Pilot-derived tracking and follower peak",
        "Task 7.50",
        "Task 1 admitted dataset",
    )
    indexes = [handoff().index(step(name)) for name in names]
    assert indexes == sorted(indexes)
    early = step("Factory-value hold")
    assert "speed_caps tracking" not in early
    pilot = step("Pilot collection")
    assert "log-only" in pilot
    assert "without `--commissioning`" in pilot
    assert "no-load prior" in pilot
    freezes = step("Pilot-derived tracking and follower peak")
    assert "COMMISSIONING_FK" in freezes
    assert "one encoder step" in freezes
    speed = step("Task 7.50")
    assert "--dry-run" in speed and "--review" in speed
    assert "D-G STOP" in speed and "Goal_Velocity" in speed
    assert "PARK" in speed and "RECOVERY" in speed and "1.0" in speed
    assert "park.timeout_s" in speed


def test_hw_session_skeleton_matches_the_strict_authorization_contract():
    block = step("Final SHADOW")
    skeleton = next(s for s in re.findall(r"```json\n(.*?)\n\s*```", block, re.S))
    auth = json.loads(skeleton)
    assert set(auth) == {
        "kind",
        "issued_by",
        "operator",
        "supervising_human",
        "issued_at",
        "expires_at",
        "task",
        "ic_set",
        "checkpoint_digest",
    }
    assert auth["kind"] == "HW_SESSION" and isinstance(auth["ic_set"], list)


def test_eval_handoff_discloses_automatic_unscreened_park_after_any_hold():
    for body in (step("A/A pilot"), text("docs/protocols/evaluation.md")):
        assert "Any HOLD, including a pedal release or a cage hit" in body
        assert "after 60 s" in body and "cage-unscreened PARK" in body
        assert "keep the zone clear or press the e-stop" in body


def test_receipt_doc_and_row6_explain_observation_and_power_limits():
    rig = text("src/kedalion/lerobot_adapters/rig_lerobot.py").split('"""', 2)[1]
    assert "fourcc_reported=false" in rig and "separate observer" in rig
    assert "unverified" in rig
    for path in ("docs/decisions/ADR-0004-row6-injection.md", "docs/protocols/commissioning.md"):
        body = text(path)
        assert "motors 3–6 stay powered and uncommandable" in body
        assert "settles only after the e-stop" in body
        assert '"links 3–6 lose power"' in body and "inconsistent with S14" in body


def test_followup_tasks_and_deferred_scope_are_not_claimed_as_implemented():
    body = handoff()
    for phrase in (
        "Task 7.51",
        "rolling QR",
        "OpenCV",
        "at least 120 frames",
        "mean and SD",
        "render delay",
        "host-clock LED",
        "Task 7.52",
        "data card",
        "session metadata",
        "ledger",
        "photometric",
        "RECOVERY operator-jog",
        "optional braked release",
        "Phase-2",
        "Block-2 ladder",
        "not implemented",
    ):
        assert phrase in body


def test_unverified_list_and_owner_stops_remain_explicit():
    body = handoff()
    for phrase in (
        "tracking behaviour on real servos",
        "S2 press-timestamp latency",
        "power-loss garbage bytes",
        "negotiated MJPEG format",
        "OpenCV camera index stability across reboots",
        "leader alignment of 12 joints within one cap step",
        "rising thermal baseline ends a session",
        "real SHADOW and AUTONOMOUS loop times",
        "row-8 margin",
        "D-G STOP",
    ):
        assert phrase in body
    notes = text("docs/plans/IMPLEMENTATION_NOTES.md")
    assert "no additional design questions remain" not in notes.lower()
    assert "zero measured error remains zero" not in notes.lower()
    assert "5:3:1:1; gripper ratios remain equal, as Table 8a S6 specifies" not in notes


def test_promotion_uses_separate_stub_bench_and_explicit_sources():
    notes = (ROOT / "docs/plans/IMPLEMENTATION_NOTES.md").read_text()
    evaluation = (ROOT / "docs/protocols/evaluation.md").read_text()
    assert "selftest loop-bench" in notes
    assert '--loop-bench "$ARCHIVE/sessions/$BENCH_SESSION/loop-bench"' in notes
    assert "block1-19-autonomous-loop-bench" in notes
    assert "separate session" in notes
    assert "AUTONOMOUS_LOOP_BENCH" in evaluation and "SHADOW" in evaluation
    assert "owner tick-source schema decision pending" not in notes.splitlines()[0]
    assert "loop-bench/promotion integration is pending" not in notes
