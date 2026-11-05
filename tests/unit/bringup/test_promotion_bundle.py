import shutil
from pathlib import Path

import pytest

from kedalion.bringup.evidence import record_measurement, seal_measurement
from kedalion.bringup.promotion_bundle import (
    ShadowChunk,
    ShadowRecord,
    ShadowTick,
    envelope_rows,
    injection_rows,
    tick_rows,
)
from kedalion.evidence.canonical import canonical_json_bytes
from kedalion.gates.gate2_thresholds import DEFAULT_THRESHOLDS_PATH, Gate2Thresholds

REPO = Path(__file__).resolve().parents[3]
THRESHOLDS = Gate2Thresholds.from_yaml(REPO / DEFAULT_THRESHOLDS_PATH)
CKPT = "c" * 64
ACTION = {"left_shoulder_pan.pos": 0.0, "left_gripper.pos": 10.0}


def small_record():
    """Three tap ticks (tick 2 missing) and one two-step chunk predicted at tick 0."""
    return ShadowRecord(
        schema_version=1,
        checkpoint_sha256=CKPT,
        horizons=(0, 1),
        ticks=[ShadowTick(tick=t, t_loop_start=0, t_send_end=2_000_000) for t in (0, 1, 3)],
        chunks=[
            ShadowChunk(
                tick=0, t_start=0, t_end=1, chunk=[ACTION, ACTION | {"left_gripper.pos": 12.0}]
            )
        ],
        human=[ACTION, ACTION, ACTION],
        divergence={},
    )


def test_tick_rows_keep_the_tap_ticks_and_flag_divergence():
    rows = tick_rows(small_record(), None)
    assert [row["tick"] for row in rows] == [0, 1, 3]  # a gap stays visible to the gate
    assert {row["l_loop_ms"] for row in rows} == {2.0}  # Table 7d L_loop
    assert [row["shadow_divergence"] for row in rows] == [False, True, False]
    assert not any(row["shadow_divergence"] for row in tick_rows(small_record(), 5.0))


@pytest.fixture
def root(tmp_path):
    for rel in ("tools/verify_bundle.py", str(DEFAULT_THRESHOLDS_PATH)):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, tmp_path / rel)
    return tmp_path


def injection_evidence(root, session, criterion, injection_class):
    """A sealed Table 8e injection log bound by its exit record in the session's exit/."""
    rule = THRESHOLDS.promotion.injections.classes[injection_class]
    log = root / f"{injection_class}.jsonl"
    log.write_bytes(
        b"".join(
            canonical_json_bytes(
                {
                    "injection_class": injection_class,
                    "seed": seed,
                    "deadline_tick": 100 + 10 * seed,
                    "reaction_tick": 100 + 10 * seed + rule.max_latency_ticks,
                    "reaction": rule.expected_reactions[0],
                }
            )
            + b"\n"
            for seed in range(THRESHOLDS.promotion.injections.min_per_class)
        )
    )
    evidence = root / "archive" / criterion
    seal_measurement(evidence, {"summary.json": {"missed": 0}}, {"injections.jsonl": log})
    record_measurement(
        root,
        evidence,
        write_to=session,
        criterion=criterion,
        threshold=0.0,
        comparator="==",
        unit="missed reactions",
        label="doc-stated appendix Table 8e",
        measured_value=0.0,
        run_id="sess-1",
        supervising_human="R. Roe",
    )
    return evidence


def test_envelope_and_injection_rows(root, tmp_path):
    frames = envelope_rows(
        small_record(), lambda f: ["cage:x"] if f["left_gripper.pos"] > 11 else []
    )
    assert [row["violations"] for row in frames] == [[], ["cage:x"]]
    session = tmp_path / "session"
    session.mkdir()
    evidence = injection_evidence(root, session, "8e-row5-01-camera-freeze", "camera_freeze")
    rows, steps = injection_rows(root, session, [evidence])
    assert len(rows) == THRESHOLDS.promotion.injections.min_per_class
    assert [step["criterion"] for step in steps] == ["8e-row5-01-camera-freeze"]
    stray = root / "stray"
    seal_measurement(stray, {"summary.json": {"missed": 0}})
    with pytest.raises(ValueError, match="no 8e-row exit record binds"):
        injection_rows(root, session, [stray])


@pytest.mark.parametrize(
    "changes", [{"measured_value": 1.0}, {"comparator": "record"}, {"verifier_exit_code": 1}]
)
def test_injection_rows_refuse_a_bound_nonpassing_exit_record(root, tmp_path, changes):
    from kedalion.exit_criteria import load_exit_record

    session = tmp_path / "session"
    session.mkdir()
    criterion = "8e-row5-01-camera-freeze"
    evidence = injection_evidence(root, session, criterion, "camera_freeze")
    path = session / "exit" / f"{criterion}.json"
    record = load_exit_record(path).model_copy(update=changes)
    assert record.outcome != "PASS"
    path.write_bytes(canonical_json_bytes(record.model_dump(mode="json")) + b"\n")
    with pytest.raises(ValueError, match="exit record.*PASS"):
        injection_rows(root, session, [evidence])
