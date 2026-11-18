"""Four distinct latency evidence sources joined by their original launcher and exit records."""

import json
import shutil
from dataclasses import asdict

import pytest

from kedalion.bringup.camera_latency import measure
from kedalion.bringup.evidence import record_measurement, seal_measurement
from kedalion.bringup.timing import summarize
from kedalion.evidence.bundle import write_manifest, write_sha256sums
from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from kedalion.evidence.trace import CHAIN_FIELDS, write_chain
from tests.unit.bringup.test_camera_latency import ROOT, make_work
from tests.unit.bringup.test_intervention_report import fixture

SHA = "1" * 64
SCOPE = {
    "policy": "ACT",
    "device": "mps",
    "dtype": "fp32",
    "batch_size": 1,
    "input": "dataset observations",
    "cameras": "idle",
    "encoder": "idle",
    "timing_window": "predict_action_chunk only, MPS synchronized before and after",
}


def files(tmp_path, *, wrong=None):
    bundle, launch, sessions = fixture(tmp_path, wrong="kind" if wrong == "kind" else None)
    side = sessions / "s-one/sidecar/rollout_000000.jsonl"
    ticks = [json.loads(line) for line in side.read_bytes().splitlines()]
    for i, tick in enumerate(ticks):
        start = (i + 1) * 100_000_000
        tick.update(
            t_loop_start=start,
            t_bus_read_end=start + 1_000_000,
            t_cam_snapshot=start + 3_000_000,
            t_cam_left=start - 5_000_000 if i != 1 else None,
            t_cam_right=start,
            cam_left_hash=SHA,
            cam_right_hash=SHA,
            t_send_start=start + 4_000_000 if i != 2 else None,
            t_send_end=start + (5 + i) * 1_000_000 if i != 2 else None,
            a_clamped={"left_gripper.pos": 0.5} if i != 2 else {},
            read_error=None,
        )
    if wrong == "phase":
        ticks[1]["phase"] = "shadow"
    if wrong == "future_stamp":
        ticks[0]["t_cam_left"] = ticks[0]["t_cam_snapshot"] + 1
    if wrong == "false_start":
        ticks[1]["t_loop_start"] = True
    if wrong == "legacy_read":
        for tick in ticks:
            del tick["t_send_start"], tick["a_clamped"], tick["cam_left_hash"]
    side.write_bytes(b"".join(canonical_json_line(tick) for tick in ticks))
    launcher = launch / "rollouts/slot_000.json"
    row = json.loads(launcher.read_bytes())
    row["sidecar_sha256"] = sha256_hex(side.read_bytes())
    launcher.write_bytes(canonical_json_line(row))
    steps = bundle / "steps.jsonl"
    sources = [
        {k: v for k, v in json.loads(x).items() if k not in CHAIN_FIELDS}
        for x in steps.read_bytes().splitlines()
    ]
    for s in sources:
        if s.get("file") == "rollouts/slot_000.json":
            s["sha256"] = sha256_hex(launcher.read_bytes())
    steps.unlink()
    write_chain(steps, sources)
    write_manifest(bundle)
    write_sha256sums(bundle)
    return bundle, launch, sessions


def component(root, kind):
    for rel in ("tools/verify_bundle.py", "configs/bringup/camera_latency.yaml"):
        (root / rel).parent.mkdir(exist_ok=True, parents=True)
        if not (root / rel).exists():
            shutil.copy(ROOT / rel, root / rel)
    if kind == "qr":
        work, capture = make_work(root)
        (root / "observer.txt").write_bytes(b"fixture observer")
        for stream in capture["cameras"].values():
            stream["identity"]["render_delay_evidence_sha256"] = sha256_hex(b"fixture observer")
        (work / "capture.json").write_bytes(canonical_json_line(capture))
        _, out, _ = measure(root, work, root / "qr", "qr-one")
        return out, root / "qr"
    vals = [float(i % 11 + 1) for i in range(1000)]
    payload = {
        "condition": "dataset frames; cameras and encoder idle; fp32; batch 1",
        "ms": asdict(summarize(vals)),
        "budget_ms": 14.0,
        "n_action_steps": 25,
        "fps": 30,
        "torch": "fixture",
    }
    if kind != "legacy":
        payload.update(
            schema_id="kedalion.act-forward-timing.v2",
            checkpoint_sha256="2" * 64 if kind == "wrong" else SHA,
            warmup_calls=99 if kind == "short" else 100,
            scope=SCOPE,
            forward_ms=vals,
        )
    if kind == "summary":
        payload["ms"]["max"] += 1
    seal_measurement(root / kind, {"inference_timing.json": payload})
    _, out = record_measurement(
        root,
        root / kind,
        criterion="block1-05-act-chunk-inference",
        run_id="inference-one",
        threshold=14.0,
        unit="ms",
        comparator="<=",
        measured_value=payload["ms"]["p99"],
        label="computed appendix Table 5",
    )
    return out, root / kind


