"""The native CPU feed smoke separates archived-input integrity from model/robot performance."""

import hashlib
import importlib
import importlib.util
import json
from pathlib import Path

import pytest

from kedalion.bringup.policy_link import PolicyLink

ROOT = Path(__file__).resolve().parents[2]


def smoke():
    module = "kedalion.sim.native_feed_smoke"
    assert importlib.util.find_spec(module), "native ACT feed smoke entry point is missing"
    return importlib.import_module(module)


def test_actual_link_can_wait_between_logical_ticks_without_consuming_a_reply():
    link = PolicyLink(
        "kedalion.bringup.policy_link:hold_still", {"target": {"a": 1.5}, "n_action_steps": 25}
    )
    try:
        link.wait_ready(timeout_s=60)
        assert hasattr(link, "reply_ready"), "the simulated clock needs a bounded readiness check"
        assert not link.reply_ready(0)
        assert link.request(0, {})
        assert link.reply_ready(10) and link.in_flight
        assert link.take().actions == [{"a": 1.5}] * 25 and not link.in_flight
    finally:
        link.close()


def test_smoke_rejects_existing_output_before_importing_optional_native_ml(tmp_path):
    dest = tmp_path / "occupied"
    dest.mkdir()
    (dest / "prior").write_text("fixture")
    with pytest.raises(FileExistsError):
        smoke().run(ROOT, dest)
    assert (dest / "prior").read_text() == "fixture"


def test_native_receipt_requires_actual_child_parameter_device_and_fixture_identity():
    module = smoke()
    for ready in [
        {"n_action_steps": 25, "checkpoint_sha256": "0" * 64},
        {"n_action_steps": 25, "checkpoint_sha256": "0" * 64, "parameter_devices": ["mps"]},
        {"n_action_steps": 2, "checkpoint_sha256": "0" * 64, "parameter_devices": ["cpu"]},
        {"n_action_steps": 25, "checkpoint_sha256": "1" * 64, "parameter_devices": ["cpu"]},
    ]:
        with pytest.raises(ValueError):
            module.check_ready(ready, "0" * 64, 25)


def assert_receipt_keeps_fixture_scope_and_processor_files(out):
    module = smoke()
    receipt = out / "receipt.json"
    source = receipt.read_bytes()
    recovered = json.loads(source)
    for key in ("inputs", "checkpoint_origin"):
        receipt.write_text(json.dumps(recovered | {key: "claimed physical training"}))
        with pytest.raises(ValueError, match="fixture"):
            module.verify(out)
    receipt.write_bytes(source)
    # Drop a saved processor state and recompute the local member inventory.
    missing = "checkpoint/policy_postprocessor_step_0_unnormalizer_processor.safetensors"
    (out / missing).unlink()
    recovered["sha256"].pop(missing)
    receipt.write_text(json.dumps(recovered))
    with pytest.raises(ValueError, match="inventory"):
        module.verify(out)


def assert_declared_architecture_and_processors(out):
    module = smoke()
    receipt_path = out / module.RECEIPT
    receipt = json.loads(receipt_path.read_bytes())
    changes = [
        ("config.json", ("type",), "diffusion"),
        ("config.json", ("vision_backbone",), "resnet152"),
        ("config.json", ("dim_model",), 4),
        ("config.json", ("n_encoder_layers",), 87),
        ("config.json", ("input_features", "observation.state", "shape"), [9]),
        ("config.json", ("output_features", "action", "type"), "STATE"),
        ("policy_postprocessor.json", ("steps",), []),
        ("policy_preprocessor.json", ("steps", 1, "registry_name"), "device_processor"),
        ("policy_preprocessor.json", ("steps", 2, "config", "device"), "mps"),
        ("policy_preprocessor.json", ("steps", 3, "state_file"), "unrelated.safetensors"),
        ("policy_postprocessor.json", ("steps", 0, "config", "norm_map", "ACTION"), "IDENTITY"),
    ]
    for name, location, value in changes:
        rel = "checkpoint/" + name
        path = out / rel
        data = path.read_bytes()
        metadata = json.loads(data)
        parent = metadata
        for key in location[:-1]:
            parent = parent[key]
        parent[location[-1]] = value
        altered = json.dumps(metadata).encode()
        path.write_bytes(altered)
        previous = receipt["sha256"][rel]
        receipt["sha256"][rel] = hashlib.sha256(altered).hexdigest()
        receipt_path.write_text(json.dumps(receipt))
        try:
            with pytest.raises(ValueError, match="configuration|processor"):
                module.verify(out)
        finally:
            path.write_bytes(data)
            receipt["sha256"][rel] = previous
            receipt_path.write_text(json.dumps(receipt))


