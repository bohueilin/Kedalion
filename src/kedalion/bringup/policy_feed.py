"""The supervisor's side of the decoupled policy process: chunk queue, screening, one tick.

Design 3.5: the supervisor process owns both follower ports and the goal-write path at the
actuation clock, and the policy process delivers action chunks off the clock
(kedalion.bringup.policy_link). PolicyFeed.step() is one control period, through GuardedRobot:

1. read the observation (liveness, telemetry, the e-stop's monitoring contact);
2. take a chunk that arrived since the last tick and screen the part that is still ahead before
   any of it is committed (Table 8a S9: screen every incoming chunk before execution; Table 8e
   row 3): every action carries the robot's action keys as finite numbers inside the joint range
   of the follower calibration, no action gets a cage HOLD, and the slew from the last applied
   target through the chunk does not saturate the clamp (Table 8b class A: >= 10 consecutive
   clamped ticks with |a - q| not decreasing, or > 50 % of the ticks of 1 s; the clamp_monitor
   section of configs/safety/limits.yaml). A refused chunk is not committed and is a class-A
   HOLD through the Supervisor;
3. commit it: action j of a chunk predicted from the observation of tick t is the action for
   tick t + j and actions for ticks already gone are dropped. Where the newer chunk overlaps
   what is left of the older one, the committed action is the weighted average old_weight x old
   + new_weight x new (design 3.5 "pop next action (temporal blend)", Table 5 "chunk pop +
   temporal blending"; the weights of the policy_feed section of configs/bringup/block1.yaml
   are lerobot 0.6.1's async client default, aggregate_fn_name=weighted_average, 0.3 / 0.7,
   async_inference/configs.py:29-34 and 141-144, applied by robot_client.py:224-267 and 334);
   the newer chunk's later actions are kept as they are, and the rest of the older one is
   dropped. aggregate latest_only (configs.py:31) replaces the overlap instead. The screening
   of step 2 checks the newer chunk's own actions; a blended action is checked by
   GuardedRobot's per-tick limiter and cage before its write (step 4). ACT's own temporal
   ensembling stays off (Table 4a lab value; Table 5: ACT remote needs ensembling off);
4. send this tick's action through GuardedRobot.send_action (clamp, cage, HOLD latch), or, with
   nothing committed for this tick, GuardedRobot.hold_tick: the deadline turns > 2 empty ticks
   into HOLD (Table 8b class A; Table 8e row 4) and the policy grace into FAULT_LATCHED (Table 8e
   row 7: playback drains, HOLD for the grace period, then FAULT_LATCHED);
5. ask for the next chunk when at most `refill_at` actions remain and none is in flight, unless
   the camera age is in G5's SKIP_INFERENCE band (Table 5: camera age 50-150 ms -> skip
   inference and keep playing the committed chunk).
The first chunk must be committed within the policy grace of the first request (else
FAULT_LATCHED); the policy owns no transition. No lerobot import here.
"""

from __future__ import annotations

import math
from collections import deque
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from kedalion.bringup.supervision import Level, Supervisor
from kedalion.safety.limiter import ClampMonitorConfig, clamp_step
from kedalion.safety.liveness import Reaction
from kedalion.safety.states import Signal


class ChunkQueue:
    """Committed actions by tick. A newer chunk's actions blend with the older chunk's on the
    ticks both cover (blend = (old weight, new weight)); blend None replaces them."""

    def __init__(self, blend: tuple[float, float] | None = None) -> None:
        self._actions: dict[int, dict[str, float]] = {}
        self.commits = 0
        self.blend = blend

    def commit(self, obs_tick: int, actions: Sequence[Mapping[str, float]], now: int) -> int:
        """Keep the actions for ticks >= now, blended where an older one is committed; return
        how many were committed."""
        old, new = self._actions, {}
        for j, action in enumerate(actions):
            tick = obs_tick + j
            if tick < now:
                continue
            values = {k: float(v) for k, v in action.items()}
            if self.blend is not None and tick in old:
                w_old, w_new = self.blend
                values = {k: w_old * old[tick][k] + w_new * v for k, v in values.items()}
            new[tick] = values
        self._actions = new
        self.commits += 1
        return len(new)

    def pop(self, tick: int) -> dict[str, float] | None:
        """This tick's action (None: nothing committed for it); older ones are dropped."""
        self._actions = {t: a for t, a in self._actions.items() if t >= tick}
        return self._actions.pop(tick, None)

    def remaining(self, tick: int) -> int:
        """Actions committed for the ticks after `tick`."""
        return sum(t > tick for t in self._actions)


