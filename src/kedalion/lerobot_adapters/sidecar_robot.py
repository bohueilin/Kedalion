"""Delegating robot wrapper that writes one sidecar tick per send_action (appendix Table 6).

It wraps any object with the lerobot Robot surface (get_observation, send_action, connect,
disconnect, features, name, cameras). lerobot's record_loop accepts such a wrapper because it
only calls robot.name, get_observation and send_action (lerobot v0.6.1
scripts/lerobot_record.py:227-358); lerobot's own ThreadSafeRobot (rollout/robot_wrapper.py:25-79)
is the same pattern. This module imports nothing from lerobot.

Times are integer nanoseconds of time.perf_counter_ns(); OpenCVCamera.latest_timestamp is
time.perf_counter() seconds taken after decode (cameras/opencv/camera_opencv.py:113-118,
454-489), i.e. the same clock. After each observation read the wrapper takes the newest frame
and its stamp under the camera's frame_lock, hashes the frame (subsampled every
frame_hash_stride pixels, the Table 6 duplicate rule) and stamps the snapshot
(t_cam_snapshot); it also logs the follower positions (q_follower) and keeps every telemetry
reading in telemetry_log, so kedalion.bringup.gate1_sidecar can build G4's Gate 1 sidecar.
Read retries (Table 6 read_retry_count): FeetechMotorsBus.sync_read retries inside _sync_read
and logs each failed attempt only as a DEBUG record "Failed to sync read ..." on the
lerobot.motors.motors_bus logger (motors/motors_bus.py:55, 1182-1191). retry_counter() attaches
one counting handler to that logger, and the wrapper wraps each follower bus's sync_read so the
records of one tick are counted per arm (the observation read, the Status poll, telemetry).
The per-packet error byte is captured by temporarily wrapping packet_handler.readRx during
sync_read. feetech-servo-sdk 1.0.0 GroupSyncRead.rxPacket discards that third return value;
LeRobot only checks the communication result. No additional request is sent. A tick retains
the OR of successful reply error bytes per motor, including replies before a retried partial
read; the original readRx is restored even when sync_read raises.
Each camera's identical_hash_run counts consecutive sidecar snapshots with the same sampled
hash within the current file. An absent frame resets the count to zero. Static scenes and
unsampled pixel changes can repeat a hash. This diagnostic does not drive a guard reaction.
Not observable at v0.6.1 and therefore absent: the camera reader thread's full arrival log
(only the latest frame is kept).
"""

from __future__ import annotations

import functools
import hashlib
import logging
import os
import time
from collections.abc import Callable, Iterable
from contextlib import contextmanager
from pathlib import Path
from typing import IO, Any

from kedalion.bringup.rt_clock import NS_PER_S
from kedalion.evidence.canonical import canonical_json_bytes

_BUS_ERRORS = (ConnectionError, RuntimeError, TimeoutError, OSError)
BUS_LOGGER = "lerobot.motors.motors_bus"  # lerobot motors/motors_bus.py:55 (module logger)
FAILED_READ = "Failed to sync read"  # one DEBUG record per failed attempt, motors_bus.py:1188


class RetryCounter(logging.Handler):
    """Counts lerobot's DEBUG records of failed sync_read attempts."""

    def __init__(self) -> None:
        super().__init__(logging.DEBUG)
        self.failed = 0

    def emit(self, record: logging.LogRecord) -> None:
        if record.getMessage().startswith(FAILED_READ):
            self.failed += 1


@functools.cache
def retry_counter() -> RetryCounter:
    """The process-wide counter on lerobot's motors-bus logger, attached once with DEBUG on."""
    counter = RetryCounter()
    logger = logging.getLogger(BUS_LOGGER)
    logger.addHandler(counter)
    logger.setLevel(logging.DEBUG)
    return counter


def frame_hash(frame: Any, stride: int) -> str:
    """SHA-256 of a frame subsampled every `stride` pixels per axis (Table 6 duplicate rule)."""
    return hashlib.sha256(frame[::stride, ::stride].tobytes()).hexdigest()


def arm_buses(robot: Any) -> dict[str, Any]:
    """Feetech buses of a BiSOFollower (left_arm/right_arm) or SOFollower (bus)."""
    if hasattr(robot, "left_arm") and hasattr(robot, "right_arm"):
        return {"left": robot.left_arm.bus, "right": robot.right_arm.bus}
    return {"arm": robot.bus} if hasattr(robot, "bus") else {}


