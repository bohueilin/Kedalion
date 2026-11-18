"""The supervisor's actuation clock: a Mach time-constraint thread with blocking waits.

Design 3.5 and appendix Table 5: a default Python thread wakes 3.2 ms late at p50 (12.1 ms p99
under load), a Mach time-constraint thread with blocking waits 0.018 ms, and a pure-spin
real-time thread is throttled, so the loop never busy-waits a whole period. clocked() runs one
function on a new thread that first asks for THREAD_TIME_CONSTRAINT_POLICY (period = the control
period; computation, constraint and the interpreter's switch interval from the policy_feed
section of configs/bringup/block1.yaml: Table 5's benchmark values and GIL row; preemptible) and
returns whether the kernel granted it. Ctrl-C in the calling thread sets the stop event the
function polls, waits for the clock thread to end its own loop, then raises KeyboardInterrupt
(meanwhile the followers keep the last goal, Table 8b HOLD by physics). Pacer.wait() sleeps until
the next slot; a late tick starts the next slot at once (no catch-up burst). Off macOS the policy
is not available and clocked() reports False. No lerobot import here.
"""

from __future__ import annotations

import ctypes
import ctypes.util
import sys
import threading
import time
from collections.abc import Callable
from typing import Any

NS_PER_S = 1_000_000_000  # unit conversion
TIME_CONSTRAINT_POLICY = 2  # THREAD_TIME_CONSTRAINT_POLICY, mach/thread_policy.h
POLICY_COUNT = 4  # THREAD_TIME_CONSTRAINT_POLICY_COUNT: four 32-bit fields


class _Timebase(ctypes.Structure):
    _fields_ = [("numer", ctypes.c_uint32), ("denom", ctypes.c_uint32)]


class _Policy(ctypes.Structure):
    _fields_ = [
        ("period", ctypes.c_uint32),
        ("computation", ctypes.c_uint32),
        ("constraint", ctypes.c_uint32),
        ("preemptible", ctypes.c_int),
    ]


def mach_units(seconds: float, numer: int, denom: int) -> int:
    """Seconds -> Mach absolute-time units (mach_timebase_info: ns = units * numer / denom)."""
    return round(seconds * NS_PER_S * denom / numer)


def time_constraint(period_s: float, computation_s: float, constraint_s: float) -> bool:
    """Put the calling thread under the time-constraint policy; True on KERN_SUCCESS."""
    if sys.platform != "darwin":
        return False
    lib = ctypes.CDLL(ctypes.util.find_library("System"))
    base = _Timebase()
    lib.mach_timebase_info(ctypes.byref(base))
    fields = [
        mach_units(s, base.numer, base.denom) for s in (period_s, computation_s, constraint_s)
    ]
    policy = _Policy(*fields, 1)  # preemptible (Table 5)
    lib.mach_thread_self.restype = ctypes.c_uint32
    lib.thread_policy_set.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint]
    thread = lib.mach_thread_self()
    status = lib.thread_policy_set(
        thread, TIME_CONSTRAINT_POLICY, ctypes.byref(policy), POLICY_COUNT
    )
    return status == 0


class Pacer:
    """Blocking waits for the next slot of a fixed period."""

    def __init__(
        self,
        period_ns: int,
        clock: Callable[[], int] = time.perf_counter_ns,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._period, self._clock, self._sleep = period_ns, clock, sleep
        self._next = clock()

    def wait(self) -> None:
        self._next += self._period
        delay = (self._next - self._clock()) / NS_PER_S
        if delay > 0:
            self._sleep(delay)
        else:
            self._next = self._clock()


def clocked(
    fn: Callable[[threading.Event], Any],
    *,
    period_s: float,
    computation_s: float,
    constraint_s: float,
    switch_interval_s: float,
    on_policy: Callable[[bool], None] | None = None,
) -> tuple[Any, bool]:
    """Run fn(stop) on a time-constraint thread; return (its result, policy granted).

    An exception raised by fn is raised here."""
    out: dict[str, Any] = {}
    stop = threading.Event()
    interrupted = False

    def body() -> None:
        out["granted"] = time_constraint(period_s, computation_s, constraint_s)
        try:
            if on_policy is not None:
                on_policy(out["granted"])
            out["result"] = fn(stop)
        except BaseException as error:  # noqa: BLE001 (handed to the calling thread)
            out["error"] = error

    previous = sys.getswitchinterval()
    sys.setswitchinterval(switch_interval_s)  # Table 5 GIL row
    thread = threading.Thread(target=body, name="kedalion-actuation-clock")
    try:
        thread.start()
        while thread.is_alive():
            try:
                thread.join()
            except KeyboardInterrupt:
                stop.set()  # the loop ends at its next tick
                interrupted = True
    finally:
        sys.setswitchinterval(previous)
    if "error" in out:
        raise out["error"]
    if interrupted:
        raise KeyboardInterrupt
    return out["result"], out["granted"]
