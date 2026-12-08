import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from kedalion.evidence.bundle import seal_bundle, write_manifest, write_sha256sums
from kedalion.gates.gate2_thresholds import Gate2Thresholds
from kedalion.gates.planted_gate2 import (
    FIXTURE_CHECKPOINT,
    PromotionContent,
    build_promotion_bundle,
    promotion_content,
    write_promotion,
)
from kedalion.gates.promotion import (
    PROMOTION_FILES,
    EnvelopeFrame,
    InjectionRecord,
    PromotionHeader,
    TickRecord,
    _envelope,
    _injections,
    _latency,
    _shadow,
    evaluate_promotion,
)
from kedalion.gates.verdicts import Gate2Verdict, Severity

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "gates" / "promotion.yaml"


@pytest.fixture(scope="module")
def thresholds() -> Gate2Thresholds:
    return Gate2Thresholds.from_yaml(CONFIG)


@pytest.mark.parametrize("version", [1, 2, 3, 4])
def test_promotion_fixture_carries_versioned_source_evidence(
    tmp_path: Path, thresholds: Gate2Thresholds, version: int
) -> None:
    thresholds = thresholds.model_copy(update={"gate_thresholds_version": version})
    bundle = write_promotion(tmp_path, promotion_content(thresholds))
    names = sorted(path.name for path in bundle.iterdir())
    expected = ["envelope.jsonl", "injections.jsonl", "promotion.json", "ticks.jsonl"]
    if version >= 3:
        expected.insert(0, "chunks.jsonl")
    assert names == expected
    ticks = [json.loads(line) for line in (bundle / "ticks.jsonl").read_text().splitlines()]
    bench = [row for row in ticks if row.get("source") != "SHADOW"]
    assert len(bench) == thresholds.promotion.latency.min_ticks
    if version >= 3:
        assert {row["source"] for row in bench} == {"AUTONOMOUS_LOOP_BENCH"}
        assert len(ticks) == len(bench) + 1
    else:
        assert all("source" not in row for row in ticks)
        assert len(ticks) == len(bench)


def _records(model: Any, rows: list[dict[str, Any]] | None) -> list[Any]:
    assert rows is not None
    return [model.model_validate_json(json.dumps(row)) for row in rows]


def test_fixture_rows_parse_as_promotion_records(thresholds: Gate2Thresholds) -> None:
    content = promotion_content(thresholds)
    assert sorted(PROMOTION_FILES) == [
        "envelope.jsonl",
        "injections.jsonl",
        "promotion.json",
        "ticks.jsonl",
    ]
    PromotionHeader.model_validate(content.header)
    ticks = _records(TickRecord, content.ticks)
    assert sum(row.source == "AUTONOMOUS_LOOP_BENCH" for row in ticks) == (
        thresholds.promotion.latency.min_ticks
    )
    assert sum(row.source == "SHADOW" for row in ticks) == 1
    assert len(_records(EnvelopeFrame, content.frames)) == 3 * 100
    assert {row.reaction for row in _records(InjectionRecord, content.injections)} >= {"HOLD"}
    with pytest.raises(ValidationError):
        TickRecord.model_validate({"tick": -1, "l_loop_ms": 1.0, "shadow_divergence": False})


def test_latency_and_envelope_checks_name_their_limit(thresholds: Gate2Thresholds) -> None:
    limits = thresholds.promotion
    content = promotion_content(thresholds)
    ticks = [row for row in _records(TickRecord, content.ticks) if row.source != "SHADOW"]
    out: dict[str, Any] = {}
    assert _latency(ticks, limits.latency, out) == []
    assert out["l_loop_p50_ms"] == limits.latency.p50_max_ms / 2
    assert [f.id for f in _latency(ticks[:-1], limits.latency, {})] == ["latency.sample_size"]
    frames = _records(EnvelopeFrame, content.frames)
    assert _envelope(frames, limits.envelope, out) == []
    # max_violating_frames is 0 (Table 8d guard 1): one frame outside the envelope fails.
    hit = [frames[0].model_copy(update={"violations": ("cage",)}), *frames[1:]]
    assert [f.id for f in _envelope(hit, limits.envelope, out)] == ["envelope.violations"]
    assert out["envelope_violations_by_reason"] == {"cage": 1}


