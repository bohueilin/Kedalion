"""Captures over the MotorBus protocol for the Block-1 measure-and-freeze tasks.

One follower bus at a time and outside any session: the rig adapters open the bus with
feetech_bus.open_feetech_bus (handshake only; without robot.connect(), lerobot's configure()
writes nothing) and pass it here as a MotorBus. Torque is switched only through G5's GuardedBus
(Torque_Enable whitelist, Table 2 addr 40) and is enabled only after Goal_Position was set to
the present position, so enabling it moves nothing. One sample per control period (loop_hz of
configs/safety/liveness.yaml, Table 5); a goal, when given, is written every period, as Table
8e row 10 streams the same goal at 30 Hz; the rig adapters pass fed(link.feed) as the sleep, so
every period also feeds the D-08 heartbeat. Values are raw: lerobot's sync_read decodes the sign
bit of Present_Load (motors/motors_bus.py:1165, feetech/tables.py:207-216), so a load is a
signed 0.1 % duty (Table 2 addr 60) and a current counts 6.5 mA steps (Table 2 addr 69).
"""

from __future__ import annotations

import math
import time
from collections.abc import Callable, Mapping, Sequence
from decimal import Decimal
from typing import Any

from kedalion.hardware.bus import MotorBus
from kedalion.hardware.guarded_bus import GuardedBus
from kedalion.safety.limiter import clamp_step
from kedalion.safety.registers import WritePolicy
from kedalion.safety.units import RawCodec

Sample = dict[str, dict[str, int]]  # register -> motor -> raw value


def ceil_times(factor: float, value: float) -> int:
    """ceil(factor x value) in decimal arithmetic (1.3 x 500 is 650, not 651)."""
    return math.ceil(Decimal(str(factor)) * Decimal(str(value)))


def closing_sign(open_raw: int, closed_raw: int) -> int:
    """+1 when closing the jaws raises the gripper position, -1 when it lowers it."""
    if open_raw == closed_raw:
        raise ValueError("the jaws did not move between the open and the closed reading")
    return 1 if closed_raw > open_raw else -1


def fed(
    feed: Callable[[], Any], sleep: Callable[[float], Any] = time.sleep
) -> Callable[[float], Any]:
    """A capture loop's per-period sleep that feeds the D-08 heartbeat first (McuLink.feed), as
    GuardedRobot does every tick: a loop that stops feeding stops the beat after the Table 8b
    HOLD bound (McuLink stale_s) and the relay opens."""

    def wait(period_s: float) -> Any:
        feed()
        return sleep(period_s)

    return wait


def stream(
    bus: MotorBus,
    motors: Sequence[str],
    registers: Sequence[str],
    ticks: int,
    period_s: float,
    goal: Mapping[str, int] | None = None,
    sleep: Callable[[float], Any] = time.sleep,
) -> list[Sample]:
    samples = []
    for _ in range(ticks):
        if goal is not None:
            bus.sync_write("Goal_Position", dict(goal))
        samples.append({register: bus.sync_read(register, list(motors)) for register in registers})
        sleep(period_s)
    return samples


def hold_here(bus: MotorBus, policy: WritePolicy, motors: Sequence[str]) -> dict[str, int]:
    """Goal_Position = the present position, then torque on; returns that goal."""
    present = bus.sync_read("Present_Position", list(motors))
    bus.sync_write("Goal_Position", present)
    GuardedBus(bus, policy).sync_write("Torque_Enable", dict.fromkeys(motors, 1))
    return present


def torque_off(bus: MotorBus, policy: WritePolicy, motors: Sequence[str]) -> None:
    GuardedBus(bus, policy).sync_write("Torque_Enable", dict.fromkeys(motors, 0))


def ramp(
    bus: MotorBus,
    codec: RawCodec,
    start: Mapping[str, float],
    goal: Mapping[str, float],
    cap: float,
    period_s: float,
    sleep: Callable[[float], Any] = time.sleep,
    clamp: Callable = clamp_step,
) -> None:
    """Walk the target from start to goal by at most `cap` per period (G5's clamp_step)."""
    target, caps = dict(start), dict(cap) if isinstance(cap, Mapping) else dict.fromkeys(goal, cap)
    while target != dict(goal):
        target, _ = clamp(target, dict(goal), caps)
        bus.sync_write("Goal_Position", codec.encode(target))
        sleep(period_s)


def rest_capture(bus, policy, motors, off_ticks, on_ticks, period_s, sleep=time.sleep) -> dict:
    """At the rest fixture: positions with torque off, then held where they rest, torque on."""
    off = stream(bus, motors, ("Present_Position",), off_ticks, period_s, sleep=sleep)
    goal = hold_here(bus, policy, motors)
    try:
        on = stream(bus, motors, ("Present_Position",), on_ticks, period_s, goal, sleep)
    finally:
        torque_off(bus, policy, motors)
    return {
        "off": [s["Present_Position"] for s in off],
        "on": [s["Present_Position"] for s in on],
    }


def lift_capture(
    bus,
    policy,
    codec,
    motors,
    lift_deg,
    cap,
    ticks,
    period_s,
    sleep=time.sleep,
    clamp=clamp_step,
    clock=time.perf_counter_ns,
) -> dict:
    """From a padded support at the worst pose: hold, lift by lift_deg (LeRobot degrees) at
    `cap` per period, sample Present_Load while the lifted goal streams, lower, torque off."""
    present = hold_here(bus, policy, motors)
    start = codec.decode(present)
    lifted = {m: start[m] + float(lift_deg.get(m, 0.0)) for m in motors}
    goal = codec.encode(lifted)
    try:
        ramp(bus, codec, start, lifted, cap, period_s, sleep, clamp)
        hold_start = clock()
        samples = stream(
            bus, motors, ("Present_Load", "Present_Position"), ticks, period_s, goal, sleep
        )
        hold_end = clock()
        ramp(bus, codec, lifted, start, cap, period_s, sleep, clamp)
    finally:
        torque_off(bus, policy, motors)
    return {
        "start": present,
        "hold_elapsed_s": (hold_end - hold_start) / 1_000_000_000,  # ns to s
        "lifted": goal,
        "load": [s["Present_Load"] for s in samples],
        "position": [s["Present_Position"] for s in samples],
        "calibration": {
            m: {"range_min": j.range_min, "range_max": j.range_max, "drive_mode": 0}
            for m, j in codec.joints.items()
        },
    }


def grip_capture(
    bus,
    policy,
    goal_raw,
    torque_limit,
    ticks,
    period_s,
    motor="gripper",
    sleep=time.sleep,
    *,
    codec,
    cap,
    clamp,
) -> list[Sample]:
    """The gripper alone: hold, ramp with S6 commissioning limits, then stream the closing
    goal and sample current/load/Status for the full Table 8e row-10 interval, torque off."""
    bus.sync_write("Torque_Limit", {motor: int(torque_limit)})
    pose = codec.decode(bus.sync_read("Present_Position", list(codec.joints)))
    present = hold_here(bus, policy, [motor])
    pose.update(codec.decode(present))
    target = dict(pose)
    goal = pose | codec.decode({motor: int(goal_raw)})
    caps = dict.fromkeys(pose, cap)
    registers = ("Present_Current", "Present_Load", "Status")
    try:
        while target != goal:
            target, _ = clamp(target, goal, caps)
            # FK needs the full resting pose, but only the gripper is energized or written.
            bus.sync_write("Goal_Position", codec.encode({motor: target[motor]}))
            sleep(period_s)
        return stream(bus, [motor], registers, ticks, period_s, {motor: int(goal_raw)}, sleep)
    finally:
        torque_off(bus, policy, [motor])
