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
