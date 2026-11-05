# Kedalion Implementation Plan (index)

> **Implementation status — Run 3:** The code blocks of Tasks 5.2, 5.5, 5.10, 6.11
> and every corrected G7 task are superseded by the matching entries in
> [IMPLEMENTATION_NOTES.md](IMPLEMENTATION_NOTES.md). The original code blocks below and
> in the part files remain historical plan text. Tasks 7.49 and 7.50 and the Run 3 review
> items exist only in those implementation notes; use the current owner handoff there.

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build the Kedalion repository's hardware-free evidence, gate, supervisor and simulation foundation, then run the Week-0 procurement and bring-up gate and the Block-1 bring-up of the bimanual SO-ARM101 bench up to a preregistered Stage A evaluation of ACT on Task 1 (n = 30 in-distribution rollouts).

**Architecture:** One Python 3.12 package, `kedalion` (src layout, uv). Its core (evidence, gates, statistics, supervisor logic, simulation) never imports lerobot, pyserial or OpenCV, so CI runs it without torch or hardware. Adapters in `kedalion.hardware`, `kedalion.lerobot_adapters` and `kedalion.bringup` wrap lerobot 0.6.1. A supervisor process owns both follower serial ports and the 30 Hz goal-write path; a separate policy process delivers screened action chunks. Every claim is an evidence bundle (canonical JSON, `SHA256SUMS`, hash chain) judged offline by Gate 1 (episode admission) and Gate 2 (promotion and post-session), and every bundle's trust state carries `deployment_permission = NONE`.

