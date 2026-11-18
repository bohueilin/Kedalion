"""A saved raw episode retains SidecarRobot phase, episode and tick identity through Gate 1."""

from copy import deepcopy

import pytest

from kedalion.bringup.admission import admit_episode, admitted_episodes
from kedalion.bringup.gate1_sidecar import episode_meta, gate1_episode, gate1_ticks
from kedalion.evidence.canonical import canonical_json_line, strict_json_loads
from kedalion.gates.episode_qa import (
    evaluate_episode_dir,
    fill_pilot_thresholds,
    load_sidecar,
    sidecar_line,
)
from kedalion.gates.verdicts import Gate1Verdict
from tests.unit.bringup.test_gate1_records import FPS, QA, REPO, record_episode, session_records


@pytest.fixture
def recorded(tmp_path, fake_bimanual, step_clock):
    rows, robot = record_episode(tmp_path, fake_bimanual, step_clock)
    fields = session_records(robot)
    pilot = (gate1_ticks(rows, FPS, ["wrist_left"]), episode_meta(rows, **fields))
    cfg = fill_pilot_thresholds(QA, [pilot])
    assert gate1_episode(rows, tmp_path / "control", cfg, **fields).verdict is Gate1Verdict.PASS
    return rows, fields, cfg


@pytest.mark.parametrize(
    "change,match",
    [
        ("all_foreign", "episode"),
        ("one_foreign", "episode"),
        ("reset", "phase"),
        ("duplicate", "tick"),
        ("gap", "tick"),
        ("starts_late", "tick"),
        ("swap", "tick"),
        ("boolean_tick", "tick"),
        ("boolean_episode", "episode"),
        ("negative_episode", "episode"),
        ("float_index", "episode"),
        ("missing_phase", "phase"),
        ("missing_episode", "episode"),
        ("missing_tick", "tick"),
        ("all_unkeyed", "phase"),
        ("non_object", "object"),
    ],
)
def test_substitution_never_writes_a_gate1_projection_of_another_recorded_source(
    recorded, tmp_path, change, match
):
    rows, fields, cfg = recorded
    if change == "all_foreign":
        for row in rows:
            row["episode_index"] = 99
    elif change == "one_foreign":
        rows[11]["episode_index"] = 99
    elif change == "reset":
        rows[11]["phase"] = "reset"
    elif change == "duplicate":
        rows[11]["tick"] = rows[10]["tick"]
    elif change == "gap":
        del rows[11]
    elif change == "starts_late":
        del rows[0]
    elif change == "swap":
        rows[5]["tick"], rows[6]["tick"] = rows[6]["tick"], rows[5]["tick"]
    elif change == "boolean_tick":
        rows[1]["tick"] = True
    elif change == "boolean_episode":
        rows[1]["episode_index"] = False
    elif change == "negative_episode":
        rows[1]["episode_index"] = -1
    elif change == "float_index":
        rows[1]["episode_index"] = 0.0
    elif change.startswith("missing_"):
        del rows[11][
            {"missing_phase": "phase", "missing_episode": "episode_index", "missing_tick": "tick"}[
                change
            ]
        ]
    elif change == "all_unkeyed":
        rows = [
            {k: v for k, v in row.items() if k not in {"phase", "tick", "episode_index"}}
            for row in rows
        ]
    else:
        rows[1] = None
    target = tmp_path / "g1"
    result = gate1_episode(rows, target, cfg, **fields)
    assert result.verdict is Gate1Verdict.INVALID_EVIDENCE
    assert [f.id for f in result.findings] == ["sidecar.convert"]
    assert match in result.findings[0].message.lower()
    assert not target.exists()


def test_projection_only_checks_record_consistency_even_without_an_external_episode_id(recorded):
    rows, _, _ = recorded
    for row in rows:
        row["episode_index"] = 99
    assert len(gate1_ticks(rows, FPS, ["wrist_left"])) == len(rows)
    rows[-1]["episode_index"] = 100
    with pytest.raises(ValueError, match="episode"):
        gate1_ticks(rows, FPS, ["wrist_left"])


