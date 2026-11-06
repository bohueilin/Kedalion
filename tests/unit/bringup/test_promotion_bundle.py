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


def loop_bench_file(root, *, n=None, latency_ms=2.0, packet=None, name="loop-bench"):
    packet = packet or json.loads((root / "provenance_fixture.json").read_bytes())
    packet["session_id"] = "bench-1"
    raw_packet = canonical_json_bytes(packet) + b"\n"
    n = THRESHOLDS.promotion.latency.min_ticks if n is None else n
    sidecar = root / f"{name}-sidecar.jsonl"
    sidecar.write_bytes(
        b"".join(
            canonical_json_bytes(
                {
                    "tick": i,
                    "t_loop_start": i * 33_333_333,
                    "t_send_end": i * 33_333_333 + round(latency_ms * 1_000_000),
                    "flags": [],
                    "read_error": None,
                }
            )
            + b"\n"
            for i in range(n)
        )
    )
    record = {
        "schema_version": 1,
        "profile": "AUTONOMOUS",
        "supervisor_state": "TELEOP_RECORD",  # bounded stub; no learned-policy authorization
        "policy": "kedalion.bringup.policy_link:hold_still",
        "time_constraint": True,
        "execution": {
            "session_id": packet["session_id"],
            "task": packet["authorization"]["task"],
            "captured_at_utc": CAPTURED,
            "provenance_sha256": hashlib.sha256(raw_packet).hexdigest(),
        },
        "sidecar_sha256": hashlib.sha256(sidecar.read_bytes()).hexdigest(),
        "ticks": [
            {
                "tick": i,
                "source": "AUTONOMOUS_LOOP_BENCH",
                "l_loop_ms": latency_ms,
                "shadow_divergence": False,
            }
            for i in range(n)
        ],
    }
    evidence = root / name
    seal_measurement(
        evidence,
        {"loop_bench.json": record, "provenance.json": packet},
        {"sidecar.jsonl": sidecar},
    )
    return evidence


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
    assert {row["source"] for row in rows} == {"SHADOW"}
    assert [row["tick"] for row in rows] == [0, 1, 3]  # a gap stays visible to the gate
    assert {row["l_loop_ms"] for row in rows} == {2.0}  # Table 7d L_loop
    assert [row["shadow_divergence"] for row in rows] == [False, True, False]
    assert not any(row["shadow_divergence"] for row in tick_rows(small_record(), 5.0))


@pytest.fixture
def root(tmp_path, hw_packet):
    for rel in (
        "tools/verify_bundle.py",
        str(DEFAULT_THRESHOLDS_PATH),
        "configs/bringup/block1.yaml",
        "configs/safety/liveness.yaml",
    ):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, tmp_path / rel)
    for rel in ("configs/bringup/block1.yaml", "configs/safety/liveness.yaml"):
        hw_packet["hardware_snapshot"]["configs"][rel] = {
            "sha256": hashlib.sha256((tmp_path / rel).read_bytes()).hexdigest()
        }
    hw_packet["captured_at_utc"] = CAPTURED
    (tmp_path / "provenance_fixture.json").write_text(json.dumps(hw_packet))
    loop_bench_file(tmp_path)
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
    """A real ShadowTap for 100 ticks; its held worker completes inside the chunk budget.

    Loop-bench supplies the independent 10000-tick latency sample.
    """
    release = threading.Event()

    def predict(obs):
        release.wait(timeout=5)
        return [dict(predicted)] * 3

    tap = ShadowTap(fake_bimanual, predict, clock=step_clock)
    for _ in range(100):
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
        loop_bench=root / "loop-bench",
        root=root,
        session_dir=session,
        thresholds=THRESHOLDS,
        divergence_limit=None,
        envelope_inputs=INPUTS,
    )
    return root / "bundle", verdict


def test_promotion_requires_a_sealed_loop_bench_before_mkdir(
    root, tmp_path, fake_bimanual, step_clock
):
    shadow = shadow_file(tmp_path, fake_bimanual, step_clock)
    with pytest.raises((OSError, ValueError), match="loop|bench|evidence|No such"):
        write_promotion_bundle(
            root / "refused",
            shadow,
            lambda frame: [],
            [],
            loop_bench=root / "missing-loop-bench",
            root=root,
            session_dir=shadow.parent,
            thresholds=THRESHOLDS,
            divergence_limit=None,
            envelope_inputs=INPUTS,
        )
    assert not (root / "refused").exists()


