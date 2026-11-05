"""D-18 storage check and the frozen recording/codec configuration."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict

BYTES_PER_GB = 1_000_000_000  # decimal gigabytes, as in design D-18


class CodecNotFrozen(RuntimeError):
    """Recording is refused until configs/data/recording.yaml is frozen with measured values."""


class RgbEncoder(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    vcodec: str
    pix_fmt: str
    g: int | None
    crf: int | float | None
    preset: int | str | None
    fast_decode: int


class RecordingConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    schema_version: Literal[1]
    frozen: bool
    fps: int
    rgb_encoder: RgbEncoder
    streaming_encoding: bool
    measured_bytes_per_episode: int | Literal["TBD-measure"]
    measured_episode_s: float | Literal["TBD-measure"]


def free_gb(path: Path) -> float:
    return shutil.disk_usage(path).free / BYTES_PER_GB


def load_recording_config(path: Path, require_frozen: bool = True) -> RecordingConfig:
    config = RecordingConfig.model_validate(yaml.safe_load(Path(path).read_text(encoding="utf-8")))
    if require_frozen:
        if not config.frozen:
            raise CodecNotFrozen(f"{path}: frozen is false (design D-18)")
        if "TBD-measure" in (config.measured_bytes_per_episode, config.measured_episode_s):
            raise CodecNotFrozen(f"{path}: frozen without measured bytes per episode")
    return config
