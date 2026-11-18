"""Blinded evaluation: alias schedule, ARMED entry guards and the Stage A summary.

Design 3.7 / appendix Table 7c: the launcher draws alias -> checkpoint per IC bundle in a seeded,
randomized order and shows the operator only the alias; two aliases interleave ABBA (Table 7b
A/A floor). Table 7d: intervened, fault-terminated and timed-out episodes count as failures.
"""

from __future__ import annotations

import random
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any

from pydantic import Field, TypeAdapter, ValidationError

from kedalion.evidence.canonical import canonical_json_bytes, sha256_hex
from kedalion.evidence.trust import HwSession
from kedalion.exit_criteria import exit_record_path, load_exit_record
from kedalion.experiments.spec import ExperimentSpec, IcId
from kedalion.stats import wilson_interval

_IC_POOL = TypeAdapter(Annotated[tuple[IcId, ...], Field(min_length=1)])


@dataclass(frozen=True)
class Slot:
    order: int
    bundle: int
    ic_id: str
    alias: str


def draw_schedule(
    ic_ids: Sequence[str], aliases: Sequence[str], n_per_alias: int, seed: int
) -> list[Slot]:
    """n_per_alias IC bundles; each bundle runs every alias once on the same IC."""
    if type(n_per_alias) is not int or n_per_alias < 1:
        raise ValueError("n_per_alias must be a positive integer")
    if not aliases:
        raise ValueError("checkpoints must supply at least one alias")
    try:
        ic_ids = _IC_POOL.validate_python(ic_ids)
    except ValidationError as error:
        raise ValueError("ic_ids must be a nonempty sequence of ExperimentSpec IC ids") from error
    rng = random.Random(seed)
    ics: list[str] = []
    while len(ics) < n_per_alias:
        block = list(ic_ids)
        rng.shuffle(block)
        ics.extend(block)
    ics = ics[:n_per_alias]
    pair = list(aliases)
    rng.shuffle(pair)
    slots, order = [], 0
    for bundle, ic in enumerate(ics):
        if len(pair) == 2:
            run = pair if bundle % 4 in (0, 3) else pair[::-1]  # A B | B A | B A | A B -> ABBA
        else:
            run = list(pair)
            rng.shuffle(run)
        for alias in run:
            slots.append(Slot(order=order, bundle=bundle, ic_id=ic, alias=alias))
            order += 1
    return slots


def assign_aliases(checkpoint_digests: Sequence[str], seed: int) -> dict[str, str]:
    """alias -> checkpoint digest; identical digests twice give an A/A block."""
    names = [f"alias-{chr(ord('a') + k)}" for k in range(len(checkpoint_digests))]
    shuffled = list(checkpoint_digests)
    random.Random(seed).shuffle(shuffled)
    return dict(zip(names, shuffled, strict=True))


def derive_schedule(plan: Mapping[str, Any]) -> tuple[dict[str, str], list[Slot]]:
    """The launch plan's one seeded draw (alias -> digest, slots); `schedule` writes exactly
    this and launch/bundle assembly rederive it (Run 8 N5)."""
    aliases = assign_aliases([c["sha256"] for c in plan["checkpoints"]], plan["alias_seed"])
    slots = draw_schedule(
        plan["ic_ids"], sorted(aliases), plan["n_per_alias"], plan["schedule_seed"]
    )
    return aliases, slots


def schedule_failures(
    plan: Mapping[str, Any], sealed: Mapping[str, Any], schedule: Sequence[Mapping[str, Any]]
) -> list[str]:
    """A stored schedule and alias seal that differ from the plan's seeded draw (a swapped,
    truncated or extended slot list) are refused."""
    try:
        aliases, slots = derive_schedule(plan)
    except (KeyError, TypeError, ValueError):
        return ["the launch plan cannot rederive its seeded schedule"]
    failures = []
    if list(schedule) != [asdict(slot) for slot in slots]:
        failures.append("the stored schedule differs from the plan's seeded draw")
    if {alias: entry.get("sha256") for alias, entry in sealed.items()} != aliases:
        failures.append("the sealed alias assignment differs from the plan's seeded draw")
    return failures


def launch_binding_failures(plan: Mapping[str, Any], spec_bytes: bytes) -> list[str]:
    """Run 8 N5: the plan's draw must be the one the frozen ExperimentSpec preregistered.

    Proved: the plan's seeds equal the spec's seeds; a single-checkpoint plan's realized IC
    order equals the spec's schedule for the plan's condition; an A/A plan (one digest under two
    aliases) runs exactly the spec's aa_schedule ICs, once per alias, when the spec has one.
    A spec without aa_schedule leaves the A/A extent to the plan (nothing is invented)."""
    try:
        spec = ExperimentSpec.model_validate_json(spec_bytes)
        _, slots = derive_schedule(plan)
    except (KeyError, TypeError, ValueError):
        return ["the plan's experiment_spec is not a valid ExperimentSpec with a derivable draw"]
    failures = []
    if (plan["schedule_seed"], plan["alias_seed"]) != (
        spec.seeds.ic_order_seed,
        spec.seeds.alias_seed,
    ):
        failures.append("the plan's schedule/alias seeds differ from the frozen ExperimentSpec")
    digests = [c["sha256"] for c in plan["checkpoints"]]
    bundles = [slot.ic_id for slot in slots if slot.alias == "alias-a"]
    if len(digests) == 1:
        try:
            frozen = spec.condition(str(plan.get("condition"))).schedule
        except KeyError:
            frozen = None
        if tuple(bundles) != frozen:
            failures.append(
                f"the realized {plan.get('condition')} IC order differs from the frozen "
                "ExperimentSpec"
            )
    elif len(digests) == 2 and len(set(digests)) == 1 and spec.aa_schedule is not None:
        if len(bundles) != len(spec.aa_schedule) or set(bundles) != set(spec.aa_schedule):
            failures.append("the A/A ICs differ from the frozen ExperimentSpec's aa_schedule")
    return failures


