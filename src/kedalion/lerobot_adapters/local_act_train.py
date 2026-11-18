"""Fresh Table 4a training with the declared ImageNet backbone supplied from local bytes.

TorchVision's weight loader is independent of HF_HUB_OFFLINE. Intercept its pinned
WeightsEnum.get_state_dict retrieval point in this single trainer process. Restore
the original entry on exit. All optimizer and dataset work stays in lerobot-train.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

WEIGHTS = "ResNet18_Weights.IMAGENET1K_V1"


def _cached(hub_dir: Path, url: str, expect: str | None):
    name = Path(urlsplit(url).path).name
    match = re.fullmatch(r"resnet18-([0-9a-f]{8,64})\.pth", name)
    if match is None:
        raise ValueError("unexpected torchvision ResNet18 weight filename")
    path = hub_dir / "checkpoints" / name
    try:
        data = path.read_bytes()
    except FileNotFoundError as exc:
        raise ValueError(f"missing the local Table 4a backbone at {path}") from exc
    digest = hashlib.sha256(data).hexdigest()
    if not digest.startswith(match[1]):
        raise ValueError("cached bytes differ from torchvision's published hash prefix")
    if expect is not None and expect != digest:
        raise ValueError("cached backbone differs from the retained SHA-256")
    return data, {"weights": WEIGHTS, "file": name, "sha256": digest, "bytes": len(data)}


def inspect_cached(hub_dir: Path, url: str, expect: str | None = None) -> dict:
    return _cached(hub_dir, url, expect)[1]


def train_from_cache(hub_dir, url, expect, flags, models_api, deserialize, trainer):
    """Feed only the verified in-memory snapshot to the Table 4a initializer."""
    data, _ = _cached(hub_dir, url, expect)

    def local_state_dict(requested_url, *, progress=True, check_hash=False, map_location=None):
        if requested_url != url:
            raise ValueError("unexpected torchvision backbone requested during local ACT training")
        return deserialize(io.BytesIO(data), map_location=map_location, weights_only=True)

    previous_loader = models_api.load_state_dict_from_url
    previous_argv = sys.argv
    try:
        models_api.load_state_dict_from_url = local_state_dict
        sys.argv = ["lerobot-train", *flags]
        return trainer()
    finally:
        sys.argv = previous_argv
        models_api.load_state_dict_from_url = previous_loader


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_subparsers(required=True, dest="mode")
    check = mode.add_parser("check", help="Print the exact local Table 4a weight digest")
    check.add_argument("--expect", help="Independently retained full SHA-256")
    run = mode.add_parser("train", help="Pass the arguments after -- to lerobot-train")
    run.add_argument("--expect", required=True)
    run.add_argument("flags", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    # Hugging Face reads its offline setting during import. This entry is also used
    # directly by the Stage A command, outside the paired benchmark subprocess.
    os.environ["HF_HUB_OFFLINE"] = "1"
    for token in ("HF_TOKEN", "HUGGING_FACE_HUB_TOKEN"):
        os.environ.pop(token, None)
    import torch
    from torchvision import models

    hub_dir = Path(torch.hub.get_dir())
    url = models.ResNet18_Weights.IMAGENET1K_V1.url
    try:
        if args.mode == "check":
            print(inspect_cached(hub_dir, url, args.expect)["sha256"])
            return 0
        if args.flags[:1] != ["--"] or "--policy.type=act" not in args.flags[1:]:
            parser.error("pass -- followed by the Table 4a lerobot-train arguments")
        from torchvision.models import _api

        def trainer():
            from lerobot.scripts.lerobot_train import main as train

            return train()

        return (
            train_from_cache(hub_dir, url, args.expect, args.flags[1:], _api, torch.load, trainer)
            or 0
        )
    except (OSError, ValueError) as exc:
        print(f"Local ACT training refused: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