def test_injection_and_shadow_checks(thresholds: Gate2Thresholds) -> None:
    limits = thresholds.promotion
    content = promotion_content(thresholds)
    rows = _records(InjectionRecord, content.injections)
    out: dict[str, Any] = {}
    assert _injections(rows, limits.injections, out) == []
    assert out["injections"]["camera_freeze"]["n"] == limits.injections.min_per_class
    missed = [rows[0].model_copy(update={"reaction_tick": None}), *rows[1:]]
    ids = [f.id for f in _injections(missed, limits.injections, {})]
    assert ids == [f"injections.{rows[0].injection_class}.reaction"]
    ticks = [row for row in _records(TickRecord, content.ticks) if row.source == "SHADOW"]
    assert _shadow(ticks, limits.shadow, out) == []
    diverged = [ticks[0].model_copy(update={"shadow_divergence": True}), *ticks[1:]]
    # max_divergence_tick_fraction is TBD-measure (null): any divergence is a soft finding.
    soft = [(f.id, f.severity) for f in _shadow(diverged, limits.shadow, {})]
    assert soft == [("shadow.divergence", Severity.WARNING)]


@pytest.mark.parametrize("version", [1, 2, 3, 4])
def test_clean_control_is_proven(tmp_path: Path, thresholds: Gate2Thresholds, version: int) -> None:
    thresholds = thresholds.model_copy(update={"gate_thresholds_version": version})
    result = evaluate_promotion(build_promotion_bundle(tmp_path, thresholds), thresholds)
    assert (result.verdict, result.driving_finding) == (
        Gate2Verdict.PROVEN,
        "all_criteria_passed",
    )
    m = result.measurements
    assert m["gate_thresholds_version"] == version
    assert m["checkpoint_digest"] == FIXTURE_CHECKPOINT
    assert m["ticks"] == thresholds.promotion.latency.min_ticks
    assert m["l_loop_p50_ms"] == m["l_loop_p99_ms"] == thresholds.promotion.latency.p50_max_ms / 2
    assert m["envelope_violating_frames"] == 0
    assert m["injections"]["camera_freeze"] == {
        "n": 20,
        "fired_within_limit": 20,
        "max_latency_ticks": 2,
    }


def test_sealed_bundle_regates_byte_identically(
    tmp_path: Path, thresholds: Gate2Thresholds
) -> None:
    bundle = write_promotion(tmp_path, promotion_content(thresholds))
    sealed = seal_bundle(bundle, lambda d: evaluate_promotion(d, thresholds).to_json_dict())
    assert sealed["verdict"] == "PROVEN"
    assert evaluate_promotion(bundle, thresholds).to_json_dict() == sealed


def _spike_last(thresholds: Gate2Thresholds, count: int) -> PromotionContent:
    content = promotion_content(thresholds)
    assert content.ticks is not None
    bench = [row for row in content.ticks if row.get("source") != "SHADOW"]
    for row in bench[-count:]:
        row["l_loop_ms"] = thresholds.promotion.latency.p99_max_ms * 2
    return content


@pytest.mark.parametrize("version", [1, 2, 3])
def test_p99_uses_nearest_rank(tmp_path: Path, thresholds: Gate2Thresholds, version: int) -> None:
    thresholds = thresholds.model_copy(update={"gate_thresholds_version": version})
    n = thresholds.promotion.latency.min_ticks
    one_percent = n // 100
    inside = write_promotion(tmp_path / "inside", _spike_last(thresholds, one_percent))
    beyond = write_promotion(tmp_path / "beyond", _spike_last(thresholds, one_percent + 1))
    write_manifest(inside)
    write_sha256sums(inside)
    write_manifest(beyond)
    write_sha256sums(beyond)
    assert evaluate_promotion(inside, thresholds).verdict is Gate2Verdict.PROVEN
    result = evaluate_promotion(beyond, thresholds)
    assert (result.verdict, result.driving_finding) == (
        Gate2Verdict.NOT_PROVEN,
        "latency.p99",
    )


