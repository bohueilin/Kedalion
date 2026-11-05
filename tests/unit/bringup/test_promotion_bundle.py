import argparse
import hashlib
import json
import math
import shutil
import threading
from pathlib import Path

import pytest

from kedalion.bringup.eval_cli import _promotion_verdict
from kedalion.bringup.evidence import record_measurement, seal_measurement
from kedalion.bringup.promotion_bundle import (
    ShadowChunk,
    ShadowRecord,
    ShadowTick,
    envelope_check,
    envelope_rows,
    injection_rows,
    tick_rows,
    write_promotion_bundle,
)
from kedalion.bringup.shadow import shadow_record
from kedalion.evidence.bundle import write_manifest, write_sha256sums
from kedalion.evidence.canonical import canonical_json_bytes
from kedalion.gates.gate2_thresholds import DEFAULT_THRESHOLDS_PATH, Gate2Thresholds
from kedalion.gates.promotion import evaluate_promotion
from kedalion.lerobot_adapters.shadow_tap import ShadowTap

REPO = Path(__file__).resolve().parents[3]
THRESHOLDS = Gate2Thresholds.from_yaml(REPO / DEFAULT_THRESHOLDS_PATH)
CKPT = "c" * 64
ACTION = {"left_shoulder_pan.pos": 0.0, "left_gripper.pos": 10.0}
CAPTURED = "2026-01-01T12:00:00Z"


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
def root(tmp_path, hw_packet):
    for rel in ("tools/verify_bundle.py", str(DEFAULT_THRESHOLDS_PATH)):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, tmp_path / rel)
    hw_packet["captured_at_utc"] = CAPTURED
    (tmp_path / "provenance_fixture.json").write_text(json.dumps(hw_packet))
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


INPUTS = {"sim_config_sha256": "e" * 64, "payload_kg": 0.0}  # synthetic envelope inputs


def shadow_file(tmp_path, fake_bimanual, step_clock, predicted=ACTION):
    """A real ShadowTap over the fakes for min_ticks ticks; one chunk (the worker is held)."""
    release = threading.Event()

    def predict(obs):
        release.wait(timeout=5)
        return [dict(predicted)] * 3

    tap = ShadowTap(fake_bimanual, predict, clock=step_clock)
    for _ in range(THRESHOLDS.promotion.latency.min_ticks):
        tap.get_observation()
        tap.send_action(dict(ACTION))
    release.set()
    tap.join()
    path = tmp_path / "session" / "shadow.json"
    path.parent.mkdir(exist_ok=True)
    shutil.copy(tmp_path / "provenance_fixture.json", path.parent / "provenance.json")
    record = shadow_record(tap, (0, 10, 30), CKPT)
    record["execution"] = {
        "session_id": "sess-1",
        "task": "task1-portafilter-replica",
        "captured_at_utc": CAPTURED,
        "provenance_sha256": hashlib.sha256(
            (path.parent / "provenance.json").read_bytes()
        ).hexdigest(),
    }
    path.write_bytes(canonical_json_bytes(record) + b"\n")
    return path


def build(root, tmp_path, fake_bimanual, step_clock, predicted=ACTION):
    shadow = shadow_file(tmp_path, fake_bimanual, step_clock, predicted)
    session = shadow.parent
    evidence = [
        injection_evidence(root, session, "8e-row5-01-camera-freeze", "camera_freeze"),
        injection_evidence(root, session, "8e-row4-01-deadline-watchdog", "inference_stall"),
    ]
    verdict = write_promotion_bundle(
        root / "bundle",
        shadow,
        lambda frame: [],
        evidence,
        root=root,
        session_dir=session,
        thresholds=THRESHOLDS,
        divergence_limit=None,
        envelope_inputs=INPUTS,
    )
    return root / "bundle", verdict


