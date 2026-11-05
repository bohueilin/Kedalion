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

from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict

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