@pytest.mark.parametrize("bench_ms", [2.0, 25.0])
def test_promotion_latency_uses_only_bench_with_unequal_run_lengths(
    root, tmp_path, fake_bimanual, step_clock, bench_ms
):
    shadow = shadow_file(tmp_path, fake_bimanual, step_clock)
    record = json.loads(shadow.read_bytes())
    # A small SHADOW run has long leader reads; the separate follower-only run supplies L_loop.
    record["ticks"] = record["ticks"][:3]
    record["human"] = record["human"][:3]
    for tick in record["ticks"]:
        tick["t_send_end"] = tick["t_loop_start"] + 50_000_000
    shadow.write_bytes(canonical_json_bytes(record) + b"\n")
    bench = loop_bench_file(root, latency_ms=bench_ms, name="unequal-bench")
    verdict = write_promotion_bundle(
        root / "unequal",
        shadow,
        lambda frame: [],
        [],
        loop_bench=bench,
        root=root,
        session_dir=shadow.parent,
        thresholds=THRESHOLDS,
        divergence_limit=None,
        envelope_inputs=INPUTS,
    )
    result = evaluate_promotion(root / "unequal", THRESHOLDS)
    assert result.to_json_dict() == verdict
    assert result.measurements["ticks"] == THRESHOLDS.promotion.latency.min_ticks
    assert result.measurements["shadow_ticks"] == 3
    assert result.measurements["l_loop_p50_ms"] == bench_ms
    assert result.measurements["l_loop_p99_ms"] == bench_ms
    assert any(f.id.startswith("latency.") for f in result.findings) is (bench_ms == 25.0)


@pytest.mark.parametrize("field", ["configs", "usb_map", "calibration_manifest"])
def test_promotion_refuses_different_bench_hardware_before_mkdir(
    root, tmp_path, fake_bimanual, step_clock, field
):
    shadow = shadow_file(tmp_path, fake_bimanual, step_clock)
    packet = json.loads((root / "provenance_fixture.json").read_bytes())
    packet["hardware_snapshot"][field] = {"sha256": "a" * 64}
    bench = loop_bench_file(root, packet=packet, n=3, name="different-bench")
    with pytest.raises(ValueError, match="loop-bench.*SHADOW.*differ"):
        write_promotion_bundle(
            root / "refused",
            shadow,
            lambda frame: [],
            [],
            loop_bench=bench,
            root=root,
            session_dir=shadow.parent,
            thresholds=THRESHOLDS,
            divergence_limit=None,
            envelope_inputs=INPUTS,
        )
    assert not (root / "refused").exists()


@pytest.mark.parametrize("field,value", [("task", "another-task"), ("checkpoint_digest", "b" * 64)])
def test_promotion_refuses_bench_for_another_authorized_task_or_checkpoint(
    root, tmp_path, fake_bimanual, step_clock, field, value
):
    shadow = shadow_file(tmp_path, fake_bimanual, step_clock)
    packet = json.loads((root / "provenance_fixture.json").read_bytes())
    packet["authorization"][field] = value
    bench = loop_bench_file(root, packet=packet, n=3, name="different-bench")
    with pytest.raises(ValueError, match="loop-bench.*SHADOW.*differ"):
        write_promotion_bundle(
            root / "refused",
            shadow,
            lambda frame: [],
            [],
            loop_bench=bench,
            root=root,
            session_dir=shadow.parent,
            thresholds=THRESHOLDS,
            divergence_limit=None,
            envelope_inputs=INPUTS,
        )
    assert not (root / "refused").exists()