def test_clean_shadow_session_gives_a_proven_bundle_bound_to_its_checkpoint(
    root, tmp_path, fake_bimanual, step_clock
):
    bundle, verdict = build(root, tmp_path, fake_bimanual, step_clock)
    assert (verdict["verdict"], verdict["driving_finding"]) == ("PROVEN", "all_criteria_passed")
    fresh = evaluate_promotion(bundle, THRESHOLDS)
    assert fresh.to_json_dict() == json.loads((bundle / "verdict.json").read_bytes())
    assert fresh.measurements["ticks"] == THRESHOLDS.promotion.latency.min_ticks
    trust = json.loads((bundle / "trust.json").read_bytes())
    assert trust["shadow"]["trust"]["authorization"]["kind"] == "HW_SESSION"
    assert json.loads((bundle / "promotion.json").read_bytes())["checkpoint_digest"] == CKPT
    steps = [json.loads(line) for line in (bundle / "steps.jsonl").read_text().splitlines()]
    assert [s["step"] for s in steps] == [
        "shadow_record",
        "envelope_check",
        "injection_log",
        "injection_log",
        "provenance",
        "provenance",
        "provenance",
    ]
    assert steps[1]["inputs"] == INPUTS  # the envelope check's inputs are chained
    assert steps[0]["execution"]["session_id"] == "sess-1"
    assert (
        steps[0]["execution"]["provenance_sha256"]
        == hashlib.sha256((tmp_path / "session/provenance.json").read_bytes()).hexdigest()
    )
    assert _promotion_verdict(root, bundle, {"checkpoints": [{"sha256": CKPT}]}, CKPT) == "PROVEN"
    other = {"checkpoints": [{"sha256": "d" * 64}]}
    assert _promotion_verdict(root, bundle, other, CKPT) == "INVALID_EVIDENCE"


@pytest.mark.parametrize(
    "change",
    ["missing", "session", "task", "time", "other-packet", "other-authorization", "expired"],
)
def test_promotion_refuses_unbound_or_mixed_shadow_before_mkdir(root, change):
    session = root / "session"
    session.mkdir()
    packet = json.loads((root / "provenance_fixture.json").read_bytes())
    raw = canonical_json_bytes(packet) + b"\n"
    record = small_record().model_dump(mode="json")
    record["execution"] = {
        "session_id": "sess-1",
        "task": "task1-portafilter-replica",
        "captured_at_utc": CAPTURED,
        "provenance_sha256": hashlib.sha256(raw).hexdigest(),
    }
    if change == "missing":
        record.pop("execution")
    elif change == "session":
        record["execution"]["session_id"] = "other-session"
    elif change == "task":
        record["execution"]["task"] = "other-task"
    elif change == "time":
        record["execution"]["captured_at_utc"] = "2026-01-01T12:00:01Z"
    else:
        if change == "other-packet":
            packet["session_id"] = "other-session"
        elif change == "other-authorization":
            packet["authorization"]["operator"] = "Other operator"  # same checkpoint and session
        else:
            packet["authorization"]["expires_at"] = CAPTURED
        raw = canonical_json_bytes(packet) + b"\n"
        if change == "expired":  # correct digest, but permission expired at capture time
            record["execution"]["provenance_sha256"] = hashlib.sha256(raw).hexdigest()
    (session / "provenance.json").write_bytes(raw)
    shadow = session / "shadow.json"
    shadow.write_bytes(canonical_json_bytes(record) + b"\n")
    with pytest.raises(ValueError, match="SHADOW provenance"):
        write_promotion_bundle(
            root / "refused",
            shadow,
            lambda frame: [],
            [],
            root=root,
            session_dir=session,
            thresholds=THRESHOLDS,
            divergence_limit=None,
            envelope_inputs=INPUTS,
        )
    assert not (root / "refused").exists()


def test_promotion_uses_captured_time_not_assembly_time(root, tmp_path, fake_bimanual, step_clock):
    packet_path = root / "provenance_fixture.json"
    packet = json.loads(packet_path.read_bytes())
    packet["authorization"]["expires_at"] = "2026-01-02T00:00:00Z"
    packet_path.write_bytes(canonical_json_bytes(packet) + b"\n")
    _, verdict = build(root, tmp_path, fake_bimanual, step_clock)
    assert verdict["verdict"] == "PROVEN"


