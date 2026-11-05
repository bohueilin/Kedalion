"""Gate 1 records that SidecarRobot's tick log does not hold (appendix Table 6), per episode.

The record driver (Task 7.27) takes the readings; this module turns them into the fields of G4's
EpisodeMeta and invents nothing:

- Photometric lock (Table 6 row "Photometric lock"; design F20): the UVC controls of
  configs/data/photometric.yaml are written through macuvc after every connect, in file order
  (exposure needs manual mode first), and read back with GET_CUR; a failed GET_CUR (macuvc
  returns None) leaves the control out of the read-back, so G4 reports photometric.readback.
  The session's grey-card step gives the two ratios: lux meter after / before the step, and the
  mean grey level of the card region after / before. With the exposure locked they agree; an
  image ratio near 1.0 means auto-exposure is still active (G4's photometric.ratio).
- Thermal (Table 6 row "Thermal"): G4's temperature_rise_60s_c needs a Present_Temperature
  reading at least BASELINE_S before the episode's first frame; baseline_wait_s says how long
  the driver still has to wait, taking readings, before the episode may start.
- Encoder drops (Table 6 row "Encoder drops"): lerobot 0.6.1 counts dropped frames only in its
  StreamingVideoEncoder (datasets/video_utils.py:925, 1006-1009), which the frozen non-streaming
  encode does not build. The driver decodes each saved episode's segment of every video and
  counts its frames (count_in_window); encoder_mismatch gives G4's encoder_dropped_frames as
  abs(recorded - decoded) per camera, so any mismatch is a finding (a dropped frame later raises
  FrameTimestampError at decode, Table 6).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict

from kedalion.bringup.gate1_sidecar import BASELINE_S, NS_PER_S, TEMPERATURE
from kedalion.gates.episode_qa import PhotometricLock

TBD = "TBD-measure"


class CameraLock(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    uvc_name: str
    uvc_serial: str
    controls: dict[str, int | Literal["TBD-measure"]]
    grey_card_roi: tuple[int, int, int, int] | Literal["TBD-measure"]


class PhotometricConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: int
    cameras: dict[str, CameraLock]

    @classmethod
    def from_yaml(cls, path: Path) -> PhotometricConfig:
        return cls.model_validate(yaml.safe_load(Path(path).read_text(encoding="utf-8")))

    def lock(self, camera: str) -> CameraLock:
        """The camera's lock; refuses while any of its values is still TBD-measure."""
        lock = self.cameras[camera]
        missing = [name for name, value in lock.controls.items() if value == TBD]
        missing += [k for k in ("uvc_name", "uvc_serial") if getattr(lock, k) == TBD]
        missing += ["grey_card_roi"] if lock.grey_card_roi == TBD else []
        if missing:
            raise ValueError(f"configs/data/photometric.yaml {camera}: TBD-measure {missing}")
        return lock


def read_lock(controls: Mapping[str, Any], names: Iterable[str]) -> dict[str, int]:
    """GET_CUR of each named control (macuvc Control.value); failed or absent ones are left out."""
    values = {name: controls[name].value for name in names if name in controls}
    return {name: int(value) for name, value in values.items() if value is not None}


def apply_lock(controls: Mapping[str, Any], settings: Mapping[str, int]) -> dict[str, int]:
    """SET_CUR every setting in order, then return the GET_CUR read-back."""
    absent = sorted(set(settings) - set(controls))
    if absent:
        raise KeyError(f"the camera exposes no control {absent}")
    for name, value in settings.items():
        controls[name].value = value
    return read_lock(controls, settings)


def grey_level(frame: Any, roi: Sequence[int]) -> float:
    """Mean pixel value of the grey card region [x0, y0, x1, y1] of one frame (rows, columns)."""
    x0, y0, x1, y1 = roi
    region = frame[y0:y1, x0:x1]
    if region.size == 0:
        raise ValueError(f"grey card region {list(roi)} is empty")
    return float(region.mean())


def photometric_lock(
    written: Mapping[str, int],
    readback: Mapping[str, int],
    lux: tuple[float, float],
    grey: tuple[float, float],
) -> PhotometricLock:
    """G4's record; lux and grey are (before, after) the session's illuminance step."""
    return PhotometricLock(
        written=dict(written),
        readback=dict(readback),
        illuminance_step_ratio=lux[1] / lux[0],
        image_step_ratio=grey[1] / grey[0],
    )


def baseline_wait_s(telemetry_log: Sequence[tuple[int, Mapping[str, Any]]], now_ns: int) -> float:
    """Seconds until a Present_Temperature reading at least BASELINE_S old exists (0 once it
    does); kedalion.bringup.gate1_sidecar.episode_meta takes the rise from the latest such one."""
    stamps = [t for t, values in telemetry_log if isinstance(values.get(TEMPERATURE), Mapping)]
    if not stamps:
        return float(BASELINE_S)
    return max(0.0, (min(stamps) + BASELINE_S * NS_PER_S - now_ns) / NS_PER_S)


def count_in_window(stamps_s: Iterable[float], from_s: float, to_s: float, fps: int) -> int:
    """Frames whose presentation time lies in the segment [from_s, to_s) of a video file, with
    half a frame period of tolerance; stops at the first frame past the segment."""
    half = 0.5 / fps
    count = 0
    for stamp in stamps_s:
        if stamp >= to_s - half:
            break
        if stamp >= from_s - half:
            count += 1
    return count


def encoder_mismatch(recorded_frames: int, decoded: Mapping[str, int]) -> dict[str, int]:
    """G4's encoder_dropped_frames per camera: abs(recorded - decoded), 0 when they agree."""
    return {camera: abs(recorded_frames - count) for camera, count in decoded.items()}
