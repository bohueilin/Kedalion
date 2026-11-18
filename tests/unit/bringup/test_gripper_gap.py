import json
import shutil
from pathlib import Path

import pytest
import yaml

from kedalion.bringup.freeze import FREEZE_LOG, RULES, FreezeRefused, set_value
from kedalion.bringup.gripper_gap import (
    CAGE,
    CRITERION,
    MAPPING,
    freeze_gap,
    gap_report,
    main,
    measure,
    replay_setup,
)
from kedalion.gates.episode_qa import write_sidecar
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
    for rel in (
        "tools/verify_bundle.py",
        CAGE,
        MAPPING,
        RULES,
        "configs/robots/rig.yaml",
        "configs/robots/ports.yaml",
    ):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, root / rel)
    text = (root / CAGE).read_text(encoding="utf-8")
    for keys, value in PLACEMENT.items():
        text = set_value(text, keys, value, "test placement")
    (root / CAGE).write_text(text, encoding="utf-8")
    mapping = (root / MAPPING).read_text(encoding="utf-8")
    (root / MAPPING).write_text(mapping.replace("identity-assumption", "identified"))
    from kedalion.bringup.evidence import record_measurement, seal_measurement
    from kedalion.bringup.joint_map import criterion, unit_binding
    from kedalion.sim.model import load_unit_maps

    (root / "third_party").symlink_to(REPO / "third_party", target_is_directory=True)
    ports = root / "configs/robots/ports.yaml"
    ports.write_text(ports.read_text().replace("serial: TBD-measure", "serial: fixture-serial"))
    full = {
        m: {"id": i + 1, "drive_mode": 0, "homing_offset": 0, "range_min": 0, "range_max": 4095}
        for i, m in enumerate(MOTORS)
    }
    raw = yaml.safe_load((root / MAPPING).read_bytes())
    for side, unit in load_unit_maps(root / MAPPING).items():
        path = root / "calibration" / f"kd_follower_{side}.json"
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(full))
        evidence = root / f"accepted-{side}"
        report = {
            "binding": unit_binding(root, side),
            "map": {m: getattr(unit, m).model_dump() for m in MOTORS},
        }
        seal_measurement(evidence, {"joint_map.json": report})
        record_measurement(
            root,
            evidence,
            criterion=criterion(side),
            threshold=15.0,
            unit="mm",
            comparator="<=",
            run_id=f"map-{side}",
            measured_value=0.0,
            supervising_human="Fixture",
            label="doc-stated Table 9 fixture",
        )
        raw["units"][side].update(
            evidence=f"exit/{criterion(side)}.json", evidence_dir=evidence.name
        )
    (root / MAPPING).write_text(yaml.safe_dump(raw))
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
    with pytest.raises(ValueError, match="joint-map.*PASS"):
        gap_report([(frames, meta)], replay_setup(root, calibrations), 1)


def demos(tmp_path, n=100, passed=100):
    """n Gate 1 sidecars of which the first `passed` are PASS; episode 7 swings closest."""
    session = tmp_path / "session"
    lines = []
    for k in range(n):
        write_sidecar(
            session / "gate1" / f"episode_{k:06d}", *episode(k, [0.0, 29.0 if k == 7 else 0.0])
        )
        lines.append({"episode_index": k, "verdict": "PASS" if k < passed else "HOLD"})
    ledger = "".join(json.dumps(line) + "\n" for line in lines)
    (session / "gate1_ledger.jsonl").write_text(ledger, encoding="utf-8")
    return session


def test_measure_then_freeze_writes_the_minimum_with_a_new_config_version(
    root, calibrations, tmp_path, monkeypatch
):
    evidence = tmp_path / "archive" / "gap"
    record, path, report = measure(root, demos(tmp_path), calibrations, evidence, "block1-gap-1")
    assert (record.outcome, path.name) == ("RECORDED", f"{CRITERION}.json")
    assert report["at"]["episode_index"] == 7 and len(report["episodes"]) == 100
    from kedalion.bringup.joint_map import require_identified_unit
    from kedalion.sim import engine
    from kedalion.sim.model import load_unit_maps

    with monkeypatch.context() as patched:
        patched.setattr(engine, "platform_label", lambda: "other fixture machine")
        # Earlier physical map observations still verify on this host.
        for side, unit in load_unit_maps(root / MAPPING).items():
            require_identified_unit(root, side, unit)
        with pytest.raises(FreezeRefused, match=r"changed since: \['engine'\]"):
            freeze_gap(root, evidence, "R. Roe")
        assert json.loads(path.read_bytes())["outcome"] == "RECORDED"
        assert not (root / FREEZE_LOG).exists()
    entry = freeze_gap(root, evidence, "R. Roe")
    cfg = CageConfig.from_yaml(root / CAGE)
    assert entry["version"] == ["cage-v0.1.0", "cage-v0.2.0"]
    assert cfg.gripper_gripper_min_observed_m == report["min_observed_m"]
    assert cfg.hold_m("gripper_gripper") == report["threshold_m"]
    assert CRITERION in (root / CAGE).read_text(encoding="utf-8")  # cited on the value's line
    with pytest.raises(FreezeRefused, match="changed since: \\['sim_config_sha256'\\]"):
        freeze_gap(root, evidence, "R. Roe")


def test_measure_and_freeze_refuse_short_or_failed_evidence(root, calibrations, tmp_path):
    with pytest.raises(ValueError, match="99 Gate 1 PASS episodes < 100"):
        measure(root, demos(tmp_path, passed=99), calibrations, tmp_path / "short", "r-1")
    evidence = tmp_path / "archive" / "gap"
    with pytest.raises(FreezeRefused, match="no exit record"):
        freeze_gap(root, evidence, "R. Roe")
    measure(root, demos(tmp_path / "second"), calibrations, evidence, "block1-gap-1")
    ticks = evidence / "episode_000007.ticks.jsonl"
    ticks.write_bytes(ticks.read_bytes()[:-1])
    args = ["freeze", "--evidence-dir", str(evidence), "--frozen-by", "R. Roe", "--root", str(root)]
    assert main(args) == 2
    assert not (root / FREEZE_LOG).exists()
    assert CageConfig.from_yaml(root / CAGE).gripper_gripper_min_observed_m is None


@pytest.mark.parametrize("side", ["left", "right"])
def test_gap_setup_requires_both_units_pass_evidence_not_status_only(root, calibrations, side):
    (root / "exit" / f"block1-17-joint-map-{side}.json").unlink()
    with pytest.raises(ValueError, match="joint-map.*PASS|joint-map.*exit record"):
        replay_setup(root, calibrations)