def run(paths, **kwargs):
    from kedalion.bringup.latency_components import latency_report

    return latency_report(*paths, slot=0, session="s-one", checkpoint=SHA, **kwargs)


def test_separate_sources_and_windows(tmp_path):
    paths = files(tmp_path)
    r = run(paths, qr=component(tmp_path, "qr"), inference=component(tmp_path, "infer"))
    assert (r["slot"], r["session_id"], r["checkpoint_sha256"]) == (0, "s-one", SHA)
    loop = r["L_loop"]
    assert (loop["p50_ms"], loop["p99_ms"], loop["max_ms"], loop["n"], loop["ticks"]) == (
        5,
        6,
        6,
        2,
        3,
    )
    assert r["L_frame_age"]["consumed_frame_identity"] == "unavailable"
    bycam = r["L_frame_age"]["snapshot_age_by_camera"]
    assert (bycam["left"]["n"], bycam["left"]["p50_ms"], bycam["left"]["ticks"]) == (2, 8.0, 3)
    assert bycam["right"]["n"] == 3 and bycam["right"]["max_ms"] == 3.0
    infer = r["L_infer"]
    assert (infer["p50_ms"], infer["p99_ms"], infer["max_ms"], infer["n"]) == (
        6.0,
        11.0,
        11.0,
        1000,
    )
    assert infer["warmup_calls"] == 100 and infer["scope"] == SCOPE
    cam = r["L_cam"]["cameras"]["left"]
    assert (cam["n"], cam["p50_ms"], cam["p99_ms"], cam["max_ms"]) == (120, 100, 102, 102)
    assert "dwell" in cam["mean_ms_label"]
    assert not cam["observer_bytes_verified"] and not cam["same_physical_unit_as_slot_verified"]
    assert r["sensor_to_actuation_total_ms"] is None and r["servo_latency_ms"] is None


@pytest.mark.parametrize(
    "wrong",
    [
        "kind",
        "phase",
        "future_stamp",
        "false_start",
        "tampered",
        "different_session",
        "different_weights",
    ],
)
def test_refuses_conflicting_scope_or_sources(tmp_path, wrong):
    from kedalion.bringup.latency_components import latency_report

    paths = files(tmp_path, wrong=wrong)
    if wrong == "tampered":
        (paths[2] / "s-one/sidecar/rollout_000000.jsonl").write_text("")
    with pytest.raises(ValueError):
        latency_report(
            *paths,
            slot=0,
            session="other" if wrong == "different_session" else "s-one",
            checkpoint="2" * 64 if wrong == "different_weights" else SHA,
        )


def test_legacy_and_absence_report_coverage(tmp_path):
    result = run(files(tmp_path, wrong="legacy_read"), inference=component(tmp_path, "legacy"))
    assert result["L_loop"]["n"] == 0 and result["L_loop"]["max_ms"] is None
    assert result["L_frame_age"]["snapshot_age_by_camera"]["left"]["n"] == 0
    assert result["L_cam"]["status"] == "UNAVAILABLE"
    assert result["L_infer"]["status"] == "UNATTRIBUTED_SUMMARY"
    assert result["L_infer"]["legacy_unattributed"]["n"] == 1000
    assert result["L_infer"]["n"] == 0 and result["L_infer"]["max_ms"] is None


@pytest.mark.parametrize("kind", ["short", "wrong", "summary", "bad_qr"])
def test_refuses_foreign_short_or_changed_reference(tmp_path, kind):
    paths = files(tmp_path)
    if kind == "bad_qr":
        qr = component(tmp_path, "qr")
        (qr[1] / "left-000000.png").write_bytes(b"other")
        kw = {"qr": qr}
    else:
        kw = {"inference": component(tmp_path, kind)}
    with pytest.raises(ValueError):
        run(paths, **kw)


def test_cli_verifies_observer_bytes_and_never_combines_windows(tmp_path, capsys):
    from kedalion.bringup.latency_components import main

    bundle, block, sessions = files(tmp_path)
    exit_path, packet = component(tmp_path, "qr")
    args = [
        "--bundle",
        str(bundle),
        "--evaluation-dir",
        str(block),
        "--sessions-dir",
        str(sessions),
        "--slot",
        "0",
        "--session-id",
        "s-one",
        "--checkpoint-sha256",
        SHA,
        "--qr",
        str(exit_path),
        str(packet),
        "--render-observer",
        str(tmp_path / "observer.txt"),
    ]
    assert main(args) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["L_cam"]["cameras"]["left"]["observer_bytes_verified"]
    assert result["L_infer"]["status"] == "UNAVAILABLE"
    (tmp_path / "observer.txt").write_bytes(b"changed fixture")
    assert main(args) == 2
    assert "observer" in capsys.readouterr().err