def screen_chunk(
    actions: Sequence[Mapping[str, float]],
    start: Mapping[str, float],
    caps: Mapping[str, float],
    ranges: Mapping[str, tuple[float, float]],
    monitor: ClampMonitorConfig,
    window_ticks: int,
    cage: Callable[[dict[str, float]], str] | None = None,
) -> list[str]:
    """Reasons to refuse the chunk (empty: commit it); see the module docstring, step 2."""
    keys = set(caps)
    for j, action in enumerate(actions):
        values = {k: float(v) for k, v in action.items()}
        if set(values) != keys or not all(math.isfinite(v) for v in values.values()):
            return [f"CHUNK_INVALID:action {j} keys {sorted(values)}"]
        for key, (low, high) in ranges.items():
            if key in values and not low <= values[key] <= high:
                return [f"{Signal.CAGE_HIT}:chunk action {j} {key}={values[key]} range"]
        if cage is not None and cage(values) == "HOLD":
            return [f"{Signal.CAGE_HIT}:chunk action {j}"]
    if not actions:
        return []
    target = {k: float(start.get(k, actions[0][k])) for k in caps}
    window: deque[bool] = deque(maxlen=window_ticks)
    run, previous = 0, math.inf
    for j, action in enumerate(actions):
        proposed = {k: float(action[k]) for k in caps}
        target, clamped = clamp_step(target, proposed, dict(caps))
        error = max(abs(proposed[k] - target[k]) for k in caps)
        run = (run + 1 if error >= previous else 1) if clamped else 0
        previous = error if clamped else math.inf
        window.append(bool(clamped))
        if run >= monitor.saturation_consecutive_ticks:
            return [f"{Signal.CLAMP_SATURATED}:chunk action {j} run {run}"]
        if sum(window) > monitor.saturation_window_fraction * window_ticks:
            return [f"{Signal.CLAMP_SATURATED}:chunk action {j} {sum(window)} clamped in 1 s"]
    return []


@dataclass(frozen=True)
class Step:
    tick: int  # the tick this step sent
    played: bool  # a committed action was sent (False: a hold tick)
    requested: bool  # a chunk was requested in this step
    queued: int  # actions committed for the ticks after this one
    refused: tuple[str, ...] = ()
    observation: dict[str, Any] = field(default_factory=dict, repr=False)
    arrived: int | None = None  # observation tick of a chunk taken in this step (None: none)


class PolicyFeed:
    def __init__(
        self,
        link: Any,
        supervisor: Supervisor,
        *,
        ranges: Mapping[str, tuple[float, float]],
        refill_at: int,
        grace_ticks: int,
        blend: tuple[float, float] | None,
        payload: Callable[[dict[str, Any]], Any] = lambda obs: obs,
    ) -> None:
        self.link, self.supervisor = link, supervisor
        self.ranges, self.refill_at, self.grace_ticks = dict(ranges), refill_at, grace_ticks
        self.payload = payload
        self.queue = ChunkQueue(blend)  # Block1Config.policy_feed.blend (temporal blend)
        self._first_request: int | None = None
        limits = supervisor.limits
        self._monitor = limits.clamp_monitor
        self._window = limits.ticks(limits.clamp_monitor.saturation_window_s)

    def step(
        self,
        robot: Any,
        stall: Callable[[int], float] | None = None,
        probe: list[dict[str, float]] | None = None,
    ) -> Step:
        """One control period (module docstring); `stall(queued)` sets a request's stall_s, and
        a request made in this step carries `probe` (the Table 8e row 3 probe chunk)."""
        obs = robot.get_observation()
        tick, refused = robot.ticks, ()
        delivery = self.link.take()
        ahead = [] if delivery is None else delivery.actions[max(0, tick - delivery.tick) :]
        if ahead:  # a chunk wholly in the past is dropped
            caps, cage = robot.caps, robot.cage
            reasons = screen_chunk(
                ahead, robot.last_applied, caps, self.ranges, self._monitor, self._window, cage
            )
            if reasons:
                refused = tuple(reasons)
                self.supervisor.react(Level.HOLD, ";".join(reasons), tick)
            else:
                self.queue.commit(delivery.tick, delivery.actions, tick)
        waited = None if self._first_request is None else tick - self._first_request
        if self.queue.commits == 0 and waited is not None and waited >= self.grace_ticks:
            reason = f"{Signal.HEARTBEAT_LOST}:policy no first chunk in {waited} ticks"
            self.supervisor.react(Level.FAULT, reason, tick)
        action = self.queue.pop(tick)
        queued = self.queue.remaining(tick)
        requested = False
        attempt = queued <= self.refill_at and robot.liveness_reaction != Reaction.SKIP_INFERENCE
        if attempt:
            stall_s = stall(queued) if stall is not None else 0.0
            requested = self.link.request(tick, self.payload(obs), stall_s, probe=probe)
            if requested and self._first_request is None:
                self._first_request = tick
        mark = getattr(robot, "mark", None)  # F-05: the tick's timing class, report-only
        if mark is not None:
            mark(
                refill_requested=requested,
                refill_attempted=attempt,
                chunk_arrived=delivery is not None,
                # Queue revision selected for this tick, including any temporal blend.
                policy_chunk_seq=self.queue.commits if action is not None else None,
            )
        if action is None:
            robot.hold_tick()
        else:
            robot.send_action(action)
        arrived = None if delivery is None else delivery.tick
        return Step(tick, action is not None, requested, queued, refused, obs, arrived)
