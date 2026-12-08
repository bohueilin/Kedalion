"""Gate 1 v2 replays retained sim-only start stamps on synthetic non-timing channels."""

import hashlib
from pathlib import Path

import pytest

from kedalion.evidence.canonical import canonical_json_bytes
from kedalion.gates.episode_qa import (
    EpisodeQAConfig,
    evaluate_episode,
    fill_pilot_thresholds,
    gate_record,
    sidecar_line,
)
from kedalion.gates.planted import BUS, CAMERA, clean_episode
from kedalion.gates.verdicts import Gate1Verdict

REPO = Path(__file__).resolve().parents[2]
CONFIG = REPO / "configs/gates"
NS = 1_000_000_000


def episode(starts, fps=30):
    """Only the relative starts are measured. Supply ideal grid labels and clean QA channels."""
    templates, meta = clean_episode()
    template = templates[0]
    origin = 100 * NS
    ticks = []
    for slot, offset in enumerate(starts):
        start = origin + offset
        t = start / NS
        arrival = t - 0.01
        camera = template.cameras[CAMERA].model_copy(
            update=dict(
                seq=slot, frame_hash=f"frame-{slot}", t_frame_s=arrival, arrivals_s=[arrival]
            )
        )
        bus = template.buses[BUS].model_copy(update=dict(t_read_start_s=t, t_read_end_s=t + 0.001))
        ticks.append(
            template.model_copy(
                update=dict(
                    frame_index=slot,
                    slot_index=slot,
                    scheduled_ns=origin + slot * NS // fps,
                    tick_start_ns=start,
                    t_loop_start_s=t,
                    cameras={CAMERA: camera},
                    buses={BUS: bus},
                )
            )
        )
    meta = meta.model_copy(update=dict(fps=fps, t_end_s=ticks[-1].t_loop_start_s + 1 / fps))
    return ticks, meta


def evaluate(ticks, meta):
    cfg = fill_pilot_thresholds(
        EpisodeQAConfig.from_yaml(CONFIG / "episode_qa.yaml"), [(ticks, meta)]
    )
    return evaluate_episode(ticks, meta, cfg)


@pytest.mark.parametrize(
    ("arm", "n", "span_ms", "median_ms", "expected"),
    [
        ("stock", 827, 2445.23525, 37.2652285, Gate1Verdict.HOLD),
        ("clocked", 900, 0.0883753, 33.332625, Gate1Verdict.PASS),
    ],
)
def test_replay_retained_starts(arm, n, span_ms, median_ms, expected):
    lines = (REPO / f"tests/fixtures/gate1/b1-natural-{arm}.txt").read_text().splitlines()
    starts = [int(line) for line in lines if not line.startswith("#")]
    assert len(starts) == n
    result = evaluate(*episode(starts))
    assert result.verdict == expected
    assert result.metrics["loop_span_error_s"] * 1000 == pytest.approx(span_ms, abs=0.00001)
    assert result.metrics["loop_period_median_s"] * 1000 == pytest.approx(median_ms)
    if arm == "stock":
        assert {"loop.span", "loop.period_median"} <= {f.id for f in result.findings}


