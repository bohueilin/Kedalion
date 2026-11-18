"""Shared fixtures for the sim tests (sim-only; no hardware, no network)."""

from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="session")
def repo_root() -> Path:
    return REPO


@pytest.fixture(scope="session")
def so101_xml() -> Path:
    return REPO / "third_party" / "menagerie" / "robotstudio_so101" / "so101.xml"


@pytest.fixture(scope="session")
def cage_yaml() -> Path:
    return REPO / "configs" / "sim" / "cage.yaml"


@pytest.fixture(scope="session")
def mapping_yaml() -> Path:
    return REPO / "configs" / "sim" / "joint_mapping.yaml"


@pytest.fixture
def full_turn_calibration() -> dict[str, dict[str, int]]:
    """Test calibration in LeRobot's JSON shape; every motor spans the whole encoder (0..4095)."""
    motors = ("shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper")
    return {
        motor: {"id": i + 1, "drive_mode": 0, "homing_offset": 0, "range_min": 0, "range_max": 4095}
        for i, motor in enumerate(motors)
    }


@pytest.fixture
def residual_draft():
    """Synthetic D-V choices for software tests only."""
    arms = ("left", "right")
    joints = ("shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll")
    return {
        "schema_id": "kedalion.replay-residual-spec.v1",
        "spec_id": "fixture-replay",
        "decision_owner": "Fixture reviewer",
        "regime": "free_space_no_object",
        "action_field": "a_clamped",
        "state_field": "q_follower",
        "recording_mode": "TELEOP_RECORD",
        "register_profile": "TELEOP",
        "source_rule": "Use the fixture free-space annotations and matching register read-back.",
        "development_sessions": ["s-dev"],
        "held_out_sessions": ["s-held"],
        "segment_rule": "Use every maximal contiguous eligible run within a fixture episode.",
        "alignment_rule": "Hold each sent goal until the next send and score at the next read end.",
        "min_segment_ticks": 5,
        "min_held_out_sessions": 1,
        "min_held_out_segments": 2,
        "min_scored_ticks": 8,
        "thresholds": {
            f"{arm}_{joint}.pos": {
                "rms_deg": 2.0,
                "basis": "tracking_bound",
                "reference": "Synthetic per-motor bound from the test fixture.",
            }
            for arm in arms
            for joint in joints
        },
    }
