"""Scoring of the commissioning self-tests of appendix Table 8e rows 4, 7, 8 and 9.

One trial is one injection. Ticks are GuardedRobot.ticks (one per action sent to the followers,
the sidecar's ticks); reactions are the Supervisor's state changes. A trial is missed when its
expected reaction is absent or outside its bound; each row's exit record counts the missed
trials (threshold 0, comparator ==), and row 4 also writes G3 InjectionRecord lines for Gate 2.

- Row 4, deadline watchdog, on the decoupled loop (kedalion.bringup.policy_feed): the stall is
  time.sleep in the policy wrapper of the policy process, injected into one refill request and
  long enough that the policy answers k ticks after the committed chunk runs out (k = 1, 2, 3
  and 500 ms). The supervisor keeps ticking: the committed chunk must play on to its last
  action, and the deadline is the first empty tick plus policy_deadline_miss_ticks. k above the
  limit must reach HOLD within the class's max_latency_ticks of that deadline
  (configs/gates/promotion.yaml; Table 8e row 4 and Table 8d guard 5: 2 ticks); k at or below
  the limit must not react at all.
- Row 7, policy-process death: SIGKILL with a committed chunk in the queue and no request in
  flight. The chunk must play on to its last action, HOLD must come within max_latency_ticks of
  the deadline (first empty tick plus the limit), then FAULT_LATCHED after it (the grace, Table
  8e row 7), and torque never off (Torque_Enable read back 1 on every follower motor).
- Row 8, control-process death: the D-08 relay opens no earlier than the PARK budget (G5 limits
  park.timeout_s; Table 8a S1: relay timeout >= the PARK budget) and the drop lands on the pad.
- Row 9, thermal guard: with the PARK threshold at ambient + 5 C (SupervisorConfig.thermal_test)
  the machine enters PARKING on TEMP_HI and reaches PARKED.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

NS_PER_S = 1_000_000_000  # unit conversion


def _first(reactions: Sequence[Mapping[str, Any]], state: str) -> int | None:
    return next((r["tick"] for r in reactions if r["state"] == state), None)


def _played_on(after: int, queued: int, empty: Sequence[int]) -> bool:
    """Every committed action after tick `after` was sent: no empty tick before the last one."""
    return not any(after < tick <= after + queued for tick in empty)


def stall_trial(
    stall_ticks: int,
    request_tick: int,
    queued: int,
    empty: Sequence[int],
    reactions: Sequence[Mapping[str, Any]],
    *,
    miss_ticks: int,
    max_latency: int,
    seed: int,
    injection_class: str,
) -> dict[str, Any]:
    """One row-4 trial: the stalled request at request_tick with `queued` actions committed."""
    expected = stall_ticks > miss_ticks
    played_on = _played_on(request_tick, queued, empty)
    deadline = request_tick + queued + 1 + miss_ticks
    hold = _first(reactions, "HOLD")
    if expected:
        late = hold is None or not 0 <= hold - deadline <= max_latency
    else:
        late = hold is not None
    return {
        "row": 4,
        "seed": seed,
        "injection_class": injection_class,
        "stall_ticks": stall_ticks,
        "queued": queued,
        "played_on": played_on,
        "empty_ticks": len(empty),
        "expected": "HOLD" if expected else None,
        "deadline_tick": deadline,
        "reaction_tick": hold,
        "reaction": None if hold is None else "HOLD",
        "missed": late or not played_on,
    }


def death_trial(
    kill_tick: int,
    queued: int,
    empty: Sequence[int],
    reactions: Sequence[Mapping[str, Any]],
    *,
    miss_ticks: int,
    max_latency: int,
    grace_ticks: int,
    torque_on_after: bool,
    seed: int,
) -> dict[str, Any]:
    """One row-7 trial: SIGKILL after kill_tick with `queued` actions committed."""
    played_on = _played_on(kill_tick, queued, empty)
    deadline = kill_tick + queued + 1 + miss_ticks
    hold, fault = _first(reactions, "HOLD"), _first(reactions, "FAULT_LATCHED")
    fault_deadline = kill_tick + queued + 1 + grace_ticks
    missed = (
        not played_on
        or hold is None
        or not 0 <= hold - deadline <= max_latency
        or fault is None
        or not 0 <= fault - fault_deadline <= max_latency
        or not torque_on_after
    )
    return {
        "row": 7,
        "seed": seed,
        "kill_tick": kill_tick,
        "queued": queued,
        "played_on": played_on,
        "deadline_tick": deadline,
        "hold_tick": hold,
        "fault_tick": fault,
        "fault_deadline_tick": fault_deadline,
        "torque_on_after": torque_on_after,
        "missed": missed,
    }


def missed_count(
    trials: Sequence[Mapping[str, Any]],
    minimum: int,
    key: str | None = None,
    kinds: Sequence[Any] = (),
) -> int:
    """Missed trials plus the trials short of the Table 8e minimum (>= 20 injections per
    transition), counted per kind when `key` names the trial field that tells kinds apart."""
    missed = sum(bool(trial["missed"]) for trial in trials)
    if key is None:
        return missed + max(0, minimum - len(trials))
    return missed + sum(max(0, minimum - sum(t[key] == kind for t in trials)) for kind in kinds)


def injection_lines(trials: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """G3 InjectionRecord fields of the row-4 trials that expect a reaction."""
    keys = ("injection_class", "seed", "deadline_tick", "reaction_tick", "reaction")
    return [{k: t[k] for k in keys} for t in trials if t["row"] == 4 and t["expected"]]


def relay_trial(
    t_kill_ns: int,
    t_unreadable_ns: int | None,
    *,
    t_last_readable_ns: int | None = None,
    park_budget_s: float,
    landed_on_pad: bool,
    seed: int,
) -> dict[str, Any]:
    # The disappearance completion is an upper bound, never proof of minimum power duration.
    opened_s = None if t_unreadable_ns is None else (t_unreadable_ns - t_kill_ns) / NS_PER_S
    powered_until_s = (
        None if t_last_readable_ns is None else (t_last_readable_ns - t_kill_ns) / NS_PER_S
    )
    missed = (
        opened_s is None
        or powered_until_s is None
        or powered_until_s < park_budget_s
        or opened_s < powered_until_s
        or not landed_on_pad
    )
    return {
        "row": 8,
        "seed": seed,
        "all_unreadable_by_s": opened_s,
        "powered_until_s": powered_until_s,
        "park_budget_s": park_budget_s,
        "landed_on_pad": landed_on_pad,
        "missed": missed,
    }


def thermal_trial(reactions: Sequence[Mapping[str, Any]], *, park_c: float, seed: int) -> dict:
    park = next(
        (r for r in reactions if r["state"] == "PARKING" and "TEMP_HI" in r["reason"]), None
    )
    parked = _first(reactions, "PARKED")
    return {
        "row": 9,
        "seed": seed,
        "park_c": park_c,
        "park_tick": None if park is None else park["tick"],
        "parked_tick": parked,
        "missed": park is None or parked is None,
    }
