"""`kedalion qa`: verdict lines, recorded/admitted counts, canonical gate records."""

import json
from pathlib import Path

from kedalion.cli import main
from kedalion.evidence.canonical import canonical_json_bytes, sha256_hex
from kedalion.gates.episode_qa import EpisodeQAConfig, evaluate_episode_dir, gate_record
from kedalion.gates.planted import write_fixture_set

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "gates" / "episode_qa_v1.yaml"


def test_qa_admits_the_clean_control_and_quarantines_a_planted_defect(tmp_path, capsys):
    paths = write_fixture_set(tmp_path / "episodes")
    out = tmp_path / "records"
    argv = ["qa", str(paths["clean_control"]), str(paths["stale_calibration_hash"])]
    assert main([*argv, "--config", str(CONFIG), "--out", str(out)]) == 1
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].startswith("clean_control CONDITIONAL config.not_evaluated")
    assert lines[1].startswith("stale_calibration_hash INVALID_EVIDENCE calibration.hash")
    assert lines[2] == "recorded=2 admitted=1 quarantined=1"
    stored = (out / "clean_control.gate1.json").read_bytes()
    record = json.loads(stored)
    assert stored == canonical_json_bytes(record) + b"\n"
    assert (record["verdict"], record["admitted"]) == ("CONDITIONAL", True)
    assert record["config_sha256"] == sha256_hex(CONFIG.read_bytes())
    assert record["qa_gate_version"] == "gate1-v0.1.0"


def test_qa_exits_zero_when_every_episode_is_admitted(tmp_path, capsys):
    paths = write_fixture_set(tmp_path)
    assert main(["qa", str(paths["clean_control"]), "--config", str(CONFIG)]) == 0
    assert capsys.readouterr().out.splitlines()[-1] == "recorded=1 admitted=1 quarantined=0"


def test_unreadable_sidecar_is_invalid_evidence(tmp_path, capsys):
    (tmp_path / "empty").mkdir()
    assert main(["qa", str(tmp_path / "empty"), "--config", str(CONFIG)]) == 1
    assert capsys.readouterr().out.splitlines()[0] == "empty INVALID_EVIDENCE sidecar.unreadable"


def test_gate_record_is_a_pure_function_of_stored_bytes(tmp_path):
    paths = write_fixture_set(tmp_path)
    cfg = EpisodeQAConfig.from_yaml(CONFIG)
    records = [
        canonical_json_bytes(
            gate_record(evaluate_episode_dir(paths["dropped_frames"], cfg), "0" * 64)
        )
        for _ in range(2)
    ]
    assert records[0] == records[1]
    assert json.loads(records[0])["verdict"] == "HOLD"
