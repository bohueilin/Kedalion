"""Sim-only wall-clock measurement of native ACT and the rollout dataset writer."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import shutil
import subprocess
import time
import traceback
from importlib.metadata import version
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from kedalion.bringup.policy_link import PolicyLink
from kedalion.sim.native_feed_smoke import CAMERAS, FACTORY, KEYS

WEIGHTS = "d406737031c027fb493dd0a3e1979181157afd985d84573b4a6fd925f2a0ec71"
REFERENCE_RECEIPT = "e62852fc0099ac6a4a4d4697739ca7b5781a8c6aa1226c0aa552969df87be7d7"
PROCESSOR_TENSORS = "3219ea42bc6ef951e23a7cebb3b81117bd54807c7fc258d771d25b12e4afb089"
CHECKPOINT_PINS = {
    "config.json": "41165a604525375372f907032a65ea45c12b774632013ea103c267c97faa1bae",
    "model.safetensors": WEIGHTS,
    "policy_postprocessor.json": "9c8da2f0ad41ad3b2accbb31584805b81ecc1d7959eb70e756ce523cb9245132",
    "policy_postprocessor_step_0_unnormalizer_processor.safetensors": PROCESSOR_TENSORS,
    "policy_preprocessor.json": "067e7462c57596ef0b0df22e6b7785b56ee448bf7c7c28c70d734df5d11cdfb7",
    "policy_preprocessor_step_3_normalizer_processor.safetensors": PROCESSOR_TENSORS,
}
FPS = 30
TICKS = 120
NS = 1_000_000_000
now = time.perf_counter_ns


def schedule_ns(origin, tick):
    return origin + tick * NS // FPS


def _distribution(ns):
    if not ns:
        return None
    ordered = sorted(ns)
    return {
        name: ordered[math.ceil(len(ns) * p) - 1] / 1e6
        for name, p in (("p50", 0.5), ("p95", 0.95), ("max", 1.0))
    }


def measurement_summary(ticks, writes, deliveries, *, recording):
    """Derive elapsed times from observations, counting accepted but missing replies separately."""
    origin = ticks[0]["scheduled_ns"]
    accepted = {}
    expected = 0
    for i, t in enumerate(ticks):
        due = schedule_ns(origin, i + 1)
        eligible = i % 12 == 0
        if (
            t["tick"] != i
            or t["deadline_ns"] != due
            or t["scheduled_ns"] != schedule_ns(origin, i)
            or not t["scheduled_ns"] <= t["start_ns"] <= t["read_ns"] <= t["done_ns"]
            or (t["request_ns"] is not None) != eligible
            or (type(t["submitted"]) is bool) != eligible
        ):
            raise ValueError("unexpected tick schedule or timestamps")
        if eligible:
            expected += 1
            if not t["read_ns"] <= t["request_ns"] <= t["done_ns"]:
                raise ValueError("request outside tick")
            if t["submitted"]:
                accepted[i] = t["request_ns"]

    source_ticks = [d["source"] for d in deliveries]
    if source_ticks != sorted(set(source_ticks)):
        raise ValueError("duplicate or out of order policy delivery")
    for d in deliveries:
        req = accepted.get(d["source"])
        if (
            req is None
            or not req <= d["start_ns"] <= d["end_ns"] <= d["received_ns"]
            or d["count"] != 25
        ):
            raise ValueError("unbound or invalid policy reply")
    expected_images = {(i, c) for i in range(len(ticks)) for c in CAMERAS} if recording else set()
    if (
        len(writes) != len(expected_images)
        or {(x["tick"], x["camera"]) for x in writes} != expected_images
    ):
        raise ValueError("missing or duplicate PNG workers")
    late_images = []
    for w in writes:
        t = ticks[w["tick"]]
        if not t["read_ns"] <= w["start_ns"] <= w["end_ns"]:
            raise ValueError("invalid worker timestamps")
        if w["end_ns"] > t["deadline_ns"]:
            late_images.append(w["tick"])
    child = [d["end_ns"] - d["start_ns"] for d in deliveries]
    turn = [d["received_ns"] - accepted[d["source"]] for d in deliveries]
    from_schedule = [d["received_ns"] - ticks[d["source"]]["scheduled_ns"] for d in deliveries]
    writer_delay = [x["end_ns"] - ticks[x["tick"]]["scheduled_ns"] for x in writes]
    return {
        "ticks": len(ticks),
        "tick_misses": sum(t["done_ns"] > t["deadline_ns"] for t in ticks),
        "tick_completion_from_schedule_ms": _distribution(
            [t["done_ns"] - t["scheduled_ns"] for t in ticks]
        ),
        "tick_work_ms": _distribution([t["done_ns"] - t["start_ns"] for t in ticks]),
        "pngs": len(writes),
        "png_misses": len(late_images) if recording else None,
        "three_png_misses": len(set(late_images)) if recording else None,
        "png_completion_from_schedule_ms": _distribution(writer_delay),
        "expected_requests": expected,
        "submitted": len(accepted),
        "refused": expected - len(accepted),
        "unanswered": len(accepted) - len(deliveries),
        "delivered": len(deliveries),
        "observed_during_drain": sum(d["drained"] for d in deliveries),
        "first_child_ms": child[0] / 1e6 if child else None,
        "subsequent_child_ms": _distribution(child[1:]),
        "child_ms": _distribution(child),
        "first_turnaround_ms": turn[0] / 1e6 if turn else None,
        "turnaround_ms": _distribution(turn),
        "subsequent_turnaround_ms": _distribution(turn[1:]),
        "source_schedule_to_receipt_ms": _distribution(from_schedule),
        "turnaround_misses_observed": sum(x * 2 * FPS > 25 * NS for x in turn),
        "schedule_to_receipt_misses_observed": sum(x * 2 * FPS > 25 * NS for x in from_schedule),
    }


def _save(path, value):
    with path.open("x") as f:
        json.dump(value, f, indent=2, allow_nan=False)
        f.write("\n")


def _digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _checkpoint(reference, dest):
    receipt = reference / "receipt.json"
    if _digest(receipt) != REFERENCE_RECEIPT:
        raise ValueError("expected the original native feed fixture receipt")
    dest.mkdir()
    for key, digest in json.loads(receipt.read_bytes())["sha256"].items():
        if key.startswith("checkpoint/"):
            src = reference / key
            if _digest(src) != digest:
                raise ValueError(f"reference member differs: {key}")
            shutil.copyfile(src, dest / src.name)
    config = dest / "config.json"
    obj = json.loads(config.read_bytes())
    for camera in CAMERAS:
        obj["input_features"]["observation.images." + camera]["shape"] = [3, 480, 640]
    config.write_text(json.dumps(obj, indent=2) + "\n")
    return {p.name: _digest(p) for p in sorted(dest.iterdir())}


def _tick_loop(out, link, pack, poses, features, bases, dataset, deliveries):
    from lerobot.utils.feature_utils import build_dataset_frame

    ticks = []
    origin = now()
    try:
        for tick in range(TICKS):
            scheduled = schedule_ns(origin, tick)
            delay = scheduled - now()
            while delay > 0:
                time.sleep(delay / NS)
                delay = scheduled - now()
            start = now()
            obs = dict(poses)
            obs.update({c: base + (tick % 256) for c, base in zip(CAMERAS, bases, strict=True)})
            frame = pack(obs)
            action = build_dataset_frame(features, poses, prefix="action")
            read = now()
            delivery = link.take()
            if delivery is not None:
                _receive(delivery, deliveries, drained=False)
            request, submitted = None, None
            if tick % 12 == 0:
                request = now()
                submitted = link.request(tick, frame)
            add_begin = now()
            if dataset is not None:
                dataset.add_frame({**frame, **action, "task": "deadline fixture"})
            done = now()
            ticks.append(
                dict(
                    tick=tick,
                    scheduled_ns=scheduled,
                    start_ns=start,
                    read_ns=read,
                    deadline_ns=schedule_ns(origin, tick + 1),
                    request_ns=request,
                    submitted=submitted,
                    add_start_ns=add_begin,
                    done_ns=done,
                )
            )
    finally:
        _save(out / "ticks.json", ticks)
    return ticks


def _receive(d, deliveries, *, drained):
    received = now()
    if not all(
        set(row) == set(KEYS) and all(math.isfinite(q) for q in row.values()) for row in d.actions
    ):
        raise ValueError("invalid ACT action")
    deliveries.append(
        dict(
            source=d.tick,
            start_ns=d.t_start_ns,
            end_ns=d.t_end_ns,
            received_ns=received,
            drained=drained,
            count=len(d.actions),
        )
    )


def _check_ready(ready, device, checkpoint_digest):
    fs = ready["runtime_features"]
    shapes = {row["key"]: row["shape"] for row in fs["cameras_chw"]}
    if (
        ready["checkpoint_sha256"] != checkpoint_digest
        or ready["n_action_steps"] != 25
        or ready["parameter_devices"] not in ([device], [device + ":0"])
        or fs["action_names"] != list(KEYS)
        or fs["state_shape"] != [12]
        or len(fs["cameras_chw"]) != len(CAMERAS)
        or shapes != {"observation.images." + c: [3, 480, 640] for c in CAMERAS}
    ):
        raise ValueError("worker model, device, or feature declaration differs")


def _cell(root, checkpoint, out, device, recording):
    import numpy as np
    import pyarrow.parquet as pq
    from lerobot.datasets import image_writer

    from kedalion.bringup.storage import load_recording_config
    from kedalion.lerobot_adapters.encoder_check import episode_decode_counts
    from kedalion.lerobot_adapters.policy_payload import dataset_features, feature_payload
    from kedalion.lerobot_adapters.rollout_driver import _dataset

    out.mkdir()
    poses = {k: 10.0 if "gripper" in k else 0.0 for k in KEYS}
    features = dict.fromkeys(KEYS, float)
    rig = SimpleNamespace(
        cameras=CAMERAS,
        name="synthetic_bimanual",
        action_features=features,
        observation_features=features | dict.fromkeys(CAMERAS, (480, 640, 3)),
    )
    ds_args = SimpleNamespace(
        repo_id="local-fixture/deadlines", fps=FPS, dataset_root=out / "dataset"
    )
    config = load_recording_config(root / "configs/data/recording.yaml", require_frozen=False)
    f = dataset_features(rig)
    pack = feature_payload(f)
    # Precompute a base texture. Every timed tick allocates its three frame arrays independently.
    y, x, ch = np.ogrid[:480, :640, :3]
    bases = [
        ((x * (i + 1) + y * (3 - i) + ch * 47 + i * 61) % 256).astype(np.uint8) for i in range(3)
    ]
    writes, deliveries = [], []
    native_write = image_writer.write_image

    def observed_write(image, fpath, compress_level):
        start = now()
        native_write(image, fpath, compress_level)
        end = now()
        path = Path(fpath)
        writes.append(
            dict(
                tick=int(path.stem.split("-")[-1]),
                camera=path.parents[1].name.split(".")[-1],
                start_ns=start,
                end_ns=end,
            )
        )

    start = now()
    link = PolicyLink(
        FACTORY,
        dict(
            policy_path=str(checkpoint),
            task="deadline fixture",
            robot_type=rig.name,
            action_names=list(KEYS),
            device=device,
        ),
    )
    dataset = None
    phases = {"spawn_start_ns": start}
    try:
        ready = link.wait_ready(120)
        phases["ready_ns"] = now()
        _save(out / "ready.json", ready)
        _check_ready(ready, device, WEIGHTS)
        if recording:
            dataset = _dataset(ds_args, rig, config)
        with patch.object(image_writer, "write_image", observed_write):
            ticks = _tick_loop(out, link, pack, poses, f, bases, dataset, deliveries)
            phases["last_tick_return_ns"] = ticks[-1]["done_ns"]
            if link.in_flight and link.reply_ready(5):
                result = link.take()
                if result is not None:
                    _receive(result, deliveries, drained=True)
            phases["policy_drain_end_ns"] = now()
            if dataset is not None:
                dataset.writer.image_writer.wait_until_done()
            phases["writer_drain_end_ns"] = now()
        if dataset is not None:
            phases["encode_start_ns"] = now()
            dataset.save_episode()
            phases["save_end_ns"] = now()
            dataset.finalize()
            phases["finalize_end_ns"] = now()
            length, decoded = episode_decode_counts(dataset)
            parquet = sum(
                pq.ParquetFile(p).metadata.num_rows
                for p in (ds_args.dataset_root / "data").rglob("*.parquet")
            )
            _save(
                out / "readback.json",
                dict(episode_length=length, decoded=decoded, parquet_rows=parquet),
            )
            if (
                length != len(ticks)
                or parquet != len(ticks)
                or decoded != dict.fromkeys(CAMERAS, len(ticks))
            ):
                raise ValueError("dataset decode or Parquet count differs")
        summary = measurement_summary(ticks, writes, deliveries, recording=recording)
        _save(out / "summary.json", summary)
        return summary
    finally:
        try:
            link.close()
        finally:
            try:
                if dataset is not None:
                    dataset.finalize()
            finally:
                _save(out / "deliveries.json", deliveries)
                _save(out / "writes.json", sorted(writes, key=lambda x: (x["tick"], x["camera"])))
                _save(out / "phases.json", phases)


def run(reference, out):
    os.environ.update(
        HF_HUB_OFFLINE="1",
        HF_DATASETS_OFFLINE="1",
        HF_HUB_DISABLE_TELEMETRY="1",
        PYTORCH_ENABLE_MPS_FALLBACK="0",
    )
    import torch

    root = Path(__file__).resolve().parents[3]
    out.mkdir(parents=True, exist_ok=False)
    checkpoint = out / "checkpoint"
    inventory = _checkpoint(reference, checkpoint)
    first = [("cpu", False), ("cpu", True), ("mps", True), ("mps", False)]
    plan = first + first[::-1]
    available = {"cpu": True, "mps": torch.backends.mps.is_available()}
    _save(
        out / "environment.json",
        dict(
            source=subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=root, text=True
            ).strip(),
            tracked_diff=subprocess.check_output(
                ["git", "status", "--porcelain", "--untracked-files=no"], cwd=root, text=True
            ),
            checkpoint_sha256=inventory,
            device_available=available,
            os=platform.platform(),
            machine=platform.machine(),
            python=platform.python_version(),
            logical_cpus=os.cpu_count(),
            torch_threads=torch.get_num_threads(),
            torch_interop=torch.get_num_interop_threads(),
            packages={
                k: version(k)
                for k in ("lerobot", "torch", "torchvision", "av", "pyarrow", "numpy", "pillow")
            },
            mps_fallback=os.environ["PYTORCH_ENABLE_MPS_FALLBACK"],
            plan=plan,
            recording_config_sha256=_digest(root / "configs/data/recording.yaml"),
        ),
    )
    results = []
    for i, (device, recording) in enumerate(plan):
        folder = out / f"{i:02d}-{device}-{'record' if recording else 'idle'}"
        row = dict(cell=folder.name, device=device, recording=recording, load_start=os.getloadavg())
        if available[device]:
            try:
                row["summary"] = _cell(root, checkpoint.resolve(), folder, device, recording)
                row["status"] = "observed"
            except Exception:
                row["status"] = "failed"
                row["traceback"] = traceback.format_exc()
        else:
            row["status"] = "device_unavailable"
        row["load_end"] = os.getloadavg()
        results.append(row)
        _save(out / (folder.name + ".json"), row)
        print(folder.name, row["status"], flush=True)
    _save(out / "results.json", results)
    _save(
        out / "manifest.json",
        {p.relative_to(out).as_posix(): _digest(p) for p in sorted(out.rglob("*")) if p.is_file()},
    )
    return int(any(row["status"] == "failed" for row in results))


def _check_phases(phases, ticks, writes, deliveries, recording):
    names = [
        "spawn_start_ns",
        "ready_ns",
        "last_tick_return_ns",
        "policy_drain_end_ns",
        "writer_drain_end_ns",
    ]
    if recording:
        names += ["encode_start_ns", "save_end_ns", "finalize_end_ns"]
    if set(phases) != set(names) or any(
        type(phases[k]) is not int or phases[k] <= 0 for k in names
    ):
        raise ValueError("missing or invalid phase timestamp")
    times = [phases[k] for k in names]
    if (
        times != sorted(times)
        or phases["ready_ns"] > ticks[0]["scheduled_ns"]
        or phases["last_tick_return_ns"] != ticks[-1]["done_ns"]
        or any(w["end_ns"] > phases["writer_drain_end_ns"] for w in writes)
        or any(d["received_ns"] > phases["policy_drain_end_ns"] for d in deliveries)
        or any(
            (d["received_ns"] > phases["last_tick_return_ns"]) != d["drained"] for d in deliveries
        )
    ):
        raise ValueError("phase ordering differs from capture evidence")


def verify(out):
    """Recompute each cell from its retained observations and check the file inventory."""

    def read(path):
        return json.loads(path.read_bytes())

    files = sorted(out.rglob("*"))
    if any(p.is_symlink() for p in files):
        raise ValueError("redirected result member")
    manifest = read(out / "manifest.json")
    if manifest != {
        p.relative_to(out).as_posix(): _digest(p)
        for p in files
        if p.is_file() and p != out / "manifest.json"
    }:
        raise ValueError("result inventory differs")
    env = read(out / "environment.json")
    pins = {p.name: _digest(p) for p in (out / "checkpoint").iterdir() if p.is_file()}
    if pins != CHECKPOINT_PINS or env["checkpoint_sha256"] != pins or env["mps_fallback"] != "0":
        raise ValueError("fixture identity or MPS fallback setting differs")
    plan = [("cpu", False), ("cpu", True), ("mps", True), ("mps", False)]
    plan += plan[::-1]
    rows = read(out / "results.json")
    if env["plan"] != [list(p) for p in plan] or len(rows) != len(plan):
        raise ValueError("cell enrollment differs")
    for i, ((device, recording), row) in enumerate(zip(plan, rows, strict=True)):
        name = f"{i:02d}-{device}-{'record' if recording else 'idle'}"
        cell = out / name
        if row != read(out / (name + ".json")) or (
            row["cell"],
            row["device"],
            row["recording"],
        ) != (name, device, recording):
            raise ValueError("cell identity differs")
        if row["status"] == "device_unavailable" and not env["device_available"][device]:
            continue
        if row["status"] == "failed" and row.get("traceback"):
            continue
        if row["status"] != "observed" or not env["device_available"][device]:
            raise ValueError("unexpected cell outcome")
        ticks = read(cell / "ticks.json")
        writes = read(cell / "writes.json")
        deliveries = read(cell / "deliveries.json")
        _check_ready(read(cell / "ready.json"), device, pins["model.safetensors"])
        _check_phases(read(cell / "phases.json"), ticks, writes, deliveries, recording)
        summary = measurement_summary(ticks, writes, deliveries, recording=recording)
        if (
            summary["ticks"] != TICKS
            or summary != row["summary"]
            or summary != read(cell / "summary.json")
        ):
            raise ValueError("summary differs from timed observations")
        if recording and read(cell / "readback.json") != dict(
            episode_length=TICKS, decoded=dict.fromkeys(CAMERAS, TICKS), parquet_rows=TICKS
        ):
            raise ValueError("recorded data coverage differs")
    return {
        status: sum(r["status"] == status for r in rows)
        for status in ("observed", "device_unavailable", "failed")
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.verify:
        print(json.dumps(verify(args.out), sort_keys=True))
        return 0
    if args.reference is None:
        parser.error("--reference is required to run the study")
    return run(args.reference, args.out)


if __name__ == "__main__":
    raise SystemExit(main())
