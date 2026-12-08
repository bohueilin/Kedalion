"""Commissioning follower velocity from synthetic sidecars; no hardware measurements."""

import copy
import json
import shutil
from pathlib import Path

import pytest

from kedalion.bringup.freeze import FREEZE_LOG, RULES, FreezeRefused
from kedalion.evidence.bundle import write_manifest, write_sha256sums
from kedalion.exit_criteria import exit_record_path, load_exit_record, sha256sums_digest
from kedalion.gates.episode_qa import EpisodeQAConfig, evaluate_episode, fill_pilot_thresholds
from kedalion.safety.config import load_yaml
from tests.unit.bringup.test_pilot_freeze import timed_clean_episode

REPO = Path(__file__).resolve().parents[3]
QA_CONFIG = "configs/gates/episode_qa.yaml"
JOINTS = ("shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll")


def capture(offset=0.0):
    rows = []
    for index, (stamp, pan, wrist) in enumerate(
        ((0, 0, 179), (100000000, 2, -179), (300000000, 4, -177))
    ):
        q = {f"{side}_{joint}.pos": offset for side in ("left", "right") for joint in JOINTS}
        q["left_shoulder_pan.pos"] = pan + offset
        q["right_wrist_roll.pos"] = wrist
        q |= {"left_gripper.pos": 100.0 * index, "right_gripper.pos": 0.0}
        rows.append(
            dict(
                tick=index,
                phase="record",
                t_loop_start=stamp,
                q_follower=q,
                read_error=None,
                t_send_end=stamp + 1,
            )
        )
    return rows


@pytest.fixture
def root(tmp_path):
    for rel in ("tools/verify_bundle.py", QA_CONFIG, RULES):
        dest = tmp_path / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, dest)
    return tmp_path


def sidecar(root):
    session = root / "session"
    folder = session / "sidecar"
    folder.mkdir(parents=True, exist_ok=True)
    for index in range(11):
        path = folder / f"episode_{index:06d}.jsonl"
        path.write_text(
            "".join(
                json.dumps(tick | {"episode_index": index}) + "\n"
                for tick in capture(offset=10000 if index == 10 else 0)
            )
        )
    (session / "review.json").write_text(
        json.dumps({str(i): "keep" if i < 10 else "reject" for i in range(11)})
    )
    return session


def test_report_uses_observed_positions_real_dt_unwrap_and_capture_boundaries(root):
    from kedalion.bringup.commissioned_peak import peak_report

    cfg = EpisodeQAConfig.from_yaml(root / QA_CONFIG)
    report = peak_report(
        [capture(), capture(offset=100.0)], cfg, load_yaml(root / RULES)["commissioned_peak"]
    )
    assert report["peak_deg_s"] == pytest.approx(20.8791208791209)
    assert report["threshold_deg_s"] == pytest.approx(26.0989010989011)
    assert report["captures"] == 2 and report["ticks"] == 6


@pytest.mark.parametrize(
    "defect",
    [
        "empty",
        "short",
        "duplicate_time",
        "backward_time",
        "nonfinite",
        "missing_joint",
        "failed_read",
        "no_motion",
        "commissioning_fk",
    ],
)
def test_invalid_capture_cannot_supply_a_commissioned_bound(root, defect):
    from kedalion.bringup.commissioned_peak import peak_report

    rows = copy.deepcopy(capture())
    if defect == "empty":
        rows = []
    elif defect == "short":
        rows = rows[:1]
    elif defect == "duplicate_time":
        rows[1]["t_loop_start"] = rows[0]["t_loop_start"]
    elif defect == "backward_time":
        rows[1]["t_loop_start"] = -1
    elif defect == "nonfinite":
        rows[1]["q_follower"]["right_wrist_roll.pos"] = float("nan")
    elif defect == "missing_joint":
        del rows[1]["q_follower"]["right_elbow_flex.pos"]
    elif defect == "failed_read":
        rows[1]["read_error"] = "TimeoutError"
        rows[1]["t_send_end"] = None
    elif defect == "commissioning_fk":
        rows[1]["flags"] = ["COMMISSIONING_FK"]
    elif defect == "no_motion":
        for row in rows:
            row["q_follower"] = dict(rows[0]["q_follower"])
    with pytest.raises(ValueError):
        peak_report([rows], EpisodeQAConfig.from_yaml(root / QA_CONFIG), {"factor": 1.25})