# Commissioning evidence in the repository's exit/ (design 3.15: the Table 2, 8a and 8e
# commissioning tests; appendix Table 8e rows run at commissioning; Table 8a S3-S5, S14).
COMMISSIONING_RECORDS = (
    "block1-06-cage-acceptance",
    "8e-row2-01-slew-limiter",
    "8e-row3-01-virtual-cage",
    "8e-row6-01-servo-bus-loss",
    "8e-row7-01-policy-process-death",
    "8e-row8-01-control-process-death",
    "8e-row9-01-thermal-guard",
    "8e-row10-01-gripper-pinch",
    "S3-01-drop-test",
    "S4-01-exclusion-zone",
    "S5-01-payload-mass",
    "S14-01-power-bringup",
)

# The Table 8d guards (G5 ARMED_GUARDS names) that arming_failures checks; the rollout process
# adds the enabling input (guard 4) and its own post-connect register read-back (guard 7).
LAUNCHER_GUARDS = frozenset(
    {
        "promotion_verdict_admissible",  # 8d.1
        "hw_session_authorized",  # 8d.2
        "estop_test_this_session",  # 8d.3
        "watchdog_selftest_passed",  # 8d.5 (rows 4 and 5 this session)
        "cage_acceptance_matches",  # 8d.6
        "spec_frozen_if_eval_rollout",  # 8d.8
    }
)

ARMING_RECORDS = {
    "estop_this_session": "S2-01-estop-session",
    "register_readback_this_session": "S7-01-register-readback",
    "deadline_watchdog_this_session": "8e-row4-01-deadline-watchdog",
    "camera_freeze_this_session": "8e-row5-01-camera-freeze",
}


def hw_session_failure(
    hw_session: Mapping[str, object] | None,
    *,
    checkpoint_digest: str,
    task: str,
    ic_id: str,
    supervising_human: str,
    now: datetime | None = None,
) -> str | None:
    """Table 8d guard 2: human authorization must be current and cover this exact slot.
    The schema is G2's existing HW_SESSION contract; no verdict issues authorization."""
    try:
        authorization = HwSession.model_validate_json(canonical_json_bytes(hw_session))
        issued = datetime.fromisoformat(authorization.issued_at)
        expires = datetime.fromisoformat(authorization.expires_at)
        current = now if now is not None else datetime.now(UTC)
        valid = (
            issued <= current < expires
            and authorization.checkpoint_digest == checkpoint_digest
            and authorization.task == task
            and ic_id in authorization.ic_set
            and authorization.supervising_human == supervising_human
        )
    except (TypeError, ValueError):
        valid = False
    return None if valid else "HW_SESSION authorization missing, invalid, expired or out of scope"


def arming_failures(
    *,
    session_dir: Path,
    session_id: str,
    promotion_verdict: str,
    hw_session: Mapping[str, object] | None,
    cage_acceptance_root: Path,
    spec_path: Path,
    spec_sha256: str,
    checkpoint_digest: str,
    task: str,
    ic_id: str,
    supervising_human: str,
    now: datetime | None = None,
) -> list[str]:
    """Appendix Table 8d guards checked before ARMED (guard 4, the enabling input, is enforced
    per tick by GuardedRobot); an empty list means the launcher may arm."""
    failures = []
    if promotion_verdict not in {"PROVEN", "CONDITIONAL"}:
        failures.append(f"promotion verdict {promotion_verdict} not in PROVEN/CONDITIONAL")
    failure = hw_session_failure(
        hw_session,
        checkpoint_digest=checkpoint_digest,
        task=task,
        ic_id=ic_id,
        supervising_human=supervising_human,
        now=now,
    )
    if failure:
        failures.append(failure)
    for guard, criterion in ARMING_RECORDS.items():
        path = exit_record_path(session_dir, criterion)
        if not path.is_file():
            failures.append(f"{guard}: {criterion} missing")
            continue
        record = load_exit_record(path)
        if record.outcome != "PASS" or record.run_id != session_id:
            failures.append(f"{guard}: {criterion} {record.outcome} run {record.run_id}")
    for criterion in COMMISSIONING_RECORDS:
        path = exit_record_path(cage_acceptance_root, criterion)
        if not path.is_file() or load_exit_record(path).outcome != "PASS":
            failures.append(f"commissioning {criterion} not PASS")
    if sha256_hex(Path(spec_path).read_bytes()) != spec_sha256:
        failures.append("ExperimentSpec bytes differ from the frozen digest")
    return failures


@dataclass(frozen=True)
class Outcome:
    order: int
    alias: str
    success: bool
    intervened: bool
    fault: bool
    timed_out: bool

    @property
    def counted_success(self) -> bool:
        return self.success and not (self.intervened or self.fault or self.timed_out)


def stage_summary(outcomes: Sequence[Outcome], n_required: int) -> dict:
    """k/n with the Wilson 95 % interval for one alias in one condition (never a bare rate)."""
    if len(outcomes) != n_required:
        raise ValueError(f"need exactly {n_required} graded rollouts, got {len(outcomes)}")
    k = sum(o.counted_success for o in outcomes)
    low, high = wilson_interval(k, n_required)
    return {
        "k": k,
        "n": n_required,
        "wilson95": [low, high],
        "intervened": sum(o.intervened for o in outcomes),
        "fault_terminated": sum(o.fault for o in outcomes),
        "timed_out": sum(o.timed_out for o in outcomes),
    }