def test_recorded_length_binds_the_independent_dataset_count_and_rechecks_converted_tail(
    recorded, tmp_path
):
    rows, fields, cfg = recorded
    target = tmp_path / "gate1"
    result = gate1_episode(rows, target, cfg, recorded_frames=60, **fields)
    assert result.verdict is Gate1Verdict.PASS
    ticks, meta = load_sidecar(target)
    assert meta.recorded_frames == 60
    assert strict_json_loads((target / "meta.json").read_bytes())["recorded_frames"] == 60
    assert result.metrics["recorded_frames"] == 60
    # Remove only the trailing row. The remaining stamps and indices are still consistent.
    (target / "ticks.jsonl").write_bytes(b"".join(sidecar_line(t) for t in ticks[:-1]))
    rejected = evaluate_episode_dir(target, cfg)
    assert rejected.verdict is Gate1Verdict.INVALID_EVIDENCE
    assert "sidecar.recorded_frames" in {f.id for f in rejected.findings}


def test_older_converted_rows_keep_the_original_bytes_and_do_not_claim_dataset_count(
    recorded, tmp_path
):
    _, _, cfg = recorded
    ticks, meta = load_sidecar(tmp_path / "control")
    raw = (tmp_path / "control/meta.json").read_bytes()
    assert "recorded_frames" not in strict_json_loads(raw)
    assert sidecar_line(meta) == raw
    result = evaluate_episode_dir(tmp_path / "control", cfg)
    assert result.verdict is Gate1Verdict.PASS and "recorded_frames" not in result.metrics
    assert [t.frame_index for t in ticks] == list(range(len(ticks)))


@pytest.mark.parametrize("count", [59, 61, False, 60.0, -1])
def test_invalid_or_inconsistent_external_frame_count_rejects_before_projecting(
    recorded, tmp_path, count
):
    rows, fields, cfg = recorded
    target = tmp_path / "g1"
    result = gate1_episode(rows, target, cfg, recorded_frames=count, **fields)
    assert result.verdict is Gate1Verdict.INVALID_EVIDENCE
    assert "recorded_frames" in result.findings[0].message
    assert not target.exists()


@pytest.mark.parametrize("damage", ["missing_tail", "reset", "failed_at_end"])
def test_latest_ledger_records_a_digest_bound_refusal_for_the_unmodified_raw_input(
    recorded, tmp_path, damage
):
    rows, fields, cfg = recorded
    raw = deepcopy(rows)
    if damage == "missing_tail":
        raw.pop()
    elif damage == "reset":
        raw[-1]["phase"] = "reset"
    else:
        raw[-1]["t_send_end"] = None
    source = tmp_path / "attempt.jsonl"
    payload = b"".join(canonical_json_line(row) for row in raw)
    source.write_bytes(payload)
    ledger = tmp_path / "ledger.jsonl"

    def evaluate(values, _, config):
        return gate1_episode(
            values, tmp_path / "evaluated", config, recorded_frames=len(rows), **fields
        )

    verdict = admit_episode(
        source, 0, None, cfg, REPO / "configs/gates/episode_qa.yaml", ledger, evaluate
    )
    assert verdict == "INVALID_EVIDENCE" and admitted_episodes(ledger) == []
    assert source.read_bytes() == payload
    assert strict_json_loads(ledger.read_bytes())["findings"][0]["id"] == "sidecar.convert"


def test_all_captured_failed_reads_are_reported_without_silently_shortening_the_episode(
    recorded, tmp_path
):
    rows, fields, cfg = recorded
    for index in (2, 5):
        rows[index]["t_send_end"] = None
    result = gate1_episode(rows, tmp_path / "g1", cfg, **fields)
    assert result.verdict is Gate1Verdict.INVALID_EVIDENCE
    assert "[2, 5]" in result.findings[0].message


def test_missing_driver_expected_episode_id_is_reported_as_invalid(recorded, tmp_path):
    rows, fields, cfg = recorded
    del fields["episode_index"]
    result = gate1_episode(rows, tmp_path / "g1", cfg, **fields)
    assert result.verdict is Gate1Verdict.INVALID_EVIDENCE
    assert "episode_index" in result.findings[0].message
