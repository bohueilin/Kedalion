"""Task 7.49: replay PASS demonstrations; never freeze a capped warning."""

import json
import shutil
from pathlib import Path

import pytest

from kedalion.bringup.clamp_warning import (
    CRITERION,
    LIMITS,
    freeze_warning,
    main,
    measure,
    warning_report,
)
from kedalion.bringup.freeze import FREEZE_LOG, RULES, FreezeRefused
from kedalion.gates.episode_qa import write_sidecar
from kedalion.gates.planted import clean_episode
from kedalion.safety.config import load_yaml
from kedalion.safety.limiter import LimitsConfig

REPO = Path(__file__).resolve().parents[3]


def episodes(n=100, ticks=101, dense=False):
    template, meta = clean_episode()
    series = []
    for i in range(ticks):
        raw = 6.0 * i if dense else [0.0, 6.0, 9.0, 12.0][min(i, 3)]
        series.append(
            template[0].model_copy(
                update={
                    "frame_index": i,
                    "t_loop_start_s": i / 30,
                    "q_follower_deg": {"left_shoulder_pan": 0.0},
                    "a_raw": {"left_shoulder_pan": raw},
                    "a_clamped": {"left_shoulder_pan": raw},
                }
            )
        )
    return [(series, meta.model_copy(update={"episode_index": k})) for k in range(n)]


@pytest.fixture
def root(tmp_path):
    for rel in ("tools/verify_bundle.py", LIMITS, RULES):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, tmp_path / rel)
    import yaml

    path = tmp_path / LIMITS
    data = yaml.safe_load(path.read_bytes())
    cfg = LimitsConfig.model_validate(data)
    keys = [
        f"{arm.removeprefix('follower_')}_{m}"
        for arm, motors in cfg.park.rest_pose.items()
        for m in motors
    ]
    data["measured_caps"] = {mode: cfg.caps_for_mode(mode, keys) for mode in cfg.modes}
    path.write_text(yaml.safe_dump(data))
    return tmp_path


def session(root, dense=False):
    path = root / "session"
    rows = []
    for ticks, meta in episodes(dense=dense):
        write_sidecar(path / "gate1" / f"episode_{meta.episode_index:06d}", ticks, meta)
        rows.append({"episode_index": meta.episode_index, "verdict": "PASS"})
    (path / "gate1_ledger.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    return path


def test_measure_and_freeze_replays_each_episode_from_its_first_position(root):
    source = session(root)
    evidence = root / "evidence"
    record, path, report = measure(root, source, evidence, "warning-1")
    assert (record.outcome, path.name) == ("RECORDED", CRITERION + ".json")
    assert (report["p999"], report["threshold"], report["cap"], report["capped"]) == (
        3,
        5,
        9,
        False,
    )
    assert (report["episodes"], report["ticks"]) == (100, 10100)
    assert report["counts"][:6] == [0, 1, 2, 3, 3, 3]
    assert report["counts"][101:107] == [0, 1, 2, 3, 3, 3]
    assert (evidence / "gate1_ledger.jsonl").read_bytes() == (
        source / "gate1_ledger.jsonl"
    ).read_bytes()
    entry = freeze_warning(root, evidence, "R. Roe")
    cfg = LimitsConfig.from_yaml(root / LIMITS)
    assert cfg.clamp_monitor.warning_clamped_ticks_in_window == 5
    assert entry["version"] == ["limits-v0.1.0", "limits-v0.2.0"]
    assert (root / FREEZE_LOG).is_file()


def test_capped_demonstrations_are_recorded_but_refuse_freeze(root, capsys):
    source, evidence = session(root, dense=True), root / "evidence"
    before = (root / LIMITS).read_bytes()
    _, _, report = measure(root, source, evidence, "warning-capped")
    assert (report["p999"], report["threshold"], report["cap"], report["capped"]) == (
        30,
        9,
        9,
        True,
    )
    assert (
        main(
            [
                "freeze",
                "--root",
                str(root),
                "--evidence-dir",
                str(evidence),
                "--frozen-by",
                "R. Roe",
            ]
        )
        == 2
    )
    assert "AUTONOMOUS caps are below the demonstrated speed" in capsys.readouterr().out
    assert (root / LIMITS).read_bytes() == before
    assert not (root / FREEZE_LOG).exists()


def test_only_latest_pass_admissions_count_and_too_few_refuse(root, capsys):
    source = root / "session"
    source.mkdir()
    rows = [dict(episode_index=k, verdict="PASS") for k in range(100)]
    rows.append(dict(episode_index=99, verdict="HOLD"))
    (source / "gate1_ledger.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    evidence = root / "evidence"
    assert (
        main(
            [
                "measure",
                "--root",
                str(root),
                "--session-dir",
                str(source),
                "--evidence-dir",
                str(evidence),
                "--run-id",
                "short",
            ]
        )
        == 2
    )
    assert "99" in capsys.readouterr().out
    assert not evidence.exists()
    with pytest.raises(ValueError, match="10000"):
        warning_report(
            episodes(ticks=99),
            LimitsConfig.from_yaml(root / LIMITS),
            load_yaml(root / RULES)["clamp_warning"],
        )


def test_changed_caps_refuse_freeze_even_without_a_version_bump(root):
    source, evidence = session(root), root / "evidence"
    measure(root, source, evidence, "warning-change")
    path = root / LIMITS
    path.write_text(path.read_text().replace("arm: 3.0", "arm: 4.0"))
    before = path.read_bytes()
    with pytest.raises(FreezeRefused, match="limits.*changed"):
        freeze_warning(root, evidence, "R. Roe")
    assert path.read_bytes() == before
    assert not (root / FREEZE_LOG).exists()


@pytest.mark.parametrize("command", ["measure", "freeze"])
def test_warning_refuses_before_speed_freeze(root, capsys, command):
    import yaml

    path = root / LIMITS
    data = yaml.safe_load(path.read_bytes())
    data["measured_caps"] = "TBD-measure"
    path.write_text(yaml.safe_dump(data))
    args = [command, "--root", str(root), "--evidence-dir", str(root / "absent")]
    args += (
        ["--session-dir", str(root / "session"), "--run-id", "x"]
        if command == "measure"
        else ["--frozen-by", "Owner"]
    )
    assert main(args) == 2
    assert "run Task 7.50 first" in capsys.readouterr().out
    assert not (root / "absent").exists()


@pytest.mark.parametrize("dense", [False, True])
def test_dry_run_uses_kept_pilot_without_writing_record_or_freeze(root, capsys, dense):
    source = root / "pilot"
    for ticks, meta in episodes(n=11, ticks=1001, dense=dense):
        write_sidecar(source / "gate1" / f"episode_{meta.episode_index:06d}", ticks, meta)
    review = source / "review.json"
    review.write_text(json.dumps({str(i): "keep" if i < 10 else "reject" for i in range(11)}))
    before = (root / LIMITS).read_bytes()
    assert (
        main(
            [
                "measure",
                "--dry-run",
                "--root",
                str(root),
                "--session-dir",
                str(source),
                "--review",
                str(review),
            ]
        )
        == 0
    )
    output = capsys.readouterr().out
    assert '"capped": ' + str(dense).lower() in output
    assert "DRY_RUN" in output
    assert not (root / "exit").exists()
    assert not (root / FREEZE_LOG).exists()
    assert (root / LIMITS).read_bytes() == before
