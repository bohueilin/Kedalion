"""Checkpoint replay must load every parameter locally without training-time initialization."""

import sys
from types import ModuleType

import pytest

from kedalion.lerobot_adapters.act_policy import act_chunks


class FactoryReached(Exception):
    """Stop before tensor work so this boundary test also runs in the core environment."""


def install_loader(monkeypatch):
    for path in (
        "torch",
        "lerobot",
        "lerobot.policies",
        "lerobot.policies.act",
        "lerobot.policies.factory",
    ):
        monkeypatch.setitem(sys.modules, path, ModuleType(path))
    sys.modules["lerobot.policies"].prepare_observation_for_inference = object()
    sys.modules["lerobot.policies.factory"].make_pre_post_processors = object()

    class Policy:
        @classmethod
        def from_pretrained(cls, path, **options):
            raise FactoryReached(path, options)

    sys.modules["lerobot.policies.act"].ACTPolicy = Policy


@pytest.mark.parametrize("whole", [False, True])
def test_act_reloads_every_saved_tensor_without_pretrained_initialization(
    tmp_path, monkeypatch, whole
):
    install_loader(monkeypatch)
    with pytest.raises(FactoryReached) as observed:
        act_chunks(str(tmp_path), "fixture", "bi_so_follower", [], device="cpu", whole_chunk=whole)
    path, options = observed.value.args
    assert str(path) == str(tmp_path)
    assert options["strict"] is True and options["local_files_only"] is True
    assert "--pretrained_backbone_weights=null" in options["cli_overrides"]
    assert "--device=cpu" in options["cli_overrides"]


def test_nonexistent_checkpoint_fails_before_any_model_or_hub_call(tmp_path, monkeypatch):
    install_loader(monkeypatch)
    with pytest.raises(FileNotFoundError, match="checkpoint directory"):
        act_chunks(str(tmp_path / "missing"), "fixture", "bi_so_follower", [], device="cpu")