@pytest.mark.parametrize(
    "packages",
    [
        None,
        {},
        {"torch": "2.11.0"},
        {"lerobot": "0.6.1", "torch": "2.11.0", "torchvision": " "},
        {"lerobot": True, "torch": "2.11.0", "torchvision": "0.26.0"},
        {"lerobot": "0.6.1", "torch": "2.11.0", "torchvision": "0.26.0", "other": "1"},
    ],
)
def test_receipt_requires_a_version_for_exactly_the_three_runtime_packages(tmp_path, packages):
    module = smoke()
    receipt = {
        "schema": "native-cpu-feed-smoke-v1",
        "scope": module.SCOPE,
        "inputs": module.INPUTS,
        "checkpoint_origin": module.ORIGIN,
        "clocks": module.CLOCKS,
    }
    if packages is not None:
        receipt["packages"] = packages
    (tmp_path / module.RECEIPT).write_text(json.dumps(receipt))
    with pytest.raises(ValueError, match="package"):
        module.verify(tmp_path)


def assert_fixture_sensor_and_tensor_evidence(out):
    module = smoke()
    receipt_path, chunk_path, side_path = [
        out / name for name in (module.RECEIPT, module.CHUNKS, module.SIDE)
    ]
    original = {p: p.read_bytes() for p in (receipt_path, chunk_path, side_path)}
    for field, value in [
        ("q_follower", None),
        ("cam_wrist_left_hash", "0" * 64),
        ("t_cam_wrist_right", None),
        ("returned_frame_matches_snapshot", {}),
    ]:
        rows = [json.loads(line) for line in original[side_path].splitlines()]
        if field == "q_follower":
            rows[12][field]["left_shoulder_pan.pos"] = 3456.0
        else:
            rows[12][field] = value
        side = b"".join((json.dumps(r) + "\n").encode() for r in rows)
        header, body = original[chunk_path].split(b"\n", 1)
        header = json.loads(header)
        header["sidecar_sha256"] = hashlib.sha256(side).hexdigest()
        chunk = (json.dumps(header) + "\n").encode() + body
        receipt = json.loads(original[receipt_path])
        receipt["sha256"].update(
            {
                module.CHUNKS: hashlib.sha256(chunk).hexdigest(),
                module.SIDE: header["sidecar_sha256"],
            }
        )
        side_path.write_bytes(side)
        chunk_path.write_bytes(chunk)
        receipt_path.write_text(json.dumps(receipt))
        try:
            with pytest.raises(ValueError, match="follower|camera"):
                module.verify(out)
        finally:
            for path, data in original.items():
                path.write_bytes(data)
    for rel in (
        "checkpoint/model.safetensors",
        "checkpoint/policy_postprocessor_step_0_unnormalizer_processor.safetensors",
    ):
        path = out / rel
        previous = path.read_bytes()
        receipt = json.loads(original[receipt_path])
        bad = b"" if rel.endswith("model.safetensors") else previous[:-4]
        path.write_bytes(bad)
        receipt["sha256"][rel] = hashlib.sha256(bad).hexdigest()
        if rel.endswith("model.safetensors"):
            receipt["ready"]["checkpoint_sha256"] = receipt["sha256"][rel]
        receipt_path.write_text(json.dumps(receipt))
        try:
            with pytest.raises(ValueError, match="tensor"):
                module.verify(out)
        finally:
            path.write_bytes(previous)
            receipt_path.write_bytes(original[receipt_path])


