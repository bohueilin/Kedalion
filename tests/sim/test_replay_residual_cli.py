"""Exercise the real CLI, state logs, synthetic map records and pinned MuJoCo model."""

import json
from pathlib import Path

import pytest

from kedalion.bringup.supervision import open_session
from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from kedalion.safety.machine import READY_GUARDS, SupervisorMachine
from kedalion.safety.states import Event, Owner, State
from kedalion.sim import replay_prereg_freeze
from tests.sim.test_replay_residual_setup import calibrated as calibrated
from tests.sim.test_replay_residual_setup import identified as identified
from tests.sim.test_replay_residual_setup import planted as planted
from tests.sim.test_replay_residual_setup import root as root
from tests.sim.test_replay_segments import tick
from tests.sim.test_replay_study_inputs import Fixture, put


def build_archive(base, draft, calibration):
    draft = {
        **draft,
        "min_segment_ticks": 2,
        "min_held_out_segments": 1,
        "min_scored_ticks": 2,
    }
    archive = Fixture(base, draft, "TELEOP_RECORD")
    for n, session_id in enumerate(["s-dev", "s-held"]):
        folder = archive.directory / session_id
        record = archive.index["sessions"][session_id]
        archive.update(
            session_id,
            "session_metadata.json",
            lambda m: m.update(calibration_hash=calibration, commissioning=False),
        )
        log = folder / "transitions" / (archive.stem + ".jsonl")
        log.unlink()
        origin = 10_000_000_000 * (n + 1)
        stamps = iter(origin + t for t in [0, 1_000_000, 150_000_000, 160_000_000])
        machine = SupervisorMachine(
            log_path=log, mono_ns=stamps.__next__, wall=lambda: "2030-01-02T12:34:56+00:00"
        )
        open_session(machine, State.TELEOP_RECORD, dict.fromkeys(READY_GUARDS, True))
        machine.fire(Event.ESTOP_PRESSED, Owner.HARDWARE)
        machine.fire(Event.PHYSICAL_RELEASE, Owner.OPERATOR)
        record["transitions_sha256"][log.name] = sha256_hex(log.read_bytes())
        raw = []
        for i in range(4):
            stamp = origin + (i + 1) * 33_333_333
            raw.append(
                tick(
                    i,
                    episode_index=0,
                    t_bus_read_start=stamp,
                    t_bus_read_end=stamp + 20,
                    t_send_start=stamp + 27,
                    t_send_end=stamp + 50,
                )
            )
        raw[-1]["q_follower"]["left_elbow_flex.pos"] = 500.0  # planted residual in degrees
        raw[2]["q_follower"]["left_elbow_flex.pos"] = 10000.0 if n == 0 else 0.0
        sidecar = folder / "sidecar" / "episode_000000.jsonl"
        data = b"".join(canonical_json_line(row) for row in raw)
        sidecar.write_bytes(data)
        record["episodes"][0].update(sidecar_sha256=sha256_hex(data), free_space_ticks=[[0, 3]])
    manifest_hash = put(archive.manifest, archive.index)
    return archive, manifest_hash


def cli_args(root, archive, manifest_hash, report):
    return [
        "--receipt",
        str(archive.receipt),
        "--sha256",
        archive.digest,
        "--inputs",
        str(archive.manifest),
        "--inputs-sha256",
        manifest_hash,
        "--sessions-dir",
        str(archive.directory),
        "--setup-root",
        str(root),
        "--max-substeps",
        "200",
        "--report",
        str(report),
    ]


def test_cli_offline_reproduces_a_failing_held_out_result_and_refuses_edits(
    root, identified, residual_draft, monkeypatch, capsys
):
    from kedalion.sim import replay_residual as cli

    archive, md = build_archive(root / "study", residual_draft, next(iter(identified)))
    report = root / "result.json"
    args = cli_args(root, archive, md, report)
    # Isolate the synthetic checkout from simultaneous package edits.
    monkeypatch.setattr(replay_prereg_freeze, "_source_commit", lambda: "b" * 40)
    assert cli.main(["score", *args]) == 0
    data = report.read_bytes()
    result = json.loads(data)
    assert result["scope"] == "SIMULATION_ONLY"
    assert result["deployment_permission"] == "NONE"
    assert result["scoring_commit"] == "b" * 40
    assert result["inputs_sha256"] == md and result["receipt_sha256"] == archive.digest
    assert result["score"]["outcome"] == "FAIL"
    assert result["score"]["counts"] == {"held_out_sessions": 1, "segments": 1, "scored_ticks": 3}
    assert 200 < result["score"]["joints"]["left_elbow_flex.pos"]["rms_deg"] < 500
    assert result["sessions"][0]["split"] == "development"
    assert result["sessions"][0]["episodes"][0]["scored_ticks"] == 0
    assert result["sessions"][1]["episodes"][0]["scored_ticks"] == 3
    assert result["setup"]["engine"]["mj_version_string"] == "3.17.0"
    assert str(root).encode() not in data and b"fixture-serial" not in data
    assert sha256_hex(data) in capsys.readouterr().out
    assert cli.main(["score", *args]) == 2 and report.read_bytes() == data
    assert cli.main(["verify", *args]) == 0
    result["score"]["outcome"] = "PASS"
    put(report, result)
    assert cli.main(["verify", *args]) == 2
    assert "differs" in capsys.readouterr().err
    report.unlink()
    altered = list(args)
    altered[altered.index("--max-substeps") + 1] = "1"
    assert cli.main(["score", *altered]) == 2 and not report.exists()


@pytest.mark.parametrize(
    "fault", ["shipped-maps", "changed-manifest", "bad-receipt", "work-budget"]
)
def test_cli_refuses_before_publishing(root, calibrated, residual_draft, monkeypatch, fault):
    from kedalion.evidence.canonical import canonical_digest
    from kedalion.sim import replay_residual as cli

    monkeypatch.setattr(replay_prereg_freeze, "_source_commit", lambda: "b" * 40)
    archive, md = build_archive(root / "study", residual_draft, canonical_digest(calibrated))
    report = root / "no-report.json"
    args = cli_args(root, archive, md, report)
    if fault == "changed-manifest":
        Path(archive.manifest).write_bytes(archive.manifest.read_bytes() + b"\n")
    if fault == "bad-receipt":
        args[args.index("--sha256") + 1] = "0" * 64
    if fault == "work-budget":
        args[args.index("--max-substeps") + 1] = "0"
    assert cli.main(["score", *args]) == 2
    assert not report.exists()
