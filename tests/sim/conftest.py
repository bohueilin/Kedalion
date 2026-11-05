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
