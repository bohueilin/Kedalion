"""Commissioning self-tests of appendix Table 8e rows 4, 7, 8 and 9 on the rig.

`uv run python -m kedalion.lerobot_adapters.selftest stall|policy-death|hold|relay|thermal|record
 --session-dir S --session-id ID --supervising-human NAME --work-dir W ...` from Terminal.app.
Every powered command checks the energize preconditions, connects the followers through
kedalion.lerobot_adapters.guarded_session (serial timeouts, Table 2 registers written back and
read back, D-09 TELEOP session registers, D-08 heartbeat, G5's machine in TELEOP_RECORD), feeds
G5's liveness monitor every tick (Table 5) and holds the followers still at the pose they rest
in, except `thermal`, which follows the leader arms. Each trial appends one line to
W/trials.jsonl; `record` seals W and writes the row's exit record (per session for row 4). The
loops run_stalls and run_deaths import no lerobot and are tested over fakes; the rest needs the
rig.

- stall (row 4) and policy-death (row 7) run the decoupled loop of the rollout driver: the
  hold-still stub policy (kedalion.bringup.policy_link.hold_still, chunks of the policy_feed
  n_action_steps of configs/bringup/block1.yaml) in a policy process, PolicyFeed on the actuation
  clock (kedalion.bringup.rt_clock). stall injects time.sleep into the policy process for one
  refill request at a time, so that the policy answers 1, 2, 3 ticks and 500 ms (configs/bringup/
  block1.yaml selftest) after the committed chunk runs out, seeded order; policy-death sends
  SIGKILL to the policy process at a seeded tick with a chunk committed.
- hold + relay (row 8): `hold` is a control process holding the followers with the heartbeat
  on; `relay --pid` sends it SIGKILL, then polls the follower buses until they stop answering
  (the D-08 relay cut the servo power) and asks whether the drop landed on the pad.
- thermal (row 9): the PARK threshold lowered to ambient + 5 C (SupervisorConfig.thermal_test);
  teleop until the machine reaches PARKED or falls back to HOLD. Never heat a servo to 70 C.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any

from kedalion.bringup.policy_feed import PolicyFeed
from kedalion.bringup.selftest import (
    death_trial,
    stall_trial,
)
from kedalion.bringup.supervision import Supervisor, ready_voltage, resume_session
from kedalion.safety.states import State

NS_PER_S = 1_000_000_000  # unit conversion
START = State.TELEOP_RECORD
ROWS = {  # row -> (criterion, per session); appendix Table 8e
    4: ("8e-row4-01-deadline-watchdog", True),
    7: ("8e-row7-01-policy-process-death", False),
    8: ("8e-row8-01-control-process-death", False),
    9: ("8e-row9-01-thermal-guard", False),
}


def _resume(robot: Any, supervisor: Supervisor, guards: Mapping[str, bool]) -> None:
    """ACK back to START; READY guards are re-checked on every entry (Table 8c READY row)."""
    if supervisor.state is not START:
        fresh = dict(guards)
        fresh["registers_match_manifest"] = robot.ready_registers_match()
        read = getattr(robot.inner, "read_telemetry", None)
        if read is not None:  # supply voltage from a fresh reading (Table 8a S14)
            fresh["supply_voltage_in_band"] = ready_voltage(read(), supervisor.cfg)
        resume_session(supervisor.machine, START, fresh)
        robot.resume()


def _steps(feed: PolicyFeed, robot: Any, n: int, wait: Callable[[], None]) -> list:
    steps = []
    for _ in range(n):
        steps.append(feed.step(robot))
        wait()
    return steps


def run_stalls(
    robot: Any,
    supervisor: Supervisor,
    feed: PolicyFeed,
    guards: Mapping[str, bool],
    schedule: Sequence[tuple[int, str]],
    *,
    slot_s: float,
    wait: Callable[[], None],
    max_latency: int,
    seed: int,
) -> list[dict[str, Any]]:
    """Row 4: per trial, the next refill request carries the stall; then the latency window."""
    while feed.queue.commits == 0:  # stalls go into refills, never into the first request
        feed.step(robot)
        wait()
    trials = []
    for stall_ticks, injection_class in schedule:

        def late(queued: int, k: int = stall_ticks) -> float:
            # appendix Table 8e row 4: time.sleep in the policy wrapper (the policy process),
            # until k ticks after the committed chunk runs out; half a slot off the tick edge
            return (queued + k + 0.5) * slot_s

        step = feed.step(robot, late)
        wait()
        while not step.requested:
            step = feed.step(robot, late)
            wait()
        before = len(supervisor.reactions)
        window = _steps(feed, robot, step.queued + stall_ticks + max_latency + 2, wait)
        trials.append(
            stall_trial(
                stall_ticks,
                step.tick,
                step.queued,
                [s.tick for s in window if not s.played],
                supervisor.reactions[before:],
                miss_ticks=supervisor.liveness.policy_deadline_miss_ticks,
                max_latency=max_latency,
                seed=seed,
                injection_class=injection_class,
            )
        )
        _resume(robot, supervisor, guards)
    return trials


def run_deaths(
    robot: Any,
    supervisor: Supervisor,
    new_feed: Callable[[], PolicyFeed],
    guards: Mapping[str, bool],
    kill_after: Sequence[int],
    *,
    wait: Callable[[], None],
    torque_on: Callable[[], bool],
    max_latency: int,
    seed: int,
    grace_ticks: int,
) -> list[dict[str, Any]]:
    """Row 7: n ticks of play, SIGKILL with a chunk committed, ticks until FAULT_LATCHED."""
    trials = []
    for alive_ticks in kill_after:
        feed = new_feed()  # a fresh policy process for every trial
        step = _steps(feed, robot, alive_ticks + 1, wait)[-1]
        while feed.link.in_flight or not step.played:
            step = _steps(feed, robot, 1, wait)[0]
        feed.link.kill()  # appendix Table 8e row 7: kill -9 the policy process mid-chunk
        before, empty = len(supervisor.reactions), []
        for _ in range(step.queued + grace_ticks + max_latency + 2):
            if not (s := _steps(feed, robot, 1, wait)[0]).played:
                empty.append(s.tick)
            if supervisor.state is State.FAULT_LATCHED:
                break
        trials.append(
            death_trial(
                step.tick,
                step.queued,
                empty,
                supervisor.reactions[before:],
                miss_ticks=supervisor.liveness.policy_deadline_miss_ticks,
                max_latency=max_latency,
                grace_ticks=grace_ticks,
                torque_on_after=torque_on(),
                seed=seed,
            )
        )
        feed.link.close()
        _resume(robot, supervisor, guards)
    return trials