def test_measure_freeze_binds_sidecars_versions_config_and_applies_margin_once(root):
    from kedalion.bringup.commissioned_peak import CRITERION, freeze_peak, measure

    source, evidence = sidecar(root), root / "evidence"
    record, path, report = measure(root, source, source / "review.json", evidence, "commissioned-1")
    assert record.outcome == "RECORDED" and path.name == CRITERION + ".json"
    assert (evidence / "sidecar_000.jsonl").read_bytes() == (
        source / "sidecar/episode_000000.jsonl"
    ).read_bytes()
    before = EpisodeQAConfig.from_yaml(root / QA_CONFIG)
    entry = freeze_peak(root, evidence, "R. Roe")
    cfg = EpisodeQAConfig.from_yaml(root / QA_CONFIG)
    assert cfg.follower_commissioned_peak_deg_s == pytest.approx(26.0989010989011)
    assert entry["version"] == [before.qa_gate_version, cfg.qa_gate_version]
    assert before.qa_gate_version != cfg.qa_gate_version
    result = evaluate_episode(
        *timed_clean_episode(), fill_pilot_thresholds(cfg, [timed_clean_episode()])
    )
    assert result.metrics["velocity_limit_deg_s"] == report["threshold_deg_s"]
    assert "motion.velocity_prior" not in {f.id for f in result.findings}
    assert (root / FREEZE_LOG).is_file()


@pytest.mark.parametrize(
    "defect",
    ["missing_record", "tampered_sidecar", "changed_config", "changed_rules", "resealed_report"],
)
def test_freeze_refuses_unbound_stale_or_non_derivable_evidence(root, defect):
    from kedalion.bringup.commissioned_peak import CRITERION, freeze_peak, measure

    evidence = root / "evidence"
    session = sidecar(root)
    measure(root, session, session / "review.json", evidence, "commissioned-1")
    record_path = exit_record_path(root, CRITERION)
    if defect == "missing_record":
        record_path.unlink()
    elif defect == "tampered_sidecar":
        with (evidence / "sidecar_000.jsonl").open("a") as handle:
            handle.write("{}\n")
    elif defect == "changed_config":
        path = root / QA_CONFIG
        path.write_text(
            path.read_text().replace("velocity_spike_factor: 1.25", "velocity_spike_factor: 1.5")
        )
    elif defect == "changed_rules":
        with (root / RULES).open("a") as handle:
            handle.write("\n# changed since capture\n")
    elif defect == "resealed_report":
        path = evidence / "peak.json"
        report = json.loads(path.read_bytes())
        report["threshold_deg_s"] = 999.0
        path.write_text(json.dumps(report))
        write_manifest(evidence)
        write_sha256sums(evidence)
        record = load_exit_record(record_path).model_copy(
            update={"sha256sums_digest": sha256sums_digest(evidence)}
        )
        record_path.write_text(record.model_dump_json())
    before = (root / QA_CONFIG).read_bytes()
    with pytest.raises(FreezeRefused):
        freeze_peak(root, evidence, "R. Roe")
    assert (root / QA_CONFIG).read_bytes() == before
    assert not (root / FREEZE_LOG).exists()


def test_cli_measures_and_freezes_without_loading_hardware(root, capsys):
    from kedalion.bringup.commissioned_peak import main

    evidence = root / "evidence"
    common = ["--root", str(root), "--evidence-dir", str(evidence)]
    session = sidecar(root)
    assert (
        main(
            [
                "measure",
                "--session-dir",
                str(session),
                "--review",
                str(session / "review.json"),
                "--run-id",
                "commissioned-cli",
                *common,
            ]
        )
        == 0
    )
    assert "RECORDED" in capsys.readouterr().out
    assert main(["freeze", "--frozen-by", "R. Roe", *common]) == 0
    assert "froze configs/gates/episode_qa.yaml" in capsys.readouterr().out


def test_peak_requires_ten_kept_pilot_episodes(root):
    from kedalion.bringup.commissioned_peak import measure

    session = sidecar(root)
    review = session / "review.json"
    review.write_text(json.dumps({str(i): "keep" if i < 9 else "reject" for i in range(11)}))
    with pytest.raises(ValueError, match="10 kept"):
        measure(root, session, review, root / "evidence", "too-few")
    assert not (root / "evidence").exists()
