from pathlib import Path

import pytest

from kedalion.safety.config import TBD, NotMeasuredError, load_yaml, measured


def test_measured_passes_numbers_through() -> None:
    assert measured(3, "x") == 3.0


def test_measured_refuses_tbd_and_names_the_key() -> None:
    with pytest.raises(NotMeasuredError, match=r"park\.timeout_s is TBD-measure"):
        measured(TBD, "park.timeout_s")


def test_load_yaml_requires_schema_version_1(tmp_path: Path) -> None:
    path = tmp_path / "x.yaml"
    path.write_text("schema_version: 2\n", encoding="utf-8")
    with pytest.raises(ValueError, match="schema_version: 1"):
        load_yaml(path)
    path.write_text("schema_version: 1\nloop_hz: 30\n", encoding="utf-8")
    assert load_yaml(path) == {"schema_version": 1, "loop_hz": 30}
