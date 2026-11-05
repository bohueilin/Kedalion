Kedalion is a personal lab for bimanual imitation learning on two SO-ARM101 leader-follower pairs, where every result must pass a gate and carry a hash-chained evidence bundle. Kedalion, the forge-hand Hephaestus lent to the blinded Orion; Kedalion rode on the giant's shoulders and guided him toward the sunrise: a sighted guide steering a strong body that cannot see.\
Evidence-ladder rung: sim-only; no powered hardware run yet (2026-11-04).

**Model proposes. Environment verifies. Gate decides. Trace proves. Capability is not permission.**

## Scope

Personal lab, supervised, tabletop only, deployment permission NONE; every result is bounded to this rig and this protocol. The lab studies leader-follower teleoperation with action chunking (ALOHA/ACT lineage) and, in a later phase, UMI-style handheld capture.

The evidence ladder has four rungs: sim-only; sim + domain randomization; sim validated against real data; hardware-validated (lab, supervised). Line 2 names a higher rung only after that rung's gate has passed.

## Trust state carried by every evidence bundle

| Dimension | Values |
|---|---|
| gate_verdict | PROVEN / NOT_PROVEN / CONDITIONAL / INVALID_EVIDENCE |
| evidence_integrity | INTERNALLY_CONSISTENT / INVALID_EVIDENCE / UNVERIFIED |
| authenticity | NOT_AUTHENTICATED |
| authorization | NOT_ISSUED / HW_SESSION (issued by a human for one session; never derived from a verdict) |
| deployment_permission | NONE |
| scope | SIMULATION_ONLY / HW_LAB_SUPERVISED |
| authoritative_status | NOT_DEFINED |

## What is not claimed

- No powered hardware run has produced evidence in this repository yet.
- Nothing here is a safety claim; each safeguard is as good as the test it passed on the day.
- Bundles are tamper-evident by local SHA-256 chaining, not independently authenticated.
- No simulation number enters an evaluation table; simulation results are labeled sim-only.
- Every success rate carries its denominator k/n, its condition and its interval.
- The name is not unique: a GitHub search on 2026-11-03 found small repositories named kedalion, including robotic-control projects.

## Working on it

```sh
uv sync
uv run pytest -m "not hardware and not mps and not slow"
uv run ruff check
uv run ruff format --check
```

`AGENTS.md` lists the rules for every contributor. The approved design is `docs/plans/2026-11-03-manipulation-lab-design.md`; decisions are in `docs/decisions/`.
