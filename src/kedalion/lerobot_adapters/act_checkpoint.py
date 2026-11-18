"""Restore every ACT parameter from an existing local LeRobot checkpoint."""

from __future__ import annotations

from pathlib import Path


def load_act_checkpoint(folder: str | Path, device: str):
    from lerobot.policies.act import ACTPolicy

    folder = Path(folder)
    if not folder.is_dir():
        raise FileNotFoundError(f"local ACT checkpoint directory is missing: {folder}")
    # LeRobot 0.6.1 builds ACT before loading its tensors. The saved backbone weight enum
    # would initialize it from torchvision. A complete checkpoint already contains the backbone.
    return ACTPolicy.from_pretrained(
        folder,
        local_files_only=True,
        strict=True,
        cli_overrides=["--pretrained_backbone_weights=null", f"--device={device}"],
    )
