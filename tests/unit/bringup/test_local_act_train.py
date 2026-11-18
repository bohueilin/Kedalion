"""Use the existing Table 4a backbone bytes without invoking torchvision's URL loader."""

import hashlib
import io
import sys
from types import SimpleNamespace

import pytest


def planted(tmp_path):
    from kedalion.lerobot_adapters import local_act_train as local

    data = b"generated tensor bytes"
    digest = hashlib.sha256(data).hexdigest()
    url = "https://example.invalid/models/resnet18-" + digest[:8] + ".pth"
    path = tmp_path / "checkpoints" / url.rsplit("/", 1)[-1]
    path.parent.mkdir()
    path.write_bytes(data)
    return local, path, data, digest, url


def test_inspect_matches_official_hash_prefix_and_independent_full_pin(tmp_path):
    local, path, data, digest, url = planted(tmp_path)
    assert local.inspect_cached(tmp_path, url, digest) == {
        "weights": "ResNet18_Weights.IMAGENET1K_V1",
        "file": path.name,
        "sha256": digest,
        "bytes": len(data),
    }


@pytest.mark.parametrize("failure", ["missing", "damaged", "wrong-full-pin"])
def test_refusal_before_train_starts(tmp_path, failure):
    local, path, data, digest, url = planted(tmp_path)
    if failure == "missing":
        path.unlink()
    if failure == "damaged":
        path.write_bytes(data + b"changed")
    if failure == "wrong-full-pin":
        digest = "0" * 64
    api = SimpleNamespace(load_state_dict_from_url=lambda *a, **kw: pytest.fail("URL fetch"))
    with pytest.raises((OSError, ValueError)):
        local.train_from_cache(
            tmp_path,
            url,
            digest,
            ["--policy.type=act"],
            api,
            lambda *a, **kw: pytest.fail("deserialize"),
            lambda: pytest.fail("started"),
        )


def test_actual_loader_reads_the_verified_bytes_after_cache_replacement(tmp_path):
    local, path, data, digest, url = planted(tmp_path)
    original = lambda *a, **kw: pytest.fail("URL fetch")  # noqa: E731
    api = SimpleNamespace(load_state_dict_from_url=original)
    previous_argv = sys.argv[:]

    def deserialize(stream, *, map_location, weights_only):
        assert isinstance(stream, io.BytesIO) and weights_only is True
        return {"body": stream.read()}

    def train():
        assert sys.argv[1:] == ["--policy.type=act"]
        path.write_bytes(b"unexpected replacement")
        assert api.load_state_dict_from_url(url, progress=True, check_hash=True) == {"body": data}
        with pytest.raises(ValueError, match="unexpected.*backbone"):
            api.load_state_dict_from_url(url.replace("resnet18", "other"))
        raise RuntimeError("simulated training interruption")

    with pytest.raises(RuntimeError, match="interruption"):
        local.train_from_cache(
            tmp_path, url, digest, ["--policy.type=act"], api, deserialize, train
        )
    assert api.load_state_dict_from_url is original
    assert sys.argv == previous_argv


def test_normal_cli_sets_hub_offline_before_the_trainer(monkeypatch, tmp_path):
    from types import ModuleType

    local, path, data, digest, url = planted(tmp_path)
    import os

    monkeypatch.setenv("HF_HUB_OFFLINE", "0")
    monkeypatch.setenv("HF_TOKEN", "unused-fixture")
    monkeypatch.setenv("HUGGING_FACE_HUB_TOKEN", "unused-alias")
    for key in (
        "torch",
        "torchvision",
        "torchvision.models",
        "lerobot",
        "lerobot.scripts",
        "lerobot.scripts.lerobot_train",
    ):
        monkeypatch.setitem(sys.modules, key, ModuleType(key))
    torch = sys.modules["torch"]
    models = sys.modules["torchvision.models"]
    sys.modules["torchvision"].models = models
    torch.hub = SimpleNamespace(get_dir=lambda: str(tmp_path))
    torch.load = lambda *a, **kw: None
    models.ResNet18_Weights = SimpleNamespace(IMAGENET1K_V1=SimpleNamespace(url=url))
    models._api = SimpleNamespace(load_state_dict_from_url=None)

    def trainer():
        assert os.environ["HF_HUB_OFFLINE"] == "1"
        assert "HF_TOKEN" not in os.environ and "HUGGING_FACE_HUB_TOKEN" not in os.environ
        assert sys.argv[1:] == ["--policy.type=act"]
        return 0

    sys.modules["lerobot.scripts.lerobot_train"].main = trainer
    assert local.main(["train", "--expect", digest, "--", "--policy.type=act"]) == 0
