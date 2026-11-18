"""Exercise the real ACT timing entry point on synthetic dataset, policy and clock objects."""

import json
import shutil
import sys
from contextlib import nullcontext
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest
import yaml

from kedalion.bringup import latency_components
from kedalion.evidence.canonical import sha256_hex
from kedalion.lerobot_adapters import inference_timing
from tests.unit.bringup.test_camera_latency import ROOT


def setup(root: Path, monkeypatch, change):
    for source in (
        "configs/bringup/table4c.yaml",
        "configs/data/recording.yaml",
        "configs/bringup/block1.yaml",
        "tools/verify_bundle.py",
    ):
        path = root / source
        path.parent.mkdir(exist_ok=True, parents=True)
        shutil.copy(ROOT / source, path)
    cfg = root / "configs/data/recording.yaml"
    recording = yaml.safe_load(cfg.read_bytes())
    recording.update(frozen=True, measured_bytes_per_episode=1000, measured_episode_s=1.0)
    cfg.write_text(yaml.safe_dump(recording))
    if change in {"short_warmup", "short_sample"}:
        cfg = root / "configs/bringup/table4c.yaml"
        data = yaml.safe_load(cfg.read_bytes())
        name = "inference_warmup" if change == "short_warmup" else "inference_timed"
        data[name] -= 1
        cfg.write_text(yaml.safe_dump(data))
    folder = root / "weights"
    folder.mkdir()
    weight = folder / "model.safetensors"
    weight.write_bytes(b"synthetic weights")
    events = []
    for name in (
        "torch",
        "lerobot",
        "lerobot.datasets",
        "lerobot.policies",
        "lerobot.policies.act",
        "lerobot.policies.factory",
    ):
        monkeypatch.setitem(sys.modules, name, ModuleType(name))
    torch = sys.modules["torch"]
    torch.__version__ = "synthetic"
    torch.device = lambda key: key
    torch.mps = SimpleNamespace(synchronize=lambda: events.append("sync"))
    torch.float32 = "float32"
    torch.uint8 = "uint8"
    torch.inference_mode = nullcontext

    class Tensor:
        dtype = torch.float32

        def unsqueeze(self, axis):
            assert axis == 0
            return self

        def to(self, device):
            assert device == "mps"
            return self

    class Dataset:
        def __init__(self, *args, **kwargs):
            self.meta = SimpleNamespace(camera_keys=["observation.images.wrist_left"])

        def __len__(self):
            return 1

        def __getitem__(self, index):
            return {"observation.images.wrist_left": Tensor(), "observation.state": Tensor()}

    class Policy:
        config = SimpleNamespace(n_action_steps=25)

        @classmethod
        def from_pretrained(cls, *args, **kwargs):
            events.append("load")
            if change == "swap":
                weight.write_bytes(b"changed during load")
            return cls()

        def to(self, *args, **kwargs):
            events.append(("to", kwargs))
            return self

        def eval(self):
            events.append("eval")
            return self

        def predict_action_chunk(self, batch):
            assert set(batch) == {"observation.images.wrist_left", "observation.state"}
            events.append("forward")

    sys.modules["lerobot.datasets"].LeRobotDataset = Dataset
    sys.modules["lerobot.policies.act"].ACTPolicy = Policy

    def preprocess(batch):
        events.append("preprocess")
        return batch

    sys.modules["lerobot.policies.factory"].make_pre_post_processors = lambda *args, **kwargs: (
        preprocess,
        None,
    )

    def clock():
        events.append("clock")
        return len(events) * 1_000_000

    monkeypatch.setattr(inference_timing, "time", SimpleNamespace(perf_counter_ns=clock))
    options = [
        "--root",
        str(root),
        "--policy-path",
        str(folder),
        "--repo-id",
        "local/fixture",
        "--dataset-root",
        str(root / "dataset"),
        "--evidence-dir",
        str(root / "packet"),
        "--run-id",
        "fake-bench",
    ]
    return options, events, weight


def test_fake_forward_binds_weights_actual_calls_and_scope_without_timing_prep(
    tmp_path, monkeypatch
):
    args, events, weight = setup(tmp_path, monkeypatch, None)
    assert inference_timing.main(args) == 0
    packet = tmp_path / "packet"
    payload = json.loads((packet / "inference_timing.json").read_bytes())
    digest = sha256_hex(weight.read_bytes())
    assert payload["checkpoint_sha256"] == digest and payload["warmup_calls"] == 100
    assert payload["scope"] == latency_components.ACT_FORWARD_SCOPE
    assert events.count("forward") == 1100 and events.count("sync") == 2200
    assert payload["forward_ms"] == [3.0] * 1000
    assert payload["observation_keys"] == ["observation.images.wrist_left", "observation.state"]
    assert payload["camera_keys"] == ["observation.images.wrist_left"]
    assert ("to", {"device": "mps", "dtype": "float32"}) in events and events.count("eval") == 1
    named = tmp_path / "exit/block1-05-act-chunk-inference.json"
    report = latency_components._inference((named, packet), digest)
    assert (
        report["n"] == 1000 and report["max_ms"] == 3.0 and report["status"] == "MEASURED_OFFLINE"
    )


@pytest.mark.parametrize("change", ["swap", "short_warmup", "short_sample"])
def test_refuses_changed_load_or_inadequate_protocol_before_forward(tmp_path, monkeypatch, change):
    args, events, _ = setup(tmp_path, monkeypatch, change)
    assert inference_timing.main(args) == 2
    assert "forward" not in events
    assert not (tmp_path / "packet").exists()
    assert not (tmp_path / "exit").exists()


def test_timing_uses_complete_local_checkpoint_with_mps_load_device(tmp_path, monkeypatch):
    args, _, _ = setup(tmp_path, monkeypatch, None)
    policy = sys.modules["lerobot.policies.act"].ACTPolicy

    class ReachedLoader(Exception):
        pass

    def capture(path, **options):
        assert str(path) == str(tmp_path / "weights")
        assert options["strict"] is True and options["local_files_only"] is True
        assert "--pretrained_backbone_weights=null" in options["cli_overrides"]
        assert "--device=mps" in options["cli_overrides"]
        raise ReachedLoader

    monkeypatch.setattr(policy, "from_pretrained", capture)
    with pytest.raises(ReachedLoader):
        inference_timing.main(args)
