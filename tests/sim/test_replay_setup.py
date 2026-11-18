"""Public replay setup (G6): the check other groups run and the inputs they store. Sim-only."""

import hashlib
import json
import math
import shutil
from pathlib import Path

import pytest
import yaml

from kedalion.sim.model import MOTORS
from kedalion.sim.replay_setup import build_replay


@pytest.fixture(autouse=True)
def _at_repo_root(repo_root, monkeypatch):
    monkeypatch.chdir(repo_root)  # default config paths are repo-relative


def _sha(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _frame(**deg: float) -> dict[str, float]:
    keys = [f"{arm}_{m}" for arm in ("left", "right") for m in MOTORS]
    return {f"{key}.pos": deg.get(key, 0.0) for key in keys}


def test_build_replay_checks_frames_and_names_its_inputs(tmp_path, full_turn_calibration):
    calibration = tmp_path / "calib.json"
    calibration.write_text(json.dumps(full_turn_calibration), encoding="utf-8")
    setup = build_replay(
        "bimanual",
        {"left": calibration, "right": calibration},
        base_offset_m=[0.0, -0.4, 0.0],  # test placement only (as in the cage CLI test)
        right_yaw_rad=0.0,
        payload_kg=0.0,
    )
    assert setup.violations(_frame()) == []
    pan = math.degrees(0.6)  # computed (Task 6.6): the fixed jaws interpenetrate
    swung = _frame(left_shoulder_pan=pan, right_shoulder_pan=-pan)
    assert "cage:gripper_gripper" in setup.violations(swung)
    assert setup.cage_response(swung) == "HOLD"
    import mujoco

    from kedalion.sim.engine import engine_record
    from kedalion.sim.hygiene import ModelSettings

    assert setup.inputs == {
        "engine": engine_record(),
        "mujoco_version": mujoco.__version__,
        "menagerie_commit": ModelSettings.from_yaml("configs/sim/cage.yaml").menagerie_commit,
        "xml_sha256": _sha("third_party/menagerie/robotstudio_so101/so101.xml"),
        "sim_config_sha256": _sha("configs/sim/cage.yaml"),
        "joint_mapping_sha256": _sha("configs/sim/joint_mapping.yaml"),
        "calibration_sha256": {"left": _sha(calibration), "right": _sha(calibration)},
        "arms": "bimanual",
        "right_base_offset_m": [0.0, -0.4, 0.0],
        "right_base_yaw_rad": 0.0,
        "payload_kg": 0.0,
    }


def test_build_replay_refuses_tbd_values(tmp_path, full_turn_calibration):
    calibration = tmp_path / "calib.json"
    calibration.write_text(json.dumps(full_turn_calibration), encoding="utf-8")
    both = {"left": calibration, "right": calibration}
    with pytest.raises(ValueError, match="payload_kg is TBD-measure"):
        build_replay("bimanual", both, base_offset_m=[0.0, -0.4, 0.0], right_yaw_rad=0.0)
    with pytest.raises(ValueError, match="right_base_yaw_rad are TBD-measure"):
        build_replay("bimanual", both, payload_kg=0.0)


def test_xml_content_changes_the_recorded_input_identity(tmp_path, full_turn_calibration):
    model_dir = tmp_path / "model"
    shutil.copytree("third_party/menagerie/robotstudio_so101", model_dir)
    xml = model_dir / "so101.xml"
    config = yaml.safe_load(Path("configs/sim/cage.yaml").read_text())
    config["model"]["xml"] = str(xml)
    sim_config = tmp_path / "cage.yaml"
    sim_config.write_text(yaml.safe_dump(config))
    calibration = tmp_path / "calib.json"
    calibration.write_text(json.dumps(full_turn_calibration))
    first = build_replay("left", {"left": calibration}, sim_config=sim_config, payload_kg=0.0)
    first_xml_hash = _sha(xml)
    xml.write_bytes(xml.read_bytes() + b"\n<!-- test-only model revision -->\n")
    second = build_replay("left", {"left": calibration}, sim_config=sim_config, payload_kg=0.0)
    assert first.inputs["xml_sha256"] == first_xml_hash
    assert second.inputs["xml_sha256"] == _sha(xml)
    assert first.inputs["xml_sha256"] != second.inputs["xml_sha256"]
    assert first.inputs["sim_config_sha256"] == second.inputs["sim_config_sha256"]


def test_replay_inputs_name_runtime_and_model_version(tmp_path, full_turn_calibration):
    import mujoco

    from kedalion.sim.hygiene import ModelSettings
    from kedalion.sim.replay_setup import build_replay

    calibration = tmp_path / "calib.json"
    calibration.write_text(json.dumps(full_turn_calibration))
    setup = build_replay("left", {"left": calibration}, payload_kg=0)
    assert setup.inputs["mujoco_version"] == mujoco.__version__
    assert (
        setup.inputs["menagerie_commit"]
        == ModelSettings.from_yaml("configs/sim/cage.yaml").menagerie_commit
    )