@pytest.mark.parametrize("file", ["loop_bench.json", "provenance.json", "sidecar.jsonl"])
def test_promotion_refuses_tampered_bench_before_mkdir(
    root, tmp_path, fake_bimanual, step_clock, file
):
    shadow = shadow_file(tmp_path, fake_bimanual, step_clock)
    path = root / "loop-bench" / file
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="loop|bench|integrity|verify|digest"):
        write_promotion_bundle(
            root / "refused",
            shadow,
            lambda frame: [],
            [],
            loop_bench=root / "loop-bench",
            root=root,
            session_dir=shadow.parent,
            thresholds=THRESHOLDS,
            divergence_limit=None,
            envelope_inputs=INPUTS,
        )
    assert not (root / "refused").exists()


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
    assert trust["loop_bench"]["session_id"] == "bench-1"
    assert json.loads((bundle / "promotion.json").read_bytes())["checkpoint_digest"] == CKPT
    steps = [json.loads(line) for line in (bundle / "steps.jsonl").read_text().splitlines()]
    assert [s["step"] for s in steps] == [
        "shadow_record",
        "loop_bench_record",
        "envelope_check",
        "injection_log",
        "injection_log",
        "provenance",
        "provenance",
        "provenance",
    ]
    assert steps[2]["inputs"] == INPUTS  # the envelope check's inputs are chained
    from kedalion.exit_criteria import sha256sums_digest

    assert steps[1]["sha256sums_digest"] == sha256sums_digest(root / "loop-bench")
    assert steps[1]["execution"]["session_id"] == "bench-1"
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
            loop_bench=root / "loop-bench",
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
            loop_bench=root / "loop-bench",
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


def test_hardware_bundle_keeps_shadow_chunk_times_and_reports_latency_scope(
    root, tmp_path, fake_bimanual, step_clock
):
    bundle, verdict = build(root, tmp_path, fake_bimanual, step_clock)
    shadow = json.loads((tmp_path / "session/shadow.json").read_bytes())
    chunks = [json.loads(line) for line in (bundle / "chunks.jsonl").read_bytes().splitlines()]
    assert chunks == [
        dict(chunk=i, t_start=c["t_start"], t_end=c["t_end"])
        for i, c in enumerate(shadow["chunks"])
    ]
    assert verdict["measurements"]["chunk_turnaround_n"] == len(shadow["chunks"])
    assert verdict["measurements"]["latency_source"] == "AUTONOMOUS_LOOP_BENCH hold-still stub"
    assert "learned-policy inference" in verdict["measurements"]["latency_omitted"]


@pytest.mark.parametrize(
    "config,key",
    [
        ("configs/bringup/block1.yaml", "n_action_steps"),
        ("configs/bringup/block1.yaml", "budget_factor"),
        ("configs/safety/liveness.yaml", "loop_hz"),
    ],
)
def test_bundle_refuses_runtime_budget_different_from_gate_thresholds(
    root, tmp_path, fake_bimanual, step_clock, config, key
):
    import yaml

    path = root / config
    path.parent.mkdir(parents=True, exist_ok=True)
    data = yaml.safe_load((REPO / config).read_bytes())
    section = (
        data["policy_feed"]
        if key == "n_action_steps"
        else data["chunk_inference"]
        if key == "budget_factor"
        else data
    )
    section[key] *= 2
    path.write_text(yaml.safe_dump(data))
    with pytest.raises(ValueError, match="chunk budget"):
        build(root, tmp_path, fake_bimanual, step_clock)
    assert not (root / "bundle").exists()


@pytest.mark.parametrize("config", ["configs/bringup/block1.yaml", "configs/safety/liveness.yaml"])
def test_bundle_refuses_same_old_runtime_config_in_both_captures(
    root, tmp_path, fake_bimanual, step_clock, config
):
    path = root / "provenance_fixture.json"
    packet = json.loads(path.read_bytes())
    packet["hardware_snapshot"]["configs"][config] = {"sha256": "0" * 64}
    path.write_bytes(canonical_json_bytes(packet) + b"\n")
    bench = root / "loop-bench"
    packet["session_id"] = "bench-1"
    raw = canonical_json_bytes(packet) + b"\n"
    (bench / "provenance.json").write_bytes(raw)
    capture = json.loads((bench / "loop_bench.json").read_bytes())
    capture["execution"]["provenance_sha256"] = hashlib.sha256(raw).hexdigest()
    (bench / "loop_bench.json").write_bytes(canonical_json_bytes(capture) + b"\n")
    write_manifest(bench)
    write_sha256sums(bench)
    with pytest.raises(ValueError, match="captured chunk budget config"):
        build(root, tmp_path, fake_bimanual, step_clock)
    assert not (root / "bundle").exists()
