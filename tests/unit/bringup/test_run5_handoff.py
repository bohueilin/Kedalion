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
    stops = handoff.split("Owner STOPs:", 1)[1].split("Unverified", 1)[0]
    assert "AUTONOMOUS-profile in-motion error" in stops
    for text in (handoff, commissioning):
        assert "static_below_step" in text
        assert "Acceleration 254" in text and "Acceleration 100" in text
        assert "AUTONOMOUS-profile in-motion error" in text and "D-G" in text


def test_packet_integrity_is_captured_without_extra_bus_traffic():
    collection = (ROOT / "docs/protocols/collection-sop.md").read_text()
    evaluation = (ROOT / "docs/protocols/evaluation.md").read_text()
    for doc in (collection, evaluation):
        assert "packet_error" in doc and "readRx" in doc
        assert "only the communication result" in doc


def test_handoff_keeps_shell_and_lists_remaining_evidence_questions():
    notes = (ROOT / "docs/plans/IMPLEMENTATION_NOTES.md").read_text()
    assert 'STOP: empty USB report"; exit 2;' not in notes
    assert notes.count('STOP: empty USB report"; false;') == 2
    assert "exact rate ffmpeg lists for 640x480" in notes
    assert "owner-approved explicit caps at the ceiling" in notes
    assert "per-read macOS/CH343 cost" in notes
    assert "tracking-HOLD detection latency" in notes
    assert "row-15 sequential-read timing" in notes
    assert "row-13 servo-side hold-up" in notes
    assert "## Final local implementation report (historical" in notes
    for task in ("7.49", "7.50", "7.51", "7.52"):
        assert f"| {task} |" in notes
    config = (ROOT / "configs/gates/week0.yaml").read_text()
    assert "joint-map" in config.split("acceptance:")[0].split("block1:")[1]


def test_joint_map_procedure_uses_held_out_poses_marks_and_reproducible_datums():
    notes = (ROOT / "docs/plans/IMPLEMENTATION_NOTES.md").read_text()
    step16 = notes.split("16. **Calibration and passive mapping", 1)[1].split("\n17. **", 1)[0]
    commissioning = (ROOT / "docs/protocols/commissioning.md").read_text()
    for doc in (step16, commissioning):
        for phrase in (
            "wrist_roll_marks_deg",
            "validation: true",
            "shoulder_pan",
            "shoulder_lift",
            "elbow_flex",
            "reproducible",
            "gripperframe",
            "protractor",
        ):
            assert phrase in doc
    assert "fresh poses with the frozen map and no refit" in commissioning
    assert "0.0388353" in commissioning and "0.098127" in commissioning


def test_promotion_claim_names_measured_sources_and_independent_chunk_gate():
    notes = (ROOT / "docs/plans/IMPLEMENTATION_NOTES.md").read_text()
    step41 = notes.split("41. **AUTONOMOUS stub loop-bench", 1)[1].split("\n42. **", 1)[0]
    evaluation = (ROOT / "docs/protocols/evaluation.md").read_text()
    for doc in (step41, evaluation):
        assert "AUTONOMOUS_LOOP_BENCH hold-still stub" in doc
        assert "0.5 × n_action_steps / fps" in doc
        assert "chunk denominator" in doc
        assert "motion-dependent" in doc and "learned-policy inference" in doc
        assert "observation bytes" in doc


def test_new_producers_are_ordered_before_pilot_and_final_report():
    notes = (ROOT / "docs/plans/IMPLEMENTATION_NOTES.md").read_text()
    handoff = notes.split("### Owner procedures in dependency order", 1)[1].split("## Run 3", 1)[0]
    camera = handoff.index("kedalion.lerobot_adapters.camera_latency --setup")
    card = handoff.index("kedalion.bringup.data_card --session-dir")
    assert handoff.index("6. **Three-camera") < camera < handoff.index("7. **MCU")
    assert handoff.index("43. **A/A") < card < handoff.index("44. **Stage A")
    assert "block1-20-camera-latency" in handoff and "block1-21-data-card" in handoff
    assert "camera-latency.md" in handoff and "data-card.md" in handoff
    assert "evaluation-only sessions have no Gate-1 ledger" in handoff
    assert "Task 7.51 — one-time synchronisation commissioning (not implemented)" not in handoff
    assert "Task 7.52 — dataset data card producer (not implemented)" not in handoff