def test_a_divergent_prediction_caps_the_verdict_at_conditional(
    root, tmp_path, fake_bimanual, step_clock
):
    predicted = ACTION | {"left_shoulder_pan.pos": 4.0}
    _, verdict = build(root, tmp_path, fake_bimanual, step_clock, predicted=predicted)
    assert (verdict["verdict"], verdict["driving_finding"]) == ("CONDITIONAL", "shadow.divergence")


def test_tampered_or_incomplete_bundle_is_invalid_evidence(
    root, tmp_path, fake_bimanual, step_clock
):
    bundle, _ = build(root, tmp_path, fake_bimanual, step_clock)
    incomplete = shutil.copytree(bundle, root / "incomplete")
    rechained = shutil.copytree(bundle, root / "rechained")
    ticks = bundle / "ticks.jsonl"
    ticks.write_bytes(ticks.read_bytes().replace(b'"tick":5}', b'"tick":6}', 1))
    (incomplete / "injections.jsonl").unlink()
    steps = rechained / "steps.jsonl"
    rows = THRESHOLDS.promotion.injections.min_per_class
    steps.write_bytes(steps.read_bytes().replace(b'"rows":%d' % rows, b'"rows":%d' % (rows + 1)))
    for edited in (incomplete, rechained):
        write_manifest(edited)  # a forger re-seals; the chain still breaks
        write_sha256sums(edited)
    expected = {
        bundle: "evidence.integrity",
        incomplete: "evidence.topology",
        rechained: "evidence.integrity",
    }
    for path, finding in expected.items():
        result = evaluate_promotion(path, THRESHOLDS)
        assert (result.verdict, result.driving_finding) == ("INVALID_EVIDENCE", finding)


def test_an_injection_log_without_its_exit_record_is_refused(
    root, tmp_path, fake_bimanual, step_clock
):
    shadow = shadow_file(tmp_path, fake_bimanual, step_clock)
    stray = root / "stray"
    seal_measurement(stray, {"summary.json": {"missed": 0}})
    with pytest.raises(ValueError, match="no 8e-row exit record binds"):
        write_promotion_bundle(
            root / "bundle",
            shadow,
            lambda frame: [],
            [stray],
            root=root,
            session_dir=shadow.parent,
            thresholds=THRESHOLDS,
            divergence_limit=None,
            envelope_inputs=INPUTS,
        )
    assert not (root / "bundle").exists()


def test_envelope_check_flags_a_frame_and_names_its_inputs(tmp_path, monkeypatch):
    monkeypatch.chdir(REPO)  # G6's config paths are repo-relative
    calibration = tmp_path / "calibration.json"
    motors = ("shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper")
    calibration.write_text(
        json.dumps(
            {
                m: {
                    "id": i + 1,
                    "drive_mode": 0,
                    "homing_offset": 0,
                    "range_min": 0,
                    "range_max": 4095,
                }
                for i, m in enumerate(motors)
            }
        )
    )
    args = argparse.Namespace(
        arms="bimanual",
        calibration=[f"left={calibration}", f"right={calibration}"],
        sim_config="configs/sim/cage.yaml",
        mapping="configs/sim/joint_mapping.yaml",
        base_offset_m=[0.0, -0.4, 0.0],  # test placement only (as in G6's CLI test)
        right_yaw_rad=0.0,
        payload_kg=0.0,
    )
    check, inputs = envelope_check(args)
    digest = hashlib.sha256(calibration.read_bytes()).hexdigest()
    assert inputs["calibration_sha256"] == {"left": digest, "right": digest}
    assert (inputs["right_base_offset_m"], inputs["payload_kg"]) == ([0.0, -0.4, 0.0], 0.0)
    frame = {f"{arm}_{m}.pos": 0.0 for arm in ("left", "right") for m in motors}
    assert check(frame) == []
    pan = math.degrees(0.6)  # G6's test pose: the fixed jaws interpenetrate
    swung = frame | {"left_shoulder_pan.pos": pan, "right_shoulder_pan.pos": -pan}
    assert "cage:gripper_gripper" in check(swung)
