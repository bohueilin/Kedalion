"""`kedalion cage hygiene|replay` end to end. Sim-only; no hardware."""

import json

import pytest

from kedalion.cli import main
from kedalion.sim.model import MOTORS

BASE = ["--base-offset-m", "0", "-0.4", "0", "--right-yaw-rad", "0"]  # test placement only
NO_OBJECT = ["--payload-kg", "0"]


@pytest.fixture(autouse=True)
def _at_repo_root(repo_root, monkeypatch):
    monkeypatch.chdir(repo_root)  # default config paths are repo-relative


def _bimanual(**deg: float) -> dict[str, float]:
    keys = [f"{arm}_{m}" for arm in ("left", "right") for m in MOTORS]
    return {f"{key}.pos": deg.get(key, 0.0) for key in keys}


def _files(tmp_path, calibration, frames):
    calib = tmp_path / "calib.json"
    calib.write_text(json.dumps(calibration), encoding="utf-8")
    episode = tmp_path / "episode.jsonl"
    episode.write_text("".join(json.dumps(f) + "\n" for f in frames), encoding="utf-8")
    return ["--calibration", f"left={calib}", "--calibration", f"right={calib}"], str(episode)


def test_hygiene_passes_and_is_labelled_sim_only(capsys):
    assert main(["cage", "hygiene"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert (out["scope"], out["passed"]) == ("SIMULATION_ONLY", True)
    assert out["evidence_scope"]["schema_version"] == 1
