## G4. Gate 1: episode QA over the per-tick sidecar

Scope: this group builds Gate 1, the episode-admission gate of design 3.6 and appendix Table 6, as a pure function of stored bytes. It defines the per-tick sidecar that every recorded episode must carry (LeRobot stores `timestamp = frame_index / fps` and records no camera, bus or loop timing [doc-stated: lerobot@7e241bd src/lerobot/datasets/dataset_writer.py:223-227; appendix Table 6 precondition]), loads the Table 6 thresholds from `configs/gates/episode_qa.yaml` (pilot-derived values ship as `TBD-measure`), computes every Table 6 metric, assembles a PASS / CONDITIONAL / HOLD / INVALID_EVIDENCE verdict in which INVALID_EVIDENCE prevails and nothing compensates, ships a synthetic clean control plus the four planted defects of design 3.6 (timestamp skew, dropped frames, velocity spike, stale calibration hash), and adds `kedalion qa`. Everything here is hardware-free and imports neither lerobot, serial nor cv2: no step in this group moves hardware or energizes a servo. Writing sidecars during recording, quarantining dataset episodes, the 10-episode pilot that fills the `TBD-measure` values, and the false-reject measurement belong to G7.

All commands run from the repository root (`cd Kedalion`). Code passes `uv run ruff check` and `uv run ruff format --check` under G1's `[tool.ruff]` settings (ruff 0.17.3, line length 100, rules `B, E, F, I, UP, W`); every lint step runs both [computed: Python 3.12.12].

**Depends on (names from the brief):**
- G1: `pyproject.toml` with `pydantic>=2`, `PyYAML`, `pytest`, `ruff`; `src/kedalion/cli.py` with `main(argv=None) -> int`. Contract A1 (G1 Task 1.2): `build_parser()` imports every `"<module>:<function>"` entry of `REGISTRARS` and calls it with the subparsers object; the function adds one subcommand and sets `func`; `main` returns `int(args.func(args))`. Task 4.12 adds one `REGISTRARS` entry.
- G2: `kedalion.evidence.canonical.canonical_json_bytes` and `sha256_hex` with the Hermes semantics of D-12 (sorted keys, `(",", ":")`, `ensure_ascii=False`, `-0.0` normalized, non-finite rejected) [doc-stated: Hermes@5c44823 src/hermes/evidence/canonical.py:1-44]. The pinned clean-control digests in Task 4.6 depend on exactly these bytes.
- G3 (done before G4; Task 4.5 imports Task 3.1's module, Task 4.12 edits Task 3.18's `REGISTRARS` entry): `kedalion.gates.verdicts` with `Gate1Verdict` and `Finding(id, severity, message)`; severities are the Hermes strings `INFO | WARNING | ERROR | CRITICAL` [doc-stated: Hermes@5c44823 src/hermes/domain/enums.py:57-71].

