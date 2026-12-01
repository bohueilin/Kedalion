"""Offline, sim-only CPU ACT checkpoint through the spawned policy link and supervised fake feed."""

from __future__ import annotations

import argparse
import hashlib
import math
import os
import struct
import time
from importlib.metadata import version
from pathlib import Path

from kedalion.bringup.chunk_provenance import verify_chunk_log
from kedalion.bringup.policy_link import PolicyLink
from kedalion.evidence.canonical import canonical_digest, canonical_json_line, strict_json_loads
from kedalion.lerobot_adapters.policy_payload import observation_payload
from kedalion.sim.feed_fault_bench import KEYS, make_session

FACTORY = "kedalion.lerobot_adapters.act_policy:act_chunks"
CAMERAS = ("wrist_left", "wrist_right", "overhead")
SEED = 20261201
TICKS = 14
SIDE = "rollout_000000.jsonl"
CHUNKS = "chunks_000000.jsonl"
RECEIPT = "receipt.json"
SCOPE = "sim-only, untrained CPU ACT fixture, synthetic observations and ideal follower"
ORIGIN = "seeded random initialization; no training or reused weights"
INPUTS = "generated 12-axis ideal follower and three 8x8 RGB frames"
CLOCKS = {
    "camera_sidecar_and_policy_child": "host monotonic perf_counter_ns",
    "guard_and_scheduler": "deterministic logical control periods",
    "wait": "off control ticks, before advancing to the next logical period",
}


def _digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _fixture(dest):
    import torch
    from lerobot.configs.types import FeatureType, NormalizationMode, PolicyFeature
    from lerobot.policies.act import ACTConfig, ACTPolicy
    from lerobot.policies.factory import make_pre_post_processors

    torch.manual_seed(SEED)
    torch.set_num_threads(1)
    inputs = {"observation.state": PolicyFeature(FeatureType.STATE, (12,))}
    inputs.update(
        {"observation.images." + k: PolicyFeature(FeatureType.VISUAL, (3, 8, 8)) for k in CAMERAS}
    )
    cfg = ACTConfig(
        device="cpu",
        push_to_hub=False,
        pretrained_backbone_weights=None,
        chunk_size=50,
        n_action_steps=25,
        input_features=inputs,
        output_features={"action": PolicyFeature(FeatureType.ACTION, (12,))},
        dim_model=32,
        n_heads=4,
        dim_feedforward=64,
        n_encoder_layers=1,
        n_decoder_layers=1,
        use_vae=False,
        dropout=0.0,
        normalization_mapping={
            "STATE": NormalizationMode.IDENTITY,
            "VISUAL": NormalizationMode.IDENTITY,
            "ACTION": NormalizationMode.MEAN_STD,
        },
    )
    # An explicit reference pose and unit scales define fixture output units. No training data.
    stats = {
        "action": {
            "mean": torch.tensor([10.0 if "gripper" in k else 0.0 for k in KEYS]),
            "std": torch.ones(len(KEYS)),
        }
    }
    ACTPolicy(cfg).save_pretrained(dest)
    pre, post = make_pre_post_processors(cfg, dataset_stats=stats)
    pre.save_pretrained(dest)
    post.save_pretrained(dest)


def check_ready(ready, digest, n):
    if (
        ready.get("parameter_devices") != ["cpu"]
        or ready.get("checkpoint_sha256") != digest
        or ready.get("n_action_steps") != n
    ):
        raise ValueError("child checkpoint, horizon or observed parameter device differs")
    features = ready.get("runtime_features", {})
    cameras = [{"key": "observation.images." + k, "shape": [3, 8, 8]} for k in CAMERAS]
    if (
        features.get("action_names") != list(KEYS)
        or features.get("state_shape") != [12]
        or sorted(features.get("cameras_chw", []), key=lambda c: c["key"])
        != sorted(cameras, key=lambda c: c["key"])
    ):
        raise ValueError("native worker feature layout differs")