**Tech Stack:** Python 3.12 (uv), pydantic 2, numpy (< 2.3, lerobot's bound), PyYAML, mujoco 3.17.0, pytest, ruff; optional `robot` and `train` extras: lerobot[feetech,core_scripts(,training)]==0.6.1, pyserial, OpenCV (headless); macuvc for UVC control; MicroPython on an RP2040 board for the D-08 heartbeat relay; GitHub Actions (core only).

---

## How to use this plan

- The plan has seven parts, one per group. Execute them in this order: **G1, then G2, then G3 to G6 (any order, each needs G1 and G2), then G7.** Part G7's Week-0 procurement steps (ordering parts, storage, the environment lock) may start as soon as G1 exists; every G7 step that energizes servos waits for the Week-0 gate.
- Every task is a test-first cycle: write the failing test, run it and see the stated failure, implement, run it and see the stated pass, commit. Run commands from the repository root. Stage named paths only.
- Steps marked as hardware procedures cannot run in CI. They write exit records (`exit/<row>.json`) that later steps and the arming guards read; a missing or failed record refuses the step that needs it.
- The design proposal (v0.2) and its technical appendix are the source of every decision and threshold; the plan cites appendix rows and writes `TBD-measure` where a value comes from a measurement.

## STOP gates

- **Outward-facing steps** (G1 Tasks 1.11 to 1.13: create the private GitHub repository, push, flip it public under D-03) each need the owner's explicit go-ahead at the time they run. Never batch them with other steps.
- **Energizing steps** (any command that can apply torque: lerobot `connect()`, calibration, motor setup, teleoperation, recording, rollouts, self-tests, measurement commands) require the Week-0 e-stop evidence, a named supervising human holding the e-stop, and the S2, S4 and S11 preconditions. They never run in CI.
- **Owner steps:** the EEM sign-off before Block 1 (D-05, D-16, D-06), the choice of the four Table 2 range values (Task 7.45), hours per week, and the supervising human and second grader.

## Not in this plan

- Block 2 (Task 2 data ladder rungs 1 and 2, Stage B SmolVLA, Stage C), the full Task 2 fold, and Phase 2 (handheld capture and retargeting): each gets its own plan after Stage A evidence exists.
- The optional DAgger round: fenced off until a wrapper exists (lerobot 0.6.1's DAgger drives the leader arms and uploads to the Hugging Face Hub).
- Generating a PRD from master prompt v1.1: a separate step, run with the technical appendix.
- The local umbrella index of design section 4.7: a local file outside the repository, written by hand from the design; it is never committed.

## Parts and tasks

### [G1. Bootstrap, repository identity and boundary tests](2026-11-04-kedalion-plan-G1.md)

13 tasks, 64 steps.

- Task 1.1: Local repository, license and locked environment
- Task 1.2: The `kedalion` command and its subcommand registrars
- Task 1.3: Public-text rules (claim words, local paths, private names)
- Task 1.4: Scan the working tree and the history; the repository boundary test
- Task 1.5: The core never imports lerobot, serial or cv2
- Task 1.6: README lines 1-2, NOTICE and AGENTS.md
- Task 1.7: CI workflow and the hardware marker
- Task 1.8: ADR-0001 placement, ADR-0002 name, ADR-0003 contracts
- Task 1.9: The redacted public copy of the design
- Task 1.10: Copy this plan into `docs/plans/`
- Task 1.11: Create the private GitHub repository and push
- Task 1.12: Confirm CI is green on the pushed commit
- Task 1.13: D-03 visibility flip

### [G2. Evidence core: canonical JSON, bundles, trust state, verifier](2026-11-04-kedalion-plan-G2.md)

11 tasks, 71 steps.

- Task 2.1: Canonical JSON with Hermes golden vectors
- Task 2.2: Hash-chained JSONL
- Task 2.3: Manifest and SHA256SUMS writers
- Task 2.4: verify_bundle with the mismatch vocabulary
- Task 2.5: seal_bundle (seal → verdict → re-manifest → verify → re-gate)
- Task 2.6: Scope sentence
- Task 2.7: Trust state (Table 8f) with Hermes parity
- Task 2.8: Stdlib-only bundle verifier
- Task 2.9: Hephaestus fixture bundle, verified at manifest level
- Task 2.10: `kedalion verify` CLI
- Task 2.11: CONTRACT_PARITY.md and trust-boundary.md, bound by tests

### [G3. Experiments, statistics and Gate 2](2026-11-04-kedalion-plan-G3.md)

19 tasks, 143 steps.

- Task 3.1: Gate verdict vocabularies and the finding record
- Task 3.2: Wilson interval with the Table 7b vectors
- Task 3.3: Clopper-Pearson interval and the one-sided LCB rules
- Task 3.4: Exact McNemar test
- Task 3.5: A/A noise-floor band
- Task 3.6: Nearest-rank percentile (the named latency method)
- Task 3.7: Gate 2 thresholds file and loader
- Task 3.8: ExperimentSpec model
- Task 3.9: freeze / check_frozen / load_spec
- Task 3.10: A/A floor
- Task 3.11: Gate 2 result, precedence and strict readers
- Task 3.12: Promotion gate and its clean control
- Task 3.13: Promotion planted regressions
- Task 3.14: Post-session gate and its clean control
- Task 3.15: Post-session planted regressions
- Task 3.16: DecisionRecord and the claim sentence
- Task 3.17: `kedalion prereg freeze|check` CLI
- Task 3.18: `kedalion gate promotion|post-session` CLI
- Task 3.19: G3 verification sweep

### [G4. Gate 1: episode QA over the per-tick sidecar](2026-11-04-kedalion-plan-G4.md)

12 tasks, 66 steps.

- Task 4.1: Sidecar schema and canonical sidecar files
- Task 4.2: Gate 1 config from configs/gates/episode_qa.yaml
- Task 4.3: Timing metrics (nearest-rank percentile, intervals, camera age, duplicates)
- Task 4.4: Motion metrics (wrist_roll unwrap, velocity spikes, idle trim, end hold)
- Task 4.5: Verdict assembly with INVALID_EVIDENCE precedence
- Task 4.6: Clean-control episode and pilot-threshold filling
- Task 4.7: evaluate_episode with structural (INVALID_EVIDENCE) checks
- Task 4.8: Camera, loop, bus and encoder checks
- Task 4.9: Motion and action checks
- Task 4.10: Thermal, calibration-hash, photometric-lock and duration checks
- Task 4.11: Planted defects that MUST fail and the clean control that MUST pass
- Task 4.12: Gate records, evaluate_episode_dir and `kedalion qa`

### [G5. Supervisor logic: state machine, limiter, liveness, registers, ports, stop actions](2026-11-04-kedalion-plan-G5.md)

15 tasks, 124 steps.

- Task 5.1: States, events and owners
- Task 5.2: Transition table, guards, latching and the chained transition log
- Task 5.3: Offline verifier for the transition log
- Task 5.4: Config loading rules, limits config and the slew limiter
- Task 5.5: Clamp monitor: soft-clamp warning and saturation
- Task 5.6: Liveness config and monitor (Table 5)
- Task 5.7: Demote liveness reactions through the machine
- Task 5.8: MotorBus protocol and FakeBus
- Task 5.9: Register manifest and read-back diff (Table 2)
- Task 5.10: Guarded bus: Torque_Enable whitelist and the EEPROM window
- Task 5.11: Raw steps to LeRobot units
- Task 5.12: Stop actions HOLD and PARK_THEN_RELEASE
- Task 5.13: USB-serial port binding (Table 1.27)
- Task 5.14: `kedalion ports list|check`
- Task 5.15: Every G5 config number cites its source

### [G6. Simulation: vendored model, cage checker, replay gate](2026-11-04-kedalion-plan-G6.md)

11 tasks, 73 steps.

- Task 6.1: Vendor the Menagerie SO-101 model with SHA-256 checks
- Task 6.2: Load one arm at 1/300 s and fail on any compiler warning
- Task 6.3: Sim config, mass audit and hygiene report
- Task 6.4: Compose two arms without attach-conflict warnings
- Task 6.5: Per-unit LeRobot-degrees to model joint map
- Task 6.6: S9 cage checker with a graded OK / SLOW / HOLD response
- Task 6.7: Deterministic replay gate over a recorded joint series
- Task 6.8: Episode summary and the Table 9 claim sentence
- Task 6.9: `kedalion cage hygiene` and `kedalion cage replay`
- Task 6.10: Sim suite, lint and import-boundary check
- Task 6.11: Public replay setup for other groups (`build_replay`)

### [G7. Week-0 gate and Block-1 bring-up](2026-11-04-kedalion-plan-G7.md)

48 tasks, 607 steps.

- Task 7.1: ExitRecord schema, derived outcome and writer
- Task 7.2: Seal a measurement directory and bind a record to it
- Task 7.3: Week-0 gate checklist and the energize precondition
- Task 7.4: `kedalion exit record|seal|status|energize-check`
- Task 7.5: Week-0 settings and nearest-rank timing statistics
- Task 7.6: D-18 storage check and the codec freeze
- Task 7.7: macOS prerequisites probe
- Task 7.8: D-05 camera receipt test and exposure read-back
- Task 7.9: Parse `ioreg -p IOUSB` into a USB port map
- Task 7.10: Port identities, rig description and binding
- Task 7.11: `kedalion ports map|bind` (rows 10 and 11)
- Task 7.12: E-stop trace analysis (S1/S2)
- Task 7.13: Firmware census, bus benchmark and soak checks
- Task 7.14: MotorBus adapter over lerobot's FeetechMotorsBus
- Task 7.15: Week-0 hardware captures: e-stop, firmware, bus benchmark, soak
- Task 7.16: Table 4c training-log parser
- Task 7.17: Week-0 protocol document and gate close
- Task 7.18: Block-1 settings and FK cage acceptance
- Task 7.19: Calibration SOP helpers
- Task 7.20: Register commissioning over MotorBus
- Task 7.21: Block-1 hardware commands: calibrate, snapshot, commission, read back
- Task 7.22: Sidecar robot wrapper (one tick per send_action)
- Task 7.23: Guarded robot: slew clamp, cage response, enabling input, HOLD latch, supervisor
- Task 7.24: Gate 1 at record time: sidecar lifecycle and admission ledger
- Task 7.25: SHADOW mode: divergence report and the shadow tap
- Task 7.26: Command lines for lerobot-train and the rollout driver
- Task 7.27: Supervised teleop record driver (and SHADOW) over lerobot 0.6.1
- Task 7.28: Table 4c measurement: two identical training runs
- Task 7.29: ACT chunk inference timing (Table 4c item 5)
- Task 7.30: Blinded schedule, ARMED guards and the k/n summary
- Task 7.31: Blinded evaluation launcher CLI
- Task 7.32: The policy process and the actuation clock
- Task 7.33: Chunk queue, screening and the policy feed
- Task 7.34: Rollout driver on the decoupled policy process, and the commissioning self-tests
- Task 7.35: Promotion bundle producer (Gate 2 input from SHADOW, envelope checks and injections)
- Task 7.36: EVAL_ROLLOUT bundle producer and the launcher's per-rollout records
- Task 7.37: A/A pilot and Stage A at n = 30 ID
- Task 7.38: Freeze measured values into config: bound evidence, version bump, log
- Task 7.39: Gate 1 pilot thresholds: false-reject rate, then a new `qa_gate_version`
- Task 7.40: Per-mode `Torque_Limit` and `Goal_Velocity`: hold load, tip force, freeze
- Task 7.41: Rest pose and PARK thresholds at the rest fixture
- Task 7.42: Class C pinch / stall latch and the gripper grasp current
- Task 7.43: Table 8e rows 2, 3 and 5: injection logs derived from the session sidecar
- Task 7.44: Reference firmware of the e-stop MCU and the D-08 relay bench (Week-0 rows 18 and 19)
- Task 7.45: The owner's choice of the Table 2 range values (open item 26)
- Task 7.46: Table 8a S9 gripper-vs-gripper threshold: measured on the accepted demos, then frozen (open item 34)
- Task 7.47: Table 8e row 3: the out-of-cage chunk probe in the policy process (open item 29)
- Task 7.48: The D-08 heartbeat for the measuring commands that enable torque (open item 30)

Total: 129 tasks, 1148 steps.

## How this plan was checked

The plan was executed literally, in order, by a harness in a fresh repository with no stubs: every code step of G1 to G7 except the three outward-facing STOP tasks (1.11 to 1.13), the owner-input step of Task 1.3, and 28 G7 hardware procedure blocks. Those procedure blocks cannot run without the rig; their code was compiled, linted and import-checked against lerobot 0.6.1 in a separate environment, with no port opened and no servo powered.

- Full suite on the built repository: `888 passed, 2 deselected` (the two deselected tests are hardware-marked).
- `ruff check` and `ruff format --check` clean; public-text scan clean (only deliberate, marked test strings and the owner's GitHub URLs).
- The build ends with 222 commits and a clean working tree.

Reviews before this version: an integration pass that resolved cross-part conflicts, then independent reviews for design and safety fidelity, for LeRobot 0.6.1 API use against the v0.6.1 source, and for plan format and executability, followed by four rounds of gap closing, each adversarially reviewed and rebuilt. Every review issue was checked against its evidence before it was applied. The walk from Week 0 to Stage A has a producing task for every refusal on the path; the only steps without one are the owner's own decisions listed under STOP gates.

What this check does not cover: nothing has run on hardware. Every hardware procedure, every rig measurement and every `TBD-measure` value is still ahead.

## Open items carried by the plan

**Owner decisions still to make**

- The EEM sign-off before Block 1 (camera, fingers and jaw, pose source) and the four Table 2 range values (Task 7.45).
- Hours per week, and who the supervising human and the second grader are.
- How a passed Table 8e row is superseded after a change of calibration, EEPROM manifest, firmware, supply, lerobot version, inference backend or policy class (a passed exit record is final today).

**Settled only on the rig (`TBD-measure` or unverified until the hardware exists)**

- Camera behaviour under macuvc while lerobot streams, each unit's name and serial, and the grey-card position.
- The heartbeat relay board: MicroPython serial behaviour on the RP2040, reset behaviour of the relay input, and the lack of a hardware watchdog (the supervising human's e-stop covers a firmware hang).
- Control-loop timing with the real policy: chunk screening time, the time-constraint thread's computation budget, and the cost of sending observations to the policy process.
- The pinch latch's reaction time at the 1 Hz telemetry rate versus polling every tick, and whether the grasp capture represents teleoperated grasps.
- The measurement assumptions behind the hold load, still steps and the Gate 1 pilot's false-reject rate.
- The meaning of `Present_Current` bit 15, whether exclusive-open is enforced on the follower serial ports, and whether the 0.3 / 0.7 chunk blend suits ACT at 25 actions.

**Accepted limits, by design**

- A partial bus loss and a power cut look alike to lerobot, so read failures go to HOLD and then FAULT_LATCHED; only the S1 monitoring contact enters E_STOP_ACTIVE.
- `lerobot-calibrate` holds the serial port, so it runs without the heartbeat; the supervising human's e-stop is its backstop.
- A hang inside a deliberate pause (an operator prompt, saving an episode) keeps the heartbeat alive; the e-stop is the backstop.
- Any SHADOW divergence caps the promotion verdict at CONDITIONAL until the divergence limit is measured.
- The gripper-to-gripper threshold uses the minimum over accepted demonstrations, as Table 8a S9 states, so one close demonstration sets it.
- Two self-test loops wait on the stub policy without a time bound; Ctrl-C and the e-stop end them.
- Three code blocks stay above 150 lines because each is a single function or class that only the rig exercises.