def test_optional_real_cpu_checkpoint_child_queue_and_post_guard_replay(tmp_path):
    pytest.importorskip("lerobot.policies.act")
    out = tmp_path / "native"
    module = smoke()
    module.run(ROOT, out)
    report = module.verify(out)
    assert report["verified_ticks"] == 14 and report["source_ticks"] == [0, 12]
    assert report["parameter_devices"] == ["cpu"]
    header = json.loads((out / module.CHUNKS).read_bytes().splitlines()[0])
    assert (
        header["sidecar_sha256"]
        == json.loads((out / module.RECEIPT).read_bytes())["sha256"][module.SIDE]
    )
    ckpt = out / "checkpoint/config.json"
    original = ckpt.read_bytes()
    ckpt.write_bytes(original + b"\n")
    with pytest.raises(ValueError, match="digest"):
        module.verify(out)
    ckpt.write_bytes(original)
    assert_declared_architecture_and_processors(out)
    assert_fixture_sensor_and_tensor_evidence(out)
    assert_receipt_keeps_fixture_scope_and_processor_files(out)


@pytest.mark.parametrize("timeout", [None, -0.1, float("inf"), float("nan")])
def test_reply_readiness_cannot_introduce_an_unbounded_clock_wait(timeout):
    link = PolicyLink(
        "kedalion.bringup.policy_link:hold_still", {"target": {"a": 1.5}, "n_action_steps": 25}
    )
    try:
        with pytest.raises(ValueError, match="finite"):
            link.reply_ready(timeout)
    finally:
        link.close()


def test_fake_camera_and_sidecar_can_share_worker_time_while_logical_guard_clock_stays_fixed():
    from itertools import count

    from kedalion.sim.feed_fault_bench import make_session

    host = count(9_000_000_000, 100).__next__
    s = make_session(ROOT, "control", 1, capture_clock=host)
    step = s.feed.step(s.robot)
    side = s.side.last_tick
    assert step.tick == 0 and s.clock() == 0
    assert 9_000_000_000 <= side["t_bus_read_start"] < side["t_bus_read_end"] < side["t_send_end"]
    assert side["t_bus_read_start"] <= side["t_cam_wrist_left"] <= side["t_cam_snapshot"]


@pytest.mark.parametrize("edit", ["bool_position", "late_frame", "late_snapshot"])
def test_fixture_observations_require_numeric_pose_and_a_frame_acquired_during_the_read(
    tmp_path, edit
):
    module = smoke()
    pose = {k: 10.0 if "gripper" in k else 0.0 for k in module.KEYS}
    row = {
        "q_follower": pose.copy(),
        "a_clamped": pose,
        "t_bus_read_start": 10,
        "t_bus_read_end": 20,
        "t_cam_snapshot": 24,
        "t_send_start": 30,
        "returned_frame_matches_snapshot": dict.fromkeys(module.CAMERAS, True),
    }
    for c in module.CAMERAS:
        row[f"t_cam_{c}"] = 15
        row[f"cam_{c}_hash"] = hashlib.sha256(bytes(3)).hexdigest()
    path = tmp_path / "side.jsonl"
    path.write_text(json.dumps(row) + "\n")
    module._check_observations(path)
    if edit == "bool_position":
        row["q_follower"]["left_shoulder_pan.pos"] = False
    elif edit == "late_frame":
        row["t_cam_wrist_left"] = 23
    else:
        row["t_cam_snapshot"] = 40
    path.write_text(json.dumps(row) + "\n")
    with pytest.raises(ValueError, match="camera|follower"):
        module._check_observations(path)