def run(root: Path, out: Path):
    """Use a fresh output directory. Wall time for each real child reply passes between ticks."""
    out.mkdir(parents=True, exist_ok=False)
    os.environ.update(HF_HUB_OFFLINE="1", HF_DATASETS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1")
    ckpt = out / "checkpoint"
    _fixture(ckpt)
    session = make_session(root, "control", 1, capture_clock=time.perf_counter_ns)
    session.follower.observation_features.update(dict.fromkeys(CAMERAS, (8, 8, 3)))
    session.feed.payload = observation_payload(session.follower)
    session.side.open_sidecar(out / SIDE, "rollout", 0)
    link = PolicyLink(
        FACTORY,
        {
            "policy_path": str(ckpt.resolve()),
            "task": "fixture",
            "robot_type": session.follower.name,
            "action_names": list(KEYS),
            "device": "cpu",
        },
    )
    slot_end = "interrupted"
    try:
        ready = link.wait_ready(timeout_s=60)
        check_ready(ready, _digest(ckpt / "model.safetensors"), 25)
        session.feed.link = link
        for _ in range(TICKS):
            step = session.feed.step(session.robot)
            if step.requested and not link.reply_ready(30):
                raise TimeoutError("native CPU ACT reply unavailable between logical ticks")
            session.clock.advance()
        slot_end = "duration_elapsed"
    finally:
        try:
            link.close()
        finally:
            session.side.close_sidecar()
            session.feed.write_chunk_log(
                out / CHUNKS, 0, slot_end=slot_end, planned_ticks=TICKS, sidecar_path=out / SIDE
            )
    inventory = {str(p.relative_to(out)): _digest(p) for p in sorted(ckpt.iterdir())}
    inventory.update({k: _digest(out / k) for k in (SIDE, CHUNKS)})
    report = {
        "schema": "native-cpu-feed-smoke-v1",
        "scope": SCOPE,
        "seed": SEED,
        "checkpoint_origin": ORIGIN,
        "inputs": INPUTS,
        "clocks": CLOCKS,
        "policy_factory": FACTORY,
        "ready": ready,
        "first_payload": session.feed.payload.first_frame,
        "packages": {name: version(name) for name in ("lerobot", "torch", "torchvision")},
        "sha256": inventory,
    }
    result = _verify_report(out, report)
    with (out / RECEIPT).open("xb") as stream:
        stream.write(canonical_json_line(report))
    return result


def verify(out: Path):
    if (out / RECEIPT).is_symlink() or (out / "checkpoint").is_symlink():
        raise ValueError("redirected smoke receipt or checkpoint")
    return _verify_report(out, strict_json_loads((out / RECEIPT).read_bytes()))


def _check_tensors(path, *, model):
    """Check F32 topology and complete payload ranges using the safetensors wire format."""
    size = path.stat().st_size
    with path.open("rb") as stream:
        n = int.from_bytes(stream.read(8), "little")
        if not 2 <= n <= min(size - 8, 100_000_000):
            raise ValueError("invalid safetensors header length")
        header = strict_json_loads(stream.read(n))
        if not isinstance(header, dict):
            raise ValueError("invalid tensor header")
        header.pop("__metadata__", None)
        layout, spans = {}, []
        for key, spec in header.items():
            if not isinstance(spec, dict):
                raise ValueError("invalid tensor entry")
            shape, offsets = spec.get("shape"), spec.get("data_offsets")
            if (
                spec.get("dtype") != "F32"
                or not isinstance(shape, list)
                or not all(type(k) is int and k >= 0 for k in shape)
                or not isinstance(offsets, list)
                or len(offsets) != 2
                or not all(type(k) is int and k >= 0 for k in offsets)
                or offsets[1] - offsets[0] != 4 * math.prod(shape)
            ):
                raise ValueError("invalid fixture tensor dimensions or byte range")
            layout[key] = ["F32", shape]
            spans.append(offsets)
        end = 0
        for start, stop in sorted(spans):
            if start != end:
                raise ValueError("gap or overlap in tensor payload")
            end = stop
        if 8 + n + end != size:
            raise ValueError("incomplete tensor payload")
        if model:
            # The declared small ACT fixture's 142 parameter names, dtypes and shapes.
            # Values and serialization order can differ between compatible runtimes.
            if (
                canonical_digest(layout)
                != "eab7d76fd249bab4dcb4758102f67ca2270f0ee7bf587735e6264f2a3b481edb"
            ):
                raise ValueError("model tensor layout differs from the fixture")
            return
        expected = {
            "action.mean": [10.0 if "gripper" in k else 0.0 for k in KEYS],
            "action.std": [1.0] * len(KEYS),
        }
        if layout != {k: ["F32", [len(KEYS)]] for k in expected}:
            raise ValueError("processor tensor layout differs")
        for key, values in expected.items():
            stream.seek(8 + n + header[key]["data_offsets"][0])
            if stream.read(4 * len(KEYS)) != struct.pack("<12f", *values):
                raise ValueError(
                    "processor tensor values differ from the fixture reference pose or scales"
                )


def _check_checkpoint(folder):
    config = strict_json_loads((folder / "config.json").read_bytes())
    inputs = {"observation.state": {"type": "STATE", "shape": [12]}}
    inputs.update(
        {"observation.images." + k: {"type": "VISUAL", "shape": [3, 8, 8]} for k in CAMERAS}
    )
    outputs = {"action": {"type": "ACTION", "shape": [12]}}
    norms = {"STATE": "IDENTITY", "VISUAL": "IDENTITY", "ACTION": "MEAN_STD"}
    expected = {
        "type": "act",
        "device": "cpu",
        "n_obs_steps": 1,
        "chunk_size": 50,
        "n_action_steps": 25,
        "input_features": inputs,
        "output_features": outputs,
        "vision_backbone": "resnet18",
        "pretrained_backbone_weights": None,
        "pretrained_path": None,
        "use_amp": False,
        "use_peft": False,
        "pre_norm": False,
        "replace_final_stride_with_dilation": False,
        "dim_model": 32,
        "n_heads": 4,
        "dim_feedforward": 64,
        "feedforward_activation": "relu",
        "n_encoder_layers": 1,
        "n_decoder_layers": 1,
        "use_vae": False,
        "dropout": 0.0,
        "temporal_ensemble_coeff": None,
        "normalization_mapping": norms,
    }
    if (
        not isinstance(config, dict)
        or not expected.keys() <= config.keys()
        or canonical_json_line({k: config[k] for k in expected}) != canonical_json_line(expected)
    ):
        raise ValueError("fixture checkpoint configuration differs")
    _check_tensors(folder / "model.safetensors", model=True)
    device = {"registry_name": "device_processor", "config": {"device": "cpu", "float_dtype": None}}
    for name, index, op, features in (
        ("policy_preprocessor", 3, "normalizer_processor", inputs | outputs),
        ("policy_postprocessor", 0, "unnormalizer_processor", outputs),
    ):
        state = f"{name}_step_{index}_{op}.safetensors"
        normalize = {
            "registry_name": op,
            "state_file": state,
            "config": {"eps": 1e-8, "features": features, "norm_map": norms},
        }
        steps = (
            [
                {"registry_name": "rename_observations_processor", "config": {"rename_map": {}}},
                {"registry_name": "to_batch_processor", "config": {}},
                device,
                normalize,
            ]
            if index
            else [normalize, device]
        )
        declared = strict_json_loads((folder / (name + ".json")).read_bytes())
        if canonical_json_line(declared) != canonical_json_line({"name": name, "steps": steps}):
            raise ValueError(f"{name} processor pipeline differs")
        _check_tensors(folder / state, model=False)


def _check_observations(sidecar):
    previous = {k: 10.0 if "gripper" in k else 0.0 for k in KEYS}
    for tick, line in enumerate(sidecar.read_bytes().splitlines()):
        row = strict_json_loads(line)
        pose = row.get("q_follower")
        if pose != previous or any(type(v) not in (float, int) for v in pose.values()):
            raise ValueError("observation differs from the ideal follower's previous target")
        previous = row["a_clamped"]
        # The 8x8 RGB fixture and enrolled stride 8 retain exactly one RGB triplet.
        digest = hashlib.sha256(bytes([tick % 256]) * 3).hexdigest()
        matches = row.get("returned_frame_matches_snapshot")
        start, end = row.get("t_bus_read_start"), row.get("t_bus_read_end")
        snapshot, send = row.get("t_cam_snapshot"), row.get("t_send_start")
        if (
            not isinstance(matches, dict)
            or set(matches) != set(CAMERAS)
            or any(type(t) is not int for t in (start, end, snapshot, send))
            or not 0 <= start <= end <= snapshot <= send
        ):
            raise ValueError("incomplete fixture camera observations")
        for camera in CAMERAS:
            stamp = row.get("t_cam_" + camera)
            if (
                matches[camera] is not True
                or row.get(f"cam_{camera}_hash") != digest
                or type(stamp) is not int
                or not start <= stamp <= end
            ):
                raise ValueError(f"camera {camera} differs from this tick's generated input")


def _verify_report(out, receipt):
    if receipt.get("schema") != "native-cpu-feed-smoke-v1" or receipt.get("scope") != SCOPE:
        raise ValueError("unknown native smoke receipt")
    if (
        receipt.get("inputs") != INPUTS
        or receipt.get("checkpoint_origin") != ORIGIN
        or receipt.get("clocks") != CLOCKS
    ):
        raise ValueError("unexpected fixture inputs or checkpoint origin")
    packages = receipt.get("packages")
    if (
        not isinstance(packages, dict)
        or set(packages) != {"lerobot", "torch", "torchvision"}
        or any(not isinstance(v, str) or not v.strip() for v in packages.values())
    ):
        raise ValueError("native smoke package versions are incomplete")
    members = {str(p.relative_to(out)) for p in (out / "checkpoint").iterdir()}
    expected = {
        "checkpoint/" + name
        for name in (
            "config.json",
            "model.safetensors",
            "policy_preprocessor.json",
            "policy_postprocessor.json",
            "policy_preprocessor_step_3_normalizer_processor.safetensors",
            "policy_postprocessor_step_0_unnormalizer_processor.safetensors",
        )
    }
    if expected != members or set(receipt["sha256"]) != members | {SIDE, CHUNKS}:
        raise ValueError("incomplete checkpoint or trace inventory")
    for rel, digest in receipt["sha256"].items():
        path = out / rel
        if path.is_symlink() or not path.is_file() or _digest(path) != digest:
            raise ValueError(f"native smoke digest differs for {rel}")
    check_ready(receipt["ready"], receipt["sha256"]["checkpoint/model.safetensors"], 25)
    _check_checkpoint(out / "checkpoint")
    if receipt["seed"] != SEED or receipt["policy_factory"] != FACTORY:
        raise ValueError("unexpected fixture seed or inference factory")
    frame = receipt["first_payload"]
    if (
        frame["state_names"] != list(KEYS)
        or frame["state_shape"] != [12]
        or sorted((c["key"], c["shape"]) for c in frame["cameras_hwc"])
        != sorted(("observation.images." + k, [8, 8, 3]) for k in CAMERAS)
    ):
        raise ValueError("native refill payload layout differs")
    rebuilt = verify_chunk_log(out / CHUNKS, out / SIDE)
    _check_observations(out / SIDE)
    header, *body = [strict_json_loads(line) for line in (out / CHUNKS).read_bytes().splitlines()]
    ds = [r for r in body if r["kind"] == "delivery"]
    ticks = [r for r in body if r["kind"] == "tick"]
    if (
        header.get("sidecar_sha256") != receipt["sha256"][SIDE]
        or header["slot_end"] != "duration_elapsed"
        or len(rebuilt) != TICKS
        or rebuilt[0] != {}
        or [r["source_tick"] for r in ds] != [0, 12]
        or [r["arrival_tick"] for r in ds] != [1, 13]
        or any(r["disposition"] != "committed" or len(r["actions"]) != 25 for r in ds)
        or any(
            set(a) != set(KEYS)
            or any(type(v) not in (int, float) or not math.isfinite(v) for v in a.values())
            for r in ds
            for a in r["actions"]
        )
        or [r["issue_outcome"] for r in ticks] != ["no_action"] + ["sent"] * 13
        or [s["source_tick"] for s in ticks[-1]["sources"]] != [0, 12]
    ):
        raise ValueError("native chunk delivery, screening, blend or write coverage differs")
    return {
        "scope": SCOPE,
        "verified_ticks": len(rebuilt),
        "source_ticks": [r["source_tick"] for r in ds],
        "parameter_devices": receipt["ready"]["parameter_devices"],
        "checkpoint_sha256": receipt["sha256"]["checkpoint/model.safetensors"],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--out", type=Path)
    mode.add_argument("--verify", type=Path)
    parser.add_argument("--root", type=Path, default=Path("."))
    args = parser.parse_args(argv)
    result = verify(args.verify) if args.verify else run(args.root, args.out)
    print(canonical_json_line(result).decode().strip())


if __name__ == "__main__":
    main()
