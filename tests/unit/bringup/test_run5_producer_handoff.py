"""Producer procedures name runnable entry points and preserve measurement limits."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def test_camera_latency_procedure_names_inputs_commands_outputs_and_limits():
    text = (ROOT / "docs/protocols/camera-latency.md").read_text()
    assert "after handoff step 6" in text and "before the step-30 pilot" in text
    assert "ready for the owner, not executed" in text
    assert "kedalion.lerobot_adapters.camera_latency --setup" in text
    assert "kedalion.bringup.camera_latency --work-dir" in text
    assert "--evidence-dir" in text and "--run-id" in text
    for field in (
        "usb_serial",
        "model",
        "firmware",
        "driver",
        "render_delay_ms",
        "render_delay_evidence_sha256",
    ):
        assert f'"{field}"' in text
    assert "at least 120 decoded frames per camera" in text
    assert "population SD" in text and "ddof=0" in text
    assert "block1-20-camera-latency" in text and "camera_latency.json" in text
    assert "encode/display-to-photons" in text
    assert "TBD-measure" in text and "refuses" in text
    assert "host-clock LED" in text and "documented only" in text
    assert "sinusoid" in text and "deferred" in text


def test_data_card_procedure_keeps_missing_facts_and_latest_ledger_counts():
    text = (ROOT / "docs/protocols/data-card.md").read_text()
    assert "before handoff step 44" in text
    assert "kedalion.bringup.data_card --session-dir" in text
    assert "--evidence-dir" in text and "--run-id" in text
    for filename in (
        "session_metadata.json",
        "gate1_ledger.jsonl",
        "photometric_lock.json",
        "data_card.json",
        "data_card.md",
    ):
        assert filename in text
    for field in (
        "placement_box",
        "yaw_range_deg",
        "lighting",
        "distractors",
        "operator",
        "session_id",
        "calibration_hash",
        "camera_calibration_ids",
    ):
        assert f'"{field}"' in text
    assert "rig_calibration_hash" in text
    assert "latest verdict" in text and "PASS" in text
    assert "INCOMPLETE" in text and "unverified" in text
    assert "block1-21-data-card" in text and "RECORDED" in text
    assert "does not authorize" in text
    assert "SHA-256" in text
