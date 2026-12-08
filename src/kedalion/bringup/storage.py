"""D-18 storage check and the frozen recording/codec configuration."""

from __future__ import annotations

import math
import shutil
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict

BYTES_PER_GB = 1_000_000_000  # decimal gigabytes, as in design D-18
_CAPTURE_RESERVE_BYTES = 128 * 1024**2  # Parquet, metadata, and evidence
_RGB_STAGING_BYTES_PER_TICK = 4 * 1024**2  # Three 640 x 480 RGB PNGs and encode overhead


class CodecNotFrozen(RuntimeError):
    """Recording is refused until configs/data/recording.yaml is frozen with measured values."""


class InsufficientCaptureSpace(RuntimeError):
    """A capacity check refused a new episode before it produced frames."""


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


def require_capture_space(path: Path, duration_s: float, fps: int, *, video: bool = True) -> None:
    """Check peak scratch space on the destination filesystem before capture.

    The bound covers the configured RGB streams at the nominal frame count, even
    though encoded video is normally much smaller. Evidence-only paths use the reserve.
    """
    if not math.isfinite(duration_s) or duration_s < 0 or fps <= 0:
        raise ValueError("capture requires a finite nonnegative duration and positive frame rate")
    required = _CAPTURE_RESERVE_BYTES
    if video:
        required += math.ceil(duration_s * fps) * _RGB_STAGING_BYTES_PER_TICK
    destination = path.resolve()
    volume = next(p for p in (destination, *destination.parents) if p.is_dir())
    available = shutil.disk_usage(volume).free
    if available < required:
        raise InsufficientCaptureSpace(f"{available} bytes available, {required} bytes required")


def load_recording_config(path: Path, require_frozen: bool = True) -> RecordingConfig:
    config = RecordingConfig.model_validate(yaml.safe_load(Path(path).read_text(encoding="utf-8")))
    if require_frozen:
        if not config.frozen:
            raise CodecNotFrozen(f"{path}: frozen is false (design D-18)")
        if "TBD-measure" in (config.measured_bytes_per_episode, config.measured_episode_s):
            raise CodecNotFrozen(f"{path}: frozen without measured bytes per episode")
    return config
