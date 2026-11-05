"""`kedalion cage hygiene|replay` end to end. Sim-only; no hardware."""

import json
import math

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


def test_clean_bimanual_episode_exits_0(tmp_path, capsys, full_turn_calibration):
    frames = [_bimanual(), _bimanual(left_shoulder_pan=10.0)]
    calib, episode = _files(tmp_path, full_turn_calibration, frames)
    code = main(["cage", "replay", episode, "--arms", "bimanual", *calib, *BASE, *NO_OBJECT])
    out = json.loads(capsys.readouterr().out)
    assert code == 0
    assert (out["summary"]["n_frames"], out["summary"]["m_frames_violating"]) == (2, 0)
    assert "0 of 1 recorded episodes (2 frames)" in out["claim"]
    assert out["claim"].endswith("Sim-only.")
    assert out["provenance"]["right_base_offset_m"] == [0.0, -0.4, 0.0]


def test_arms_swung_together_exit_1(tmp_path, capsys, full_turn_calibration):
    pan = math.degrees(0.6)  # computed: the fixed jaws interpenetrate
    frames = [_bimanual(left_shoulder_pan=pan, right_shoulder_pan=-pan)]
    calib, episode = _files(tmp_path, full_turn_calibration, frames)
    code = main(["cage", "replay", episode, "--arms", "bimanual", *calib, *BASE, *NO_OBJECT])
    report = json.loads(capsys.readouterr().out)["episodes"][0]["report"]
    assert code == 1
    assert report["by_reason"]["cage:gripper_gripper"] == 1
    assert report["by_reason"]["contact:arm_arm"] == 1


def test_tbd_base_transform_is_refused(tmp_path, capsys, full_turn_calibration):
    calib, episode = _files(tmp_path, full_turn_calibration, [_bimanual()])
    code = main(["cage", "replay", episode, "--arms", "bimanual", *calib, *NO_OBJECT])
    assert code == 2
    assert "right_base_offset_m / right_base_yaw_rad are TBD-measure" in capsys.readouterr().err


def test_tbd_payload_is_refused(tmp_path, capsys, full_turn_calibration):
    calib, episode = _files(tmp_path, full_turn_calibration, [{f"{m}.pos": 0.0 for m in MOTORS}])
    code = main(["cage", "replay", episode, "--arms", "left", *calib])
    assert code == 2
    assert "payload_kg is TBD-measure" in capsys.readouterr().err