**Interfaces added** (all hardware-free):
- `kedalion.gates.episode_qa` (the brief's module): constants `SIDECAR_META = "meta.json"`, `SIDECAR_TICKS = "ticks.jsonl"`; frozen strict pydantic records `BusRead`, `CameraTick`, `SidecarTick`, `PhotometricLock`, `EpisodeMeta`; `SidecarError(ValueError)`; `sidecar_line(record) -> bytes`; `write_sidecar(episode_dir, ticks, meta) -> None`; `load_sidecar(episode_dir) -> tuple[list[SidecarTick], EpisodeMeta]`; `EpisodeQAConfig` with `from_yaml(path)`; severity constants `CRITICAL, ERROR, WARNING, INFO`; `Gate1Result(verdict, findings, metrics={}, qa_gate_version="", trim_start_index=0, episode_index=None, session_id=None)` with property `admitted`; `verdict_from_findings(findings) -> Gate1Verdict`; `fill_pilot_thresholds(cfg, pilot) -> EpisodeQAConfig`; `evaluate_episode(ticks, meta, cfg) -> Gate1Result` (brief signature); `evaluate_episode_dir(episode_dir, cfg) -> Gate1Result`; `gate_record(result, config_sha256) -> dict`.
- `kedalion.gates.qa_metrics`: `WRAP_PERIOD_DEG`, `nearest_rank(values, q)`, `intervals(stamps)`, `camera_ages(t_loop_s, t_frame_s)`, `duplicate_stats(frame_hashes) -> (duplicates, longest_run)`, `unwrap_deg(series, period_deg=WRAP_PERIOD_DEG)`, `step_magnitudes(series)`, `velocity_spikes(q_deg, t_s, limit_deg_s) -> list[int]`, `idle_trim_start(q_by_joint, t_s, speed_deg_per_frame, min_idle_s) -> int`, `end_hold_s(q_by_joint, t_s, speed_deg_per_frame) -> float`, `pooled_p999(step_lists)`, `joint_matches(name, suffixes)`.
- `kedalion.gates.planted`: `FPS`, `CAMERA`, `BUS`, `TASK`, `JOINTS`, `clean_episode()`, `plant_timestamp_skew`, `plant_dropped_frames`, `plant_velocity_spike`, `plant_stale_calibration_hash`, `PLANTED`, `write_fixture_set(root) -> dict[str, Path]`; `python -m kedalion.gates.planted <dir>`.
- `kedalion.gates.qa_cli`: `DEFAULT_CONFIG`, `register(subparsers)`, `run(args) -> int`; CLI `kedalion qa <episode_dir>... [--config PATH] [--out DIR]`, exit 0 when every episode is admitted, else 1.

**Sidecar contract (what G7's recorder writes; one directory per episode).** Every stamp is seconds on one monotonic host clock (`time.perf_counter()`), the clock LeRobot's OpenCV reader thread already uses [doc-stated: lerobot@7e241bd src/lerobot/cameras/opencv/camera_opencv.py:470-479].

| Table 6 sidecar item [doc-stated: appendix Table 6, sidecar paragraph] | Field | Notes |
|---|---|---|
| `t_loop_start` | `SidecarTick.t_loop_start_s` | loop period is derived as the difference of consecutive values, so it cannot disagree with the stamps |
| `t_bus_read_start/end`, `read_retry_count`, `status_byte` per bus | `SidecarTick.buses[<bus>]: BusRead` | `status` is the Status register (address 65) per motor when it was polled that tick, else `null`; LeRobot's `sync_read` discards per-servo error bytes, so the recorder must read Status itself [doc-stated: lerobot@7e241bd src/lerobot/motors/motors_bus.py:1173-1197; feetech-servo-sdk 1.0.0 scservo_sdk/group_sync_read.py:66-67] |
| `t_cam_<name>` + `cam_<name>_seq` + arrival-interval log | `SidecarTick.cameras[<name>]: CameraTick` | `t_frame_s` = arrival stamp of the newest frame, `seq` = frames delivered so far, `frame_hash` = hash of the downscaled newest frame (Table 6 duplicate rule), `arrivals_s` = arrival stamps since the previous tick |
| `CycleTimer` `slot_overruns` | `SidecarTick.slot_overrun` | one flag per tick |
| `a_raw`, `a_clamped`, clamp/cage/watchdog flags | `a_raw`, `a_clamped`, `clamped`, `cage_flag`, `watchdog_flag` | the gate rejects a tick whose `clamped` flag disagrees with `a_raw != a_clamped` |
| follower positions | `q_follower_deg` | LeRobot DEGREES units; gripper 0-100 [doc-stated: appendix Table 1.25] |
| encoder `_dropped_frames` per video key | `EpisodeMeta.encoder_dropped_frames[<camera>]` | abs(frames recorded - frames decoded from the saved video segment), from G7's post-episode decode check: LeRobot's `StreamingVideoEncoder._dropped_frames` (a private per-video-key dict, cleared at `start_episode`) exists only when streaming encoding is on, and the frozen recording config keeps LeRobot's non-streaming encode [doc-stated: lerobot@7e241bd src/lerobot/datasets/video_utils.py:881, 925, 943, 1006-1009; appendix Table 6 encoder-drops row, which cites [LR-video_utils]: a dropped frame later raises `FrameTimestampError` at decode]. The field name is kept so the pinned clean-control bytes of Task 4.6 stay valid |
| `Present_Temperature` per motor at start/end | `temperature_start_c`, `temperature_end_c`, `temperature_rise_60s_c` | rise = reading at start minus the reading 60 s earlier (the Table 6 "dT/dt <= 0 over 60 s" rule) |
| calibration hash, photometric lock | `calibration_sha256`, `dataset_calibration_sha256`, `photometric_locks[<camera>]` | Table 6 calibration-integrity and photometric-lock rows |

**Verdict assembly** [experience: this plan's reading of the Table 6 wording; the precedence itself is doc-stated in design 3.6 and Hermes@5c44823 src/hermes/gates/release.py:384-447]:

| Severity | Verdict | Used for |
|---|---|---|
| `CRITICAL` | INVALID_EVIDENCE | malformed or self-inconsistent sidecar, missing evidence (no Status poll, no encoder decode check, no photometric lock record), calibration hash differing from the dataset epoch, clamp flag disagreeing with stored actions |
| `ERROR` | HOLD (not admitted pending review; unrelated to the HOLD stop action of design 3.10) | every Table 6 reject rule: camera age, arrival gap, duplicates, loop period, overruns, achieved frames, bus read failure, nonzero status, encoder drops, follower velocity spike, thermal, photometric read-back or ratio, clamp rate |
| `WARNING` | CONDITIONAL (admitted, review) | Table 6 "flag" and "review" rules: leader spikes, end hold < 1 s, duration outside the band, cage or watchdog flags; and every check whose threshold is still `TBD-measure` (`config.not_evaluated`), so an unevaluated check never yields PASS |
| `INFO` | no effect | idle-trim index, use of the no-load velocity prior |

Structural defects are checked first; when any exists, no metric runs and the verdict is INVALID_EVIDENCE.

Not covered here (left to G7 or later): writing sidecars during recording and the camera arrival-log hook; moving HOLD/INVALID_EVIDENCE episodes to quarantine (this group never deletes anything); the Table 6 `tolerance_s` row, which is a dataset-loader setting; the one-time synchronisation commissioning of Table 6; the pilot false-reject rate.

### Task 4.1: Sidecar schema and canonical sidecar files

**Files:**
- Create if absent: `src/kedalion/gates/__init__.py` (empty)
- Create: `src/kedalion/gates/episode_qa.py`
- Test: `tests/unit/test_gate1_schema.py`

**Step 1: Write the failing test**

If `src/kedalion/gates/__init__.py` does not exist yet, create it as an empty file. Then create `tests/unit/test_gate1_schema.py`:

```python
"""Gate 1 sidecar schema: strict records, canonical LF lines, path-free errors."""

import json

import pytest

from kedalion.gates.episode_qa import (
    BusRead,
    CameraTick,
    EpisodeMeta,
    PhotometricLock,
    SidecarError,
    SidecarTick,
    load_sidecar,
    sidecar_line,
    write_sidecar,
)


def _tick(index: int) -> SidecarTick:
    return SidecarTick(
        frame_index=index,
        t_loop_start_s=100.0 + index,
        slot_overrun=False,
        buses={
            "follower": BusRead(
                t_read_start_s=100.0 + index,
                t_read_end_s=100.5 + index,
                retry_count=0,
                read_failed=False,
                status={"gripper": 0},
            )
        },
        cameras={
            "top": CameraTick(
                t_frame_s=99.5 + index,
                seq=index,
                frame_hash=f"h{index}",
                arrivals_s=[99.5 + index],
            )
        },
        q_follower_deg={"gripper": 10.0},
        a_raw={"gripper": 10.0},
        a_clamped={"gripper": 10.0},
        clamped=False,
        cage_flag=False,
        watchdog_flag=False,
    )


def _meta() -> EpisodeMeta:
    digest = "0" * 64
    return EpisodeMeta(
        episode_index=3,
        session_id="s1",
        task="t",
        fps=30,
        cameras={"top": 30},
        t_start_s=99.0,
        t_end_s=102.0,
        temperature_start_c={"gripper": 30.0},
        temperature_end_c={"gripper": 31.0},
        temperature_rise_60s_c={"gripper": 0.0},
        calibration_sha256={"follower": digest},
        dataset_calibration_sha256={"follower": digest},
        photometric_locks={
            "top": PhotometricLock(
                written={"gain": 0},
                readback={"gain": 0},
                illuminance_step_ratio=2.0,
                image_step_ratio=2.0,
            )
        },
        encoder_dropped_frames={"top": 0},
    )


def test_sidecar_round_trip_preserves_every_record(tmp_path):
    ticks = [_tick(0), _tick(1)]
    write_sidecar(tmp_path / "ep", ticks, _meta())
    assert load_sidecar(tmp_path / "ep") == (ticks, _meta())


def test_sidecar_line_is_canonical_json_with_one_lf():
    line = sidecar_line(_tick(0))
    assert line.endswith(b"}\n")
    assert line.count(b"\n") == 1
    canonical = json.dumps(json.loads(line), sort_keys=True, separators=(",", ":"))
    assert line[:-1] == canonical.encode("utf-8")


def test_unknown_field_is_rejected():
    with pytest.raises(ValueError, match="Extra inputs are not permitted"):
        SidecarTick.model_validate({**_tick(0).model_dump(), "extra": 1})


def test_bool_is_not_accepted_as_a_retry_count():
    with pytest.raises(ValueError, match="valid integer"):
        BusRead(t_read_start_s=0.0, t_read_end_s=0.0, retry_count=True, read_failed=False)


def test_non_finite_stamp_is_rejected():
    line = sidecar_line(_tick(0)).replace(b'"t_loop_start_s":100.0', b'"t_loop_start_s":NaN')
    with pytest.raises(ValueError, match="finite number"):
        SidecarTick.model_validate_json(line)


def test_invalid_tick_line_names_file_line_and_field(tmp_path):
    write_sidecar(tmp_path / "ep", [_tick(0)], _meta())
    with (tmp_path / "ep" / "ticks.jsonl").open("ab") as handle:
        handle.write(b'{"frame_index": -1}\n')
    with pytest.raises(SidecarError, match=r"^ticks\.jsonl:2: frame_index: "):
        load_sidecar(tmp_path / "ep")


def test_missing_sidecar_error_carries_no_local_path(tmp_path):
    with pytest.raises(SidecarError) as error:
        load_sidecar(tmp_path / "absent")
    assert str(error.value) == "cannot read meta.json: No such file or directory"
```

**Step 2: Run the test to verify it fails**

Run: `uv run pytest tests/unit/test_gate1_schema.py -v`
Expected: FAIL at collection, `E   ModuleNotFoundError: No module named 'kedalion.gates.episode_qa'`, summary `1 error in`.

**Step 3: Write the minimal implementation**

Create `src/kedalion/gates/episode_qa.py`:

```python
"""Gate 1: episode admission over the per-tick sidecar (appendix Table 6, design 3.6).

LeRobot stores timestamp = frame_index / fps and records no camera, bus or loop
timing, so every episode carries a sidecar directory: meta.json (one EpisodeMeta) and
ticks.jsonl (one SidecarTick per completed send_action). evaluate_episode is a pure
function of those records and the frozen EpisodeQAConfig. All stamps are seconds on
one monotonic host clock.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from kedalion.evidence.canonical import canonical_json_bytes

SIDECAR_META = "meta.json"
SIDECAR_TICKS = "ticks.jsonl"

NonNegativeInt = Annotated[int, Field(ge=0)]
PositiveInt = Annotated[int, Field(gt=0)]
PositiveFloat = Annotated[float, Field(gt=0)]
NonNegativeFloat = Annotated[float, Field(ge=0)]
Fraction = Annotated[float, Field(ge=0, le=1)]
Sha256 = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class _Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True, allow_inf_nan=False)


class BusRead(_Record):
    """One bus transaction in a tick (Table 6: read window, retries, status byte)."""

    t_read_start_s: float
    t_read_end_s: float
    retry_count: NonNegativeInt
    read_failed: bool
    #: Status register (address 65) per motor when polled in this tick, else None.
    status: dict[str, NonNegativeInt] | None = None


class CameraTick(_Record):
    """Newest frame of one camera at tick time plus the reader thread's arrival log."""

    t_frame_s: float
    seq: NonNegativeInt
    frame_hash: str = Field(min_length=1)
    #: Arrival stamps of the frames delivered since the previous tick, oldest first.
    arrivals_s: list[float]


class SidecarTick(_Record):
    frame_index: NonNegativeInt
    t_loop_start_s: float
    slot_overrun: bool
    buses: dict[str, BusRead] = Field(min_length=1)
    cameras: dict[str, CameraTick]
    q_follower_deg: dict[str, float] = Field(min_length=1)
    a_raw: dict[str, float]
    a_clamped: dict[str, float]
    clamped: bool
    cage_flag: bool
    watchdog_flag: bool


class PhotometricLock(_Record):
    """UVC controls written at connect, their GET_CUR read-back, grey-card step test."""

    written: dict[str, int] = Field(min_length=1)
    readback: dict[str, int]
    illuminance_step_ratio: PositiveFloat
    image_step_ratio: PositiveFloat


class EpisodeMeta(_Record):
    schema_version: Literal[1] = 1
    episode_index: NonNegativeInt
    session_id: str = Field(min_length=1)
    task: str = Field(min_length=1)
    fps: PositiveInt
    #: Camera name -> nominal camera frame rate (f_cam).
    cameras: dict[str, PositiveInt] = Field(min_length=1)
    t_start_s: float
    t_end_s: float
    temperature_start_c: dict[str, float] = Field(min_length=1)
    temperature_end_c: dict[str, float]
    #: Present_Temperature at episode start minus the reading 60 s earlier, per motor.
    temperature_rise_60s_c: dict[str, float]
    calibration_sha256: dict[str, Sha256] = Field(min_length=1)
    dataset_calibration_sha256: dict[str, Sha256] = Field(min_length=1)
    photometric_locks: dict[str, PhotometricLock]
    #: Per camera: abs(recorded frames - frames decoded from the saved video) (Table 6).
    encoder_dropped_frames: dict[str, NonNegativeInt]


class SidecarError(ValueError):
    """The sidecar bytes do not parse as one EpisodeMeta plus SidecarTick lines."""


def sidecar_line(record: BaseModel) -> bytes:
    """One canonical JSON record terminated by LF (the sidecar's only line format)."""
    return canonical_json_bytes(record.model_dump(mode="json")) + b"\n"


def write_sidecar(episode_dir: Path, ticks: Sequence[SidecarTick], meta: EpisodeMeta) -> None:
    episode_dir.mkdir(parents=True, exist_ok=True)
    (episode_dir / SIDECAR_META).write_bytes(sidecar_line(meta))
    (episode_dir / SIDECAR_TICKS).write_bytes(b"".join(sidecar_line(tick) for tick in ticks))


def load_sidecar(episode_dir: Path) -> tuple[list[SidecarTick], EpisodeMeta]:
    meta = _parse(EpisodeMeta, _read(episode_dir / SIDECAR_META), SIDECAR_META)
    lines = _read(episode_dir / SIDECAR_TICKS).splitlines()
    ticks = [
        _parse(SidecarTick, line, f"{SIDECAR_TICKS}:{number}")
        for number, line in enumerate(lines, start=1)
    ]
    return ticks, meta


def _read(path: Path) -> bytes:
    try:
        return path.read_bytes()
    except OSError as error:
        raise SidecarError(f"cannot read {path.name}: {error.strerror}") from error


def _parse[M: BaseModel](model: type[M], payload: bytes, where: str) -> M:
    try:
        return model.model_validate_json(payload)
    except ValidationError as error:
        first = error.errors()[0]
        location = ".".join(str(part) for part in first["loc"])
        raise SidecarError(f"{where}: {location}: {first['msg']}") from error
```

**Step 4: Run the test to verify it passes, then lint**

Run: `uv run pytest tests/unit/test_gate1_schema.py -v`
Expected: PASS, `7 passed`.
Run: `uv run ruff check src/kedalion/gates tests/unit`
Expected: `All checks passed!`

Run: `uv run ruff format --check src/kedalion/gates tests/unit`

Expected: `40 files already formatted`

**Step 5: Commit**

```bash
git add src/kedalion/gates/__init__.py src/kedalion/gates/episode_qa.py tests/unit/test_gate1_schema.py
git commit -m "feat(gates): Gate 1 sidecar schema with canonical meta.json and ticks.jsonl"
```

### Task 4.2: Gate 1 config from configs/gates/episode_qa.yaml

**Files:**
- Create: `configs/gates/episode_qa.yaml`
- Modify: `src/kedalion/gates/episode_qa.py`
- Test: `tests/unit/test_gate1_config.py`

**Step 1: Write the failing test**

Create `tests/unit/test_gate1_config.py`:

```python
"""Gate 1 config: Table 6 values load, pilot-derived values ship as TBD-measure."""

import re
from pathlib import Path

import pytest
import yaml

from kedalion.gates.episode_qa import EpisodeQAConfig

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "gates" / "episode_qa.yaml"


def test_shipped_config_reproduces_the_table6_numbers():
    cfg = EpisodeQAConfig.from_yaml(CONFIG)
    fps = 30
    assert round(cfg.loop_period_p99_factor / fps, 4) == 0.04  # Table 6: p99 <= 40 ms
    assert round(cfg.camera_age_p99_factor / fps, 3) == 0.04  # Table 6: 40 ms at 30 fps
    assert round(cfg.camera_age_max_factor / fps, 4) == 0.0667  # Table 6: 66.7 ms
    tick_limit = cfg.velocity_spike_factor * cfg.follower_v_noload_deg_s / fps
    assert round(tick_limit, 1) == 11.3  # Table 6: 11.3 deg/tick at 30 Hz, 12 V
    assert cfg.duplicate_run_reject_at == {30: 3, 60: 2}


def test_pilot_derived_values_ship_as_tbd_measure():
    cfg = EpisodeQAConfig.from_yaml(CONFIG)
    assert cfg.follower_commissioned_peak_deg_s is None
    assert cfg.leader_spike_p999_deg_per_tick == {}
    assert cfg.task_median_duration_s == {}


def test_every_top_level_value_cites_a_table_row_or_tbd_measure():
    for line in CONFIG.read_text(encoding="utf-8").splitlines():
        if re.match(r"^[a-z0-9_]+:", line):
            comment = line.partition("  # ")[2]
            assert "Table " in comment or "TBD-measure" in comment, line


def test_unknown_key_and_unordered_band_are_rejected(tmp_path):
    data = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    bad = tmp_path / "bad.yaml"
    bad.write_text(yaml.safe_dump({**data, "surprise": 1}), encoding="utf-8")
    with pytest.raises(ValueError, match="Extra inputs are not permitted"):
        EpisodeQAConfig.from_yaml(bad)
    bad.write_text(yaml.safe_dump({**data, "duration_band": [3.0, 0.5]}), encoding="utf-8")
    with pytest.raises(ValueError, match="low < high"):
        EpisodeQAConfig.from_yaml(bad)
```

**Step 2: Run the test to verify it fails**

Run: `uv run pytest tests/unit/test_gate1_config.py -v`
Expected: FAIL at collection, `E   ImportError: cannot import name 'EpisodeQAConfig' from 'kedalion.gates.episode_qa'`, summary `1 error in`.

**Step 3: Write the config file**

Create `configs/gates/episode_qa.yaml`. Every top-level value cites its appendix row or says `TBD-measure` (the test enforces it). The 270.3 deg/s prior is the ST-3215-C018 no-load speed at 12 V [doc-stated: appendix Table 1.5]; with a 7.4 V follower SKU the prior is 312.5 deg/s instead [doc-stated: appendix Table 6 velocity row], so set this value for the purchased SKU (C018 vs C047 is unverified [doc-stated: appendix Table 1.6]).

```yaml
# Gate 1 (episode QA) thresholds. Each top-level value cites its appendix row or is TBD-measure.
# Labels of the underlying numbers are in appendix Table 6. T_cam = 1 / camera fps.
qa_gate_version: "gate1-v0.1.0"  # Table 6 gate governance: version recorded per episode
camera_age_p99_factor: 1.2  # Table 6 camera age: p99 <= 1.2 x T_cam
camera_age_max_factor: 2.0  # Table 6 camera age: max <= 2 x T_cam
arrival_gap_max_factor: 2.0  # Table 6 camera arrival gap: no gap > 2 x T_cam
duplicate_fraction_floor: 0.02  # Table 6 duplicate frames: fraction <= max(2%, ...)
duplicate_beat_factor: 1.5  # Table 6 duplicate frames: ... 1.5 x abs(1 - f_cam / f_loop)
duplicate_run_reject_at: {30: 3, 60: 2}  # Table 6 duplicates: no run >= 3 (60 fps camera: >= 2)
loop_period_p99_factor: 1.2  # Table 6 loop period: p99 <= 40 ms = 1.2 x 33.3 ms
slot_overrun_rate_max: 0.02  # Table 6 loop period: slot_overruns <= 2% of ticks
achieved_frames_min_factor: 0.9  # Table 6 achieved frames: >= 0.9 x fps x wall duration
velocity_spike_factor: 1.25  # Table 6 follower joint velocity spike: 1.25 x v_noload x dt
follower_v_noload_deg_s: 270.3  # Table 1.5 and Table 6: ST-3215-C018 no-load speed at 12 V
follower_commissioned_peak_deg_s: null  # TBD-measure: commissioned peak replaces it (Table 6)
# Table 1.1 arm joints in degrees; the gripper is 0-100, not degrees (Table 1.25)
spike_joint_suffixes: [shoulder_pan, shoulder_lift, elbow_flex, wrist_flex, wrist_roll]  # Table 1.1
unwrap_joint_suffixes: [wrist_roll]  # Table 6 velocity spike: unwrap wrist_roll (0..4095 seam)
leader_spike_p999_deg_per_tick: {}  # TBD-measure: per-joint p99.9 of a 10-episode pilot (Table 6)
idle_speed_deg_per_frame: 0.5  # Table 6 idle trimming: every joint speed < 0.5 deg/frame
leading_idle_trim_s: 0.5  # Table 6 idle trimming: trim only leading idle > 0.5 s
end_hold_min_s: 1.0  # Table 6 idle trimming: keep >= 1 s of hold at goal
duration_band: [0.5, 3.0]  # Table 6 episode duration: 0.5-3 x the task median
task_median_duration_s: {}  # TBD-measure: per-task median demonstration from the pilot (Table 6)
temp_end_max_c: 60.0  # Table 6 thermal: no follower motor > 60 C at episode end
temp_start_max_c: 55.0  # Table 6 thermal: episode start requires all <= 55 C
temp_start_rise_60s_max_c: 0.0  # Table 6 thermal: dT/dt <= 0 over the 60 s before start
photometric_ratio_tolerance: 0.10  # Table 6 photometric lock: ratio within +-10% of the step
clamp_rate_max: 0.01  # Table 6 slew clamp rate: reject > 1% clamped ticks
```

**Step 4: Write the config model**

In `src/kedalion/gates/episode_qa.py`, replace everything from `from __future__ import annotations` down to (not including) the line `SIDECAR_META = "meta.json"` with this import block, keeping one blank line before `SIDECAR_META`:

```python
from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from kedalion.evidence.canonical import canonical_json_bytes
```

Then append to the end of the file (two blank lines before it):

```python
class EpisodeQAConfig(BaseModel):
    """Frozen Gate 1 thresholds; the shipped YAML cites each Table 6 row."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True, allow_inf_nan=False)

    qa_gate_version: str = Field(min_length=1)
    camera_age_p99_factor: PositiveFloat
    camera_age_max_factor: PositiveFloat
    arrival_gap_max_factor: PositiveFloat
    duplicate_fraction_floor: Fraction
    duplicate_beat_factor: PositiveFloat
    duplicate_run_reject_at: dict[PositiveInt, PositiveInt]
    loop_period_p99_factor: PositiveFloat
    slot_overrun_rate_max: Fraction
    achieved_frames_min_factor: PositiveFloat
    velocity_spike_factor: PositiveFloat
    follower_v_noload_deg_s: PositiveFloat
    follower_commissioned_peak_deg_s: PositiveFloat | None
    spike_joint_suffixes: list[str] = Field(min_length=1)
    unwrap_joint_suffixes: list[str]
    leader_spike_p999_deg_per_tick: dict[str, NonNegativeFloat]
    idle_speed_deg_per_frame: PositiveFloat
    leading_idle_trim_s: PositiveFloat
    end_hold_min_s: PositiveFloat
    duration_band: list[PositiveFloat] = Field(min_length=2, max_length=2)
    task_median_duration_s: dict[str, PositiveFloat]
    temp_end_max_c: float
    temp_start_max_c: float
    temp_start_rise_60s_max_c: float
    photometric_ratio_tolerance: Fraction
    clamp_rate_max: Fraction

    @model_validator(mode="after")
    def _band_is_ordered(self) -> EpisodeQAConfig:
        low, high = self.duration_band
        if not low < high:
            raise ValueError("duration_band must be [low, high] with low < high")
        return self

    @classmethod
    def from_yaml(cls, path: Path) -> EpisodeQAConfig:
        return cls.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
```

**Step 5: Run the test to verify it passes, then lint**

Run: `uv run pytest tests/unit/test_gate1_config.py -v`
Expected: PASS, `4 passed`.
Run: `uv run ruff check src/kedalion/gates tests/unit`
Expected: `All checks passed!`

Run: `uv run ruff format --check src/kedalion/gates tests/unit`

Expected: `41 files already formatted`

**Step 6: Commit**

```bash
git add configs/gates/episode_qa.yaml src/kedalion/gates/episode_qa.py tests/unit/test_gate1_config.py
git commit -m "feat(gates): Gate 1 thresholds from Table 6 with pilot values TBD-measure"
```

### Task 4.3: Timing metrics (nearest-rank percentile, intervals, camera age, duplicates)

**Files:**
- Create: `src/kedalion/gates/qa_metrics.py`
- Test: `tests/unit/test_gate1_timing_metrics.py`

**Step 1: Write the failing test**

Create `tests/unit/test_gate1_timing_metrics.py`:

```python
"""Gate 1 timing metrics: nearest-rank percentile, intervals, camera age, duplicates."""

import pytest

from kedalion.gates.qa_metrics import (
    camera_ages,
    duplicate_stats,
    intervals,
    nearest_rank,
)


def test_nearest_rank_vectors():
    hundred = [float(v) for v in range(1, 101)]
    assert nearest_rank(hundred, 0.99) == 99.0
    assert nearest_rank(hundred, 1.0) == 100.0
    assert nearest_rank([float(v) for v in range(1, 11)], 0.99) == 10.0
    assert nearest_rank([float(v) for v in range(1, 1001)], 0.999) == 999.0
    assert nearest_rank([3.0, 1.0, 2.0], 0.5) == 2.0


def test_nearest_rank_rejects_empty_input_and_bad_q():
    with pytest.raises(ValueError, match="at least one"):
        nearest_rank([], 0.5)
    with pytest.raises(ValueError, match="0 < q <= 1"):
        nearest_rank([1.0], 0.0)


def test_intervals_and_camera_ages():
    assert intervals([0.0, 0.5, 1.5]) == [0.5, 1.0]
    assert intervals([0.0]) == []
    assert camera_ages([1.0, 2.0], [0.75, 1.5]) == [0.25, 0.5]
    with pytest.raises(ValueError):
        camera_ages([1.0], [0.5, 0.6])


def test_duplicate_stats_counts_duplicates_and_the_longest_run():
    assert duplicate_stats(["a", "b", "c"]) == (0, 0)
    assert duplicate_stats(["a", "a", "b", "b", "b", "b", "c"]) == (4, 3)
    assert duplicate_stats(["a"]) == (0, 0)
```

**Step 2: Run the test to verify it fails**

Run: `uv run pytest tests/unit/test_gate1_timing_metrics.py -v`
Expected: FAIL at collection, `E   ModuleNotFoundError: No module named 'kedalion.gates.qa_metrics'`, summary `1 error in`.

**Step 3: Write the minimal implementation**

Create `src/kedalion/gates/qa_metrics.py`. The nearest-rank method is named so the stdlib verifier of G2 can re-derive the same percentile from stored bytes (design 3.9 asks for "latency percentiles by a named method").

```python
"""Pure metric functions for Gate 1 (episode QA, appendix Table 6); no I/O, no limits.

Percentiles use the nearest-rank method (the ceil(q * n)-th smallest value), named
here so the stdlib verifier can re-derive every number from the stored sidecar bytes.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Sequence


def nearest_rank(values: Sequence[float], q: float) -> float:
    """Nearest-rank percentile: the ceil(q * n)-th smallest value, for 0 < q <= 1."""
    if not values:
        raise ValueError("nearest_rank needs at least one value")
    if not 0.0 < q <= 1.0:
        raise ValueError("q must satisfy 0 < q <= 1")
    ordered = sorted(values)
    rank = max(1, math.ceil(round(q * len(ordered), 9)))
    return ordered[rank - 1]


def intervals(stamps: Sequence[float]) -> list[float]:
    """Differences between consecutive stamps (loop periods, frame arrival gaps)."""
    return [later - earlier for earlier, later in itertools.pairwise(stamps)]


def camera_ages(t_loop_s: Sequence[float], t_frame_s: Sequence[float]) -> list[float]:
    """Age of the newest frame at each tick: t_loop_start minus its arrival stamp."""
    return [loop - frame for loop, frame in zip(t_loop_s, t_frame_s, strict=True)]


def duplicate_stats(frame_hashes: Sequence[str]) -> tuple[int, int]:
    """(duplicates, longest run): a duplicate is a tick whose frame hash equals the
    previous tick's; a run is a maximal stretch of consecutive duplicates."""
    duplicates = run = longest = 0
    for previous, current in itertools.pairwise(frame_hashes):
        if current == previous:
            duplicates += 1
            run += 1
            longest = max(longest, run)
        else:
            run = 0
    return duplicates, longest
```

**Step 4: Run the test to verify it passes, then lint**

Run: `uv run pytest tests/unit/test_gate1_timing_metrics.py -v`
Expected: PASS, `4 passed`.
Run: `uv run ruff check src/kedalion/gates tests/unit`
Expected: `All checks passed!`

Run: `uv run ruff format --check src/kedalion/gates tests/unit`

Expected: `43 files already formatted`

**Step 5: Commit**

```bash
git add src/kedalion/gates/qa_metrics.py tests/unit/test_gate1_timing_metrics.py
git commit -m "feat(gates): Gate 1 timing metrics with a nearest-rank percentile"
```

### Task 4.4: Motion metrics (wrist_roll unwrap, velocity spikes, idle trim, end hold)

**Files:**
- Modify: `src/kedalion/gates/qa_metrics.py`
- Test: `tests/unit/test_gate1_motion_metrics.py`

`wrist_roll` is calibrated over 0..4095 and LeRobot's DEGREES normalization is not clamped, so the reading wraps at about +-180 deg [doc-stated: lerobot@7e241bd src/lerobot/robots/so_follower/so_follower.py:135-143 and src/lerobot/motors/motors_bus.py:854-911]. One revolution is 4096 steps [doc-stated: appendix Table 1.11] at 360/4095 deg per step [doc-stated: appendix Table 1.25], so the unwrap period is 360 x 4096 / 4095 = 360.0879 deg [computed]. The Table 6 velocity prior is 1.25 x 270.3 deg/s x dt = 11.26 deg per 1/30 s tick, printed as 11.3 in Table 6 [computed].

**Step 1: Write the failing test**

Create `tests/unit/test_gate1_motion_metrics.py`:

```python
"""Gate 1 motion metrics: wrist_roll unwrap, velocity spikes, idle trim, end hold."""

import pytest

from kedalion.gates.qa_metrics import (
    WRAP_PERIOD_DEG,
    end_hold_s,
    idle_trim_start,
    joint_matches,
    pooled_p999,
    step_magnitudes,
    unwrap_deg,
    velocity_spikes,
)

T30 = [i / 30 for i in range(60)]


def test_wrap_period_is_one_revolution_in_lerobot_degrees():
    assert WRAP_PERIOD_DEG == pytest.approx(360.0879, abs=1e-4)


def test_unwrap_removes_the_wrist_roll_seam():
    steps = step_magnitudes(unwrap_deg([178.0, 180.0, -178.0, -176.0]))
    assert steps == pytest.approx([2.0, 2.0879, 2.0], abs=1e-4)


def test_unwrap_keeps_ordinary_motion():
    assert unwrap_deg([10.0, 20.0, -150.0]) == [10.0, 20.0, -150.0]
    assert unwrap_deg([]) == []


def test_velocity_spike_uses_the_table6_prior_per_tick():
    limit_deg_s = 1.25 * 270.3  # Table 6 prior at 12 V: 11.3 deg/tick at 30 Hz
    assert velocity_spikes([0.0, 11.0, 22.5], T30[:3], limit_deg_s) == [2]
    assert velocity_spikes([0.0, 20.0], [0.0, 0.1], limit_deg_s) == []  # late tick, real dt


def test_long_leading_idle_is_trimmed_to_the_last_still_tick():
    q = {"elbow_flex": [0.0] * 20 + [float(k) for k in range(1, 41)]}
    assert idle_trim_start(q, T30, 0.5, 0.5) == 19  # idle span 19/30 s > 0.5 s


def test_short_leading_idle_is_kept():
    q = {"elbow_flex": [0.0] * 10 + [float(k) for k in range(1, 51)]}
    assert idle_trim_start(q, T30, 0.5, 0.5) == 0  # idle span 9/30 s


def test_end_hold_is_the_trailing_still_segment():
    q = {"elbow_flex": [float(k) for k in range(30)] + [29.0] * 30}
    assert end_hold_s(q, T30, 0.5) == pytest.approx(1.0)


def test_pooled_p999_and_joint_matching():
    assert pooled_p999([[1.0, 2.0], [3.0]]) == 3.0
    assert joint_matches("left_wrist_roll", ["wrist_roll"])
    assert joint_matches("wrist_roll", ["wrist_roll"])
    assert not joint_matches("left_gripper", ["wrist_roll"])
    assert not joint_matches("xwrist_roll", ["wrist_roll"])
```

**Step 2: Run the test to verify it fails**

Run: `uv run pytest tests/unit/test_gate1_motion_metrics.py -v`
Expected: FAIL at collection, `E   ImportError: cannot import name 'WRAP_PERIOD_DEG' from 'kedalion.gates.qa_metrics'`, summary `1 error in`.

**Step 3: Write the minimal implementation**

In `src/kedalion/gates/qa_metrics.py`, replace the import block (from `from __future__ import annotations` down to, not including, `def nearest_rank`) with the following, keeping two blank lines before `def nearest_rank`:

```python
from __future__ import annotations

import itertools
import math
from collections.abc import Iterable, Mapping, Sequence
```

Then append to the end of the file (two blank lines before it):

```python
#: One encoder revolution in LeRobot degrees: 4096 steps per revolution (appendix
#: Table 1.11) at 360/4095 degrees per step (LeRobot DEGREES, appendix Table 1.25).
WRAP_PERIOD_DEG = 360.0 * 4096 / 4095


def unwrap_deg(series: Sequence[float], period_deg: float = WRAP_PERIOD_DEG) -> list[float]:
    """Remove encoder-seam jumps: shift each step by whole periods into +-P/2."""
    if not series:
        return []
    unwrapped = [series[0]]
    offset = 0.0
    for previous, current in itertools.pairwise(series):
        offset -= period_deg * round((current - previous) / period_deg)
        unwrapped.append(current + offset)
    return unwrapped


def step_magnitudes(series: Sequence[float]) -> list[float]:
    """Absolute per-tick change of one joint channel."""
    return [abs(later - earlier) for earlier, later in itertools.pairwise(series)]


def velocity_spikes(q_deg: Sequence[float], t_s: Sequence[float], limit_deg_s: float) -> list[int]:
    """Tick indices i >= 1 with abs(q[i] - q[i-1]) > limit_deg_s * (t[i] - t[i-1])."""
    if len(q_deg) != len(t_s):
        raise ValueError("q_deg and t_s differ in length")
    return [
        i
        for i in range(1, len(q_deg))
        if abs(q_deg[i] - q_deg[i - 1]) > limit_deg_s * (t_s[i] - t_s[i - 1])
    ]


def _moving(q_by_joint: Mapping[str, Sequence[float]], i: int, speed: float) -> bool:
    return any(abs(series[i] - series[i - 1]) >= speed for series in q_by_joint.values())


def idle_trim_start(
    q_by_joint: Mapping[str, Sequence[float]],
    t_s: Sequence[float],
    speed_deg_per_frame: float,
    min_idle_s: float,
) -> int:
    """First tick to keep. When every joint stays below speed_deg_per_frame per tick for
    longer than min_idle_s at the start, keep from the last still tick; otherwise 0."""
    n = len(t_s)
    first_moving = next((i for i in range(1, n) if _moving(q_by_joint, i, speed_deg_per_frame)), n)
    idle_end = first_moving - 1
    return idle_end if t_s[idle_end] - t_s[0] > min_idle_s else 0


def end_hold_s(
    q_by_joint: Mapping[str, Sequence[float]],
    t_s: Sequence[float],
    speed_deg_per_frame: float,
) -> float:
    """Length of the trailing segment in which every joint stays below the speed."""
    last_moving = next(
        (i for i in range(len(t_s) - 1, 0, -1) if _moving(q_by_joint, i, speed_deg_per_frame)),
        0,
    )
    return t_s[-1] - t_s[last_moving]


def pooled_p999(step_lists: Iterable[Sequence[float]]) -> float:
    """Nearest-rank p99.9 (Table 6 leader spikes) of steps pooled over episodes."""
    pooled = [step for steps in step_lists for step in steps]
    return nearest_rank(pooled, 0.999)


def joint_matches(name: str, suffixes: Iterable[str]) -> bool:
    """True when a joint key equals a suffix or ends with "_<suffix>"."""
    return any(name == suffix or name.endswith("_" + suffix) for suffix in suffixes)
```

**Step 4: Run the test to verify it passes, then lint**

Run: `uv run pytest tests/unit/test_gate1_motion_metrics.py -v`
Expected: PASS, `8 passed`.
Run: `uv run ruff check src/kedalion/gates tests/unit`
Expected: `All checks passed!`

Run: `uv run ruff format --check src/kedalion/gates tests/unit`

Expected: `44 files already formatted`

**Step 5: Commit**

```bash
git add src/kedalion/gates/qa_metrics.py tests/unit/test_gate1_motion_metrics.py
git commit -m "feat(gates): wrist_roll unwrap, velocity spikes, idle trim and end hold"
```

### Task 4.5: Verdict assembly with INVALID_EVIDENCE precedence

**Files:**
- Read: `src/kedalion/gates/verdicts.py` (created by G3 Task 3.1)
- Modify: `src/kedalion/gates/episode_qa.py`
- Test: `tests/unit/test_gate1_verdict.py`

**Step 1: Confirm the shared verdict module exists (G3 Task 3.1)**

Run: `test -f src/kedalion/gates/verdicts.py && echo present || echo absent`

Expected: `present`.

If it prints `absent`, stop and run G3 first: G3 Task 3.1 owns this module (`Gate1Verdict`, `Severity`, `Finding`), and this task never creates or edits it.

**Step 2: Write the failing test**

Create `tests/unit/test_gate1_verdict.py`:

```python
"""Gate 1 verdict assembly: INVALID_EVIDENCE prevails, nothing compensates."""

import pytest

from kedalion.gates.episode_qa import Gate1Result, verdict_from_findings
from kedalion.gates.verdicts import Finding, Gate1Verdict


def test_shared_vocabulary_matches_the_brief():
    assert [v.value for v in Gate1Verdict] == [
        "PASS",
        "CONDITIONAL",
        "HOLD",
        "INVALID_EVIDENCE",
    ]
    assert Finding(id="a", severity="INFO", message="b").severity == "INFO"


@pytest.mark.parametrize(
    ("severities", "expected"),
    [
        ((), Gate1Verdict.PASS),
        (("INFO",), Gate1Verdict.PASS),
        (("WARNING", "INFO"), Gate1Verdict.CONDITIONAL),
        (("WARNING", "ERROR"), Gate1Verdict.HOLD),
        (("ERROR", "CRITICAL", "WARNING"), Gate1Verdict.INVALID_EVIDENCE),
    ],
)
def test_invalid_evidence_prevails_and_nothing_compensates(severities, expected):
    findings = [Finding(id="x", severity=s, message="m") for s in severities]
    assert verdict_from_findings(findings) == expected


def test_only_pass_and_conditional_are_admitted():
    admitted = {v for v in Gate1Verdict if Gate1Result(verdict=v, findings=()).admitted}
    assert admitted == {Gate1Verdict.PASS, Gate1Verdict.CONDITIONAL}
```

**Step 3: Run the test to verify it fails**

Run: `uv run pytest tests/unit/test_gate1_verdict.py -v`
Expected: FAIL at collection, `E   ImportError: cannot import name 'Gate1Result' from 'kedalion.gates.episode_qa'`, summary `1 error in`.

**Step 4: Write the minimal implementation**

In `src/kedalion/gates/episode_qa.py`, replace the import block (from `from __future__ import annotations` down to, not including, `SIDECAR_META = "meta.json"`) with:

```python
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from kedalion.evidence.canonical import canonical_json_bytes
from kedalion.gates.verdicts import Finding, Gate1Verdict
```

Then append to the end of the file (two blank lines before it):

```python
CRITICAL, ERROR, WARNING, INFO = "CRITICAL", "ERROR", "WARNING", "INFO"
#: Non-compensatory precedence, first match wins; INVALID_EVIDENCE prevails
#: (Table 6 gate governance).
_PRECEDENCE = (
    (CRITICAL, Gate1Verdict.INVALID_EVIDENCE),
    (ERROR, Gate1Verdict.HOLD),
    (WARNING, Gate1Verdict.CONDITIONAL),
)


@dataclass(frozen=True)
class Gate1Result:
    verdict: Gate1Verdict
    findings: tuple[Finding, ...]
    metrics: dict[str, float] = field(default_factory=dict)
    qa_gate_version: str = ""
    trim_start_index: int = 0
    episode_index: int | None = None
    session_id: str | None = None

    @property
    def admitted(self) -> bool:
        """PASS and CONDITIONAL are kept; HOLD and INVALID_EVIDENCE are quarantined."""
        return self.verdict in (Gate1Verdict.PASS, Gate1Verdict.CONDITIONAL)


def verdict_from_findings(findings: Sequence[Finding]) -> Gate1Verdict:
    severities = {str(finding.severity) for finding in findings}
    for severity, verdict in _PRECEDENCE:
        if severity in severities:
            return verdict
    return Gate1Verdict.PASS
```

**Step 5: Run the test to verify it passes, then lint**

Run: `uv run pytest tests/unit/test_gate1_verdict.py -v`
Expected: PASS, `7 passed`.
Run: `uv run ruff check src/kedalion/gates tests/unit`
Expected: `All checks passed!`

Run: `uv run ruff format --check src/kedalion/gates tests/unit`

Expected: `45 files already formatted`

**Step 6: Commit**

```bash
git add src/kedalion/gates/episode_qa.py tests/unit/test_gate1_verdict.py
git commit -m "feat(gates): Gate 1 verdict precedence, INVALID_EVIDENCE prevails"
```

### Task 4.6: Clean-control episode and pilot-threshold filling

**Files:**
- Create: `src/kedalion/gates/planted.py`
- Modify: `src/kedalion/gates/episode_qa.py`
- Test: `tests/unit/test_gate1_builder.py`

The clean control is synthetic test data (a 3.3 s single-arm episode at 30 fps with one camera), never a measurement. `fill_pilot_thresholds` is the function G7 runs on the 10-episode pilot to replace the two `TBD-measure` mappings (leader spike p99.9 per joint, median duration per task); tests use the clean control as its own one-episode "pilot" so that no number is invented. The pinned digests were computed by running this exact code [computed: macOS arm64, CPython 3.12.12; the data uses only IEEE add, multiply, divide and `%`, so other platforms should give the same bytes, unverified until CI runs the test on Ubuntu].

**Step 1: Write the failing test**

Create `tests/unit/test_gate1_builder.py`:

```python
"""Gate 1 clean control: pinned bytes, a wrist_roll seam crossing, pilot fill."""

from pathlib import Path

import pytest

from kedalion.evidence.canonical import sha256_hex
from kedalion.gates.episode_qa import (
    EpisodeQAConfig,
    fill_pilot_thresholds,
    write_sidecar,
)
from kedalion.gates.planted import JOINTS, TASK, clean_episode
from kedalion.gates.qa_metrics import step_magnitudes, unwrap_deg

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "gates" / "episode_qa.yaml"
CLEAN_TICKS_SHA256 = "42a1968946d0215b9f74b6be9ede6157577b565d689eb97793750846573200bb"
CLEAN_META_SHA256 = "753501c4ebe231c543f78cd019a42c1eefabd7677f8369e719fd2450fffb6e35"
TBD_FIELDS = {"leader_spike_p999_deg_per_tick", "task_median_duration_s"}


def test_clean_control_bytes_are_pinned(tmp_path):
    write_sidecar(tmp_path / "clean", *clean_episode())
    assert sha256_hex((tmp_path / "clean" / "ticks.jsonl").read_bytes()) == CLEAN_TICKS_SHA256
    assert sha256_hex((tmp_path / "clean" / "meta.json").read_bytes()) == CLEAN_META_SHA256


def test_clean_control_crosses_the_wrist_roll_seam():
    ticks, _ = clean_episode()
    roll = [tick.q_follower_deg["wrist_roll"] for tick in ticks]
    assert max(step_magnitudes(roll)) > 300.0  # raw seam jump
    assert max(step_magnitudes(unwrap_deg(roll))) < 1.0  # physical motion


def test_pilot_fill_replaces_only_the_tbd_measure_fields():
    cfg = EpisodeQAConfig.from_yaml(CONFIG)
    filled = fill_pilot_thresholds(cfg, [clean_episode()])
    assert filled.task_median_duration_s == {TASK: pytest.approx(3.311)}
    assert set(filled.leader_spike_p999_deg_per_tick) == set(JOINTS)
    assert filled.leader_spike_p999_deg_per_tick["wrist_roll"] < 1.0  # unwrapped
    assert filled.model_dump(exclude=TBD_FIELDS) == cfg.model_dump(exclude=TBD_FIELDS)
```

**Step 2: Run the test to verify it fails**

Run: `uv run pytest tests/unit/test_gate1_builder.py -v`
Expected: FAIL at collection, `E   ImportError: cannot import name 'fill_pilot_thresholds' from 'kedalion.gates.episode_qa'`, summary `1 error in`.

**Step 3: Add pilot filling to the gate module**

In `src/kedalion/gates/episode_qa.py`, replace the import block (from `from __future__ import annotations` down to, not including, `SIDECAR_META = "meta.json"`) with:

```python
from __future__ import annotations

import statistics
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from kedalion.evidence.canonical import canonical_json_bytes
from kedalion.gates.qa_metrics import (
    joint_matches,
    pooled_p999,
    step_magnitudes,
    unwrap_deg,
)
from kedalion.gates.verdicts import Finding, Gate1Verdict
```

Then append to the end of the file (two blank lines before it):

```python
def fill_pilot_thresholds(
    cfg: EpisodeQAConfig, pilot: Sequence[tuple[Sequence[SidecarTick], EpisodeMeta]]
) -> EpisodeQAConfig:
    """Return cfg with the pilot-derived TBD-measure fields computed from pilot
    episodes: per-joint leader step p99.9 (wrist_roll unwrapped) and per-task median
    duration (Table 6)."""
    joints = sorted(pilot[0][0][0].a_raw)
    leader = {
        joint: pooled_p999(
            step_magnitudes(_channel([tick.a_raw[joint] for tick in ticks], joint, cfg))
            for ticks, _ in pilot
        )
        for joint in joints
    }
    durations: dict[str, list[float]] = {}
    for _, meta in pilot:
        durations.setdefault(meta.task, []).append(meta.t_end_s - meta.t_start_s)
    medians = {task: statistics.median(values) for task, values in durations.items()}
    return EpisodeQAConfig.model_validate(
        cfg.model_dump()
        | {"leader_spike_p999_deg_per_tick": leader, "task_median_duration_s": medians}
    )


def _channel(series: list[float], joint: str, cfg: EpisodeQAConfig) -> list[float]:
    if joint_matches(joint, cfg.unwrap_joint_suffixes):
        return unwrap_deg(series)
    return series
```

**Step 4: Write the clean-control builder**

Create `src/kedalion/gates/planted.py`:

```python
"""Synthetic Gate 1 sidecars: one clean control and the planted defects that MUST fail.

Every number in this module is synthetic test data, placed well inside or well
outside the Table 6 limits. None of them is a lab threshold, a measurement or a
hardware fact.
"""

from __future__ import annotations

import hashlib

from kedalion.gates.episode_qa import (
    BusRead,
    CameraTick,
    EpisodeMeta,
    PhotometricLock,
    SidecarTick,
)
from kedalion.gates.qa_metrics import WRAP_PERIOD_DEG

FPS = 30
CAMERA = "top"
BUS = "follower"
TASK = "clean-control"
JOINTS = (
    "shoulder_pan",
    "shoulder_lift",
    "elbow_flex",
    "wrist_flex",
    "wrist_roll",
    "gripper",
)
_T0 = 100.0
_IDLE, _MOVE, _HOLD = 3, 60, 36
_START = {
    "shoulder_pan": 0.0,
    "shoulder_lift": -20.0,
    "elbow_flex": 30.0,
    "wrist_flex": 10.0,
    "wrist_roll": 170.0,
    "gripper": 10.0,
}
_TRAVEL = {
    "shoulder_pan": 30.0,
    "shoulder_lift": 25.0,
    "elbow_flex": -40.0,
    "wrist_flex": 15.0,
    "wrist_roll": 20.0,
    "gripper": 40.0,
}
_CAMERA_LEAD_S = 0.012


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _wrap(angle_deg: float) -> float:
    half = WRAP_PERIOD_DEG / 2
    return (angle_deg + half) % WRAP_PERIOD_DEG - half


def _pose(i: int) -> dict[str, float]:
    s = min(max((i - _IDLE) / _MOVE, 0.0), 1.0)
    blend = s * s * (3.0 - 2.0 * s)
    pose = {joint: _START[joint] + _TRAVEL[joint] * blend for joint in JOINTS}
    pose["wrist_roll"] = _wrap(pose["wrist_roll"])  # crosses the encoder seam at +180 deg
    return pose


def _frame(k: int) -> tuple[float, str]:
    return _T0 + k / FPS - _CAMERA_LEAD_S, _digest(f"{CAMERA}:{k}")[:16]


def clean_episode() -> tuple[list[SidecarTick], EpisodeMeta]:
    """3.3 s single-arm episode: still start, smooth move with a wrist_roll seam
    crossing, 1.4 s hold; one 30 fps camera delivering one frame per tick; no clamps,
    faults or drops."""
    n = _IDLE + _MOVE + _HOLD
    ticks = []
    for i in range(n):
        t = _T0 + i / FPS + 0.001 * ((7 * i) % 5)
        t_frame, frame_hash = _frame(i)
        target = _pose(min(i + 1, n - 1))
        ticks.append(
            SidecarTick(
                frame_index=i,
                t_loop_start_s=t,
                slot_overrun=False,
                buses={
                    BUS: BusRead(
                        t_read_start_s=t + 0.0003,
                        t_read_end_s=t + 0.0013,
                        retry_count=0,
                        read_failed=False,
                        status={joint: 0 for joint in JOINTS} if i % FPS == 0 else None,
                    )
                },
                cameras={
                    CAMERA: CameraTick(
                        t_frame_s=t_frame,
                        seq=i,
                        frame_hash=frame_hash,
                        arrivals_s=[t_frame],
                    )
                },
                q_follower_deg=_pose(i),
                a_raw=target,
                a_clamped=target,
                clamped=False,
                cage_flag=False,
                watchdog_flag=False,
            )
        )
    lock = {
        "auto_exposure_mode": 1,
        "exposure_time_abs": 50,
        "gain": 0,
        "wb_temperature": 4600,
    }
    meta = EpisodeMeta(
        episode_index=0,
        session_id="session-0001",
        task=TASK,
        fps=FPS,
        cameras={CAMERA: FPS},
        t_start_s=_T0 - 0.01,
        t_end_s=ticks[-1].t_loop_start_s + 1 / FPS,
        temperature_start_c={joint: 35.0 for joint in JOINTS},
        temperature_end_c={joint: 41.0 for joint in JOINTS},
        temperature_rise_60s_c={joint: -0.2 for joint in JOINTS},
        calibration_sha256={
            BUS: _digest("follower-cal"),
            "leader": _digest("leader-cal"),
        },
        dataset_calibration_sha256={
            BUS: _digest("follower-cal"),
            "leader": _digest("leader-cal"),
        },
        photometric_locks={
            CAMERA: PhotometricLock(
                written=lock,
                readback=dict(lock),
                illuminance_step_ratio=2.0,
                image_step_ratio=1.96,
            )
        },
        encoder_dropped_frames={CAMERA: 0},
    )
    return ticks, meta
```

**Step 5: Run the test to verify it passes, then lint**

Run: `uv run pytest tests/unit/test_gate1_builder.py -v`
Expected: PASS, `3 passed`.
Run: `uv run ruff check src/kedalion/gates tests/unit`
Expected: `All checks passed!`

Run: `uv run ruff format --check src/kedalion/gates tests/unit`

Expected: `47 files already formatted`

**Step 6: Commit**

```bash
git add src/kedalion/gates/planted.py src/kedalion/gates/episode_qa.py tests/unit/test_gate1_builder.py
git commit -m "feat(gates): synthetic Gate 1 clean control and pilot threshold filling"
```

### Task 4.7: evaluate_episode with structural (INVALID_EVIDENCE) checks

**Files:**
- Modify: `src/kedalion/gates/episode_qa.py`
- Test: `tests/unit/test_gate1_structure.py`

**Step 1: Write the failing test**

Create `tests/unit/test_gate1_structure.py`:

```python
"""Gate 1 structural checks: a malformed sidecar is INVALID_EVIDENCE, no metrics."""

from pathlib import Path

import pytest

from kedalion.gates.episode_qa import EpisodeQAConfig, evaluate_episode
from kedalion.gates.planted import CAMERA, clean_episode
from kedalion.gates.verdicts import Gate1Verdict

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "gates" / "episode_qa.yaml"


def _replace(ticks, index, **update):
    changed = list(ticks)
    changed[index] = changed[index].model_copy(update=update)
    return changed


def _bad_seq(ticks):
    cam = ticks[10].cameras[CAMERA]
    return _replace(ticks, 10, cameras={CAMERA: cam.model_copy(update={"seq": cam.seq + 1})})


def _drop_gripper(ticks):
    q = {k: v for k, v in ticks[7].q_follower_deg.items() if k != "gripper"}
    return _replace(ticks, 7, q_follower_deg=q)


MUTATIONS = {
    "sidecar.too_short": lambda ticks, meta: (ticks[:1], meta),
    "sidecar.frame_index": lambda ticks, meta: (
        _replace(ticks, 5, frame_index=6),
        meta,
    ),
    "sidecar.time_order": lambda ticks, meta: (
        _replace(ticks, 5, t_loop_start_s=ticks[4].t_loop_start_s),
        meta,
    ),
    "sidecar.episode_window": lambda ticks, meta: (
        ticks,
        meta.model_copy(update={"t_end_s": ticks[-1].t_loop_start_s - 0.001}),
    ),
    "sidecar.keys": lambda ticks, meta: (_drop_gripper(ticks), meta),
    "camera.log_mismatch": lambda ticks, meta: (_bad_seq(ticks), meta),
}


def test_clean_control_has_no_structural_finding():
    result = evaluate_episode(*clean_episode(), EpisodeQAConfig.from_yaml(CONFIG))
    assert [f.id for f in result.findings if f.severity == "CRITICAL"] == []
    assert (result.episode_index, result.session_id) == (0, "session-0001")
    assert result.qa_gate_version == "gate1-v0.1.0"


@pytest.mark.parametrize("finding_id", sorted(MUTATIONS))
def test_structural_defect_is_invalid_evidence(finding_id):
    ticks, meta = MUTATIONS[finding_id](*clean_episode())
    result = evaluate_episode(ticks, meta, EpisodeQAConfig.from_yaml(CONFIG))
    assert result.verdict == Gate1Verdict.INVALID_EVIDENCE
    assert finding_id in {f.id for f in result.findings}
    assert {f.severity for f in result.findings} == {"CRITICAL"}  # metrics never ran
```

**Step 2: Run the test to verify it fails**

Run: `uv run pytest tests/unit/test_gate1_structure.py -v`
Expected: FAIL at collection, `E   ImportError: cannot import name 'evaluate_episode' from 'kedalion.gates.episode_qa'`, summary `1 error in`.

**Step 3: Write the minimal implementation**

In `src/kedalion/gates/episode_qa.py`, replace the import block (from `from __future__ import annotations` down to, not including, `SIDECAR_META = "meta.json"`) with:

```python
from __future__ import annotations

import itertools
import statistics
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from kedalion.evidence.canonical import canonical_json_bytes
from kedalion.gates.qa_metrics import (
    joint_matches,
    pooled_p999,
    step_magnitudes,
    unwrap_deg,
)
from kedalion.gates.verdicts import Finding, Gate1Verdict
```

Then append to the end of the file (two blank lines before it). The last line, `_CHECKS`, is the registry later tasks extend; it must stay the last statement of the module until Task 4.12.

```python
@dataclass
class _Report:
    findings: list[Finding] = field(default_factory=list)
    metrics: dict[str, float] = field(default_factory=dict)
    trim_start_index: int = 0

    def add(self, finding_id: str, severity: str, message: str) -> None:
        self.findings.append(Finding(id=finding_id, severity=severity, message=message))


def evaluate_episode(
    ticks: Sequence[SidecarTick], meta: EpisodeMeta, cfg: EpisodeQAConfig
) -> Gate1Result:
    report = _Report()
    _structure(ticks, meta, report)
    if not report.findings:
        for check in _CHECKS:
            check(ticks, meta, cfg, report)
    return Gate1Result(
        verdict=verdict_from_findings(report.findings),
        findings=tuple(report.findings),
        metrics=dict(report.metrics),
        qa_gate_version=cfg.qa_gate_version,
        trim_start_index=report.trim_start_index,
        episode_index=meta.episode_index,
        session_id=meta.session_id,
    )


def _structure(ticks: Sequence[SidecarTick], meta: EpisodeMeta, report: _Report) -> None:
    """Evidence-shape checks; a failure voids every metric (INVALID_EVIDENCE)."""
    if len(ticks) < 2:
        report.add("sidecar.too_short", CRITICAL, f"{len(ticks)} tick(s); intervals need 2")
        return
    if [tick.frame_index for tick in ticks] != list(range(len(ticks))):
        report.add("sidecar.frame_index", CRITICAL, "frame_index is not 0..n-1 without gaps")
    t = [tick.t_loop_start_s for tick in ticks]
    if any(later <= earlier for earlier, later in itertools.pairwise(t)):
        report.add("sidecar.time_order", CRITICAL, "t_loop_start_s is not strictly increasing")
    if not meta.t_start_s <= t[0] < t[-1] <= meta.t_end_s:
        report.add(
            "sidecar.episode_window",
            CRITICAL,
            "ticks fall outside [t_start_s, t_end_s]",
        )
    joints, buses = set(ticks[0].q_follower_deg), set(ticks[0].buses)
    for tick in ticks:
        keys = (set(tick.q_follower_deg), set(tick.a_raw), set(tick.a_clamped))
        if (
            keys != (joints, joints, joints)
            or set(tick.buses) != buses
            or set(tick.cameras) != set(meta.cameras)
        ):
            report.add("sidecar.keys", CRITICAL, f"frame {tick.frame_index}: keys differ")
            return
    for name in sorted(meta.cameras):
        bad = _first_inconsistent_camera_tick(ticks, name)
        if bad is not None:
            report.add(
                "camera.log_mismatch",
                CRITICAL,
                f"{name} frame {bad}: seq, arrival log, frame stamp and hash disagree",
            )


def _first_inconsistent_camera_tick(ticks: Sequence[SidecarTick], name: str) -> int | None:
    previous = None
    for tick in ticks:
        cam = tick.cameras[name]
        log = cam.arrivals_s if previous is None else [previous.t_frame_s, *cam.arrivals_s]
        ordered = all(later > earlier for earlier, later in itertools.pairwise(log))
        if cam.arrivals_s:
            newest_ok = cam.t_frame_s == cam.arrivals_s[-1]
        else:
            newest_ok = previous is None or (
                cam.t_frame_s == previous.t_frame_s and cam.frame_hash == previous.frame_hash
            )
        delivered_ok = previous is None or cam.seq - previous.seq == len(cam.arrivals_s)
        if not (ordered and newest_ok and delivered_ok and cam.t_frame_s <= tick.t_loop_start_s):
            return tick.frame_index
        previous = cam
    return None


Check = Callable[[Sequence[SidecarTick], EpisodeMeta, EpisodeQAConfig, _Report], None]


_CHECKS: tuple[Check, ...] = ()
```

**Step 4: Run the test to verify it passes, then lint**

Run: `uv run pytest tests/unit/test_gate1_structure.py -v`
Expected: PASS, `7 passed`.
Run: `uv run ruff check src/kedalion/gates tests/unit`
Expected: `All checks passed!`

Run: `uv run ruff format --check src/kedalion/gates tests/unit`

Expected: `48 files already formatted`

**Step 5: Commit**

```bash
git add src/kedalion/gates/episode_qa.py tests/unit/test_gate1_structure.py
git commit -m "feat(gates): evaluate_episode with structural INVALID_EVIDENCE checks"
```

### Task 4.8: Camera, loop, bus and encoder checks

**Files:**
- Modify: `src/kedalion/gates/episode_qa.py`
- Test: `tests/unit/test_gate1_timing_checks.py`

Limits come from the config: camera age p99 <= 1.2 x T_cam and max <= 2 x T_cam, arrival gap <= 2 x T_cam, duplicates <= max(2 %, 1.5 x abs(1 - f_cam/f_loop)) with no run >= 3 (>= 2 for 60 fps cameras), loop period p99 <= 1.2 / fps, overruns <= 2 % of ticks, achieved frames >= 0.9 x fps x wall duration, read failures = 0, status bytes = 0, encoder drops = 0 (any difference between recorded and decoded frames, see the sidecar contract) [doc-stated: appendix Table 6 rows; their numbers are labeled experience or computed there]. A camera rate with no duplicate-run rule in the config is reported as `config.not_evaluated`.

**Step 1: Write the failing test**

Create `tests/unit/test_gate1_timing_checks.py`:

```python
"""Gate 1 camera, loop, bus and encoder checks against the clean control."""

from pathlib import Path

import pytest

from kedalion.gates.episode_qa import (
    EpisodeQAConfig,
    evaluate_episode,
    fill_pilot_thresholds,
)
from kedalion.gates.planted import BUS, CAMERA, clean_episode
from kedalion.gates.verdicts import Gate1Verdict

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "gates" / "episode_qa.yaml"


def _frozen() -> EpisodeQAConfig:
    return fill_pilot_thresholds(EpisodeQAConfig.from_yaml(CONFIG), [clean_episode()])


def _replace(ticks, index, **update):
    changed = list(ticks)
    changed[index] = changed[index].model_copy(update=update)
    return changed


def _with_bus(ticks, index, **update):
    bus = ticks[index].buses[BUS].model_copy(update=update)
    return _replace(ticks, index, buses={BUS: bus})


def _overruns(ticks):
    for index in (10, 20, 30):
        ticks = _replace(ticks, index, slot_overrun=True)
    return ticks


def _frozen_camera(ticks):
    held = ticks[59].cameras[CAMERA].frame_hash
    for index in (60, 61, 62):
        cam = ticks[index].cameras[CAMERA].model_copy(update={"frame_hash": held})
        ticks = _replace(ticks, index, cameras={CAMERA: cam})
    return ticks


def _ids(result):
    return {f.id for f in result.findings}


def test_clean_control_passes_and_reports_its_metrics():
    result = evaluate_episode(*clean_episode(), _frozen())
    assert result.verdict == Gate1Verdict.PASS
    assert result.metrics["camera_age_p99_s.top"] == pytest.approx(0.016)
    assert result.metrics["loop_period_p99_s"] < 0.040
    assert result.metrics["achieved_frames_ratio"] > 0.9


@pytest.mark.parametrize(
    ("finding_id", "mutate"),
    [
        ("loop.overruns", lambda t, m: (_overruns(t), m)),
        (
            "loop.period_p99",
            lambda t, m: (
                _replace(t, 50, t_loop_start_s=t[50].t_loop_start_s + 0.02),
                m,
            ),
        ),
        (
            "loop.achieved_frames",
            lambda t, m: (t, m.model_copy(update={"t_end_s": m.t_end_s + 1.0})),
        ),
        ("bus.read_failed", lambda t, m: (_with_bus(t, 12, read_failed=True), m)),
        ("bus.status", lambda t, m: (_with_bus(t, 30, status={"elbow_flex": 32}), m)),
        ("camera.duplicate_run", lambda t, m: (_frozen_camera(t), m)),
        ("camera.duplicates", lambda t, m: (_frozen_camera(t), m)),
        (
            "encoder.drops",
            lambda t, m: (
                t,
                m.model_copy(update={"encoder_dropped_frames": {CAMERA: 2}}),
            ),
        ),
    ],
)
def test_timing_or_bus_defect_holds_the_episode(finding_id, mutate):
    result = evaluate_episode(*mutate(*clean_episode()), _frozen())
    assert result.verdict == Gate1Verdict.HOLD
    assert finding_id in _ids(result)


def test_missing_status_polls_and_encoder_check_are_invalid_evidence():
    ticks, meta = clean_episode()
    for index in range(len(ticks)):
        ticks = _with_bus(ticks, index, status=None)
    result = evaluate_episode(ticks, meta, _frozen())
    assert result.verdict == Gate1Verdict.INVALID_EVIDENCE
    assert "bus.status_missing" in _ids(result)
    ticks, meta = clean_episode()
    meta = meta.model_copy(update={"encoder_dropped_frames": {}})
    assert "encoder.missing" in _ids(evaluate_episode(ticks, meta, _frozen()))


def test_camera_rate_without_a_run_rule_is_not_evaluated():
    ticks, meta = clean_episode()
    meta = meta.model_copy(update={"cameras": {CAMERA: 45}})
    result = evaluate_episode(ticks, meta, _frozen())
    assert result.verdict == Gate1Verdict.CONDITIONAL
    assert "config.not_evaluated" in _ids(result)
```

**Step 2: Run the test to verify it fails**

Run: `uv run pytest tests/unit/test_gate1_timing_checks.py -v`
Expected: FAIL, `11 failed`; the clean-control test fails with `KeyError: 'camera_age_p99_s.top'` and most defect tests with `AssertionError: assert <Gate1Verdict.PASS: 'PASS'> == <Gate1Verdict.HOLD: 'HOLD'>` (no check is registered yet).

**Step 3: Write the minimal implementation**

In `src/kedalion/gates/episode_qa.py`, replace the import block (from `from __future__ import annotations` down to, not including, `SIDECAR_META = "meta.json"`) with:

```python
from __future__ import annotations

import itertools
import statistics
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from kedalion.evidence.canonical import canonical_json_bytes
from kedalion.gates.qa_metrics import (
    camera_ages,
    duplicate_stats,
    intervals,
    joint_matches,
    nearest_rank,
    pooled_p999,
    step_magnitudes,
    unwrap_deg,
)
from kedalion.gates.verdicts import Finding, Gate1Verdict
```

Then replace the last line of the file, `_CHECKS: tuple[Check, ...] = ()`, with:

```python
def _camera_checks(
    ticks: Sequence[SidecarTick],
    meta: EpisodeMeta,
    cfg: EpisodeQAConfig,
    report: _Report,
) -> None:
    t = [tick.t_loop_start_s for tick in ticks]
    for name, cam_fps in sorted(meta.cameras.items()):
        period = 1.0 / cam_fps
        ages = camera_ages(t, [tick.cameras[name].t_frame_s for tick in ticks])
        # Table 6 camera age: p99 and max of t_loop_start - t_cam per camera.
        p99, worst = nearest_rank(ages, 0.99), max(ages)
        gaps = intervals([stamp for tick in ticks for stamp in tick.cameras[name].arrivals_s])
        worst_gap = max(gaps, default=0.0)
        duplicates, run = duplicate_stats([tick.cameras[name].frame_hash for tick in ticks])
        fraction = duplicates / (len(ticks) - 1)
        allowed = max(
            cfg.duplicate_fraction_floor,
            cfg.duplicate_beat_factor * abs(1.0 - cam_fps / meta.fps),
        )
        report.metrics |= {
            f"camera_age_p99_s.{name}": p99,
            f"camera_age_max_s.{name}": worst,
            f"camera_arrival_gap_max_s.{name}": worst_gap,
            f"camera_duplicate_fraction.{name}": fraction,
            f"camera_duplicate_run.{name}": float(run),
        }
        if p99 > cfg.camera_age_p99_factor * period:
            report.add("camera.age_p99", ERROR, f"{name}: p99 age {p99:.4f} s > limit")
        if worst > cfg.camera_age_max_factor * period:
            report.add("camera.age_max", ERROR, f"{name}: max age {worst:.4f} s > limit")
        if worst_gap > cfg.arrival_gap_max_factor * period:
            report.add("camera.arrival_gap", ERROR, f"{name}: gap {worst_gap:.4f} s > limit")
        if fraction > allowed:
            report.add("camera.duplicates", ERROR, f"{name}: {fraction:.4f} > {allowed:.4f}")
        reject_at = cfg.duplicate_run_reject_at.get(cam_fps)
        if reject_at is None:
            report.add(
                "config.not_evaluated",
                WARNING,
                f"{name}: no run rule for {cam_fps} fps",
            )
        elif run >= reject_at:
            report.add("camera.duplicate_run", ERROR, f"{name}: {run} consecutive duplicates")


def _loop_checks(
    ticks: Sequence[SidecarTick],
    meta: EpisodeMeta,
    cfg: EpisodeQAConfig,
    report: _Report,
) -> None:
    # Table 6 loop period: p99 of consecutive t_loop_start differences.
    p99 = nearest_rank(intervals([tick.t_loop_start_s for tick in ticks]), 0.99)
    overrun_rate = sum(tick.slot_overrun for tick in ticks) / len(ticks)
    achieved = len(ticks) / (meta.fps * (meta.t_end_s - meta.t_start_s))
    report.metrics |= {
        "loop_period_p99_s": p99,
        "slot_overrun_rate": overrun_rate,
        "achieved_frames_ratio": achieved,
    }
    if p99 > cfg.loop_period_p99_factor / meta.fps:
        report.add("loop.period_p99", ERROR, f"loop period p99 {p99:.4f} s > limit")
    if overrun_rate > cfg.slot_overrun_rate_max:
        report.add("loop.overruns", ERROR, f"slot overrun rate {overrun_rate:.4f} > limit")
    if achieved < cfg.achieved_frames_min_factor:
        report.add("loop.achieved_frames", ERROR, f"achieved/expected {achieved:.4f} < limit")


def _bus_checks(
    ticks: Sequence[SidecarTick],
    meta: EpisodeMeta,
    cfg: EpisodeQAConfig,
    report: _Report,
) -> None:
    reads = [(tick.frame_index, bus, read) for tick in ticks for bus, read in tick.buses.items()]
    report.metrics["bus_read_retries"] = float(sum(read.retry_count for _, _, read in reads))
    if any(read.t_read_end_s < read.t_read_start_s for _, _, read in reads):
        report.add("bus.read_window", CRITICAL, "a bus read ends before it starts")
    failed = [(index, bus) for index, bus, read in reads if read.read_failed]
    if failed:
        report.add("bus.read_failed", ERROR, f"{len(failed)} failed read(s); first {failed[0]}")
    for bus in sorted(ticks[0].buses):
        polls = [read.status for _, name, read in reads if name == bus and read.status is not None]
        nonzero = sorted({motor for status in polls for motor, value in status.items() if value})
        if not polls:
            report.add("bus.status_missing", CRITICAL, f"{bus}: Status register never polled")
        elif nonzero:
            report.add(
                "bus.status",
                ERROR,
                f"{bus}: nonzero status byte on {', '.join(nonzero)}",
            )
    for name in sorted(meta.cameras):
        dropped = meta.encoder_dropped_frames.get(name)
        if dropped is None:
            report.add("encoder.missing", CRITICAL, f"{name}: no encoder decode check")
        elif dropped > 0:
            report.add(
                "encoder.drops",
                ERROR,
                f"{name}: decoded video differs from the recording by {dropped} frame(s)",
            )


_CHECKS: tuple[Check, ...] = (
    _camera_checks,
    _loop_checks,
    _bus_checks,
)
```

**Step 4: Run the test to verify it passes, then lint**

Run: `uv run pytest tests/unit/test_gate1_timing_checks.py -v`
Expected: PASS, `11 passed`.
Run: `uv run pytest tests/unit -k gate1 -q`
Expected: `52 passed` (the G4 tests plus G3's `test_gate_verdicts.py::test_gate1_vocabulary_matches_hermes_release_gate`; other groups' tests are deselected).
Run: `uv run ruff check src/kedalion/gates tests/unit`
Expected: `All checks passed!`

Run: `uv run ruff format --check src/kedalion/gates tests/unit`

Expected: `49 files already formatted`

**Step 5: Commit**

```bash
git add src/kedalion/gates/episode_qa.py tests/unit/test_gate1_timing_checks.py
git commit -m "feat(gates): Gate 1 camera, loop, bus and encoder checks"
```

### Task 4.9: Motion and action checks

**Files:**
- Modify: `src/kedalion/gates/episode_qa.py`
- Test: `tests/unit/test_gate1_motion_checks.py`

The follower velocity limit is `velocity_spike_factor` x (`follower_commissioned_peak_deg_s` when measured, else the no-load prior) per tick of real dt; joints are matched by suffix (`wrist_roll` matches `left_wrist_roll`), and the gripper is excluded because its unit is 0-100, not degrees [doc-stated: appendix Table 1.25]. While the commissioned peak is `TBD-measure` the gate records an INFO finding `motion.velocity_prior`. Leader spikes are flagged against the pilot p99.9 (WARNING); while those limits are `TBD-measure` the check reports `config.not_evaluated`. The idle trim is reported, never rejected. Clamp rate > 1 % of ticks is a HOLD [doc-stated: appendix Table 6 slew-clamp row]. A cage or watchdog flag during recording makes the episode CONDITIONAL [experience: Table 6 lists the flags but no rule].

**Step 1: Write the failing test**

Create `tests/unit/test_gate1_motion_checks.py`:

```python
"""Gate 1 motion and action checks: spikes, idle trim, end hold, clamps, flags."""

from pathlib import Path

import pytest

from kedalion.gates.episode_qa import (
    EpisodeQAConfig,
    evaluate_episode,
    fill_pilot_thresholds,
)
from kedalion.gates.planted import FPS, clean_episode
from kedalion.gates.verdicts import Gate1Verdict

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "gates" / "episode_qa.yaml"


def _frozen(**update) -> EpisodeQAConfig:
    cfg = fill_pilot_thresholds(EpisodeQAConfig.from_yaml(CONFIG), [clean_episode()])
    return cfg.model_copy(update=update)


def _replace(ticks, index, **update):
    changed = list(ticks)
    changed[index] = changed[index].model_copy(update=update)
    return changed


def _clamp(ticks, index):
    a_raw = ticks[index].a_raw
    sent = a_raw | {"elbow_flex": a_raw["elbow_flex"] - 1.0}
    return _replace(ticks, index, a_clamped=sent, clamped=True)


def _ids(result):
    return {f.id for f in result.findings}


def test_clean_control_passes_with_the_no_load_prior():
    result = evaluate_episode(*clean_episode(), _frozen())
    assert result.verdict == Gate1Verdict.PASS
    assert "motion.velocity_prior" in _ids(result)
    assert result.metrics["velocity_limit_deg_s"] == pytest.approx(1.25 * 270.3)
    assert result.metrics["end_hold_s"] >= 1.0


def test_tbd_leader_limits_make_the_clean_control_conditional():
    result = evaluate_episode(*clean_episode(), EpisodeQAConfig.from_yaml(CONFIG))
    assert result.verdict == Gate1Verdict.CONDITIONAL
    assert any(f.id == "config.not_evaluated" and "leader" in f.message for f in result.findings)


def test_commissioned_peak_replaces_the_prior():
    result = evaluate_episode(*clean_episode(), _frozen(follower_commissioned_peak_deg_s=20.0))
    assert result.metrics["velocity_limit_deg_s"] == pytest.approx(25.0)
    assert "motion.velocity_prior" not in _ids(result)
    assert result.verdict == Gate1Verdict.HOLD


def test_leader_step_above_the_pilot_p999_is_flagged():
    ticks, meta = clean_episode()
    a_raw = ticks[40].a_raw | {"elbow_flex": ticks[40].a_raw["elbow_flex"] + 5.0}
    ticks = _replace(ticks, 40, a_raw=a_raw, a_clamped=a_raw)
    result = evaluate_episode(ticks, meta, _frozen())
    assert result.verdict == Gate1Verdict.CONDITIONAL
    assert "motion.leader_spike" in _ids(result)


def test_leading_idle_is_trimmed_not_rejected():
    ticks, meta = clean_episode()
    for index in range(1, 21):
        ticks = _replace(ticks, index, q_follower_deg=ticks[0].q_follower_deg)
    result = evaluate_episode(ticks, meta, _frozen())
    assert result.verdict == Gate1Verdict.PASS
    assert result.trim_start_index == 20
    assert "motion.idle_trim" in _ids(result)


def test_short_end_hold_needs_review():
    ticks, meta = clean_episode()
    ticks = ticks[:69]
    meta = meta.model_copy(update={"t_end_s": ticks[-1].t_loop_start_s + 1 / FPS})
    result = evaluate_episode(ticks, meta, _frozen())
    assert result.verdict == Gate1Verdict.CONDITIONAL
    assert "motion.end_hold" in _ids(result)


@pytest.mark.parametrize(
    ("finding_id", "verdict", "mutate", "cfg_update"),
    [
        (
            "action.clamp_rate",
            Gate1Verdict.HOLD,
            lambda t: _clamp(_clamp(t, 10), 20),
            {},
        ),
        (
            "action.clamp_flag",
            Gate1Verdict.INVALID_EVIDENCE,
            lambda t: _replace(t, 10, clamped=True),
            {},
        ),
        (
            "supervisor.flags",
            Gate1Verdict.CONDITIONAL,
            lambda t: _replace(t, 10, watchdog_flag=True),
            {},
        ),
        (
            "motion.no_joints",
            Gate1Verdict.INVALID_EVIDENCE,
            lambda t: t,
            {"spike_joint_suffixes": ["no_such_joint"]},
        ),
    ],
)
def test_action_and_supervisor_findings(finding_id, verdict, mutate, cfg_update):
    ticks, meta = clean_episode()
    result = evaluate_episode(mutate(ticks), meta, _frozen(**cfg_update))
    assert result.verdict == verdict
    assert finding_id in _ids(result)
```

**Step 2: Run the test to verify it fails**

Run: `uv run pytest tests/unit/test_gate1_motion_checks.py -v`
Expected: FAIL, `10 failed`; for example `AssertionError: assert 'motion.velocity_prior' in set()`, `KeyError: 'velocity_limit_deg_s'`, `AssertionError: assert 0 == 20`.

**Step 3: Write the minimal implementation**

In `src/kedalion/gates/episode_qa.py`, replace the import block (from `from __future__ import annotations` down to, not including, `SIDECAR_META = "meta.json"`) with:

```python
from __future__ import annotations

import itertools
import statistics
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from kedalion.evidence.canonical import canonical_json_bytes
from kedalion.gates.qa_metrics import (
    camera_ages,
    duplicate_stats,
    end_hold_s,
    idle_trim_start,
    intervals,
    joint_matches,
    nearest_rank,
    pooled_p999,
    step_magnitudes,
    unwrap_deg,
    velocity_spikes,
)
from kedalion.gates.verdicts import Finding, Gate1Verdict
```

Then replace the `_CHECKS` statement at the end of the file (the five lines from `_CHECKS: tuple[Check, ...] = (` to `)`) with:

```python
def _motion_checks(
    ticks: Sequence[SidecarTick],
    meta: EpisodeMeta,
    cfg: EpisodeQAConfig,
    report: _Report,
) -> None:
    t = [tick.t_loop_start_s for tick in ticks]
    follower = {
        joint: _channel([tick.q_follower_deg[joint] for tick in ticks], joint, cfg)
        for joint in sorted(ticks[0].q_follower_deg)
        if joint_matches(joint, cfg.spike_joint_suffixes)
    }
    if not follower:
        report.add("motion.no_joints", CRITICAL, "spike_joint_suffixes match no follower joint")
        return
    peak = cfg.follower_commissioned_peak_deg_s
    if peak is None:
        report.add("motion.velocity_prior", INFO, "no-load prior in use; commissioned peak TBD")
    limit = cfg.velocity_spike_factor * (cfg.follower_v_noload_deg_s if peak is None else peak)
    spikes = [(joint, i) for joint, q in follower.items() for i in velocity_spikes(q, t, limit)]
    report.metrics |= {
        "velocity_limit_deg_s": limit,
        "velocity_spikes": float(len(spikes)),
    }
    if spikes:
        report.add("motion.velocity_spike", ERROR, f"{len(spikes)} spike(s); first {spikes[0]}")
    if not cfg.leader_spike_p999_deg_per_tick:
        report.add("config.not_evaluated", WARNING, "leader spike limits are TBD-measure")
    else:
        flagged = sorted(
            joint
            for joint, limit_step in cfg.leader_spike_p999_deg_per_tick.items()
            if joint not in ticks[0].a_raw
            or any(
                step > limit_step
                for step in step_magnitudes(
                    _channel([tick.a_raw[joint] for tick in ticks], joint, cfg)
                )
            )
        )
        if flagged:
            report.add(
                "motion.leader_spike",
                WARNING,
                f"leader spike or unknown joint: {flagged}",
            )
    report.trim_start_index = idle_trim_start(
        follower, t, cfg.idle_speed_deg_per_frame, cfg.leading_idle_trim_s
    )
    if report.trim_start_index:
        report.add("motion.idle_trim", INFO, f"keep from frame {report.trim_start_index}")
    hold = end_hold_s(follower, t, cfg.idle_speed_deg_per_frame)
    report.metrics["end_hold_s"] = hold
    if hold < cfg.end_hold_min_s:
        report.add("motion.end_hold", WARNING, f"end hold {hold:.3f} s is too short")


def _action_checks(
    ticks: Sequence[SidecarTick],
    meta: EpisodeMeta,
    cfg: EpisodeQAConfig,
    report: _Report,
) -> None:
    inconsistent = [t.frame_index for t in ticks if t.clamped != (t.a_raw != t.a_clamped)]
    if inconsistent:
        report.add("action.clamp_flag", CRITICAL, f"clamp flag disagrees at {inconsistent[:5]}")
    rate = sum(tick.clamped for tick in ticks) / len(ticks)
    report.metrics["clamp_rate"] = rate
    if rate > cfg.clamp_rate_max:
        report.add("action.clamp_rate", ERROR, f"clamped tick rate {rate:.4f} > limit")
    flagged = [t.frame_index for t in ticks if t.cage_flag or t.watchdog_flag]
    if flagged:
        report.add("supervisor.flags", WARNING, f"cage/watchdog flag on {len(flagged)} tick(s)")


_CHECKS: tuple[Check, ...] = (
    _camera_checks,
    _loop_checks,
    _bus_checks,
    _motion_checks,
    _action_checks,
)
```

**Step 4: Run the test to verify it passes, then lint**

Run: `uv run pytest tests/unit/test_gate1_motion_checks.py -v`
Expected: PASS, `10 passed`.
Run: `uv run pytest tests/unit -k gate1 -q`
Expected: `62 passed` (the G4 tests plus G3's `test_gate_verdicts.py::test_gate1_vocabulary_matches_hermes_release_gate`; other groups' tests are deselected).
Run: `uv run ruff check src/kedalion/gates tests/unit`
Expected: `All checks passed!`

Run: `uv run ruff format --check src/kedalion/gates tests/unit`

Expected: `50 files already formatted`

**Step 5: Commit**

```bash
git add src/kedalion/gates/episode_qa.py tests/unit/test_gate1_motion_checks.py
git commit -m "feat(gates): Gate 1 velocity, leader, idle, hold and clamp checks"
```

### Task 4.10: Thermal, calibration-hash, photometric-lock and duration checks

**Files:**
- Modify: `src/kedalion/gates/episode_qa.py`
- Test: `tests/unit/test_gate1_meta_checks.py`

Rules: no follower motor > 60 C at episode end, all <= 55 C at start and no rise over the 60 s before start [doc-stated: appendix Table 6 thermal row; cutoff doc-stated there, margins experience]; calibration hashes equal the dataset epoch's frozen hashes, else INVALID_EVIDENCE (a recalibration opens a new dataset epoch) [doc-stated: appendix Table 6 calibration row]; a photometric lock record per camera, GET_CUR read-back equal to the written set, and an image step ratio within 10 % of the illuminance step [doc-stated: appendix Table 6 photometric row]; duration within 0.5-3 x the task median, outside means review, not auto-reject [doc-stated: appendix Table 6 duration row].

**Step 1: Write the failing test**

Create `tests/unit/test_gate1_meta_checks.py`:

```python
"""Gate 1 episode checks: thermal, calibration hash, photometric lock, duration."""

from pathlib import Path

import pytest

from kedalion.gates.episode_qa import (
    EpisodeQAConfig,
    evaluate_episode,
    fill_pilot_thresholds,
)
from kedalion.gates.planted import CAMERA, TASK, clean_episode
from kedalion.gates.verdicts import Gate1Verdict

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "gates" / "episode_qa.yaml"


def _frozen(**update) -> EpisodeQAConfig:
    cfg = fill_pilot_thresholds(EpisodeQAConfig.from_yaml(CONFIG), [clean_episode()])
    return cfg.model_copy(update=update)


def _meta(meta, field, **changes):
    return meta.model_copy(update={field: getattr(meta, field) | changes})


def _lock(meta, **update):
    lock = meta.photometric_locks[CAMERA].model_copy(update=update)
    return meta.model_copy(update={"photometric_locks": {CAMERA: lock}})


def _ids(result):
    return {f.id for f in result.findings}


def test_clean_control_passes_episode_checks():
    result = evaluate_episode(*clean_episode(), _frozen())
    assert result.verdict == Gate1Verdict.PASS
    assert result.metrics["duration_s"] == pytest.approx(3.311)
    assert result.metrics["photometric_ratio_error.top"] == pytest.approx(0.02)


@pytest.mark.parametrize(
    ("finding_id", "verdict", "mutate"),
    [
        (
            "thermal.end",
            Gate1Verdict.HOLD,
            lambda m: _meta(m, "temperature_end_c", elbow_flex=61.0),
        ),
        (
            "thermal.start",
            Gate1Verdict.HOLD,
            lambda m: _meta(m, "temperature_start_c", elbow_flex=56.0),
        ),
        (
            "thermal.rising",
            Gate1Verdict.HOLD,
            lambda m: _meta(m, "temperature_rise_60s_c", elbow_flex=0.5),
        ),
        (
            "thermal.keys",
            Gate1Verdict.INVALID_EVIDENCE,
            lambda m: m.model_copy(update={"temperature_end_c": {"gripper": 40.0}}),
        ),
        (
            "calibration.hash",
            Gate1Verdict.INVALID_EVIDENCE,
            lambda m: _meta(m, "dataset_calibration_sha256", extra_arm="f" * 64),
        ),
        (
            "photometric.missing",
            Gate1Verdict.INVALID_EVIDENCE,
            lambda m: m.model_copy(update={"photometric_locks": {}}),
        ),
        (
            "photometric.readback",
            Gate1Verdict.HOLD,
            lambda m: _lock(m, readback={"gain": 3}),
        ),
        (
            "photometric.ratio",
            Gate1Verdict.HOLD,
            lambda m: _lock(m, image_step_ratio=1.0),
        ),
    ],
)
def test_episode_level_defects(finding_id, verdict, mutate):
    ticks, meta = clean_episode()
    result = evaluate_episode(ticks, mutate(meta), _frozen())
    assert result.verdict == verdict
    assert finding_id in _ids(result)


def test_duration_outside_the_band_needs_review():
    result = evaluate_episode(*clean_episode(), _frozen(task_median_duration_s={TASK: 1.0}))
    assert result.verdict == Gate1Verdict.CONDITIONAL
    assert "episode.duration" in _ids(result)


def test_tbd_task_median_is_not_evaluated():
    result = evaluate_episode(*clean_episode(), EpisodeQAConfig.from_yaml(CONFIG))
    assert result.verdict == Gate1Verdict.CONDITIONAL
    assert any(f.id == "config.not_evaluated" and TASK in f.message for f in result.findings)
```

**Step 2: Run the test to verify it fails**

Run: `uv run pytest tests/unit/test_gate1_meta_checks.py -v`
Expected: FAIL, `11 failed`; for example `KeyError: 'duration_s'` and `AssertionError: assert <Gate1Verdict.PASS: 'PASS'> == <Gate1Verdict.HOLD: 'HOLD'>`.

**Step 3: Write the minimal implementation**

In `src/kedalion/gates/episode_qa.py` (imports unchanged), replace the `_CHECKS` statement at the end of the file (from `_CHECKS: tuple[Check, ...] = (` to its closing `)`) with:

```python
def _meta_checks(
    ticks: Sequence[SidecarTick],
    meta: EpisodeMeta,
    cfg: EpisodeQAConfig,
    report: _Report,
) -> None:
    motors = set(meta.temperature_start_c)
    if set(meta.temperature_end_c) != motors or set(meta.temperature_rise_60s_c) != motors:
        report.add("thermal.keys", CRITICAL, "temperature records cover different motors")
    else:
        report.metrics["temperature_end_max_c"] = max(meta.temperature_end_c.values())
        for finding_id, values, limit in (
            ("thermal.end", meta.temperature_end_c, cfg.temp_end_max_c),
            ("thermal.start", meta.temperature_start_c, cfg.temp_start_max_c),
            (
                "thermal.rising",
                meta.temperature_rise_60s_c,
                cfg.temp_start_rise_60s_max_c,
            ),
        ):
            hot = sorted(motor for motor, value in values.items() if value > limit)
            if hot:
                report.add(finding_id, ERROR, f"above {limit}: {', '.join(hot)}")
    current, frozen = meta.calibration_sha256, meta.dataset_calibration_sha256
    if current != frozen:
        differing = sorted(
            k for k in current.keys() | frozen.keys() if current.get(k) != frozen.get(k)
        )
        report.add("calibration.hash", CRITICAL, f"differs from the dataset epoch: {differing}")
    for name in sorted(meta.cameras):
        lock = meta.photometric_locks.get(name)
        if lock is None:
            report.add("photometric.missing", CRITICAL, f"{name}: no photometric lock record")
            continue
        if lock.readback != lock.written:
            report.add("photometric.readback", ERROR, f"{name}: GET_CUR read-back differs")
        ratio_error = abs(lock.image_step_ratio / lock.illuminance_step_ratio - 1.0)
        report.metrics[f"photometric_ratio_error.{name}"] = ratio_error
        if ratio_error > cfg.photometric_ratio_tolerance:
            report.add(
                "photometric.ratio",
                ERROR,
                f"{name}: step ratio error {ratio_error:.3f}",
            )
    duration = meta.t_end_s - meta.t_start_s
    report.metrics["duration_s"] = duration
    median = cfg.task_median_duration_s.get(meta.task)
    if median is None:
        report.add("config.not_evaluated", WARNING, f"median duration of {meta.task} is TBD")
    elif not cfg.duration_band[0] * median <= duration <= cfg.duration_band[1] * median:
        report.add("episode.duration", WARNING, f"duration {duration:.2f} s outside the band")


_CHECKS: tuple[Check, ...] = (
    _camera_checks,
    _loop_checks,
    _bus_checks,
    _motion_checks,
    _action_checks,
    _meta_checks,
)
```

**Step 4: Run the test to verify it passes, then lint**

Run: `uv run pytest tests/unit/test_gate1_meta_checks.py -v`
Expected: PASS, `11 passed`.
Run: `uv run pytest tests/unit -k gate1 -q`
Expected: `73 passed` (the G4 tests plus G3's `test_gate_verdicts.py::test_gate1_vocabulary_matches_hermes_release_gate`; other groups' tests are deselected).
Run: `uv run ruff check src/kedalion/gates tests/unit`
Expected: `All checks passed!`

Run: `uv run ruff format --check src/kedalion/gates tests/unit`

Expected: `51 files already formatted`

**Step 5: Commit**

```bash
git add src/kedalion/gates/episode_qa.py tests/unit/test_gate1_meta_checks.py
git commit -m "feat(gates): Gate 1 thermal, calibration, photometric and duration checks"
```

### Task 4.11: Planted defects that MUST fail and the clean control that MUST pass

**Files:**
- Modify: `src/kedalion/gates/planted.py`
- Test: `tests/unit/test_gate1_planted.py`

The four planted defects are the list in design 3.6. Each is written to disk and evaluated from the stored bytes. Expected results [computed: run on this code]: timestamp skew of 50 ms gives camera age p99 0.066 s > 0.040 s, HOLD; four dropped frames give a 0.167 s arrival gap > 0.067 s, HOLD; a 20 deg elbow_flex jump exceeds the 11.26 deg/tick prior, HOLD; a stale follower calibration hash is INVALID_EVIDENCE.

**Step 1: Write the failing test**

Create `tests/unit/test_gate1_planted.py`:

```python
"""Gate 1 planted defects MUST fail; the clean control MUST pass (stored bytes)."""

from pathlib import Path

import pytest

from kedalion.gates.episode_qa import (
    EpisodeQAConfig,
    evaluate_episode,
    fill_pilot_thresholds,
    load_sidecar,
)
from kedalion.gates.planted import PLANTED, clean_episode, write_fixture_set
from kedalion.gates.verdicts import Gate1Verdict

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "gates" / "episode_qa.yaml"


def _frozen() -> EpisodeQAConfig:
    return fill_pilot_thresholds(EpisodeQAConfig.from_yaml(CONFIG), [clean_episode()])


def test_the_design_list_of_planted_defects_is_covered():
    assert set(PLANTED) == {
        "timestamp_skew",
        "dropped_frames",
        "velocity_spike",
        "stale_calibration_hash",
    }


@pytest.mark.parametrize(
    ("name", "verdict", "finding_id"),
    [
        ("timestamp_skew", Gate1Verdict.HOLD, "camera.age_p99"),
        ("dropped_frames", Gate1Verdict.HOLD, "camera.arrival_gap"),
        ("velocity_spike", Gate1Verdict.HOLD, "motion.velocity_spike"),
        ("stale_calibration_hash", Gate1Verdict.INVALID_EVIDENCE, "calibration.hash"),
    ],
)
def test_planted_defect_must_fail(tmp_path, name, verdict, finding_id):
    paths = write_fixture_set(tmp_path)
    result = evaluate_episode(*load_sidecar(paths[name]), _frozen())
    assert result.verdict == verdict
    assert finding_id in {f.id for f in result.findings}
    assert not result.admitted


def test_clean_control_must_pass(tmp_path):
    paths = write_fixture_set(tmp_path)
    result = evaluate_episode(*load_sidecar(paths["clean_control"]), _frozen())
    assert result.verdict == Gate1Verdict.PASS
    assert [f.id for f in result.findings] == ["motion.velocity_prior"]
```

**Step 2: Run the test to verify it fails**

Run: `uv run pytest tests/unit/test_gate1_planted.py -v`
Expected: FAIL at collection, `E   ImportError: cannot import name 'PLANTED' from 'kedalion.gates.planted'`, summary `1 error in`.

**Step 3: Write the minimal implementation**

In `src/kedalion/gates/planted.py`, replace the import block (from `from __future__ import annotations` down to, not including, `FPS = 30`) with the following, keeping one blank line before `FPS = 30`:

```python
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

from kedalion.gates.episode_qa import (
    BusRead,
    CameraTick,
    EpisodeMeta,
    PhotometricLock,
    SidecarTick,
    write_sidecar,
)
from kedalion.gates.qa_metrics import WRAP_PERIOD_DEG
```

Then append to the end of the file (two blank lines before it):

```python
def plant_timestamp_skew(
    ticks: list[SidecarTick], meta: EpisodeMeta, skew_s: float = 0.05
) -> tuple[list[SidecarTick], EpisodeMeta]:
    """Every camera stamp lags the loop by skew_s (Table 6 camera age)."""
    skewed = []
    for tick in ticks:
        cameras = {
            name: cam.model_copy(
                update={
                    "t_frame_s": cam.t_frame_s - skew_s,
                    "arrivals_s": [stamp - skew_s for stamp in cam.arrivals_s],
                }
            )
            for name, cam in tick.cameras.items()
        }
        skewed.append(tick.model_copy(update={"cameras": cameras}))
    return skewed, meta


def plant_dropped_frames(
    ticks: list[SidecarTick], meta: EpisodeMeta, first: int = 40, count: int = 4
) -> tuple[list[SidecarTick], EpisodeMeta]:
    """No frame arrives for count ticks from tick first (Table 6 arrival gap)."""
    held = ticks[first - 1].cameras[CAMERA]
    dropped = []
    for tick in ticks:
        cam = tick.cameras[CAMERA]
        if first <= tick.frame_index < first + count:
            cam = held.model_copy(update={"arrivals_s": []})
        elif tick.frame_index >= first + count:
            cam = cam.model_copy(update={"seq": cam.seq - count})
        dropped.append(tick.model_copy(update={"cameras": {CAMERA: cam}}))
    return dropped, meta


def plant_velocity_spike(
    ticks: list[SidecarTick], meta: EpisodeMeta, index: int = 50, jump_deg: float = 20.0
) -> tuple[list[SidecarTick], EpisodeMeta]:
    """elbow_flex jumps by jump_deg for one tick (Table 6 velocity spike)."""
    spiked = list(ticks)
    q = spiked[index].q_follower_deg
    spiked[index] = spiked[index].model_copy(
        update={"q_follower_deg": q | {"elbow_flex": q["elbow_flex"] + jump_deg}}
    )
    return spiked, meta


def plant_stale_calibration_hash(
    ticks: list[SidecarTick], meta: EpisodeMeta
) -> tuple[list[SidecarTick], EpisodeMeta]:
    """The follower calibration in use differs from the dataset epoch's frozen hash."""
    stale = meta.calibration_sha256 | {BUS: _digest("recalibrated")}
    return list(ticks), meta.model_copy(update={"calibration_sha256": stale})


PLANTED = {
    "timestamp_skew": plant_timestamp_skew,
    "dropped_frames": plant_dropped_frames,
    "velocity_spike": plant_velocity_spike,
    "stale_calibration_hash": plant_stale_calibration_hash,
}


def write_fixture_set(root: Path) -> dict[str, Path]:
    """Write the clean control and every planted defect as sidecar dirs under root."""
    episodes = {"clean_control": clean_episode()}
    episodes |= {name: plant(*clean_episode()) for name, plant in PLANTED.items()}
    for name, (ticks, meta) in episodes.items():
        write_sidecar(root / name, ticks, meta)
    return {name: root / name for name in episodes}


if __name__ == "__main__":
    for path in write_fixture_set(Path(sys.argv[1])).values():
        print(path)
```

**Step 4: Run the test to verify it passes, then lint**

Run: `uv run pytest tests/unit/test_gate1_planted.py -v`
Expected: PASS, `6 passed`.
Run: `uv run ruff check src/kedalion/gates tests/unit`
Expected: `All checks passed!`

Run: `uv run ruff format --check src/kedalion/gates tests/unit`

Expected: `52 files already formatted`

**Step 5: Commit**

```bash
git add src/kedalion/gates/planted.py tests/unit/test_gate1_planted.py
git commit -m "test(gates): planted Gate 1 defects fail and the clean control passes"
```

### Task 4.12: Gate records, evaluate_episode_dir and `kedalion qa`

**Files:**
- Modify: `src/kedalion/gates/episode_qa.py`
- Create: `src/kedalion/gates/qa_cli.py`
- Modify: `src/kedalion/cli.py` (G1's; one `REGISTRARS` entry, contract A1)
- Test: `tests/unit/test_gate1_cli.py`

Each gate record carries `qa_gate_version`, the SHA-256 of the config bytes, the verdict, `admitted`, the trim index, every finding (reason codes) and every metric, as canonical JSON plus LF (Table 6 governance) [doc-stated: appendix Table 6 governance row]. `kedalion qa` prints one line per episode and `recorded=<n> admitted=<k> quarantined=<n-k>`; it never moves or deletes an episode.

**Step 1: Write the failing test**

Create `tests/unit/test_gate1_cli.py`:

```python
"""`kedalion qa`: verdict lines, recorded/admitted counts, canonical gate records."""

import json
from pathlib import Path

from kedalion.cli import main
from kedalion.evidence.canonical import canonical_json_bytes, sha256_hex
from kedalion.gates.episode_qa import EpisodeQAConfig, evaluate_episode_dir, gate_record
from kedalion.gates.planted import write_fixture_set

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "gates" / "episode_qa.yaml"


def test_qa_admits_the_clean_control_and_quarantines_a_planted_defect(tmp_path, capsys):
    paths = write_fixture_set(tmp_path / "episodes")
    out = tmp_path / "records"
    argv = ["qa", str(paths["clean_control"]), str(paths["stale_calibration_hash"])]
    assert main([*argv, "--config", str(CONFIG), "--out", str(out)]) == 1
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].startswith("clean_control CONDITIONAL config.not_evaluated")
    assert lines[1].startswith("stale_calibration_hash INVALID_EVIDENCE calibration.hash")
    assert lines[2] == "recorded=2 admitted=1 quarantined=1"
    stored = (out / "clean_control.gate1.json").read_bytes()
    record = json.loads(stored)
    assert stored == canonical_json_bytes(record) + b"\n"
    assert (record["verdict"], record["admitted"]) == ("CONDITIONAL", True)
    assert record["config_sha256"] == sha256_hex(CONFIG.read_bytes())
    assert record["qa_gate_version"] == "gate1-v0.1.0"


def test_qa_exits_zero_when_every_episode_is_admitted(tmp_path, capsys):
    paths = write_fixture_set(tmp_path)
    assert main(["qa", str(paths["clean_control"]), "--config", str(CONFIG)]) == 0
    assert capsys.readouterr().out.splitlines()[-1] == "recorded=1 admitted=1 quarantined=0"


def test_unreadable_sidecar_is_invalid_evidence(tmp_path, capsys):
    (tmp_path / "empty").mkdir()
    assert main(["qa", str(tmp_path / "empty"), "--config", str(CONFIG)]) == 1
    assert capsys.readouterr().out.splitlines()[0] == "empty INVALID_EVIDENCE sidecar.unreadable"


def test_gate_record_is_a_pure_function_of_stored_bytes(tmp_path):
    paths = write_fixture_set(tmp_path)
    cfg = EpisodeQAConfig.from_yaml(CONFIG)
    records = [
        canonical_json_bytes(
            gate_record(evaluate_episode_dir(paths["dropped_frames"], cfg), "0" * 64)
        )
        for _ in range(2)
    ]
    assert records[0] == records[1]
    assert json.loads(records[0])["verdict"] == "HOLD"
```

**Step 2: Run the test to verify it fails**

Run: `uv run pytest tests/unit/test_gate1_cli.py -v`
Expected: FAIL at collection, `E   ImportError: cannot import name 'evaluate_episode_dir' from 'kedalion.gates.episode_qa'`, summary `1 error in`.

**Step 3: Add stored-bytes evaluation and the record**

Append to the end of `src/kedalion/gates/episode_qa.py` (after the `_CHECKS` statement, two blank lines before it):

```python
def evaluate_episode_dir(episode_dir: Path, cfg: EpisodeQAConfig) -> Gate1Result:
    """Gate 1 over stored bytes; an unreadable sidecar is INVALID_EVIDENCE."""
    try:
        ticks, meta = load_sidecar(episode_dir)
    except SidecarError as error:
        return Gate1Result(
            verdict=Gate1Verdict.INVALID_EVIDENCE,
            findings=(Finding(id="sidecar.unreadable", severity=CRITICAL, message=str(error)),),
            qa_gate_version=cfg.qa_gate_version,
        )
    return evaluate_episode(ticks, meta, cfg)


def gate_record(result: Gate1Result, config_sha256: str) -> dict[str, object]:
    """JSON-ready Gate 1 record of one episode (Table 6 governance fields)."""
    return {
        "schema_version": 1,
        "gate": "gate1.episode_qa",
        "qa_gate_version": result.qa_gate_version,
        "config_sha256": config_sha256,
        "episode_index": result.episode_index,
        "session_id": result.session_id,
        "verdict": str(result.verdict),
        "admitted": result.admitted,
        "trim_start_index": result.trim_start_index,
        "findings": [
            {
                "id": finding.id,
                "severity": str(finding.severity),
                "message": finding.message,
            }
            for finding in result.findings
        ],
        "metrics": dict(sorted(result.metrics.items())),
    }
```

**Step 4: Write the CLI module**

Create `src/kedalion/gates/qa_cli.py`:

```python
"""`kedalion qa`: Gate 1 over recorded episode sidecars, one gate record per episode."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from kedalion.evidence.canonical import canonical_json_bytes, sha256_hex
from kedalion.gates.episode_qa import EpisodeQAConfig, evaluate_episode_dir, gate_record

DEFAULT_CONFIG = Path("configs/gates/episode_qa.yaml")


def register(subparsers: Any) -> None:
    """Add the qa subcommand to the kedalion argparse subparsers."""
    parser = subparsers.add_parser("qa", help="Gate 1: admit or quarantine recorded episodes")
    parser.add_argument("episodes", nargs="+", type=Path, help="sidecar directories")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--out", type=Path, default=None, help="directory for gate records")
    parser.set_defaults(func=run)


def run(args: argparse.Namespace) -> int:
    """Exit 0 when every episode is admitted (PASS or CONDITIONAL), else 1."""
    config_sha256 = sha256_hex(args.config.read_bytes())
    cfg = EpisodeQAConfig.from_yaml(args.config)
    admitted = 0
    for episode_dir in args.episodes:
        result = evaluate_episode_dir(episode_dir, cfg)
        admitted += result.admitted
        reasons = ",".join(sorted({finding.id for finding in result.findings})) or "-"
        print(f"{episode_dir.name} {result.verdict} {reasons}")
        if args.out is not None:
            args.out.mkdir(parents=True, exist_ok=True)
            record = canonical_json_bytes(gate_record(result, config_sha256)) + b"\n"
            (args.out / f"{episode_dir.name}.gate1.json").write_bytes(record)
    total = len(args.episodes)
    print(f"recorded={total} admitted={admitted} quarantined={total - admitted}")
    return 0 if admitted == total else 1
```

**Step 5: Register the subcommand**

In `src/kedalion/cli.py`, replace:

```python
    "kedalion.gates.gate2_cli:register",
)
```

with:

```python
    "kedalion.gates.gate2_cli:register",
    "kedalion.gates.qa_cli:register",
)
```

Run: `uv run kedalion qa --help`
Expected (first line): `usage: kedalion qa [-h] [--config CONFIG] [--out OUT] episodes [episodes ...]`

**Step 6: Run the test to verify it passes, then lint**

Run: `uv run pytest tests/unit/test_gate1_cli.py -v`
Expected: PASS, `4 passed`.
Run: `uv run pytest tests/unit -k gate1 -q`
Expected: `83 passed` (the G4 tests plus G3's `test_gate_verdicts.py::test_gate1_vocabulary_matches_hermes_release_gate`; other groups' tests are deselected).
Run: `uv run ruff check src/kedalion/gates src/kedalion/cli.py tests/unit`
Expected: `All checks passed!`

Run: `uv run ruff format --check src/kedalion/gates src/kedalion/cli.py tests/unit`

Expected: `55 files already formatted`

**Step 7: End-to-end check on the fixture set (hardware-free)**

Run:
```bash
uv run python -m kedalion.gates.planted artifacts/gate1-demo/episodes
uv run kedalion qa artifacts/gate1-demo/episodes/* --out artifacts/gate1-demo/records; echo "exit=$?"
```
Expected (`artifacts/` is gitignored per design 4.6; nothing here is committed):
```
artifacts/gate1-demo/episodes/clean_control
artifacts/gate1-demo/episodes/timestamp_skew
artifacts/gate1-demo/episodes/dropped_frames
artifacts/gate1-demo/episodes/velocity_spike
artifacts/gate1-demo/episodes/stale_calibration_hash
clean_control CONDITIONAL config.not_evaluated,motion.velocity_prior
dropped_frames HOLD camera.age_max,camera.age_p99,camera.arrival_gap,camera.duplicate_run,camera.duplicates,config.not_evaluated,motion.velocity_prior
stale_calibration_hash INVALID_EVIDENCE calibration.hash,config.not_evaluated,motion.velocity_prior
timestamp_skew HOLD camera.age_p99,config.not_evaluated,motion.velocity_prior
velocity_spike HOLD config.not_evaluated,motion.velocity_prior,motion.velocity_spike
recorded=5 admitted=1 quarantined=4
exit=1
```
The clean control is CONDITIONAL under the shipped config only because the two pilot-derived limits are still `TBD-measure`; under pilot-filled limits it is PASS (Task 4.11).

**Step 8: Commit**

```bash
git add src/kedalion/gates/episode_qa.py src/kedalion/gates/qa_cli.py src/kedalion/cli.py tests/unit/test_gate1_cli.py
git commit -m "feat(cli): kedalion qa writes canonical Gate 1 records per episode"
```

### G4 facts not confirmed and assumptions (each with the check that settles it)

1. A1, G1's CLI registration convention (`REGISTRARS` entries whose function sets `func`) [doc-stated: G1 Task 1.2; Step 5 adds one entry].
2. G3's `Finding` accepts keyword construction and a plain-string severity, and `Gate1Verdict` has exactly PASS, CONDITIONAL, HOLD, INVALID_EVIDENCE [unverified until Task 4.5; `tests/unit/test_gate1_verdict.py::test_shared_vocabulary_matches_the_brief` settles it].
3. The clean-control digests in Task 4.6 were computed on macOS arm64 only [unverified on Ubuntu: the CI run of `tests/unit/test_gate1_builder.py::test_clean_control_bytes_are_pinned` settles it].
4. "read-retry failures = 0" (Table 6) is read as "no read failed after its retries"; retries themselves are only counted in the metric `bus_read_retries` [experience; check with the owner, or tighten after the pilot shows the healthy retry rate].
5. "no run >= 3" (Table 6) is read as "no three consecutive ticks whose frame hash equals the previous tick's" [experience; check against the pilot false-reject rate].
6. The severity mapping table above (which Table 6 rows hold, which only flag) [experience; owner review before thresholds freeze, as Table 6 governance requires].
7. Status-byte cadence: Table 6 asks for status 0 "on every tick" while Table 2 plans 1 Hz polling of the Status register; the gate checks every poll present and requires at least one per bus per episode [unverified: the Week-0 per-bus timing benchmark decides whether a per-tick Status read fits the 33.3 ms budget].
8. A complete camera arrival log needs a hook in the reader thread: LeRobot's `_read_loop` keeps only the newest frame and stamp [doc-stated: lerobot@7e241bd src/lerobot/cameras/opencv/camera_opencv.py:470-479], so polling at tick time misses frames that arrive between ticks [unverified: G7's recorder must show seq deltas equal to the logged arrivals on a 10-minute capture; the gate's `camera.log_mismatch` check fails any sidecar where they differ].
9. Thermal dT/dt is operationalized as T(start) minus T(start - 60 s) from the 1 Hz telemetry [experience].
10. The photometric step test compares an image mean-intensity ratio with an illuminance ratio [experience; the grey-card procedure and instrument are G7's calibration SOP].
11. The Table 6 `tolerance_s` row is not checked here, because it is a dataset-loader setting [unverified: G7's training wrapper must record `tolerance_s` and any change with its reason].