def _sourced_content(thresholds: Gate2Thresholds) -> PromotionContent:
    content = promotion_content(thresholds)
    assert content.ticks is not None
    content.ticks = [
        dict(row, source="AUTONOMOUS_LOOP_BENCH")
        for row in content.ticks
        if row.get("source") != "SHADOW"
    ] + [
        {
            "source": "SHADOW",
            "tick": i,
            "l_loop_ms": thresholds.promotion.latency.p99_max_ms * 2,
            "shadow_divergence": i < 2,
        }
        for i in range(3)
    ]
    return content


def _evaluate_content(tmp_path, content, thresholds, *, chunks=True):
    if not chunks:
        content.chunks = None
    bundle = write_promotion(tmp_path, content)
    if chunks and any(row.get("source") for row in content.ticks):
        (bundle / "chunks.jsonl").write_text(
            json.dumps(dict(chunk=0, t_start=0, t_end=400_000_000)) + "\n"
        )
    write_manifest(bundle)
    write_sha256sums(bundle)
    return evaluate_promotion(bundle, thresholds)


@pytest.mark.parametrize("source", [None, "LEGACY"], ids=["omitted-source", "legacy-source"])
@pytest.mark.parametrize(
    "version, verdict, finding",
    [
        (1, Gate2Verdict.PROVEN, "all_criteria_passed"),
        (2, Gate2Verdict.PROVEN, "all_criteria_passed"),
        (3, Gate2Verdict.INVALID_EVIDENCE, "ticks.sources"),
        (4, Gate2Verdict.INVALID_EVIDENCE, "ticks.sources"),
    ],
)
def test_legacy_tick_sources_are_only_accepted_by_historical_thresholds(
    tmp_path, thresholds, source, version, verdict, finding
):
    thresholds = thresholds.model_copy(update={"gate_thresholds_version": version})
    historical = thresholds.model_copy(update={"gate_thresholds_version": 2})
    content = promotion_content(historical)
    content.header["gate_thresholds_digest"] = thresholds.digest()
    if source is not None:
        for row in content.ticks:
            row["source"] = source
    result = _evaluate_content(tmp_path, content, thresholds, chunks=False)
    assert (result.verdict, result.driving_finding) == (verdict, finding)


def test_explicit_sources_keep_unequal_denominators(tmp_path, thresholds):
    # A test-only divergence cap exposes dilution by the much longer loop-bench run.
    thresholds = thresholds.model_copy(
        update={
            "promotion": thresholds.promotion.model_copy(
                update={
                    "shadow": thresholds.promotion.shadow.model_copy(
                        update={"max_divergence_tick_fraction": 0.5}
                    )
                }
            )
        }
    )
    result = _evaluate_content(tmp_path, _sourced_content(thresholds), thresholds)
    assert (result.verdict, result.driving_finding) == (
        Gate2Verdict.CONDITIONAL,
        "shadow.divergence",
    )
    assert result.measurements["ticks"] == thresholds.promotion.latency.min_ticks
    assert result.measurements["shadow_ticks"] == 3
    assert result.measurements["shadow_divergence_ticks"] == 2
    assert result.measurements["l_loop_p99_ms"] == thresholds.promotion.latency.p50_max_ms / 2
    assert "0.6666666666666666" in result.findings[0].message


def test_shadow_cannot_pad_loop_bench_sample_size(tmp_path, thresholds):
    content = _sourced_content(thresholds)
    del content.ticks[thresholds.promotion.latency.min_ticks - 1]
    result = _evaluate_content(tmp_path, content, thresholds)
    assert (result.verdict, result.driving_finding) == (
        Gate2Verdict.NOT_PROVEN,
        "latency.sample_size",
    )
    assert result.measurements["ticks"] == thresholds.promotion.latency.min_ticks - 1


@pytest.mark.parametrize("source", ["SHADOW", "AUTONOMOUS_LOOP_BENCH"])
def test_tick_sequence_is_checked_within_each_source(tmp_path, thresholds, source):
    content = _sourced_content(thresholds)
    next(row for row in content.ticks if row["source"] == source)["tick"] = 1
    result = _evaluate_content(tmp_path, content, thresholds)
    assert (result.verdict, result.driving_finding) == (
        Gate2Verdict.INVALID_EVIDENCE,
        "ticks.sequence",
    )