@pytest.mark.parametrize(
    ("field", "damage", "finding"),
    [
        ("slot_index", None, "sidecar.slot_timing_missing"),
        ("tick_start_ns", None, "sidecar.slot_timing_missing"),
        ("scheduled_ns", None, "sidecar.slot_timing_missing"),
        ("slot_index", -1, "sidecar.slot_identity"),
        ("tick_start_ns", -40_000_000, "sidecar.tick_start_order"),
        ("scheduled_ns", 2, "sidecar.slot_schedule"),
    ],
)
def test_missing_or_inconsistent_slot_evidence_is_invalid(field, damage, finding):
    ticks, meta = episode([i * NS // 30 for i in range(99)])
    tick = ticks[3]
    ticks[3] = tick.model_copy(
        update={field: None if damage is None else getattr(tick, field) + damage}
    )
    result = evaluate(ticks, meta)
    assert result.verdict == Gate1Verdict.INVALID_EVIDENCE
    assert finding in {f.id for f in result.findings}


def test_v1_replay_and_canonical_bytes_stay_identical():
    path = CONFIG / "episode_qa_v1.yaml"
    cfg = EpisodeQAConfig.from_yaml(path)
    ticks, meta = clean_episode()
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    assert digest == "58a1c413c27992d04725dc5774c358a4c10db43785443985d5c5fa918e84ef83"
    assert hashlib.sha256(canonical_json_bytes(cfg.model_dump(mode="json"))).hexdigest() == (
        "2730bfee520eff6b944d3de8b2b858bdf535f17aef3e568bee36cf66f6fb7e0d"
    )
    assert hashlib.sha256(sidecar_line(ticks[0])).hexdigest() == (
        "4382e343642e34e27aa62eef75adfc0a2f70131c93935ed560afb07f46109508"
    )
    record = gate_record(evaluate_episode(ticks, meta, cfg), digest)
    assert hashlib.sha256(canonical_json_bytes(record)).hexdigest() == (
        "98e3e312e2b30da76911c7a643f078d8eb366d5b3178ab9e8081282c1671a132"
    )


@pytest.mark.parametrize("sign", [-1, 1])
@pytest.mark.parametrize("extra_ns", [0, 1])
def test_span_limit_includes_exactly_one_period_in_either_direction(sign, extra_ns):
    fps = 20
    period = NS // fps
    delta = sign * (period + extra_ns)
    starts = [i * period + delta * i // 100 for i in range(101)]
    result = evaluate(*episode(starts, fps))
    findings = {f.id for f in result.findings}
    assert ("loop.span" in findings) == bool(extra_ns)
    assert "loop.period_median" not in findings


@pytest.mark.parametrize("sign", [-1, 1])
@pytest.mark.parametrize("extra_ns", [0, 1])
def test_median_limit_includes_exactly_one_ms_in_either_direction(sign, extra_ns):
    fps = 20
    period = NS // fps
    starts = [i * (period + sign * (1_000_000 + extra_ns)) for i in range(21)]
    result = evaluate(*episode(starts, fps))
    findings = {f.id for f in result.findings}
    assert ("loop.period_median" in findings) == bool(extra_ns)
    assert "loop.span" not in findings


def test_v2_schema_round_trips_integer_stamps_and_rejects_boolean_stamps():
    from kedalion.gates.episode_qa import SidecarTick

    ticks, _ = episode([0, NS // 30])
    raw = sidecar_line(ticks[1])
    assert SidecarTick.model_validate_json(raw) == ticks[1]
    record = ticks[1].model_dump()
    for field in ("slot_index", "scheduled_ns", "tick_start_ns"):
        with pytest.raises(ValueError):
            SidecarTick.model_validate(record | {field: True})


@pytest.mark.parametrize("offset", [-1, 1])
def test_schedule_allows_one_ns_rounding_at_integer_grid_points(offset):
    ticks, meta = episode([i * NS // 30 for i in range(99)])
    ticks[3] = ticks[3].model_copy(update={"scheduled_ns": ticks[3].scheduled_ns + offset})
    assert evaluate(ticks, meta).admitted


def test_v2_requires_limits_and_historical_version_rejects_them():
    cfg = EpisodeQAConfig.from_yaml(CONFIG / "episode_qa.yaml").model_dump()
    with pytest.raises(ValueError, match="slot_timing"):
        EpisodeQAConfig.model_validate(cfg | {"slot_timing": None})
    with pytest.raises(ValueError, match="slot_timing"):
        EpisodeQAConfig.model_validate(cfg | {"qa_gate_version": "gate1-v0.2.0"})


def test_default_cli_quarantines_unclocked_legacy_input_and_explicit_replay_admits_it(
    tmp_path, monkeypatch
):
    from kedalion.cli import main
    from kedalion.gates.episode_qa import write_sidecar

    raw = tmp_path / "old"
    write_sidecar(raw, *clean_episode())
    monkeypatch.chdir(REPO)
    assert main(["qa", str(raw)]) == 1
    assert main(["qa", str(raw), "--config", str(CONFIG / "episode_qa_v1.yaml")]) == 0
