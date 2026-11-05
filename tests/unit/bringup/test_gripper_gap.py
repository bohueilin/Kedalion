import json
import shutil
from pathlib import Path

import pytest

from kedalion.bringup.freeze import RULES, set_value
from kedalion.bringup.gripper_gap import CAGE, MAPPING, gap_report, replay_setup
from kedalion.gates.planted import clean_episode
from kedalion.sim.cage import CageConfig
from kedalion.sim.model import MOTORS

REPO = Path(__file__).resolve().parents[3]
PLACEMENT = {  # test placement only (as in G6's replay setup test)
    ("model", "right_base_offset_m"): [0.0, -0.4, 0.0],
    ("model", "right_base_yaw_rad"): 0.0,
    ("replay", "payload_kg"): 0.0,
}


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.chdir(REPO)  # the model path in configs/sim/cage.yaml is repo-relative
    root = tmp_path / "repo"
    for rel in ("tools/verify_bundle.py", CAGE, MAPPING, RULES):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, root / rel)
    text = (root / CAGE).read_text(encoding="utf-8")
    for keys, value in PLACEMENT.items():
        text = set_value(text, keys, value, "test placement")
    (root / CAGE).write_text(text, encoding="utf-8")
    mapping = (root / MAPPING).read_text(encoding="utf-8")
    (root / MAPPING).write_text(mapping.replace("identity-assumption", "identified"))
    return root


@pytest.fixture
def calibrations(tmp_path):
    """Test calibration: every motor spans the whole encoder (as G6's full_turn_calibration)."""
    full = {
        m: {"id": i + 1, "drive_mode": 0, "homing_offset": 0, "range_min": 0, "range_max": 4095}
        for i, m in enumerate(MOTORS)
    }
    path = tmp_path / "calibration.json"
    path.write_text(json.dumps(full), encoding="utf-8")
    return {"left": path, "right": path}


def pose(pan: float) -> dict[str, float]:
    """Both arms at zero but the shoulder pans, swung toward each other by `pan` degrees."""
    joints = {f"{arm}_{motor}": 0.0 for arm in ("left", "right") for motor in MOTORS}
    return joints | {"left_shoulder_pan": pan, "right_shoulder_pan": -pan}


def episode(k, pans):
    """G4's clean control as episode k, its first frames at the given pan angles."""
    ticks, meta = clean_episode()
    frames = [ticks[i].model_copy(update={"q_follower_deg": pose(p)}) for i, p in enumerate(pans)]
    return frames, meta.model_copy(update={"episode_index": k})


def test_gap_report_takes_the_closest_jaws_and_derives_the_s9_threshold(root, calibrations):
    setup = replay_setup(root, calibrations)
    frames, meta = episode(3, [0.0, 29.0])
    report = gap_report([(frames, meta)], setup, 1)
    cfg = CageConfig.from_yaml(root / CAGE)
    assert report["at"] == {"episode_index": 3, "frame_index": 1}
    assert 0.0 < report["min_observed_m"] < report["query_cap_m"]
    margin, floor = cfg.gripper_gripper_demo_margin_m, cfg.gripper_gripper_floor_m
    assert report["threshold_m"] == max(floor, report["min_observed_m"] - margin)  # Table 8a S9
    with pytest.raises(ValueError, match="1 Gate 1 PASS episodes < 2"):
        gap_report([(frames, meta)], setup, 2)
    with pytest.raises(ValueError, match="no accepted demo brings the jaws within"):
        gap_report([(frames[:1], meta)], setup, 1)  # zero pans: beyond the query cap
    (root / MAPPING).write_text((REPO / MAPPING).read_text(encoding="utf-8"), encoding="utf-8")
    with pytest.raises(ValueError, match="joint mapping not identified"):
        gap_report([(frames, meta)], replay_setup(root, calibrations), 1)