def test_legacy_and_explicit_sources_cannot_mix(tmp_path, thresholds):
    content = _sourced_content(thresholds)
    del content.ticks[0]["source"]
    result = _evaluate_content(tmp_path, content, thresholds)
    assert (result.verdict, result.driving_finding) == (
        Gate2Verdict.INVALID_EVIDENCE,
        "ticks.sources",
    )


def test_loop_bench_requires_shadow_evidence(tmp_path, thresholds):
    content = _sourced_content(thresholds)
    content.ticks = [row for row in content.ticks if row["source"] != "SHADOW"]
    result = _evaluate_content(tmp_path, content, thresholds)
    assert (result.verdict, result.driving_finding) == (
        Gate2Verdict.NOT_PROVEN,
        "shadow.sample_size",
    )


def test_loop_bench_cannot_claim_shadow_divergence(tmp_path, thresholds):
    content = _sourced_content(thresholds)
    content.ticks[0]["shadow_divergence"] = True
    result = _evaluate_content(tmp_path, content, thresholds)
    assert (result.verdict, result.driving_finding) == (
        Gate2Verdict.INVALID_EVIDENCE,
        "ticks.sources",
    )


@pytest.mark.parametrize("version", [1, 2])
def test_legacy_tick_gap_keeps_archived_finding_text(tmp_path, thresholds, version):
    thresholds = thresholds.model_copy(update={"gate_thresholds_version": version})
    content = promotion_content(thresholds)
    content.ticks[0]["tick"] = 1
    result = _evaluate_content(tmp_path, content, thresholds)
    assert result.findings[0].message == "ticks.jsonl tick indices are not 0..n-1 in order"


def _sourced_with_chunks(tmp_path, thresholds, durations):
    content = _sourced_content(thresholds)
    # Keep these tests about hard turnaround, not the diagnostic divergence finding.
    for row in content.ticks:
        row["shadow_divergence"] = False
    bundle = write_promotion(tmp_path, content)
    (bundle / "chunks.jsonl").write_text(
        "".join(
            json.dumps(dict(chunk=i, t_start=0, t_end=round(s * 1e9))) + "\n"
            for i, s in enumerate(durations)
        )
    )
    write_manifest(bundle)
    write_sha256sums(bundle)
    return evaluate_promotion(bundle, thresholds)


@pytest.mark.parametrize(
    "durations, verdict, over", [([0.40, 0.41], "PROVEN", 0), ([0.40, 0.43], "NOT_PROVEN", 1)]
)
def test_shadow_chunk_turnaround_has_own_denominator_and_hard_budget(
    tmp_path, thresholds, durations, verdict, over
):
    result = _sourced_with_chunks(tmp_path, thresholds, durations)
    assert result.verdict.value == verdict
    assert result.measurements["chunk_turnaround_n"] == 2
    assert result.measurements["chunk_turnaround_over_budget_n"] == over
    assert result.measurements["chunk_turnaround_budget_s"] == pytest.approx(0.5 * 25 / 30)
    assert result.measurements["latency_source"] == "AUTONOMOUS_LOOP_BENCH hold-still stub"
    assert "learned-policy inference" in result.measurements["latency_omitted"]
    if over:
        assert result.driving_finding == "chunk_turnaround.budget"


def test_explicit_promotion_refuses_missing_chunk_turnaround(tmp_path, thresholds):
    result = _evaluate_content(tmp_path, _sourced_content(thresholds), thresholds, chunks=False)
    assert result.verdict is Gate2Verdict.NOT_PROVEN
    assert "chunk_turnaround.sample_size" in {f.id for f in result.findings}


def test_integer_refill_reserve_and_fractional_turnaround_budget(thresholds):
    from kedalion.bringup.config import Block1Config

    block = Block1Config.from_yaml()
    limit = thresholds.promotion.chunk_turnaround
    assert block.policy_feed.n_action_steps == limit.n_action_steps == 25
    assert block.chunk_inference.budget_factor == limit.budget_factor == 0.5
    assert limit.fps == 30
    refill_at = int(block.chunk_inference.budget_factor * block.policy_feed.n_action_steps)
    assert refill_at == 12
    assert refill_at / limit.fps == pytest.approx(0.4)
    assert limit.budget_s - refill_at / limit.fps == pytest.approx(0.5 / limit.fps)
