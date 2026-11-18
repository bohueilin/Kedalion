# ADR-0005: MuJoCo engine pin for Block 1

Status: accepted
Date: 2026-11-17
Decision: owner decision D-R (basis: the owner's sim-only MuJoCo 4.0 review, 2026-11-10)

## Context

Every Block 1 sim output, including the joint-map fit, is computed by MuJoCo, and appendix
Table 9 requires every sim output to record the MuJoCo version. The lock in force pins
`mujoco==3.17.0`. Handoff step 2 (`docs/plans/IMPLEMENTATION_NOTES.md`, "Owner procedures
in dependency order") seals `uv.lock` into `week0-04-env-lock`, and a PASS is final. The
owner's sim-only MuJoCo 4.0 review compared 3.17.0 with 4.0.0 on this repository's code
paths outside this repository; its findings were not checked in this repository, and no
other MuJoCo version is installed here.

## Decision

Keep `mujoco==3.17.0` for handoff steps 1–44 (`docs/plans/IMPLEMENTATION_NOTES.md`,
"Owner procedures in dependency order"). D-R's four points:

- Basis: the owner's sim-only MuJoCo 4.0 review. On its batteries, no cage, contact, replay
  or joint-map decision changed outside measured bands of at most 5.1e-16 m around cage
  thresholds and 1.8e-14 m around contact onset; inside those bands, some cage and contact
  decisions did change. No planned item needs 4.0.
- Engines change only between evidence epochs, never inside one. Handoff step 2 seals
  `uv.lock` into `week0-04-env-lock`, and a PASS is final.
- The next candidate is an exact `mujoco-core==4.0.x` pin after handoff step 44. It gets its
  own owner-approved, hardware-free run with an engine witness. Never pin the `mujoco` meta
  package: according to the owner's sim-only MuJoCo 4.0 review, starting with 4.0.0 `mujoco`
  is a meta package that installs `mujoco-core` plus `mujoco-studio`, glfw and pyopengl,
  while `mujoco-core` needs only numpy.
- The engine is recorded beside the joint-map binding, never inside it: the `engine` field
  of `joint_map.json` and `joint_map_refusal.json` sits beside `binding`. After an engine
  change, sealed joint-map samples are re-fitted without hardware; the unit is not
  re-measured.

## Consequences

- One installed distribution provides `import mujoco`.
- Code reads the engine version from `mujoco.__version__`, never
  `importlib.metadata.version("mujoco")`: the owner's sim-only MuJoCo 4.0 review found that
  the latter raises `PackageNotFoundError` under the 4.0 `mujoco-core` distribution.
- Exact re-derivation of the gripper-gap freeze compares the recorded engine with the
  replay environment. A record that predates engine capture can still be read, but needs
  a new measurement from its source sidecars for an exact-engine freeze.
  `unit_binding` and `require_identified_unit` preserve the physical unit observation
  across engine changes.
- Any move to an exact `mujoco-core==4.0.x` pin happens only after handoff step 44, in its
  own owner-approved, hardware-free run with an engine witness. The witness runs seeded,
  corner, edge and near-threshold poses, the planted joint-map fixtures and every sealed
  joint-map sample set on both engines, and compares discrete outcomes, never message text.
- After the lock change, delete every venv and rebuild it with `uv sync --locked` before any
  `uv run`, using the `--extra` flags that venv uses (`.venv` with the extras it was last
  synced with; `sandbox/robot-venv` with `UV_PROJECT_ENVIRONMENT=sandbox/robot-venv` and
  `--extra robot`). The owner's sim-only MuJoCo 4.0 review found that a `uv run` before that
  sync leaves `import mujoco` broken, and a later exact sync does not repair it.
- The owner's sim-only MuJoCo 4.0 review also reports a 4.0.0 regression in the sparse
  Cholesky factor used by the Newton solver (MuJoCo issue 3767), off this repository's path,
  so an upgrade now would probably mean two engine changes.
