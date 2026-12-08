"""Host and monotonic timing receipts for recording attempts."""

from __future__ import annotations

import ctypes
import math
import sys
import time
from contextlib import contextmanager
from functools import cache

from kedalion.cleanup import cleanup_steps
from kedalion.evidence.canonical import canonical_json_line, strict_json_loads


@cache
def _idle_probe():
    if sys.platform != "darwin":
        return None, None
    try:
        sysctl = ctypes.CDLL(None).sysctlbyname
        sysctl.argtypes = (
            ctypes.c_char_p,
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_size_t),
            ctypes.c_void_p,
            ctypes.c_size_t,
        )
        sysctl.restype = ctypes.c_int
    except AttributeError:
        sysctl = None
    try:
        lib = ctypes.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
        seconds = lib.CGEventSourceSecondsSinceLastEventType
        seconds.argtypes = (ctypes.c_int32, ctypes.c_uint32)
        seconds.restype = ctypes.c_double
    except (OSError, AttributeError):
        seconds = None
    return sysctl, seconds


def host_activity() -> dict:
    """Sample the Mac's kernel idle level and time since any input event, when available."""
    sysctl, seconds = _idle_probe()
    level = ctypes.c_int()
    size = ctypes.c_size_t(ctypes.sizeof(level))
    observed = (
        sysctl is not None
        and sysctl(b"machdep.user_idle_level", ctypes.byref(level), ctypes.byref(size), None, 0)
        == 0
    )
    idle = None if seconds is None else seconds(0, 0xFFFFFFFF)
    if idle is not None and (not math.isfinite(idle) or idle < 0):
        idle = None
    return {
        "user_idle_level": level.value if observed else None,
        "seconds_since_input": idle,
    }


def session_clock(session, session_id: str) -> None:
    """Record one wall/monotonic anchor for the named session."""
    path = session / "capture_clock.json"
    before = time.perf_counter_ns()
    wall = time.time_ns()
    after = time.perf_counter_ns()
    anchor = {
        "schema": 1,
        "session_id": session_id,
        "wall_time_ns": wall,
        "monotonic_ns": (before + after) // 2,
        "bracket_ns": after - before,
    }
    try:
        with path.open("xb") as file:
            file.write(canonical_json_line(anchor))
    except FileExistsError:
        saved = strict_json_loads(path.read_bytes())
        if (
            not isinstance(saved, dict)
            or saved.get("schema") != 1
            or saved.get("session_id") != session_id
            or type(saved.get("monotonic_ns")) is not int
            or not 0 <= saved["monotonic_ns"] <= before
        ):
            raise ValueError("capture clock's session or monotonic origin differs") from None


@contextmanager
def capture_episode(session, path, episode_index, sidecar, fps, *, fixed_grid=False):
    """Write independent loop boundaries, retaining write plus flush time for each row."""
    log = session / "capture_timing.jsonl"
    match = {"episode_index": episode_index, "attempt_file": path.name}

    def record(boundary, **fields):
        row = match | {
            "boundary": boundary,
            "monotonic_ns": time.perf_counter_ns(),
            **host_activity(),
            **fields,
        }
        with log.open("ab") as file:
            file.write(canonical_json_line(row))

    finished = False

    def finish(**fields):
        nonlocal finished
        if not finished:
            finished = True
            record("end", sidecar_write_flush=sidecar.finish_capture(), **fields)

    record("start", cadence="fixed_grid" if fixed_grid else "stock")
    sidecar.start_capture(fps, fixed_grid=fixed_grid)
    error = None
    try:
        yield finish
    except BaseException as exc:
        error = exc
        raise
    finally:
        with cleanup_steps(error) as attempt, attempt():
            finish(exit="returned" if error is None else "interrupted")
