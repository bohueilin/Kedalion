import json
from pathlib import Path

import pytest

from kedalion.cli import main
from kedalion.experiments.spec import spec_file_bytes
from kedalion.gates.gate2_thresholds import Gate2Thresholds
from kedalion.gates.planted_gate2 import fixture_spec

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "gates" / "promotion.yaml"
SPEC = fixture_spec(Gate2Thresholds.from_yaml(CONFIG))


def _draft(tmp_path: Path, **overrides: object) -> Path:
    data = dict(SPEC.model_dump(mode="json"), **overrides)
    path = tmp_path / f"draft-{len(overrides)}.json"
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return path


def test_freeze_then_check(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    frozen = tmp_path / "experiments" / "fixture-stage-a.json"
    assert main(["prereg", "freeze", str(_draft(tmp_path)), str(frozen)]) == 0
    assert capsys.readouterr().out == SPEC.digest() + "\n"
    assert frozen.read_bytes() == spec_file_bytes(SPEC)
    assert main(["prereg", "check", str(_draft(tmp_path)), str(frozen)]) == 0
    assert capsys.readouterr().out == SPEC.digest() + "\n"


def test_freeze_over_a_different_spec_exits_1(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    frozen = tmp_path / "s.json"
    assert main(["prereg", "freeze", str(_draft(tmp_path)), str(frozen)]) == 0
    capsys.readouterr()
    assert main(["prereg", "freeze", str(_draft(tmp_path, success_k_min=22)), str(frozen)]) == 1
    assert "FrozenSpecMismatch" in capsys.readouterr().err


def test_check_of_an_edited_spec_exits_1(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    frozen = tmp_path / "s.json"
    main(["prereg", "freeze", str(_draft(tmp_path)), str(frozen)])
    capsys.readouterr()
    assert main(["prereg", "check", str(_draft(tmp_path, success_k_min=22)), str(frozen)]) == 1
    assert "differs from frozen file s.json" in capsys.readouterr().err


def test_invalid_draft_exits_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    bad = _draft(tmp_path, timeout_factor=9.0)
    assert main(["prereg", "freeze", str(bad), str(tmp_path / "s.json")]) == 2
    assert "invalid spec" in capsys.readouterr().err
    assert not (tmp_path / "s.json").exists()
