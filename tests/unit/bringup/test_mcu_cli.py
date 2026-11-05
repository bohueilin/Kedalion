"""The e-stop MCU command line refuses before it imports pyserial or opens a port."""

import shutil
from pathlib import Path

import pytest

from kedalion.hardware.mcu import main

REPO = Path(__file__).resolve().parents[3]


@pytest.fixture
def root(tmp_path):
    (tmp_path / "configs" / "gates").mkdir(parents=True)
    shutil.copy(REPO / "configs/gates/week0.yaml", tmp_path / "configs/gates/week0.yaml")
    return tmp_path


@pytest.mark.parametrize("human", ["", " "])
def test_the_arm_command_refuses_before_it_opens_the_port(root, capsys, human):
    assert main(["arm", "--supervising-human", human, "--root", str(root)]) == 2
    assert capsys.readouterr().out.splitlines() == [
        "REFUSED no supervising human named (S11)",
        "REFUSED week0-18-hb-relay-checks: MISSING",
        "REFUSED week0-19-hb-relay-timeout: MISSING",
    ]