class SidecarRobot:
    def __init__(
        self,
        inner: Any,
        status_every_ticks: int,
        telemetry_every_ticks: int,
        telemetry_registers: Iterable[str],
        clock: Callable[[], int] = time.perf_counter_ns,
        frame_hash_stride: int = 1,
    ) -> None:
        self.inner = inner
        self._status_every = (
            status_every_ticks  # D-I: configured 30 ticks (1 Hz), independently honoured
        )
        self._telemetry_every = telemetry_every_ticks
        self._telemetry_registers = tuple(telemetry_registers)
        self._clock = clock
        self._stride = frame_hash_stride
        self._file: IO[bytes] | None = None
        self._closed_sidecars: dict[Path, os.stat_result] = {}
        self._phase = "idle"
        self._episode: int | None = None
        self._tick = 0
        self._prev_start: int | None = None
        self._pending: dict[str, Any] = {}
        self._note_raw: dict[str, float] | None = None
        self._note_flags: list[str] = []
        self._failed_read_marks: dict[str, Any] | None = None
        self._cam_last: dict[str, int | None] = {}
        self._cam_seq: dict[str, int] = {}
        self._hash_runs: dict[str, tuple[str | None, int]] = {}
        self._camera_freezes: dict[str, tuple] = {}
        self.terminal_writer_failed = False
        self.last_tick: dict[str, Any] | None = None
        self.telemetry_log: list[tuple[int, dict[str, Any]]] = []
        self._poll_attempted = False
        self._retries = retry_counter()
        self._tick_retries: dict[str, int] = {}
        self._tick_packet_errors: dict[str, int] = {}
        self._capture_fps: int | None = None
        self._capture_fixed_grid = False
        self._capture_origin: int | None = None
        self._next_slot = 0
        self._capture_slot: dict[str, int] | None = None
        self._capture_writes: list[dict[str, int | bool]] = []
        self._capture_observation = False
        self._capture_bus_end: int | None = None
        for arm, bus in arm_buses(inner).items():
            bus.sync_read = self._counted(arm, bus, bus.sync_read)

    def _counted(self, arm: str, bus: Any, read: Callable) -> Callable:
        """bus.sync_read that adds lerobot's failed attempts during the call to this tick."""

        def counted(*args: Any, **kwargs: Any) -> Any:
            before = self._retries.failed
            try:
                with self._reply_errors(arm, bus):
                    return read(*args, **kwargs)
            finally:
                failed = self._retries.failed - before
                self._tick_retries[arm] = self._tick_retries.get(arm, 0) + failed
                if self._capture_observation:
                    self._capture_bus_end = self._clock()

        return counted

    @contextmanager
    def _reply_errors(self, arm: str, bus: Any):
        """Observe existing SDK replies, retaining errors across retries without extra I/O."""
        handler = getattr(bus, "packet_handler", None)
        if handler is None:  # non-SDK software stand-ins have no packet surface
            yield
            return
        original = handler.readRx
        names = {motor.id: name for name, motor in bus.motors.items()}

        def receive(port, motor_id, length):
            data, result, error = original(port, motor_id, length)
            if result == 0:  # SDK COMM_SUCCESS (scservo_def.py); no error byte on failed receive
                key = f"{arm}/{names[motor_id]}"
                self._tick_packet_errors[key] = self._tick_packet_errors.get(key, 0) | int(error)
            return data, result, error

        handler.readRx = receive
        try:
            yield
        finally:
            handler.readRx = original

    # -- forwarded surface ---------------------------------------------------
    name = property(lambda self: self.inner.name)
    robot_type = property(lambda self: getattr(self.inner, "robot_type", self.inner.name))
    observation_features = property(lambda self: self.inner.observation_features)
    action_features = property(lambda self: self.inner.action_features)
    cameras = property(lambda self: getattr(self.inner, "cameras", {}))
    is_connected = property(lambda self: self.inner.is_connected)
    is_calibrated = property(lambda self: self.inner.is_calibrated)

    def connect(self, calibrate: bool = False) -> None:
        self.inner.connect(calibrate=calibrate)

    def disconnect(self) -> None:
        self.close_sidecar()
        self.inner.disconnect()

    # -- sidecar files ---------------------------------------------------------
    def open_sidecar(self, path: Path, phase: str, episode_index: int | None) -> None:
        self.close_sidecar()
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._file = Path(path).open("xb")  # noqa: SIM115 (open across ticks; see close_sidecar)
        self._phase, self._episode, self._tick, self._prev_start = phase, episode_index, 0, None
        self._hash_runs.clear()

    def close_sidecar(self) -> None:
        self._failed_read_marks = None
        if self._file is not None:
            file = self._file
            self._file = None
            # Keep the same inode pinned through close(), including its final buffered retry.
            # A terminal write error can leave a valid prefix; the chunk verifier checks it.
            try:
                pinned = os.dup(file.fileno()) if self._phase in ("rollout", "shutdown") else None
            except (OSError, ValueError):
                pinned = None
            if pinned is None:
                file.close()
                return
            try:
                try:
                    file.close()
                except OSError:
                    if self._phase == "rollout" and self.terminal_writer_failed and file.closed:
                        self._remember_sidecar(file.name, os.fstat(pinned))
                    raise
                self._remember_sidecar(file.name, os.fstat(pinned))
            finally:
                os.close(pinned)

    def _remember_sidecar(self, name: str, snapshot: os.stat_result) -> None:
        path = Path(name)
        # Resolve only the session root; retain lexical role paths for the member fence.
        try:
            key = path.parent.parent.resolve() / path.parent.name / path.name
        except (OSError, RuntimeError):
            return
        self._closed_sidecars[key] = snapshot

    def closed_sidecar_matches(self, path: Path, actual: os.stat_result) -> bool:
        """Match the closed stream identity and final size before post-shutdown archival."""
        saved = self._closed_sidecars.get(path.absolute())
        if saved is None:
            return False
        return (
            os.path.samestat(actual, saved)
            and actual.st_size == saved.st_size
            and actual.st_mtime_ns == saved.st_mtime_ns
        )

    def note(self, raw: dict[str, float] | None = None, flags: Iterable[str] = ()) -> None:
        """Called by an outer wrapper before send_action: the pre-guard action and flags."""
        self._note_raw = raw
        self._note_flags = list(flags)

    def capture_time_ns(self) -> int:
        """Sample the same clock as the sidecar's observation and write timestamps."""
        return self._clock()

    def start_capture(self, fps: int, *, fixed_grid: bool) -> None:
        if self._file is None or self._phase != "record" or self._capture_fps is not None:
            raise RuntimeError("capture timing requires an open record sidecar")
        self._capture_fps = fps
        self._capture_fixed_grid = fixed_grid
        self._capture_origin = None
        self._next_slot = 0
        self._capture_slot = None
        self._capture_writes = []

    def finish_capture(self) -> list[dict[str, int | bool]]:
        self._capture_fps = None
        self._capture_slot = None
        writes, self._capture_writes = self._capture_writes, []
        return writes

    def _take_slot(self, slot_index: int, scheduled_ns: int) -> dict[str, int]:
        if self._capture_fps is None or self._file is None or slot_index != self._next_slot:
            raise RuntimeError("capture slot must be the next scheduled slot on an open sidecar")
        self._next_slot += 1
        return {"slot_index": slot_index, "scheduled_ns": scheduled_ns}

    def set_capture_slot(self, slot_index: int, scheduled_ns: int, tick_start_ns: int) -> None:
        if self._capture_slot is not None:
            raise RuntimeError("capture slot already awaits its observation")
        self._capture_slot = self._take_slot(slot_index, scheduled_ns) | {
            "tick_start_ns": tick_start_ns
        }

    def record_capture_skip(self, slot_index: int, scheduled_ns: int) -> None:
        """Record a missing observation without consuming a dataset frame ordinal."""
        self._write_row(
            {
                "kind": "capture_skip",
                "phase": self._phase,
                "episode_index": self._episode,
                **self._take_slot(slot_index, scheduled_ns),
            }
        )

    def _capture_fields(self, start: int) -> dict[str, int]:
        fps = self._capture_fps
        if fps is None:
            return {}
        if not self._capture_fixed_grid:
            if self._capture_origin is None:
                self._capture_origin = start
            origin = self._capture_origin
            slot = max(self._next_slot, ((start - origin + 1) * fps - 1) // NS_PER_S)
            for missed in range(self._next_slot, slot):
                self.record_capture_skip(missed, origin + missed * NS_PER_S // fps)
            self.set_capture_slot(slot, origin + slot * NS_PER_S // fps, start)
        fields, self._capture_slot = self._capture_slot, None
        if fields is None:
            raise RuntimeError("fixed-grid observation is missing its scheduled slot")
        return fields

    def mark(self, **fields: Any) -> None:
        """Add fields to the current tick before it is written (F-05: refill_requested)."""
        if self._pending:
            self._pending.update(fields)
        elif self._failed_read_marks is not None:
            self._failed_read_marks.update(fields)

    @property
    def pending_tick(self) -> dict[str, Any] | None:
        """The current observation, available to the guard before any goal is written."""
        return self._pending or None

    def finish_without_action(self, flags: Iterable[str]) -> None:
        """Keep a suppressed tick's evidence without calling the robot's send_action."""
        flags = list(flags)
        marks = self._failed_read_marks
        if not self._pending and marks is not None and "release_confirmed" in marks:
            # The observation line was already flushed. Record the callback outcome in order,
            # using its own timestamp and the writer identity of the failed observation.
            self._failed_read_marks = None
            read_retries = self.last_tick["read_retry_count"]
            self._pending = {
                "release_retry_count": {
                    arm: count - read_retries[arm] for arm, count in self._tick_retries.items()
                },
                "kind": "terminal_after_read",
                "t_terminal_ns": self._clock(),
                "release_error": marks.pop("release_error", None),
                "release_confirmed": marks.pop("release_confirmed"),
                "selected_proposal": marks.pop("selected_proposal"),
                "rollout_read": marks,
            }
            self._flush({}, {}, flags, read_retries=read_retries)
        elif self._pending:
            self._flush({}, {}, flags)

    # -- control surface -------------------------------------------------------
    @contextmanager
    def freeze_camera(self, name: str):
        """Row 5: freeze the delivered frame and its timestamp, without changing the camera."""
        if name not in self.cameras or name in self._camera_freezes:
            raise ValueError(f"camera unavailable for freeze: {name}")
        cam = self.cameras[name]
        with cam.frame_lock:
            stamp, frame = cam.latest_timestamp, cam.latest_frame
            if stamp is None or frame is None:
                raise ValueError(f"camera needs a fresh frame before freeze: {name}")
            self._camera_freezes[name] = (stamp, frame.copy())
        try:
            yield
        finally:
            self._camera_freezes.pop(name)

    def _camera_fields(self, observation: dict[str, Any] | None) -> dict[str, Any]:
        fields: dict[str, Any] = {}
        matches: dict[str, bool | None] = {}
        for name, cam in self.cameras.items():
            with cam.frame_lock:
                stamp, frame = cam.latest_timestamp, getattr(cam, "latest_frame", None)
            if name in self._camera_freezes:
                stamp, frame = self._camera_freezes[name]
            stamp_ns = None if stamp is None else int(stamp * 1e9)
            if stamp_ns is not None and stamp_ns != self._cam_last.get(name):
                self._cam_seq[name] = self._cam_seq.get(name, 0) + 1
            self._cam_last[name] = stamp_ns
            # LeRobot 0.6.1 read_latest returns this array by reference, and the
            # bimanual follower forwards it unchanged. A newer publication may have
            # replaced the array before this existing snapshot was taken.
            returned = observation.get(name) if observation is not None else None
            matches[name] = (
                returned is frame
                if returned is not None and frame is not None and stamp_ns is not None
                else None
            )
            fields[f"t_cam_{name}"] = stamp_ns
            fields[f"cam_{name}_seq"] = self._cam_seq.get(name, 0)
            digest = None if frame is None else frame_hash(frame, self._stride)
            previous, count = self._hash_runs.get(name, (None, 0))
            count = count + 1 if digest == previous else 1
            if digest is None:
                count = 0
            self._hash_runs[name] = digest, count
            fields[f"cam_{name}_hash"] = digest
            fields[f"cam_{name}_identical_hash_run"] = count
        fields["t_cam_snapshot"] = self._clock()
        fields["returned_frame_matches_snapshot"] = matches
        return fields

    def _registers(self, register: str) -> dict[str, int] | str:
        values: dict[str, int] = {}
        for arm, bus in arm_buses(self.inner).items():
            try:
                self._poll_attempted = True
                read = bus.sync_read(register, normalize=False, num_retry=1)  # D-K, design 3.5
            except _BUS_ERRORS as error:
                return f"{type(error).__name__}: {error}"
            values.update({f"{arm}/{motor}": int(v) for motor, v in read.items()})
        return values

    def _telemetry(self, failed: bool = False) -> dict[str, Any]:
        """One exhausted poll ends this batch; remaining registers are explicitly failed."""
        reading = {}
        for register in self._telemetry_registers:
            value = "Skipped: earlier bus read failed" if failed else self._registers(register)
            reading[register] = value
            failed = failed or isinstance(value, str)
        return reading

    def read_telemetry(self) -> dict[str, Any]:
        """One telemetry reading outside the control loop (the Table 6 thermal baseline before an
        episode), kept in telemetry_log with its clock stamp like the in-loop readings."""
        stamp = self._clock()
        reading = self._telemetry()
        self.telemetry_log.append((stamp, reading))
        return reading

    def get_observation(self) -> dict[str, Any]:
        self.terminal_writer_failed = False
        self._failed_read_marks = None
        self._tick_retries = dict.fromkeys(arm_buses(self.inner), 0)
        self._tick_packet_errors = {}
        start = self._clock()
        capture = self._capture_fields(start)
        self._capture_observation = bool(capture)
        self._capture_bus_end = None
        try:
            obs = self.inner.get_observation()
            for name, (_, frame) in self._camera_freezes.items():
                obs[name] = frame.copy()
            error = None
        except _BUS_ERRORS as exc:
            obs, error = None, f"{type(exc).__name__}: {exc}"
        finally:
            self._capture_observation = False
        end = self._clock()
        tick = {
            "episode_index": self._episode,
            "phase": self._phase,
            "tick": self._tick,
            "t_loop_start": start,
            "t_bus_read_start": start,
            "t_bus_read_end": end,
            "loop_period": None if self._prev_start is None else start - self._prev_start,
            # Independent periods distinguish a missing register from an unscheduled poll.
            "poll_cadence_ticks": {
                "status": self._status_every,
                "telemetry": self._telemetry_every,
            },
            "read_error": error,
            "q_follower": None
            if obs is None
            else {k: float(v) for k, v in obs.items() if k.endswith(".pos")},
            **self._camera_fields(obs),
        }
        if capture:
            tick.update(capture, capture_bus_read_end_ns=self._capture_bus_end)
        self._poll_attempted = False
        failed = error is not None
        tick["status_byte"] = (
            ("Skipped: observation read failed" if failed else self._registers("Status"))
            if self._tick % self._status_every == 0
            else None
        )
        failed = failed or isinstance(tick["status_byte"], str)
        tick["telemetry"] = (
            self._telemetry(failed) if self._tick % self._telemetry_every == 0 else None
        )
        tick["poll_attempted"] = self._poll_attempted
        tick["packet_error"] = dict(self._tick_packet_errors)
        if tick["telemetry"] is not None:
            self.telemetry_log.append((start, tick["telemetry"]))
        self._prev_start = start
        self._pending = tick
        if obs is None:
            self._flush({}, {}, ["READ_FAIL"])
            if self._phase == "rollout":
                # The read is already durable. A subsequent timeout resend or terminal
                # release outcome identifies it without rewriting the original line.
                self._failed_read_marks = {
                    "phase": self._phase,
                    "episode_index": self._episode,
                    "tick": tick["tick"],
                }
            raise (
                TimeoutError(error) if error.startswith("TimeoutError") else ConnectionError(error)
            )
        return obs

    def send_action(self, action: dict[str, Any]) -> dict[str, Any]:
        start = self._clock()
        sent = self.inner.send_action(action)
        self._pending.update(t_send_start=start, t_send_end=self._clock())
        if (
            self._failed_read_marks is not None
            and "refill_requested" in self._failed_read_marks
            and self._note_flags == ["HOLD_FRAME_STALE"]
        ):
            self._pending["rollout_read"] = self._failed_read_marks
        self._failed_read_marks = None
        raw = self._note_raw if self._note_raw is not None else action
        self._flush(raw, sent, self._note_flags)
        return sent

    def _flush(self, raw: dict, sent: dict, flags: list[str], *, read_retries=None) -> None:
        raw_f = {k: float(v) for k, v in raw.items()}
        sent_f = {k: float(v) for k, v in sent.items()}
        tick = {
            "t_send_start": None,
            "t_send_end": None,
            **self._pending,
            "a_raw": raw_f,
            "a_clamped": sent_f,
            "clamped": sorted(k for k in sent_f if k in raw_f and sent_f[k] != raw_f[k]),
            "flags": sorted(flags),
            "read_retry_count": dict(self._tick_retries if read_retries is None else read_retries),
        }
        if self._file is not None:
            try:
                self._write_row(tick)
            except Exception:
                self.terminal_writer_failed = "release_confirmed" in tick and any(
                    f.startswith("TORQUE_OFF_") for f in flags
                )
                raise
        self.last_tick = tick
        self._tick += 1
        self._pending, self._note_raw, self._note_flags = {}, None, []

    def _write_row(self, row: dict[str, Any]) -> None:
        payload = canonical_json_bytes(row) + b"\n"
        file = self._file
        if self._capture_fps is None or "slot_index" not in row:
            file.write(payload)
            file.flush()
            return
        begin = self._clock()
        flushed = False
        try:
            file.write(payload)
            file.flush()
            flushed = True
        finally:
            self._capture_writes.append(
                {
                    "slot_index": row["slot_index"],
                    "begin_ns": begin,
                    "elapsed_ns": self._clock() - begin,
                    "flushed": flushed,
                }
            )
