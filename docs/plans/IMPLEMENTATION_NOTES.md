Next: owner handoff step 1 — confirm the D-18 archive SSD mount and identify the separate local backup destination, then preserve the completed backup and verified restore (one SSD reported) (read docs/plans/CURRENT_STATE.md for F-02/03/04/07, D-G, D-15, D-T and D-U). Owner procedures start at handoff step 1. STOPs: D-G and AUTONOMOUS-profile tracking sampling, speed/PARK limits, missing joint-map measurements, EEM sign-off, Table 2 choices and physical acceptance.

# Implementation notes

## Progress

- G1 Task 1.1 complete: commit `5b32476`; expected version-test failure observed,
  then 1 passed; lint passed; 2 files already formatted. Environment matched the plan:
  uv 0.9.26, CPython 3.12.12, 123 resolved packages and 22 installed packages;
  optional robot dependencies absent. License digest matched.
- G1 Task 1.2 complete: commit `f7c2222`; expected CLI import error observed,
  then 3 passed; version and usage exit code matched; lint passed;
  4 files already formatted. Full suite at this commit: 4 passed in 0.01s.
- G1 Task 1.3: expected collection import error observed before implementation.
  Owner supplied the six private names on 2026-11-04; their sorted lowercase SHA-256
  digests exactly matched all six constants. The hash command ran in a non-login
  shell; no names were written to any file. Then 45 passed; lint and format passed.

- G1 Task 1.4: expected six missing-attribute failures and boundary import error
  observed; implementation passed 7 tests; planted text violation was detected.

- G1 Task 1.5: 4 passed, then the planted import produced the expected 2 failures
  and 2 passes; removing the probe restored 4 passed. Lint and format passed.

- G1 Task 1.6: expected 3 missing-file failures and 1 pass observed; adding the
  prescribed repository surface yielded 9 boundary tests passed.

- G1 Task 1.7: expected 3 missing-workflow failures and 3 passes observed, then
  6 passed. Local CI commands resolved 123 packages, audited 22 packages, passed
  lint and format (14 files including this record), and yielded 70 passed in 0.36s.

- G1 Task 1.8: expected 3 missing-ADR failures observed, then 18 boundary tests
  passed; public text: 0 problem(s).

- G1 Task 1.9: expected 3 missing-design failures observed. Source and output
  digests matched their pins; 21 boundary tests passed; public text: 0 problem(s).
  Full word diff reviewed: 37 insertions and 41 deletions, with only prescribed
  redactions. The redaction script remains ignored.

- G1 Task 1.10: copied the index and seven parts; 21 boundary tests passed;
  public text: 0 problem(s). Local implementation Tasks 1.1–1.10 are complete.
  Refresh Task 1.11 Step 1 read-only checks before the separately authorized action.

## Plan corrections

- G1 Task 1.3 Step 5: the plan expected 6 files already formatted; actual output
  was 7. A verbose formatter run identified this requested progress document as the
  additional file. Retain the document and include it in named-path staging; do not
  change formatter configuration or tests. Later formatter file counts also include
  this additional Markdown file.

- G1 Task 1.4 Step 5: omit `rmdir docs` after removing the planted probe because
  this required progress document already occupies `docs/plans/`. Preserve it; the
  probe alone is removed. This changes only empty-directory cleanup.

- G1 Task 1.9: the redaction inventory omitted original line 78 although the
  prescribed script and pinned output both change its workstation wording. Added
  78 to the matching inventory row in the source plan; Task 1.10 carries that same
  correction into the repository copy. No script, design output or digest changed.
- G1 Task 1.9 Step 6: the tracked notes make `git status --short` show the full new
  design path instead of an untracked parent directory; the only new files remain
  the design copy and its boundary test. Task 1.10 directory listings also include
  the requested notes file.

## Owner decisions for the local continuation (2026-11-05)

- G1 Tasks 1.11–1.13: owner steps, not executed. The owner declined all GitHub
  creation, remote configuration, pushes and visibility changes for this run.
  These steps do not block G2–G7. Run the CI workflow commands locally.
- G2 Task 2.9: the owner authorized copying the archived fixture and provenance
  under Apache-2.0. Read its source only through git archive; modify no neighbour.
- G7 Task 7.17 Step 5 and Task 7.45 Step 12: owner procedures for later execution.
  Implement code/tests and list exact commands as ready for the owner, not executed.
- All hardware procedures remain unexecuted. Optional robot imports may be checked
  in a separate environment; installation failure is recorded and does not block
  the core implementation. No remote or Hub uploads are authorized.

## Original STOP gates (historical G1 checkpoint; superseded where stated above)

- G1 Tasks 1.11–1.13 require separate explicit authorization; no outward step ran.
- G2 Task 2.9 requires fixture redistribution permission before committing its copy.
- G7 Task 7.17 Step 5 requires EEM sign-off; Task 7.45 requires four owner values.
- No hardware procedure, robot connection or upload has run. Keep hardware procedures
  for the owner and retain HF_HUB_OFFLINE=1.
- No neighbouring repository was modified. The proposal G1 plan received only the
  documented inventory correction. G1 outward Tasks 1.11–1.13 remain pending; G2–G7
  have not started. The final local four-check sweep is reported in chat at this STOP.

## G2 progress

- Task 2.1: expected 2 collection errors observed; 34 passed; lint passed; 8 files already formatted.
- Task 2.2: expected missing-trace-module error observed; 12 passed; lint and format passed.
- Task 2.3: expected missing-bundle-module error observed; 7 passed, including both checksum tools; lint and format passed.
- Task 2.4: expected missing-verify_bundle import error observed; 27 passed; lint and format passed.
- Task 2.5: expected missing-SealError import error observed; 32 passed; lint and format passed.
- Task 2.6: expected missing-scope-module error observed; 3 passed; lint and format passed.
- Task 2.7: expected 2 missing-trust-module collection errors observed; 14 passed; lint and format passed.
- Task 2.8 Steps 1–5: expected 1 failure and 1 error observed; 2 passed; lint and format passed.
- Task 2.8 Steps 6–10: expected 14 failures and 2 passes observed; then 16 passed; lint and format passed.
- Task 2.9: expected 5 failures on the absent fixture observed; copied the pinned
  tree through git archive, 12 files; 5 passed; standalone verifier reported
  INTERNALLY_CONSISTENT with no mismatches. Owner permission dated 2026-11-05 is
  quoted in ADR-0003 before the fixture commit.
- Task 2.9 Step 3 adjustment: the plan includes a git cat-file precheck and clone
  fallback. The owner restricted source reads to git archive and prohibited other
  repositories, so used the existing sibling and git archive directly with pipeline
  error propagation. No clone, other source read, source write or remote was used.
- Task 2.10: expected 3 CLI failures observed; 3 passed; lint and format passed; installed CLI rejected the foreign manifest with the expected exit 1 and report.
- Task 2.11: expected missing-document collection error observed; 3 passed; evidence sweep 122 passed; lint passed; 33 files already formatted. All G2 tasks complete.

G2 part checks: 198 passed in 1.12s; All checks passed!; 54 files already formatted;
public text: 0 problem(s).

## G3 progress

- Task 3.1: expected missing-gates-module error observed; 8 passed; lint and format passed.
- Task 3.2: expected missing-stats-module error observed; 16 passed; lint and format passed.
- Task 3.3: expected missing-clopper_pearson import error observed; 12 passed; lint and format passed.
- Task 3.4: expected missing-mcnemar_exact_p import error observed; 6 passed; lint and format passed.
- Task 3.5: expected missing-aa_band import error observed; 8 passed; lint and format passed.
- Task 3.6: expected missing-percentile_nearest_rank import error observed; 8 passed; lint and format passed.
- Task 3.7: expected missing-thresholds-module error observed; 4 passed; lint and format passed.
- Task 3.8: expected missing-experiments-package error observed; 14 passed; lint and format passed.
- Task 3.9: expected missing-FrozenSpecMismatch import error observed; 8 passed; lint and format passed.
- Task 3.10: expected missing-aa-module error observed; 4 passed; lint and format passed.
- Task 3.11 Steps 1–5: expected missing-common-module error observed; 4 passed; lint and format passed.
- Task 3.11 Steps 6–10: expected missing-read_jsonl import error observed; 8 passed; lint and format passed.
- Task 3.11 Steps 11–15: expected missing-run_gate import error observed; 12 passed; lint and format passed.
- Task 3.12 Steps 1–5: expected missing-fixture-module error observed; 1 passed; lint and format passed.
- Task 3.12 Steps 6–10: expected missing-promotion-module error observed; 2 passed; lint and format passed.
- Task 3.12 Steps 11–15: expected missing-_envelope import error observed; 3 passed; lint and format passed.
- Task 3.12 Steps 16–20: expected missing-_injections import error observed; 4 passed; lint and format passed.
- Task 3.12 Steps 21–25: expected missing-evaluate_promotion import error observed; 7 passed; lint and format passed.
- Task 3.13: expected missing-PROMOTION_PLANTED import error observed; 18 passed; lint and format passed.
- Task 3.14 Steps 1–5: expected missing-post_session_content import error observed; 1 passed; lint and format passed.
- Task 3.14 Steps 6–10: expected missing-post-session-module error observed; 2 passed; lint and format passed.
- Task 3.14 Steps 11–15: expected missing-_check_bindings import error observed; 3 passed; lint and format passed.
- Task 3.14 Steps 16–20: expected missing-_aa_floor import error observed; 4 passed; lint and format passed.
- Task 3.14 Steps 21–25: expected missing-evaluate_post_session import error observed; 7 passed; lint and format passed.
- Task 3.15: expected missing-POST_SESSION_PLANTED import error observed; 22 passed; lint and format passed.
- Task 3.16: expected missing-decision-module error observed; 7 passed; lint and format passed.
- Task 3.17: expected 4 unknown-prereg-command failures observed; 4 passed; lint and format passed.
- Task 3.18: expected 6 unknown-gate-command failures observed; 6 passed; lint and format passed.

- Task 3.19: G3 sweep 171 passed; lint passed; 33 files already formatted; 22 boundary tests passed.

G3 part checks: 369 passed in 2.08s; All checks passed!; 86 files already formatted;
public text: 0 problem(s).

## G4 progress
- Task 4.1: expected missing-episode_qa import error observed; 7 passed; lint passed; 40 files already formatted.
- Task 4.2: expected missing-EpisodeQAConfig import error observed; 4 passed; lint passed; 41 files already formatted.
- Task 4.3: expected missing-qa_metrics import error observed; 4 passed; lint passed; 43 files already formatted.
- Task 4.4: expected missing-WRAP_PERIOD_DEG import error observed; 8 passed; lint passed; 44 files already formatted.
- Task 4.5: shared vocabulary present; expected missing-Gate1Result import error observed; 7 passed; lint passed; 45 files already formatted.
- Task 4.6: expected missing-fill_pilot_thresholds import error observed; 3 passed, including pinned fixture digests; lint passed; 47 files already formatted.
- Task 4.7: expected missing-evaluate_episode import error observed; 7 passed; lint passed; 48 files already formatted.
- Task 4.8: expected 11 failures observed; 11 passed; Gate 1 sweep 52 passed; lint passed; 49 files already formatted.
- Task 4.9: expected 10 failures observed; 10 passed; Gate 1 sweep 62 passed; lint passed; 50 files already formatted.
- Task 4.10: expected 11 failures observed; 11 passed; Gate 1 sweep 73 passed; lint passed; 51 files already formatted.
- Task 4.11: expected missing-PLANTED import error observed; 6 passed; lint passed; 52 files already formatted.
- Task 4.12: expected missing-evaluate_episode_dir import error observed; help output matched; 4 passed; Gate 1 sweep 83 passed; lint passed; 55 files already formatted. Fixture CLI output matched every verdict and exit=1.

G4 part checks: 451 passed in 2.64s; All checks passed!; 102 files already formatted;
public text: 0 problem(s).

## G5 progress
- Task 5.1: expected missing-safety-package error observed; 8 passed; lint passed; 3 files already formatted.
- Task 5.2 Steps 1–6: expected missing-machine-module error observed; original
  transition tests 8 passed. Added the every-READY-entry invariant; it and the
  strengthened guard-parity check failed on END_SESSION, then 9 passed after the
  correction; lint and format passed; full suite 468 passed in 2.48s.
- Task 5.2 correction: the plan omitted READY_GUARDS on END_SESSION from
  TELEOP_RECORD and SHADOW, and its parity test expected those edges unguarded.
  Design 3.10 S7 and appendix Tables 2 and 8c require checks at every READY entry.
  Added the existing guard set to both edges and strengthened parity/invariant
  tests; preserve the verbatim diagram fixture and every edge target. The later
  round-trip test must supply ALL_READY, with refusal tests for missing guards.
  This adds one transition test and two machine cases to the plan counts; callers
  ending a session must supply current guard results.
- Task 5.2 Steps 7–11: expected missing-GuardFailed import error observed; 10 passed (plan 8 plus 2 corrected END_SESSION cases); lint and format passed.
- Task 5.2 Steps 12–16: expected two release-latch failures observed; then 15 passed (the plan's 13 plus two READY-entry correction cases); lint and format passed.
- Task 5.2 Steps 17–21: expected two log-file failures observed; then 18 passed (the plan's 16 plus two READY-entry correction cases); lint and format passed.
- Task 5.3: expected missing-module collection error observed; then 6 passed; lint and format passed.
- Task 5.4: expected config and limiter collection errors observed in their separate cycles; config first passed 3 tests, then both passed 18; lint and format passed.
- Task 5.5: expected missing-module collection error observed; then 7 passed; lint and format passed.
- Task 5.6: expected missing-module collection error observed; then 16 passed; lint and format passed.
- Task 5.7: expected missing-module collection error observed; then 6 passed; lint and format passed.
- Task 5.8: expected missing-package collection error observed; then 6 passed; lint and format passed.
- Task 5.9 Steps 1–5: expected missing-module collection error observed; then 2 passed; lint and format passed.
- Task 5.9 Steps 6–10: expected missing-load_write_policy collection error observed; then 8 passed; lint and format passed.
- Task 5.9 Steps 11–15: expected missing-Mismatch collection error observed; then 12 passed; lint and format passed.
- Task 5.10: planned missing-module failure observed, then original 10 tests passed.
  Correction: Step 3 used a global commissioning flag and checked Torque_Enable and
  Lock only at context entry. Table 2 requires torque off and Lock 0 for every
  EEPROM write. Bound permission to the named commissioning motors and rechecked
  both registers on every write target. Three new fake-bus cases first failed
  (3 failed, 10 passed), then all 13 passed; lint and format passed. No existing
  assertion or threshold changed; no hardware was accessed.
- Task 5.11: expected missing-module collection error observed; then 8 passed; lint and format passed.
- Task 5.12: expected missing-module collection error observed; then 7 passed; lint and format passed.
- Task 5.13: expected missing-module collection error observed; then 10 passed; lint and format passed.
- Task 5.14: expected missing-module error, then dispatch failure (1 failed, 5 passed) observed; registered command yielded 6 passed. With pyserial confirmed absent, installed entry point returned the exact install hint and exit 2 without device access; lint and format passed.
- Task 5.15: initial 6 passed; removing the line-25 citation produced the exact 1 failed, 5 passed, then restoration returned 6 passed. Whole G5 group: 156 passed (planned 150 plus six correction cases from Tasks 5.2 and 5.10); lint and format passed.

## G5 part checks

- Full suite: 607 passed in 2.67s. Ruff check: All checks passed!
  Ruff format: 136 files already formatted. Public-text scan: 0 problem(s).
  G5 is complete; hardware remains unexecuted.

## G6 progress

- Task 6.1: expected tool failures (2 failed), then 2 passed; expected missing-tree
  failures (4 failed), fetched all 22 files with pinned digests unchanged, then
  4 passed. Fetch output: verified and wrote 22 files.
- Task 6.2: expected missing-package collection error observed; then 4 passed, including the compiler-warning refusal and pinned timestep.
- Task 6.3: expected missing-module collection error observed; then 4 passed. Physical mass and placement inputs remain TBD-measure.
- Task 6.4: expected missing-bimanual_model collection error observed; then 6 passed, including one simulated second with zero runtime warnings.
- Task 6.5: expected missing-BodyJointMap collection error observed; then 7 passed. Committed maps retain the explicit identity-assumption status.
- Task 6.6: expected missing-cage-module collection error observed; then 9 passed, including graded responses and refusal to use an unmeasured gripper-gap exception.
- Task 6.7 Steps 1–5: expected missing-module collection error observed; then 4 passed; lint and format passed.
- Task 6.7 Steps 6–10: expected missing-replay_episode collection error observed; then 10 passed; lint and format passed.
- Task 6.8: expected missing-claim_sentence collection error observed; then 2 passed.
- Task 6.9 Steps 1–5: expected cage dispatch failure observed; then 1 passed; lint and format passed.
- Task 6.9 Steps 6–10: expected replay dispatch failures observed (4 failed, 1 passed); then 5 passed; lint and format passed.
- Task 6.10: 53 passed in 0.48s; lint passed; 18 files already formatted;
  forbidden imports: []; installed hygiene command exited 0 with the pinned XML
  hash, MuJoCo 3.17.0, implicitfast, 1/300 s, zero contacts and unmeasured scale masses.
- Task 6.11: planned missing-module error observed; then 2 setup tests passed and
  7 setup/CLI tests passed after routing, with lint and format passing.
  Correction: Step 3 omitted the actual model XML hash from ReplaySetup.inputs.
  Table 9 Determinism and evidence requires the XML SHA-256. Added that field,
  retained every existing expected field, and added an XML-change regression.
  Before the correction: 2 failed, 1 passed; afterward: 8 setup/CLI tests passed
  (planned 7 plus one regression), with lint and format passing.

## G6 part checks

- Full suite: 663 passed in 3.59s. Ruff check: All checks passed!
  Ruff format: 159 files already formatted. Public-text scan: 0 problem(s).
  G6 is complete; outputs remain sim-only.

## G7 progress

- Task 7.1: expected missing-module collection error observed; then 7 passed;
  lint and format passed.
- Task 7.2: expected missing-package collection error observed; then 4 passed with the real stdlib verifier; lint and format passed.
- Task 7.3: expected missing-module collection error observed; then 5 passed; lint and format passed.
- Task 7.4 Steps 1–5: expected missing-exit_cli collection error observed; then 4 passed; lint and format passed.
- Task 7.4 Steps 6–10: expected seal dispatch failure observed (1 failed, 4 passed); then 5 passed; lint and format passed.
- Task 7.4 Steps 11–15: expected status dispatch failure observed (1 failed, 5 passed); then 6 passed; lint and format passed.
- Task 7.5: expected missing-config-module collection error observed; then 4 passed; lint and format passed.
- Task 7.6 code: expected two collection errors observed; then 5 passed;
  lint and format passed. Steps 6 and 7 are ready for the owner, not executed:
  storage requires the mounted SSD and completed backup; codec measurement opens
  cameras and needs measured bytes before freezing. No archive, measurement record
  or codec freeze was fabricated; recording.yaml remains frozen: false.
- Task 7.7 code: expected missing-adapter-package collection error observed;
  then 1 passed with the probe patched; lint and format passed. Steps 6 and 7
  are ready for the owner, not executed: the environment evidence belongs in the
  SSD archive established by Task 7.6, and the prerequisites procedure opens a
  camera and requests permissions for the owner's Terminal app.
- Task 7.8: planned compile/lint/format checks passed and 22 boundary tests passed.
  Correction: Step 1 allowed a short capture or an incorrect/unknown negotiated
  FOURCC to reach PASS. D-05 requires the configured negotiated format and the
  configured receipt sample count. Added a pre-statistics refusal for incomplete
  captures or format mismatch and a fake-capture regression file covering empty,
  single-frame, short, wrong-format, unknown-format and complete captures.
  The new cases first produced 5 failed, 1 passed; after correction, 6 passed.
  Compile, lint, format and all 22 boundary tests passed. No camera library or
  device was used by these tests. Step 4 is ready for the owner, not executed.
- Task 7.9: expected missing-module collection error observed; then 3 passed against the illustrative USB fixture; lint and format passed. No system USB query ran.

- Task 7.10: expected missing-module error observed; then the planned 3 tests passed.
  Correction: Step 1 set follower_disable_torque_on_disconnect to true, contrary
  to appendix Table 2 addr 40 and Table 8c TELEOP_RECORD (D-08). Added a config
  regression that first failed (1 failed, 3 passed), then changed the flag to false
  and updated its citation comment. All 4 tests, lint and format passed. Explicit
  release remains owned by the supervisor; no device enumeration or connection ran.


- Task 7.11: expected ports_cli import error observed; then 9 passed; lint and
  format passed. Hardware test collection with the not-hardware selection
  produced 1 deselected and exit code 5 as planned. Step 6 is ready for the owner,
  not executed: no adapter was queried or bound, and no hardware test ran.


- Task 7.12: expected missing-module error observed; planned 5 tests then passed.
  Correction: Step 3 measured from the last successful read, which is a lower
  bound and cannot establish Table 8a S2's 100 ms maximum. Measure through the
  first failed read's completion, including its timeout. Strengthened the two
  original latency assertions from 59/179 ms to 61/181 ms and added delayed-poll
  and long-read regressions. Before correction: 4 failed, 3 passed; afterward:
  7 passed, lint and format passed. No threshold or assertion was removed.


- Task 7.13: expected missing-module error observed; then 5 passed; lint and format passed. Checks used synthetic observations only.

- Task 7.14: expected missing-module error observed; then 3 fake-bus tests passed; lint and format passed. No serial device was opened.

- Task 7.15 Steps 1–3: shared module compile, lint and format passed.

- Task 7.15 Steps 4–6: planned compile, lint and format passed.
  Correction: the planned ConnectionError branch treated any group-read failure
  as proof all follower motors were unreadable. The pinned SDK stops at the first
  missing ID and discards other replies while awaiting it, so Table 8a S2 requires
  additional evidence. One non-retried group read now records requested IDs,
  communication result and total received bytes; only a receive timeout with zero
  bytes means all absent. Partial/corrupt/transmit-failure observations are
  inconclusive and the analyzer refuses them as darkness or revival-free evidence.
  Serial exceptions abort without evidence. Two analyzer regressions first failed;
  six capture tests first failed on the missing helper. After correction all
  15 focused tests passed, plus compile, lint and format (4 files).
- Optional robot environment: installed separately in the ignored sandbox with
  the locked robot extra (93 packages). LeRobot 0.6.1 and torch 2.11.0 confirmed;
  feetech_bus and week0_hw imports passed with HF_HUB_OFFLINE=1. The core environment
  remains separate. No hardware connection or enumeration was performed.


- Task 7.15 Steps 7–9: firmware and bus benchmark captures compile, lint and format passed; commands were not executed.

- Task 7.15 Steps 10–12: soak and velocity-unit captures compile, lint and format passed; commands were not executed.

- Task 7.15 Steps 13–15: command-line entry point compile, lint and format passed; no capture was executed.

- Task 7.15 Steps 16–18: hardware handshake test lint and format passed;
  boundary suite: 22 passed in 1.09s. Hardware exclusion produced 1 deselected
  and exit code 5 as planned. Steps 19–21 are ready for the owner, not executed:
  e-stop circuit, powered handshake, firmware census, bus benchmark, soak and
  velocity-unit capture require the physical rig and supervising human.


- Task 7.16: expected missing-module error observed; then 4 fixture-based tests passed; lint and format passed.

- Task 7.17: 22 boundary tests passed in 0.97s.
  Correction: the protocol's row-13 description repeated the last-good-read
  latency error. Updated it to the first proven all-unreadable read completion,
  matching the Table 8a S2 corrections in Tasks 7.12 and 7.15.
  Steps 4 and 5 are ready for the owner, not executed: procurement/gate records
  require actual evidence, and the EEM freeze requires the owner's sign-off.
  These procedures do not block subsequent local code under the continuation decision.


- Task 7.18: expected 2 collection errors observed; then 3 passed on sim-only FK vectors and configuration; lint and format passed.

- Task 7.19: expected missing-module error observed; then 2 passed; lint and format passed. Command construction was tested without invoking calibration.

- Task 7.20 Steps 1–5: expected missing-module error observed; then 3 fake-bus commissioning tests passed; lint and format passed.

- Task 7.20 Steps 6–10: expected missing-module error observed; then 22 session-register, citation and manifest tests passed; lint and format passed. Mode values requiring measurement remain TBD-measure.

- Task 7.20 Steps 11–15: expected floor-validation failure observed (1 failed, 4 passed); then 23 passed; lint and format passed.

- Task 7.21 Steps 1–3: calibration wrapper and snapshot compile, lint and format passed. Neither command was executed.

- Task 7.21 Steps 4–6: register commissioning and read-back commands compile, lint and format passed. No command was executed.

- Task 7.21 Steps 7–11: calibration and commissioning protocols added; boundary
  suite 22 passed in 1.09s. Steps 12–14 and the protocol's physical safety-function
  checks are ready for the owner, not executed: calibration, register commissioning,
  FK measurements, injections, drop, power, exclusion-zone and payload evidence.


- Task 7.22 Steps 1–5: expected missing-module error observed; then 1 passed; lint and format passed for the helpers and shared fakes.

- Task 7.22 Steps 6–10: expected missing-SidecarRobot error observed; then 8 tests passed; lint and format passed. Tests used only fake robots, buses and cameras.

- Task 7.23 Steps 1–5: expected missing-limits error observed; then 8 guarded-wrapper tests passed; lint and format passed.

- Task 7.23 Steps 6–10: expected missing-supervision error observed; then 1 config test passed; lint and format passed.

- Task 7.23 Steps 11–15: expected missing-fault_cleared import error observed; then 2 tests passed; lint and format passed.

- Task 7.23 Steps 16–20: expected missing-Supervisor import error observed; then 3 tests passed; lint and format passed.

- Task 7.23 Steps 21–25: expected 7 failed, 3 passed observed; then 10 supervision tests passed and 40 combined guard/supervision/boundary tests passed; lint and format passed.

- Task 7.23 Steps 26–30: expected 5 failed, 10 passed observed; planned code
  then passed 15 focused tests and 45 combined guard/supervision/boundary tests.
  Correction: Step 28 latched bus loss only for raised observation errors;
  SidecarRobot retained failed Status/telemetry polls as strings, allowing goals
  after those failures contrary to Table 8e row 6. Added current-observation
  inspection before dispatch, a permanent bus-loss latch, telemetry failures in
  liveness counting and a sidecar completion path that writes evidence without
  sending an action. The preceding tick's work-duration check is retained.
  Three composed fake-hardware regressions first failed (3 failed, 15 passed).
  After correction, 34 guard/supervision/sidecar tests passed; the planned combined
  scope passed 48 tests (45 plus three regressions). Lint and format passed for
  all five changed Python files. No hardware was accessed.


- Task 7.24 Steps 1–5: expected missing-admission error observed; then 3 tests passed; lint and format passed.

- Task 7.24 Steps 6–10: expected missing-gate1_sidecar error observed; then 1 raw-tick conversion test passed; lint and format passed.

- Task 7.24 Steps 11–15: expected missing-gate1_episode error observed; then 4 tests passed; lint and format passed.

- Task 7.24 Steps 16–20: expected missing-gate1_records error observed; then 1 lock-config test passed; lint and format passed. Purchased-camera measurements remain TBD-measure.

- Task 7.24 Steps 21–25: expected missing-baseline_wait_s import error observed; then 2 tests passed; lint and format passed.

- Task 7.24 Steps 26–30: expected missing-grey_level import error observed; then 7 record tests passed and 41 combined records/sidecar/boundary tests passed; lint and format passed. All observations were synthetic test data.

- Checkpoint after Task 7.24: 799 passed, 2 deselected in 4.32s; ruff check
  passed; 228 files already formatted; public text: 0 problem(s). Working tree
  was clean, git remote -v was empty, and there were 140 local commits.
- Task 7.25: expected missing-shadow error observed; then 3 tests passed;
  lint and format passed. The tap forwarded only the fake human's actions;
  no real policy inference or robot operation ran.


- Task 7.26: expected missing-commands error observed; then 3 tests passed; lint and format passed. Command builders were tested without launching training or rollout.


- Task 7.27 Steps 1–3: rig configs and MCU link compile, lint and format passed; no link or hardware was opened.


- Task 7.27 Steps 4–6: guarded session preflight, timeout and register helpers compile, lint and format passed; no hardware calls ran.


- Task 7.27 Steps 7–9: guarded session supervisor wiring compile, lint and format passed; no hardware calls ran.


- Task 7.27 Steps 10–12: encoder check and UVC lock helpers compile, lint and format passed; no camera or decode procedure ran.


- Task 7.27 Steps 13–15: planned record helpers compile, lint and format passed.
  Correction: the planned thermal helper only waited for an old reading, allowing
  an episode with rising temperatures below the absolute cutoff. Design F14 and
  appendix Table 6 require non-rising temperatures over the pre-start baseline.
  The helper now compares the current motor readings with the latest reading at
  least 60 s old and refuses a rising or incomplete baseline. Two rising cases
  first failed and two non-rising controls passed; after correction all 4 passed.
  The new code needed one formatter adjustment; final compile, lint and format
  passed. All observations and clocks were fakes.


- Task 7.27 Steps 16–18: planned main loop compile, lint and format passed.
  Correction: the plan's finally block went straight to the e-stop prompt on
  normal session end, contrary to design section 3.10 and appendix Table 8b
  class B. Shutdown now runs the existing guarded PARK with a separate sidecar,
  releases only after PARKED, and retains the e-stop fallback for failed PARK.
  SHADOW first enters HOLD through its class-B edge, then its configured HOLD
  bound enters PARKING; no operator event is fabricated. Four fake recording/
  SHADOW tests first failed for the missing helper; all 8 driver regressions
  then passed, including no release after an unmeasured-rest timeout. Combined
  driver, supervision and boundary checks passed 48 tests; compile, lint and
  format passed. Thermal baseline now runs for SHADOW as well as recording,
  removing the plan's dataset-only bypass. No real driver or hardware ran.


- Task 7.27 Steps 19–21: collection SOP added, with thermal preflight and normal
  shutdown wording aligned to the corrections above. Boundary tests: 22 passed.
  Step 22 recording and later SHADOW are ready for the owner, not executed.


- Task 7.28: expected missing-table4c_cli import error observed; then 2 tests
  passed; lint and format passed. Steps 6–8 are ready for the owner, not executed:
  training measurements and Stage A require admitted measured datasets; recording
  requires the physical rig and supervising human. No subprocess training ran.


- Task 7.29: compile, lint and format passed; boundary tests 22 passed. Step 4 timing on the trained checkpoint is ready for the owner, not executed.


- Task 7.30 Steps 1–5: expected missing-evaluation error observed; then 2 tests passed; lint and format passed.


- Task 7.30 Steps 6–10: expected missing-COMMISSIONING_RECORDS error observed;
  planned code passed 3 tests, lint and format. Correction: the planned
  HW_SESSION check only tested nonempty fields and accepted expired authority.
  Design section 3.8 and appendix Table 8d guard 2 bind a human-issued session
  to its time window, checkpoint, task, IC set and supervising human. Reused
  G2's unchanged HwSession schema and added time/scope validation. The expired
  regression first failed; seven additional time/scope regressions failed for
  the missing validator. All 11 tests then passed; lint and format passed.
  The plan fixture used a string IC-set label, contrary to G2's IC-id tuple:
  changed it to a JSON IC-id list and injected a fixed time inside its window.
  Every existing assertion is retained; no actual authorization was issued.


- Task 7.30 Steps 11–15: expected missing-Outcome error observed; then 12 tests passed (4 planned plus 8 authorization regressions); lint and format passed.


- Task 7.31 Steps 1–5: expected missing-eval_cli import error observed; then 2 tests passed; lint and format passed.


- Task 7.31 Steps 6–10: expected missing-run_slot failure observed (1 failed,
  2 passed). Copying Step 8 exposed the four required scope arguments introduced
  by Task 7.30's correction; supplied them from the selected slot/checkpoint,
  frozen ExperimentSpec task identifier and named supervising human. The
  planned 3 tests then passed, with lint and format.
  Correction: promotion was bound only to plan.checkpoints, but launch selected
  its checkpoint from assignment.sealed.json. A substituted assignment with its
  own valid authorization could therefore launch an unpromoted checkpoint.
  Bound the selected digest to promotion and the frozen spec, and carried the
  validated authorization and scope into the arming receipt for the later
  pre-connect check. Two fake-launch regressions first failed (substitution
  launched; receipt omitted authorization), then all 5 tests passed. Final lint
  and format passed after formatting the added test. No rollout was launched.


- Checkpoint after Task 7.31: 832 passed, 2 deselected in 4.68s; ruff check
  passed; 247 files already formatted; public text: 0 problem(s). Working tree
  clean, git remote -v empty, 156 local commits.
- Task 7.32 Steps 1–5: expected missing-policy_link error observed; then 3 tests
  passed; lint and format passed. Child processes ran only the stub policy.


- Task 7.32 Steps 6–10: expected missing-rt_clock error observed; then 4 tests passed; lint and format passed. The hardware-free clock test received the Mach time-constraint policy.


- Task 7.32 Steps 11–13: ACT factory compile, lint and format passed; boundary tests 22 passed. No checkpoint was loaded by these checks.


- Task 7.32 Steps 14–16: SHADOW policy-process wiring compile, lint and format passed; planned shadow/boundary scope 25 passed; all 8 corrected driver regressions still passed. Preserved the thermal and PARK helpers while replacing only the predictor.


- Task 7.32 Step 17: offline CPU smoke passed in the isolated robot environment
  (LeRobot 0.6.1, torch 2.11.0), exit 0. Random ACT weights loaded with matching
  SHA-256; ready reported 25 action steps; delivery had 25 actions with 12 keys;
  whole-chunk mode returned 50 with an exactly equal first 25 and metadata 25.
  Temporal ensembling 0.01 with one action step raised the expected ValueError
  before ready. OpenCV/PyAV emitted duplicate Objective-C class warnings only.
  Command: `HF_HUB_OFFLINE=1 UV_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1 UV_PROJECT_ENVIRONMENT=sandbox/robot-venv uv run --locked --extra robot python sandbox/g7_32_act_smoke.py`.
  Script and random checkpoints remain ignored sandbox artifacts; no hardware,
  network, install or training dataset was used.
- Task 7.27 shutdown follow-up found while reviewing Task 7.32: the plan finalized
  the dataset and opened shutdown logging before protected cleanup, so either
  storage error could bypass PARK and the e-stop fallback. Added a finally-based
  PARK context around finalization and an outer finally for the existing cleanup;
  log creation/close errors cannot bypass PARK, and finalization errors propagate.
  Two storage-failure regressions first failed for the missing context; then all
  10 driver tests and the 35 driver/shadow/boundary tests passed. Compile, lint
  and format passed after wrapping one newly indented prompt and formatting the
  added tests. Committed separately to record the reviewed correction.

- Task 7.33 Steps 1–5: expected missing-policy_feed error observed; then 3 queue/config tests passed; lint and format passed.


- Task 7.33 Steps 6–10: expected missing-screen_chunk error observed; then 5 tests passed; lint and format passed.


- Task 7.33 Steps 11–16: expected missing-PolicyFeed import error observed; then 37 feed/guard tests passed (34 planned plus the 3 Task 7.23 register-poll regressions); lint and format passed.


- Task 7.33 Steps 17–21: expected missing-blend attribute error observed; then 41 feed/config/guard tests passed (38 planned plus the 3 Task 7.23 regressions); lint and format passed.


- Checkpoint after Task 7.33: 852 passed, 2 deselected in 5.58s; ruff check
  passed; 253 files already formatted; public text: 0 problem(s). Working tree
  clean, git remote -v empty, 165 local commits.
- Task 7.34 Steps 1–3: guarded-device settings, cage helper and joint ranges
  compile, lint and format passed; boundary tests 22 passed. No device opened.


- Task 7.34 Steps 4–6: planned guarded device compile, lint and format passed;
  boundary tests 22 passed. Correction completing Tasks 7.30–7.31: the plan
  read launcher booleans only after follower connection. Reuse the carried
  authorization and scope, validate current time and the actual requested
  checkpoint before connect, and recheck before ARMED entry. Five invalid-
  authorization cases first reached the fake connection sentinel (5 failed,
  1 passed); all 6 cases then passed. Compile, lint and format passed for the
  device, config and tests. No serial enumeration or device connection ran.


- Task 7.34 Steps 7–9: planned rollout helpers compile, lint and format passed;
  boundary tests 22 passed. Correction: the PARK loop exited at PARKED before
  GuardedRobot's next tick could invoke torque release (Table 8b PARK_THEN_RELEASE).
  Added that one release tick; the fake rollout regression first failed with
  no release, then passed with exactly one release and no subsequent goal write.
  Final compile, lint and format passed after formatting the new test.


- Task 7.34 Steps 10–12: planned entry-point compile and boundary checks passed.
  Correction: the planned rollout skipped the Table 6 pre-start thermal baseline
  and the Table 8a S8 episode temperature check. Reused the recording baseline,
  checked current temperature before and after it, and revalidated HW_SESSION
  after the wait. Wired the CLI checkpoint digest into the guarded config.
  Four new fake-clock cases first failed for the missing helper; all 5 rollout
  tests then passed. Boundary tests: 22 passed. Compile, lint and format passed
  after sorting the added import; an extra check initially named a nonexistent
  test file, then the actual rollout test command passed. No rollout ran.


- Task 7.34 Step 13: offline robot-environment rollout_driver --help passed;
  all twelve planned options appeared. No hardware opened.
- Task 7.34 Steps 14–18: expected missing-selftest-module error observed;
  planned scoring test passed. Correction: row-7 scoring accepted any fault
  after HOLD, without checking the configured grace (Table 8e row 7).
  Added the configured grace deadline and bounded latency check. Early and
  late fault regressions first failed (2 failed, 1 passed), then all 3 passed.
  Lint and format passed after formatting the added test calls. The later
  run_deaths caller must pass its existing grace_ticks value.


- Task 7.34 Steps 19–23: expected missing-relay_trial error observed; then
  4 passed (2 planned plus 2 grace regressions); lint and format passed.


- Task 7.34 Steps 24–28: expected missing-adapter-selftest error observed;
  planned stall loop passed. Correction: _resume reused the initial register
  result, contrary to Table 2 and Table 8c READY. It now requires a fresh
  read-only callback; guarded_session verifies both mode-specific calibrated
  manifests without writes and can save the readback in the existing work tree.
  A fake-bus drift test first failed to refuse changed registers, then passed
  for EEPROM, calibration and session torque fields, with only read calls.
  Six tests passed (3 planned plus 3 regressions); lint and format passed.
  Step 34 will bind this required callback to the rig session.


- Task 7.34 Steps 29–33: expected missing-run_deaths import error observed;
  copied caller then required the grace_ticks argument added above. Passed its
  existing configured value; 7 tests passed (4 planned plus 3 regressions);
  lint and format passed. No process on a rig was killed.


- Task 7.34 Steps 34–36: rig session helpers compile, lint and format passed;
  22 boundary tests passed. Bound the required READY register callback above
  to both follower buses and save each readback in the existing self-test work
  directory for sealing. No session was opened.


- Task 7.34 Steps 37–39: stub feed and clocked-run helpers compile, lint and
  format passed; 22 boundary tests passed. No self-test command was run.


- Task 7.34 Steps 40–42: stall, policy-death and hold wrappers compile, lint
  and format passed; 22 boundary tests passed. No wrapper was executed.


- Task 7.34 Steps 43–45: planned relay/thermal wrappers passed compile, lint,
  format and 22 boundary tests. Corrections: row 8 treated timeout completion
  as proof the relay stayed on for the PARK budget and treated any read error
  as all motors absent. Reused the zero-byte silent-read classifier, retained
  each bus observation, and require the last fully readable poll start on both
  buses to exceed the budget after confirmed process death. Report lower and
  upper bounds, refuse missing live proof or revival, and retain pad confirmation.
  The prior relay_open_s field is now all_unreadable_by_s to identify its bound.
  Thermal cleanup now performs the PARKED release tick before disconnect and
  relay stop (Table 8b PARK_THEN_RELEASE). Four regressions first failed, then
  all 11 self-test cases passed; combined boundary scope 33 passed. Lint and
  format passed after formatting the added calls and binding fake-clock closures.
  All clocks, buses and process state in these tests were fake; no rig command ran.


- Task 7.34 Steps 46–48: record command and entry point compile, lint and
  format passed; 22 boundary tests passed. All 18 adapter modules, including
  selftest, imported in the isolated offline robot environment. Step 49 is
  ready for the owner, not executed; no commissioning exit records were created.
- Checkpoint after Task 7.34: 874 passed, 2 deselected in 5.39s; ruff check
  passed; 261 files already formatted; public text: 0 problem(s).


- Task 7.35 Steps 1–5: expected missing-promotion_bundle module error observed;
  then 1 passed; lint and format passed.


- Task 7.35 Steps 6–10: expected missing-envelope_rows error observed; planned
  2 tests passed. Correction: injection_rows accepted a sealed log bound to a
  non-passing commissioning exit record, contrary to Table 8d guard 5 and
  Table 8e commissioning. Require the re-derived outcome to be PASS before
  importing its rows. FAIL, RECORDED and INVALID_EVIDENCE cases first failed
  to refuse, then all 5 tests passed; lint and format passed.


- Task 7.35 Steps 11–15: expected missing-write_promotion_bundle error
  observed. Updated the two test calls to supply the actual selected digest
  required by Task 7.31; their assertions are unchanged. Then 9 passed
  (6 planned plus 3 commissioning-outcome regressions); lint and format passed.


- Task 7.35 Steps 16–20: expected missing-envelope_check error observed;
  then 10 passed (7 planned plus 3 regressions); lint and format passed.
  Combined promotion/shadow/boundary scope: 35 passed. Step 21 is ready for
  the owner, not executed: it depends on measured SHADOW and injection evidence.


- Task 7.36 Steps 1–5: expected missing-eval_bundle error observed. Kept
  Task 7.31's selected-checkpoint and authorization receipt when applying the
  launcher patch; hash the same already-selected checkpoint, without reloading
  the assignment. The new arming-stubbed tests needed a task/digest scope file;
  the prior authorization regression needed actual fixture weight bytes and a
  calibration snapshot for the new per-rollout record. Before fixture updates:
  2 missing-spec failures and 1 missing-weight refusal; all assertions retained.
  Then 2 planned tests and all 5 launcher tests passed; lint and format passed.


- Task 7.36 Steps 6–10: expected missing-aa_rows import error observed; then
  3 tests passed with fake rollout launchers; lint and format passed.


- Task 7.36 Steps 11–15: expected missing-write_eval_bundle error observed;
  then 6 tests passed; lint and format passed. Combined bundle/launcher/boundary
  scope: 33 passed (31 planned plus 2 prior authorization regressions).


- Task 7.37 Steps 1–3: evaluation protocol added; 22 boundary tests passed.
  Aligned the page with the logged thermal preflight and time/scope checks;
  clarified the existing HW_SESSION IC-list and task fields. Step 4 is ready
  for the owner, not executed: A/A, Stage A, grading and real evidence bundles.


- Task 7.38: expected missing-freeze module error observed; then 3 tests
  passed on synthetic evidence and temporary configs; lint and format passed.
  No measured value was frozen into the repository configs.


- Task 7.39 Steps 1–6: expected missing-pilot_freeze module error observed;
  then 1 pilot report test passed; lint and format passed.


- Task 7.39 Steps 7–11: expected missing-freeze_pilot import error observed;
  then 3 tests passed; lint and format passed. Step 12 is ready for the owner,
  not executed: it requires the recorded pilot and owner review of its findings.


- Task 7.40 Steps 1–5: expected missing-measure module error observed; then
  1 capture test passed using FakeBus; lint and format passed.


- Task 7.40 Steps 6–11: expected missing-torque_caps module error observed;
  planned 3 tests passed. Correction: gripper_cap inferred required arms from
  the supplied rows and considered settings outside the configured Table 2
  list. Require both follower arms at every S7 distance and select only the
  configured settings. Both regressions first failed, then 5 tests passed;
  lint and format passed after formatting the new selection condition.


- Task 7.40 Steps 12–16: expected missing-freeze_torque import error observed;
  planned freeze/session tests passed. Correction: freeze_torque pooled whatever
  hold samples were supplied, allowing one arm to determine both arms caps.
  Require both followers, nonempty samples, and every manifest motor in each
  sample (Table 2 worst-pose hold measurement on both arms). Missing arm, empty
  arm and missing-motor regressions first failed to refuse; then 14 tests passed
  (9 planned plus 5 task regressions), with unchanged assertions and no config
  edits on refusal. Lint and format passed after formatting the added condition.


- Task 7.40 Steps 17–19: hold-load adapter compile, lint and format passed.
  The capture command was not executed.


- Task 7.40 Steps 20–22: tip-force adapter and entry point compile, lint
  and format passed. Steps 23–25 are ready for the owner, not executed:
  velocity-unit interpretation, hold-load/tip-force captures and torque freeze
  require measured evidence and owner choices. No repository value was frozen.


- Checkpoint after Task 7.40: 905 passed, 2 deselected in 6.72s; ruff check
  passed; 274 files already formatted; public text: 0 problem(s). Clean tree,
  no remote, 194 local commits.
- Task 7.41 Steps 1–6: expected missing-rest_pose module error observed;
  then 29 passed (26 planned plus 3 prior failed-read regressions); lint and
  format passed. Derivation and freezes used synthetic data and temporary configs.


- Task 7.41 Steps 7–9: rest capture adapter compile, lint and format passed.
  Step 10 is ready for the owner, not executed: capture and freeze require
  the calibrated physical rig and measured position noise at the rest fixture.


## G7 Task 7.42 Steps 1–7

Copied the latch, grasp rules, config and tests as planned. Observed the missing-module collection error, then 3 passed; lint passed and 2 files already formatted. No hardware executed.

## G7 Task 7.42 Steps 8–12 — complete grasp coverage and prevalidation

Plan: pool every grasp record and require only one distinct closing sign, then freeze registers before validating the latch. The planned positive fixture contained only the left follower. Copied the planned implementation and confirmed the missing-function error followed by 5 passed, lint and format. Correction: require both followers with nonempty samples and matching object/trial coverage, and both measured signs; validate the candidate latch before either freeze. Added the matching right-arm fixture record without changing expected values or assertions. Seven regressions first failed (including a changed manifest/log after invalid signs); all 12 tests then passed, lint passed and 2 files already formatted. This prevents incomplete bimanual evidence and partial updates on invalid latch input; no additional object list or trial count was invented.

## G7 Task 7.42 Steps 13–18

Observed the expected two Supervisor pinch-argument failures (12 existing tests passed). Copied the supervisor and guarded-robot integration; 40 passed (plan 30 plus 3 prior register-poll regressions and 7 grasp-freeze regressions). Lint passed and 3 files already formatted.

## G7 Task 7.42 Steps 19–21

Added current polling and the measured pinch preflight/latch as planned. The import replacement retained the verify import required by the Task 7.34 READY read-back correction. Compile and lint passed; 1 file already formatted. No hardware executed.

## G7 Task 7.42 Steps 22–25

Copied the grasp-current rig adapter; compile and lint passed, 1 file already formatted. Step 25 grasp capture, freeze and evidence commit are ready for the owner, not executed. All measured values remain TBD-measure.

## G7 Task 7.43 Steps 1–5 — camera-specific evidence

Copied the planned derivations: missing-module failure then 4 passed, lint and format. Plan treated any READ_FAIL as a camera-freeze onset, so a bus loss with fresh selected-camera frames could count toward row 5. Added a regression that failed on that false trial, then required a stale or missing selected-camera stamp. The missing-frame HOLD case still passes. All 5 tests passed; lint passed and 2 files already formatted. No threshold or existing assertion changed.

## G7 Task 7.43 Steps 6–10

Observed the expected missing-main import error, then copied the sealed-record producer and CLI. Combined tests: 16 passed (plan 12 plus 3 prior nonpassing-exit regressions and 1 camera-specific regression); lint passed and 2 files already formatted.

## G7 Task 7.43 Steps 11–14

Copied the record-driver cage option. Compile and lint passed, 1 file already formatted; boundary tests: 22 passed. Step 14 derivation and evidence commit require owner session sidecars and are ready for the owner, not executed.

## G7 Task 7.44 Steps 1–5

Checkpoint after Task 7.43: 929 passed, 2 deselected in 7.32s; lint passed; 282 files already formatted; public text: 0 problems. Copied the firmware state machine test, observed the missing-file collection error, then copied the implementation: 8 passed, lint passed, 2 files already formatted. No MCU accessed.

## G7 Task 7.44 Steps 6–10

Observed the expected 4 missing-file failures and 2 passes, then copied the board settings and shim. Combined tests: 14 passed; lint passed and 4 files already formatted. The board-only shim was parsed, never imported or executed.

## G7 Task 7.44 Steps 11–13

Copied the firmware page. Boundary tests: 22 passed. Flashing and bench measurements remain unexecuted.

## G7 Task 7.44 Steps 14–18

Observed the expected missing-serial collection error. Replaced the MCU link as planned with injected-serial support and lazy pyserial import. Round-trip plus firmware tests: 11 passed; lint passed and 2 files already formatted. All serial exchanges used the fake wire.

## G7 Task 7.44 Steps 19–23

Observed the missing-module error then copied the bench checks and ARM gate. Unit tests: 6 passed; boundary: 22 passed; lint passed and 2 files already formatted.

## G7 Task 7.44 Steps 24–28

Observed the missing-main import error, then added the ARM command. Refusal and fake-wire tests: 5 passed; lint passed and 2 files already formatted. No port opened.

## G7 Task 7.44 Steps 29–33

Observed the expected unsupported-bench failure (1 failed, 2 passed), then added the command. Refusal and fake-wire tests: 6 passed; compile and lint passed; 2 files already formatted. The bench body was not run.

## G7 Task 7.44 Steps 34–38

Copied the heartbeat relay precondition; compile and lint passed, 1 file already formatted. Steps 37–38 MCU flashing, bench rows 18–19 and power-loss observation are ready for the owner, not executed. No USB or serial devices enumerated, connected or powered.

## G7 Task 7.45 Steps 1–6

Copied the range config and tests, observed the missing-module error, then copied the range check, record and freeze. Tests: 4 passed; lint passed and 2 files already formatted. All choice values are synthetic test data; the owner decision is still pending.

## G7 Task 7.45 Steps 7–12

Observed the missing-main error, then copied the command line. Combined tests: 30 passed; lint passed and 2 files already formatted. Step 12 requires the owner to supply all four Table 2 choices and is ready for the owner, not executed; no values guessed or frozen in shipped config.

## G7 Task 7.46 Steps 1–6

Copied the cage version, episode rule and failing test; observed the missing-module error. Copied the gap report: 1 passed; lint passed and 2 files already formatted. Only synthetic simulation frames were evaluated.

## G7 Task 7.46 Steps 7–12

Observed the expected missing-freeze_gap error, then copied measure, freeze and CLI. Combined tests: 28 passed; lint passed and 2 files already formatted. Step 12 needs the accepted owner dataset and calibrated placement; ready for the owner, not executed. The shipped gap remains TBD-measure.

## G7 Task 7.47 Steps 1–5

Observed the expected probe-argument failure (1 failed, 4 passed), then copied the policy-process probe mode. Tests: 5 passed; lint passed and 2 files already formatted. The child process used the hold-still stub only.

## G7 Task 7.47 Steps 6–10

Observed the missing-cage_probe error, then copied probe construction and sidecar scoring. Tests: 12 passed (plan 5 plus 7 prior self-test regressions); lint passed and 2 files already formatted.

## G7 Task 7.47 Steps 11–15

Observed the missing-run_cage_chunks import error, then copied the fake-link probe, feed arrival reporting and chunk loop. Preserved both READY register-readback callbacks. Combined tests: 28 passed (plan 21 plus 7 prior self-test regressions); lint passed and 4 files already formatted.

## G7 Task 7.47 Steps 16–18

Copied the cage-chunk command, preserving the READY callback and prior cleanup fixes. Compile and lint passed, 1 file already formatted; boundary plus self-test checks: 36 passed (plan 29 plus 7 prior regressions). The rig command was not executed.

## G7 Task 7.47 Steps 19–24

Observed the missing-chunk_rows error, then copied row-3 records over both injection kinds. Combined tests: 17 passed (plan 13 plus 4 logged injection/promotion regressions); lint passed and 2 files already formatted. Step 24 cage-chunk trials are ready for the owner, not executed.

## G7 Task 7.48 Steps 1–5

Observed the missing-fed import error, then copied the fed capture sleep. Combined tests: 14 passed (plan 9 plus 5 torque-coverage regressions); lint passed and 2 files already formatted. Captures used FakeBus only.

## G7 Task 7.48 Steps 6–10

Copied heartbeat contexts, paused prompts and fed capture sleeps into torque, rest and grasp adapters. Compile and lint passed; 3 files already formatted; boundary: 22 passed. No capture command or hardware procedure executed. All local plan code steps through Task 7.48 are committed; final verification and report remain.

## Final review correction — Tasks 7.23 and 7.27 bus-loss shutdown

Plan: the permanent no-write bus-loss branch returned before advancing the HOLD timer, and normal shutdown waited for a PARK transition. A transient read failure followed by healthy reads therefore kept the shutdown loop in HOLD indefinitely while feeding the heartbeat. Two new fake-robot regressions reproduced the frozen timer and the unbounded shutdown (2 failed, 28 passed). Correction: advance the existing HOLD timer without goal writes; expose the session bus-loss latch and leave the shutdown PARK loop for the existing e-stop fallback when that latch is set. No timeout, threshold or no-write rule changed. Then 30 passed; lint passed after sorting the new test imports, and 4 files already formatted.

## Final review correction — Tasks 5.5, 7.23 and 7.33 runtime clamp history

Plan: chunk screening recreated its saturation counters for each delivery, and GuardedRobot never fed the existing ClampMonitor. Accepted, blended chunks could exceed the Table 8b fraction of clamped ticks across chunk boundaries without HOLD. Correction: retain the existing monitor across actual streaming ticks, observe the final nominal/SLOW clamp before the write, age the window on ticks without a fresh action, drive the Table 8c warning/clear transitions, and HOLD the last applied target on saturation. Reset the monitor on session resume. The shipped saturation thresholds are unchanged. Six new regressions cover accepted blended chunks, measured warning/clear, saturation with warning disabled, autonomous preflight with TBD warning, cage SLOW saturation, and no-action window aging. All failed before their respective fixes; the warning test first needed its test setup corrected to use START_AUTO and both motor keys. Focused suite: 52 passed; lint passed and 297 files already formatted. No existing assertion removed.

The warning counter remains TBD-measure. The monitor's default still refuses that value; pre-pilot TELEOP can run saturation monitoring with warnings explicitly disabled. Real AUTONOMOUS preflight now refuses an unmeasured warning threshold before hardware setup. Task 7.39 freezes only the Gate 1 thresholds and the plan supplies no measurement/freeze rule for this separate Table 8c warning value. This is an additional owner/design prerequisite before autonomous hardware: establish and approve an evidence-backed warning-threshold freeze rule. No value or statistical rule was invented, and no new measurement procedure was executed.

## Final local implementation report (historical — original plan build)

All 126 authorized local tasks are implemented and committed: 104 tasks are done
without a deferred procedure and 22 are done except for owner procedures.
The other 3 of the 129 plan tasks are GitHub owner steps not executed.
All 34 numbered G7 procedure steps below, plus the embedded protocol procedures,
are ready for the owner, not executed. Expected outputs in those procedures are
plan expectations, not observations from this run.

All preceding entries are the complete implementation ledger: test-first
results, corrections, part checkpoints and owner decisions are retained.
The two final review corrections immediately above are additional to that ledger.
There were 225 commits at final code verification, including the two review fixes;
this handoff adds one documentation commit. No remote is configured, no outward
action was performed, and no hardware procedure was executed.

### Final verification and local CI

Final code revision: `aeadc80`. Python 3.12.12, uv 0.9.26,
`HF_HUB_OFFLINE=1`. The CI workflow's four commands ran locally on macOS:

| Exact command | Observed result |
| --- | --- |
| `uv sync --locked` | Resolved 123 packages in 3ms; audited 22 packages in 0.35ms; exit 0 |
| `uv run --locked ruff check` | All checks passed! |
| `uv run --locked ruff format --check` | 297 files already formatted |
| `uv run --locked pytest -m "not hardware and not mps and not slow"` | 977 passed, 2 deselected in 10.12s |

The required four checks and final history scan:

| Check | Exact command | Observed result |
| --- | --- | --- |
| Full selected suite | `uv run --locked pytest -m "not hardware and not mps and not slow"` | 977 passed, 2 deselected in 10.12s |
| Lint | `uv run ruff check` | All checks passed! |
| Format | `uv run ruff format --check` | 297 files already formatted |
| Public text, tree | `uv run python -m kedalion.public_text` | public text: 0 problem(s) |
| Public text, history | `uv run python -m kedalion.public_text --history` | public text: 0 problem(s) |

The suite has 89 added regression cases beyond the plan's 888-test reference.
Their causes and red/green results are recorded above; no assertion was removed
to obtain this result. Hardware and MPS tests were excluded. The remote
Ubuntu/macOS CI matrix did not run; Task 1.12 remains deferred.
`git remote -v` produced no output. The working tree was clean at final code
verification.

Handoff validation: 22 boundary tests passed in 1.28s; lint passed; 297 files
already formatted; public text: 0 problem(s); git diff whitespace check passed.
A separate read-only audit confirmed all 129 task rows, all 34 deferred step
bodies and their dependency order, and all four protocol supplements. No owner
procedure or hardware outcome is represented as executed.

| Part checkpoint | Observed pytest summary | Format count | Lint / public text |
| --- | --- | --- | --- |
| G1 | 76 passed in 0.89s | 28 | pass / 0 problems |
| G2 | 198 passed in 1.12s | 54 | pass / 0 problems |
| G3 | 369 passed in 2.08s | 86 | pass / 0 problems |
| G4 | 451 passed in 2.64s | 102 | pass / 0 problems |
| G5 | 607 passed in 2.67s | 136 | pass / 0 problems |
| G6 | 663 passed in 3.59s | 159 | pass / 0 problems |
| G7, including review fixes | 977 passed, 2 deselected in 10.12s | 297 | pass / 0 problems |

### Robot environment and review

The separate ignored `sandbox/robot-venv` installed the locked robot extra:
lerobot 0.6.1, torch 2.11.0 and feetech-servo-sdk 1.0.0. The core environment
remains separate. Task 7.32 Step 17's synthetic CPU ACT smoke loaded random local
weights by digest, returned 25 actions with 12 keys, checked a 50-action chunk
against those 25 actions and confirmed the incompatible temporal-ensemble
configuration refuses. Task 7.34 Step 13's offline rollout-driver help listed
all 12 options. These checks used no device, dataset download or Hub upload.

Final import-only check:

```sh
HF_HUB_OFFLINE=1 UV_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1 UV_PROJECT_ENVIRONMENT=sandbox/robot-venv uv run --locked --extra robot python - <<'PY'
import importlib
from importlib.metadata import version
from pathlib import Path
modules = sorted(p.stem for p in Path('src/kedalion/lerobot_adapters').glob('*.py') if p.stem != '__init__')
for name in modules:
    importlib.import_module('kedalion.lerobot_adapters.' + name)
print(f'Imported {len(modules)} adapter modules; no commands executed.')
print('lerobot=' + version('lerobot') + '; torch=' + version('torch'))
PY
```

Observed: `Imported 20 adapter modules; no commands executed.`
and `lerobot=0.6.1; torch=2.11.0`.

Independent review confirmed both final runtime corrections and the cage-SLOW
follow-up at `aeadc80`; all eight new regression cases independently passed in
0.09s. That targeted review does not establish physical behavior.

### STOP steps and unresolved owner prerequisites

- Tasks 1.11, 1.12 and 1.13: owner steps, not executed. Each outward action needs
  its own later authorization. No repository creation, remote, push or visibility
  change is authorized by this report.
- Task 7.17 Step 5: the owner's EEM sign-off and mechanical freeze must precede
  every Block-1 hardware procedure.
- Task 7.45 Step 12: only the owner can choose the four Table 2 range values.
  The exact command below retains placeholders.
- Additional design prerequisite from final review: approve an evidence-backed
  measurement/freeze rule for
  `configs/safety/limits.yaml:clamp_monitor.warning_clamped_ticks_in_window`
  (Table 8c). Task 7.39 freezes Gate 1 thresholds, not this value. It remains
  `TBD-measure`; AUTONOMOUS preflight refuses it. No value or statistic was guessed.
- All 34 numbered procedures below and all supplementary protocol procedures
  remain unexecuted. A supervising human holding the e-stop, the physical rig
  and each documented precondition are required for powered work.
- Resolved gates: Task 1.3's six private-name hashes matched without saving the
  names; Task 2.9's fixture copy was explicitly authorized and recorded in ADR-0003.
  Neither gate needs repeating for the completed local work.

Recommendation: keep the repository local while the owner resolves the warning
freeze rule and performs the evidence-gated bring-up.
Top risks and mitigations: physical behavior is unverified, so retain all
supervised bench preconditions; measured fields remain unset, so keep preflight
refusals and freeze only from the required evidence.
Next three owner actions: review the correction ledger and approve the warning
freeze rule; complete Week-0 and EEM sign-off in the order below; then perform the
Block-1 measurements, four-value decision and commissioning before evaluation.

### Complete task table

Status meanings: **done** = all local steps complete with no deferred execution
step; **done except owner procedure** = code, configs, docs and tests complete,
with the listed procedure ready for the owner, not executed; **owner step not
executed** = GitHub task expressly excluded from this run.

| Task | Plan task | Status | Deferred procedure steps |
| --- | --- | --- | --- |
| 1.1 | Local repository, license and locked environment | done | none |
| 1.2 | The `kedalion` command and its subcommand registrars | done | none |
| 1.3 | Public-text rules (claim words, local paths, private names) | done | none |
| 1.4 | Scan the working tree and the history; the repository boundary test | done | none |
| 1.5 | The core never imports lerobot, serial or cv2 | done | none |
| 1.6 | README lines 1-2, NOTICE and AGENTS.md | done | none |
| 1.7 | CI workflow and the hardware marker | done | none |
| 1.8 | ADR-0001 placement, ADR-0002 name, ADR-0003 contracts | done | none |
| 1.9 | The redacted public copy of the design | done | none |
| 1.10 | Copy this plan into `docs/plans/` | done | none |
| 1.11 | Create the private GitHub repository and push | owner step not executed | entire task |
| 1.12 | Confirm CI is green on the pushed commit | owner step not executed | entire task |
| 1.13 | D-03 visibility flip | owner step not executed | entire task |
| 2.1 | Canonical JSON with Hermes golden vectors | done | none |
| 2.2 | Hash-chained JSONL | done | none |
| 2.3 | Manifest and SHA256SUMS writers | done | none |
| 2.4 | verify_bundle with the mismatch vocabulary | done | none |
| 2.5 | seal_bundle (seal → verdict → re-manifest → verify → re-gate) | done | none |
| 2.6 | Scope sentence | done | none |
| 2.7 | Trust state (Table 8f) with Hermes parity | done | none |
| 2.8 | Stdlib-only bundle verifier | done | none |
| 2.9 | Hephaestus fixture bundle, verified at manifest level | done | none |
| 2.10 | `kedalion verify` CLI | done | none |
| 2.11 | CONTRACT_PARITY.md and trust-boundary.md, bound by tests | done | none |
| 3.1 | Gate verdict vocabularies and the finding record | done | none |
| 3.2 | Wilson interval with the Table 7b vectors | done | none |
| 3.3 | Clopper-Pearson interval and the one-sided LCB rules | done | none |
| 3.4 | Exact McNemar test | done | none |
| 3.5 | A/A noise-floor band | done | none |
| 3.6 | Nearest-rank percentile (the named latency method) | done | none |
| 3.7 | Gate 2 thresholds file and loader | done | none |
| 3.8 | ExperimentSpec model | done | none |
| 3.9 | freeze / check_frozen / load_spec | done | none |
| 3.10 | A/A floor | done | none |
| 3.11 | Gate 2 result, precedence and strict readers | done | none |
| 3.12 | Promotion gate and its clean control | done | none |
| 3.13 | Promotion planted regressions | done | none |
| 3.14 | Post-session gate and its clean control | done | none |
| 3.15 | Post-session planted regressions | done | none |
| 3.16 | DecisionRecord and the claim sentence | done | none |
| 3.17 | `kedalion prereg freeze&#124;check` CLI | done | none |
| 3.18 | `kedalion gate promotion&#124;post-session` CLI | done | none |
| 3.19 | G3 verification sweep | done | none |
| 4.1 | Sidecar schema and canonical sidecar files | done | none |
| 4.2 | Gate 1 config from configs/gates/episode_qa.yaml | done | none |
| 4.3 | Timing metrics (nearest-rank percentile, intervals, camera age, duplicates) | done | none |
| 4.4 | Motion metrics (wrist_roll unwrap, velocity spikes, idle trim, end hold) | done | none |
| 4.5 | Verdict assembly with INVALID_EVIDENCE precedence | done | none |
| 4.6 | Clean-control episode and pilot-threshold filling | done | none |
| 4.7 | evaluate_episode with structural (INVALID_EVIDENCE) checks | done | none |
| 4.8 | Camera, loop, bus and encoder checks | done | none |
| 4.9 | Motion and action checks | done | none |
| 4.10 | Thermal, calibration-hash, photometric-lock and duration checks | done | none |
| 4.11 | Planted defects that MUST fail and the clean control that MUST pass | done | none |
| 4.12 | Gate records, evaluate_episode_dir and `kedalion qa` | done | none |
| 5.1 | States, events and owners | done | none |
| 5.2 | Transition table, guards, latching and the chained transition log | done | none |
| 5.3 | Offline verifier for the transition log | done | none |
| 5.4 | Config loading rules, limits config and the slew limiter | done | none |
| 5.5 | Clamp monitor: soft-clamp warning and saturation | done | none |
| 5.6 | Liveness config and monitor (Table 5) | done | none |
| 5.7 | Demote liveness reactions through the machine | done | none |
| 5.8 | MotorBus protocol and FakeBus | done | none |
| 5.9 | Register manifest and read-back diff (Table 2) | done | none |
| 5.10 | Guarded bus: Torque_Enable whitelist and the EEPROM window | done | none |
| 5.11 | Raw steps to LeRobot units | done | none |
| 5.12 | Stop actions HOLD and PARK_THEN_RELEASE | done | none |
| 5.13 | USB-serial port binding (Table 1.27) | done | none |
| 5.14 | `kedalion ports list&#124;check` | done | none |
| 5.15 | Every G5 config number cites its source | done | none |
| 6.1 | Vendor the Menagerie SO-101 model with SHA-256 checks | done | none |
| 6.2 | Load one arm at 1/300 s and fail on any compiler warning | done | none |
| 6.3 | Sim config, mass audit and hygiene report | done | none |
| 6.4 | Compose two arms without attach-conflict warnings | done | none |
| 6.5 | Per-unit LeRobot-degrees to model joint map | done | none |
| 6.6 | S9 cage checker with a graded OK / SLOW / HOLD response | done | none |
| 6.7 | Deterministic replay gate over a recorded joint series | done | none |
| 6.8 | Episode summary and the Table 9 claim sentence | done | none |
| 6.9 | `kedalion cage hygiene` and `kedalion cage replay` | done | none |
| 6.10 | Sim suite, lint and import-boundary check | done | none |
| 6.11 | Public replay setup for other groups (`build_replay`) | done | none |
| 7.1 | ExitRecord schema, derived outcome and writer | done | none |
| 7.2 | Seal a measurement directory and bind a record to it | done | none |
| 7.3 | Week-0 gate checklist and the energize precondition | done | none |
| 7.4 | `kedalion exit record&#124;seal&#124;status&#124;energize-check` | done | none |
| 7.5 | Week-0 settings and nearest-rank timing statistics | done | none |
| 7.6 | D-18 storage check and the codec freeze | done except owner procedure | 6, 7 |
| 7.7 | macOS prerequisites probe | done except owner procedure | 6, 7 |
| 7.8 | D-05 camera receipt test and exposure read-back | done except owner procedure | 4 |
| 7.9 | Parse `ioreg -p IOUSB` into a USB port map | done | none |
| 7.10 | Port identities, rig description and binding | done | none |
| 7.11 | `kedalion ports map&#124;bind` (rows 10 and 11) | done except owner procedure | 6 |
| 7.12 | E-stop trace analysis (S1/S2) | done | none |
| 7.13 | Firmware census, bus benchmark and soak checks | done | none |
| 7.14 | MotorBus adapter over lerobot's FeetechMotorsBus | done | none |
| 7.15 | Week-0 hardware captures: e-stop, firmware, bus benchmark, soak | done except owner procedure | 19, 20, 21 |
| 7.16 | Table 4c training-log parser | done | none |
| 7.17 | Week-0 protocol document and gate close | done except owner procedure | 4, 5 |
| 7.18 | Block-1 settings and FK cage acceptance | done | none |
| 7.19 | Calibration SOP helpers | done | none |
| 7.20 | Register commissioning over MotorBus | done | none |
| 7.21 | Block-1 hardware commands: calibrate, snapshot, commission, read back | done except owner procedure | 12, 13, 14 |
| 7.22 | Sidecar robot wrapper (one tick per send_action) | done | none |
| 7.23 | Guarded robot: slew clamp, cage response, enabling input, HOLD latch, supervisor | done | none |
| 7.24 | Gate 1 at record time: sidecar lifecycle and admission ledger | done | none |
| 7.25 | SHADOW mode: divergence report and the shadow tap | done | none |
| 7.26 | Command lines for lerobot-train and the rollout driver | done | none |
| 7.27 | Supervised teleop record driver (and SHADOW) over lerobot 0.6.1 | done except owner procedure | 22 |
| 7.28 | Table 4c measurement: two identical training runs | done except owner procedure | 6, 7, 8 |
| 7.29 | ACT chunk inference timing (Table 4c item 5) | done except owner procedure | 4 |
| 7.30 | Blinded schedule, ARMED guards and the k/n summary | done | none |
| 7.31 | Blinded evaluation launcher CLI | done | none |
| 7.32 | The policy process and the actuation clock | done | none |
| 7.33 | Chunk queue, screening and the policy feed | done | none |
| 7.34 | Rollout driver on the decoupled policy process, and the commissioning self-tests | done except owner procedure | 49 |
| 7.35 | Promotion bundle producer (Gate 2 input from SHADOW, envelope checks and injections) | done except owner procedure | 21 |
| 7.36 | EVAL_ROLLOUT bundle producer and the launcher's per-rollout records | done | none |
| 7.37 | A/A pilot and Stage A at n = 30 ID | done except owner procedure | 4 |
| 7.38 | Freeze measured values into config: bound evidence, version bump, log | done | none |
| 7.39 | Gate 1 pilot thresholds: false-reject rate, then a new `qa_gate_version` | done except owner procedure | 12 |
| 7.40 | Per-mode `Torque_Limit` and `Goal_Velocity`: hold load, tip force, freeze | done except owner procedure | 23, 24, 25 |
| 7.41 | Rest pose and PARK thresholds at the rest fixture | done except owner procedure | 10 |
| 7.42 | Class C pinch / stall latch and the gripper grasp current | done except owner procedure | 25 |
| 7.43 | Table 8e rows 2, 3 and 5: injection logs derived from the session sidecar | done except owner procedure | 14 |
| 7.44 | Reference firmware of the e-stop MCU and the D-08 relay bench (Week-0 rows 18 and 19) | done except owner procedure | 37, 38 |
| 7.45 | The owner's choice of the Table 2 range values (open item 26) | done except owner procedure | 12 |
| 7.46 | Table 8a S9 gripper-vs-gripper threshold: measured on the accepted demos, then frozen (open item 34) | done except owner procedure | 12 |
| 7.47 | Table 8e row 3: the out-of-cage chunk probe in the policy process (open item 29) | done except owner procedure | 24 |
| 7.48 | The D-08 heartbeat for the measuring commands that enable torque (open item 30) | done | none |
| 7.49 | Clamp-warning measurement and freeze | done (Run 3/4) | owner capture/freeze not executed |
| 7.50 | Kept-pilot speed caps | done (Run 3/4) | owner pilot/freeze and conditional decisions not executed |
| 7.51 | Rolling-QR camera latency | Run 5 software/test implementation | owner measurement not executed |
| 7.52 | Evidence-derived data card | Run 5 software/test implementation | owner session inputs/report not executed |

### Owner procedures in dependency order

All procedures below are **ready for the owner, not executed**. This is one dependency list,
not a batch script. Replace every angle-bracket placeholder and exported input with the
owner's actual identity, observation, selected seed, measured value or evidence file. A
missing measurement stays `TBD-measure`. No command here authorizes an upload or a remote.
Run from the repository root, in Terminal.app for camera/Accessibility permissions.

In **every new shell**, after mounting the D-18 archive SSD and replacing the placeholders:

```sh
export HF_HUB_OFFLINE=1
export ARCHIVE="$(cd .. && pwd)/Kedalion-evidence-archive"
export SESSION="s-<date>-<letter>"
export OPERATOR="<owner>"
export SUPERVISOR="<named supervising human>"
mkdir -p "$ARCHIVE/datasets" "$ARCHIVE/sessions/$SESSION"
```

Global powered-command preconditions: **S2-01-estop-session PASS this session; S11, the named
supervising human holding the e-stop; S4, nobody inside the 0.55 m exclusion zone while torque
is on, with the padded rest fixtures in place.** The initial Week-0 torque-off e-stop test and
the S2 test itself are the explicit bootstrap exception to needing a prior S2 result. They
still need the human, zone and completed D-08 bench test. Before every other session's powered
work, establish S2 with the command in step 15. After commissioning, repeat S7 at session
start as in step 24. Never reuse another session's id or records.

Run this **before every powered command**, and **after every e-stop press or clean close**;
after its `ARMED ARM` reply, press the physical ARM button:

```sh
uv run python -m kedalion.hardware.mcu arm --supervising-human "$SUPERVISOR"
```

D-08 heartbeat is checked by the powered adapters. A clean close sends HB,STOP and opens its
relay. Calibration and `torque_hw payload-gate` alone use the owner-authorized pre-EEM
acceptance tier: all Week-0 rows, S4, current-session S2, named human and D-08 arming. Every
other Block-1 powered command requires the EEM freeze as well. A reset or hand placement is
permitted only when the arms are PARKED with torque off, or the e-stop is pressed; calibration's
hand sweep follows its explicit torque-off prompt. The operator watches leader alignment at
session start and after every pause; no action is sent before leaders are within one cap step.

Accepted limits: a failed Status or telemetry poll, after LeRobot's one retry, latches bus
loss, writes no further goals and ends through the e-stop prompt; PARK cannot write after bus
loss. TELEOP and SHADOW HOLD on saturation: more than 15 clamped ticks in 1 s, or 10 consecutive
clamped ticks with a non-decreasing gap (Table 8b/8c). Natural row-2 motions must stay below this
sustained condition. A missing, incomplete or rising thermal baseline ends the session through
PARK; rest in PARKED with torque off before a new session. Other session-end HOLDs follow the
configured 60 s bound into PARKING; torque releases only after rest/stillness confirms PARKED.
An unsuccessful PARK retains the supervised e-stop fallback.

Owner STOPs: D-G remains deferred until the kept-pilot dry run reports whether the warning
is capped. If capped, obtain the owner's envelope decision before collecting 100 episodes.
The tracking bound comes from TELEOP pilot registers (Acceleration 254), while AUTONOMOUS
Acceleration 100 adds lag. Unless D-G option (a) is chosen, STOP before AUTONOMOUS runs:
the owner decides how AUTONOMOUS-profile in-motion error is sampled; no rule is assumed.
Task 7.50 also STOPs on a derived arm cap above the measured Goal_Velocity ceiling or a
worst-case PARK duration above park.timeout_s; never silently clip. Tracking accepts zero static
error with the D-F encoder-step floor (D-L). Missing Task 7.50 measured_caps means run that task
first, not bypass the warning or AUTONOMOUS preflight. A commissioned peak source carrying
COMMISSIONING_FK is refused; use kept non-commissioning pilot sessions. Joint-map PASS must
exist for each unit; if FK residual remains above 15 mm after two days, STOP for Table 9's
owner-reviewed fallback. EEM sign-off, four Table 2 choices and every physical acceptance
remain owner STOPs; a velocity unit other than step/s also requires the owner's decision.

Unverified — ready for the owner, not executed: tracking behaviour on real servos;
S2 press-timestamp latency and power-loss garbage bytes; negotiated MJPEG format;
OpenCV camera index stability across reboots (rig.yaml uses indices, UVC locks use serials);
leader alignment of 12 joints within one cap step; how often a rising thermal baseline ends a session;
real SHADOW and AUTONOMOUS loop times; row-8 margin; real-servo reply error-byte bits during
normal teleop and grasps, checked every tick (including gripper Overload_Torque 25 and the
angle bit); the SHADOW chunk-turnaround tail against the every-chunk 0.417 s gate; per-read macOS/CH343 cost including the
1 Hz telemetry tick (it may set loop-bench p99; decide after row 15 whether to stagger polls);
tracking-HOLD detection latency, which scales with bound divided by commanded speed
(about 1 s at 0.2 degrees/tick for a 7.4-degree bound), with contact force meanwhile bounded
only by Torque_Limit; row-13 servo-side hold-up and garbage bytes; row-15 sequential-read timing
(a parallel-read fallback belongs to a later run). Unit tests and sealed software reports
cannot resolve these observations.

Every evidence directory below must be new. PASS records are immutable: a repeat after a
calibration, firmware, configuration, supply or policy-class change needs a new evidence epoch
and an owner decision about superseding the existing commissioning PASS, never deletion or
replacement by this checklist. Seal actual traces and photographs; expected results are not
observations. Stage only the specific files produced or intentionally frozen, never `git add .`
or `git add -A`. Keep `push_to_hub=false` throughout.

1. **Storage, BOM and backup preparation — D-18 and row 02.** Complete the owner fields in
   `hardware/bom/README.md` and the S1/S14 drawings in `hardware/wiring/README.md` with actual
   parts and measured wiring. The worksheets are unverified until the owner completes them.
   Put the external SSD on the second front port's SuperSpeed link; create its archive and
   link it as `../Kedalion-evidence-archive` before the preamble. Name the backup destination,
   complete one backup, and save its actual completion log as `backup.txt`. Preserve the USB
   report for row 01:

   ```sh
   system_profiler SPUSBHostDataType > ssd_link.txt
   ioreg -p IOUSB -l -w0 > ssd_ioreg.txt
   test -s ssd_link.txt && test -s ssd_ioreg.txt || { echo "STOP: empty USB report"; false; }
   HF_LEROBOT_HOME="$ARCHIVE/datasets" uv run python -m kedalion.bringup.week0_core storage --evidence-dir "$ARCHIVE/week0/storage" --run-id week0-storage-1 --backup-target "<named backup destination>"
   ```

   Produces `week0-02-storage-free-space` (at least 100 GB, design D-18). Its filesystem must
   be the SSD that will hold datasets. Immutable copies of each ladder rung and their backups
   also consume space; `--resume` must not alter a dataset behind a recorded digest.

2. **Environment lock — row 04.** Measure the actual lock-check exit status and seal it:

   ```sh
   uv lock --check
   echo $? > lock_exit.txt
   uv run kedalion exit seal --evidence-dir "$ARCHIVE/week0/lock" --value lock_check_exit="$(cat lock_exit.txt)" --attach uv.lock
   uv run kedalion exit record --criterion week0-04-env-lock --threshold 0 --comparator '==' --unit 'exit code' --label 'doc-stated design 3.15' --measured "$(cat lock_exit.txt)" --run-id week0-lock-1 --evidence-dir "$ARCHIVE/week0/lock"
   ```

   Produces `week0-04-env-lock`. Resolve a nonzero result before continuing.

   Engine: `mujoco==3.17.0` for steps 1–44 (D-R, ADR-0005). Prefer holding macOS updates
   until step 44: Table 5 timing is anchored on macOS 26.5.2, and the engine record names
   the OS.

3. **macOS prerequisites — row 05, USB camera only.** In Terminal.app, with servo supplies
   off, run the prerequisite capture using the observed camera index:

   ```sh
   brew install ffmpeg
   ffmpeg -version
   uv sync --extra robot
   uv run python -m kedalion.lerobot_adapters.prereqs --camera-index <index> --evidence-dir "$ARCHIVE/week0/prereqs" --run-id week0-prereqs-1
   ```

   Produces `week0-05-macos-prereqs`. Grant Terminal Camera/Accessibility permissions if
   requested and repeat a failed capture into a new evidence directory/run id.

4. **D-05 camera receipt — rows 06–09, USB only.** Accept the first EEM camera before buying
   the second wrist unit (design 3.11). Require the two wrist D-05 units and the overhead recording camera;
   receipt-test the handheld unit only if purchased now. With only the first candidate attached:

   ```sh
   uv run python -m kedalion.hardware.camera_receipt --index <index> --evidence-dir "$ARCHIVE/cameras/candidate-receipt" --run-id week0-camera-1
   uv run --with macuvc==0.1.0 python -m kedalion.hardware.uvc_lock --camera-name "<observed UVC name>" --exposure <bench-light value> --evidence-dir "$ARCHIVE/cameras/candidate-exposure" --run-id week0-exposure-1
   uv run kedalion exit seal --evidence-dir "$ARCHIVE/cameras/candidate-mass" --value mass_g=<measured grams> --attach <uniquely named scale photo>
   uv run kedalion exit record --criterion week0-08-camera-mass --threshold 50 --comparator '<=' --unit g --label 'doc-stated appendix Table 10b' --measured <measured grams> --run-id week0-mass-1 --evidence-dir "$ARCHIVE/cameras/candidate-mass"
   uv run kedalion exit seal --evidence-dir "$ARCHIVE/cameras/candidate-dfov" --value dfov_deg=<measured degrees> --attach <uniquely named protractor photo>
   uv run kedalion exit record --criterion week0-09-camera-dfov --threshold 150 --comparator '>=' --unit deg --label 'doc-stated design D-05' --measured <measured degrees> --run-id week0-dfov-1 --evidence-dir "$ARCHIVE/cameras/candidate-dfov"
   ```

   The capture writes `week0-06-camera-arrival-gap`; the exposure/persistence test writes
   `week0-07-camera-exposure-readback`. Weigh with the lens; measure DFOV at 640×480 by rotating
   past a fixed corner target. A reported nonzero wrong FOURCC or short capture refuses.
   `negotiated.fourcc: null` / `fourcc_reported: false` means OpenCV/AVFoundation cannot report
   format. D-05's negotiated-format acceptance then needs a separate observer, such as the
   AVFoundation active-format media subtype, with its captured result attached; **unverified**
   until the owner performs that observation. Receipt PASS alone does not settle the format.

   After acceptance, repeat these four checks on each remaining D-05 unit without overwriting
   root PASS records. For each actual `UNIT` identity, use an archive-only staging root:

   ```sh
   export UNIT="<observed unit identity>"
   UNIT_ROOT="$ARCHIVE/cameras/$UNIT/root"
   mkdir -p "$UNIT_ROOT/configs/bringup" "$UNIT_ROOT/tools"
   cp configs/bringup/week0.yaml "$UNIT_ROOT/configs/bringup/week0.yaml"
   cp tools/verify_bundle.py "$UNIT_ROOT/tools/verify_bundle.py"
   uv run python -m kedalion.hardware.camera_receipt --root "$UNIT_ROOT" --index <index> --evidence-dir "$ARCHIVE/cameras/$UNIT/receipt" --run-id "$UNIT-receipt"
   uv run --with macuvc==0.1.0 python -m kedalion.hardware.uvc_lock --root "$UNIT_ROOT" --camera-name "<observed UVC name>" --exposure <bench-light value> --evidence-dir "$ARCHIVE/cameras/$UNIT/exposure" --run-id "$UNIT-exposure"
   ```

   Repeat the mass/DFOV seal commands into this unit's directories and add `--root "$UNIT_ROOT"`
   to their `exit record` commands. The two wrist D-05 units and the overhead recording camera
   must pass receipt before the next step. Design 3.11 plans a third D-05 unit for the handheld;
   that purchase is optional at this stage. Identify and receipt-test the actual overhead
   device separately. Never use a handheld receipt or serial as evidence for another camera.

5. **Camera identities and photometric settings — complete recording set attached.** Require
   the two wrist D-05 units and the overhead recording camera, each with its own receipt. With
   servo supplies off, map the three recording views and inspect actual UVC controls:

   ```sh
   uv run lerobot-find-cameras opencv
   uv run --with macuvc==0.1.0 python - <<'PY'
   import uvc_avf as uvc
   for device in uvc.device_list():
       print(device)
       capture = uvc.Capture(device["uid"])
       try:
           print({control.display_name: control.value for control in capture.controls})
       finally:
           capture.close()
   PY
   ```

   Fill `configs/robots/rig.yaml` indices and `configs/data/photometric.yaml` names, serials,
   exposure/WB/gain and grey-card pixel ROI from these units at the chosen bench light. Use
   the actual control names; a missing required control is a D-05 issue, not a guessed value.
   The fixed 18% grey card must be visible at the starting pose in every recording view.
   Check full write/read-back and persistence using the serial-aware APIs (the exposure CLI
   alone has no serial/WB/gain flags):

   ```sh
   uv run --with macuvc==0.1.0 python - <<'PY'
   import json, os
   from pathlib import Path
   from kedalion.bringup.gate1_records import PhotometricConfig
   from kedalion.hardware.uvc_lock import lock_camera, read_camera
   cfg = PhotometricConfig.from_yaml(Path("configs/data/photometric.yaml"))
   output = Path(os.environ["ARCHIVE"]) / "cameras" / "photometric-readbacks.json"
   results = {}
   for name in cfg.cameras:
       lock = cfg.lock(name)
       first = lock_camera(lock.uvc_name, lock.uvc_serial, lock.controls)
       second = read_camera(lock.uvc_name, lock.uvc_serial, list(lock.controls))
       results[name] = {"written": lock.controls, "readback": first, "reopen": second,
                        "serial": lock.uvc_serial}
   output.write_text(json.dumps(results, indent=2) + "\n")
   assert all(v["written"] == v["readback"] == v["reopen"] for v in results.values())
   PY
   uv run kedalion exit seal --evidence-dir "$ARCHIVE/cameras/photometric-config" --attach configs/data/photometric.yaml --attach configs/robots/rig.yaml --attach "$ARCHIVE/cameras/photometric-readbacks.json" --attach <camera identity and receipt index file> --attach <separate negotiated-format observations>
   git add configs/data/photometric.yaml configs/robots/rig.yaml
   git commit -m "chore(week0): freeze observed camera identities and photometric settings"
   ```

   Produces sealed camera configuration/read-back evidence; each session later creates its
   own `photometric_lock.json` including the lamp/lux check. Preserve unique filenames for
   attached per-unit receipts because `exit seal` copies attachments by basename.

6. **Three-camera codec and storage arithmetic — row 03.** Require the
   two wrist D-05 units and the overhead recording camera, received and attached. Check the encoder
   and capture each recording stream with the configured 25 s storage example. Obtain ffmpeg
   device indices from its own list; OpenCV indices are a separate namespace:

   ```sh
   ffmpeg -encoders | grep svtav1
   ffmpeg -f avfoundation -list_devices true -i ""
   mkdir -p "$ARCHIVE/codec-samples"
   ffmpeg -f avfoundation -framerate 30 -video_size 640x480 -i "<wrist-left index>" -t 25 -c:v libsvtav1 -crf 30 -g 2 -preset 12 -pix_fmt yuv420p "$ARCHIVE/codec-samples/wrist_left.mp4"
   ffmpeg -f avfoundation -framerate 30 -video_size 640x480 -i "<wrist-right index>" -t 25 -c:v libsvtav1 -crf 30 -g 2 -preset 12 -pix_fmt yuv420p "$ARCHIVE/codec-samples/wrist_right.mp4"
   ffmpeg -f avfoundation -framerate 30 -video_size 640x480 -i "<overhead index>" -t 25 -c:v libsvtav1 -crf 30 -g 2 -preset 12 -pix_fmt yuv420p "$ARCHIVE/codec-samples/overhead.mp4"
   uv run python - <<'PY'
   import json, os
   from pathlib import Path
   folder = Path(os.environ["ARCHIVE"]) / "codec-samples"
   videos = list(folder.glob("*.mp4"))
   assert len(videos) == 3
   measured_bytes = sum(p.stat().st_size for p in videos)
   report = {"bytes_per_25s_episode": measured_bytes,
             "300_episode_bytes": 300 * measured_bytes,
             "per_camera_bytes": {p.name: p.stat().st_size for p in videos}}
   (folder / "storage-arithmetic.json").write_text(json.dumps(report, indent=2) + "\n")
   print(report)
   PY
   ```

   If `-framerate 30` is rejected, use the exact rate ffmpeg lists for 640x480 for
   that device, repeat the capture with that rate, and preserve the device/rate listing and
   actual chosen rate with the codec evidence. This rate compatibility remains unverified;
   do not substitute a guessed rate or alter the control-loop frequency.

   Missing libsvtav1 support is unverified and stops codec freeze; if ffmpeg is absent, the
   plan's installation is `brew install ffmpeg`. Put the measured summed bytes and `25.0`
   seconds into `configs/data/recording.yaml`, set `frozen: true`, and account for immutable
   ladder copies, backup copies and checkpoint storage against measured SSD free space.
   D-18 reopens if the ladder does not fit; do not assume compression or delete snapshots.

   ```sh
   uv run kedalion exit seal --evidence-dir "$ARCHIVE/codec-measurement" --attach "$ARCHIVE/codec-samples/storage-arithmetic.json" --attach configs/data/recording.yaml --attach <measured storage and backup budget>
   uv run python -m kedalion.bringup.week0_core codec --evidence-dir "$ARCHIVE/week0/codec" --run-id week0-codec-1
   git add configs/data/recording.yaml exit/week0-03-codec-frozen.json
   git commit -m "chore(week0): freeze codec from three measured streams"
   ```

   Produces `week0-03-codec-frozen`. Repeat the arithmetic with bytes from the first actual
   saved episode; the 25 s sample is not a claim about longer episodes.

   **Task 7.51 after step 6, before the step-30 pilot when available — diagnostic only.**
   RECORDED block1-20 gates nothing. Physical measurement is deferred until a render-delay method
   exists; this does not block the pilot or later gates. The commands below are for that future
   measurement. mean_ms is an upper bound including up to one capture iteration of display dwell.
   Keep servo supplies off. Follow [camera latency](../protocols/camera-latency.md) to measure
   the host screen's encode/display-to-photons delay independently, retain its evidence digest,
   and prepare `camera-latency-setup.json` with each configured camera's actual USB serial,
   model, firmware, driver and measured render delay. Missing render-delay evidence refuses;
   the render-corrected result still includes display dwell. With all three recording cameras, run:

   ```sh
   uv run python -m kedalion.lerobot_adapters.camera_latency --setup "$ARCHIVE/camera-latency-setup.json" --work-dir "$ARCHIVE/camera-latency-work"
   uv run python -m kedalion.bringup.camera_latency --work-dir "$ARCHIVE/camera-latency-work" --evidence-dir "$ARCHIVE/camera-latency" --run-id camera-latency-1
   ```

   Produces RECORDED `block1-20-camera-latency`: at least 120 decoded frames per camera,
   mean and population SD, raw QR/receive stamps and frame digests, corrected by measured
   render delay. Repeat after camera/USB/driver changes. The host-clock LED alternative is
   documented only; proprioception/actuation sinusoid commissioning remains deferred.
   This procedure is ready for the owner, not executed.

7. **MCU firmware — USB-only bench.** No S1 coil connection or servo supply yet. Install the
   RP2040 MicroPython UF2 with BOOTSEL, retain its filename/version, identify the board, upload
   the three files and verify board hashes against repository bytes:

   ```sh
   uv run --with mpremote==1.29.0 mpremote devs
   uv run --with mpremote==1.29.0 mpremote connect id:<serial> exec "import os; print(os.uname())" > mcu_uname.txt
   uv run --with mpremote==1.29.0 mpremote connect id:<serial> cp hardware/mcu/hbrelay.py :hbrelay.py + cp hardware/mcu/board_config.py :board_config.py + cp hardware/mcu/main.py :main.py + sha256sum :hbrelay.py :board_config.py :main.py + reset > board_sha256.txt
   shasum -a 256 hardware/mcu/hbrelay.py hardware/mcu/board_config.py hardware/mcu/main.py
   ```

   Retain `mcu_uname.txt` and `board_sha256.txt` for row 18. The boot state must be relay open,
   LATCHED/BOOT. Repeat upload and bench acceptance after any firmware change.

8. **USB identities — rows 10/11, adapters on USB only.** Start with adapters absent, then
   connect one at a time and diff against the preceding map:

   ```sh
   uv run kedalion ports map --evidence-dir "$ARCHIVE/week0/usb-0"
   uv run kedalion ports map --evidence-dir "$ARCHIVE/week0/usb-1" --diff "$ARCHIVE/week0/usb-0/usb_map.json"
   ```

   Repeat the second command with new numbered directories for both followers, both leaders
   and MCU. Fill `configs/robots/ports.yaml` from observed VID/PID, serial and controller.
   Prefer different rear controllers for followers (Table 1.26), then:

   ```sh
   uv run kedalion ports map --record --run-id week0-usb-1 --evidence-dir "$ARCHIVE/week0/usb-record"
   uv run kedalion ports bind --run-id week0-bind-1 --evidence-dir "$ARCHIVE/week0/bind"
   uv run pytest tests/hardware/test_rig_ports.py -m hardware -v
   git add configs/robots/ports.yaml exit/week0-10-usb-map.json exit/week0-11-serial-binding.json
   git commit -m "chore(week0): bind observed adapter and MCU identities"
   ```

   Produces `week0-10-usb-map` and `week0-11-serial-binding`. Demonstrate refusal with one
   adapter absent using a new run/evidence directory, then reconnect; never overwrite PASS.

9. **D-08 relay bench — rows 18/19, USB only.** Follow `hardware/mcu/README.md`: relay LED,
   heartbeat LED/resistor, normally closed bench contact and instrument; servo supplies and
   S1 coil remain disconnected. The command tests timeout, latched behavior, open-contact ARM
   refusal and HB,STOP:

   ```sh
   uv run python -m kedalion.hardware.mcu bench --instrument phone-video --fps 240 --evidence-dir "$ARCHIVE/week0/hb" --run-id week0-hb-1 --attach <trial video> --attach mcu_uname.txt --attach board_sha256.txt
   ```

   For a scope/logic analyzer select `--instrument scope` or `logic-analyzer`, replace fps
   with `--sample-ms <instrument sample interval>`, and attach its export. Produces
   `week0-18-hb-relay-checks` and `week0-19-hb-relay-timeout`. Verify USB removal opens the
   relay and reconnection stays latched/open; replace an unsuitable module and repeat if not.
   After acceptance, wire D-08 in the S1 relay-coil circuit. Its measured timeout must cover
   the configured PARK budget; do not substitute a shorter watchdog timeout.

10. **Exclusion zone and fixture acceptance — S4 before first servo power.** Clamp both bases,
    provide the padded rest fixture under each envelope and mark 0.55 m plus the required
    margin. Photograph and record the measured checklist; `ZONE_FAILED_CHECKS` is the actual
    failed-check count:

    ```sh
    uv run kedalion exit seal --evidence-dir "$ARCHIVE/block1/zone" --value failed_checks="$ZONE_FAILED_CHECKS" --attach <zone and fixture checklist> --attach <zone photo>
    uv run kedalion exit record --criterion S4-01-exclusion-zone --threshold 0 --comparator '==' --unit 'failed checks' --label 'doc-stated appendix Table 8a S4' --measured "$ZONE_FAILED_CHECKS" --run-id block1-zone-1 --supervising-human "$SUPERVISOR" --evidence-dir "$ARCHIVE/block1/zone"
    ```

    Produces `S4-01-exclusion-zone`. S1/S14 wiring stays owner-built and unverified until
    checked against the actual assembled circuit, not just the Mermaid worksheets.

11. **First servo power — rows 12/13 and the first S14 observation.** At the first 12 V
    application, measure inrush with a clamp meter and preserve the trace/photo as
    `S14_INRUSH`; also verify the leader-only 5 V supply and branch labels/fuses. Both
    followers rest on pads, torque off; the named human holds the e-stop. With rows 18/19
    accepted, run MCU arm, press physical ARM, then:

    ```sh
    uv run python -m kedalion.lerobot_adapters.week0_hw estop --supervising-human "$SUPERVISOR" --evidence-dir "$ARCHIVE/week0/estop" --run-id week0-estop-1
    ```

    Produces `week0-12-estop-checks` and `week0-13-estop-latency`. Follow the press/release/
    no-ARM prompts; D-08 is rearmed during the test so S1 alone must prevent restart. The
    100 ms bound is first no-byte request start minus press plus that bus's longest successful
    reply duration; detection completion is informational. Retain S14 inrush now; worst-pose
    current and ten-minute connector temperature are added later, before S14 is sealed.

12. **Week-0 firmware, timing, soak and velocity — rows 14–17.** After the bootstrap rows
    12/13 pass, rearm and establish this Week-0 session's S2 before any bus command below:

    ```sh
    uv run python -m kedalion.lerobot_adapters.week0_hw estop --supervising-human "$SUPERVISOR" --session-dir "$ARCHIVE/sessions/$SESSION" --run-id "$SESSION" --evidence-dir "$ARCHIVE/sessions/$SESSION/estop"
    ```

    This produces `S2-01-estop-session`. Rearm before each subsequent powered command,
    torque off, named human and zone maintained. The handshake assertion is owner-only:

    ```sh
    export KEDALION_SUPERVISING_HUMAN="$SUPERVISOR"
    uv run pytest tests/hardware/test_bus_handshake.py -m hardware -v
    uv run python -m kedalion.lerobot_adapters.week0_hw firmware --supervising-human "$SUPERVISOR" --evidence-dir "$ARCHIVE/week0/firmware" --run-id week0-fw-1
    uv run python -m kedalion.lerobot_adapters.week0_hw bench --supervising-human "$SUPERVISOR" --evidence-dir "$ARCHIVE/week0/timing" --run-id week0-timing-1
    uv run python -m kedalion.lerobot_adapters.week0_hw soak --supervising-human "$SUPERVISOR" --evidence-dir "$ARCHIVE/week0/soak" --run-id week0-soak-1
    uv run python -m kedalion.lerobot_adapters.week0_hw velocity --supervising-human "$SUPERVISOR" --evidence-dir "$ARCHIVE/week0/velocity" --run-id week0-velocity-1
    ```

    Produces rows `week0-14-firmware-census`, `week0-15-bus-timing`, the two RECORDED
    `week0-15-p999-follower-left/right` records, `week0-16-soak-checks` and RECORDED
    `week0-17-velocity-unit`. During velocity capture only, turn the measured wrist_roll by
    hand after torque-off is confirmed; the other follower stays supported. Mixed firmware
    is a vendor acceptance failure. The measured p99.9 records determine follower timeouts;
    do not guess them. Preserve Phase bits 2/3 and the velocity/position ratio for owner review.

13. **Close Week 0 — procurement row 01.** Count missing parts against the completed BOM,
    including D-18 SSD/SuperSpeed/backup, all purchased units and D-08 parts. Refresh the USB
    report if topology changed. `BOM_CHECKLIST` and `WIRING_CHECKLIST` name completed artifacts:

    ```sh
    system_profiler SPUSBHostDataType > ssd_link.txt
    ioreg -p IOUSB -l -w0 > ssd_ioreg.txt
    test -s ssd_link.txt && test -s ssd_ioreg.txt || { echo "STOP: empty USB report"; false; }
    uv run kedalion exit seal --evidence-dir "$ARCHIVE/week0/inventory" --value missing_parts="$MISSING_PARTS" --attach "$BOM_CHECKLIST" --attach "$WIRING_CHECKLIST" --attach ssd_link.txt --attach ssd_ioreg.txt --attach backup.txt
    uv run kedalion exit record --criterion week0-01-procurement-inventory --threshold 0 --comparator '==' --unit 'missing parts' --label 'doc-stated design 3.15' --measured "$MISSING_PARTS" --run-id week0-inventory-1 --evidence-dir "$ARCHIVE/week0/inventory"
    uv run kedalion exit status
    ```

    Produces `week0-01-procurement-inventory`; require `WEEK0 GATE CLOSED`. Commit the
    explicitly named new Week-0 records. Row 17 is a measurement, not a Week-0 gate row.

14. **Freeze measured velocity units — Task 7.40.** Only after the owner interprets the
    row-17 ratio and Phase bits as step/s:

    ```sh
    uv run python -m kedalion.bringup.torque_caps velocity --evidence-dir "$ARCHIVE/week0/velocity" --frozen-by "$OPERATOR"
    git add configs/safety/registers.yaml configs/freeze_log.jsonl
    git commit -m "chore(week0): freeze measured per-mode velocity units"
    ```

    Freezes session-mode `Goal_Velocity` and bumps `config_version`. If the observed unit is
    not step/s, stop for the owner's decision; leave the values `TBD-measure`.

15. **Payload mass — S5 before any object handling.** Weigh the complete EEM and every task
    object; S5 allows at most 120 g when grasp reach may be 0.30 m, or 150 g only within a
    demonstrated 0.25 m workspace, never more than 150 g (design 3.3, D-04). Preserve scale
    photographs and the measured reach/mass checklist:

    ```sh
    uv run kedalion exit seal --evidence-dir "$ARCHIVE/block1/payload-mass" --value failed_checks="$MASS_FAILED_CHECKS" --attach "$MASS_CHECKLIST" --attach <scale photographs file>
    uv run kedalion exit record --criterion S5-01-payload-mass --threshold 0 --comparator '==' --unit 'failed checks' --label 'doc-stated appendix Table 8a S5 and design D-04' --measured "$MASS_FAILED_CHECKS" --run-id block1-mass-1 --supervising-human "$SUPERVISOR" --evidence-dir "$ARCHIVE/block1/payload-mass"
    ```

    Produces `S5-01-payload-mass`. Start a new session id (update `SESSION` and create its
    archive directory); establish current-session S2 before the following powered steps, and repeat this pattern at the start of every later session (MCU arm/ARM first):

    ```sh
    uv run python -m kedalion.lerobot_adapters.week0_hw estop --supervising-human "$SUPERVISOR" --session-dir "$ARCHIVE/sessions/$SESSION" --run-id "$SESSION" --evidence-dir "$ARCHIVE/sessions/$SESSION/estop"
    ```

    Produces that session's `S2-01-estop-session`; rearm before the next command.

16. **Calibration and passive mapping — authorized pre-EEM tier.** With all Week-0 rows,
    S4 and current S2 PASS, calibrate one bus at a time, rearming before each command:

    ```sh
    uv run python -m kedalion.lerobot_adapters.block1_hw calibrate --bus follower_left --supervising-human "$SUPERVISOR" --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION"
    uv run python -m kedalion.lerobot_adapters.block1_hw calibrate --bus follower_right --supervising-human "$SUPERVISOR" --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION"
    uv run python -m kedalion.lerobot_adapters.block1_hw calibrate --bus leader_left --supervising-human "$SUPERVISOR" --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION"
    uv run python -m kedalion.lerobot_adapters.block1_hw calibrate --bus leader_right --supervising-human "$SUPERVISOR" --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION"
    uv run python -m kedalion.lerobot_adapters.block1_hw snapshot --evidence-dir "$ARCHIVE/block1/calibration" --run-id block1-calibration-1
    git add calibration exit/block1-01-calibration.json
    git commit -m "chore(block1): freeze calibration hashes"
    ```

    Follow the centering and torque-off hand-sweep prompts in `calibration-sop.md`. The wrapper
    keeps the armed D-08 heartbeat running during the interactive calibration pause. Snapshot
    produces `block1-01-calibration` and the four calibration JSONs plus manifest. Any later
    recalibration opens a new dataset epoch. Identify each unit passively with torque off.
    Measure the owner-file XYZ first, then reproduce each supported pose when prompted;
    every support must be reproducible. Use at least 8 fit + 8 held-out poses (D-Q owner
    minimum from sim-only trials; pose content per D-P): three full
    horizontal extensions at about -30, 0 and +30 degrees pan; the wrist_flex +90 and -90
    references; and three other poses, at least two varying shoulder_lift, elbow_flex and
    wrist_flex. Label the fitted extensions `extension: true` and use pairwise different pan
    readings. All four fitted joints, including shoulder_pan, must vary across the held-out
    poses; include at least one held-out extension labelled `extension: true`. Flag every
    held-out pose `validation: true`; they are excluded from fitting. No two captured
    postures may agree within one encoder step on all five arm joints; the jaw is not
    compared. Use a method with about
    3 mm per-axis error or better; 5 mm does not reliably pass the reviewed sim-only trials.
    The roughly 3 mm per-axis figure covers everything between the true gripperframe and the
    number in the owner file: reading error, pose-reproduction error between measurement and
    capture, and base-datum (origin and axes) transfer error. A datum origin offset shifts
    every target equally, and the gate has no check for it. In the owner's sim-only run-6
    review (8 fit + 8 held-out), 3 mm per-axis error at each pose plus a 5 mm origin offset
    gave accepted maps up to about 16–17 mm at unseen keypoints; datum rotation error was not
    modelled. Establish the datum once per follower, photograph it, and measure every pose
    from that same datum.
    After capture, `validate_captured_postures` refuses for diversity in three cases only:
    (a) one of the four fitted joints reads exactly the same at every held-out pose; (b) no
    three fit extensions have pairwise different `shoulder_pan` readings; (c) two captured
    postures agree within one encoder step (Table 1.11) on all five arm joints. The jaw is
    not compared. None of these checks measures geometric spread. That comes from the planned
    fit extensions at about −30°, 0° and +30° pan and from the sign and residual checks.
    Apart from the pan check in (b), the code checks only that `extension` labels are
    booleans and that there are enough of them (at least three fit, at least one held-out).
    It never checks that a labelled pose is a full horizontal extension, so label each pose
    truthfully.
    On refusal, add the listed poses rather than remeasure more precisely. Wrist-flex references
    must read on opposite sides of zero. Read `wrist_roll_marks_deg.neutral` and `.positive_90`
    at the physical neutral and marked +90-degree roll (D-M); XYZ never identifies roll.
    Separately measure model-space jaw angles at calibrated 0 and 100 with a protractor:
    model jaw-hinge zero is the CAD moving-body q=0 orientation, not the closed position.
    Use commissioning.md's hinge-plane zero-ray method; never copy nominal endpoint values.

    Establish the CAD base axes, locate the shoulder-pan rotation center, and subtract
    (0.0388353,0,0.0624) m to locate the MJCF base origin. Measure the fixed gripperframe
    point at (0.012,-0.000218,-0.098127) m in the gripper body, not an arbitrary tip/marker;
    commissioning.md gives its offset from the fixed-jaw tip and cites so101.xml's body/site.
    These vectors identify datums, not the measurements to put in the owner file. Preserve
    photos, physical marks, jaw endpoint angles and repeatable supports. Rearm before each
    torque-off, read-only command:

    ```sh
    uv run python -m kedalion.lerobot_adapters.block1_hw joint-map --bus follower_left --measurements "$ARCHIVE/joint-map-left-measurements.json" --evidence-dir "$ARCHIVE/joint-map-left" --run-id map-left-1 --supervising-human "$SUPERVISOR" --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION"
    uv run python -m kedalion.lerobot_adapters.block1_hw joint-map --bus follower_right --measurements "$ARCHIVE/joint-map-right-measurements.json" --evidence-dir "$ARCHIVE/joint-map-right" --run-id map-right-1 --supervising-human "$SUPERVISOR" --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION"
    ```

    Produces `block1-17-joint-map-left/right`. D-P replaces D-O: PASS is based on position
    evidence, with <=15 mm residual at every fit and held-out pose. Sign alternatives are
    refit on the fit poses; a candidate within 2 x 15 mm of the best predictions at every
    fit pose, or one passing all held-out residuals, refuses. The second-best candidate is
    reported. The informational offset_report is labelled "not a bound", not_a_bound: true;
    it does not bound coupled offsets. The exit/report label is "position-validated map:
    <= 15 mm at N fit and M held-out poses (Table 9), cage keypoints reported".

    The report retains predicted/measured gripperframe positions and residuals separately
    for fit and held-out poses, plus every cage keypoint's predicted position at each
    held-out pose. Jaw tips and camera mount corners are reported, not separately gated.
    A larger measurement error can still move an observation toward a biased fitted map;
    the owner accepted this non-monotone limitation. This validates the sampled positions,
    not few-degree offsets or all unmeasured poses.
    A sign refusal can happen even when every fit and held-out residual of the best candidate
    is within 15 mm. Either of two alternatives triggers it: one whose refitted predictions
    lie within 2 × 15 mm of the best candidate's predictions at every fit pose, or one whose
    held-out residuals are all within 15 mm. This happens when the poses barely move a joint
    the refusal names. Any of the four fitted joints can be named, including `shoulder_pan`
    when the fit pan readings differ by only a few encoder steps. Adding only held-out poses
    does not clear the first kind, because it depends only on the fit poses. The remedy is to
    add the listed poses: fit poses that move the named joints, plus held-out poses that move
    them too. Held-out poses must stay at least as many as fit poses, so each added fit pose
    also needs an added held-out pose.

    A refusal after capture seals the captures and diagnostics and writes no exit record.
    The re-run needs a new `--evidence-dir` (the command refuses an existing one) and
    captures every pose again. Also give it a new `--run-id` so each attempt can be traced;
    this is advice only: the code does not check run-id reuse. Re-run command (left shown;
    every other argument unchanged):

    ```sh
    uv run python -m kedalion.lerobot_adapters.block1_hw joint-map --bus follower_left --measurements "$ARCHIVE/joint-map-left-measurements.json" --evidence-dir "$ARCHIVE/joint-map-left-2" --run-id map-left-2 --supervising-human "$SUPERVISOR" --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION"
    ```

    PASS freezes the map with its evidence reference/version. Missing measurements or a
    FAIL are a STOP. A refusal after capture is not a STOP: change the pose set as the
    refusal message says (for a sign or excitation refusal, add the listed poses), then
    re-run with a new `--evidence-dir` and `--run-id` using the re-run command in this step.
    The S6 limiter and cage require the matching PASS for each
    physical unit, calibration and model. Powered cage acceptance uses fresh poses later;
    it is not a prerequisite for these read-only observations.
    In the owner's sim-only run-6 review (8 fit + 8 held-out, 3 mm per-axis error), 1/1,395
    passing maps (Wilson 95% 0.01–0.40%) exceeded 15 mm at an unseen keypoint, reaching
    17.5 mm at a jaw tip. Step 25 later measures only the gripperframe, at three or more fresh
    poses per follower, with the frozen map and no refit. Like this gate, step 25 samples
    poses: neither bounds unsampled poses, and neither measures the jaw-tip or camera
    keypoints. Supervision stays in force.

17. **D-06 pose-source bench — EEM acceptance record.** Compare rigid iPhone/ARKit and the
    multi-face ArUco solid against ChArUco ground truth, ten demonstrations of 45–60 s per
    option (Table 10b). Apply the measured TCP lever arm. The selected option must meet p95
    <= 3.3 mm and <= 3.3°, no tracking loss > 1/6 s, and drift <= 5 mm at 60 s (design 3.11).
    Preserve both options' traces, transforms, ground truth, metrics and choice rationale:

    ```sh
    uv run kedalion exit seal --evidence-dir "$ARCHIVE/pose-source-bench" --value failed_checks="$POSE_FAILED_CHECKS" --attach "$POSE_REPORT" --attach "$POSE_TRACE" --attach "$POSE_GROUND_TRUTH" --attach configs/bringup/freeze_rules.yaml
    uv run kedalion exit record --criterion block1-00a-pose-source-bench --threshold 0 --comparator '==' --unit 'failed checks' --label 'doc-stated design 3.11 D-06 and Table 10b' --measured "$POSE_FAILED_CHECKS" --run-id block1-pose-bench-1 --supervising-human "$SUPERVISOR" --evidence-dir "$ARCHIVE/pose-source-bench"
    ```

    Produces `block1-00a-pose-source-bench`. Full recording-camera ChArUco intrinsics and the
    Phase-2 camera-pose contract, table registration and extrinsics remain Phase-2 items; this
    acceptance comparison does not complete that pipeline.

18. **Payload acceptance — authorized pre-EEM capture.** Verify the 12 V C018 followers and
    complete mounted EEM/payload identity. With torque off, support each arm just below
    horizontal. `LIFT_DEG` is the measured signed shoulder step that clears the support and
    leaves unsupported horizontal extension; observe from outside the zone. Rearm and run:

    ```sh
    uv run python -m kedalion.lerobot_adapters.torque_hw payload-gate --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION" --supervising-human "$SUPERVISOR" --evidence-dir "$ARCHIVE/payload-gate" --run-id block1-payload-1 --lift-deg "$LIFT_DEG"
    ```

    Produces `block1-00b-payload-gate`: at least 60 s held on both followers, shoulder_lift
    `Present_Load` <= 60% (Table 10b). It checks configured torque ceilings, sets/read-backs RAM
    `Torque_Limit`, writes no EEPROM and uses the commissioning FK speed bound. Record the
    actual post-calibration worst-pose current now as `S14_WORST_POSE`, along with unsupported
    pose photos/video. Owner EEM review must check the pose and payload, not just numeric PASS.
    An independent capture may instead use the explicit `exit seal` / `exit record` payload
    procedure in `commissioning.md`, before a PASS exists; never run both record-writing paths.

19. **EEM sign-off and freeze — owner STOP.** Obtain the owner's EEM sign-off in chat for
    D-05/D-06/D-16, finger/jaw choice, Hex-Nut drawing and mounting contract. Both acceptance
    records must PASS; code cannot supply this sign-off. Then:

    ```sh
    uv run kedalion exit seal --evidence-dir "$ARCHIVE/eem-freeze" --value open_items="$EEM_OPEN_ITEMS" --attach exit/block1-00a-pose-source-bench.json --attach exit/block1-00b-payload-gate.json --attach "$EEM_SIGNOFF" --attach "$EEM_DRAWING" --attach "$PAYLOAD_POSE_EVIDENCE"
    uv run kedalion exit record --criterion block1-00-eem-freeze --threshold 0 --comparator '==' --unit 'open items' --label 'doc-stated design 3.15 EEM freeze' --measured "$EEM_OPEN_ITEMS" --run-id block1-eem-1 --supervising-human "$SUPERVISOR" --evidence-dir "$ARCHIVE/eem-freeze"
    ```

    Produces `block1-00-eem-freeze`. All following powered Block-1 commands require it.

20. **Factory-value hold load and tip force.** These early captures run on
    factory protection values because their results are needed before register commissioning.
    Before each capture the adapter prints a read-only follower EEPROM diff against
    `registers.yaml` and seals it with the evidence; mismatches are disclosed without refusing
    or silently commissioning EEPROM. Rearm separately for each command; S5 applies:

    ```sh
    uv run python -m kedalion.lerobot_adapters.torque_hw hold-load --lift-deg "$LIFT_DEG" --supervising-human "$SUPERVISOR" --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION" --evidence-dir "$ARCHIVE/block1/hold-load" --run-id block1-hold-load-1
    uv run python -m kedalion.lerobot_adapters.torque_hw tip-force --supervising-human "$SUPERVISOR" --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION" --evidence-dir "$ARCHIVE/block1/tip-force" --run-id block1-tip-force-1
    uv run python -m kedalion.bringup.torque_caps torque --hold-evidence "$ARCHIVE/block1/hold-load" --force-evidence "$ARCHIVE/block1/tip-force" --frozen-by "$OPERATOR"
    ```

    Produces RECORDED `block1-10-hold-load` and `8e-row10-01-gripper-pinch`; the freezes derive
    session torque limits from both followers. Retain the static position errors for the
    tracking freeze after the reviewer-kept pilot; tracking is log-only until then. Follow torque-off
    placement prompts: hold the heaviest accepted object at horizontal extension, or close
    only the gripper on the scale-supported dowel. Table 8a S7 tests settings 300/400/500 at
    30/55/80 mm; stop increasing after 20 N is exceeded. If even 300 exceeds 20 N, fit the
    specified TPU pads and repeat failed evidence before freezing. An arm holding requirement
    above its configured ceiling refuses. Stage the exact changed configs, freeze log and
    records after reviewing the sealed measurements.

21. **Rest pose capture and freeze.** On the padded fixture, each follower holds for the
    configured 10,000 periods with no hand in the powered envelope. The read-only EEPROM
    diff is printed/sealed; these are still factory protection values:

    ```sh
    uv run python -m kedalion.lerobot_adapters.rest_hw --supervising-human "$SUPERVISOR" --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION" --evidence-dir "$ARCHIVE/block1/rest-pose" --run-id block1-rest-pose-1
    uv run python -m kedalion.bringup.rest_pose --evidence-dir "$ARCHIVE/block1/rest-pose" --frozen-by "$OPERATOR"
    ```

    Produces RECORDED `block1-11-rest-pose`; freezes rest/stillness/PARK thresholds. Drift
    refuses the exit record; improve the supporting fixture and repeat the capture. Review
    and commit the changed `limits.yaml`, freeze log and record before PARK-dependent trials.

22. **Grasp current and pinch freeze.** Each named S5-approved object is measured on both
    grippers. Other motors stay off, and object placement follows the torque-off prompts.
    The TELEOP gripper torque limit must already be frozen; EEPROM remains at the disclosed
    factory protection values:

    ```sh
    uv run python -m kedalion.lerobot_adapters.grasp_hw --object "<task object>" --trials <owner trial count> --supervising-human "$SUPERVISOR" --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION" --evidence-dir "$ARCHIVE/block1/grasp-current" --run-id block1-grasp-current-1
    uv run python -m kedalion.bringup.pinch --evidence-dir "$ARCHIVE/block1/grasp-current" --frozen-by "$OPERATOR"
    ```

    Repeat `--object` for every task object in this one capture. Produces RECORDED
    `S10-01-grasp-current`, freezes the class-C latch and gripper protection values, and
    seals the read-only EEPROM diffs. Opposite closing directions refuse the freeze and
    need the owner's mechanical/calibration decision; do not guess a common direction.

23. **Owner protection values — Task 7.45 STOP.** The owner supplies the four Table 2 choices;
    their ranges do not supply a default. With those actual inputs:

    ```sh
    uv run python -m kedalion.bringup.owner_ranges record --protection-current <300-350> --protective-torque <20-35> --overload-torque <60-70> --gripper-protection-time <30-100> --owner "$OPERATOR" --evidence-dir "$ARCHIVE/block1/owner-ranges" --run-id block1-owner-ranges-1
    uv run python -m kedalion.bringup.owner_ranges freeze --evidence-dir "$ARCHIVE/block1/owner-ranges"
    ```

    Produces RECORDED `block1-13-owner-ranges` and a register config-version bump. Until this
    and the preceding measurements are frozen, register commissioning must refuse missing
    values. Commit only `configs/safety/registers.yaml`, the changed pinch/limits configs,
    `configs/freeze_log.jsonl` and the explicitly named measurement records as applicable.

24. **All four register buses — commissioning, power cycle and read-back.** Torque off,
    arms on the pads, global human/zone/session/arming prerequisites. Each command selects
    the role by bus name, so leader buses use the leader manifest in the same YAML:

    ```sh
    uv run python -m kedalion.lerobot_adapters.block1_hw commission-write --bus follower_left --manifest configs/safety/registers.yaml --supervising-human "$SUPERVISOR" --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION"
    uv run python -m kedalion.lerobot_adapters.block1_hw commission-write --bus follower_right --manifest configs/safety/registers.yaml --supervising-human "$SUPERVISOR" --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION"
    uv run python -m kedalion.lerobot_adapters.block1_hw commission-write --bus leader_left --manifest configs/safety/registers.yaml --supervising-human "$SUPERVISOR" --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION"
    uv run python -m kedalion.lerobot_adapters.block1_hw commission-write --bus leader_right --manifest configs/safety/registers.yaml --supervising-human "$SUPERVISOR" --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION"
    ```

    Rearm before each command. After the writes, press e-stop and power-cycle both 12 V and
    5 V supplies; wait for supply LEDs off, restore power and rearm. Read all four buses:

    ```sh
    uv run python -m kedalion.lerobot_adapters.block1_hw readback --bus follower_left=configs/safety/registers.yaml --bus follower_right=configs/safety/registers.yaml --bus leader_left=configs/safety/registers.yaml --bus leader_right=configs/safety/registers.yaml --supervising-human "$SUPERVISOR" --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION" --evidence-dir "$ARCHIVE/block1/registers" --run-id block1-registers-1
    ```

    Produces `block1-02-register-readback`. At every later session start, after its S2 test
    and rearming, repeat the readback command with `--per-session --run-id "$SESSION"` and
    `--evidence-dir "$ARCHIVE/sessions/$SESSION/register-readback"`; this produces
    `S7-01-register-readback` in that session. LeRobot configure rewrites several values;
    drivers restore the manifest and selected RAM mode, read back again and retain each
    snapshot before the first action. Any mismatch refuses streaming.

25. **Cage-pose teleop and FK acceptance.** If this session could enter the optional D-V replay study, freeze the [replay specification](../protocols/replay-residual.md) before starting it. If the pilot is its first included session, freeze before step 30. For cage acceptance, first weigh each built follower and replica,
    measure reach/jaw opening and base-to-base transform, and fill the mass audit, payload
    and base transform in `configs/sim/cage.yaml`; passive joint maps were identified in
    step 16. Seal photographs and readings. Camera receipts, rig indices, complete
    photometric settings, codec freeze, calibration, S2/S7 and register/rest freezes
    are prerequisites; tracking remains log-only before the pilot. Read grey-card lux with the step lamp off/on while torque is off.
    Use a throwaway recording id for commissioning poses, never training data:

    ```sh
    uv run --with macuvc==0.1.0 python -m kedalion.lerobot_adapters.record_driver record --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION" --supervising-human "$SUPERVISOR" --repo-id "local/kd_cage_$SESSION" --dataset-root "$ARCHIVE/datasets/kd_cage_$SESSION" --task "commissioning cage poses" --episodes <owner pose count> --commissioning
    ```

    `--commissioning` enforces the Table 8a S6 keypoint step <= 0.25 m/s divided by loop
    rate. Do not turn on `--cage` for initial acceptance before the cage itself is measured.
    At three or more poses per follower, including full horizontal extension and wrist_flex
    near +/-90°, record sidecar joint positions and gripper-frame XYZ measured from outside
    the envelope (e.g. photographed grid). CSV header:

    ```text
    shoulder_pan.pos,shoulder_lift.pos,elbow_flex.pos,wrist_flex.pos,wrist_roll.pos,gripper.pos,x_m,y_m,z_m
    ```

    Compute both residuals from the fresh measurements and frozen unit maps. Set
    `MASS_BASE_REPORT` to the mass and base measurement report. The FK report records
    the engine that evaluated both pose sets and the larger of the two residuals.

    ```sh
    uv run python -m kedalion.bringup.fk_check --left poses_left.csv --right poses_right.csv > cage_acceptance.json &&
    MAX_RESIDUAL_MM=$(uv run python -c "import json; print(json.load(open('cage_acceptance.json'))['max_residual_mm'])") &&
    uv run kedalion exit seal --evidence-dir "$ARCHIVE/block1/cage" --value max_residual_mm="$MAX_RESIDUAL_MM" --attach cage_acceptance.json --attach poses_left.csv --attach poses_right.csv --attach configs/sim/cage.yaml --attach configs/sim/joint_mapping.yaml --attach "$MASS_BASE_REPORT" &&
    uv run kedalion exit record --criterion block1-06-cage-acceptance --threshold 15 --comparator '<=' --unit mm --label 'doc-stated appendix Table 9 kill criterion 1' --measured "$MAX_RESIDUAL_MM" --run-id block1-cage-1 --evidence-dir "$ARCHIVE/block1/cage"
    ```

    `MAX_RESIDUAL_MM` is the larger actual residual. Produces `block1-06-cage-acceptance`;
    commit the measured sim configs and record. Two days without reaching 15 mm invokes
    Table 9's owner-reviewed joint-space-only fallback, not a fabricated FK PASS. Preserve
    the complete commissioning teleop sidecars as commissioning evidence only; their
    `COMMISSIONING_FK` flags exclude them from the commissioned velocity-peak freeze.

26. **Complete S14 power evidence after the first teleop.** Measure connector temperature
    after ten minutes of teleop; preserve elapsed duration and actual temperature. Combine
    it with first-application inrush (step 11), post-calibration worst-pose current (step 18)
    and the completed wiring inspection. No unspecified current/temperature threshold is
    invented: `POWER_FAILED_CHECKS` is the owner-reviewed Table 8a S14 checklist result.

    ```sh
    uv run kedalion exit seal --evidence-dir "$ARCHIVE/block1/power" --value failed_checks="$POWER_FAILED_CHECKS" --attach "$S14_INRUSH" --attach "$S14_WORST_POSE" --attach "$S14_CONNECTOR_TEMPERATURE" --attach "$WIRING_CHECKLIST"
    uv run kedalion exit record --criterion S14-01-power-bringup --threshold 0 --comparator '==' --unit 'failed checks' --label 'doc-stated appendix Table 8a S14' --measured "$POWER_FAILED_CHECKS" --run-id block1-power-1 --supervising-human "$SUPERVISOR" --evidence-dir "$ARCHIVE/block1/power"
    ```

    Produces `S14-01-power-bringup`. Its completed record cannot be required before the first
    teleop that supplies its final observation; wiring inspection is required before power.

27. **S3 drop test before relay-death trials.** Under the global supervised procedure, cut
    power at full reach over the padded table first with empty gripper, then with the
    heaviest S5-approved object. Record the videos and landing-zone observations. Never put
    a hand into the powered envelope:

    ```sh
    uv run kedalion exit seal --evidence-dir "$ARCHIVE/block1/drop" --value failed_checks="$DROP_FAILED_CHECKS" --attach "$DROP_EMPTY_VIDEO" --attach "$DROP_LOADED_VIDEO" --attach "$DROP_REPORT"
    uv run kedalion exit record --criterion S3-01-drop-test --threshold 0 --comparator '==' --unit 'failed checks' --label 'doc-stated appendix Table 8a S3 and D-08' --measured "$DROP_FAILED_CHECKS" --run-id block1-drop-1 --supervising-human "$SUPERVISOR" --evidence-dir "$ARCHIVE/block1/drop"
    ```

    Produces `S3-01-drop-test`. Each power cut requires fresh arming; start a new session
    and S2/S7 before fault-injection runs.

28. **Row-6 bus-loss injection — 20 sessions.** Owner decision D-E is the inline disconnect
    in the motor 2–3 lead, operated from outside the 0.55 m zone, with links 3–6 supported.
    With S14 injection at servo 4, motors 3–6 stay powered and uncommandable after the data
    lead opens; the forearm settles only after the e-stop. The appendix statement
    "links 3–6 lose power" is inconsistent with S14. The owner builds and verifies the
    disconnect; it is **unverified**. Follow ADR-0004 and commissioning.md.
    In each new session, establish S2/S7 and arm, then start:

    ```sh
    uv run python -m kedalion.lerobot_adapters.selftest hold --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION" --supervising-human "$SUPERVISOR" --work-dir "$ARCHIVE/row6/$SESSION"
    ```

    Operate the external switch/connector; observe HOLD then FAULT_LATCHED and retain a
    subsequent completed observation tick to bound transition time. Press e-stop and interrupt
    the hold process; reconnect only with power off. No hand enters a powered envelope. One
    trial per session, 20 sessions. Make archive file `row6-inputs.tsv` with one actual sidecar
    path and paired transitions path per line, tab separated; then score offline:

    ```sh
    ROW6_ARGS=()
    while IFS=$'\t' read -r sidecar transitions; do ROW6_ARGS+=(--sidecar "$sidecar" --transitions "$transitions"); done < "$ARCHIVE/row6-inputs.tsv"
    uv run python -m kedalion.bringup.injection_logs --row 6 "${ROW6_ARGS[@]}" --session-dir "$ARCHIVE/row6" --session-id row6-aggregate --supervising-human "$SUPERVISOR" --run-id block1-row6-1 --evidence-dir "$ARCHIVE/row6-evidence"
    ```

    Produces `8e-row6-01-servo-bus-loss`; requires HOLD within two ticks plus two measured
    timeouts, FAULT_LATCHED within five ticks, zero goal writes after the first failed read,
    and all 20 trials. Later sidecar siblings are included so shutdown writes cannot be hidden.

29. **Policy/control death and thermal commissioning — rows 7/8/9.** Run after rest freeze
    and S3 PASS. Each powered invocation needs the global arming/session conditions; use
    fresh work directories and preserve every failed trial. Row 7 runs twenty seeded deaths
    in-process with ACK/resume between trials:

    ```sh
    uv run python -m kedalion.lerobot_adapters.selftest policy-death --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION" --supervising-human "$SUPERVISOR" --work-dir "$ARCHIVE/row7-work" --seed <seed>
    uv run python -m kedalion.lerobot_adapters.selftest record --row 7 --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION" --supervising-human "$SUPERVISOR" --work-dir "$ARCHIVE/row7-work" --evidence-dir "$ARCHIVE/row7" --run-id block1-row7-1
    ```

    Row 8: in one terminal start hold, then in another run relay with the printed PID. The
    observer kills the control process, polls until power loss and asks about landing on the
    pad. Preserve the video. Repeat twenty trials with a fresh session and arming each time:

    ```sh
    uv run python -m kedalion.lerobot_adapters.selftest hold --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION" --supervising-human "$SUPERVISOR" --work-dir "$ARCHIVE/row8-work"
    uv run python -m kedalion.lerobot_adapters.selftest relay --pid <printed pid> --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION" --supervising-human "$SUPERVISOR" --work-dir "$ARCHIVE/row8-work" --seed <trial seed>
    uv run python -m kedalion.lerobot_adapters.selftest record --row 8 --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION" --supervising-human "$SUPERVISOR" --work-dir "$ARCHIVE/row8-work" --evidence-dir "$ARCHIVE/row8" --run-id block1-row8-1
    ```

    Row 9: measure ambient temperature, lower only the host test PARK threshold to ambient
    +5 C as the command does, teleoperate until PARKED; never heat a servo to 70 C. Twenty
    trials, with the global session/rearming conditions and a fresh session after each fault:

    ```sh
    uv run python -m kedalion.lerobot_adapters.selftest thermal --ambient-c <measured ambient C> --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION" --supervising-human "$SUPERVISOR" --work-dir "$ARCHIVE/row9-work" --seed <trial seed>
    uv run python -m kedalion.lerobot_adapters.selftest record --row 9 --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION" --supervising-human "$SUPERVISOR" --work-dir "$ARCHIVE/row9-work" --evidence-dir "$ARCHIVE/row9" --run-id block1-row9-1
    ```

    Record after all trials, not after each line of this example. Produces
    `8e-row7-01-policy-process-death`, `8e-row8-01-control-process-death` and
    `8e-row9-01-thermal-guard`; late/early/missing reactions and counts below twenty fail.

30. **Pilot collection and review.** Start a fresh S2/S7 session; camera/photometric/codec,
    registers and rest pose are already frozen. Tracking runs log-only and Gate 1 retains the
    no-load prior until the kept pilot supplies the new bounds. Record without `--commissioning`. Before connect read the
    grey-card lamp-off/on lux with arms torque off. Collect enough episodes that the reviewer
    retains at least ten episodes and at least 10,000 ticks for Task 7.50:

    ```sh
    uv run --with macuvc==0.1.0 python -m kedalion.lerobot_adapters.record_driver record --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION" --supervising-human "$SUPERVISOR" --repo-id "local/kd_pilot_$SESSION" --dataset-root "$ARCHIVE/datasets/kd_pilot_$SESSION" --task "<Task 1 task text>" --episodes <pilot episode count>
    ```

    Right arrow ends an episode, left arrow re-records, Esc ends the run; none is an arm stop.
    The driver writes sidecars, register snapshots, transitions, `photometric_lock.json` and
    `gate1_ledger.jsonl`. Pilot episodes remain CONDITIONAL while pilot thresholds are TBD.
    The owner watches every episode and writes the `review.json` keep/reject mapping accepted
    by Task 7.39. Set `PILOT_SESSION` to this actual session id and retain it. Do not equate
    ten episodes with 10,000 ticks: ten 25 s episodes at 30 Hz provide only 7,500 ticks.

    If any connect in the pilot session reports a register mismatch, end the session and
    record the pilot in a new session directory. A sealed mismatch read-back refuses step 32;
    do not keep using that directory after repairing the mismatch.

31. **Gate-1 pilot freeze — Task 7.39.** Measure false rejects against the same reviewed pilot:

    ```sh
    uv run python -m kedalion.bringup.pilot_freeze measure --session-dir "$ARCHIVE/sessions/$PILOT_SESSION" --review "$ARCHIVE/sessions/$PILOT_SESSION/review.json" --evidence-dir "$ARCHIVE/block1/gate1-pilot" --run-id block1-gate1-pilot-1
    uv run python -m kedalion.bringup.pilot_freeze freeze --evidence-dir "$ARCHIVE/block1/gate1-pilot" --frozen-by "$OPERATOR"
    ```

    Produces RECORDED `block1-09-gate1-pilot`; freezes per-joint leader spike and task median
    duration thresholds with a Gate-1 version bump. Read `false_reject_rate` and every listed
    finding; Table 6 supplies no target rate to guess. Pilot episodes retain their original
    ledger verdicts and are never silently promoted or used as the admitted training set.

32. **Pilot-derived tracking and follower peak — after Task 7.39.** Use only reviewer-kept
    pilot sidecars recorded without `--commissioning`, together with the sealed Task 7.40
    static hold capture. A `COMMISSIONING_FK` tick refuses the peak measurement. Retain the
    no-load prior until these pilot inputs exist. Tracking excludes grippers: class-C pinch
    governs the jaw, including contact with an object. Zero static error is allowed (D-L);
    tracking.json lists static_below_step motors and retains the encoder-step bound floor.
    Task 7.39 seals the session register read-backs; tracking freeze refuses missing profiles.

    ```sh
    uv run python -m kedalion.bringup.speed_caps tracking --hold-evidence "$ARCHIVE/block1/hold-load" --pilot-evidence "$ARCHIVE/block1/gate1-pilot" --evidence-dir "$ARCHIVE/tracking-error" --run-id block1-tracking-error-1 --frozen-by "$OPERATOR"
    uv run python -m kedalion.bringup.commissioned_peak measure --session-dir "$ARCHIVE/sessions/$PILOT_SESSION" --review "$ARCHIVE/sessions/$PILOT_SESSION/review.json" --evidence-dir "$ARCHIVE/commissioned-peak" --run-id block1-commissioned-peak-1
    uv run python -m kedalion.bringup.commissioned_peak freeze --evidence-dir "$ARCHIVE/commissioned-peak" --frozen-by "$OPERATOR"
    ```

    Tracking uses the maximum of 1.5 times static holding error, 1.5 times pilot p99.9
    in-motion previous-goal error, and one encoder step (360/4095 degrees, Table 1.11; D-F).
    **D-G / tracking-profile STOP before AUTONOMOUS runs:** this bound comes from
    TELEOP-register pilot data (Acceleration 254), but AUTONOMOUS uses Acceleration 100,
    which adds lag (Table 2). Unless D-G option (a) is chosen, the owner must decide how
    AUTONOMOUS-profile in-motion error is sampled. No sampling rule is assumed.
    RECORDED `block1-18-tracking-error` binds its source evidence; its versioned freeze
    enables class-A HOLD for arm joints. TELEOP/SHADOW allow log-only
    tracking beforehand; AUTONOMOUS refuses until frozen. The peak measurement produces
    RECORDED `block1-17-commissioned-peak`, freezes `follower_commissioned_peak_deg_s` to
    1.25 times the observed peak abs(Δq)/Δt and bumps the Gate-1 version (Table 6; D-H).
    Grippers are excluded, and Gate 1 does not apply that factor twice. Both freezes precede
    the admitted dataset; review and commit the named changed configs and records.

    If any connect in the pilot session reports a register mismatch, end the session and
    record the pilot in a new session directory. A sealed mismatch read-back refuses step 32;
    do not keep using that directory after repairing the mismatch.

33. **Task 7.50 speed-cap freeze — before final injection or SHADOW evidence.** Use only the
    reviewer-kept pilot, at least ten episodes and 10,000 ticks:

    ```sh
    uv run python -m kedalion.bringup.speed_caps measure --session-dir "$ARCHIVE/sessions/$PILOT_SESSION" --review "$ARCHIVE/sessions/$PILOT_SESSION/review.json" --evidence-dir "$ARCHIVE/speed-caps" --run-id block1-speed-caps-1
    uv run python -m kedalion.bringup.speed_caps freeze --evidence-dir "$ARCHIVE/speed-caps" --frozen-by "$OPERATOR"
    ```

    Produces RECORDED `block1-16-speed-caps`; freezes per-motor TELEOP 1.5×p99.9 delta caps,
    derives AUTONOMOUS using its shipped ratio and bumps `limits.yaml` version. PARK and
    RECOVERY retain arm 1.0 degrees/tick and gripper 5 units/tick (Table 8b/8c), not a ratio
    of measured TELEOP. A derived cap above that mode's measured Table 2 `Goal_Velocity`
    ceiling refuses freeze and STOPs for owner review; do not clip it. A worst-case pilot
    distance to rest plus still time above `park.timeout_s` also refuses and STOPs. It
    invalidates the warning threshold for subsequent Task 7.49 measurement.
    At the Goal_Velocity ceiling STOP, resolve with D-G: the owner can re-record the pilot
    within the envelope, use owner-approved explicit caps at the ceiling, or change Table 2's
    Goal_Velocity. No option is selected or applied automatically. Zero/unmeasured
    motor motion is a refusal, not permission to invent a floor. Review/commit config and
    freeze log before collecting evidence under these caps.

    Immediately run the report-only dry run on the same kept pilot; it writes no exit record
    and cannot freeze the warning. Both normal measurement and freeze refuse before Task 7.50:

    ```sh
    uv run python -m kedalion.bringup.clamp_warning measure --dry-run --session-dir "$ARCHIVE/sessions/$PILOT_SESSION" --review "$ARCHIVE/sessions/$PILOT_SESSION/review.json"
    ```

    **D-G STOP if `capped` is true, before the 100-episode dataset.** The owner must choose
    between recording within the AUTONOMOUS envelope (both TELEOP caps and Goal_Velocity
    equal AUTONOMOUS during collection), or raising AUTONOMOUS caps and Goal_Velocity toward
    TELEOP. Neither option is implemented or presumed. Preserve the report for this decision.

34. **Task 1 admitted dataset — at least 100 PASS episodes.** In a new S2/S7 session, record
    ten admitted episodes per cell across ten cells (design 3.14, Table 4a). Choose a saved
    count allowing for the measured rejection rate, repeat any cell whose episode is not PASS,
    and stop only after the required admitted coverage. Before the first episode,
    create the ten-cell plan for the actual session, set `CELL_PLAN` to that file
    and retain its printed `CELL_PLAN_SHA` independently. Record each saved
    original episode ID and its observed cell, including quarantined episodes.
    [Cell plan and metadata format](../protocols/stage-a-cell-coverage.md)

    ```sh
    shasum -a 256 "$CELL_PLAN"
    ```

    ```sh
    uv run --with macuvc==0.1.0 python -m kedalion.lerobot_adapters.record_driver record --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION" --supervising-human "$SUPERVISOR" --repo-id "local/kd_task1_$SESSION" --dataset-root "$ARCHIVE/datasets/kd_task1_$SESSION" --task "<Task 1 task text>" --episodes <saved episode count>
    ```

    Preserve the data card with cell, lighting, object, operator and calibration evidence;
    set `TRAIN_SESSION`, `TRAIN_REPO_ID` and `TRAIN_ROOT` to this actual immutable dataset.
    After closing, fill `session_metadata.json.episode_cells` from the worksheet,
    including `plan_sha256`, then retain `CELL_METADATA_SHA` independently using
    `shasum -a 256 "$ARCHIVE/sessions/$TRAIN_SESSION/session_metadata.json"`.
    Step 38 reads these pinned bytes before launching Stage A. The standard
    Task 7.52 card and RECORDED exit still belong to step 44.
    Gate-1 PASS alone is admitted. An early-ending session begins a new dataset/count; no
    hidden `--resume` changes to a checkpoint's training inputs. Repeat D-18 bytes arithmetic
    on actual saved data, and complete its immutable snapshot and backup.

35. **Task 7.49 warning freeze and S9 gripper gap.** After Task 7.50 and the 100-episode
    admitted dataset, replay AUTONOMOUS caps for the warning rule:

    ```sh
    uv run python -m kedalion.bringup.clamp_warning measure --session-dir "$ARCHIVE/sessions/$TRAIN_SESSION" --evidence-dir "$ARCHIVE/clamp-warning" --run-id block1-clamp-warning-1
    uv run python -m kedalion.bringup.clamp_warning freeze --evidence-dir "$ARCHIVE/clamp-warning" --frozen-by "$OPERATOR"
    uv run python -m kedalion.bringup.gripper_gap measure --session-dir "$ARCHIVE/sessions/$TRAIN_SESSION" --calibration left=calibration/kd_follower_left.json --calibration right=calibration/kd_follower_right.json --evidence-dir "$ARCHIVE/gripper-gap" --run-id block1-gripper-gap-1
    uv run python -m kedalion.bringup.gripper_gap freeze --evidence-dir "$ARCHIVE/gripper-gap" --frozen-by "$OPERATOR"
    ```

    Produces RECORDED `block1-15-clamp-warning` and `block1-14-gripper-gap` and versioned
    freezes. A capped warning report refuses freeze: AUTONOMOUS caps are below demonstrated
    speed; D-G STOP for the owner instead of disabling the warning or changing caps silently. The gripper gap uses
    the minimum demonstrated distance, not a percentile; review its identified episode/tick.
    Missing maps/base/payload, insufficient PASS episodes or no distance within query range
    refuses. Commit the measured configs before final row 2/3, SHADOW and evaluation evidence.

36. **Row-2 natural motion and both synthetic profiles.** With these final cap/config bytes,
    use a new throwaway `record_driver record --commissioning` session as in step 25 to make
    at least twenty natural over-cap actions, isolated enough to stay below saturation.
    A natural over-cap tick reduced by the commissioning FK limiter counts as a missed row-2 trial;
    keep these natural over-cap motions away from FK boundaries. Preserve its raw sidecar as
    `ROW2_NATURAL_SIDECAR`. Then rearm before each self-test:

    ```sh
    uv run python -m kedalion.lerobot_adapters.selftest slew --profile TELEOP --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION" --supervising-human "$SUPERVISOR" --work-dir "$ARCHIVE/row2-teleop" --seed <seed>
    uv run python -m kedalion.lerobot_adapters.selftest slew --profile AUTONOMOUS --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION" --supervising-human "$SUPERVISOR" --work-dir "$ARCHIVE/row2-autonomous" --seed <seed>
    uv run python -m kedalion.bringup.injection_logs --row 2 --sidecar "$ROW2_NATURAL_SIDECAR" --slew-work-dir "$ARCHIVE/row2-teleop" --slew-work-dir "$ARCHIVE/row2-autonomous" --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION" --supervising-human "$SUPERVISOR" --evidence-dir "$ARCHIVE/row2" --run-id block1-row2-1
    ```

    Produces `8e-row2-01-slew-limiter` only from twenty natural plus twenty synthetic trials
    under each profile, with final limits matching. The seeded stub supplies one over-cap
    probe per quiet window; actual RAM profile and caps change, while the commissioning
    state, FK, tracking and saturation guards remain active. No fabricated promotion or
    HW_SESSION is used to enter autonomous operation. Keep failures and use new work folders.

37. **Twenty row-3 jog sessions and twenty chunk trials.** After gripper-gap freeze, run
    one deliberate jog toward a cage face/threshold per fresh S2/S7 session using the complete
    camera/photometric prerequisites and a throwaway dataset:

    ```sh
    uv run --with macuvc==0.1.0 python -m kedalion.lerobot_adapters.record_driver record --cage --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION" --supervising-human "$SUPERVISOR" --repo-id "local/kd_row3_$SESSION" --dataset-root "$ARCHIVE/datasets/kd_row3_$SESSION" --task "commissioning cage jog" --episodes 1
    ```

    A cage HOLD ends that session; take an unsaved attempt from `sidecar/discarded/`, not a
    different successful episode. After twenty jog sessions, run the seeded chunk probes
    from a resting pose inside the cage, in a new session:

    ```sh
    uv run python -m kedalion.lerobot_adapters.selftest cage-chunk --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION" --supervising-human "$SUPERVISOR" --work-dir "$ARCHIVE/row3-chunks" --seed <seed>
    ROW3_ARGS=()
    while IFS= read -r sidecar; do ROW3_ARGS+=(--sidecar "$sidecar"); done < "$ARCHIVE/row3-sidecars.txt"
    uv run python -m kedalion.bringup.injection_logs --row 3 "${ROW3_ARGS[@]}" --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION" --supervising-human "$SUPERVISOR" --evidence-dir "$ARCHIVE/row3" --run-id block1-row3-1 --calibration left=calibration/kd_follower_left.json --calibration right=calibration/kd_follower_right.json --chunk-work-dir "$ARCHIVE/row3-chunks"
    ```

    `row3-sidecars.txt` lists the twenty actual jog sidecars, one path per line. Produces
    `8e-row3-01-virtual-cage` with both kinds. A resting pose outside the cage or inability
    to construct an out-of-cage probe within a chunk refuses; do not weaken the cage to pass.

38. **Table 4c and checkpoint training — no robot.** Use the admitted immutable Task-1 dataset:

    ```sh
    uv sync --extra train
    # Set TRAIN_SEED and TRAIN_STEPS to the chosen study values before the corresponding job.
    uv run python -m kedalion.lerobot_adapters.local_act_train check
    # Retain the printed full digest independently and set BACKBONE_SHA to that digest.
    export BACKBONE_SHA='<verified local Table 4a backbone SHA-256>'
    export LEDGER="$ARCHIVE/sessions/$TRAIN_SESSION/gate1_ledger.jsonl"
    export VIEW="$ARCHIVE/training-view-$TRAIN_SESSION"
    uv run python -m kedalion.bringup.training_view prepare --source "$TRAIN_ROOT" --ledger "$LEDGER" --out "$VIEW"
    # Retain the printed receipt_sha256 independently in the study log, then set it here.
    export VIEW_SHA='<receipt_sha256 from preparation>'
    if test -d "$VIEW/dataset"; then VIEW_ROOT="$VIEW/dataset"; else VIEW_ROOT="$TRAIN_ROOT"; fi
    uv run python -m kedalion.bringup.table4c_cli --repo-id "$TRAIN_REPO_ID" --dataset-root "$VIEW_ROOT" --ledger "$LEDGER" --view-receipt "$VIEW/receipt.json" --view-receipt-sha256 "$VIEW_SHA" --backbone-sha256 "$BACKBONE_SHA" --runs-dir "$ARCHIVE/runs/t4c" --evidence-dir "$ARCHIVE/block1/t4c" --run-id block1-t4c-1 --seed "$TRAIN_SEED"
    uv run --offline --locked --no-sync python -m kedalion.bringup.stage_a_train --dataset-root "$VIEW_ROOT" --session-dir "$ARCHIVE/sessions/$TRAIN_SESSION" --receipt "$VIEW/receipt.json" --receipt-sha256 "$VIEW_SHA" --cell-plan "$CELL_PLAN" --cell-plan-sha256 "$CELL_PLAN_SHA" --metadata-sha256 "$CELL_METADATA_SHA" --backbone-sha256 "$BACKBONE_SHA" --seed "$TRAIN_SEED" --steps "$TRAIN_STEPS" --output-dir "$ARCHIVE/runs/stage-a"
    ```

    Use a closed, immutable source and a fresh output directory. A mixed ledger needs
    enough space for a private dataset copy with selected-episode statistics. Keep
    that copy and the selected IDs together for both jobs. The original retains
    every recorded episode. Both jobs initialize fresh ACT processors. The default
    image preprocessing uses ImageNet mean and standard deviation. The Table 4a
    initializer also needs the approved local ResNet18 weights. A missing or
    changed asset stops the job. [Local backbone procedure](../protocols/offline-act-training.md)

    Table 4c produces RECORDED `block1-03-act-step-time` and `block1-04-act-step-time-aa` after
    paired 1,500-step runs; investigate a dataloader-bound result before changing the model.
    Choose the Table 4a 20k–50k training step count from measured time. A ten-step smoke run
    first confirms admitted-subset loading. Preserve the selected seed and checkpoint rule
    for preregistration. The Stage A launch retains its inputs, exact native command
    and observed return in the sibling `stage-a.attempt` directory. Inspect an
    interrupted attempt before choosing another output. [Training attempt](../protocols/stage-a-training-attempt.md)

39. **Selected-checkpoint timing — Table 5.** Choose the checkpoint by the rule that will be
    frozen in the ExperimentSpec, then export its actual pretrained-model directory and hash:

    ```sh
    export CHECKPOINT="$ARCHIVE/runs/stage-a/checkpoints/<rule-selected checkpoint>/pretrained_model"
    uv run python -c 'import os; from pathlib import Path; from kedalion.bringup.shadow import checkpoint_sha256; print(checkpoint_sha256(Path(os.environ["CHECKPOINT"])))'
    uv run python -m kedalion.lerobot_adapters.inference_timing --policy-path "$CHECKPOINT" --repo-id "$TRAIN_REPO_ID" --dataset-root "$TRAIN_ROOT" --evidence-dir "$ARCHIVE/block1/inference" --run-id block1-inference-1
    ```

    Produces `block1-05-act-chunk-inference`; a FAIL stops the launch. Time this chosen
    checkpoint, not an implicit latest checkpoint, and bind the same weight digest everywhere.

40. **Final SHADOW session — rows 4/5 at its start.** After all final config freezes, start a
    fresh session, S2/S7 and arming. A human issues `hw_session.json` with issuer/operator/
    supervisor, current time window, task, IC list and selected checkpoint digest. Set `TASK_ID`
    to that actual canonical task identifier; it must exactly equal `HW_SESSION.task`, the
    SHADOW `--task` value and the later ExperimentSpec task. Write the exact JSON shape below
    to the session's `hw_session.json`, replacing every placeholder. Use UTC timestamps with
    seconds and `Z`, the actual selected checkpoint's 64-character lowercase SHA-256, and
    only the ICs authorized for this session; this file is issued by the named human:

    ```json
    {
      "kind": "HW_SESSION",
      "issued_by": "<issuing human>",
      "operator": "<operator>",
      "supervising_human": "<human holding the e-stop>",
      "issued_at": "<YYYY-MM-DDTHH:MM:SSZ>",
      "expires_at": "<YYYY-MM-DDTHH:MM:SSZ>",
      "task": "<canonical task identifier>",
      "ic_set": ["<authorized IC id>"],
      "checkpoint_digest": "<selected checkpoint SHA-256>"
    }
    ```

    Both rows
    are in-process self-tests, twenty injections per configured kind/class, same session:

    ```sh
    uv run python -m kedalion.lerobot_adapters.selftest stall --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION" --supervising-human "$SUPERVISOR" --work-dir "$ARCHIVE/sessions/$SESSION/row4-work" --seed <seed>
    uv run python -m kedalion.lerobot_adapters.selftest record --row 4 --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION" --supervising-human "$SUPERVISOR" --work-dir "$ARCHIVE/sessions/$SESSION/row4-work" --evidence-dir "$ARCHIVE/sessions/$SESSION/row4" --run-id "$SESSION"
    uv run python -m kedalion.lerobot_adapters.selftest camera-freeze --camera <configured camera name> --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION" --supervising-human "$SUPERVISOR" --work-dir "$ARCHIVE/sessions/$SESSION/row5-work" --seed <seed>
    uv run python -m kedalion.lerobot_adapters.selftest record --row 5 --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION" --supervising-human "$SUPERVISOR" --work-dir "$ARCHIVE/sessions/$SESSION/row5-work" --evidence-dir "$ARCHIVE/sessions/$SESSION/row5" --run-id "$SESSION"
    uv run --with macuvc==0.1.0 python -m kedalion.lerobot_adapters.record_driver shadow --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION" --supervising-human "$SUPERVISOR" --repo-id "$TRAIN_REPO_ID" --dataset-root "$TRAIN_ROOT" --task "$TASK_ID" --episodes <count covering at least 10000 ticks> --policy-path "$CHECKPOINT" --train-repo-id "$TRAIN_REPO_ID" --train-root "$TRAIN_ROOT" --hw-session "$ARCHIVE/sessions/$SESSION/hw_session.json"
    ```

    Rearm between powered commands. Produces per-session `8e-row4-01-deadline-watchdog` and
    `8e-row5-01-camera-freeze`, each with run id equal to session id and sealed injections;
    SHADOW produces `shadow.json`, sidecars/chunks/human actions and provenance. Preserve
    `SHADOW_SESSION`. The optional physical USB-unplug observation remains available in its
    own new session/evidence destination, using the actual trace and camera identity:

    ```sh
    uv run python -m kedalion.bringup.injection_logs --row 5 --sidecar "$PHYSICAL_CAMERA_SIDECAR" --camera "$CAMERA_NAME" --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION" --supervising-human "$SUPERVISOR" --evidence-dir "$ARCHIVE/sessions/$SESSION/row5-physical"
    ```

    It does not replace the required in-process session-start row 5.

41. **AUTONOMOUS stub loop-bench, then promotion from both sources.** **Hardware for the
    bench; no robot for bundle assembly.** Use a separate session from SHADOW to preserve its
    execution packet. Export a new SESSION/BENCH_SESSION, create its directory, repeat current
    S2/S7 and the row-4/row-5 self-test sequences from step 40, and issue its own hw_session.json
    with the same task and selected checkpoint (step 40's exact skeleton). Retain SHADOW_SESSION.
    Use the same final calibration, USB map and every configs file for both captures; any freeze
    between them requires new evidence. Rearm as in the global precondition block, then hold
    the enabling pedal throughout this fixed-pose bench:

    ```sh
    export BENCH_SESSION="$SESSION"
    uv run python -m kedalion.lerobot_adapters.selftest loop-bench --session-dir "$ARCHIVE/sessions/$BENCH_SESSION" --session-id "$BENCH_SESSION" --supervising-human "$SUPERVISOR" --work-dir "$ARCHIVE/sessions/$BENCH_SESSION/loop-bench-work" --evidence-dir "$ARCHIVE/sessions/$BENCH_SESSION/loop-bench" --hw-session "$ARCHIVE/sessions/$BENCH_SESSION/hw_session.json"
    ```

    Produces RECORDED `block1-19-autonomous-loop-bench`, sealed sidecar, register read-back,
    transitions and execution provenance. Runs the configured 10000 ticks through PolicyFeed
    and the hold-still stub on the Mach clock, using AUTONOMOUS registers/caps, cage, pedal,
    cameras, liveness, and 1 Hz Status/telemetry; there are no leader reads. This is the bounded
    commissioning stub in TELEOP_RECORD with the AUTONOMOUS profile, like the row-2 stub.
    It does not manufacture an ARMED promotion verdict or run a learned policy before promotion.
    The commissioning FK limiter is absent, so the measured loop matches the autonomous
    nominal-clamp/cage path. Any HOLD/refusal ends through the existing PARK/e-stop cleanup;
    no failed ticks are discarded or resumed into a passing capture.

    Gate-2 measurements name `latency_source: AUTONOMOUS_LOOP_BENCH hold-still stub`.
    Refill ticks carry the rollout payload builder's real observation bytes. The loop
    measurement omits learned-policy inference, motion-dependent servo/bus load and rollout
    dataset/video work after Goal_Position writes. The checkpoint digest binds identity and
    permission; it does not turn this stub measurement into learned-checkpoint loop latency.
    SHADOW chunk turnaround (`t_end - t_start`) is a separate hard gate against Table 5's
    `0.5 × n_action_steps / fps` budget (25/30 × 0.5 seconds, approximately 0.42 s).
    Every measured chunk must fit; the chunk denominator is reported independently of the
    loop-bench and SHADOW tick counts. Promotion covers the replayed SHADOW envelope and
    divergence, stub L_loop and observed SHADOW chunk turnaround only.

    Assemble offline from these independent sources: differences in run length retain
    their own denominators:

    ```sh
    uv run python -m kedalion.bringup.promotion_bundle --shadow "$ARCHIVE/sessions/$SHADOW_SESSION/shadow.json" --loop-bench "$ARCHIVE/sessions/$BENCH_SESSION/loop-bench" --session-dir "$ARCHIVE/sessions/$SHADOW_SESSION" --injections "$ARCHIVE/row2" --injections "$ARCHIVE/row3" --injections "$ARCHIVE/sessions/$SHADOW_SESSION/row4" --injections "$ARCHIVE/sessions/$SHADOW_SESSION/row5" --bundle-dir "$ARCHIVE/promotion/$SHADOW_SESSION" --calibration left=calibration/kd_follower_left.json --calibration right=calibration/kd_follower_right.json
    uv run kedalion gate promotion "$ARCHIVE/promotion/$SHADOW_SESSION"
    ```

    Produces the sealed promotion verdict, env.json, hardware_snapshot.json and trust.json for
    both captures. Source bytes and permissions are bound; mismatched configs, calibration,
    USB identity, task or checkpoint refuse assembly. The launcher still needs PROVEN or
    CONDITIONAL, current session authority and all independent guards; promotion is not
    execution permission. Neither bench nor promotion procedure has been executed.

42. **Freeze the ExperimentSpec and schedules before any A/A rollout.** Choose and retain the
    A/A floor id now; it names the subsequent A/A measurement. Prepare the task's frozen IC
    overlay list (20 ID ICs), success rubric, training/checkpoint rule, measured median demo
    duration/timeout, seed set and calibration/config digests. `eval_cli.py` documents launch
    plan fields. Keep plans containing local checkpoint/dataset paths in the archive, not
    committed JSON. Draft Stage-A plan has one checkpoint, `n_per_alias: 30`, criterion
    `block1-08-stage-a-id`; A/A lists the same checkpoint twice under aliases, criterion
    `block1-07-aa-floor`. Both refer to the selected weight digest and frozen task.

    ```sh
    uv run python -m kedalion.bringup.eval_cli schedule --plan "$ARCHIVE/eval-plans/aa-draft.json" --evidence-dir "$ARCHIVE/eval/aa-draft-schedule"
    uv run python -m kedalion.bringup.eval_cli schedule --plan "$ARCHIVE/eval-plans/stage-a-draft.json" --evidence-dir "$ARCHIVE/eval/stage-a-draft-schedule"
    uv run python -c 'from pathlib import Path; from kedalion.bringup.eval_bundle import rig_calibration_hash; print(rig_calibration_hash(Path(".")))'
    ```

    Copy the Stage-A draft IC sequence into the condition schedule and the A/A draft’s
    alias-a ICs (one per pair) into the chosen `aa_schedule`. Set DRAFT_SPEC and FROZEN_SPEC
    to the two repository-relative JSON paths under experiments. After editing the draft, run:

    ```sh
    : "${DRAFT_SPEC:?set the draft spec path}" "${FROZEN_SPEC:?set the frozen spec path}"
    uv run kedalion prereg freeze "$DRAFT_SPEC" "$FROZEN_SPEC"
    shasum -a 256 "$FROZEN_SPEC"
    git add -- "$DRAFT_SPEC" "$FROZEN_SPEC"
    git commit -m "chore(experiments): preregister Task 1 before the A/A pilot"
    ```

    Retain the owner-selected extent and seeds for both final plans. Put the **file-byte
    SHA-256** from `shasum` into both final plans' `experiment_spec_sha256`; the digest printed
    by `prereg freeze` is semantic and excludes the file's trailing newline. Recreate schedules
    in fresh final directories from the final plans with unchanged schedule/alias seeds. The
    declared UTC freeze time and commit must precede the A/A pilot as well as Stage A.

43. **A/A pilot first — current-session guards and blind grading.** Schedule the final A/A
    plan. In each new evaluation session, perform S2, S7 and **both** complete row-4/row-5
    self-test/record sequences from step 40, with current-session directories and ids, before
    any slot. A human issues that session's complete HW_SESSION for the task/IC/checkpoint;
    rearm before every slot, with enabling pedal held throughout autonomous motion:

    ```sh
    uv run python -m kedalion.bringup.eval_cli schedule --plan "$ARCHIVE/eval-plans/aa.json" --evidence-dir "$ARCHIVE/eval/aa"
    uv run python -m kedalion.bringup.eval_cli run --evidence-dir "$ARCHIVE/eval/aa" --slot "$SLOT" --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION" --supervising-human "$SUPERVISOR" --promotion-verdict-file "$ARCHIVE/promotion/$SHADOW_SESSION/verdict.json" --hw-session "$ARCHIVE/sessions/$SESSION/hw_session.json"
    # Once all slots are graded, run once per grader before summarizing.
    uv run python -m kedalion.bringup.eval_cli seal-grades --evidence-dir "$ARCHIVE/eval/aa" --grader-id "$GRADER" --grades "$ARCHIVE/eval/aa-$GRADER.jsonl"
    uv run python -m kedalion.bringup.eval_cli summarize --evidence-dir "$ARCHIVE/eval/aa" --grades "$ARCHIVE/eval/aa-grades.jsonl" --run-id "$AA_FLOOR_ID"
    ```

    Any HOLD, including a pedal release or a cage hit, is followed after 60 s by an automatic,
    cage-unscreened PARK; keep the zone clear or press the e-stop.

    Run the commands at their respective phases. Set SLOT to each next frozen slot’s integer
    order. Set AA_FLOOR_ID to the preregistered A/A floor identifier. Repeat the slot command
    through the schedule first. After grading, set GRADER to each preregistered grader
    label and seal that grader’s complete JSONL once. An existing attempt reservation requires owner disposition
    after interruption. Preserve the reservation. Local timestamps and grader labels cannot
    establish human independence. Two graders score every video before
    unblinding and reconcile one line per slot (`order, alias, success, intervened, fault,
    timed_out, duration_s, grader`). Summarize only after all slots are graded; produces
    RECORDED `block1-07-aa-floor`. Actual per-slot records retain sidecar, transitions digest,
    clamp rate/warnings and HW_SESSION provenance. After any HOLD/fault/e-stop use a new session
    with fresh S2/S7/rows4/5. Normal PARKED slots can continue with rearming and current authority.

    **Task 7.52 before the step-44 report — offline data cards.** Retain each contributing
    session's `session_metadata.json`, `gate1_ledger.jsonl` and `photometric_lock.json`.
    Follow [data cards](../protocols/data-card.md) for the metadata schema: measured placement
    box/yaw, lighting lux/instrument, distractors, operator/session/dataset IDs and actual
    calibration digests. Camera calibration IDs still pending Phase 2 stay `TBD-measure`.
    For each contributing pilot/training recording session, set `CARD_SESSION`
    to that actual session ID; evaluation-only sessions have no Gate-1 ledger, so do not
    substitute the current evaluation SESSION. Then:

    ```sh
    uv run python -m kedalion.bringup.data_card --session-dir "$ARCHIVE/sessions/$CARD_SESSION" --evidence-dir "$ARCHIVE/data-cards/$CARD_SESSION" --run-id "$CARD_SESSION"
    ```

    Produces RECORDED `block1-21-data-card`, sealed JSON/Markdown and all three source
    digests. Latest ledger verdicts determine saved/admitted/quarantined counts. Missing
    metadata or photometric facts remain an explicit INCOMPLETE/unverified list; the card
    does not authorize admission or advancement. Include the applicable cards with the
    final report. Owner session inputs/report are ready for the owner, not executed.

44. **Stage A and final EVAL_ROLLOUT evidence.** With the measured A/A floor retained, run the
    preregistered Stage-A schedule, n=30 ID, with the same per-session procedure and blind
    two-grader reconciliation. No condition pooling or checkpoint substitution:

    ```sh
    uv run python -m kedalion.bringup.eval_cli schedule --plan "$ARCHIVE/eval-plans/stage-a.json" --evidence-dir "$ARCHIVE/eval/stage-a"
    uv run python -m kedalion.bringup.eval_cli run --evidence-dir "$ARCHIVE/eval/stage-a" --slot "$SLOT" --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION" --supervising-human "$SUPERVISOR" --promotion-verdict-file "$ARCHIVE/promotion/$SHADOW_SESSION/verdict.json" --hw-session "$ARCHIVE/sessions/$SESSION/hw_session.json"
    # Once all slots are graded, run once per grader before summarizing.
    uv run python -m kedalion.bringup.eval_cli seal-grades --evidence-dir "$ARCHIVE/eval/stage-a" --grader-id "$GRADER" --grades "$ARCHIVE/eval/stage-a-$GRADER.jsonl"
    uv run python -m kedalion.bringup.eval_cli summarize --evidence-dir "$ARCHIVE/eval/stage-a" --grades "$ARCHIVE/eval/stage-a-grades.jsonl" --run-id stage-a-1
    uv run python -m kedalion.bringup.eval_bundle --session-id stage-a-1 --spec "$FROZEN_SPEC" --evidence-dir "$ARCHIVE/eval/stage-a" --grades "$ARCHIVE/eval/stage-a-grades.jsonl" --aa-evidence-dir "$ARCHIVE/eval/aa" --aa-grades "$ARCHIVE/eval/aa-grades.jsonl" --sessions-dir "$ARCHIVE/sessions" --bundle-dir "$ARCHIVE/eval/stage-a-bundle"
    uv run kedalion gate post-session "$ARCHIVE/eval/stage-a-bundle"
    ```

    After sealing the bundle, replay its timing observations. Check each class denominator,
    the unknown counts and any failures alongside the separate promotion verdict.

    ```sh
    uv run python -c 'import json, sys; from pathlib import Path; from kedalion.bringup.eval_bundle import verify_bundle_timing; report = verify_bundle_timing(Path(sys.argv[1])); print(json.dumps(report)); sys.exit(bool(report["failures"]))' "$ARCHIVE/eval/stage-a-bundle"
    ```

    Produces `block1-08-stage-a-id`, the sealed EVAL_ROLLOUT bundle and its adjacent
    DecisionRecord. Report actual k/n with Wilson 95%, spec/checkpoint digests, A/A floor id,
    single training seed when applicable, supervised bench scope `HW_LAB_SUPERVISED` and
    deployment permission NONE. Only a PROVEN post-session verdict advances the evidence
    ladder. Commit explicitly named resulting records; no remote or upload follows.

### Follow-up implementation tasks and deferred scope

**Task 7.51 — one-time synchronisation commissioning (software complete, Run 5).**
Appendix Tables 5 and 6: the adapter decodes rolling QR frames containing host timestamps with OpenCV;
the core seals at least 120 frames per camera with receive stamps, measured render delay,
per-camera mean and SD (population), identity and digests as RECORDED `block1-20-camera-latency`.
The record gates nothing; measurement is deferred until a render-delay method exists. When
available, run after step 6 and before the pilot; see [camera latency](../protocols/camera-latency.md).
Physical measurement is ready for the owner, not executed. The host-clock LED variant is
documented only. Table 6 proprioception/actuation sinusoid and cross-correlation remain
deferred, with their own measured constants rather than guessed offsets.

**Task 7.52 — dataset data card producer (software complete, Run 5).** Design 3.7:
session metadata, admission ledger and photometric records produce sealed JSON/Markdown cards
and source digests as RECORDED `block1-21-data-card`. Counts use the latest ledger verdict;
missing facts remain unverified/INCOMPLETE. Run for contributing recording sessions before
the step-44 report; see [data cards](../protocols/data-card.md). Owner inputs and physical
measurements remain unexecuted. A card cannot substitute for Gate 1 or calibration evidence.

Deferred with sources: Table 8c RECOVERY operator-jog (0.5 degrees/tick) is not implemented;
faults currently end through the e-stop procedure. Table 8b optional braked release with
Torque_Enable=2 remains unverified under load. Phase-2 intrinsics, camera-pose contract,
registration, retargeting and feasibility pipeline remain deferred (design 3.11 and 3.15,
Table 10). The Block-2 ladder remains deferred (design 3.15; Table 7e), including its later
model/episode rungs and entry gates. These are not completed local or hardware capabilities.

## Run 3 (review findings)

Owner-approved scope: P0-1 through P0-6, P1-1 through P1-10 and P2-1 through P2-5.
All work stays in this local repository; no remote, upload or hardware execution.
Owner decisions D-A through D-E supply the clamp-warning freeze rule, retain TELEOP
saturation and 20 per-session injections, freeze S6 caps from pilot evidence, and
require an outside-zone inline disconnect for row 6. Run 2's pending clamp-warning
design decision is superseded by D-A and P1-1.

Execution ledger: one item per commit; targeted red/green and lint/format per item;
full selected suite and four checks after each priority group. The existing repository
and this requested ledger are retained in place. P0 changes share the self-test and
shutdown paths, so they run in the owner's order. P1-4 speed-cap evidence precedes
P1-1 warning freeze in owner execution; P1-5/P1-7 bootstrapping is checked against
the EEM prerequisites before implementation. All P2 procedure commands remain
ready for the owner, not executed.

### P0-1 — e-stop latency and independent follower polling

Changed S2 to bound the first zero-byte failed request start minus press plus the
longest successful reply duration on that bus. Each bus now polls on its own
thread; worker exceptions abort evidence capture. Per-bus detection_completion_ms
retains timeout completion as information only. The 100 ms limit and partial-read
rule are unchanged; row 13 and the S2 docstring name the bounded quantity.
Replaced the incorrect timeout-completion expectation with the owner's request
bound: the delayed 500 ms poll still fails; the 40 ms request plus 1 ms allowance
passes. A parallel trace dark at 15 ms with 50.5 ms timeouts bounds at 19 ms using
its longest 4 ms healthy reply. Added thread-concurrency and exception regressions.
Red: 5 failed, 13 passed (old bound and missing independent capture). Green:
18 passed in 0.07s. Ruff check passed; 297 files already formatted.

Preflight open question: P1-5 requires EEM before calibration and torque capture,
but P1-7 requires the calibrated, powered payload gate before EEM. Owner asked
to choose a narrowly scoped acceptance tier or retain that dependency as blocked.
No exception has been implemented without the owner's answer.

### P0-2 — camera receipt with an unreported FOURCC

A complete capture whose backend reports FOURCC 0 now records null and
fourcc_reported=false and prints the observer limitation. Nonzero mismatches and
short captures still refuse. The existing empty-format refusal expectation was
replaced because AVFoundation cannot supply that value, not because format
acceptance was relaxed: Task 7.8 Step 4 now requires a separate negotiated-format
observer (for example AVFoundation active-format media subtype), explicitly
unverified. No dependency added. Red: 2 failed, 4 passed. Green: 6 passed in
0.32s; lint passed; 297 files already formatted. The receipt tests inspect the
actual sealed JSON. Hardware format observation is ready for the owner, not executed.

### P0-3 — row-7 grace boundary

Removed the extra tick from the FAULT deadline: kill_tick + queued + grace_ticks.
Kept the inclusive zero-to-max-latency window. The real Supervisor/PolicyFeed
loop now runs with both 33,333,333 ns and 33,333,334 ns test clocks; both retain
HOLD exactly at deadline_tick and no missed trial. Early/late scorer tests now
exercise the adjacent rejected ticks under the corrected deadline. Red: 2 failed,
13 passed (long-slot trials and newly adjacent late fault). Green: 15 passed in
0.10s; lint passed; 297 files already formatted. No physical policy-death run.

### P0-4 — 20 in-process camera-freeze trials per session

Added a named-camera freeze context on SidecarRobot that overrides both the
delivered frame and its stamp without changing the camera object. The self-test
runs seeded intervals above camera_hold_s through actual liveness, scores HOLD
within the configured 2-tick class bound, restores fresh observations and uses
ACK/READY resume between 20 trials. `selftest record --row 5` seals trials and
camera_freeze injections, writes the session record with run id=session id, and
fails below 20. The tests plant a missing detector and inspect actual sidecars
and sealed evidence, rather than granting a fake HOLD. Added ROWS[5] and CLI.
Commissioning, evaluation and the handoff now use both self-tests at session
start; physical USB unplug and injection_logs row 5 remain optional observation.
Red: 4 failed (missing wrapper/loop/CLI row). Green: 34 passed in 0.26s across
camera-freeze, prior self-tests, sidecar and injection derivations. No rig run.
Lint passed; 298 files already formatted; public text: 0 problem(s).

### P0-5 — leader alignment after deliberate pauses

The record driver checks the leader at session start and before every episode
and reset record_loop. Alignment holds the last follower target inside
link.paused(), sends no action, and prompts until every key is within one
TELEOP cap step. Missing leader keys or a guard HOLD refuse streaming. Saturation
remains active in TELEOP and SHADOW. Regression: a 90-unit gripper jump causes
two alignment prompts and no write before the aligned loop; no saturation event.
Red: 1 failed, 11 passed (missing alignment). Green: 12 passed in 0.10s.
Lint caught a long CLI docstring line added at P0-4's commit; wrapped that text.
Final lint passed; 298 files already formatted. Collection SOP updated.

### P0-6 — shared PARK after HOLD and post-connect refusal

Moved the record driver's PARK helpers into session_end.py and reused them in
rollout slot cleanup, rollout finalization after a post-connect exception, and
self-test close. HOLD follows the existing 60 s bound into PARKING; rest/stillness
then permits exactly one release, with no later goal. Bus loss still exits before
PARK writes; only states outside TORQUE_OFF reach the existing e-stop prompt.
ThermalBaselineRefusal now handles absent, incomplete and rising readings; the
record loop prints the Table 6 reason and breaks to normal PARK. Absent readings
refuse immediately instead of an endless baseline wait. Collection SOP requires
PARKED torque-off rest before a new session after a rising baseline. Existing
PARK assertions were retained and their helper imports moved to the shared module.
Red: 6 failed, 17 passed (HOLD, thermal/authorization refusal, self-test close,
and two missing-temperature cases). Green: 42 passed in 0.29s across the affected
drivers/self-tests. All fake devices; no rig execution.

### P0 group verification

- `uv run --locked pytest -m "not hardware and not mps and not slow"`: 992 passed, 2 deselected in 9.53s.
- `uv run ruff check`: All checks passed!
- `uv run ruff format --check`: 299 files already formatted.
- `uv run python -m kedalion.public_text`: public text: 0 problem(s).
- `git diff --check`: no output.

All P0 items are complete. The 15 additional regression cases account for the
change from Run 2's 977 passing tests; previously incorrect expectations changed
only where the owner specifically identified the error.

### P1-1 — Task 7.49 clamp-warning measurement and freeze

Implemented D-A's explicitly approved rule, with same-line appendix citations in
freeze_rules.yaml. The floor and adaptation of S6's percentile/factor to a warning
window are owner choices; Table 8c supplies the anti-chatter purpose. The command
selects the ledger's latest PASS admissions, loads their Gate 1 sidecars, resets
each replay at the first follower position, and counts clamped ticks under the
AUTONOMOUS caps in each rolling window. It enforces 100 episodes and 10,000 ticks,
seals the sidecars/ledger/config inputs with warning.json and writes the RECORDED
block1-15-clamp-warning. Freeze re-derives the report, verifies bound evidence,
refuses changed limits/rules or a capped result, and bumps config_version through
Task 7.38. No shipped threshold was filled and the measured warning stays enabled.

Red: missing clamp_warning module (1 collection error). Initial implementation
exposed the ExitRecord label prefix and paired TBD-label contract (3 failed,
1 passed); corrected the producer label, with no test change. Green: 4 passed in
1.26s. Lint passed; 301 files already formatted; public text: 0 problem(s).
Tests cover normal/capped windows, episode resets, latest-admission exclusion,
insufficient samples and a changed cap without a version bump.

#### Task 7.49 owner procedure — ready for the owner, not executed

After the 100-episode PASS dataset and Task 7.50's speed-cap freeze, before spec
preregistration and the A/A pilot, run from the repository root with the shell
variables in the handoff. Any later limits change requires this measurement again.

```sh
uv run python -m kedalion.bringup.clamp_warning measure --session-dir $ARCHIVE/sessions/<dataset-session> --evidence-dir $ARCHIVE/block1/clamp-warning-1 --run-id block1-clamp-warning-1
uv run python -m kedalion.bringup.clamp_warning freeze --evidence-dir $ARCHIVE/block1/clamp-warning-1 --frozen-by "<owner>"
git add configs/safety/limits.yaml configs/freeze_log.jsonl exit/block1-15-clamp-warning.json
git commit -m "chore(block1): freeze measured clamp warning"
```

Expected: RECORDED measurement followed by a config version bump. A capped
result refuses freeze and directs review of the AUTONOMOUS caps against the
demonstrated speed; never disable the warning to bypass that result.

### P1-2 — clamp metrics in rollout evidence

Added the sidecar streaming clamp rate and the Table 6 `clamp_rate_max` comparison to
launcher records and `rollouts.jsonl`, plus accepted `CLAMP_COUNTER` counts and the
transition file SHA-256 in `steps.jsonl`. HOLD, PARK and no-action ticks are excluded
from the streaming denominator. Missing streaming evidence or transition logs remain
null, not an invented zero. G3 accepts the descriptive fields without changing verdict
rules; legacy model fixtures retain null defaults.

Red: `uv run --locked pytest tests/unit/bringup/test_eval_bundle.py -q` → 1 failed,
6 passed (`KeyError: clamp_rate`). Green: the same command → 7 passed in 1.14s,
including an unchanged PROVEN verdict with a reported 25% clamp rate and a rejected
warning transition excluded from the count. `uv run ruff check` passed;
`uv run ruff format --check` → 301 files already formatted.

### P1-3 — execution provenance and hardware trust

Added core-only provenance capture and bundle sealing. Adapters pass dependency versions
and capture Python/platform, repository commit/dirty state, all config digests and versions,
S2/S7/row-4/row-5 exit records and their digests, register read-back, photometric lock,
USB map, calibration manifest, operator and supervising human. Missing observations
remain null. SHADOW requires a human-issued `--hw-session`; its checkpoint, human and
validity interval are checked before connection. Rollout capture is tied to the launcher's
authorization and copied per slot, so later bundle assembly cannot substitute its environment.

Both bundle producers write `env.json`, `hardware_snapshot.json` and `trust.json`, name and
hash them in the chain, verify the provisional evidence, then seal the verified TrustState
projection with an unchanged pure gate. Multi-session evaluations retain each slot's
HW_SESSION, scope `HW_LAB_SUPERVISED`, deployment permission NONE and authoritative status
NOT_DEFINED. A sibling `<bundle>.decision.json` binds the final manifest and contains the
DecisionRecord and claim sentence (null for INVALID_EVIDENCE). It is outside the bundle to
avoid a digest cycle. Replay inputs now include MuJoCo version and the pinned Menagerie
commit without a new refusal.

Red: provenance tests → 2 failed (missing module); bundle integration → 2 failed, 15 passed
(missing provenance files); replay → 1 failed, 3 passed (missing version); adapter → 1 failed,
14 passed (missing adapter). Green: focused set → 38 passed in 2.20s. A full-suite run found
one old launcher fake missing the QA config and execution provenance; its fixture now supplies
both while preserving all authorization assertions. Final full suite → 1001 passed,
2 deselected in 11.51s. Ruff check passed; format → 304 files already formatted; public-text
scan → 0 problems. Existing exact input/chain assertions were expanded for the required
provenance fields, not relaxed.

Owner decision received during this item: authorize a narrow pre-EEM acceptance tier for
calibration and `torque_hw payload-gate`, requiring all Week-0 records, S4, current-session
S2, the named supervising human and D-08 arming. All other Block-1 commands retain the EEM
requirement. P1-5/P1-7 will implement this exception to resolve their dependency cycle.

### P1-4 — Task 7.50 speed caps, tracking error and commissioning speed

Task 7.50 measures per-motor `1.5 x p99.9(abs(a_t - a_previous))` from reviewer-kept
pilot episodes, requiring 10 episodes and 10,000 ticks. Differences reset at each episode.
It seals sidecars, review labels, limits and rules; the RECORDED `block1-16-speed-caps`
record binds the report. Freeze re-derives the report, checks the captured config digests,
bumps `config_version` and invalidates the old clamp-warning threshold. TELEOP/AUTONOMOUS/
PARK/RECOVERY were initially derived by shipped ratios in Run 3. Run 4 P1-1 supersedes
that choice: Table 8b/8c keep their arm caps at 1.0 degrees/tick and gripper caps at 5;
Table 8a S6 supplies initial mode values, not a rule to scale PARK/RECOVERY with the pilot.
A motor with zero demonstrated p99.9 motion refuses the freeze; no positive floor is guessed.
Both cap resolvers, single-arm PARK and hold ramps consume the per-motor values, and mode
entry refreshes cached caps only after successful register mode entry.

Task 7.40 hold capture now retains raw positions and its calibration ranges alongside the
held goal. A separate `tracking` freeze derives each motor's bound as 1.5 times its largest
observed holding error from both followers, in degrees or gripper units. Normal session
preflight refuses TBD tracking bounds. GuardedRobot compares fresh positions with the
previous sent target and enters class-A HOLD above the bound; equality passes and HOLD does
not recenter. Run 4 D-F added arm-only pilot in-motion error and the encoder step;
Run 5 D-L supersedes its sub-step refusal and allows zero measured static error.
Partial measured maps refuse validation.

The commissioning limiter shortens the joint-limited step until all FK link origins,
geometry centres and sites meet 0.25 m/s divided by the configured loop rate. Recording
`--commissioning` (also `--cage`), self-tests, their PARK moves and the hold-load lift/lower
ramps use it. Passive per-unit mapping identification precedes powered commissioning motion;
completed cage acceptance is not a prerequisite. These are commanded model keypoints;
physical validation remains ready for the owner, not executed.

Red: speed/tracking freeze tests → 3 failed (missing module); tracking/hold/FK regressions
→ 3 failed, 30 passed (no HOLD, absent positions, missing limiter); TELEOP preflight →
1 failed, 7 passed (no tracking refusal); measured initial caps → 1 failed, 44 passed
(5 instead of 2); partial map → 1 failed, 3 passed (accepted incomplete map).
Green: focused set → 46 passed in 1.07s. Full suite → 1009 passed, 2 deselected in 12.28s.
Ruff check passed; format → 308 files already formatted; public-text scan → 0 problems.

Owner procedures (not executed), before normal recording and then before Task 7.49:

```sh
uv run python -m kedalion.bringup.speed_caps tracking --evidence-dir "$ARCHIVE/hold-load" --frozen-by "$OPERATOR"
uv run python -m kedalion.bringup.speed_caps measure --session-dir "$ARCHIVE/sessions/$SESSION" --review "$ARCHIVE/pilot-review.json" --evidence-dir "$ARCHIVE/speed-caps" --run-id block1-speed-caps-1
uv run python -m kedalion.bringup.speed_caps freeze --evidence-dir "$ARCHIVE/speed-caps" --frozen-by "$OPERATOR"
```

### P1-5 — Block-1 gate and pre-EEM acceptance tier

Added the `block1` tier in `configs/gates/week0.yaml`: every Week-0 gate row,
`block1-00-eem-freeze`, `S4-01-exclusion-zone`, current-session S2 and a named supervising
human. Commission-write/readback, torque/rest/grasp captures, record/SHADOW, self-tests
(including the row-8 observer) and rollout connection explicitly select this tier. The
Week-0 adapter retains its existing tier. Session evidence cannot be omitted from either
new tier.

Implemented the owner's authorized `acceptance` tier for calibration, requiring the same
records except EEM. P1-7 will apply it only to payload acceptance as well. Calibration now
runs inside an armed D-08 heartbeat and explicit pause while its interactive subprocess
owns the motor bus, then closes with HB,STOP. Updated the calibration SOP's obsolete idle-
heartbeat statement. No tier-selection flag is exposed by the hardware CLIs.

Red: tier tests → 2 failed, 5 passed (unsupported tier); after fixing the new fixtures to
name their supervising human, ten powered-entry regressions failed because they passed the
old gate. Rollout likewise reached authorization; calibration's heartbeat test observed no
heartbeat before its subprocess. Green: gate and adapter set → 19 passed in 0.24s. Full
suite → 1023 passed, 2 deselected in 12.21s. Ruff check passed; format → 309 files already
formatted; public-text scan → 0 problems. All device enumeration is replaced by a refusing
sentinel in these tests. Hardware procedures are ready for the owner, not executed.

### P1-6 — row-6 bus-loss evidence and external disconnect

Added `injection_logs --row 6` with paired `--sidecar` / `--transitions` inputs from distinct
session directories. It derives the first failed-read deadline, accepted HOLD within two
configured loop ticks plus two measured bus timeouts, accepted FAULT_LATCHED within five
ticks, and zero goal writes after the failure. It includes later raw sidecar siblings,
including shutdown logs, and keeps transition timestamps bounded by observed loop starts.
A subsequent observation tick is needed to bound the final transition; an unbounded final
interval is not guessed. Sidecars, transitions, timing records, liveness and row rules are
sealed with the detailed trial report and `8e-row6-01-servo-bus-loss`. Twenty distinct-session
trials are required. The optional `servo_bus_loss` class was added to the promotion schema;
the required classes and verdict logic are unchanged. Its config version was bumped to 2.

Recorded owner decision D-E in ADR-0004: an inline disconnect in the motor 2–3 lead, operated
from outside the 0.55 m zone with links 3–6 supported. The owner builds and verifies it;
physical implementation is unverified. The commissioning protocol contains the 20-session
`selftest hold` observation procedure and paired offline-scoring command. No hand enters a
powered envelope; reconnect only with power off. Ready for the owner, not executed.

Red: five bus-loss cases failed on the missing scorer (7 existing tests passed); the CLI
regression refused unsupported row 6. The actual self-test folder layout then exposed a
transition-log/sidecar glob collision (1 failed, 1 passed); filtering the raw-sidecar naming
contract fixed the cause. Green: injection and threshold tests → 18 passed in 0.31s. Full
suite initially found the old exact threshold-version assertion (1 versus the required bump
to 2); replaced it with exact version 2 and added the row-6 five-tick assertion, preserving
all existing numerical assertions. Final full suite → 1030 passed, 2 deselected in 12.89s.
Ruff check passed; format → 310 files already formatted; public-text scan → 0 problems.

Owner handoff addition: after EEM, calibration, register read-back and the supported S3 drop
test, run the row-6 procedure in `docs/protocols/commissioning.md` once per new session, then
seal/score all 20 paired logs. The P2 rewrite will place it in the numbered dependency list.

### P1-7 — EEM acceptance prerequisites and payload capture

EEM freeze now requires PASS records `block1-00a-pose-source-bench` and
`block1-00b-payload-gate`; Block-1 energizing also checks both records. Added the exact
acceptance identifiers to the record schema. The commissioning protocol gives D-06's
10-demo comparison, design 3.11 error/loss/drift bounds, explicit seal/record commands,
and the owner EEM sign-off. Recording-camera ChArUco intrinsics and the camera pose
contract remain Phase-2 work.

Added `torque_hw payload-gate` under the authorized acceptance tier. Both followers hold
the complete payload at the operator-verified horizontal extension for at least 60 s;
shoulder load must stay at or below 60 percent (Table 10b). The capture measures the held
segment separately from its ramps and retains all samples. It uses the configured
Table 2 ceiling in RAM, verifies read-back, and refuses if the EEPROM ceiling is lower;
it performs no EEPROM commissioning. This avoids requiring the later measured register
freeze before acceptance. Pose/payload identity remains owner-reviewed evidence attached
to EEM freeze. Procedures are ready for the owner, not executed.

Red: acceptance tests → 4 failed (missing prerequisite checks and report module);
held-duration/payload adapter tests → 2 failed, 21 deselected (missing clock and capture).
After implementation, the old gate fixture failed because it created EEM without its new
prerequisites; added both PASS records without changing its assertions. Green: acceptance,
torque, tier and gate tests → 34 passed in 0.59s. Ruff check passed; format → 312 files
already formatted; public-text scan → 0 problems.

### P1-8 — leader commissioning and four-bus read-back

Added the explicit leader writes, both-supply power cycle and four-bus read-back to the
commissioning protocol and owner handoff addition below. The existing adapter already
selects the leader manifest for both leader bus names; the new regression locks that
behavior and checks that its expected registers differ from the follower role. No runtime
change was needed. The initial isolated test needed a serial enumeration sentinel, since
pyserial is not a core dependency. With that fixture corrected, red → 1 failed, 5 passed
(missing leader commands). Green → 6 passed in 0.08s; ruff check passed; format → 312 files already formatted;
public-text scan → 0 problems.

Owner handoff addition (P2 will fold this into the dependency list):

Leader buses are commissioned explicitly against the `leader` role of the same manifest
(design 3.10); follower ceilings are not copied to the leaders. After the follower writes,
run each leader write separately, with the global powered-command preconditions and D-08
arming repeated after every close:

```sh
uv run python -m kedalion.lerobot_adapters.block1_hw commission-write --bus leader_left --manifest configs/safety/registers.yaml --supervising-human "$SUPERVISOR" --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION"
uv run python -m kedalion.lerobot_adapters.block1_hw commission-write --bus leader_right --manifest configs/safety/registers.yaml --supervising-human "$SUPERVISOR" --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION"
```

Power-cycle both follower 12 V and leader 5 V supplies, then re-arm D-08 and press ARM.
Read all four buses into the one commissioning record (do this before any partial PASS):

```sh
uv run python -m kedalion.lerobot_adapters.block1_hw readback --bus follower_left=configs/safety/registers.yaml --bus follower_right=configs/safety/registers.yaml --bus leader_left=configs/safety/registers.yaml --bus leader_right=configs/safety/registers.yaml --evidence-dir "$ARCHIVE/block1/regs-1" --run-id block1-regs-1 --supervising-human "$SUPERVISOR" --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION"
```

This produces `block1-02-register-readback`. Repeat the four-bus read-back with
`--per-session --run-id "$SESSION"` at later session starts for `S7-01-register-readback`.
Ready for the owner, not executed.

### P1-9 — pre-commissioning EEPROM evidence

The hold-load, tip-force, rest-pose, grasp and pre-EEM payload captures now read and print
both followers' EEPROM differences before capture and seal `factory_registers.json` with
the measurements. It contains raw readings, expected values, structured differences,
config version and SHA-256. SRAM mode limits are excluded. Differences, including
`TBD-measure`, do not refuse or cause writes; transport errors still propagate to cleanup.
The handoff warning is precise: installed factory or LeRobot-configured protection values
apply before lab commissioning, since calibration can already have changed EEPROM.

Red: 7 failed for missing helper/evidence. Green: expanded capture set → 48 passed in
1.58s; parent verification of new capture, tier and torque tests → 30 passed. The existing
payload fake now supplies its synthetic EEPROM read set; all prior assertions are retained.
Ruff check and format check passed; public-text scan → 0 problems. Hardware procedures are
ready for the owner, not executed.

### P1-10 — commissioned velocity bound and synthetic row-2 probes

Added `commissioned_peak measure` / `freeze`: raw commissioning teleop sidecars supply
both followers' arm-joint positions and timestamps; the report seals the observed peak
and 1.25 times that peak (Table 6), then freezes `follower_commissioned_peak_deg_s` with a
QA version bump. Grippers are excluded, wrist unwrap follows QA, and captures never share
a delta. The historical field now holds the already-margined bound as requested; Gate-1's
measured branch uses it directly. Replaced the old raw-20 → 25 assertion with the correct
frozen-25 → 25 assertion to avoid applying 1.25 twice; the unmeasured prior retains its
factor. No measured value was invented.

Added `selftest slew --profile TELEOP|AUTONOMOUS`: the seeded stub policy emits calibrated
endpoints beyond one cap step, through the real limiter, one probe per quiet clamp window.
Both profiles write/read the corresponding D-09 registers, retain their caps through READY
and streaming ticks, and keep the commissioning machine in TELEOP_RECORD without granting
rollout authority. PARK retains its own profile. Deliberate stub waits hold the previous
goal and restart the deadline at the next fresh action. Saturation and the FK bound remain
active. `injection_logs --row 2 --slew-work-dir ...` requires 20 natural trials plus 20
synthetic trials under each profile, preserves misses, binds the raw work directories and
limits, and refuses changed limits. The commissioning protocol gives exact owner commands;
all procedures are ready for the owner, not executed.

Red: peak tests → 17 failed, 9 passed (missing measurement and double margin); synthetic
profile/scoring tests → 4 failed; delayed stub regression → 2 failed, 4 passed (unreset
intentional-pause deadline). Green: peak/QA/config/pilot subset → 33 passed; synthetic,
self-test, injection and supervisor subset → 59 passed; delayed-stub set → 6 passed.

P1 group verification: `uv run --locked pytest -m "not hardware and not mps and not slow"`
→ 1068 passed, 2 deselected in 13.49s. `uv run ruff check` passed;
`uv run ruff format --check` → 317 files already formatted;
`uv run python -m kedalion.public_text` → 0 problems.

### P2-1 — one owner procedure sequence

Replaced the obsolete handoff and duplicated supplementary procedures with one numbered
44-step dependency list. It includes S4 before first servo power; S14 observations at first
12 V, post-calibration worst pose and ten-minute teleop; D-06/payload before EEM; calibration's
authorized acceptance tier; both leaders; S5 before objects; S3; row-6 sessions; final-cap
row-2 and twenty row-3 sessions; session-start rows 4/5; Tasks 7.50 and 7.49; preregistration,
A/A and Stage A. Global S2/S11/S4 and MCU arm/ARM rules include the initial test's bootstrap
exception. A follow-up ordering test exposed absent S2 before Week-0 bus captures; added
that session test after rows 12/13 and a fresh acceptance-session id later.

Red handoff contracts → 5 failed in 0.03s; added S2-order regression → 1 failed, 5 deselected.
Green and static results are recorded with P2-2 below. All physical procedures are ready
for the owner, not executed. Historical implementation corrections remain intact.

### P2-2 — executable handoff inputs and camera/storage order

Added the per-shell ARCHIVE/SESSION exports, observed USB SSD report and actual backup log,
explicit cage-pose recording command and camera/photometric prerequisites. Codec freeze now
follows all D-05 receipts and attachment of the complete recording set; its sample arithmetic
sums all three streams and accounts for immutable snapshots, backups and checkpoints.
Additional camera receipts use archive-only staging roots to preserve immutable Week-0
PASS records. The actual overhead camera is identified separately from the handheld EEM
unit. The negotiated-format observer remains unverified. Photometric commands use existing
serial-aware macuvc APIs; selected-checkpoint timing binds the rule-chosen weights.
The handoff distinguishes the preregistration semantic digest from its file-byte digest.

P2-1/P2-2 share the five red handoff contracts above because the order and commands are one
rewrite; no plan code block was rewritten. Parent handoff/leader verification → 12 passed
in 0.10s; scoped ruff check and format passed; public-text scan → 0 problems.

### P1 review follow-up — closing ramps, evidence reuse and provenance versions

P1-4: tip-force and grasp still sent a full closing goal in one tick. Both now pass the
per-arm commissioning FK limiter and configured PARK gripper step to the capture. The
full resting pose supplies FK, but only the gripper receives goal/torque writes; the
full row-10 sampling interval follows the closing ramp. Existing sample and torque
assertions remain intact. Red → 3 failed, 14 passed; green capture/FK set → 18 passed
in 0.91s. Scoped ruff check passed; format → 5 files already formatted.

P1-10: reusing a slew work directory after a freeze could overwrite its limits snapshot
and relabel old trials. The adapter now preserves the initial snapshot and refuses
changed or missing limits in a nonempty directory before connecting. After isolating
the optional adapter import in the fixture, red → 2 failed, 6 deselected; green slew
and injection set → 22 passed in 0.43s. Scoped lint and format passed.

P1-3: config snapshots now retain actual named version fields and a common version
projection, including qa_gate_version, gate_thresholds_version and schema_version.
Red → 4 failed, 2 deselected (null or absent metadata); green → 6 passed in 0.11s.
Scoped lint and format passed. P1-6/P2-3: the commissioning summary table now matches
ADR-0004's externally operated inline disconnect, 20 sessions and unverified setup;
red → 1 failed, 3 deselected; green documentation set → 4 passed in 0.01s.

P1-3 EVAL assembly also now joins each packet to its saved armed/slot record before creating
the bundle: session id, complete authorization, checkpoint, task, IC, supervising human
and authorization validity at launch must match. Assembly later than the authorization's
expiry remains allowed; no later timestamp is substituted for execution. Both armed and
provenance inputs are named and hashed in steps. Red → 14 failed, 8 passed; green EVAL set
→ 22 passed in 4.42s. Gate-2 verdict rules and the foreign-spec INVALID_EVIDENCE assertion
are unchanged. The SHADOW packet binding is the remaining review follow-up.

Parent verification of the integrated capture, handoff, slew and core provenance set →
41 passed in 1.09s; EVAL set → 22 passed in 4.81s; scoped ruff check passed, format →
11 files already formatted, public-text scan → 0 problems.

### P2-3 — accepted session limits

The collection SOP and the handoff state the accepted one-retry Status/telemetry bus-loss
behavior: latch, no further goals, e-stop prompt, new session after resolving the cause.
They retain TELEOP/SHADOW saturation HOLD at more than 15 clamped ticks in one second or
ten consecutive with a non-decreasing gap, and require natural row-2 motions to stay below
that sustained condition. The SOP now names the full Week-0/EEM/S4 prerequisites as well.
The row-6 summary table correction is recorded in the review follow-up above.
Red collection contract → 1 failed, 2 deselected; green documentation set → 4 passed in 0.01s.
Scoped lint and format passed; public-text scan → 0 problems.

### P2-4 — superseded plan-code notice

Added a short notice near the plan index top: Tasks 5.2, 5.5, 5.10, 6.11 and corrected G7
code blocks are superseded by their matching implementation notes. Tasks 7.49, 7.50 and
Run 3 items exist here; original plan code blocks are retained. Red index/artifact contracts
→ 2 failed, 1 deselected (missing notice and missing worksheets); green documentation set
→ 4 passed in 0.01s. Scoped lint and format passed; public-text scan → 0 problems.

### P2-5 — owner hardware worksheets

Added the design 4.6 BOM fields (part, quantity, source, date, price, lead time), with no
invented procurement values, and two Mermaid wiring skeletons. S1 shows the mushroom's
separate coil/monitoring contacts, self-holding contactor, ARM and D-08 coil interlock;
S14 shows each follower's separate supply, servo-1/servo-4 injections and 5 A fused branches.
Sources are appendix Table 1.15 and Table 8a S1/S14. Both are owner-to-complete and physically
unverified, referenced by handoff preparation and row 01. They are worksheets, not completed
wiring or acceptance evidence. Red/green is the artifact contract in P2-4 above; all four
documentation contracts pass, scoped lint/format pass and public-text scan reports 0 problems.

### P1-3 final review — bind SHADOW to its captured packet

The driver now retains session/task/capture time and the exact provenance SHA-256 before
streaming, then includes that binding in `shadow.json` after teardown. Promotion assembly
requires it and validates the matching packet, checkpoint and HW_SESSION at capture time
before creating the bundle. Same-checkpoint records from another session or authorization
cannot be silently mixed. The binding is carried into the hash-chained shadow-record step.
SHADOW validates its existing `--task` against HW_SESSION.task before connecting and again
at capture; the handoff gives the same task to SHADOW and the ExperimentSpec. Pure diagnostic
shadow records remain supported, but do not supply hardware promotion evidence. No Gate-2
verdict rule changed.

Red promotion/shadow/driver set → 15 failed, 23 passed; green → 38 passed in 1.04s.
EVAL/rollout/core-provenance compatibility set → 37 passed in 4.87s. Named ruff check passed;
format → 7 files already formatted. All review findings in this run are resolved in local
code, tests or owner procedures; no hardware acceptance has been inferred from the fakes.

### P2 group and final local verification

`uv run --locked pytest -m "not hardware and not mps and not slow"`
→ 1109 passed, 2 deselected in 17.48s.
`uv run ruff check` → All checks passed!
`uv run ruff format --check` → 321 files already formatted.
`uv run python -m kedalion.public_text` → public text: 0 problem(s).

The only new owner decision requested during Run 3 was the explicitly authorized narrow
pre-EEM acceptance tier for calibration and payload acceptance. D-G remains open pending pilot evidence; no envelope choice was substituted. Owner STOPs remain the physical evidence/procedures, EEM sign-off and the
four Table 2 protection values. The D-05 negotiated-format observer, D-06/payload acceptance,
D-E inline disconnect and wiring/bench measurements remain unverified until performed by
the owner with the supervising human. Phase-2 intrinsics/pose-contract work remains deferred.
Outward actions remain unauthorized and out of this run; no remote or upload was performed.

Final audit after implementation commit `76837d9`:
`uv run python -m kedalion.public_text --history` → public text: 0 problem(s).
`git status --short` and `git remote -v` both produced no output. Across Run 3, the only
changed protected path is the explicitly authorized `configs/safety/limits.yaml` for P1-4.
The lock, project metadata, CI, boundary tests, public-text scanner and third-party files
are unchanged from the reviewed Run 2 commit. No neighbour repository was modified; no
hardware, remote action or upload was executed. All 21 requested Run 3 items are committed;
the handoff's physical procedures and owner STOPs remain ready for the owner, not executed.


## Run 4 (real-servo review)

Local-only continuation from `10726fa` (247 commits). All hardware procedures remain
ready for the owner, not executed. D-F through D-K are the owner's binding instructions;
D-G remains deferred until the kept-pilot dry run. Protected paths change only as authorized.

### P0-1 — tracking reference, pilot bootstrap and encoder floor

The detector excludes jaws, whose object contact is governed by the class-C latch. Until
frozen it records arm error values and TRACKING_ERROR sidecar flags without HOLD, so TELEOP
and SHADOW can collect the pilot; AUTONOMOUS still requires the freeze. The arm-only schema
rejects grippers and incomplete maps. Tracking uses the previous applied target, not the new
proposal. A P-only lag fake approaches half the remaining error per tick, rounds observations
to 360/4095 degree steps, and keeps its jaw blocked at the object. Normal motion/quantized
targets/grasp continue; a stalled arm HOLDs after crossing its measured bound.

`speed_caps tracking` now requires `--hold-evidence`, `--pilot-evidence`, `--evidence-dir`
and `--run-id` as well as `--frozen-by`. It binds the Task 7.40 and 7.39 records and takes
the D-F maximum (the original Run 4 sub-step refusal is superseded by Run 5 D-L) of 1.5 times static error,
1.5 times kept-pilot in-motion p99.9, and one encoder step. It seals source sidecars/review,
holding capture and tracking.json, writes RECORDED block1-18-tracking-error and bumps limits.
The old TELEOP-refusal expectation and gripper-bound assertion were replaced because they
encoded the reviewed defects; partial-map, source integrity and version assertions remain.

Red: real-servo regression set -> 6 failed (missing log event and jaw-bound lookups).
Freeze/preflight set -> 5 failed, 11 passed (new inputs, arm-only map and pilot bootstrap).
Green: tracking, speed-caps, guarded-device and guarded-supervision set -> 46 passed in 1.37s.
Scoped ruff check passed; scoped format check: 7 files already formatted. The handoff freeze
moves after Task 7.39, before the 100-episode dataset. Physical tracking remains unverified.


### P0-2 — passive joint-map producer and accepted evidence

Added `block1_hw joint-map --bus follower_left|follower_right --measurements FILE
--evidence-dir E --run-id R` with the existing human/session arguments. It reads calibration
and torque state without register writes, prompts for each owner-placed reference, fits the
five body-joint signs (+/-1) and offsets from measured XYZ, and reports every FK residual.
At least three distinct references include horizontal and both wrist-flex +/-90 poses;
rank-deficient excitation refuses. A PASS requires <=15 mm on every pose, binds the physical
adapter/unit, calibration, model and fitted map, then versions the mapping config.
Both the commissioning limiter and cage require the matching PASS and unchanged sealed bytes.
The pre-EEM prerequisite set is used only for this read-only command: no energizing permission
was added. Torque is checked before each placement and capture, and disconnect sends no write.

New owner decision: measured model-space jaw endpoints at calibrated 0 and 100 are accepted
as additional owner observations. The fixed-body gripperframe XYZ cannot observe the moving
jaw, so missing endpoints refuse identification; nominal endpoints are never inferred.

Red confirmed against the previous consumers: hand-edited identified status did not refuse
(1 failed). Green producer/fitter/consumer set: 18 passed in 45.18s, including quantized
positions, tampered/missing/wrong-unit evidence, enabled torque and >15 mm failure. Numerical
least-squares iteration budget is computation only; the physical acceptance threshold remains
Table 9's 15 mm. Scoped formatting/import fixes and full lint passed.

P0 checkpoint (including the concurrently completed P1-1/P1-5 and documentation patches):
`uv run --locked pytest -m "not hardware and not mps and not slow"`
-> 1153 passed, 2 deselected in 63.17s.
`uv run ruff check` -> All checks passed!
`uv run ruff format --check` -> 327 files already formatted.
`uv run python -m kedalion.public_text` -> public text: 0 problem(s).

### P1-1 — PARK/RECOVERY caps and velocity/duration refusals

Task 7.50 retains shipped PARK and RECOVERY caps (arm 1 degree/tick, gripper 5), citing
Table 8b/8c, while only TELEOP and AUTONOMOUS use the demonstrated-step derivation. It binds
the Task 7.40-frozen Goal_Velocity configuration and refuses a derived arm cap above its
step/s ceiling converted at 360/4095 degrees/step and the configured loop rate. No clipping.
Per-motor worst-case PARK duration uses the largest kept-pilot distance from the measured
rest pose, whole cap ticks and configured still time; exceeding park.timeout_s is an owner
STOP. Rest pose and velocity units must already be measured. Historical ratio assertions
were corrected: 0.3 PARK/1.5 gripper RECOVERY were wrong; their replacements assert 1 and 5.
Red speed set: 3 failed, 5 passed. Green: 8 passed in 1.53s; full checkpoint above passes.
The false attribution of mode ratios to S6 is superseded by this correction.

### P1-5 — e-stop timeout and partial-response margin

Both follower captures apply the Table 5 timeout: 10 ms floor before row 15 exists, derived
per-bus value afterward; an invalid existing record refuses. Release uses a threading.Event
and timestamp instead of repeatedly scanning the events list. estop_result.json records
per-bus allowance_ms, healthy_read_p999_ms and serial_timeout_ms. The partial-read rule remains;
partial replies consume the packet timeout before the next silent request. The row-13
procedure describes staggered brown-out margin. Agent-observed red: 5 failed, 8 passed for
missing timeouts/release signal/allowance fields. Root-verified green: 24 passed in 0.09s.
A fake partial reply waits its packet timeout: dark at press+10 ms passes (21 ms bound),
dark at press+95 ms fails (106 ms bound). Hardware timing remains unverified.


### P1-2 — commissioned peak from kept uncommissioned pilot

The GuardedRobot sidecar marks COMMISSIONING_FK whenever the FK limiter further reduces a
nominal slew-limited step. The peak producer refuses that flag, takes `--session-dir` and
`--review` from the reviewer-kept pilot (at least ten), verifies each raw sidecar's episode
index, seals review and source bytes, and re-derives at freeze. It keeps the no-load prior
until then. Existing raw dt/unwrap, margin-once, tamper and version assertions remain; the
old arbitrary single-capture fixture now supplies ten kept pilot episodes and one rejected.
Red: 10 failed, 15 passed. Green with tracking/guarded supervision: 49 passed in 0.45s.

### P1-3 — speed prerequisite and report-only clamp pilot dry run

Both measure and freeze refuse with exit 2 and `run Task 7.50 first` while measured_caps is
TBD-measure. AUTONOMOUS preflight also refuses. `clamp_warning measure --dry-run --session-dir
S --review R` replays only reviewer-kept pilot episodes using the frozen caps, prints the
counter/capped report and writes no record, evidence directory, freeze or config change.
The dry-run episode minimum is the existing ten-episode pilot rule; the 10,000-tick minimum
remains. Normal measurement still requires 100 Gate-1 PASS episodes. A capped report prints
the D-G STOP; neither envelope option is implemented. Red: 5 failed, 14 passed. Green:
19 passed in 1.64s. Tests now plant measured caps before testing the existing warning freeze.

### P1-6 — one session-end PARK and wall-clock pacing

A slot records that it attempted session-end PARK, so _finish never restarts a timed-out
HOLD-to-PARK cycle. The shared helper uses rt_clock.Pacer, includes observation work within
the configured period, and emits the requested HOLD notice once through a callback. Rollout
routes the callback to the controlling terminal. Red: 2 failed, 9 passed. Green rollout set:
11 passed in 0.14s; record/rollout compatibility: 28 passed in 0.21s. A fake adds 10 ms of
observation work per tick and verifies the HOLD plus rest completes between 60 and 61 s.
The prior storage-failure test callback accepts the new notice keyword; assertions unchanged.

### P2-1 — synthetic slew attribution

Each trial records fk_reduced and slew_only_bounded. It is missed if FK further reduced the
step or the applied target differs from the nominal slew result. The stub receives only
motor/direction pairs whose single cap step fits the current-pose FK bound; no goal is sent
by this probe eligibility calculation. Red: 2 failed, 8 passed. Green: 10 passed in 0.21s,
including an intentionally nonconforming probe that must be scored missed.

### P2-2 — lock the Block-1 tier independently of S4

Added adapter parametrizations with all Week-0, S4 and the session S2 present. Block-1
entrypoints refuse specifically for block1-00-eem-freeze; calibration and payload acceptance
pass their narrow pre-EEM gate. Existing implementation was already correct, so initial
regressions passed; a temporary mutation of Block-1 calls to the acceptance tier produced
2 failures (4 deselected) in 0.10s, then the original code was restored. Green tier set:
24 passed in 0.36s; tier/Status compatibility set: 37 passed in 0.41s. No gate was weakened.

### P2-3 — signed leader alignment guidance

The prompt lists each distant key, signed delta and cap, including session start before
any goal write. Red: one new prompt assertion failed; two unrelated callback-signature
failures from P1-6 were diagnosed and corrected without changing their assertions. Green
record/rollout set: 28 passed in 0.21s. The 90-unit jaw jump and -12-degree arm offset are
fixture values, not claimed measurements.


### P1-4 — Status cadence/retry and independent promotion sources

Status now follows the telemetry cadence (30 ticks at the configured 30 Hz, Table 2
62/63/65/69), and each Status/telemetry sync_read requests one retry (D-K/design 3.5).
Run 5 corrects the original assumption: LeRobot checks the communication result; its SDK
discards packet error bytes unless SidecarRobot captures readRx. First-attempt
failure followed by a successful retry records the retry without latching bus loss; two
failed attempts latch it. Red: 3 failed, 8 passed. Green Status/tier set: 37 passed in 0.41s,
including separate Status and Present_Temperature late replies. Collection/evaluation text
states the actual one-retry behavior.

The owner approved explicit tick sources after the denominator question. TickRecord now
labels SHADOW and AUTONOMOUS_LOOP_BENCH. Latency uses only the latter; SHADOW divergence uses
only the former, with contiguous indices checked independently. No thresholds changed.
Archived source-less planted evidence retains its original LEGACY verdict projection;
mixing legacy and explicit rows refuses. New hardware bundle assembly requires a sealed bench.
The hold-still commissioning command uses the AUTONOMOUS cap/register profile, nominal
limiter, cage and pedal through the existing PolicyFeed/clock, without leader reads. Its
TELEOP_RECORD state is explicit in the evidence: a fixed commissioning stub does not assert
ARMED permission for a learned policy before the promotion it produces. The command requires
frozen AUTONOMOUS preflight values, current Block-1 permission and a human-issued HW_SESSION;
it preserves the distinct SHADOW session, thermal preflight and PARK/e-stop teardown.

Bench timing is re-derived from the sealed sidecar; wrong profile/policy/clock, discontinuous
or failed/held ticks, altered timings, provenance or permission refuse. Both execution packets,
the bench digest, matching config/USB/calibration identity and task/checkpoint bindings enter
promotion. Unequal-length regressions use 3 SHADOW ticks at 50 ms and 10000 bench ticks at
2 ms (PASS) or 25 ms (latency failure); SHADOW divergence keeps its own denominator.

Red: Gate source tests 7 failed, 7 passed; legacy finding compatibility 1 failed; bench source
and CLI tests 16 failed; setup-corrected orchestration regressions 2 failed, 19 passed (prior
packet overwrite and the ExitRecord threshold type); bundle source/API 2 failed, hardware
identity 2 failed and authorization 2 failed; handoff contract 1 failed, 8 passed. Green:
Gate/planted/CLI 39 passed in 1.09s; bundle 29 passed in 2.97s; combined bench/bundle/Gate set
65 passed in 3.72s. Existing step-chain assertions were retained with their indices shifted
for the added bench step. Ruff check passed and 329 files were formatted at that checkpoint.
Handoff step 41 now names the exact bench and assembly commands. Documentation tests:
15 passed in 0.06s. A subsequent review found setup-before-READY and policy-process-close
exceptions could skip cleanup. Added separate regressions (each 1 failed) and kept the
pre-READY e-stop fallback/no goal writes, plus normal PARK cleanup even when
policy shutdown raises. Green bench/self-test set: 55 passed in 0.57s. Hardware remains
ready for the owner, not executed.

### P1-7 — corrected owner commands and PARK notice

The handoff uses SPUSBHostDataType plus ioreg, refuses empty outputs, installs/verifies
ffmpeg, uses grep and ffmpeg's own device enumeration, and includes the exact HwSession
JSON keys (no session_id). Required recording cameras are two wrist D-05 units and the
actual overhead; the handheld is optional at this stage. Step 43/evaluation explicitly
state the 60 s automatic cage-unscreened PARK after HOLD. Documentation-contract red set:
8 failed in 0.04s (agent-observed). Green handoff contracts: 14 passed in 0.04s.

### P2-4 — macOS receipt docstring

rig_lerobot now states FOURCC is unreported on AVFoundation, receipt cannot verify negotiated
format, and the separate D-05 observer remains unverified. Covered by the same red/green
handoff contract set as P1-7; scoped lint/format pass.

### P2-5 — row-6 topology correction

ADR-0004 and the procedure now state that S14's servo-4 feed leaves motors 3-6 powered and
uncommandable after opening the 2-3 data lead; settling follows the e-stop. The appendix's
power-loss statement is explicitly inconsistent with S14. Covered by the red/green handoff
contracts. The inline disconnect remains an owner-built, unverified artifact.

### P2-6 — missing design producers and deferred scope

Added future Task 7.51 for Table 6 rolling-QR glass-to-host commissioning (OpenCV decode,
at least 120 frames per camera, measured render delay, mean/SD, sealed exit record), with
the host-clock LED variant documented only. Added future Task 7.52 for the design 3.7 data
card from session metadata, ledger and photometric records, refusing invented missing data.
These are tasks, not implemented producers. RECOVERY operator-jog, optional braked release,
Phase-2 items and Block-2 ladder remain explicitly deferred with their design/table sources.
Covered by the red/green documentation-contract set.

### P2-7 — physical unverified list

The handoff lists all eight requested observations: real-servo tracking, S2 timestamp and
garbage bytes, negotiated MJPEG, camera indices across reboots, twelve-joint alignment,
rising baseline frequency, real SHADOW/AUTONOMOUS timing, and row-8 margin. All are ready
for the owner, not executed. Covered by the red/green documentation contracts.

### P2-8 — historical corrections and visible STOPs

Removed the assertion that no design questions remain, the incorrect S6 ratio attribution
and the zero-error freeze claim. D-G and speed/PARK/static/mapping refusals appear in the
handoff and first line. The P1-4 source-schema decision was subsequently approved. Existing EEM,
Table 2 and physical evidence STOPs remain. No D-G envelope choice has been implemented.
Covered by the red/green documentation contracts; historical assertions were corrected
because the owner review supersedes them, without changing the reference plan code blocks.


### P2-1 follow-up — offline row-2 attribution

Final inspection found the offline synthetic-trial converter trusted only `missed`. It now
also requires explicit fk_reduced=false and slew_only_bounded=true; absent fields or
contradictory attribution cannot count as a successful injection. Existing good fixtures
now carry those required fields; all earlier count and failure assertions remain. Red:
3 failed, 10 passed. Green slew/injection set: 27 passed in 0.44s. Ruff check passed and
327 files already formatted. This closes the same P2-1 requirement at both capture and
recording boundaries.


### P1-1 follow-up — unmeasured prerequisite CLI refusal

A missing Goal_Velocity freeze already stopped derivation, but NotMeasuredError escaped the
CLI's refusal handler. Added a regression (1 failed in 1.05s), then handled that typed refusal
as exit 2 without creating evidence. Green speed set: 9 passed in 1.85s; lint passed and
327 files already formatted. No threshold or expectation was relaxed.


### P1/P2 checkpoint before the tick-source approval

At this checkpoint, all independent Run 4 work was committed. P0-1/P0-2, P1-1/P1-2/P1-3/P1-5/P1-6/P1-7 and
P2-1 through P2-8 are complete in local code/tests/docs. P1-4's Status cadence and one retry
were complete; the AUTONOMOUS stub loop-bench and promotion integration were STOPped for
the then-pending explicit tick-source decision, subsequently approved and completed above.

`uv run --locked pytest -m "not hardware and not mps and not slow"`
-> 1186 passed, 2 deselected in 65.14s.
`uv run ruff check` -> All checks passed!
`uv run ruff format --check` -> 327 files already formatted.
`uv run python -m kedalion.public_text` -> public text: 0 problem(s).
`uv run python -m kedalion.public_text --history` at `8af9669`
-> public text: 0 problem(s).

The working tree and `git remote -v` were empty before this verification-note commit.
Every protected path is unchanged from Run 3 (`10726fa`). No hardware procedure, capture,
calibration, flashing, device enumeration, outward action or upload was executed; no other
repository was modified. Current physical procedures are ready for the owner, not executed;
step 41 was then a code/design STOP, resolved after the approval below. Future Tasks 7.51/7.52
are documented implementation tasks.
The measured-jaw-endpoint decision is accepted; D-G remains evidence-dependent and unresolved.
The first line now names the remaining owner evidence and conditional STOPs.


### Run 4 final P1/P2 checkpoint after source approval

The first complete-suite attempt found one banned claim in the new notes: 1 failed,
1228 passed, 2 deselected in 68.09s. Corrected that wording; the public-text scanner
returned 0 problems. No code or assertion changed for this correction.

Final P1/P2 checks after the owner-approved source integration:

- `uv run --locked pytest -m "not hardware and not mps and not slow"`:
  1229 passed, 2 deselected in 68.86s (0:01:08).
- `uv run ruff check`: All checks passed!
- `uv run ruff format --check`: 329 files already formatted.
- `uv run python -m kedalion.public_text`: public text: 0 problem(s).
- `uv run python -m kedalion.public_text --history` through the prior checkpoint commit:
  public text: 0 problem(s); the new tree was scanned separately before committing.

All 17 Run 4 items are implemented or documented as requested, with red/green records above.
The two additional owner decisions (measured jaw endpoints; explicit tick sources) are
applied. D-G remains deferred until pilot evidence; none of its envelope alternatives was
implemented. Conditional speed/PARK/static-error/mapping refusals and the EEM, Table 2 and
physical acceptance STOPs remain in the first line and handoff. No hardware operation,
outward action, upload or other-repository modification occurred. Protected paths are
unchanged from Run 3. The repository has no remote.


## Run 5 (pre-step-16 review)

Preflight: P0-1 consumes Task 7.39 pilot evidence, which did not retain register read-backs;
its producer now seals those source files. P0-2 shares joint-map evidence with cage and
gripper-gap consumers. The requested universal 2-degree offset refusal conflicts with a
passing noisy fixture: the pinned wrist-flex geometry moves the point only about 5.57 mm
under 2 degrees, below the 15 mm residual bound even without measurement noise. The owner
authorized model-derived per-joint offset bounds (D-O); the geometric rule and its tests
are recorded below. Independent work continued during that decision. P1-1 shares the sidecar integrity fields with Gate 1 and the supervisor.
P1-2 retains separate loop and chunk denominators. P2 produces measurement/card records
consumed by the owner handoff; physical execution remains unverified.

### P0-1 — static floor and pilot register provenance

D-L removes the incorrect static sub-step refusal. The D-F maximum retains one encoder
step (Table 1.11) and static_below_step reports the affected arm motors. Empty/missing
captures still refuse. The integration capture now follows lift_capture's shape: only
shoulder_lift has static load error, pan and roll sit exactly on their goal step; pan's
frozen bound comes from the pilot term. The old sub-step refusal assertion was replaced
because D-L explicitly reverses it; floor, source binding and version assertions remain.
Task 7.39 seals actual session register records, and tracking.json retains both followers'
Acceleration/Goal_Velocity read-backs per observed mode; absent, incomplete, mismatched or
changing profiles refuse tracking freeze. The handoff adds the D-G-linked owner decision
on AUTONOMOUS-profile motion sampling (TELEOP Acceleration 254 versus AUTONOMOUS 100).

Red: 3 failed, 7 passed for the floor/record tests; after the floor fix, 2 failed, 8 passed
for missing register evidence/reporting. Green: speed/pilot/tracking set 20 passed in 3.45s;
scoped ruff check passed, 3 files formatted. Handoff contract red: 1 failed in 0.03s; green Run 4/5 handoff set: 10 passed in 0.03s.


### P1-1 — every-tick reply integrity; P1-3 telemetry short-circuit

Verified the cached feetech-servo-sdk 1.0.0 GroupSyncRead.rxPacket discards readRx's third
return value, and LeRobot 0.6.1 checks only the communication result. SidecarRobot now
wraps the follower packet handler for each existing sync-read, restores it in finally,
and retains per-motor packet_error bits (OR across replies/retries). No extra traffic is
sent. Gate 1 receives a bus.packet_error finding, and the supervisor applies its existing
Status-bit reactions each tick. Register 65 remains at 1 Hz with one retry. status_every_ticks
is now honoured; the former test's argument 1 was corrected to 30 because its expectation
encoded the ignored setting, and an independent-cadence regression was added. After an
exhausted observation, Status or telemetry poll, remaining registers are marked failed
without reading them, limiting the failed poll to its two timeout attempts.

Red: 10 failed, 28 passed; retaining a packet error across a partial-read retry: 1 failed.
Green: 39 passed in 0.21s, then broader sidecar/Gate-1/supervisor set 122 passed in 0.61s.
Scoped lint and format passed. Documentation contract red: 1 failed, 1 passed. Its initially overbroad ban on any
LeRobot-check wording was replaced with an assertion of the actual communication-only
check; the former would reject the corrected factual sentence.

### P1-3 — terminal notice fallback and natural slew attribution

A missing controlling terminal now falls back to print, so its operator notice cannot
skip the HOLD-to-PARK sequence. Natural over-cap ticks containing COMMISSIONING_FK remain
trials but receive no slew reaction credit. Red: 2 failed, 25 passed; green rollout,
injection-log and slew set: 40 passed in 0.60s. Scoped lint/format passed. Telemetry's
first-failure short-circuit and its regression are recorded with P1-1 above.


### P1-4 — owner command and scope corrections

USB-report refusals now return false without exiting the owner's shell. Codec instructions
retain ffmpeg's actual listed 640x480 rate if 30 is rejected. Step 33 lists the three owner
options at the Goal_Velocity ceiling and links them to D-G. The unverified list adds CH343
per-read/poll timing, bound/speed tracking-HOLD latency and its force limitation, row-13
hold-up/garbage bytes and row-15 sequential timing. The original final report is labelled
historical; the task table now includes 7.49–7.52. The acceptance-tier comment and parameterized
test include torque-off joint-map. Documentation red: 1 failed; the added tier case initially
lacked the owner-file precondition, corrected with a parsed input stand-in before testing the
real gate. No device API is called.


### P0-2 — identifiable maps, held-out validation and physical references

D-M supplies calibrated wrist-roll neutral/+90 readings; XYZ fits only the other four body
joints. Every alternate sign candidate within the 15 mm fit residual bound refuses, with
second-best residuals reported. At least as many held-out observations as fitting poses
are required and excluded from fitting; both residual sets enter joint_map.json and the
exit record. The additive optional ExitRecord measurements field preserves old serialized
records when absent. Named wrist-flex references must have captured q on opposite sides
of zero. The owner file is read once; the exact parsed snapshot is captured and sealed.
Gripper-gap now requires both units' existing bound PASS records.

The universal 2-degree rule was unachievable for the pinned wrist-flex geometry: its
maximum 2-degree tip displacement is bounded by 5.675 mm, below 15 mm even for perfect
observations (so101.xml wrist-to-gripper body offset plus gripperframe site offset). The
owner authorized model-derived per-joint bounds, D-O. For each fitted joint, R_j is the sum
of descendant MJCF body-offset lengths and the site-offset length, a geometric upper bound.
The reference chord is d = 2 R_pan sin(2 degrees / 2), using Table 9's proximal reference.
Each joint bound is theta_j = 2 asin(d / (2 R_j)). The pinned-model bounds are approximately
2, 2.313279, 3.215215 and 5.886777 degrees for pan, lift, elbow and wrist flex. These are
model-derived, not measured values. Exact per-pose feasible angular arcs are intersected
on the principal rotation interval; a feasible single offset at or beyond its bound refuses.
The model levers, chord, bounds and feasible intervals are recorded. The 15 mm fit/held-out
limit is unchanged.

Red: fitter API 9 failed; capture set 6 failed/6 errors/6 passed; offset API 11 failed;
read-once mutation 1 failed; gripper-gap 1 failed; exit-record extension 1 failed. Green:
combined joint-map/consumer/exit suite 42 passed in 19.33s; scoped ruff clean and 9 files
formatted. The old random-only fixture falsely called a short-lever pose horizontal and
correctly failed the offset check. Retained all twelve random fit/validation observations
and their sign/offset assertions, adding actual horizontal fit/held-out observations.
The varied fixture with about 3 mm noise passes; fixed-pan and fixed-lift/elbow sets refuse.
Handoff/procedure contract red: 1 failed, 3 passed; green: 4 passed in 0.02s.

Step 16 now documents varied/reproducible supports, held-out poses, roll marks, model base
and gripperframe datums and measured jaw angles using the CAD/protractor method. Cage
acceptance uses fresh poses with the frozen map and no refit, matching step 25. All physical
procedures are ready for the owner, not executed.


### Integration correction — additive packet field and pinned bytes

The first full P0 checkpoint found 1 failed, 1294 passed, 2 deselected in 41.51s:
the existing pinned clean-control hash changed because packet_error=None was emitted in
legacy sidecars. Omit only this absent additive field, as for optional ExitRecord measurements;
new packet values remain serialized. No pinned hash or assertion changed. Focused green:
15 passed in 0.10s. A first targeted command named a nonexistent test file and ran no tests;
it was corrected to the existing Gate-1 schema/builder/adapter files.


### P1-2 — scoped latency and SHADOW turnaround

D-N adds a hard per-chunk turnaround gate at Table 5's exact 0.5 × n_action_steps / fps
budget, with a separate chunk count and over-budget count. Explicit-source bundles require
chunk evidence; legacy source-less fixtures retain their former format. Promotion validates
runtime/config-capture budget identity and binds both execution packets. Measurements name
AUTONOMOUS_LOOP_BENCH hold-still stub and omitted learned inference, motion-dependent load
and post-write dataset/video work. Checkpoint identity is not a learned-policy loop-latency
claim. Shared rollout feature/payload construction now carries real observation bytes on
stub refill ticks. Evaluation and step 41 state this scope.

Red: five gate/payload failures, four assembler failures and two captured-config failures.
The old clean fixture delayed each chunk by about 20 s under StepClock; its SHADOW count
was corrected to 100 ticks (about 200 ms), retaining the 10000-tick bench and all assertions.
It was not valid clean evidence for the newly required chunk budget. Green: 133 passed in
4.53s; scoped lint/format clean. Documentation red: 1 failed in 0.02s; combined handoff/tier
green: 30 passed in 1.30s. P1-4's earlier Run 4/5 handoff+tier green was 37 passed in 0.43s.

A repeated full checkpoint overlapped the intentionally red P2 protocol tests: 2 failed,
1296 passed, 2 deselected in 41.17s for not-yet-created procedure files; its format check
also observed the new test before formatting. All edits are completed before the final
group checks below; these intermediate results are retained rather than presented as green.


### P2 — Tasks 7.51 and 7.52 software producers

Task 7.51 adds an OpenCV rolling-QR capture adapter with fake-camera tests and an offline
producer: at least 120 decoded frames for each configured stream, measured render-delay
correction, mean/population SD, frame/source digests and a sealed RECORDED
block1-20-camera-latency. Missing/partial streams, short captures, missing measured delay
and changed frame bytes refuse. Capture is per camera, not a concurrent USB-contention test.
No camera was opened; render-delay observation and physical capture remain owner work.

Task 7.52 seals source metadata, the latest Gate-1 ledger verdicts and actual photometric
read-backs into JSON/Markdown data cards, with counts, digests and explicit unverified fields.
Missing metadata remains INCOMPLETE, consistent with the existing Task 7.52 specification;
malformed files and known conflicting session identities refuse. No sample metadata is
invented. Missing/TBD session identity remains unverified rather than becoming a conflicting
known identity. Records are RECORDED block1-21-data-card and add no gate authority.

Red: initial ten missing-producer failures; follow-ups covered partial camera coverage,
incomplete metadata, malformed controls and missing session identity (last: 2 failed,
10 passed). Green: final producer set 22 passed in 0.53s; scoped ruff/format clean.
Procedure contracts red: 2 missing-document failures; green: 2 passed in 0.02s. Handoff
ordering red: 1 failed; green: 6 passed in 0.01s. Source-session follow-up red: 1 failed;
the handoff now selects each actual demonstration session, since evaluation-only sessions
have no Gate-1 ledger. The final report includes these cards, retaining any incomplete facts.

The next full integration attempt found only the retained Run-4 documentation assertion:
1 failed, 1298 passed, 2 deselected in 41.02s. Restored its required factual phrases
(rolling QR, mean and SD, session metadata) in the updated task descriptions; no assertion
was removed or weakened. The producer status is now software complete, while physical
execution, LED implementation and proprioception/actuation sinusoid remain unexecuted/deferred.


### P0 group checkpoint

With concurrent P1/P2 changes present, all final item files stable:

- `uv run --locked pytest -m "not hardware and not mps and not slow"`: 1299 passed,
  2 deselected in 41.63s.
- `uv run ruff check`: All checks passed!
- `uv run ruff format --check`: 340 files already formatted.
- `uv run python -m kedalion.public_text`: public text: 0 problem(s).

Independent read-only joint-map review found no concrete defect; 29 scoped tests passed
in 18.53s, and 20000 analytic offset classifications matched MuJoCo FK. P1-2 source/payload
review also found no concrete defect. The retained Run-4/5 and new producer procedure tests
passed together: 17 passed in 0.04s. Protected paths remain unchanged from Run 4; no remote.


### P0-1 handoff visibility follow-up

The tracking-profile STOP was present in step 32 and commissioning.md; repeat it in the
handoff's global Owner STOPs block so it is visible before any procedure. Narrow contract
red: 1 failed in 0.03s. No detector/freeze behavior changed.


### P1 group checkpoint

- `uv run --locked pytest -m "not hardware and not mps and not slow"`: 1299 passed,
  2 deselected in 42.04s.
- `uv run ruff check`: All checks passed!
- `uv run ruff format --check`: 340 files already formatted.
- `uv run python -m kedalion.public_text`: public text: 0 problem(s).

The global tracking-STOP documentation follow-up passed all six Run-5 handoff contracts
in 0.01s after this suite. No runtime/config threshold changed after the checkpoint.


### P2 group and Run 5 local completion

- `uv run --locked pytest -m "not hardware and not mps and not slow"`: 1299 passed,
  2 deselected in 43.06s.
- `uv run ruff check`: All checks passed!
- `uv run ruff format --check`: 340 files already formatted.
- `uv run python -m kedalion.public_text`: public text: 0 problem(s).
- `uv run python -m kedalion.public_text --history`: public text: 0 problem(s)
  through the P1 commits; final committed history is checked again after this record.

P0-1, P0-2, P1-1, P1-2, P1-3, P1-4 and P2 (Tasks 7.51/7.52) are implemented,
with red/green records above. The owner accepted D-O's model-derived offset bound; D-L,
D-M and D-N are applied. D-G remains deferred until evidence, and the AUTONOMOUS-profile
in-motion sampling decision remains required unless D-G option (a) is chosen. Conditional
speed/PARK refusals, joint-map measurements, measured screen render delay, EEM sign-off,
four Table 2 choices and physical acceptance remain explicit owner work. No cap/envelope
alternative, measured number or sampling rule was guessed. All physical procedures are
ready for the owner, not executed. No remote, upload, hardware operation or other-repository
modification occurred; protected paths are unchanged from Run 4. The final local commit
count is verified after the producer commit; the worktree and history are checked then.


## Run 6 (joint-map acceptance)

D-P supersedes D-O: position validation is the acceptance claim; one-at-a-time offset arcs
are informational, not a bound on coupled offsets. P0 replaces the offset gate, compares
refit sign candidates relatively and against held-out measurements, requires diverse
owner-labelled poses and reports cage keypoints. The Jacobian rank check guards against
degenerate input only; it is not an identifiability test. The monotonicity requirement was
checked explicitly; the owner-approved limitation and counterexample are recorded below.

### P1 — pilot provenance, timing scope and operator observations

Documentation/measurement-label red: 5 failed in 0.12s (four handoff contracts and missing
mean_ms_label). Pilot connect mismatches now require a new session directory in steps 30/32
and commissioning.md, matching step 32's refusal of sealed mismatch records. The stale
--sidecar peak command is replaced with the kept non-commissioning pilot session/review
command. Camera mean_ms is labelled an upper bound including one capture iteration of
display dwell. block1-20 gates nothing; its physical measurement is deferred until a
render-delay method exists, removed from the first-line STOP list. No timer or measured
constant was invented. The unverified list adds live reply-bit behavior and SHADOW chunk
tails; step 36 states that FK-reduced natural over-cap ticks miss row 2.


### P0-3 — owner-approved limitation to the monotonicity requirement

A deterministic sim-only varied 8+8 counterexample showed that the requested universal
monotonicity property conflicts with D-P's position gate. With biased fit measurements,
adding +3.772094 mm on X to one held-out target increases its true total error from
12.476480 to 13.034234 mm while reducing its residual from 15.235299 to 14.760950 mm.
Every sign alternative remains separated by more than 300 mm somewhere in the relevant
pose set, so neither sign rule changes the result. This is not cancellation of existing
X-axis error. The owner approved: retain D-P, document and test the limitation. P0-3 is
therefore a counterexample/regression requirement, not an assertion of universal monotonicity.
No acceptance threshold or new sampling rule was substituted. Step 16 and commissioning.md
state the limitation. The rank check remains only a degeneracy guard.

P1 targeted green: 15 passed in 0.41s. An additional source-selection contract caught two
stale prose lines beside the corrected peak command (1 failed in 0.03s); both now describe
review-selected pilot episodes, with no obsolete --sidecar instruction.

### P2 — reject source-less current promotion bundles

Gate thresholds version 3 or later now refuses LEGACY tick sources as INVALID_EVIDENCE
on ticks.sources. Versions 1/2 retain historical compatibility. Red source/version matrix:
4 failed, 4 passed; green: 8 passed. The first compatibility run found 17 failures because
current-v3 planted fixtures still emitted legacy rows. Corrected their evidence format,
not their expected verdicts: v3+ fixtures carry independent bench/SHADOW rows and chunks;
mutations target the correct source. Historical v1/v2 bytes remain legacy. Fixture-format
red: 2 failed, 2 passed; final gate/planted/CLI set: 93 passed in 2.75s, bundle set:
35 passed in 2.91s. Ruff clean; 4 files formatted. CLI tests remain on current version 3,
and every original planted finding is checked across versions 1, 2 and 3.


### P0-1 — informational offsets; D-O superseded

Removed the derived-chord setting and offset refusal from the acceptance path. The
single-offset feasible arcs remain offset_report with not_a_bound: true and an explicit
other-offsets-held-fixed condition. These arcs do not bound coupled error. Replaced exactly
the two superseded D-O expectations: short-lever position-valid data now passes, and the
geometric chord-bound assertion becomes an informational-report assertion. D-P explicitly
requires these replacements; no position or sign assertion was weakened.

### P0-2 — relative and held-out sign alternatives

All fifteen alternative sign maps are refit on fitting poses. Each compares its predictions
with the best candidate at every fit pose (2 times the existing 15 mm limit), and independently
checks every held-out residual against 15 mm. Either ambiguity refuses. Diagnostics retain
the best, second-best and all alternative residuals, separations and reasons, including on
refusal. A regression exercises a held-out ambiguity beyond the second-best candidate.

Exact fixed-pan and fixed-lift/elbow refusals remain. The numerical boundary regression uses
quantized near-fixed pan (plus/minus two encoder ticks), because exact fixed pan permits
identical predictions after offset refit. Its real fitted maxima are 14.879347 mm best and
15.755247 mm second-best, best held-out 8.008528 mm and prediction separation 3.097782 mm:
the old absolute sign check could pass; the relative check refuses. No residual was fabricated
to match the prompt's rounded 14.9/15.5 example.

### P0-3 — final counterexample regression

After the owner's approval above, the retained test perturbs each axis of all 16 fit/held-out
targets away from planted truth. A stronger witness has fitting-target error below 3 mm:
adding 2.265999 mm X increases true error 13.548019 to 13.736214 mm, while residual falls
15.085336 to 14.914175 mm. This records the non-monotone limitation instead of claiming the
original impossible property. Acceptance and its 15 mm threshold were not changed to hide it.

### P0-4 — captured posture diversity

Owner labels require at least three fit extensions and one held-out extension. Captured
held-out readings vary for each fitted joint; three extension pans must differ. Every pair
of captured postures is compared within one encoder step on all joints (Table 1.11). The jaw
uses its calibrated percentage per raw tick, rather than treating gripper percent as degrees.
Zero/negative calibration span refuses. Individual-joint variation/pan diversity uses distinct
readings, not an added two-tick requirement; a one-tick variation regression corrected the
initial overly strict reuse of the duplicate-posture tolerance. No extension is inferred from
XYZ distance. Finite/key validation and matching-unit evidence bindings remain enforced.

### P0-5 — position and cage-keypoint reporting

Each fit/held-out pose reports measured and predicted gripperframe XYZ and residual. Held-out
poses additionally report the gripperframe, six pinned jaw-tip sphere centers and sixteen
corners from the two pinned camera collision boxes. Keypoints are report-only beyond the
gripperframe residual. PASS labels contain the requested position-validated map sentence and
N/M counts; FAIL reports instead say position validation failed. ExitRecord requires an
existing provenance prefix, so both labels use computed before the requested text. This is
the smallest schema-compatible wording correction; no shared exit schema changed.

### P0-6 — regression results

Initial red: 24 failed, 18 passed; noisy relative sign red: 1 failed; one-tick diversity red:
1 failed; missing refusal diagnostics red: 1 failed; invalid jaw spans red: 2 failed. Final
joint-map fitter/capture suite: 52 passed in 67.86s. Scoped ruff and diff check passed. All
original 24 random and two extension observations remain. Four additional labelled extensions
make the shared fixture 15 fit + 15 held-out, so its count assertions were updated from 13 to
15; independent 8+8 data with 3 mm per-axis noise passes. No passing offset-bound claim remains.

### P0-7 — owner procedure

Step 16 and commissioning.md now plan 8 fit + 8 held-out poses, three extensions at distinct
pan angles, wrist references, varied lift/elbow/wrist poses and held-out diversity. They retain
D-M marks, protractor jaw endpoints, physical datums and measure-then-reproduce supports.
The method targets about 3 mm per-axis error; 5 mm does not reliably pass the reviewed
sim-only data. Refusal asks for the listed additional poses, not repeated precision work.
Position-only acceptance, informational offsets and the approved monotonicity limitation are
explicit. Handoff/camera tests: 32 passed in 0.49s; scoped ruff passed.

### P0 group checkpoint

With the concurrent P1/P2 changes present and stable:

- `uv run --locked pytest -m "not hardware and not mps and not slow"`: 1378 passed,
  2 deselected in 97.02s (0:01:37).
- `uv run ruff check`: All checks passed!
- `uv run ruff format --check`: 341 files already formatted.
- `uv run python -m kedalion.public_text`: public text: 0 problem(s).

Independent read-only review confirmed the counterexample, relative-sign boundary case,
all-alternative OR rule, keypoint transforms and evidence binding. Protected paths are
unchanged from Run 5 and git remote -v is empty. No hardware was accessed.


### P1 group checkpoint

- `uv run --locked pytest -m "not hardware and not mps and not slow"`: 1378 passed,
  2 deselected in 98.51s (0:01:38).
- `uv run ruff check`: All checks passed!
- `uv run ruff format --check`: 341 files already formatted.
- `uv run python -m kedalion.public_text`: public text: 0 problem(s).

P1's six documentation items are complete: pilot mismatch/new-directory instructions,
kept-pilot peak source, diagnostic/deferred QR scope and mean label, reply-bit/chunk-tail
unverified observations, FK attribution for row 2, and the rank-check degeneracy limitation.
The corresponding targeted handoff/camera set passed 32 tests in 0.49s. All physical
procedures remain ready for the owner, not executed; block1-20 gates nothing.


### P2 group and Run 6 local completion

- `uv run --locked pytest -m "not hardware and not mps and not slow"`: 1378 passed,
  2 deselected in 96.33s (0:01:36).
- `uv run ruff check`: All checks passed!
- `uv run ruff format --check`: 341 files already formatted.
- `uv run python -m kedalion.public_text`: public text: 0 problem(s).
- `uv run python -m kedalion.public_text --history`: public text: 0 problem(s) through
  the P1 commit; the final committed history is checked again after this record.

P0 items 1–7, every P1 item and optional P2 are implemented and tested. P0-3 uses the
owner-approved limitation, retaining D-P instead of claiming universal measurement-error
monotonicity. D-O is superseded. No new offset or position threshold was invented. The
first line lists the remaining owner STOPs; Task 7.51 is deferred diagnostic work, not a
pilot or acceptance blocker. D-G and AUTONOMOUS-profile sampling remain evidence-dependent
owner decisions from the earlier runs. Physical procedures are ready for the owner, not
executed. Protected paths remain unchanged from Run 5; no hardware, network/outward action,
upload or other-repository edit occurred. git remote -v remains empty. Final HEAD, commit
count and clean worktree are verified after the P2 commit.


## Run 7 (joint-map polish)

Owner decisions for this run (owner Run 7 plan):

- **D-Q, joint-map minimum:** at least 8 fit poses, and therefore at least 8 held-out poses,
  because held-out >= fit is already enforced. This is an owner minimum from sim-only trials,
  not a design row. Basis, from the owner's sim-only run-6 review (a Monte Carlo of the real
  gate outside this repository, owner XYZ error drawn independently per axis): 8 fit + 8
  held-out at 3 mm: 1,395/1,400 PASS over two harnesses (Wilson 95% 99.17–99.85%); 5 fit + 5
  held-out at 3 mm: 381/400 PASS (Wilson 95% 92.70–96.94%), but 11/381 passing maps (Wilson
  95% 1.62–5.10%) exceeded 15 mm at an unseen keypoint. D-Q stays above Table 9 kill
  criterion 1's floor of >= 3 reference poses. It does not change Table 8d guard 6's step-25
  cage-acceptance minimum of 3 (`cage_acceptance.min_poses` in `configs/bringup/block1.yaml`,
  left unchanged); joint-map evidence never counts toward that minimum.
- **D-R, MuJoCo engine for Block 1:** keep `mujoco==3.17.0` for handoff steps 1–44. Basis:
  the owner's sim-only MuJoCo 4.0 review (outside this repository). Engines change only
  between evidence epochs, never inside one. Not verified in this run; no other MuJoCo
  version was installed.

### P0-1 — D-Q fit and validation minimum

Why: `configs/bringup/joint_map.yaml` required 3 fit poses and its comment cited Table 8d
guard 6, conflating the step-25 cage-acceptance minimum with the joint-map floor (Table 9
kill criterion 1). The fit-count refusal said "at least three" regardless of the config and
did not name the duplicate-name condition caught by the same check.

Change: `min_poses: 8` with the D-Q comment from the owner plan (other lines unchanged).
The refusal now reads its number from `rules["min_poses"]`, names both conditions and cites
D-Q: "joint-map needs distinct pose names and at least 8 fit poses (D-Q)". The D-P
fit-extension refusal is unchanged. `configs/bringup/block1.yaml`, historical plan files and
earlier run-log entries are unchanged.

Tests (`tests/unit/bringup/test_joint_map_capture.py`), built from the `planted` fixture:

- control: a 7 + 7 set split like `eight_plus_eight` passes `record_map` with a test-root
  copy of `joint_map.yaml` set to `min_poses: 3`;
- the `block1_hw joint-map` CLI, with the `root` fixture's unmodified copy of the repository
  config, refuses the 7 + 7 set with a message naming 8 and D-Q, before `require_energize`,
  before opening the follower and without creating `--evidence-dir`;
- `eight_plus_eight` passes `record_map` with a label naming 8 fit and 8 held-out poses.

Red: `1 failed, 38 passed in 14.33s`; the CLI test reached `require_energize` because the
repository still had `min_poses: 3`. Green after the config and message change: `39 passed
in 14.30s`. `ruff check`: All checks passed!; `ruff format --check`: 341 files already
formatted. Fast suite (`not hardware and not mps and not slow`): 1381 passed, 2 deselected
in 90.34s; public text: 0 problem(s); diff check clean. No existing fixture changed (the gate-path fixtures are 15 + 15) and the
`fit_body_map`-level 8 + 8 test is unchanged. These are sim-only fixtures; no physical
joint-map measurement exists. Next blocker: Run 7 P0 item 2 (post-capture refusals lose
captures); the physical joint-map measurement remains an owner procedure at step 16.

### P0-2 — Seal captures on refusal, with no exit record

Why (owner Run 7 plan, item 2): a post-capture refusal in `record_map` (diversity, wrist
reference or sign/excitation unidentifiable) raised before anything was written, so the
supervised torque-off captures were lost and the row could be retried without a trace.

Change:

- `CaptureRefusal(ValueError)` in `kedalion.bringup.joint_map`, raised by the
  validation-variation, extension-pan and duplicate checks of `validate_captured_postures` and
  by `record_map`'s wrist_flex opposite-sides check. The finite/complete readings, positions
  count and gripper calibration-span checks stay plain `ValueError`. `JointMapUnidentifiable`
  stays in `kedalion.sim.identification` (no circular import).
- `fit_body_map` diagnostics now also carry `best_candidate` (`signs`, `offsets_rad`); the
  exception message is unchanged.
- `seal_refusal` in `joint_map.py`, called by `block1_hw.joint_map` only after `record_map`
  raises `CaptureRefusal` or `JointMapUnidentifiable`, seals `joint_map_refusal.json`
  (`refusal`, `captured_positions` by pose name, `binding` from `unit_binding`,
  `diagnostics` = `e.report` or null, `run_id`, `supervising_human`, `recorded_at_utc`) with
  the parsed `owner_measurements.json` snapshot, `joint_map_rules.yaml` and
  `calibration.json`. No `engine` key yet (item 4 adds it). The CLI prints
  `REFUSED <reason>; captures sealed in <dir>; no exit record written; rerun with a new
  --evidence-dir` (reason = text before "; second-best candidate=") and returns 2. No exit
  record, no mapping edit, no freeze. `record_map` called directly still writes nothing on
  refusal (existing assertions unchanged).
- Pre-capture refusals in the CLI, after `require_energize` and before `beating`: existing
  `--evidence-dir`, `--run-id` failing `re.fullmatch(RUN_ID_PATTERN, ...)`, or an existing PASS
  exit record for the side. Each prints `REFUSED <condition>`, writes nothing and returns 2.
  No new CLI arguments.

Tests (`tests/unit/bringup/test_joint_map_capture.py`): a module-level `cli_capture` helper
reuses the existing CLI test's mocks (per-pose `Present_Position`, no FakeBus; the original
test is unchanged). New: CLI sign refusal built like the held-out sign-tie sim test (only
held-out targets reprojected) returns 2, seals a verifying bundle with `best_candidate`;
validation-variation and wrist-reference refusals seal with null diagnostics; three
pre-capture refusals with `events == ["acceptance"]`, no prompt and the tree unchanged; a NaN
reading still raises plain `ValueError` with nothing sealed; a residual > 15 mm still seals,
records FAIL and returns 1; `record_map` raises `CaptureRefusal` for the four refusal checks
and plain `ValueError` for the span check.

Red: the red run of the new tests was made before the source change in an earlier session;
its output summary was not retained in the continuation note, so no red count is recorded
here. A later run, after the source change, gave `3 failed, 49 passed`: the new helper
compared `captured_positions` key order, but canonical JSON sorts keys. The test now compares
the pose-name set and count. Green: `52 passed in 19.46s`. `test_block1_tier.py`: 25 passed
(the pre-EEM gate test still reaches the gate unchanged); `tests/sim/test_joint_map_identification.py`:
16 passed; `ruff check`: All checks passed!; fast suite: 1394 passed, 2 deselected in 99.02s.
These are sim-only fixtures and mocks; no physical joint-map measurement exists. Next
blocker: Run 7 item 3 (duplicate rule ignores the jaw); the physical joint-map measurement remains
an owner procedure at step 16.

### P0-3 — Duplicate rule compares the five body joints only

Why (owner Run 7 plan, item 3): `validate_captured_postures` compared `gripper.pos` in the
duplicate rule, so two captures that differ only in the jaw counted as distinct. In the pinned
`so101.xml` the gripperframe site is on the `gripper` body and the jaw joint is on its child
body `moving_jaw_so101_v1`, so the jaw cannot move the measured point (the owner plan reports
the site moves 0 m across jaw angles; that is the owner's statement, not a check run here).
This supersedes run 6's jaw comparison, which came from the run-6 prompt and not from a
D-decision.

Change:

- The duplicate rule compares only `MOTORS[:5]` (`shoulder_pan`, `shoulder_lift`,
  `elbow_flex`, `wrist_flex`, `wrist_roll`) within one encoder step (`encoder_step_deg` plus
  the existing `math.ulp(360.0)` roundoff allowance). The six-key finite-and-complete check,
  including `gripper.pos`, is unchanged; the message still carries "duplicate" and
  "Table 1.11".
- The unused `gripper_step_pct` parameter is removed; callers `record_map` and
  `test_one_encoder_step_is_distinct_for_individual_joint_diversity` are updated.
  `record_map`'s gripper calibration-span refusal is kept.
- Renames, assertions unchanged: `test_duplicate_jaw_comparison_uses_its_calibrated_encoder_step`
  is now `test_jaw_only_difference_of_one_jaw_step_is_a_duplicate` (its old name described a
  jaw comparison that no longer exists); `test_duplicate_check_refuses_invalid_gripper_calibration_span`
  is now `test_record_map_refuses_invalid_gripper_calibration_span` (the span refusal is a
  `record_map` check, no longer an input to the duplicate check).

Regression: `test_jaw_only_difference_is_a_duplicate_of_the_five_body_joints` copies fit
`poses[0]["q"]` into held-out `poses[12]["q"]` and raises only `gripper.pos` by 10. Red:
`1 failed` (DID NOT RAISE; `record_map` sealed the bundle and recorded a result). Green:
`1 passed`; whole file `53 passed in 20.22s`; `ruff check`: All checks passed!; format check:
341 files already formatted; fast suite: 1395 passed, 2 deselected in 102.65s; public text:
0 problem(s). Sim-only fixtures; no physical joint-map measurement exists. Next
blocker: Run 7 item 4 (engine record beside the binding); the physical joint-map measurement
remains an owner procedure at step 16.

### P0-4 — Engine record beside the joint-map binding (D-R)

Why (owner Run 7 plan, item 4, owner decision D-R): engines change only between evidence
epochs, and after an engine change sealed joint-map samples are re-fitted without hardware
rather than the unit being re-measured. The evidence therefore records the engine, but no
consumer compares it: binding the engine would lock every unit out after a later engine change.

Change:

- New core module `src/kedalion/sim/engine.py` (imports only `mujoco` and the standard
  library): `platform_label()` returns the string `hygiene.provenance` built for `platform`
  (for example `macOS 26.5.2 arm64`); `provenance` now calls it, its output unchanged.
  `engine_record()` returns `mujoco_version`, `mj_version_string`, the sorted
  `mujoco_distributions` from `importlib.metadata.packages_distributions()`, `python` and
  `platform`. It never calls `importlib.metadata.version("mujoco")`, which under the 4.0
  `mujoco-core` distribution raises `PackageNotFoundError` (the owner's sim-only MuJoCo 4.0
  review; not verified in this run, no other MuJoCo version installed).
- `record_map` writes `engine` into `joint_map.json` (PASS and FAIL) and `seal_refusal` into
  `joint_map_refusal.json`, beside `binding`, never inside it. `unit_binding`,
  `require_identified_unit` and the freeze are unchanged.
- Replaced expectation: `assert_refusal_sealed` carried `assert "engine" not in sealed`, a
  placeholder marked "Run 7 item 4 adds it beside binding". The owner plan requires the refusal
  bundle to carry `engine == engine_record()`, so that line became
  `sealed["engine"] == engine_record()` plus `"engine" not in sealed["binding"]`. No other
  assertion changed.

Regressions: `tests/sim/test_engine.py` (engine record fields; provenance platform equals
`platform_label()`); in `tests/unit/bringup/test_joint_map_capture.py`,
`test_pass_joint_map_records_engine_beside_binding`,
`test_fail_joint_map_records_engine_beside_binding` (separate test built like
`test_residual_above_fifteen_mm_records_fail_without_identifying`, since a PASS is final), the
refusal check in `assert_refusal_sealed`, and the guard
`test_engine_change_does_not_unbind_an_identified_unit` (monkeypatches `mujoco.__version__`
after the `measured` PASS and calls `require_identified_unit` with the frozen map).

Guard before the change: `1 passed`. Red: `tests/sim/test_engine.py` 2 failed
(ModuleNotFoundError `kedalion.sim.engine`); capture file 5 failed, 51 passed (the PASS, FAIL
and three refusal-bundle checks). Green: `tests/sim/test_engine.py` 2 passed; capture file 56
passed in 24.33s; `ruff check`: All checks passed!; format check: 343 files already formatted;
fast suite: 1400 passed, 2 deselected in 103.44s (includes the core-import boundary tests,
4 passed). Sim-only fixtures, on the locked environment's engine only; no physical
joint-map measurement exists. Next blocker: Run 7 item 5 (version-sensitive refusal
diagnostics); the physical joint-map measurement remains an owner procedure at step 16.

### P0-5 — Refusal diagnostics are version-sensitive

Why (owner Run 7 plan, item 5): the `JointMapUnidentifiable` message embeds the
full-precision second-best candidate. In the owner's sim-only MuJoCo 4.0 review, that
embedded candidate differed between engine versions in both refusal cases it ran (last float
digits for the held-out sign tie; signs and offsets for a degenerate pose set), while the
refusal class and the message up to `; second-best candidate=` did not change. Not verified
in this run; no other MuJoCo version was installed.

Rule for new tests: a `JointMapUnidentifiable` refusal is checked only by its class (through
the CLI, the class sealed in `refusal`), the message text before `; second-best candidate=`
and any joints it names; never by full message text or candidate values.

Change:

- `fit_body_map`'s rank-deficient refusal ("insufficient reference-pose excitation") now
  carries `diagnostics | {"candidate_order": "tie-broken by floating-point rounding; not
  informative"}`. The sign refusal does not carry it. The message is unchanged (it reads only
  `second_best_candidate`).
- New `test_rank_deficient_refusal_marks_candidate_order_uninformative`
  (`tests/sim/test_joint_map_identification.py`) calls `fit_body_map` on the every-pose-
  identical set built as in `test_fit_refuses_unobservable_pose_set` (unchanged) and asserts
  only the class, the message prefix and `candidate_order`, nothing about best or second-best
  candidates. No CLI test: `record_map` refuses that set before the fit (validation-variation
  check).
- Item 2's CLI sign-refusal test gained key-only checks: `best_candidate` `signs` and
  `offsets_rad` are keyed as in `alternative_candidates`, and the sealed diagnostics carry no
  `candidate_order`. No existing assertion changed.

Existing tests checked on the pinned engine (`mujoco==3.17.0`) only, to re-run at any engine
change; no claim is made about other engines. Their assertions are unchanged; none matches
full message text (the `match=` patterns match only part of the message), but these four
assert values from refusal diagnostics or from a second-best candidate:

- `test_varied_pose_fit_and_held_out_validation_tolerate_three_mm_tape_noise` (a PASS report);
- `test_relative_sign_tie_refuses_even_when_tape_error_puts_alternatives_above_fifteen`;
- `test_held_out_sign_tie_checks_alternatives_beyond_the_second_best`;
- `test_quantized_near_fixed_pan_sign_twin_refuses_across_fifteen_mm_boundary`.

Red: the new sim test `1 failed` (KeyError `candidate_order`); the extended CLI sign-refusal
test `1 passed` before the source change (key checks already held). Green: new test `1
passed`; `tests/sim/test_joint_map_identification.py` 17 passed in 53.06s;
`tests/unit/bringup/test_joint_map_capture.py` 56 passed in 24.56s; `ruff check`: All checks
passed!; format check: 343 files already formatted; fast suite: 1401 passed, 2 deselected in
103.58s; public text: 0 problem(s); diff check clean. Sim-only fixtures on the
locked engine; no physical joint-map measurement exists. Next blocker: Run 7 P1 items, then
the physical joint-map measurement, an owner procedure at handoff step 16.

### P1 — Joint-map documentation, ADR-0005 and steps 2 and 13

Why (owner Run 7 plan, P1): step 16 and `commissioning.md` still said "Plan 8 fit + 8
held-out poses (D-P)", described a jaw-inclusive duplicate rule, called a rejected map a STOP
without separating FAIL from post-capture refusal, and did not state the error budget, the
datum origin hazard, the after-PASS residual risk or what the diversity and sign refusals do
and do not check. D-R had no decision record.

Change:

- Step 16 and the "Passive joint-map identification and cage acceptance" section of
  `commissioning.md`: D-Q wording ("Use at least 8 fit + 8 held-out poses (D-Q owner minimum
  from sim-only trials; pose content per D-P)"), "Flag every held-out pose", the five-arm-joint
  duplicate rule ("the jaw is not compared"), the error budget and datum paragraph, the
  after-PASS paragraph (1/1,395 passing maps, Wilson 95% 0.01–0.40%, attributed to the owner's
  sim-only run-6 review; step 25 measures only the gripperframe), the diversity rules (a)–(c)
  with what they do not check, the sign-refusal explanation and the refusal record.
- Step 16 only: the re-run command (left follower, `--evidence-dir "$ARCHIVE/joint-map-left-2"
  --run-id map-left-2`, other arguments unchanged) and "Missing measurements or a FAIL are a
  STOP. A refusal after capture is not a STOP: …". No run-id reuse check was added.
- `commissioning.md` only: the observation-file subsection names the `validation` and
  `extension` booleans and the D-Q minimum; "every pose name, fit or validation, must be
  distinct"; "change FAIL to PASS" (the monotonicity regression goes from 15.085336 mm FAIL to
  14.914175 mm PASS; it is not a refusal). No commands were added to `commissioning.md`.
- New `docs/decisions/ADR-0005-engine-pin.md` (D-R): `mujoco==3.17.0` for handoff steps 1–44,
  one distribution provides `import mujoco`, version read from `mujoco.__version__`, engine
  recorded beside the binding (`engine` field of `joint_map.json` and
  `joint_map_refusal.json`), never inside it; any move to an exact `mujoco-core==4.0.x` pin
  only after step 44 in its own owner-approved hardware-free run with an engine witness, and
  the venv rebuild order. Every MuJoCo 4.0 fact is attributed to the owner's sim-only MuJoCo
  4.0 review; none was verified here (only 3.17.0 is installed).
  `tests/boundary/test_decisions.py` is unchanged (protected).
- Step 2: engine paragraph (D-R, ADR-0005; hold macOS updates until step 44). Step 13: the
  `ioreg` and `test -s` lines re-indented to 4 spaces (whitespace only); step 1 unchanged.

Tests: new `tests/unit/bringup/test_run7_handoff.py` asserts each new phrase, whitespace
collapsed, in every text its bullet places it in, and ADR-0005's first line, `Status:
accepted`, a `Date: YYYY-MM-DD` line, `mujoco.__version__` and `never inside it`. The run-5,
run-6 and block-1 tier handoff tests are unchanged and still pass.

Red: `5 failed in 0.04s` (phrases and ADR absent). Green: `5 passed in 0.02s`;
`test_run5_handoff.py` 6 passed; `test_run6_handoff.py` 4 passed; `ruff check`: All checks
passed!; format check: 345 files already formatted; fast suite: 1406 passed, 2 deselected in 103.16s; public text: 0
problem(s); history scan clean; diff check clean. Documentation only; no physical
measurement, owner decision or engine comparison was produced. Next blocker: the owner-only
procedures from handoff step 1 (ready for the owner, not executed); the physical joint-map
measurement is step 16.

### F-06 — realized run order and intended A/A extent

Why (design review F-06, owner Run 7 plan): the post-session verifier compared only the
multiset of (condition, IC) rows with the frozen `ConditionPlan.schedule`, so two swapped rows
with identical multisets passed. The A/A check required each IC once per alias but did not
bind the intended block extent, so a consistently shortened paired block passed. The launcher
could run any slot of `schedule.json` at any time.

Change:

- `ExperimentSpec.aa_schedule`: optional tuple of unique IC ids, the owner's intended A/A
  list. It is excluded from the bytes when absent, so existing v1 specs and their digests are
  unchanged. No A/A size was chosen here; the owner sets it at preregistration.
- Post-session gate: new `rollouts.order` INVALID_EVIDENCE when episode start times decrease,
  or when a condition's realized IC sequence differs from its frozen schedule. New `aa.schedule`
  when the spec has `aa_schedule` and the A/A ICs differ from it. Existing `rollouts.schedule`,
  `aa.block_shape`, thresholds and verdicts are unchanged.
- Bundle join: refuses a launcher record whose order or IC belongs to another slot, or that
  started before the preceding slot.
- `eval_cli run`: refuses with NOT ARMED, before arming or motion, unless every earlier slot
  (and no later one) has a launcher record.
- `docs/protocols/evaluation.md`: the "Run order and A/A extent (F-06)" paragraph.

Tests: 4 new in `tests/unit/test_post_session_gate.py` (swapped rows with equal multisets,
backwards start times, shortened A/A block against `aa_schedule`, optional field leaves v1
bytes unchanged and rejects duplicates); 2 new in `tests/unit/bringup/test_eval_bundle.py`
(out-of-order slot refused before launch, swapped launcher records refused). Red: the new
tests failed as expected (4 and 2 failures). Green: post-session gate 11 passed in 0.08s;
eval bundle 24 passed in 4.94s. No existing assertion was changed.

Open choice (owner): the A/A extent itself (the design text gives "an A/A block of equal
size", the G3 fixture uses 20 ICs); the software only enforces whatever `aa_schedule` the
owner freezes. Blinding and grader independence (also in F-06) are not addressed here.
Next blocker: the owner writes `aa_schedule` into the preregistered spec; physical evaluation
remains unexecuted.

### F-06 (grades) — per-grader grade seals before unblinding

Why (design review F-06, owner Run 7 plan): only the reconciled `grades.jsonl` existed, hashed
into the bundle at assembly. Nothing showed that grades existed before `eval_cli summarize`
opened the assignment, or which grader gave which value. The review's acceptance check asks that
a bundle with grades sealed after the unblinding record fail.

Change:

- New `kedalion.bringup.grade_seal`. `seal_grades` writes `grades/<label>.json` once (label,
  UTC time, schedule SHA-256, one row per slot) and refuses after unblinding or when a slot or
  alias is wrong. `record_unblinding` writes `unblinding.json` once, binding the SHA-256 of every
  seal present. `verify_grade_seals` checks offline (also as a module CLI): the binding, the digest,
  the seal time against the unblinding time, slot coverage, and that each reconciled outcome field
  appears in at least one sealed grade. It returns SEALED, LEGACY_UNSEALED (no seals, so legacy
  evidence reads as before) or INVALID.
- `eval_cli seal-grades`. `eval_cli summarize` first writes the unblinding record.
- `eval_bundle` refuses an INVALID block before creating the bundle directory, and hashes the
  seals and the unblinding record into `steps.jsonl` when present. Post-session gate thresholds,
  findings and verdicts are unchanged.
- `docs/protocols/evaluation.md`: the "Grade seals (F-06)" paragraph.

Tests: 7 new in `tests/unit/bringup/test_grade_seal.py`: two graders verify; a seal after
unblinding is refused and a hand-planted one is INVALID; a seal stamped after the unblinding time
is INVALID; an altered sealed grade fails its digest; a reconciled value in no seal is INVALID;
one grader gives `solo_fallback` and no seals gives LEGACY_UNSEALED; coverage and label
validation. 1 new in `tests/unit/bringup/test_eval_bundle.py`: seals reach `steps.jsonl`, and a
post-unblinding seal refuses the bundle. Red: `test_grade_seal.py` failed at collection with
ModuleNotFoundError `kedalion.bringup.grade_seal`. The bundle test failed because
`grades/grader-a.json` was absent from `steps.jsonl`. Green: grade seal 7 passed in 0.12s; eval
bundle 25 passed in 5.15s; eval CLI 5 passed in 0.16s (unchanged); `ruff check`: All checks
passed!. No existing assertion was changed.

What this proves and what it does not: local file order and digests within the evidence
directory, against self-reported clocks. Someone with write access can still forge the whole
directory before unblinding. Nothing here shows that two labels are two people, that graders
did not see `assignment.sealed.json` or the launcher records (which carry the checkpoint digest),
or that grading was blind to alias. Those remain procedural and disclosed facts.

Open choices (owner, not decided here): who grades, and whether a second person exists (D-15);
the verbatim solo-lab fallback disclosure text, which the design requires but this checkout does
not contain; whether a bundle without seals (LEGACY_UNSEALED) remains acceptable for Stage A or
must become INVALID (a gate-policy change); and whether agreement statistics (percent agreement,
Cohen's κ, per the design) are computed from the seals. No such statistic or threshold was added.
Next blocker: the owner's D-15 staffing decision and disclosure text before the step-40 spec
freeze; physical evaluation remains unexecuted.

### F-05 (timing) — report-only moving-rollout timing per tick class

Why (design review F-05, owner Run 7 plan): the v3 promotion gate times a hold-still stub source
and a SHADOW source with separate denominators. Nothing reported the latency of a real moving
rollout, or whether ticks that request a chunk refill, read telemetry, or do both are slower.
The review asks for this data before anyone claims the two sources add up to moving autonomy.

Change:

- `PolicyFeed` marks each fed tick with `refill_requested` (true only when it actually sent a
  request this tick) through an optional `mark` hook. `SidecarRobot.mark` adds the field to the
  current sidecar tick, and `KedalionGuarded.mark` forwards it. A robot without `mark` behaves as
  before.
- `eval_bundle.rollout_timing(ticks)` reads one rollout's own sidecar. Latency uses the window
  `t_loop_start..t_send_end`, the same window as the v3 sources. Each tick goes to one class:
  `plain`, `refill`, `telemetry` or `both`. A tick with missing or inconsistent timestamps, no
  refill mark (legacy sidecars) or no telemetry field is counted under a named `unknown` reason.
  It is never imputed. Each class keeps `n` (its denominator), the raw latencies and nearest-rank
  p50/p99. Empty classes report `None`.
- `rollout_record` stores the result as `timing`, or `None` when the sidecar is absent.
  `assemble_eval_bundle` writes `rollout_timing.jsonl` (block, order, sidecar, sidecar SHA-256
  and timing for each evaluation and A/A slot). The bundle seal covers this file. It is not a
  `POST_SESSION_FILES` input, so the post-session verdict ignores it. A verifier can recompute the
  tails from the bundled raw latencies. The sidecar SHA-256 ties them to the rollout's sidecar.
- The v3 promotion thresholds, both timing sources and their denominators, and the post-session
  gates are unchanged. No new pass rule was added.

Tests: 1 new in `tests/unit/bringup/test_policy_feed.py`
(`test_each_fed_tick_records_whether_it_requested_a_refill`). 1 new in
`tests/unit/bringup/test_eval_bundle.py`
(`test_rollout_timing_is_reported_per_tick_class_and_replayable_from_the_bundle`). That test
covers classes, denominators and unknown counts. It also checks that the verdict is still
PROVEN, that the tails can be recomputed from `rollout_timing.jsonl`, and that the file appears
in `SHA256SUMS`. Red: the
policy-feed test failed because no tick carried a refill mark yet. The bundle test failed with
`KeyError: 'timing'`. Green: eval bundle 26 passed; policy feed 16 passed; sidecar robot 22,
guarded robot 8 and selftest 15 passed (unchanged); `ruff check` passed and format check is clean.
No existing assertion was changed.

What this proves and what it does not: the fields are computed correctly from fake sidecars.
No moving-rollout latency has been measured. No physical or timing claim follows from these
tests. The latencies use the host monotonic clock. They exclude servo motion and USB transport
time beyond `t_send_end`.

Open choices (owner, not decided here): whether a post-session or promotion rule should read
these per-class tails, and which thresholds and minimum per-class `n` it would use (a new
numerical gate); whether legacy sidecars without the refill mark stay report-only `unknown`.
Next blocker: a supervised moving rollout on the rig to produce the first real per-class
samples. That is an owner-run device measurement, not executed here.

### F-08 (cells) — per-cell saved, kept and exclusion counts on the data card

Why (design review F-08, owner Run 7 plan): the data card reported only session totals. It did
not show how saved, kept and excluded episodes split across planned cells, and it could not
tell a cell with no saved episode apart from a cell whose count was never recorded.

Source inspection: the ledger rows, the data card inputs and the record driver output carry an
episode index and a verdict, but no cell id. Re-recorded or discarded attempts leave sidecars
without a cell. No reviewer-selection record is a data card source. So the only source that can
give per-cell counts is an owner-recorded mapping. Counts are not inferred from episode order or
profiles.

Change:

- `data_card._cells` reads an optional `episode_cells` object from `session_metadata.json`. It
  needs a nonempty `source` (provenance), a list of unique `cells`, and `episodes` mapping each
  saved ledger episode index to a listed cell. The mapping must cover exactly the ledger's saved
  indices.
- Per cell the card reports `saved`, `kept` (latest verdict PASS), `excluded`,
  `exclusion_reasons` (counted by latest verdict) and `findings` (finding ids of that latest row,
  or `UNAVAILABLE` when the row has none). A listed cell with no saved episode reports a real 0.
- `attempts` and `reviewer_exclusions` are always labelled `UNAVAILABLE`, never 0, because no
  source records them.
- If `episode_cells` is absent, the section reads `UNAVAILABLE` and completeness is unchanged. If
  it is present but unsourced, malformed or does not match the ledger, the section is
  `UNAVAILABLE`, `metadata.episode_cells` is listed as unverified and the card is INCOMPLETE.
  Duplicate JSON keys refuse.
- The markdown card gets the same lines. Existing counts, gates and profiles are unchanged.

Tests: 5 new in `tests/unit/bringup/test_data_card.py`: absent cells labelled unavailable, not
zero; per-cell counts that use the latest verdict and keep real zeros; an excluded row without
findings; bad cell provenance is unavailable, unverified and makes the card INCOMPLETE
(parametrized: no source, placeholder source, duplicate cells, too few or too many episodes,
non-canonical index, unknown cell, non-object record); duplicate episode-cell keys refuse. Red:
run on the same file before the implementation; the new cell tests failed because the card had
no per-cell section. Green: `test_data_card.py` 24 passed; `ruff
check` passed and format check is clean after formatting. No existing assertion was changed.

What this proves and what it does not: the card computes and labels counts correctly from fake
metadata and ledgers. No real session has an `episode_cells` record yet, so no per-cell count
exists. Per-cell attempts and reviewer exclusions stay unavailable.

Open choices (owner, not decided here): which record serves as the cell `source` (operator log
or another witness); whether the record driver should write the cell id per attempt so attempts
become countable; whether a missing `episode_cells` should later make the card incomplete. This
item does not select D-G or change any profile. Next blocker: the owner records which cell each
saved episode used in a real session.

## Run 8 (post-build review)

Software-only follow-up to Run 7 from the owner's next-implementation plan. No hardware, MPS or
slow test was run. No threshold, gate or physical policy changed.

### N1 — Validate seals at unblinding and preserve usable retries

Why (source inspection of `eval_cli.summarize`): it wrote `unblinding.json` before it parsed the
reconciled grades, and it recorded the exit result without calling `verify_grade_seals`. A
malformed grades file therefore consumed the one-use unblinding record, and reconciled grades
absent from every seal (sealed 0/30, reconciled 30/30) reached a PASS exit record before the
bundle producer could reject them. The seal verifier also accepted a reconciled file that
repeated a slot row.

Change:

- `grade_seal.unblinding_failures` runs before unblinding: the reconciled rows must cover each
  scheduled slot once (duplicates refuse, with or without seals); each seal present must be
  readable, its grader's own, against this schedule and complete; and each reconciled outcome
  field must occur in a seal. It writes nothing. `verify_grade_seals` reuses the same helpers,
  so it now also reports duplicated reconciled rows as INVALID.
- `summarize` parses the grades first. On any failure it prints `NOT UNBLINDED ...`, exits 2 and
  writes nothing, so valid existing seals stay usable for a corrected retry.
- `record_unblinding` optionally binds `reconciled_grades_sha256`; `summarize` always passes it.
  After unblinding, a retry is accepted only with those exact bytes and no second timestamp is
  written. A record without that key is pre-Run 8 (versioned and disclosed); for it the
  existing sealed archive's `grades_sha256.json` is used, if present.
- `verify_grade_seals` runs after unblinding and before any result is published.
- Publication is staged: the archive is sealed into a staging directory and renamed into place.
  An interrupted attempt leaves no half-written archive. An existing archive is accepted only
  when its bytes equal the rederived ones; otherwise summarize refuses.
- A repeat over a complete, identical publication prints `ALREADY SUMMARIZED` and writes
  nothing. An archive already recorded under another run id, or only in a superseded record,
  refuses.
- `docs/protocols/evaluation.md` describes the refusal, retry and repeat behavior.

Tests: 7 new direct CLI/verifier regressions in `tests/unit/bringup/test_grade_seal.py`
(reconciled grades absent from seals refused then corrected retry; malformed lines and non-object
rows do not consume unblinding; duplicate rows refused on the legacy route; verifier rejects
duplicate reconciled rows; repeat over identical bytes is explicit and changes nothing; changed
grades or an altered sealed summary after unblinding refuse; failure midway through publication
and before the exit record leaves a coherent retry). Red: the same file had 7 failed, 7 passed
(summarize unblinded before validation, a duplicate-row file reached `stage_summary`, the
verifier reported SEALED for duplicates, a repeat raised `FileExistsError` on `unblinding.json`,
and an interrupted publication left a partial archive). Green: 14 passed;
`test_eval_cli.py` 5 passed and `test_eval_bundle.py` 26 passed. No existing assertion changed.

What this does not show: who the graders are or that clocks were right (unchanged F-06
limits). It does not decide whether historical unsealed grading should be prohibited; legacy
unsealed blocks keep their LEGACY_UNSEALED status. Next blocker: none for N1 in software; real
Stage A grading remains an owner procedure.

### N2 — Match sealed grades to the evaluated outcome

Why (source inspection of `grade_seal._reconciled_failures` and `eval_bundle.rollout_rows`):
the verifier compared `success`, `intervened`, `fault` and `timed_out` one at a time against the
set of values any seal gave that slot, and never compared `duration_s`, which `rollout_rows`
copies into the RolloutRecord and checks against the timeout. Confirmed behavior before the
change: with grader-a sealing slot 0 as success with an intervention and grader-b as failure
without, a reconciled success without an intervention (a record neither grader sealed) was
reported SEALED, `summarize` went on to unblind and record a result, and `write_eval_bundle`
wrote a bundle; a reconciled `duration_s` changed from the sealed 50.0 was equally accepted.
`seal_grades` accepted a duration of -1, `true` or `"50"` and failed on NaN/infinity with an
untyped canonical-JSON `ValueError` rather than a seal refusal.

Change (`src/kedalion/bringup/grade_seal.py`):

- With seals, each reconciled row must equal one whole sealed grade of its slot on `alias`,
  `success`, `intervened`, `fault`, `timed_out` and `duration_s` (`RECORD_FIELDS`; `order` is the
  join key). The failure names, per seal, the differing fields. A row whose `grader` names a
  sealed grader is compared with that grader's row only, so the attribution it states is
  checked. A seal without `duration_s` cannot support a reconciled duration (missing is not
  matched by a value).
- A `duration_s`, where present, must be a finite JSON number >= 0 (not a bool), in seals and in
  reconciled rows, sealed or legacy. This is a validity check, not a performance gate.
- `summarize` (via `unblinding_failures`) and `write_eval_bundle` (via `verify_grade_seals`)
  use the same check, so neither path unblinds, records or bundles a mixture.
- Unchanged: the single-grader `solo_fallback` disclosure; LEGACY_UNSEALED blocks (no seals)
  are not compared with anything. No consensus algorithm and no adjudication input exist.
- `docs/protocols/evaluation.md` states the whole-record rule and the duration validity.

Tests: `tests/unit/bringup/test_grade_seal.py` gains a summarize-path refusal of a two-grader
mixture, offline INVALID for the mixture and for a changed duration (each whole sealed record
still SEALED), a named-grader attribution check, and a parametrized NaN/inf/-1/true/"50"
duration refusal at `seal_grades` and on the legacy `summarize` route.
`tests/unit/bringup/test_eval_bundle.py` gains a bundle-producer refusal for the mixture and the
changed duration with two disagreeing seals. Red: `test_grade_seal.py` 8 failed, 14 passed (the
verifier reported SEALED for the mixture and named-grader cases; summarize recorded a result;
NaN/inf raised the canonical-JSON error; -1, true and "50" were sealed). For
`test_eval_bundle.py` the retained journal for this item holds only the green run; its red
(the two new tests not raising before the change) is not cited as a journal count here.
Green: 22 passed and 28 passed. No existing assertion changed.

Open owner choices (not decided here): whether disagreeing graders may be resolved by an
explicit adjudication record (who adjudicates, its format and how it is sealed before
unblinding), and whether seals must carry `duration_s`. Until then a reconciled row that is no
single sealed grade refuses. Residual: a seal and reconciled file that both omit `duration_s`
pass the seal check and are then refused by `rollout_rows` with a `KeyError`, not a named
refusal (N4 covers structured refusals). Next blocker: none for N2 in software; adjudication
format is an owner decision.

### N3 — Retain grading proof in a portable evaluation bundle

Why (source inspection of `eval_bundle._inputs`, `write_eval_bundle` and
`post_session.evaluate_post_session`): the producer hashed the schedules, reconciled grades,
grade seals and unblinding record into `steps.jsonl` but copied none of their bytes into the
bundle, and the post-session evaluator never looked at grading. A verifier holding only the
completed bundle could not rederive the seal checks, and a bundle whose rollout rows were
changed and rehashed by a legitimate writer still evaluated PROVEN.

Change:

- `write_eval_bundle` copies, per block (`evaluation`, `aa`), `schedule.json`, the reconciled
  `grades.jsonl`, every `grades/<grader>.json` seal and `unblinding.json` (when present) into
  `grading/<block>/`, and adds one `retained` step per copy (bundle-relative path and SHA-256)
  to the existing step chain; the manifest and SHA256SUMS cover the copies as before.
- `session.json` gains `grading_layout` (`version: 1`, and each block's seal status SEALED or
  LEGACY_UNSEALED as reported by `verify_grade_seals` at write time). `SessionHeader` accepts
  it as optional, so a bundle written before Run 8 (no key, no `grading/`) reads exactly as
  before and its stored verdict stays reproducible; it gains no grading measurement.
- `evaluate_post_session`, for a version-1 bundle, refuses as INVALID_EVIDENCE:
  `grading.layout` when a required input is missing (schedule, grades, and for SEALED the
  unblinding record and every seal it names), when a LEGACY_UNSEALED block carries seals, or
  when `grading/` exists without the session declaration; `grading.binding` when the retained
  files differ from the `retained` steps; `grading.seals` when `verify_grade_seals` over the
  retained copies does not reproduce the declared status (mismatched sealed grade, seal later
  than unblinding); `grading.rows` when `rollouts.jsonl` or `aa_block.jsonl` disagrees with
  the retained schedule and reconciled grades. A launcher-only fault may add a fault or an A/A
  failure but never a success. The verdict gains `measurements.grading` (layout version and
  per-block status, graders, solo fallback, independence disclosure).

Tests (`tests/unit/bringup/test_eval_bundle.py`): the bundle is produced through the normal
path, moved to a new folder, and the original evidence directories are removed before
verification. One test checks the retained layout, the `retained` digests, a PROVEN verdict
with SEALED blocks, and the `kedalion gate post-session` CLI. A parametrized test changes the
bundle and re-seals it (steps, manifest, SHA256SUMS recomputed) for: a flipped sealed grade
rebound in `unblinding.json`, a late seal, removed unblinding record, removed seal, removed
`grading/`, dropped session declaration, and a rollout or A/A row changed to success. Red: 9
failed, 28 passed (the retained-layout test and all eight tamper cases failed; the retained
log tail shows the changed A/A row bundle evaluating PROVEN). Green: 37 passed; full suite
1460 passed, 2 deselected. No existing assertion changed.

What this does not show: local digests and order only; no signature or authenticity claim.
A writer who deletes both `grading/` and the session declaration produces a bundle that reads
as pre-Run 8 legacy; distinguishing that from a genuine old bundle needs an external
authenticity record, which is not decided here. Whether historical unsealed grading should be
prohibited is not decided; LEGACY_UNSEALED stays a declared status. Next blocker: none for N3
in software.

### N4 — Malformed grading inputs produce structured refusals

Why (source inspection of `grade_seal.verify_grade_seals`, `_read_seals`, `seal_grades` and
`eval_cli.seal_grader`/`summarize`): the unblinding record, seals and reconciled grades were
read with lenient `json.loads` (duplicate keys kept the last value, NaN accepted), so a
malformed record raised a traceback instead of a refusal; seal time was compared to the
unblinding time as strings ("11:00:00.5Z" sorted before "11:00:00Z"); a stamp with an offset,
an impossible date or no stamp at all was accepted; `order: false` matched slot 0; the
`seal-grades` CLI parsed rows outside its refusal handler and reported a second seal as a raw
OS error.

Change (`grade_seal.py`, `eval_cli.py`):

- `utc_instant` parses the strict UTC stamp form used by the experiment spec (`...Z`,
  optional microseconds) and returns None otherwise; seal and unblinding times are compared
  as instants. `seal_grades` and `record_unblinding` refuse a non-strict stamp before writing.
- `parse_grade_rows` (strict JSON, one object per line) replaces the CLI's private parser
  and is used by `seal-grades`, `summarize` and the verifier's reconciled-grades read.
- `_read_unblinding` refuses a record that is not strict JSON, not an object, has keys other
  than the three `record_unblinding` writes, lacks a strict unblinding stamp, or whose
  `grade_seals` is not a map of `<grader>.json` names to SHA-256 hex. `unblinding_failures`
  applies it, so a `summarize` retry over a malformed record refuses and leaves it unchanged.
- Seals are read strictly; a non-label grader id or a missing/non-strict `sealed_at_utc` is
  INVALID. An unreadable or malformed `schedule.json` is INVALID, not a traceback. Rows whose
  `order` is not an integer (a bool is not) are refused.
- `seal_grades` refuses an existing seal as "already sealed" before reading the schedule and
  keeps the exclusive-create write; `seal-grades` exits 2 with `NOT SEALED` for unreadable,
  non-object, duplicate-key or missing grade files and writes nothing.

Tests (`tests/unit/bringup/test_grade_seal.py`, Run 8 N4 section): library and both CLIs
(`grade_seal` verifier and `eval_cli seal-grades`/`summarize`). Red: 30 failed, 28 passed (the
retained log shows tracebacks, for example `AttributeError` on a `[1, 2]` row in
`seal-grades`, a duplicate-key file sealed with exit 0, and `NOT SEALED [Errno 17] File
exists`). The malformed-unblinding nodeid alone: 8 failed. Already passing before the change
and kept as regressions: missing versus zero `duration_s` is distinguished, and a seal with a
NaN duration or non-JSON/non-object content was already INVALID. After implementation the new
bool-order test was reordered (it tried to seal after unblinding, so the refusal it hit was
"grades cannot be sealed after unblinding"); it now tries to seal the bool-order rows first.
The reordered form was not separately run red. Green: 58 passed; full
suite 1496 passed, 2 deselected. No existing assertion changed.

What this does not show: a structured refusal is not an authenticity claim; stamps are
self-reported. The post-session bundle reader keeps its own layout refusal for an unreadable
retained unblinding record. Next blocker: none for N4 in software.

### N5 — Align the normal schedule producer and the frozen spec

Why (source inspection of `eval_cli.schedule`/`run_slot`, `evaluation.draw_schedule`,
`eval_bundle.write_eval_bundle` and `post_session`): `run` compared the plan's checkpoint and
spec digest with the frozen spec but never its seeds, its realized IC order or its A/A ICs, and
trusted the stored `schedule.json` as written, so a swapped or truncated slot list launched and
was bundled (the post-session gate caught a condition's reordering only after all rollouts, and
a truncated A/A block with no `aa_schedule` not at all). An interrupted launch left an armed
record and no launcher record, so the next `run` of that slot armed and launched again; two
simultaneous `run`s of one slot both launched.

Change:

- `evaluation.derive_schedule` is the one seeded draw; `schedule` writes it and nothing else
  produces an ordering. `schedule_failures` refuses a stored schedule or alias seal that differs
  from that draw. `launch_binding_failures` refuses plan seeds that differ from the spec's
  `ic_order_seed`/`alias_seed`, a single-checkpoint plan whose realized IC order differs from the
  spec's `schedule` for the plan's `condition`, and an A/A plan whose ICs (once per alias)
  differ from `aa_schedule` when the spec has one. A spec without `aa_schedule` sets no A/A n.
- `eval_cli run` applies both before arming (`NOT ARMED`), then reserves
  `logs/slot_<order>.attempt.json` with exclusive create (status `RESERVED`), and resolves it to
  `RETURNED` (exit code) or `INTERRUPTED` (exception name, re-raised). Any existing attempt
  record refuses; there is no replay authorization.
- `write_eval_bundle` applies `schedule_failures` to both blocks and hashes attempt records
  into its input steps. Spec bytes are unchanged when `aa_schedule` is absent (existing test).
- `docs/protocols/evaluation.md` and the `eval_cli` docstring describe the A/A draft-draw
  handoff, the binding and the attempt record.

Proved order: the Stage A realized IC order equals the frozen condition schedule; the A/A ICs
equal the frozen set once per alias, in the plan's seeded draw (the A/A bundle order is bound to
the plan and seeds, not to the listed order of `aa_schedule`). Cross-condition: seeds are shared
with the spec; the A/A-before-Stage A order is not checked here.

Tests (`tests/unit/bringup/test_eval_bundle.py`, normal `schedule`/`run`/bundle path): a
frozen spec with `aa_schedule` and a seeded ID order with repeated ICs gives a PROVEN bundle;
`run` refuses a reversed IC list, a changed seed, a short A/A block and swapped slots in either
block's stored schedule; the bundle refuses a truncated A/A block (spec without
`aa_schedule`); an interrupted launch keeps its attempt and is not relaunched; a simultaneous
attempt on the same slot is refused. Red: 8 failed, 38 passed (the five `run` refusal cases, the
truncated A/A bundle, the missing attempt record and the second launcher launching). The
PROVEN-workflow test already passed before the change and stays as a regression. Green: 46
passed. `test_eval_cli.py` then had 1 failed, 4 passed: its fixture spec listed an unrelated
3-IC schedule and other seeds than the plan; the fixture now preregisters the plan's seeds and
drawn ID order (no assertion changed). Green: 5 passed; full suite 1505 passed, 2 deselected.

Open owner choices: how an INTERRUPTED or RETURNED-but-unrecorded slot is resolved (replay,
void, or block abort) and the A/A extent remain the owner's. Next blocker: none for N5 in
software; the owner freezes `aa_schedule` in the preregistered spec.

### N6 — Derive timing reports from their claimed observations

Why (source inspection of `eval_bundle.rollout_timing`, `rollout_record` and
`write_eval_bundle`): the launcher record cached `timing` next to `sidecar_sha256`, but nothing
retained the per-tick inputs, and the bundle copied the cached report into
`rollout_timing.jsonl` unchecked. A record whose cached p99 or class counts came from another
stream was bundled under a digest it did not derive from, and a standalone reader could only
check tails against the cached latency lists, not class membership or denominators.
`rollout_record` also read the sidecar twice (once for ticks, once for the digest).

Change (`eval_bundle.py`):

- `timing_observations` keeps, per sidecar tick in order, only what `rollout_timing`
  classifies: the two integer timestamps (else None), the refill mark (bool, else None) and
  telemetry presence (True/None, absent when the tick has no field). No temperature or action
  values. `rollout_timing` over these rows equals `rollout_timing` over the ticks.
- `rollout_record` reads the sidecar once for both digest and ticks and writes
  `timing_source: OBSERVED` and `timing_observations` (None for both when no sidecar).
- `timing_failures(record, sidecar_bytes=None)` recomputes the timing from the retained
  observations and compares the whole cached report (classes, n, unknown reasons, tails). Given
  sidecar bytes, the digest must match and the bytes must give exactly the retained
  observations, so a copied digest alone does not pass.
- `write_eval_bundle` refuses, before writing, any slot of either block whose cached timing does
  not follow from its observations. Rows in `rollout_timing.jsonl` carry `timing_source` and the
  observations; a pre-N6 record (no source) with a cached timing is labelled `LEGACY_CACHED`
  with no observations, and one without timing stays None: a missing record is not an
  observation.
- `verify_bundle_timing(bundle_dir)` reads only the bundle and reports rows rederived, legacy
  cached and absent, plus each row that does not rederive. Report-only; it sets no gate.

Gate 2 version 3, its two sources and thresholds are unchanged; latency remains report-only.

Tests (`tests/unit/bringup/test_eval_bundle.py`, through `eval_cli` schedule/run and
`write_eval_bundle`): a launcher whose sidecar carries timing, refill marks and telemetry gives
OBSERVED records whose timing equals a recomputation with one tick per class; a refill mark
changed in the sidecar bytes fails the digest, and with the digest copied from the changed bytes
the observations still differ; after the bundle is moved and the session and archive deleted,
`verify_bundle_timing` rederives all 70 rows and flags one row whose cached p99 was edited; the
bundle is refused (no directory) for a stale cached p99, a changed retained refill mark and a
missing telemetry tick. Red (journal): 4 failed, 46 passed (the rederivation test and the three
refusal cases; the retained log shows `KeyError: 'timing_observations'`). Green: 50 passed. The
copied-digest assertion was added after green and was not run red.

Changed existing test input: the earlier replayable-timing test injected a timing from another
stream into a new record; under N6 that is exactly the stale case refused. Its input now strips
`timing_source`/`timing_observations` so it is a pre-N6 legacy record; its original assertions
are unchanged and it now also asserts the row is `LEGACY_CACHED` and that the verifier counts it
as legacy, not rederived. Full suite after all edits: 1509 passed, 2 deselected.

What this does not show: the observations are as self-reported as the sidecar; the stdlib-only
bundle verifier is not extended (the check is a library function). Legacy cached timing stays
readable but is not rederivable. Next blocker: none for N6 in software.

### C1 — Check reconciled grade bytes against the unblinding record

The shared verifier now checks the digest of the exact grade bytes it parses whenever unblinding binds a reconciliation. Assembly and portable re-evaluation reject a later switch between disagreeing assessors. An empty set of grader seals can still bind a reconciliation while retaining legacy status. Targeted red runs: grade-seal 2 failures and bundle 3 failures. After repair all 60 grade-seal and 53 bundle cases passed on the isolated base.

Verification: 1514 passed, 2 deselected in 109.79s (0:01:49). Lint and format passed. Public-text tree scan: 0 problems.

### C2 — Verify rollout timing against the recorded session sidecar

Bundle assembly now reads the named rollout file for each OBSERVED slot in both blocks and compares its digest and timing observations before publishing. The portable report replays those checked observations. Legacy cached rows retain their source label. test_eval_bundle: 3 failed, 50 passed before the source fix; two additional filename cases failed before path validation. All 55 passed after the repair. The owner command now names the session archive.

Verification: 1519 passed, 2 deselected in 113.47s (0:01:53). Lint and format passed. Public-text tree scan: 0 problems.

### C3 — Return a grading refusal for unrepresentable durations

The seal-grades command returned an OverflowError on a JSON integer beyond floating-point range. The existing numeric validator now returns its ordinary duration refusal, leaving the seal unwritten. test_grade_seal: 1 failed, 58 passed before the change and 59 passed afterward on the isolated base.

Verification: 1520 passed, 2 deselected in 113.82s (0:01:53). Lint and format passed. Public-text tree scan: 0 problems.

### N7 — Classify loop timing by actual arrival and poll attempts

The feed and acquisition wrapper record actual chunk arrivals, refill attempts and accepted requests, and Status/telemetry poll attempts, including a failed batch. Timing reports retain the request view and add actual arrival × poll classes with denominators, raw observations, nearest-rank p50/p99, and explicit unknown counts. Older retained rows can still be replayed. Regressions exercise delayed and rejected deliveries, a declined request, a failed poll, a suppressed action, cleanup and legacy rows. RED: policy feed 2 failed / 16 passed, evaluation bundle 1 failed / 55 passed. GREEN: policy feed 18 passed, evaluation bundle 56 passed, sidecar 22 passed using offline fakes.

Verification: 1523 passed, 2 deselected in 115.13s (0:01:55). Lint and format passed. Public-text tree scan: 0 problems.

### N8 — Record the session-end sidecar rotation audit

The rollout driver opens a separate PARK log at session end. SidecarRobot closes the rollout before opening the shutdown file exclusively. A synthetic collision still took the existing PARK path without appending shutdown rows to the rollout. A truncated JSONL tail refused before outcome construction. The rotation and truncation probes passed, as did 12 rollout-driver tests, 22 sidecar tests and the launcher record test. No state-machine or scoring change was required.

Verification: 1523 passed, 2 deselected in 116.85s (0:01:56). Lint and format passed. Public-text tree scan: 0 problems.

### N9 — Validate the ledger behind per-cell dataset counts

The data-card reader validates supplied ledger sidecar digests, session identities, JSON keys and finding records before reporting cell counts. A later withdrawn PASS counts as excluded. Counts for absent source data remain explicitly unavailable. The documented example is exercised through the normal producer. The targeted suite moved from 8 failures and 25 passes to 33 passes.

Verification: 1532 passed, 2 deselected in 116.59s (0:01:56). Lint and format passed. Public-text tree scan: 0 problems.

### N10 — Record the engine behind simulation-derived evidence

Replay inputs, session env, hygiene, row-3 jog/chunk and fresh cage-acceptance reports record the running engine. Hygiene retains flag values and names and checks the installed native CCD disable bit. Step 25 seals the actual residual report. Gripper-gap exact rederivation compares engine identities. Historical unit identification remains readable. A gap artifact without an engine record needs a fresh software measurement from the original sidecars for an exact freeze. RED: ten failures covering hygiene, replay, gap, cage capture and handoff, row 3 and session environment. GREEN: hygiene 6, replay 4, gap 5, FK/handoff 4, injection logs 16, selftest 16, record driver 17, engine 2 and earlier handoff 5 passed on the pinned engine.

Verification: 1538 passed, 2 deselected in 121.25s (0:02:01). Lint and format passed. Public-text tree scan: 0 problems.

### N11 — Skip distant bounded pairs in the simulation cage

The vectorized sphere test omits a pair only when both radii are positive and the gap reaches the existing distance cap. Plane queries remain. A reference switch enables comparison. All 12 cage tests passed after 3 initial failures. Complete outputs matched on 2,000 seeded poses across two base transforms and four bisected boundary poses. On this Mac with MuJoCo 3.17.0, paired per-check medians were 375,833.5 ns for the reference and 97,833.5 ns with filtering. These are local CPU simulation observations.

Verification: 1541 passed, 2 deselected in 118.54s (0:01:58). Lint and format passed. Public-text tree scan: 0 problems.

### N12 — Measure simulated control-loop CPU timing by tick class

The offline producer runs two real paced PolicyLink children over an in-memory follower, synthetic rig-sized RGB arrays and the real cage. It records engine identity, scheduler grant and the arrival and poll classes at the goal-return endpoint. A short run is explicitly SMOKE_ONLY. RED: smoke collection failed because cpu_loop_bench did not exist. GREEN: 5 smoke cases, including denial handling, and all 4 core-import boundary tests passed.

Full SIMULATION_ONLY comparison on macOS 26.5.2 arm64 with MuJoCo 3.17.0, at 30 Hz, baseline then prefilter. Both requests for Mach time-constraint policy were granted. Each mode recorded 10,000 ticks, including 9,999 played actions and zero unknown ticks. The table reports nearest-rank p99.

| Tick class | n in each run | All pairs, ms | Prefilter, ms |
| --- | ---: | ---: | ---: |
| Plain | 8,832 | 1.889041 | 3.037542 |
| Chunk arrived | 834 | 21.697583 | 8.723834 |
| Poll attempted | 334 | 2.686333 | 4.958375 |
| Both | 0 | unavailable | unavailable |

The fixed-pose fixture uses TELEOP_RECORD with AUTONOMOUS caps, placeholder base placement, immediately responding fake buses and raw observation dicts. Its payload bypasses LeRobot dataset reshaping. Other local tests ran concurrently. It does not measure the close-jaw tail, device I/O, learned inference or physical clearance. D-T and D-U stay with the owner. Raw report SHA-256: bb5ad4b2334b76adcac4b14c5cc8e322a498e65ca434ea456172d27cde5eff32. No physical exit record was issued.

Verification: 1546 passed, 2 deselected in 119.50s (0:01:59). Lint and format passed. Public-text tree scan: 0 problems.

### N13 — Publish the decision brief and verify evaluation handoff commands

The current-state brief links goals, evidence scopes, implementation and owner evidence milestones. It records F-02/03/04/07, D-G and D-15 and the remaining experiment metrics. Steps 42–44 now draw both draft schedules, use the same frozen spec path, reserve slots in order, seal each grader’s rows before unblinding, and show timing replay and the acquisition-source directory for bundle assembly. The commands are documented owner procedures. Tests stop the hardware-facing parser before dispatch. RED: the missing seal commands failed the sequence assertion. The additional draft/decision test then failed on the absent A/A draft. The frozen path check caught shell redirection syntax in the bundle command. GREEN: both command/decision tests passed after correction. Four earlier owner-handoff files also passed (6, 9, 2 and 4 tests).

Verification: 1548 passed, 2 deselected in 120.93s (0:02:00). Lint and format passed. Public-text tree scan: 0 problems.

### N14 — Reject inconsistent grading, chronology and portable timing evidence

Adversarial offline fixtures exposed malformed seal maps and missing ICs, duplicate, unscheduled or alias-inconsistent reconciliations, UTC ordering failures across fractional seconds, and boolean-for-numeric substitutions in timing. The portable verifier also rejects retained new observations mislabelled legacy or absent. A simulated disk-write failure previously left a truncated one-use grade or unblinding file. Publication now writes the complete bytes to a same-filesystem temporary file, then links exclusively. Retry/disclosure tests exercise both failure paths and preserve existing evidence. The archive filesystem must support hard links. Without them the publication refuses. RED: evaluation bundle 11 failed / 59 passed, then 3 failed / 70 passed; grade seals 2 failed / 61 passed. GREEN: evaluation bundle 73 passed and grade seals 63 passed. The archive is unsigned and grader independence remains an owner control.

Verification: 1564 passed, 2 deselected in 125.08s (0:02:05). Lint and format passed. Public-text tree scan: 0 problems.

### N14b — Refuse incomplete schedule drafts before publishing the draw

Integrated review found that a draft with an empty initial-condition pool could redraw an empty block forever. A malformed draft could consume its fresh evidence directory. The CLI now validates the draw inputs using the IC identifier shape and a positive integer count, parses strict JSON and canonicalizes the output before claiming the directory exclusively. A corrected draft can reuse the path, and a prior draw stays write-once. Tests bound the old infinite loop with an explicit failure on the empty redraw. RED: 14 failed / 5 passed. GREEN: 19 CLI, 12 draw-helper and 50 evaluation-bundle tests passed in the isolated authoring checkout. No sample size or owner choice was introduced.

Injected failures during the second file write and publication exposed partial results. The producer now stages all files in a private sibling directory, reserves the final path exclusively, and renames the complete directory into place. Tests cover corrected retry, cleanup and pre-existing empty destinations. A hard kill between reservation and rename can leave an empty reservation for owner inspection. RED: 2 failed / 20 passed. GREEN: all 22 CLI and 12 evaluation helper tests passed.

Verification: 1581 passed, 2 deselected in 125.84s (0:02:05). Lint and format passed. Public-text tree scan: 0 problems.

## Post-handoff maintenance

### Week-0 row 02 — validate the storage inputs before sealing

The storage command now checks that the configured dataset location is a nonblank, existing
directory and that the backup destination has a nonblank name. An empty environment value
previously resolved to the working directory. A regular file also names a filesystem for
the free-space call. Either could supply a measurement unrelated to the intended dataset
directory. Invalid run IDs and an already final PASS refuse before creating another bundle.
The existing final-record check is still applied at publication.

The CLI tests use synthetic free-space samples and temporary directories. They exercise
correcting the inputs and retrying at the same fresh evidence path, relative symlinks with
spaces, the 100 decimal GB threshold, retention of a previous FAIL and finality of PASS.
Targeted RED: 8 failed, 2 passed. Targeted GREEN: 10 passed. Hardware procedures and
the actual storage observation are ready for the owner, not executed. Checking the SSD
identity, negotiated link and completed backup remains an owner observation.

Full offline verification: 1,589 passed, 2 deselected in 119.32 s. Lint and format
passed, and the public-text tree scan returned zero findings.

### Table 9 Deliverable 2 — stage the simulation evidence

ADR-0006 records the scope and result of the existing Stage 0 bench and identifies the
proposed optional twin stages. The timing window ends at the goal-write return. No combined
arrival/poll tick occurred in either sample. The fixed-pose whole-tick results leave the
close-approach cage cost and real serial latency open for D-T and D-U. The evidence rung
remains sim-only.

Two documentation checks failed before the ADR existed and passed after it was written.
They recomputed class counts and nearest-rank percentiles from the raw nanoseconds,
checked the report digest and exercised the documented producer with a short offline
smoke run. The full sample is the existing 10,000 ticks per configuration from N12.

Full offline verification: 1,589 passed, 2 deselected in 121.80 s. Lint and format
passed, and the public-text tree scan returned zero findings. An offline lockfile
preflight also passed under Python 3.12.12. The formal owner row 04 follows step 1.

### D-V · prepare and validate a replay-residual draft

The offline template leaves owner choices blank. Validation requires a prospective
session split, sample minima, source, segment and alignment rules, register profile and
ten documented arm-joint RMS thresholds. It rejects ambiguous JSON and thresholds at or
below the Table 1.11 encoder RMS floor. No default headroom, thresholds, recorded sessions
or owner choices were supplied. The tests use synthetic data. The journal first recorded a
collection error for the missing module. A separate regression reproduced acceptance of
the encoder floor (1 failed / 27 passed). All 28 targeted tests then passed.
[Owner draft procedure](../protocols/replay-residual.md)

Full offline check: 1,617 passed, 2 deselected in 118.55 s. Ruff lint and format
passed. Public-text tree scan returned zero findings. Owner handoff step 1 stays open.

### D-V · freeze a prospective replay specification and check a copy

The new local commands publish canonical receipt bytes with the committed source revision
and host UTC time. Retain the digest independently before collection. A matching retry
preserves the original bytes. Competing writes, failed publication, edited receipts, dirty
source, missing starts and sessions starting at or before the freeze have regression coverage.
Without start records the tool reports chronology unchecked. The declared register profile
must agree with the recording mode for SHADOW and supervised autonomous operation.
Validation handles common unfinished owner fields. Plausibility and data custody remain
owner responsibilities. The study has no owner-approved spec or recorded accuracy result.

Before CLI registration all 11 receipt tests failed. After registration all 11 passed.
The additional provenance and incomplete-draft regressions produced 6 failed and 13 passed
before the changes, then 19 passed. Tests used temporary Git checkouts and synthetic inputs.
Owner handoff step 1 stays open. [Receipt protocol](../protocols/replay-residual.md)

Full offline check: 1,636 passed, 2 deselected in 122.06 s. Ruff lint passed, 359
files passed its format check, the public-text tree scan found zero problems and the
staged diff passed its whitespace check.

### D-V · held-out replay residual scoring

The scorer pools squared angular errors across all eligible held-out predictions for each
of the ten body joints. Each segment's measured initial pose is excluded from the score.
A segment contributes its actual number of predictions. Overlapping ticks, training
sessions and non-finite coordinates refuse. Missing preregistered denominators yield
INSUFFICIENT_EVIDENCE even when the partial result exceeds a threshold. The independent
unit tests include unequal segment lengths, the equality edge and complete absence of data.
Red: 14 failed before the scorer existed. Green: 14 passed. Targeted lint and format passed.
The isolated staged candidate passed the full offline suite (1,650 passed, 2 deselected in
121.90 s), lint, format, public-text tree scan and diff check.

### D-V · predict arm motion from applied goals

Two independent single-arm scenes use the pinned SO-101 plant and inherited actuators.
Each starts from its measured pose with zero velocity. The goal at a grid step is the
last completed write by that step's start. A read samples the last completed simulation
step by the host observation end. Jaw state and commands enter the dynamics; the five
body joints per arm enter the score. Bounded rollout buffers retain the solver warm start.
The optional computational substep limit refuses a run that exceeds it.

Synthetic tests compare the rollout against independent mj_step stepping with jitter,
nonidentity maps, jaw commands, large clock epochs and multiple blocks. Future measured
positions cannot correct an open-loop prediction. Red: 15 failed. Green: 15 passed;
scoped Ruff lint and format passed. The study covers annotated free space only.

### D-V · select eligible free-space segments

The extractor uses explicit inclusive owner tick ranges, completed observations and
sends from both arms, packet replies and supervisor state. Missing tick IDs, transitions
between reads, HOLD, clamp and other ineligible rows split a segment. It reconciles every
observed row to retained or excluded rows and reports unobserved tick IDs separately.
Ambiguous chronology refuses the episode. Tests include SidecarRobot writing records from
in-memory follower replies. Red: missing module, then 3 failed / 53 passed on malformed
annotations, partial telemetry and suppressed goals; 2 failed / 56 passed on inter-tick
restart handling. Green: 58 passed. Scoped lint and format passed.

### D-V · bind archive bytes and chronology to the study

The archive reader checks the preregistration digest, every declared session and UTC
start, sidecar inventory and digests, and the hash-chained supervising state transitions.
It pairs the retained connection read-backs with the episode, checks the declared mode
and both followers' RAM profiles, and marks changes inside or between ticks. The source
contract requires an explicit owner attestation of non-commissioning. The start time
and no-object annotations remain owner observations. Records with unknown start times,
overlap, or reused capture bytes cannot supply the score. The original path-based
transition verifier also accepts a buffer through its new bytes-level entry point.
Red: 33 failed before the reader, then 3 failures for overlapping or reused evidence
and inter-tick restarts, then 9 for archive discovery and the owner attestation. Green:
45 archive tests, 19 receipt tests and 18 transition-log regression tests passed.
Scoped lint and format passed.

### D-V · account for incomplete telemetry reads

A poll marked as attempted must leave evidence of a Status or telemetry read. When the
producer logs its telemetry batch, all three configured register names and the motor
results are required. Independent Status-only polling remains supported. Four new
regressions failed before the change; all 64 segment tests passed after it. The
in-memory producer test uses the shipped sidecar configuration. Ruff passed.

### D-V · index annotations and archived source inputs

The local index command enumerates real capture files, requires the owner's annotation
for each declared session and saved episode (including an explicit empty list), hashes
the bytes, and runs the study reader against the exact staged index before publishing
it exclusively. It refuses an output inside the source archive, including a path with
an outward symlink. Tests exercise refused, conflicting and interrupted publication.
Red: 19 failed, then 1 failed / 19 passed on output containment. Green: 20 passed.
Scoped Ruff lint and format passed. The index digest can be retained before scoring.

### D-V · bind the pinned plant and accepted per-unit maps

Before scoring, verify both joint-map PASS records, their sealed reports, the mirrored
follower calibrations and the canonical four-arm calibration manifest named by each
session. Verify the pinned XML, asset bytes and MuJoCo runtime. Compile the plant
from those checked bytes. The returned provenance includes model and map digests
without local paths or adapter serials. Planted two-unit record_map evidence exercises
the actual reader. Red: 16 failed before the setup existed. Green: 16 passed in
42.58 s. Scoped Ruff lint and format passed. Shipped identity maps still refuse.

### D-V · score and reproduce a complete replay report

The score command consumes the prospective receipt and a separately retained input
index digest. It validates all development and held-out inputs, scores held-out segments
only, reports exclusions and missing tick IDs alongside the denominator, and records
model/engine/config and source revision. The verify command recomputes the entire
report. Existing outputs are preserved. The study outcome and the command exit status
are separate: a valid report can find FAIL or INSUFFICIENT_EVIDENCE.

Red: 5 CLI tests failed before implementation. Green: 5 passed in 3.36 s against two
real map-recording code paths using invented test poses and temporary archives. The
planted held-out error fails its threshold, the development error never enters the score,
a changed verdict fails reproduction and insufficient compute budget leaves no result.
Targeted Ruff lint and format passed. No physical comparison was run.
The complete staged D-V scorer passed the locked offline suite: 1,815 passed, 2 deselected
in 172.57 s. Lint passed, 373 files passed format, the public-text tree scan found zero
problems and diff check passed.

### Table 9 · executable template and owner replay procedure

The template's optional --scorer-rules argument selects the three executable data,
segmentation and alignment rules. The default template and the owner's numeric choices
remain blank. The manual includes a runnable annotation example, digest custody, actual
session starts, and identical-environment reproduction. The documentation test indexes
two synthetic sessions and checks CLI arguments. Red: 1 failed / 28 passed for the
option, and the manual test failed before the document existed. Green: 29 draft tests
and 1 manual test passed. Ruff passed. [Scoring procedure](../protocols/replay-scorer.md)

### F30 · agreement on individual grader votes

A reporting-only command verifies the retained pre-unblinding seals and calculates
pairwise percent agreement, a Wilson interval and Cohen's kappa per binary field
and alias. Solo/legacy records and undefined kappa have explicit coverage. The source
digests refer to the same bytes used in the calculation. Red: 12 failures before the
report existed. Green: all 12 agreement tests and 63 existing seal regressions passed.
Scoped lint and format passed. [Grader agreement](../protocols/grader-agreement.md)

### F30 · identify the selected action chunk in a sidecar tick

PolicyFeed marks a queued proposal with the sequence of its last accepted chunk,
including a temporal blend. Arrival alone cannot establish selection. A rejected
refill can leave the preceding queue in place. Empty queue ticks carry null and
cleanup ticks omit the field. Combine the marker with the actual send and guard flags
before counting actions. Red: 1 failed / 18 passed. Green: 19 policy feed tests passed.
Scoped lint and format passed. This addition changes telemetry only.

### F30 · report command changes at chunk boundaries

The report binds each supplied launcher and original rollout sidecar by digest. It
compares the largest absolute first and second differences at a selected queue change
with the within-chunk nearest-rank p99 per joint and checkpoint. It separates raw goals
from sent goals and gripper units from arm degrees. HOLD, gaps, historical missing
markers and slot boundaries cannot create a seam or contaminate the baseline. The
analyst labels the inference backend. Red: 14 failed before the implementation; the
initial implementation also exposed a wrong import. Green: 14 passed. Scoped Ruff
lint and format passed. [Chunk comparisons](../protocols/chunk-seams.md)

### F30 · interventions and rate denominators

The offline report verifies grading and source digests and joins every evaluation slot
to its launcher, raw rollout and transition records. It reports graded hard-intervention
episodes with Wilson intervals and five soft causes per 1,000 observed ticks, showing
coverage by cause. It distinguishes an edge entering HOLD from repeated HOLD samples.
It leaves physical-stop-by-cause and the intervention tick ratio unavailable because
the runtime does not record those fields. Red: 13 failed, then 2 more failures for
grading binding and e-stop attribution, then 1 for an invalid reason string. Green:
16 tests passed. Ruff passed. [Intervention report](../protocols/intervention-report.md)

### F30 · primary spectral smoothness statistic

The numerical kernel computes spectral arc length from a uniformly sampled unfiltered
speed signal with the Table 7d normalized magnitude and maximum frequency. It versions
the FFT convention, segments movement around the documented relative-speed boundary,
and distinguishes interior plateau peaks from censored endpoints. Synthetic impulse
and rectangular-pulse tests compare with independently computed spectral results.
Red: 8 missing-module failures. Green: all 8 targeted tests passed. Ruff passed.
No pilot distribution or measured smoothness has been produced.

### F30 · cumulative Task 1 milestones and adjudication

The owner can freeze the four-stage Task 1 rubric. The report checks the exact rubric
bytes, the launch plan's canonical spec bytes in the supplied local commit, and their
declared dates against this block's starts. It counts explicit cumulative votes for
grasp, handover, seating and rotation per slot and alias. A reconciled tuple must match
one full, sealed grade and the reconciliation digest retained at unblinding. Missing
legacy tuples stay unavailable. Independent human judgement, custody of the local
clock and earlier block chronology remain owner evidence. Red: 18 failures before the
module. Green: 18 targeted tests, 12 agreement tests and 63 grade-seal tests passed.
Scoped Ruff passed. [Task 1 milestone procedure](../protocols/task1-milestones.md)

### F30 · preserve the exact spectral cutoff at representable bin boundaries

For some sample counts floating-point FFT frequencies label the exact 10 Hz ceiling
as slightly larger. Compare the integer bin index to the rational cutoff before
converting to Hz. A 69-sample impulse failed before the correction (1 failed, 8
passed); all 9 numerical tests and 22 report tests passed afterward. Ruff passed.

### F30 · compare measured body-joint motion by source group

The offline report derives five-joint speed per arm from observed read times, partitions
the data by a named sampling and bout rule, reports SPARC and velocity peaks per
movement, and gives medians and quartiles with counts per source group. Missing or
jitter-displaced samples and bus errors have explicit accounting. Source bytes and code
are digest-bound; group labels and completeness are analyst declarations.
Red: 16 failed without the module; a decimal fixture intended as a constant plateau
introduced an extra floating-point peak. The fixture uses an exactly representable
tail with the same assertions. Additional bus regressions failed 4 times and the manual
test failed before documentation existed. Green: all 22 report tests passed, including
the tested CLI; Ruff passed. The LDLJ normalization and filter choice remain open.
[Trajectory smoothness](../protocols/trajectory-smoothness.md)

### F-02 · independent landmark observations at fresh poses

An offline witness compares 23 modeled landmarks at each supplied pose with the owner's
named physical correspondences. It checks both maps, calibration and model, raw witness
and datum digests, and reports signed 3D residuals, norms and coverage. On planted data
a shared base displacement cancels at the gripperframe, while an independent jaw
observation exposes it. Missing and reused observations remain visible. Sphere centers
and collision-box corners require a physical correspondence that software cannot supply.
Red: 14 failed with the module absent, then 2 lineage failures and 1 empty-source failure.
Green: 21 targeted tests passed. Ruff passed. The existing cage gate and the owner's
margin decision retain their prior behavior. [Landmark witness](../protocols/cage-witness.md)

### F30 · separate the four latency measurements

The view binds the named rollout, checkpoint and camera sources. It reports loop
completion, host snapshot age per camera, compatible timed policy-forward samples, and
available rolling-QR observations, each with its own scope and denominator. Unknown
consumed-frame identity, display dwell and glass-to-host uncertainty remain explicit.
Historical summaries without checkpoint/warmup provenance cannot establish a slot's
inference distribution. No end-to-end tail or servo time is inferred. Red: 13 failures
before the module. Green: 14 tests passed, including the CLI and observer digest.
Scoped Ruff passed. [Latency components](../protocols/latency-components.md)

### Table 7d · bind offline policy timing to the selected weights

The ACT timing producer hashes the weights before and after loading, counts completed
warm-ups and retains each timed sample, the observed dataset keys and the fp32 forward
scope. The latency report can now use those bytes to attribute this separate benchmark
to a selected checkpoint. Table 7d calls for at least 100 warm-ups and 1,000 measured
forwards. No MPS benchmark was run. Red: after correcting the synthetic codec fixture,
4 failures exposed missing provenance, undetected replacement and short protocols.
Green: 4 producer tests and 14 latency-report tests passed; scoped Ruff and public text
were clean. [Timing sources](../protocols/latency-components.md)

### F-06 · check the order of the A/A pilot and Stage A

A separate offline report compares bound launcher intervals, aliases, checkpoint
digests and scheduled initial conditions across the two blocks. Missing end stamps,
ties at the host clock's resolution and overlapping intervals have distinct results.
The launcher measures the driver's return; graded task duration is a different interval.
Red: 7 tests failed before the report existed, then one failed on missing block
identification. Green: 9 tests passed with production bundle writers and synthetic
launches. Scoped Ruff and diff checks passed. [Block chronology](../protocols/block-chronology.md)

### D-V · preserve a camera timeout and its subsequent HOLD write

The production writers can journal a failed camera read immediately and then record an
unchanged held goal on a second line without an observation index. The replay reader now
links only a provable adjacent timeout/resend pair, keeps the raw archive digest and
both payloads, verifies the previous goal and the HOLD-state interval, and excludes
the failed observation. Its accounting distinguishes a resend from an additional read.
Red: 1 failed and 8 adversarial examples passed. Green: all 9 passed, plus 64 segment,
45 archive, 20 index and 5 CLI tests. Ruff and public text passed. Other raw readers
can still refuse this historical two-line shape. [Replay procedure](../protocols/replay-scorer.md)

### Review figures · sealed joint-map points and replay violation counts

The offline Mac renderer verifies the independently retained SHA-256 and bundle before
drawing measured and predicted positions, held-out model keypoints or the per-family
counts of violating frames. Rows can appear in more than one family. Figures carry
a NOT EVIDENCE label and are written to a fresh name in the ignored sandbox.
Red: 11 tests failed before the module existed and 1 failed on backend handling.
Green: 10 passed, 2 native tests skipped in the restricted runner; all 12 passed with
the macOS rasterizer on synthetic input. Scoped Ruff passed. [Review PNGs](../protocols/review-png.md)

### D-T · isolate CPU cage cost at modeled jaw proximity boundaries

The benchmark times both implementations of the actual cage at rest and on both sides
of the jaw HOLD and contact boundaries. Each timed pair must agree on its response,
every class minimum and each violating geometry. Red: 3 failed before the producer.
Green: 3 passed and 16 pinned-model setup tests passed, with clean scoped Ruff.
The local experiment retained 100,000 calls; nearest-rank filtered p99 rose from
0.121 ms at rest to 0.778 ms just above modeled contact. This isolates a single
geometry check on one host. Physical clearances and whole-loop tails need their own
evidence. [Fixture, results and command](../decisions/ADR-0006-staged-loop-bench.md)

### F-08 · reconstruct collection and pilot selection by planned cell

An opt-in reader joins the Task 7.52 data card, Gate 1 ledger and archived raw episodes
with the optional Task 7.39 reviewer selection. Discarded or unfinished attempts keep
their own coverage. An assigned discard cell must name the observed raw bytes.
Reviewer reasons and pre-recording thermal stops remain unknown when no source records
them. Red: 15 tests failed before the module; four more exposed double counting,
orphan attempts and an altered capture interval. Green: all 19 passed with clean Ruff
and public text. [Collection selection](../protocols/collection-selection.md)

### D-V · distinguish a missing complete poll batch from a naturally idle tick

New observation rows carry the actual configured Status and telemetry periods. The
scorer can now exclude a missing whole register group, including a tick where both
due groups are missing. Independent cadences still work. Historical rows omit the
periods; both polls are always due at tick zero, while some later losses remain
indistinguishable from an intentionally idle register. Red: 13 failures and 4 controls
passed. Green: 17 focused tests and 100 segment, sidecar, timeout and CPU regressions
passed. Scoped Ruff, diff and public text were clean. [Replay scorer](../protocols/replay-scorer.md)

### Table 7d · attribute camera age to the actual returned array

LeRobot 0.6.1 publishes an array and arrival stamp under the camera lock. The sidecar
compares the array returned in the observation by identity at its existing snapshot.
A match supports age at host observation return. If a newer frame arrived, equal
pixels, a copy or an absent stamp cannot establish the same measurement. Snapshot
age is reported separately; policy-subprocess consumption time remains unobserved.
Red: 13 failures on the missing measurement, then 1 failure on an unstamped frame.
Green: 14 focused and 58 regression tests passed. Scoped Ruff and public text passed.
The fake counted locks and hashing and modeled publication during the read.
[Latency components](../protocols/latency-components.md)

### Table 7c · audit a fixed-step selection against the original checkpoint files

The optional reader resolves the pinned rule's numeric checkpoint directory using the
LeRobot 0.6.1 writer's naming convention. It checks the state step, saved configuration,
seed, dataset declaration and selected weights against the frozen experiment. A spec
that has only a prose rule reports a weight match without a rule link. The files do
not prove when the rule was chosen, actual training inputs or resumed-run ancestry.
Red: 30 failures before implementation, then 2 additional scope failures. Green:
all 32 tests passed, plus scoped Ruff and public text. No training was run.
[Fixed-step checkpoint audit](../protocols/checkpoint-selection.md)

### Handoff · connect the implemented offline analyses to the owner procedures

The current decision brief, evaluation and commissioning manuals now route analysts to
the complete replay, grading, timing, motion and independent landmark procedures. The
group checkpoint at `651770a` passed 1,957 tests with 2 deselected, 402 files formatted,
clean lint, zero public-text problems and a clean diff check. Red: all four navigation
checks failed on missing links. Green: 4 passed, with scoped Ruff clean. The owner
storage procedure stays open. [Current project state](CURRENT_STATE.md)

### D-P and D-Q · sample map acceptance and unseen landmark error under a planted model

A seeded offline experiment runs the existing observation, diversity and fit logic under
a specified per-axis Gaussian error and shared datum translation. It audits 23 landmarks
on unseen poses and reports uncertainty over accepted trials. The jaw and roll references
are exact in this model. Six paired trials with 3 mm per-axis SD all passed in both the
centered and +4 mm X cases. The largest unseen landmark errors were 6.604 and 7.618 mm.
Zero of six exceedances gives a Wilson interval of 0–39.03 percent, insufficient for a
rare-event estimate. This generator differs from the owner's earlier simulation.
Red: 12 absent-module failures and a subsequent missing source digest. Green: 13 passed
with clean scoped Ruff. [Sensitivity experiment](../protocols/joint-map-sensitivity.md)

### Table 5 and Table 7d · use the exact decimal rank for latency tails

An outlying final sample exposed binary rounding of the p99.9 rank at 1,000 and 10,000
calls. A separate Gate 1 helper rounded fractional ranks to nine places. Both adapters
now use the existing exact-decimal statistic. New ACT timing carries its method. The
reader recognizes only the exact older calculation on unversioned v2 samples and reports
that provenance. Historic results with only summaries remain unaudited at sample level.
Red: 6 failures, 1 passed. Green: 7 rank/compatibility tests and 26 timing, Gate 1 and
forward/view regressions passed. The single-pose study's ten raw series were reanalyzed
and retain their p99s. A separate archived correction supplies p99.9. [Latency](../protocols/latency-components.md)

### Gate 1 · require complete current bus evidence before episode admission

A production-shaped 12-motor fixture showed that deleting an entire scheduled register
group or packet replies could still produce a PASS. Gate 1 now checks due groups,
actual poll attempts and complete reply keys before converting cadence-stamped rows.
The replay scorer shares the coverage rules. Fully unstamped historical raw files
retain the older projection, whose register coverage cannot be established retrospectively.
The earlier small fake now explicitly represents that legacy archive shape; its original
behavioral assertions remain. Red: 14 failed and 3 controls passed. Green: all 18 and
126 related regression tests passed. Scoped Ruff passed; no gate threshold changed.

### F-04 · reconstruct sampled cleanup geometry from retained sources

The offline diagnostic binds the cleanup sidecar, matching transition log and
contemporaneous setup by independent digests. It screens observed joint positions
and completed goal writes separately and reports gaps, resends, terminal events and
unobserved release. A TELEOP archive lacking the matching setup cannot support this
reconstruction. The physical PARK decision, obstacle response and path between
sampled positions remain open. Red: 13 failures on the missing module, followed by
one uncovered terminal-timestamp case. Green: 14 passed with the production sidecar
and transition writers on fakes. Scoped Ruff passed. [PARK diagnostic](../protocols/park-diagnostic.md)

### D-T · time complete production chunk screening on a close-approach fixture

Paired screens cover the actual 25-action preview, including early and late simulated
cage refusals. The local study made 10,000 screens with 1,000 observations per case
and method. On the accepted moving near-boundary chunk, elapsed p99 was 10.468 ms
for all pairs and 4.435 ms for the prefilter. Both methods returned the planted first
and last offending indices. Red: 6 initial failures, 2 on setup provenance and 1 on
the p99.9 rank. Green: 8 targeted tests passed with clean Ruff and public text.
All 100 summary statistics were independently rederived from 20 raw arrays. The
measured window excludes the rest of the loop. [Chunk benchmark](../protocols/cage-chunk-bench.md)

### D-P and D-Q · retain paired selection and positional effects

Matched synthetic study comparisons preserve refusals and compute positional change
only on jointly accepted trials. Raw source digests, generator and pose identities
must agree with the pairing. Red: 10 failures on the missing comparator; a later
test exposed acceptance of different measurement draws under identical inputs.
Green: 12 passed. In three matched 64-trial scenarios with 32 unseen poses per trial,
3 mm independent per-axis SD admitted 63/64 and 5 mm admitted 39/64. The higher-noise
set lost 24 trials and gained zero. No synthetic result changes the physical criteria.
[Paired study](../protocols/joint-map-sensitivity.md)

### Gate 1 · bind original tick identities and the saved episode length

The raw-to-converted path now checks record phase, episode number and the original
ordinal on every row. New recorder metadata supplies the independently counted
LeRobot episode length, so truncating a contiguous suffix also invalidates evidence.
Historic metadata lacking this count cannot witness its tail. Red: 23 failed and
4 controls passed, followed by 2 failure-path regressions. Green: 29 targeted and
48 neighboring tests passed. A pre-existing cadence test supplied a middle slice; the
new whole-episode requirement correctly refused it before the cadence check (1 failed,
17 passed). Passing the complete source preserved its tick 3/5 assertions; all 18 passed.
Scoped Ruff and public text passed.
[Episode identity](../protocols/gate1-source-identity.md)

### Gate 1 · distinguish the returned camera frame from the later snapshot

The saved projection preserves camera object identity and integer host stamps for a
match. Coverage counts include every matched, unmatched or unknown tick. The
original camera thresholds still use the post-read snapshot. In a 99-tick race with
equal pixels, zero matches produced zero exact return-age samples. A historical
pilot can reproduce its original bytes when its converter omitted all these fields.
Red: 15 failed, 1 passed; a later canonical-reload test failed. Green: 20 targeted
tests passed, including the saved/reloaded and historical cases. The identity and
cadence regressions passed on their complete original episode. [Latency](../protocols/latency-components.md)

### Evaluation · count a timeout and its corroborated HOLD resend separately

The recorder can emit three keyed observations and four writes to the journal,
including a timeout and a later unkeyed HOLD resend. Timing and intervention reports
use the original keyed denominator, and the archive can verify the unchanged goal
against the prior complete goal and recorded transition. Uncorroborated rows stay
visible. The sealed historical projection retains its original interpretation.
Red: 3 failed and 4 passed, then 1 failed on a missing transition pin and 3 failed
on source identity and chronology. Green: 13 targeted and 112 adjacent tests passed,
including full 70-slot bundle assembly and verification. [Journal](../protocols/rollout-journal.md)

### D-T · observe simultaneous policy arrivals and register polls

Five real paced fake-device lead-in ticks changed the relative phase and were
excluded from both 10,000-tick timing samples. Red: 2 tests failed on unknown CLI
options. Green: both phase tests and all 5 existing CPU-bench tests passed. Each
mode had 167 observed coincidences. Their all-pairs and prefilter p99 values were
25.507 ms and 8.907 ms. Independent replay of every retained timestamp and marker
reproduced all eight class arrays, counts, p50s and p99s. This fixed-pose result
excludes physical I/O and learned inference. [Stage 0 report](../decisions/ADR-0006-staged-loop-bench.md)

### Gate 1 · ledger digests cover the bytes used for the verdict

The record driver keeps its validated startup QA configuration. Each admission
derives the effective QA model and digest from those bytes and parses and hashes
one strict raw sidecar snapshot. A malformed record appends INVALID_EVIDENCE even
after an older PASS. Missing files cannot supply a digest. Red: 13 failures plus
one control, then 6 failures on malformed records. Green: 20 targeted and 74
related tests passed. The depth fixture was corrected to use genuinely unfinished
JSON. Old ledger rows lack the new snapshot marker. [Ledger guide](../protocols/gate1-admission-ledger.md)

### F-08 · compare declared training episodes with their source session

The single-session report binds the numeric checkpoint and weights, frozen selection
rule, data-card record, latest Gate 1 verdicts, reviewed pilot where available and
original raw sidecar digests. Preserved episode numbering requires an explicit
declaration. A missing, null or empty training selection cannot establish which saved
episode the trainer consumed. Missing IDs, included quarantined episodes, omissions
and reviewer differences retain separate denominators. Red: 13 failures on the missing
producer, then 2 failures on placeholder identities. Green: 15 targeted and 51
related tests passed. [Dataset membership](../protocols/training-membership.md)

### F-08 · refuse ambiguous training ledger rows before starting the learner

A duplicate verdict field could turn an apparent HOLD into a PASS at the training
launcher, and a Boolean episode key could overwrite integer episode 1. The admission
list and session counts now read one strict ledger, including superseded entries.
New recording entries name their session. Training refuses ambiguous evidence
before running either job or creating an evidence directory. Valid amendments
and historical rows without a session ID remain readable. Red: 19 failed and
1 passed; adding the producer check yielded 20 failed and 1 passed. Green: 21
targeted and 42 related tests passed. [Admission ledger](../protocols/gate1-admission-ledger.md)

### Stage 0 · bind the model assets and effective study configuration

The CPU-loop and positional-sensitivity producers now compile a private verified
copy of the Table 9 XML and meshes and record the YAML used for their measurements.
The two cage timing producers already verified assets and now check both engine
versions and preserve the effective inputs. Earlier reports retain their original
digests and narrower provenance. Red: 20 failures, followed by two additional
input-change failures. Green: 22 dedicated tests passed, with 36 map and cage
regressions green. [Model input protocol](../protocols/stage0-model-inputs.md)

### F-07 · retain the scheduler response and authorization timing for a slot

The optional clock receipt records the worker's scheduling response and two host
clock boundaries, bound to its unique attempt and armed source. The reconstruction
distinguishes a code-3 return, a missing end, or an authorization expiring before
or during the callback. The interval includes its PARK and excludes subsequent
cleanup. Red: 9 failures, then 1 stale-identity failure and 4 missing/legacy
failures. Green: 13 focused and 112 adjacent tests passed. Handling denial and
expiry remains an owner decision. [Slot clock](../protocols/slot-clock.md)

### F-02 and D-M · vary the wrist-roll marks and jaw endpoint independently

A dated design preceded 256 fresh synthetic fits. Four 64-trial scenarios shared
the same planted truth, observations and 32 unseen postures per trial. Each
accepted exactly the same 63 maps. Shifting only the jaw-open endpoint by a
hypothetical +10° increased worst moving-jaw error from 11.150 to 20.042 mm,
with 21 of 63 accepted maps crossing the descriptive 15 mm reference. Shifting
both roll readings by +10° yielded 62/63 camera and 63/63 moving-jaw crossings.
Neither perturbation establishes an allowable error for the physical marks.
Red: 8 missing-producer failures, then 1 missing-denominator failure. Green: 11
targeted and 25 existing map tests passed. [Mark sensitivity](../protocols/map-mark-sensitivity.md)

### F-08 · inspect original stored learning labels beside applied goals

The observer verifies original v3 data and metadata shards, feature-name order,
session lock and ledger, and frame alignment. It reports whether each stored float32
action vector matches the proposed goal, the driver-returned goal, both or neither.
Joint-state agreement is reported separately. A real Arrow round trip preserved
all four planted action categories. Red: 21 tests failed before the producer existed,
then 8 failed on missing source checks. One intermediate synthetic mismatch used a
value outside float32 representation; quantizing it preserved the intended mismatch.
Green: 26 in the base environment, plus both optional native cases (28/28 with locked
PyArrow 26.0.1). The observer leaves the learner and admission decision unchanged.
[Dataset action labels](../protocols/episode-labels.md)

### First demonstration · handle an empty LeRobot writer as a present dataset

In LeRobot 0.6.1 a write-mode dataset's truth value uses the saved frame count.
Before its first save, eight presence checks could skip the encoder manager, locks,
discard, save and Gate 1. The recorder now checks explicitly for a dataset and
uses the writer's pending-frame flag at a keyboard stop. The synthetic CLI retained
the unused attempt, saved the first real attempt and admitted only its own frames.
Red: 3 failed with 1 control, then 1 each for cleanup and an empty keyboard stop.
Green: 6 normal-path and 56 adjacent tests passed. Physical recording awaits commissioning.

### F-03 · reconstruct recorded commands and faults in a bus-loss trial

An offline examiner follows a selected row-6 trial back to its pinned aggregate,
sibling sidecars and original transition chain. It distinguishes a completed goal
write, a recorded start without completion, and a write whose interval crosses
the first failed read. A driver exception can leave neither marker. The existing
row-6 scoring rule is preserved and independently checked. Software interpretation
of a contact cannot establish relay state, distal power or settling. Red: 8 failures,
then 1 projection and 1 reaction-window mismatch. Green: 14 new and 16 existing
tests passed. [Host evidence](../protocols/row6-host-review.md)

### Learning provenance · inventory the exact ACT processors and joint order

An offline audit binds the selected model, policy configuration, both ordered
processor pipelines and their referenced state files, plus the independently
pinned dataset metadata used for feature order. The optional comparison reports
component changes. The current HW_SESSION still binds the weights. A real local
CPU ACT replay using generated images and untrained synthetic weights confirmed
that changing the action normalization mean by one changed every returned
coordinate by one with identical model bytes. Reversing the action names
relabelled the outputs. These fixtures carry no claim about a learned policy.
Red: 18 missing-module failures. Green: 20 inventory tests, 32 selection and
15 training-membership tests passed. [Checkpoint artifacts](../protocols/checkpoint-artifacts.md)

### Local Table 4a initialization · verify the bytes passed to the backbone

TorchVision’s ResNet18 loader can request its own pretrained weights even when the
Hub is offline. The local ACT entry checks the installed enum’s published hash prefix
and the owner-retained full digest. It passes a snapshot of those exact bytes to
the pinned weight loader and refuses other URLs. The training source and optimizer
stay with LeRobot. A test replaced the cache file during the call and verified the
deserializer still received the original bytes. Red: five missing-module failures.
Green: five cached, missing, corrupted, wrong-pin and isolated-load cases passed.
The real Table 4a backbone and admitted physical data remain owner inputs.
[Offline initialization](../protocols/offline-act-training.md)

### Training eligibility · bind normalization to the same PASS episodes as sampling

The native 0.6.1 sampler restricts frames while its processors initialize from
dataset-wide statistics. A seven-frame control selected four samples but retained
the seven-frame processor state. The new producer joins original episode and frame
indices, both copies of the session lock and the full latest-verdict ledger. It
aggregates selected per-episode statistics in writer order. The independently
pinned receipt identifies every retained data, video and metadata file. A mixed
source uses a private copy. The original can be used directly only when all
episodes pass and its statistics equal the reconstruction exactly. A real all-PASS
fixture differed slightly after Parquet serialization and took the private-copy path.

Red/green: 20 missing-producer failures to 20 passed, 10 failing lock/CLI cases
to 30 passed, 3 failing read-integrity cases to 34 passed, and one missing-feature
failure to 35 passed. Native two-episode controls preserved the original indices
and all 24 selected state/action normalization coordinates. Latest verdicts and the
underlying per-episode statistics still need trustworthy source acquisition.
[Selected training view](../protocols/selected-training-view.md)

### Normal training commands · check the selected view before launching

At step 38, Table 4c verifies the independent receipt against the dataset and ledger
before each training process and retains the custody summary alongside the paired
result. A change between A and B keeps B closed and prevents sealing a pair. Stage A
launches with the verified root and the verifier’s original episode numbers only
after it confirms the existing 100-episode requirement. Red: three failures and two
prior passes, including a launch with an absent receipt. Green: six Table 4c and
handoff checks passed. The original success test now supplies a verified selection
at the test boundary and preserves its command, logs and both exit-record assertions.

### Replay of a complete checkpoint · restore every tensor from local files

LeRobot 0.6.1 constructs ACT from its saved configuration before restoring the
checkpoint. With the normal Table 4a configuration this could request the ImageNet
initializer again. The old default allowed a missing backbone tensor to remain at
its initial value. SHADOW, rollout and the separate inference timer now disable
training-time initialization in the loaded configuration and request a strict,
local restore onto the selected device. The archived configuration bytes stay intact.

Red: three failing loader cases and one timing failure with four prior passes. A
native URL sentinel was reached on a complete checkpoint, and a deleted backbone
tensor was accepted. Green: three loader and five timing tests passed. On real
CPU ACT the sentinel saw zero calls, all 24 outputs reproduced and the missing
tensor was named in the refusal. [Checkpoint artifacts](../protocols/checkpoint-artifacts.md)

### Table 4c and Stage A · use the verified initializer on normal launch

Both Table 4c commands and the documented Stage A command now run the native
trainer through the local loader and take the same retained SHA-256. Table 4c
retains that pin with the verified training view. Stage A sets the Hub offline
before trainer imports, including when called directly. The handoff test now
requires the local wrapper around the original training arguments because a bare
trainer can fetch torchvision weights separately. Red: two launch/command failures
and one environment failure. Green: six launch and six local loader tests passed.
A separate native test used a seeded synthetic state, its own digest and the real
TorchVision constructor. It restored all 122 parameters and buffers without a URL
request. The official enum with an empty cache refused before training.

### Training view · keep the native estimator inside the LeRobot adapter

An immutable full run caught two function-local LeRobot imports in the core
training-view module (one failure, 2,417 passes). The adapter now owns all native
format-specific estimation. Only explicit preparation opens the adapter; verifying
an existing receipt uses the core verifier. The estimator, selected-episode
ordering and public interfaces are unchanged. The original import-boundary tests
remain in force.
Green: all four original boundary tests and all 35 training-view tests passed. The
single-episode test patches the version at its new adapter home.

### Stage A collection · verify ten PASS episodes in each of the ten declared cells

The original episode-total guard admitted 100 PASS episodes from a single placement.
Step 34 now records the owner's prospective ten-cell plan pin and observed original
episode IDs. Step 38 joins the verified training view to those observations, exact
sidecars, lock and ledger, and tests the existing design 3.14 / Table 4a minimum
per cell. An imbalanced fixture reported nine shortfalls and returned no training
IDs. The balanced control kept 100 of 101 original episodes. The read-only check
uses Task 7.52 sources and leaves the step-44 exit slot available. Time of plan
custody and actual placement remain owner attestations.

Red/green: 14 failures to 14 passes, two failing custody cases to 17 passes,
and one failing normal-handoff case to six passes. The prior command assertion
used total count as the Stage A criterion; verification now also requires the
existing per-cell minimum. The Table 4c minimum and filter assertions are retained.
[Coverage inputs and commands](../protocols/stage-a-cell-coverage.md)

### F-04 · test intermediate PARK commands on the pinned model

For seed 1904, 74 of 128 synthetic starts were already in HOLD. Of the 54
remaining starts, 11 crossed an S9 HOLD on the way to the modeled rest pose,
43 cleared the sampled commands and none timed out. An independent calculation
reconstructed the goal sequence directly from start, cap and tick and checked
all 6,409 model positions with all geometry pairs. It reproduced every crossing
tick and class. No operating policy or measured rest pose was changed. Red: four
missing-producer failures. Green: four tests passed, including the pinned draw
with two acceptable endpoints and a table-link HOLD at command seven.
[Modeled PARK geometry](../protocols/park-path-study.md)

### ACT feature order · retain the layouts actually used at inference

The ACT child reports the names it uses to map output columns, the expected state
shape and camera layout. SHADOW and rollout record the state-order and camera
dimensions when the parent first builds an observation, bound to the session
trace. The offline comparison reads independently pinned training metadata.
Legacy receipts leave the comparisons unknown. A recorded mismatch informs
review and confers no motion authority. Red: five missing cases, then two
source-binding failures with seven prior passes. Green: nine targeted tests
passed. A real three-camera CPU ACT fixture detected a two-motor swap under
identical weights and preserved the other four comparisons. Physical camera
identity, subsequent frames and processor internals remain separate questions.
[Runtime feature evidence](../protocols/runtime-feature-order.md)

### Review handoff · connect the normal manuals to the verified learning path

The tracked current-state brief now leads a new analyst through initial episode
save, admission, cell coverage, selected statistics, local backbone, checkpoint
restore and runtime feature order. It ties the F-02 and F-04 model counterexamples
to the owner decisions and recorded-data procedures. Red: the discoverability
test failed on the prior brief. Green: its four document entry points passed.

### Stage A · retain the exact verified inputs and observe one training process

A single owner entry verifies coverage, loader statistics, source archive and local
backbone, then builds the actual training command from that same selection. It
reserves a sibling private attempt directory before launching and preserves the
logs, source pins, arguments, observed return or exception. An interrupted run
without a terminal receipt remains unknown. Red: 13 initial failures to 13 passes,
one mixed-ID/crash failure to 15 passes and one failing handoff case to six passes.
The prior handoff test asserted a shell transfer of verified IDs; the new normal
command passes the same pins into one launcher. Tests preserve the exact native
episode list and hyperparameters and exercise concurrent and abruptly terminated
test processes. [Training attempt](../protocols/stage-a-training-attempt.md)

### Dense training evidence · check actual frame columns and per-episode counts

A replay of a genuine v3 archive changed a saved episode's declared action count
from 11 to one. The old normalizer admitted 18 actual frames but pooled action
statistics as if there were eight. Removing the original state column also passed
old preparation until a native training batch failed. Receipt v2 requires a finite,
declared-width dense action and state for each saved frame and a matching integral
episode count for the dense statistics. Image statistics keep LeRobot's sampling
semantics. Historical v1 inventories remain verifiable under their original scope.
Fresh Table 4c and Stage A launches require v2 and direct the owner to re-prepare.

Red: 14 dense-source failures and one each for both normal eligibility paths.
Green: 14 dense tests, 35 training-view, 18 coverage, seven Table 4c and 15 Stage A
tests passed. The synthetic source fixtures now carry real dense values rather
than only frame identity columns. Data custody and the truth of the originally
recorded numeric samples remain separate.
[Training-view evidence](../protocols/selected-training-view.md)

### Compare the Stage A invocation with the checkpoint selected for evaluation

The offline lineage report checks the independently pinned rule, spec, attempt and
result, then compares the original episode order, paths, seed, trainer and policy
configuration with the selected numeric checkpoint. An interrupted attempt keeps
an unknown process outcome even when a checkpoint survived. Historical v1 training
views disclose their original scope. Missing checkpoint fields are named. Matching
settings leave actual batch consumption and causal process identity unverified.

Red: 30 new cases failed before implementation. Four more cases failed with 30
passing, and one later case failed with 36 passing. Green: all 37 lineage cases
and 32 neighboring checkpoint-selection cases passed in focused verification.
[Stage A lineage protocol](../protocols/stage-a-checkpoint-lineage.md)

### Exercise the v2 training view through the native writer, sampler and ACT processors

The compatibility test creates seven original frames split three and four.
The four selected frames retain IDs 3–6 and both ACT normalization means match
the numeric oracle. The writer shares the original shard across episodes. The
two negative controls independently corrupt the state column and dense count.

The locked native v1 replay was red with two failures and one passing control.
Under the v2 implementation the same three tests passed. A separate 18-frame
native replay also reproduced both refusals and the healthy selected mean.
The base suite explicitly skips when the optional native dataset stack is absent.
This is generated software evidence.

### Close the simulation and native-learning handoff

The project brief now leads directly from dataset selection through the normal
training launch and the independent checkpoint comparison. A test requiring
both links was red with one failure and three passes, then passed all four
reader routes. The brief distinguishes the native trainer's one optimizer update
from the separate two-update processor experiment. The numeric checkpoint was
selected and strictly reloaded under a generated spec; no bench claim follows.

In the matched PARK study a planted lag and encoder-step response followed the
original 54 eligible paths. A regression failed before the response calculation
existed, then passed. A separate reconstruction checked all 162 trajectory
hashes. Eleven paths crossed a modeled HOLD band in each condition. On draw 45 a
blocked aperture advanced the first modeled response crossing by eight intervals.
Real response timing, force and clearance remain owner evidence.
[PARK study](../protocols/park-path-study.md) · [Project brief](CURRENT_STATE.md)

### Quantify the action a demonstration teaches ACT

An in-process LeRobot 0.6.1 recorder replay used the actual Kedalion limit and
sidecar wrappers around in-memory endpoints. The native writer saved the
teleoperator processor output on all twelve named columns. On one shoulder
the default example saved 24 degrees, the limit sent 5 and the synthetic
follower returned 2.5. With distinct teleop and robot processors, the saved
coordinate moved with the former. The physical incidence is unmeasured.

The optional v2 episode-label report gives per-motor sample counts, nonzero
counts, RMS, peak magnitude and its first original index for each of the
stored and proposed signals relative to the returned command. It respects
the original feature order and gripper units. Existing v1 reports keep their
original shape. Red: one failure, 26 passed and two optional skips because the
CLI lacked the requested report. Green: 27 passed and two optional skips.
[Actions stored in an original episode](../protocols/episode-labels.md)

### Keep collection progress visible across session boundaries

The read-only progress command verifies each original session’s plan, worksheet,
photometric lock, latest ledger verdicts and all referenced saved sidecars. It
reports local IDs, counts and shortfalls by cell, including closed sessions with
zero PASS. It keeps repeated episode numbers in separate session rows, leaves
cell equivalence unverified and does not pool training inputs. Red: 14 failures
before the module existed. Green: 14 passed, including a withdrawn PASS, changed
plan, mismatching sidecar, repeated session and all-quarantined session.
[Progress across sessions](../protocols/session-cell-progress.md)

### Replay the selected motion means from the original dense vectors

The independent v2 view diagnostic sums the exact binary32 action and state
values, then compares each selected episode's means with the saved Parquet
means. It checks pinned source bytes, physical Arrow dtypes, frame membership
and custody and prints differences at the original coordinate and denominator.
No numeric tolerance or new admission rule was introduced. Red: 11 cases failed
before the module existed; a later custody control failed with 11 passing.
Green: 12 new and 35 adjacent training-view cases passed.

Native LeRobot replay covered 11 frames and 24 coordinates. Nominal maximum
absolute difference was 2.493e-7. Changing the selected first action mean by
+0.5 produced +0.5000001517209139 against the reconstructed source mean.
Changing the excluded episode by +10 left the selected results unchanged.
[Motion mean replay](../protocols/motion-mean-replay.md)

### Seal the same session bytes that produced the data card

A reproduced change between projection and sealing could previously pair the
old card and old digest with a later ledger, worksheet or photometric file
inside a formally valid bundle. The card now retains each original byte snapshot
for both projection and attachment. Reading three separate files still requires
a closed archive for a coherent session picture. Red: three failures and 33
passes under controlled file replacement. Green: all 36 data-card tests passed;
the changed live originals, retained originals, digests and verified bundle are
checked separately. [Data-card protocol](../protocols/data-card.md)

### Surface a finalized recording that missed its ledger update

A recording interruption after finalizing the sidecar but before appending the
Gate 1 verdict can leave a third finalized sidecar beside two ledger entries.
Collection progress now distinguishes the ledger denominator from observed
finalized sidecars, reports the unledgered file's original ID and digest, and
leaves its verdict and cell unknown. It can show an otherwise empty closed
ledger with orphan sidecars. The digest is a retrospective observation.
Red: four failures and 15 passes. Green: all 19 progress cases passed.
[Collection progress denominators](../protocols/session-cell-progress.md)

### Preserve session origin and reject values outside the action representation

A legacy ledger amendment without session identity could obscure an earlier
explicit identifier from another session. Both label-report versions now check
all explicit ledger sessions against the manifest. Ordinary named and wholly
legacy v1 reports retain their previously observed canonical bytes. A finite
JSON value that overflows float32 is also refused before numerical comparison
and serialization. Red: six failures, 30 passes and two optional skips. Green:
36 passed and two optional skips. [Episode label audit](../protocols/episode-labels.md)

### Hand off native optimizer replay and matched PARK sensitivities

A generated native CPU batch witness joined the actual ACT forward and completed
optimizer step to two original rows, 7 and 17, and their boundary padding. The
weights matched the uninstrumented control. After an interruption from an
identical first numeric checkpoint, step two consumed rows 16 and 15 in both
arms. Weights agreed with dropout disabled and differed at the locked default
dropout of 0.1. These demonstrations used a synthetic initializer and dataset.

The independent geometry experiments kept the original 54 eligible PARK paths.
Inserting three samples into 6,281 command intervals added no affected path, but
eight of the eleven first crossings appeared earlier. A small synthetic
jaw-radius sphere in either of two predefined placements produced no sampled
tip intersection, while the planted intersection produced 1.500 mm penetration.
These model observations leave F-04 open. The reader-routing test requiring
the new session-progress and motion-mean links was red with one failure and
three passes, then all four reader routes passed.
[Project brief](CURRENT_STATE.md) · [PARK model scope](../protocols/park-path-study.md)

### Trace the numerical divergence after an ordinary CPU training resume

On the matched default-dropout synthetic runs, passive RNG snapshots first
diverged when the resumed PyTorch data iterator consumed a base seed after
loading the checkpoint. Restoring only the global CPU generator state across
that constructor preserved the new iterator and recovered the uninterrupted
weights, optimizer state, serialized RNG and step-two loss. Shuffled rows and
padding already matched. Four independent verifier controls passed. This was
a private CPU experiment with zero workers; production training is unchanged.
The reader-route test was red with one failure and three passes, then passed
all four. [Training reproducibility study](../protocols/native-training-reproducibility.md)

### Pool the pilot's original action evidence with the correct denominators

The read-only report joins the sealed Task 7.39 reviewer decisions, current ledger,
original-numbered dataset, known raw sidecars and actual Gate 1 conversions.
Reviewer-kept and currently admitted populations have separate frame counts,
per-motor RMS, nonzero counts, and peak episode/global index. In the generated
integration, ten kept episodes contained 38 frames. Withdrawing a two-frame
episode reduced current admissions to 36 frames and removed the 4-degree peak.
Unequal episode lengths retain their actual weight. Red: 11 failures and one
optional skip. Green: 13 passed and one skipped in base Python, all 14 passed
with locked PyArrow. No threshold, training target or D-G decision changed.
[Kept-pilot action evidence](../protocols/pilot-label-gaps.md)

### Evaluate a known action rule on disjoint synthetic trajectories

A prospectively specified CPU ACT comparison fitted a known two-coordinate
action rule on 24 whole generated trajectories and tested on eight held out.
A deliberately shared trajectory ID was refused. Independent verification
recomputed the original targets, masks and denominator of 456 valid slots per
coordinate. Mean absolute errors were 0.729688 degrees and 0.459864 jaw
percentage points with true labels, versus 12.957026 and 5.902431 with whole
training-label trajectories permuted. Reporting includes the untrained control.
There is no physical rollout or promotion result. The separate native resume
controls reproduced the iterator RNG effect at three additional fixed seeds.
The reader-route test was red with one failure and three passing cases before
the study report, then all four cases passed.
[Held-out imitation](../protocols/synthetic-imitation-study.md) · [Native replay](../protocols/native-training-reproducibility.md)

### Test the simplest predictor for the held-out imitation benchmark

A post-hoc comparator fixed the affine per-horizon model before its own fit,
using the original ACT split, mask and whole-trajectory permutation. Across the
same 456 valid held-out slots per coordinate, true-label ordinary least squares
had lower MAE than ACT on both coordinates, 0.251479 degrees and 0.139670 jaw
percentage points. Replacing held-out targets did not change the coefficients;
a second numerical solver reproduced the predictions. This affirmative learning
fixture cannot establish an advantage for a transformer on real manipulation.
The reader route was red with one failure and four passes, then all five passed.
[Controls and scientific scope](../protocols/synthetic-imitation-study.md)

## Software-only research continuation

### Preserve original identities across closed recording sessions

A report-only design prototype binds each episode to its session, original episode index, source sidecar and prospective plan. Two generated closed sessions reused all three local numbers. The replay recovered two distinct latest PASS sources at local index 1, kept two withdrawn PASS sources and two finalized unledgered sources visible, and retained each session’s camera and calibration records. Selection, normalization and physical readiness remain open. The first four tests failed because the report module was missing. All four then passed. Two independent reads reproduced the identical report digest. [Cohort source mapping](../protocols/cohort-source-map.md)

### Run matched closed-loop simulations of held-out imitation policies

Sixteen fresh starting states and two quantized synthetic plants supplied 320 post-update states per coordinate and condition. The true-label ACT’s arm and jaw trajectory MAE were 1.8203 degrees and 0.8097 percentage points at full response and 1.4952 and 0.5120 at half response. Both beat the permuted and untrained ACT on this generated rule. The matched affine control tracked the oracle to float32 rounding. Two locked CPU replays reproduced all 3,200 rows and an independent reader reconstructed the state updates. A planted arm error propagated to the jaw. Sixteen regressions failed before the implementation and all sixteen then passed. These are state-only synthetic results on retained models. [Closed-loop study](../protocols/synthetic-imitation-feedback.md)

### Audit actual ACT optimizer updates against original generated frames

The new reader reconciles one CPU process segment against its independently supplied context and original Parquet. Repeated samples are allowed. A missing update, skipped step, torn tail, process interruption or withheld source remains visible in the coverage report. In the archived native one-step control the reader recovered both original frames and all eight target indices. A planted second update ending at entry into AdamW yielded one completed update out of two requested. Initially 35 tests failed due to the missing reader. A separate regression failed when a floating-point shape was accepted. All 43 tests passed after enforcing integer tensor dimensions. The reader reports sample membership and nested returns under the recorded scope. [Synthetic optimizer journal](../protocols/synthetic-optimizer-journal.md)

### Recompute train-only motion statistics across generated sessions

Three retained native LeRobot Parquet datasets exercised collisions and differing motor column orders. Five frames from two source sessions formed the fit and a separate 18-frame session stayed held out. Reading each feature by motor name reproduced all 24 state and action statistics. The left shoulder-pan state mean changed from 15.6 degrees to 9.75 under equal session weighting and to 2.719 after held-out leakage. Initially 13 tests failed because the numerical reader was missing. All 13 then passed. The study proposes no change to training admission. [Train-only population moments](../protocols/cohort-frame-moments.md)

### Record native CPU preprocessing, ACT forward and AdamW returns

The opt-in recorder creates an exclusive journal for one generated training process. Eight tests initially errored on the missing adapter, then all eight passed. They cover repeated inputs, absolute native step, a returned inner optimizer, a planted interrupted AdamW, restored hooks, CPU topology and a separate restart. In the real native fixture the uninterrupted journal verifies 2/2, the interrupted journal 1/2 and the restart 1/1. Both numeric weight digests matched the uninstrumented run. The earlier native reference reproduced both ordered batches and losses exactly. An initial fixture rehearsal stopped at a missing copy of the session photometric lock, before any optimizer step. [Recorder controls and scope](../protocols/native-synthetic-update-recorder.md)

### Measure ACT chunk playback against paired closed-loop controls

The native action queue replays the three learned horizons on the same generated starts. Applying all three raised the trained ACT's instant-response arm and jaw trajectory MAE from 1.820 to 3.543 degrees and 0.810 to 3.706 percentage points. Even an analytic rule held between queries accumulated error on that plant. The trace distinguishes forecast error at issue time from subsequent observation drift. An independent reader checked all 6,400 applied rows, including 3,200 rows exactly matching the earlier per-tick controls. Thirteen tests failed before the witness existed and then passed, including stale issue observations and reused horizons. [Chunk playback experiment](../protocols/synthetic-imitation-chunks.md)

### Reconcile a selected update path across native trainer restarts

Each chosen process retains its own journal and numerical checkpoint membership. The independent Arrow replay recovered both updates on the selected split path. The first process remained incomplete at 1/2 and the resumed process completed its requested second step. The return sequence and model weights matched the journaled control. At step 2 the saved RNG and two config members differed. The uninstrumented baseline has no observed sample-order receipt. Eighteen tests failed before the verifier existed. An additional regression reproduced a step-1 training state relabeled as step 2. All 19 passed after binding the numeric training-state bytes. [Cross-process review](../protocols/synthetic-optimizer-path.md)

### Measure donor-pose ambiguity in simulated bimanual alignment

Matched donor-pan twins keep all six receiving-arm coordinates identical. Across 64 held-out groups, every receiver-only predictor has a mean error floor of 135.406 mm for the chosen world-space gripperframe vector. Paired affine and quadratic regressions reached 113.521 and 92.671 mm. Single-arm FK and a translated-base intervention reproduced the combined-model geometry. Independent replay regenerated every initial pose and all held-out predictions. Eight tests initially failed because the generator and scorer were absent, then all eight passed. The target is pre-contact position on a declared model frame. [Pose pairs and controls](../protocols/bimanual-alignment.md)

### Measure virtual-camera geometry on matched SO-101 poses

The projected images of 128 held-out donor and receiver poses supply exact named correspondences. Rounding two virtual pixels to their nearest centres yielded 47.129 mm mean displacement error for the near-collinear arrangement and 2.246 mm in the wide arrangement. With a planted one-degree decode calibration change the means were about 1,256 and 12.191 mm. Single and coincident views refused depth. All 1,536 held-out joint scalars and 128 displacement vectors matched the donor-state study exactly. The first seven tests failed before the functions existed and then all seven passed. These pinhole controls assume correspondence and synthetic extrinsics. [Camera frame conventions and coverage](../protocols/virtual-stereo.md)

### Separate action cadence and relative timing in a synthetic two-arm transfer

The matched study replayed 512 paired-arm trials and 7,168 synthetic updates. The separation between named jaw-tip centres at observed donor opening changed in opposite directions when the slow response was assigned to the other arm. The nominal left-donor, slower-right condition rose from 46.38 to 49.08 mm under three-step playback. With the slower response on the left the distance fell from 43.47 to 42.54 mm. A post-hoc common-tick replay separates event timing from geometry at the same tick. Independent FK verified 6,144 named markers. Eleven tests initially failed because the timing module was missing, then all passed. [Bimanual timing protocol](../protocols/bimanual-transfer-timing.md)

### Reconstruct normalized motion bytes at actual ACT forwards

Independent binary32 replay reconstructed the state and target tensor hashes at all four recorded forwards across the uninterrupted, interrupted and resumed synthetic processes. Swapping the two completed updates’ action hashes preserved valid identities but reproduced no action hash. Selected statistics regenerated to the pre-existing digest. The processor state file itself is recorded by digest only. Initially 21 tests failed, and two additional configuration/Arrow cases failed before correction. The final locked dataset environment passed all 24 cases. Base checks passed 22 with two optional skips. [Normalized motion evidence](../protocols/synthetic-optimizer-normalization.md)

### Audit marker visibility and 3D reconstruction from simulated RGB

A CPU ray render of the pinned arm meshes and named synthetic markers produced 64 PNGs. The isolated detector received only those images and the color key. Clean wide stereo reconstructed both markers in 8 of 16 poses (4 of 8 twin groups). Their mean relative-position error was 0.771 mm. Eight poses had a required marker below the simulated table. Blocker and distractor controls yielded zero complete pairs. Seven tests initially failed before the detection module existed. A warning-as-error regression failed twice at the matrix operation before correction. All seven passed. The native CGL probe was unavailable in the local sandbox. The final CPU ray/Pillow pipeline reproduced every PNG. [Synthetic marker rasters](../protocols/synthetic-marker-rasters.md)

### Build a causal paired free-space imitation benchmark on two SO-101 models

A dated synthetic study fixed 96 training groups and 32 held-out groups before generating two donor paths per group. The teacher uses current receiving-arm FK and Jacobian to follow relative site displacement. At full response the no-motion, paired-affine, geometry-informed affine and teacher mean trajectory errors were 22.471, 13.279, 5.262 and 4.848 mm. A stationary receiver nevertheless had zero terminal error. Independent replay reproduced 8,192 source transitions and 28,672 held-out transitions. Six tests initially errored on the absent plant. A second red test showed that clipped teacher requests were being reported as original proposals. All seven then passed. V2 preserves raw proposals, with all feature, label and applied arrays unchanged by digest. [Relative-motion study](../protocols/relative-motion-imitation.md)

### Require the staged verification result before committing

The preceding relative-motion commit was created with its seven tests passing but one Ruff E741 violation. The local staging helper checked the Git tree identity and missed the verifier's exit code. Renamed the two arm arguments and added a separate local verifier receipt that requires a successful return, exact parent, exact tree and the named test targets before commit. Two planted receipt tests now reject a failed check and stale success. This correction changes no simulation arithmetic.

### Train and replay matched native ACT models on paired relative motion

Twelve CPU LeRobot ACT model conditions (four per initialization, three fixed initializations) were retraced from independently loaded model files and train-only scales. The 49,152 held-out closed-loop steps separate the effects of donor inputs and geometry. At full response the three trained structured runs had mean error 6.756 to 7.022 mm, while paired raw-angle runs had 23.622 to 24.433 mm. The structured affine baseline reached 5.262 mm. Untrained and swapped-label controls were retained. Thirteen initial tests failed before the source window module existed; an additional uint64-index test reproduced a mixed-index failure. All 14 then passed. Two generated sources with the same inputs and labels gave identical trained parameters. [Native relative-motion experiment](../protocols/native-relative-motion-imitation.md)

### Recover ACT forward image bytes from original generated camera files

Independent original MP4 replay matched all 6 camera-forward tensors in the uninterrupted CPU process (147,456 normalized scalars), and all 3 in each of the interrupted and resumed segments. A planted camera swap preserved 2 of 6 tensor matches; withholding one camera made 4 of 6 available. Fourteen tests initially failed due to the absent reader. A subsequent failure exposed a neighboring episode’s frame being accepted. The final 15 tests passed, and two independent native replays produced identical evidence. [Pixel replay and scope](../protocols/synthetic-optimizer-vision.md)

### Distinguish causal and retrospective stereo estimates on moving poses

On 1,792 matched generated query slots, online extrapolation reduced continuous-pixel relative error from 2.333 to 0.744 mm but increased integer-pixel error from 3.009 to 3.958 mm. Retrospective interpolation used frames arriving up to 50 ms after the decision. Separate denominators report warmup, unavailable exposure timestamps and failed joins. An independent checker reproduced 352 XYZ errors and traced 1,114 supporting frame references. Seven red tests preceded seven passes. The timestamps are simulated exposures on the declared clock. [Temporal stereo experiment](../protocols/temporal-stereo.md)

### Provide a candidate-only generate and verify path for paired motion

The offline benchmark now has small and full profiles, verified model and protocol receipts and a separate single-arm reference. Its verified baseline needs the checked-out source and local base runtime. Rehashed deletion, reordering, a one-ULP edit and a fabricated summary refuse. The independent reference also caught a planted one-centimetre bias shared by a producer and its same-runtime replay. Initially four tests failed and five setup errors identified the missing CLI. A focused malformed ZIP test then failed before CLI refusal handling was added. All ten passed. [Run the standalone benchmark](../protocols/relative-motion-benchmark.md)

### Check matched label and initializer controls for structured features

This follow-up reused the existing held-out cohort after the primary result was known. An exact replay recovered all three original structured model fingerprints and 55,296 open-loop outputs. The structured twin-swapped controls had higher full-response and half-response mean error in each of the 32 matched groups at every seed. The three aligned fits had full-response mean error 6.76 to 7.02 mm compared with 119.16 to 134.16 mm for the twin-swapped labels. The independent reader replayed 36,864 closed-loop steps. Seven failing tests preceded seven passing tests for group pairing and denominators. [Structured controls](../protocols/structured-imitation-controls.md)

### Compare held-out bimanual controllers under native model actuation

All 30 predeclared conditions completed under the pinned MuJoCo actuator model. The stock structured affine, structured ACT and paired raw-state ACT mean trajectory errors were 4.72 mm, 5.17–5.43 mm and 23.58–23.96 mm respectively across 64 held-out episodes. Two complete runs reproduced the same per-condition bytes. An independent reader rescored 61,440 decisions and integrated 3,840 sampled command intervals with direct native calls. Four failing tests preceded four passes for actuation, achieved-pose feedback, named transmission and contact denominators. The studied model is uncalibrated to either physical arm. [Native actuator study](../protocols/relative-motion-actuators.md)

### Export named bimanual demonstrations with native LeRobot writers

The vector-only native writer exported four training episodes with 124 frames and two held-out episodes with 62 frames into separate generated dataset roots. Every exported target is grounded in an archived adjacent donor observation and a distinct proposed or applied receiving increment. Original group, sign, frame and episode indices remain traceable after native indexing. Observed model coordinates use a declared synthetic degrees/percentage convention. Twelve failures from the absent writer preceded twelve passing tests. Actual LeRobot 0.6.1 save and dataset reopen reproduced the source counts. No physical ledger admissions or measured calibration are introduced. [Generated native datasets](../protocols/synthetic-relative-dataset.md)

### Portable comparison of fitted bimanual controllers

The new affine comparison CLI consumes a verified relative-motion benchmark. It fits three representations on the training partition, scores the two response speeds, and reproduces results independently using single-arm geometry and an SVD fit. It also checks parent file bytes when two candidate inputs describe identical groups. Red had six failures and seven errors with the module missing. Green had 14 passes. In the full generated study, all 123 numeric arrays and all 13 historical score tables agreed. With instantaneous response, structured and paired affine tracking errors were 5.262 mm and 13.279 mm respectively, versus 22.523 mm for receiver-only features. Scope is generated, pre-contact motion.

### Relative-motion control with asynchronous virtual stereo

Four retained controllers received eight synthetic observation conditions at two simulated response rates. Both full runs matched 184 saved member digests across 131,072 decisions. Independent geometry reconstructed 780,288 pixel coordinates. Independent checkpoint replay reproduced 246,528 ACT output scalars with 109,568 queried decisions and 21,504 missing-observation holds. For ACT seed 1904, full-response trajectory error increased from 7.02 mm with exact geometry to 8.03 mm with synchronous rounded stereo and 11.89 mm with latest asynchronous frames. Causal pixel extrapolation increased the full-response affine error to 72.10 mm. The virtual views and marker correspondences are generated. The optics and availability here carry no commissioning evidence. Red had four failing tests and then one failure on receipt attribution. Final green had five passes.

### Independent Arrow readback of simulated bimanual data

Read back six episodes across separate generated training and held-out native roots. An independent inverse compared 6,696 float32 joint scalars with the source by original episode, frame, motor name and vector field. A one-ULP action edit failed after resealing the file. Reordering rows, changing the task or trying to escape the declared root also failed. Repeat Parquet was byte-identical; native statistics key order varied, so the report identifies both original bytes and canonical parsed content. Reds covered the missing module, caption/path validation, storage order and semantic statistics. Green had 17 passes. No real demonstrations or physical decisions enter the comparison.

### F-04 matched model paths under different joint timing

Replayed 54 endpoint-eligible original model paths and retained the 74 initial HOLD exclusions. Across 163,450 quarter-grid poses, the stock slew crossed a modeled HOLD on 11 paths. A straight synchronized segment crossed on 8, each-arm timing on 8, left-first timing on 7 and right-first timing on 8. The right-first alternative introduced a crossing on draw 16. Both serial orders timed out on draw 5. Repeated archives were byte-identical and the unchanged original whole-goal crossings were reproduced. The local red failed 9 tests for the missing generator and later 1 of 10 for missing population validation. Green passed 10 including planted cap, mapping, disposition, duplicate and missing-draw changes. These simulated commands leave physical F-04 open.

### Separate stereo decoding error from closed-loop trajectory selection

Decoded both causal stereo estimates on the same preserved actuator paths. In the full-response affine case, 1,856 common observations gave mean estimation errors of 14.57 mm (mild path/latest), 12.82 (mild path/linear), 78.62 (linear-feedback path/latest) and 104.83 (linear-feedback path/linear). Replacing the decoder on the mild path improved the mean by 1.75 mm. The same replacement on the linear-feedback path worsened it by 26.20 mm. Thus own-trajectory means combine different causes. Independent verification checked 65,536 decisions and 1,536 matched group-metric rows. Red had seven missing-module failures and green had seven passes, including missing and swapped source controls. No physical measurement entered this study.

### Generalization to changed donor trajectories at fixed amplitude

Used unchanged affine coefficients and held-out starts on sine, triangle, dwell/reversal and three joint harmonic paths. The original sine reproduced all 168 arrays from its 14 reference conditions. Across the four shapes the structured controller had full/half response errors of 5.26/9.62, 5.17/8.77, 5.66/10.15 and 11.01/17.28 mm. The harmonic path changed speed as well as shape; its elbow reached 0.0593 rad/step compared with 0.0200 on the sine. In harmonic half-response, structured improved on paired features in 31/32 groups, with a paired mean difference of −4.22 mm and group-bootstrap 95% interval [−4.93, −3.52]. An independent replay verified 114,688 transitions and planted opposite-wave and joint-order changes refused. Red had eight module failures. Green had eight passes. All paths and arms were modeled.

### Update the portable project and research handoff

The project state now links the provenance, dataset, learning, sensing, alternative PARK timing and verification protocols. It distinguishes the measured simulation endpoints from the four physical Task 1 milestones. The reference population, units, training/held-out denominators and current owner action travel with the checkout. Red had one failing reader-link test and four passes; green passed all five after adding the named procedures. The latest complete immutable CPU run at bd39300 had 2,835 passed, 10 skipped and 2 deselected, with clean lint, format, public text, diff and a zero-problem history scan.

### Separate causal donor prediction from access to future motion

Compared a current-only input with velocity inferred from the two latest positions, a reversed-velocity control and a separate future-observation oracle. At full simulated response, causal extrapolation improved overall structured tracking from 5.26 to 2.51 mm on sine paths and 11.01 to 7.70 mm on harmonic paths. The same change worsened error at triangle reversals from 4.56 to 8.77 mm. On dwell-only decisions it changed 1.07 to 2.09 mm. The observer starts without any previous-frame motion. Independent replay reconstructed 131,072 transitions, 384 subsets and 32 contrasts. All original 192 arrays reproduced, and planted future leakage, wrong velocity and previous-episode carryover refused. Red had nine module failures and green had nine passes. Inputs were synchronized exact model coordinates.

### Tie three virtual views to every retained original source frame

The independent compact edition rendered 558 RGB arrays at 186 train/held-out model anchors. Every modeled gripperframe displacement agreed with the original source. The three original twin starts matched within a view, while simultaneous camera views had different bytes. The virtual cameras used wide-minus, wide-plus and a derived overhead view at 64 × 48, with model coordinates and installed locked CPU geometry. Red had eight missing-module failures plus a separately observed archive-scope mismatch (two failures, six passes). Final green had eight passes. The generated images supply no physical camera calibration or motion approval.

### Distinguish jaw-angle evidence from a nominal object-width observation

The model-only 58 mm spherical gauge from the Task 1 design exercises all nine opposing named tip pairs across 1,253 postures. The three like-numbered pairs spanned 58 mm at 31.865, 33.026 and 33.064 model degrees. At those same positions other moving-jaw geometry overlapped the sphere by 1.742, 1.208 and 1.192 mm. An absent or unilaterally positioned gauge can yield the same angle. Independent rotation of the original XML coordinates reproduced 11,277 spans within 1.12e-16 m. Analytic distances to spheres, boxes and capsules matched all 153 primitive comparisons; 27 mesh distances are native-only. Red had four missing-module failures; the CLI test added a separate missing-module failure. Green passed all five, covering immutability, signed distances, angular limits, missing observations and off-center placements. Two complete model reports matched byte for byte. No bench or load-bearing evidence was produced.

### Encode the original virtual camera frames with the native LeRobot dataset writer

The pinned source, original vector rows and verified three-view rasters now form a generated LeRobot edition. Native readers opened both the training partition (124 frames in four episodes) and the held-out partition (62 in two). Three distinct named virtual 3 × 48 × 64 camera roles use local software AV1. A repeat render reproduced every original byte. Targeted tests went from seven failures to seven passes. This item covers export and native opening; independent codec or optimizer measurements are separate experiments. No camera device or human demonstration entered the dataset.

### Execute bimanual feedback from virtual mesh images in a separate detector

Four held-out twin groups supplied eight starts, with 32 decisions and six observation conditions. A separate process saw only the RGB frame shape and bytes; a planted scene-file read was denied. Independent rerender and geometry audit verified all 2,560 images and 1,536 executed decisions. Of those, 1,408 yielded a policy query and 128 abstained. Removing one view triggered 64/64 intended abstentions. An incorrect object bearing the donor color was accepted on 64/64 affected decisions. Mean next-step error in that interval was 36.55 mm versus 7.07 mm with clean images. This measures a specific synthetic identity ambiguity. Red had six missing-interface failures and an independent audit red. Green had six targeted passes and one independent pass. The virtual views supply no evidence about a physical camera.

### Compare native camera tensors with independently decoded local video

Read back three generated camera streams over each of 186 original episode frames. All 558 native RGB24 tensors exactly matched independent decoding and all 6,696 original motion coordinates and nominal timestamps agreed. Lossy AV1 differed from raw pre-encoding RGB: mean absolute channel error ranged from about 2.90 to 3.31 with individual differences up to 255. Each of six streams was closest to its own pre-encoding view. Fourteen tests failed before implementation and all fourteen passed afterward. The result distinguishes correspondence and decoder fidelity from optical or physical camera accuracy.

### Select a sealed synthetic cohort without making a hardware admission record

The native experiment now requires original generated train and held-out identities, decoder readback, and a distinct synthetic-only selection record. Checks bind the inventory, split membership, source group, twin direction and each frame record. The software refuses mismatched roots, repeated identities or held-out leakage before local training. Thirteen tests went from red to green. The resulting record identifies a numerical study and does not substitute for Gate 1 demonstrations or issue a hardware grant.

### Test whether bilateral model contact persists under an unsupported load

Ran a passive free sphere between fixed copies of the pinned jaw surfaces. Across 480 matched model conditions, 72 developed bilateral positive contact force and lost it before the final step. Twenty-four had bilateral force at the final step, and 384 never had it. For the 120 g tangent cases with native gravity, displacement after one second was 0.63–0.85 mm under native friction versus 3.42–4.21 m under the zero-friction setting. Halfway removal reproduced all original first-half arrays on 96 pairs. Independently replayed all 96,000 native steps. The initial audit's expectation that iterative native qacc equaled force-derived acceleration failed. A matched solver study localized the discrepancy; it is reported and each native qacc is now rederived separately. A rehashed changed acceleration failed. The whole experiment repeated byte-for-byte. Red had nine missing-module failures followed by one metric failure. Green passed ten tests. Root, pad friction and sphere geometry are model assumptions, and no physical grasp or handover was observed.

### Score object identity and abstention on the same generated images

Sixty-four generated scenes crossed task role, visible marker appearance and a swapped role-to-marker assignment. Three decoders received the same 384 unique images across 1,152 scored decisions. With correct distinct codes the two-code decoder identified 128/128, with 2.79 mm mean error. Swapping the hidden assignment yielded 128/128 wrong identities, 52.50 mm mean error, with exactly the same images as opposite-role coded cases. Identical emissions yielded 128/128 abstentions for that decoder. A separately rendered truth-ID pass and independent triangulation audited the result. Reds included nine observer failures and the missing independent audit; green had nine unit passes and one audit pass. These are limited virtual-marker observations.

### Replicate the bimanual tracking comparison on 256 previously unseen starting groups

Retained initializations, weights and normalizers, then evaluated 256 new twin groups (128–383) with the original donor motion. Across 360,448 fresh transitions, structured affine error was 4.899/9.059 mm at full/half response, versus paired-angle affine 13.348/16.240. All 256 groups favored the structured affine at both responses. Structured ACT ranged 5.896–6.050/13.315–13.942 mm across three seeds. Independent replay checked 589,824 native action scalars, 18 contrasts and 36 intervals. All 22 historical original-population results and 176 fresh archives reproduced, and all six negative controls refused including a resealed wrong chunk head. Red had eight failures for the missing interface and green passed eight tests. This replicates within one synthetic population and does not establish physical transfer.

### Reconstruct every tensor fed to the native synthetic RGB optimizer

Observed all 32 native training updates and reconstructed 192/192 input tensors (state, action, padding mask and three virtual camera inputs) against original generated data. Ten processor mean and standard-deviation tensors agreed and all 124 training anchors appeared. The duplicate native run matched all losses and final model, optimizer and RNG checkpoint members. Two constant wrist-roll coordinates exposed a genuine float32 mean discrepancy, producing a normalized target magnitude around 47.68 under the stored zero SD and epsilon; the controller study reports that numerical issue separately. Red had nine missing-verifier failures. Green passed all nine. This joint/video audit is synthetic and no hardware sessions were involved.

### Measure load after simulated donor withdrawal and retain infeasible geometry

Built a free-object fixture with four modeled jaw surfaces. The six predefined relative orientations at the three 58 mm tip crossings ALL had overlapping collision geometries (0/18 disjoint). The numerical compare-and-withdraw intervention still isolates support within that artificial fixture. Across 72 matched branch sets, retaining the receiver under native friction avoided 1.2383–1.2386 m of downward travel after withdrawal versus removing both jaw sets. A zero-friction setting ranged from −0.0448 to +0.7030 m. Independent audit agreed on all 7,200 signed geometry classifications, 72,000 momentum updates and 14,400 first-quarter steps against the single-fixture source. A second run matched every saved file. Red had three missing-module failures; green passed three tests including a planted mismatched history. There is no geometrically realizable handover in this original layout set.

### Check native RGB ACT action predictions on unseen original frames

Replayed initialized and trained native CPU ACT on 62 held-out anchors from both directions of one previously unseen source group. Valid rows by horizon were 62/60/58/56. At horizon zero, donor/receiver proximal joint MAE in degrees was 7.560/15.818 for the trained checkpoint, 7.339/15.253 for the initialization and 0.381/0.298 for current-state persistence. A train-mean control was 6.077/16.746. The trained model underperformed persistence on this very small cohort despite verified optimizer provenance. Red had ten missing-score failures and green passed ten. Measurements are model-space action predictions; they are not physical behavior evidence.

### Find constant normalized channels from the original native training source

The generated training source has constant wrist-roll targets whose root-level float32 means differed by one small representable increment. Zero SD with the native epsilon magnified that difference to 47.6837 normalized units. The read-only comparison identifies exactly constant channels in original training bytes and preserves genuinely varying channels, including low-variance controls. It binds the training partitions, original and alternative means, numerical behavior and control cases. Eleven tests went from red to green. Any effects on the physical training pipeline remain unmeasured; the optional comparison is synthetic only.

### Separate fixed world offsets from body- and base-frame errors in simulated tracking

Held both physical joint maps unchanged. In 172 synthetic conditions, a constant per-arm world offset and a consistent shared basis change both canceled in relative displacement. Under illustrative 15 mm site-fixed offsets, full-response structured tracking ranged from 5.059 to 6.194 mm against 5.262 mm with exact datums. Illustrative two-degree base rotations reached 18.319 mm absolute point error while the maximum bias in relative input was 4.989 mm. A misread common coordinate basis produced 247.741 mm trajectory error. Both runs and independent audits matched across 352,256 transitions; all six planted controls refused. Initial red had ten failures and the anchor broadcast exposed a further red; green passed eleven. Finite validation poses and modeled effects do not establish an unobserved physical clearance bound.

### Exercise native multi-action ACT queues on the two-arm benchmark

Reused six native checkpoints, full/half response and the original 32 withheld twin groups. Across 42 conditions, an independent reader verified 86,016 executed transitions, 41,472 issued episode chunks and 24,576 fresh probes of a visited FIFO state. At full response, structured ACT mean error increased from 6.76–7.02 mm with fresh actions to 12.44–14.28 mm with native FIFO. For all three seeds and both responses, every held-out group worsened under FIFO. Matched comparisons distinguish errors from stale observations and changing the predicted action head. Eight tests went red to green and a new final donor-boundary test brought green to nine; an independent audit fixture also went red to green. The previously stored 844 raw arrays reproduced. Physical control timing remains unmeasured.

### Disjoint modeled jaw layouts across sampled rotations

The original 18 fixed layouts intersected. The prospective independent 256-rotation holdout had 82 disjoint at all three tip origins and 102 at one or more. The maximum sampled separation was 33.6 mm. A second calculation reversed all 614,400 distance queries and agreed on every sign. The 480 selected passive native traces retained 96,000 steps. Two rehashed source changes were refused. Red: three tests failed because the geometry module was missing. Green: three focused tests passed. These simulated static layouts do not show whole-arm reachability or compliance with the shipped 40 mm inter-arm guard.

### Constant-channel intervention in a native RGB policy

The independently reconstructed comparison matched the same original observations, sample selection, masks and camera inputs over 32 native updates. Correcting four constant-channel means reduced average training loss from 8.597836 to 0.504803. On 62 held-out decisions from one unseen twin group the one-step proximal joint MAE changed from 7.560 to 7.701 degrees on the left and from 15.818 to 15.608 on the right. Persistence reached 0.381 and 0.298 degrees. This one-group result supports the numerical diagnosis and keeps the learning question open. Red: nine comparison checks failed. Green: all nine passed. Existing native data, config and processors were retained separately.

### Which docking milestones a camera sequence can resolve

Across 32 generated layouts the independent image reader checked 829 distinct PNGs, 2,496 still attempts and 256 temporal sequences. All 448 decisive directed-marker classifications agreed with their labels. A total of 1,248 simulated height twins had identical PNG bytes and 32 hidden return crossings had indistinguishable sampled movies. Unknown time and malformed time were separately identified. The abstract dial omits physical seating and object custody. Red: ten focused tests failed before implementation. Green: all ten passed. An explicit denominator check was separately red then green. A rehashed angle and changed ordering were refused.

### Permuting the three synthetic camera roles at native ACT forward

Both frozen checkpoints saw 62 held-out anchors under ten input conditions each. On 620 nonidentity permutations the image and positional blocks permuted exactly, while all predicted chunks stayed within the declared float32 comparison tolerance. The largest absolute normalized change was 4.77e-7. The 124 identical repeats matched exactly, while every duplicated-view, blackout or state-only comparison exceeded tolerance (372 total). Image content mattered on these inputs. No separate camera-label effect was detected for these equal-grid model paths. Red: eleven tests failed. Green: eleven passed. No physical camera was used.

### Causal gripperframe history at training and playback

Nine matched fits produced 1,440 optimizer returns. All three zero-history controls reproduced their original final tensors. True aligned history improved later-head teacher-forced action errors in each seed. In full-response FIFO playback it increased trajectory error from 14.28, 12.44 and 12.49 mm to 18.33, 14.82 and 13.60 mm. Ninety closed-loop conditions retained 184,320 action executions. Red: all six focused history tests failed before implementation. Green: six passed. The study uses synchronized model-space motion and retains shuffled histories and fresh-action controls.

### Handoff for the next local simulation study

The project map links the held-out replica, native RGB provenance and forecasts, matched normalization and view controls, history playback, disjoint jaw survey and docking observation study. Red: required project-map links were missing (one failure, four passes). Green: all five handoff tests passed. The fourth immutable checkpoint at 79b372e passed 2,882 tests with ten skipped and two deselected in 496.85 s, plus lint, format and both public-text scans. Two earlier full-suite runs under heavy CPU load missed the startup policy deadline on the same existing test. The focused case passed twice and the unchanged revision passed with competing workloads quiet during startup. The deadline remains unchanged. Earlier commit 406a657 admitted one naming lint error. Its successor 9d91420 corrected the name and added a tested exit-code check to the local commit verification process. Owner step 1 stays open for D-18 archive and independent restore evidence.

### Paired starting-pose uncertainty for held-out native RGB forecasts

The compact RGB evaluation includes one starting-pose group. The frozen expansion retains it as replay group 96 and evaluates groups 97–127 separately. The scorer checks original episode and frame IDs and pairs both directions before resampling, preserving four unequal target counts. A geometry-informed, higher-data receiver reference is eligible only at the first horizon. Red: six tests failed because the scorer was missing. Green: six tests passed, including incorrect ordering, partial twins, nonfinite values and a deliberately misleading last forecast. Rechecking the existing native split CLI accepted repeated local episode IDs across independent roots and refused three repinned original group or source-episode leaks. No admission rule changed. Owner step 1 remains open.

### Per-motor and per-group held-out scoring for both frozen RGB policies

The expanded edition retains 1,984 held-out video anchors from 32 complete starting groups in their original order. The native reader reconciled all 75,888 float32 vector values across the train and held-out edition. The CPU renderer emitted 5,952 held-out virtual images and 372 training images. The comparison separates group 96 from the other 31 and scores all valid horizons for the original and corrected processors with clean and swapped wide views. Red: eight regressions failed before the scorer existed. Green: eight passed. This software-only comparison retains model and source identities. It issues no rollout permission.

### Reference baseline and resume point for the expanded RGB cohort

The project map now links per-group native scoring and its independent source-level comparator. Red: the ordinary-reader link check failed (one failed, four passed). Green: all five handoff checks passed. The original replay group 96 reproduced the retained persistence errors on both arms at all four horizons. For groups 97–127 the geometry-informed receiver predictor had lower first-horizon absolute error than persistence on 28 of 31 starts, mean paired difference −0.365 degrees (95% paired bootstrap interval −0.509 to −0.237). This privileged predictor used 96 training groups, versus two for the existing RGB checkpoints. The larger-training-cohort question stays open. Owner step 1 stays open.

### Execute absolute RGB action chunks on the evolving model state

The separate synthetic playback feeds the three right proximal targets into the existing relative-motion plant. It preserves all 12 action coordinates, the issue tick and head, and computes the requested joint motion relative to the realized pose on that tick. New tests cover half-response execution, saved-buffer ownership, malformed forecasts, batch changes and retry. Red: eleven tests failed for the missing module. Green: eleven passed. The compact model requests two of its four heads by default. Extended four-head playback is a separate simulated intervention. Owner step 1 remains open.

### Preserve original generated examples while extending native RGB confirmation groups

The generated full source now supports the declared confirmation identities 384–415, separate from the previous 96–127 evaluation and the 128–383 spatial study. The first 256 source episodes across all original array fields match the original v2 hashes. Red: ten tests failed before the extension. Green: all ten passed. This provides a separate complete population for native checkpoint comparison. No physical evidence or admission threshold changed.

### Render the native policy observation at each realized model pose

An isolated model observation now produces the named native motion vector and three virtual cameras on demand. At the same source poses it matches the original dataset rasterizer byte-for-byte. Reversing the batch reverses the resulting states and images. Undefined views, missing poses and out-of-range inputs refuse. Red: six new failures and eight existing passes. Green: all fourteen passed. Live raw images and video-decoded inputs remain different measurement conditions. The hardware gate remains open at owner step 1.

### Hold the native comparison budget and normalization protocol fixed across cohorts

The prospective CPU sizing rule uses timing-only runs to choose a common update count for all six broad/compact comparisons. The normalization control preserves per-population metadata while supplying identical explicitly pinned coordinates to the optimizer. No evaluation score enters the sizing rule. Red: thirteen focused tests failed before the module existed. Green: all thirteen passed. Both conditions predict absolute actions and use the three predetermined seeds. A larger generated cohort or different normalizer does not change any physical gate.

### Independently replay absolute targets and selected action horizons

A single-arm kinematic reference now reconstructs paired starts from the original group, the signed donor path, each selected absolute target, clipped execution, half/full response, teacher label and next spatial error. It checks queued commands against the independently reconstructed issue pose. Red: ten tests failed before the independent reference existed. Green: ten passed, including nine altered traces with incorrect horizons, stale inputs, swapped identities, missing chunks or changed geometry. Simulated clip events remain in the coverage denominator.

### Whole-arm feasibility of the fixed common-gauge layouts

Across 24 preselected tip/rotation placements, cooperative ten-DOF numerical fits reached all posed two-jaw targets. Each realized terminal generated HOLD under the unchanged current cage. No fixed-gauge attempt qualified through the complete approach, terminal and departure checks (0/48 attempts). The five-DOF anchored alternative missed the targets, so its acceptable starts do not constitute transfers. The independent reader replayed 416 candidates, 20,800 reversed terminal distances, and 4,589 distinct sampled configurations. A known control had same-arm contact outside the cage classes. Red: seven focused tests failed before implementation. Green: seven passed. The independent audit was also red then two tests passed. The earlier control-sign correction is retained in the study records. Owner step 1 and physical acceptance remain open.

### Matched broad and compact native comparison outcomes

The scorer preserves the preregistered population, sign and original anchor identities when comparing the compact and broad models with persistence. Per-seed group uncertainty, individual coordinates and in-episode horizons stay separate. The native edition contains 5,952 training and 1,984 prospectively held-out transitions. Red: nine focused tests failed for the missing scorer. Green: all nine passed. This item establishes a scoring contract and finite corpus, before interpreting fitted weights.

### Independent model observations for custody and seating cues

The experiment re-observes all 96,000 simulated sphere steps and separately scores 7,680 synthetic dock presentations. A positive withdrawal cue survived a 1.166 m drop in one trace. All 32 same-height false-support worlds provided identical overhead and side images to their matched target contacts. A misassigned fixture switch supplied 512 false seating witnesses. These cues do not establish a continuous four-stage transfer. Red: each observer and study module was missing at its first focused run. Green: nine observer tests and four study tests passed. Four independent audit regressions passed and six rehashed edits refused. The two subjects remain separately identified and no physical fixture values were filled.

### Reversible receiver preposition across modeled stand-off distances

Five regressions failed before the path implementation and five passed afterward. All 480 branch targets and 1,440 coarse paths were retained. Independent replay checked 85 refined paths. For 12 matched nominal layouts, the eligible counts were 0 at 0 and 29 mm, 4 at 58 mm and 12 at 116 mm outward. The 58 mm inward control admitted zero. Reachable prepositions establish sampled geometry for this model. Object contact, continuous path clearance and powered behavior remain separate questions.

### Match the number of real examples in every native optimizer update

The compact training set has 124 anchors. Its original final batch contained four examples, which invalidated nominal eight-example matching. Six red tests became six green. Accelerate reconstructs its loader internally, motivating a seventh regression that failed then passed. The isolated study changes the training loader to discard incomplete batches, observes actual widths and repeats timing before selecting the common 768-update budget.

### Audit actual training draws and incomplete native epochs

Seven regressions failed before implementation and passed afterward. The audit checks per-update width, absence of duplicate draws inside each sampled epoch and unique original source anchors. It separates exclusions of a completed epoch from the unvisited tail of an interrupted epoch. The comparison reports these counts alongside nominal optimizer steps.

### Anchor-relative action interpretation for generated native RGB fits

Nine regressions first failed because the transform was absent. All nine passed after implementing float32 subtraction and reconstruction with the saved scale, including the fixed-coordinate zero scale, unequal anchors, overflow, empty shape, dtype and nonfinite controls. Each horizon uses the same unnormalized issuance posture. The experiment binds the separately decoded checkpoint and leaves the physical action interface unchanged.

### Require an exact policy inventory and interpretation before research replay

Seventeen regressions failed before the new check and passed afterward. Checkpoint filenames and bytes, numeric training step, episode selection and seed must agree with the selected arm. Residual weights additionally require a matching prospective design, action scale and model-specific interpretation. Controls cover individually valid weights under swapped names, a missing contract, renaming the training cohort and substitution of a positive scale.

### Bound modeled S9 clearance between sampled preposition postures

Five initial red tests passed after the interval solver. A native enum comparison failed on boxes and cylinders, which a sixth focused regression reproduced and then passed. Across 85 routes, 84 had a strict continuous-interpolation model lower bound for all four S9 classes. One remained unresolved at six bisections. All 16 reachable layout/distance cases retained a covered branch. Independent replay rechecked 956 pairs and 12,292 states. Self-contact and native dynamics have separate evidence.

### Compare causal joint-history forecasts on identical generated starts

Nine red tests became nine green. The one-step receiver MAE on 32 held-out starting groups was 0.638 degrees for a stationary prediction, 0.165 for a constant-velocity extrapolation and 0.141 for the broad linear fit using current pose and its previous change. The two-start history fit generalized poorly. Independent explicit SVD replay rebuilt 906,240 joint predictions across all horizons and both populations. Opening sign twins share identical raw pixels and state. Some of their decoded frames differ, which limits the interpretation of the opening ambiguity floor for compressed video.

### Follow one modeled object through release, fall and support observations

Observer tests failed on a missing module, then four passed. A wrong-earlier-identity test brought the count to five. The study producer added three red-to-green cases. An authored angle expectation was corrected to cover integer-pixel wrap using circular uncertainty; signed direction and sector assertions remain. Of 48 correctly keyed target trials under a stabilized virtual camera at native cadence, two exhibited every proposed cue when a free sphere fell onto a plane with no insertion mechanism. Fixed-camera observations produced zero full vectors. Independent reconstruction in a jaw-free model matched all 115,200 post-release states. These correlated simulations expose an observational false positive and cannot clear the physical task.

### Verify the residual intervention inside the actual native policy forward

Eleven regressions failed before the paired verifier and passed afterward. It reconstructs all 384 normalized action targets per eight-row update from their original anchors independently of the training encoder, compares every other forward tensor, and requires the original worker and AdamW event sequence. Refusal cases include changed masked labels, a swapped anchor, a substituted camera, skipped optimizer steps and accidental absolute interpretation.

### Test whether future image suffixes can change equal decoded prefixes

Six tests failed before the comparison and direction-probe code existed and six passed afterward. The comparator requires exact equality of each original raw RGB prefix, then reports per-tick and per-camera decoded pixel differences. A frozen ridge and group-wise sign-flip test compare opening direction identifiability across intact twins. The protocol predeclares a separate set of generated starts plus identical and all-intra controls.

### Replay position-actuated prepositions and distinguish issued from reached goals

Five focus tests failed before implementation and then passed. Three further red guard regressions brought the green count to eight. Of 84 interval-covered routes, all fast final commands were issued, yet five crossed a modeled S9 boundary before completing that very slot. Seventy-nine finished the return at the fast pace versus all 84 at quarter rate. An independent numerical reconstruction checked 223,083 native state and effort frames across a 37-trace subset. XML joint-limit excursions and the distinction between modeled and measured actuator behavior are explicit in the study.

### Measure training-only motion scales and build causal history for native RGB

Sixteen regressions failed before implementation and passed afterward. Each history sample reads the previous posture from its own signed episode, with zero change at the opening. The six moving-state slots keep their original current-pose measurements. Previously constant state slots carry optional train-scaled history in the study. Residual scale is computed solely from valid original training targets across horizons, with tests for padding, static coordinates and future input substitution.

### Compare observed opening posture and previous movement in closed-loop cloning

Seven red tests became seven green. Across 32 prospective modeled starts with full response, the broad clone using both opening posture and previous movement averaged 9.486 mm relative-position error versus 20.045 mm when holding still. With half response its error was 13.901 mm. The two-start fits had large errors and frequent limit clipping. An independent single-arm replay verified all 73,728 realized ticks across 48 conditions and rejected five substitutions. No target geometry, future donor command or original episode identifier enters the clone.

### Test whether mechanical interventions distinguish engagement from obstruction

Three native tests went red to green, the blind reader progressed through four, seven and eight green tests with red withheld-channel and duplicate-sensor controls, and the study producer added three red-to-green tests. Across 540 native trials the blind reader received 180 distinct packets. In all 108 matched conditions an indexed keeper and incidental coindexed obstacle gave the same observable response, including force. Varying axial load and guide index distinguished some other nuisance mechanisms. The study supplies a counterexample to inferring intended engagement from these observations.

### Bind source-native causal inputs and label units to the frozen experimental weights

Fourteen initially failing regressions passed after implementation. The ablation binds ten source, processor and learned-weight members and refuses mismatched scales, feature flags and accidental base checkpoints. Original training-only scales were independently rebuilt from 5,760 prior differences and 22,656 valid anchor/horizon targets. This is an interpretation contract for generated data.

### Score conditional history and action-scale effects within matched seeds

Eight regressions initially failed and passed after the reader was added. It preserves original per-motor units, complete signed-group denominators and distinct opening/interior estimates at all four horizons. All four conditional comparisons, marginal effects and the interaction are computed per arm and seed, with reference modes retained in the same scoring population.

### Check that fed temporal features came from the original previous posture

Eight initial red regressions passed after the independent forward-state verifier was added. It rebuilds the active coordinates and optional movement coordinates from original source frames and the prior reading from that same episode. Adversarial inputs substitute a pointer, scale, forward tensor or treatment and must refuse.

### Refuse a nonfinite learned motion increment before storing the issued observation

A generated counterexample used entirely finite weights and observations but overflowed the fitted product. The new regression failed with seven others passing. All eight then passed. On this Mac the numerical library can also set floating-point status flags while its output is finite. The handler checks the resulting vector before accepting it, retains the same finite matrix arithmetic and issues no proposal on actual overflow. A warnings-as-errors full study replay reproduced the original report byte-for-byte.

### Contain interrupted generated clip encodes and verify frames before publication

Two local synthetic video jobs terminated in the native AV1 encoder teardown. The macOS crash receipts report a semaphore disposed while in use. Six regressions failed before a clip publisher existed and passed afterward. Only a process termination can trigger a bounded retry on an unused private file. The original output path receives a completed movie only after its byte digest, decoded frame count and presentation-time proof agree. Wrong semantic receipts fail without a retry. The native dataset and its encoder parameters remain the inputs to this simulation study.

### Terminal pacing on fixed generated prepositions

Six focused regressions failed before the pacing implementation and passed afterward. Across the same 85 synthetic fixtures, symmetric or arrival braking completed 84 routes, versus 80 with uniform or departure braking. Arrival braking reduced terminal error at fixed duration. The independent review replayed 1,020 moving traces and reproduced 237,766 native frames; the cold-start and geometry exclusions are documented in the protocol. These are generated placements with simulated actuators. Owner step 1 is open.

### Preposition geometry on held-out orientations

Four focused tests failed before implementation, then all four passed. Among 254 generated contact-tip and orientation combinations, 213 had a refined route. Of 32 sampled fixtures on disjoint orientations, 22 had an executable route; both equal-duration schedules completed all 22. Arrival braking reduced terminal error by median 1.136 mm, although it gave higher return error. Independent review reconstructed 4,064 IK candidates and all 44 complete dynamic replays. The remaining ten sampled fixtures are counted as unexecuted. Step 1 remains open.

### Retention classification with an unseen obstruction

Both focused files failed on absent implementations, then passed four cases each. The public wording correction initially exposed a one-test hash mismatch; the study now checks both the original registration and the unchanged scientific fields. Five study tests and four classifier tests pass. Six held-out folds and 480 predictions demonstrate the cost of treating an unseen obstruction as keyed engagement. The independent reader recovered all feature sets, model fits and complete risk–coverage curves. Data are generated; the operator grading problem stays open.

### Observation age and encoder quantization in closed-loop imitation

Thirteen tests failed before JointSampler existed, and all thirteen passed after implementation. Source ticks remain explicit and independent for both arms. On new groups 896–927 the broad clone with both history inputs averaged 10.324 mm at full response, 13.925 mm with both readings delayed one tick, and 20.079 mm for holding. Same-tick nearest-grid readings gave 10.338 or 10.331 mm at the two phases. Independent single-arm replay checked 409,600 original ticks across 200 conditions and rejected all five altered records. The tick delay is an experimental assumption. Step 1 is open.

### Causal tracking under changed donor motion

Nine new tests failed before the generated plant could accept a frozen donor time profile. They passed with input validation, callback isolation and a bitwise original-profile check. The six controllers on five profiles, two responses and two populations produced 120 conditions. On groups 960–991 the broad history-and-opening clone averaged 10.91 mm at original speed versus 22.56 mm for holding. At twice the frequency the errors were 16.02 and 22.34 mm. At a concealed reversal the empirical mean common-action error was 10.66 mm against a geometric 4.90 mm equal-branch lower bound for that tick. Independent replay verified 245,760 ticks, 3,072 pointwise bounds and four altered records. No physical speed or tolerance was chosen.

### Review repeated Task 1 presentations against sealed grades

Seventeen tests first failed on the missing presentation review, then passed. Three more tests failed before the comparison denominators and compatibility statistic were implemented; all twenty passed afterward. The optional report links pre-unblinding first-grade rows to declared ordered clip bytes, distinguishes cross-slot repeats from two graders on a single slot and reports unbound historical presentations explicitly. The statistic counts the minimum disagreements a deterministic mapping could have on the supplied bytes and grader labels. It supplies no physical truth, proof of blinding or new admission rule. Owner step 1 is open.

### Previous realized motion on native chunk refills

Nine tests failed on the missing live observation-history implementation, then nine passed. The generated policy receives the movement since its immediately preceding observed tick, including ticks where a stored action is executed. It rejects nonconsecutive reads, substituted or duplicate episode identities, changed shapes, nonfinite readings and overflow without consuming a valid tick. The first observation has zero prior motion. The closed-loop factor experiment uses this contract to evaluate the twelve frozen native checkpoints separately. No bench use.

### Verify issue-time inverses and immediate observation history

The native queue readback test failed at collection on a missing module, then all seven focused tests passed. The reader independently reconstructs the immediate prior observation, the original issuance-posture residual inverse and both selected heads. Counterexamples include a substituted prior read, changed action scale and an inverse anchored at execution time. The study evaluates generated episodes and does not change a policy or a physical decision.

### Sensitivity of generated prepositions to the assumed base placement

Three tests failed on a missing implementation, then three passed. A fresh replay and independent reader verified 742,473 sample classifications across 107 routes and 27 transforms. Fifty of 85 original routes and all 22 margin-selected held-out routes were sampled clear at every placement. Conservative bounds covered the full 15 mm translation disk on only 2/85 and 4/22 respectively. None covered the full ±2-degree yaw range. The perturbations are hypothetical sensitivity probes; the physical registration must be measured. Owner step 1 remains open.

### Finite ridge scoring and visually identical signed twins

Two tests failed for a mathematically balanced twin design and nonrepresentable input scale. A third failed before explicit prediction existed; all three now pass. The unit-penalty ridge uses explicit finite contractions; when every opposite-signed pair has identical predictors the unique weight vector is exactly zero. On the full retained populations all sign ranks, ties, episode accuracies, bootstrap intervals and groupwise randomization results agree with the original finite outputs. The rerun also succeeded with floating-point warnings treated as errors. The native opening intervention retains a separate model-level estimand.

### Correcting a known synthetic base transform

Two focused tests failed before refitting support existed, then both passed. Against four nonnominal transforms there were 96 distinct task/placement opportunities. With its exact planted transform, planning recovered both target and sampled route in 64; the other 32 had no eligible selected path. Frozen commands and wrong-transform planning recovered neither combined outcome on any opportunity. Inverse-transform residuals exceeded frozen-command residuals on all 64 common served rows. Independent replay verified all 480 system rows and 82,240 actual-geometry samples. Real mounting and the full physical coordinate transform remain unmeasured.

### Compare the displayed content of generated clips

Twenty-seven tests failed before decoded presentation comparison existed, then all passed. Across 39 registered variants, three had identical file bytes, 34 had identical ordered RGB hashes and 16 met the full presentation definition. Fourteen differed and nine were ineligible. An independent MP4 sample-table parser recovered frame times and a separate framehash pass verified 117 RGB frames. Retimed media, color/aspect changes and unmodeled audio, chapters or orientation remain visible in the result. This study does not alter previously sealed grades or establish assessor independence.

### Match native first-frame predictions under exchanged future suffixes

Seven tests failed before a paired counterfactual reader existed and passed after implementation. The reader requires original signed episode IDs, verifies that exchanged observations exchange the frozen forecasts, and rejects output changes for identical observations. It retains group-level first-step donor error and direction, every horizon/motor difference, unchanged-pixel controls and denominator. The native study scores all six prescribed broad terminal models. No assumption about physical-camera timing or evaluation permissions is introduced.

### Learn posture-dependent motion from the same demonstrations

Six tests failed on missing posture-dependent features and passed after implementation. The 96-start models kept all original training groups, labels, unmodified baselines and four interaction choices. On 32 new starts at full kinematic response, the clone with posture × previous movement averaged 5.826 mm versus 10.834 mm for the linear clone, 20.979 mm for holding and 4.604 mm for the current-Jacobian teacher. Opening interactions alone averaged 16.334 mm. The compact fits were rank-deficient and performed poorly; all are retained. Independent SVD and single-arm geometry verified 163,840 ticks, 80 conditions and four altered records. This result concerns a generated relative-motion task.

### Transfer observed-state clones to native actuator dynamics

Six focused tests failed before the substep contact reader existed, then all six passed. It distinguishes an interval where any contact is missed from a class missed while another class remains visible at the boundary. On 16 prospective stock starts, the posture × recent-motion clone averaged 12.89 mm, compared with 16.60 mm for fixed initial targets, 18.74 mm for zero increment and 2.82 mm for the teacher. Its model had contacts in nine control intervals and only four were visible at the decision boundaries. Independent replay checked 430,080 native integrations and 143,360 substep contact snapshots. These model contacts are an explicit limitation on transfer to the supervised task.

### Estimate a synthetic planar mount from narrow or wide landmarks

Three focused tests failed before the registration implementation, then all three passed. Paired 29 and 232 mm landmark spans gave comparable in-sample fit errors but median held-out ring errors of 8.707 and 2.342 mm. With an injected shared datum bias the wider layout still had smaller terminal error while fewer routes met the sampled geometry checks (34/64 vs 40/64). Sixteen opportunities per system were unserved. The independent SVD verified 2,570 synthetic fits and all 74,016 actual guard samples. Full 6-DoF bench registration needs separate measurements.

### Equal-budget oracle queries on model-visited states

Eight new tests failed before original-frame oracle joins existed, then all eight passed. Every acquisition provided 1,984 labels from exactly the same 32 new start groups. On 32 disjoint stock starts, the frozen clone averaged 18.957 mm, new ideal demonstrations 19.305 mm, native teacher-visited labels 9.396 mm, and clone-visited labels 9.164 mm. The last two differed by −0.232 mm (paired interval −1.968 to +1.625). Clone-visited retraining worsened ideal-plant tracking to 15.481 mm; teacher-visited retraining yielded 5.734 mm. Independent refits checked 23,808 oracle label scalars, all 57,088 acquisition/evaluation ticks counted by the reviewer and 327,680 individual native integration steps. The native oracle is a simulation resource only.

### Study the number and identity of distinct training starts

The initial focused run failed at import. After implementation eight tests passed for disjoint, nested, canonical twin recruitment. Thirty-one distinct subset fits used 45,012 original training transitions and were verified against 63,488 own-state output actions on generated starts 1536–1551. Eight starts gave full rank in all five subsets yet held-out kinematic means ranged from 29.0 to 128.1 mm. At 96 starts the shared fit reached 5.9 mm on ideal response and 18.3 mm on native stock, against fixed-target means of 19.91 and 19.08 mm. The recruitment range describes this generated population. The source-joined audit reproduced all coefficients exactly, and all 1,056 original group metrics were checked.

### Screen the modeled preposition under uncertain registration

Three focused regressions failed before the rank-based registration screen existed and passed after implementation. On 768 fresh synthetic rows, the registered rank 123/129 retained 48/128 enrolled wide-landmark paths in each unbiased and datum-shifted case, and zero of the retained paths showed a sampled clearance refusal. It retained zero clustered paths. The unbiased wide case gave up 48 additional clear paths, and at the smallest positive allowance 9/64 accepted biased clustered paths were false clear. The independent review rechecked all 1,152 enrollment rows, 5,120 bank fits, 2,068 screening-curve rows, 148,032 actual trajectory samples and 73 first vetoes. A second run reproduced the complete study byte-for-byte. These empirical operating choices cover the specified model only.

### Test a prior-anchored update on native visits and disjoint confirmation starts

The new regression first failed to import the anchored path. All seven tests then passed, including an independently augmented solve, unit rescaling, unseen directions and invalid inputs. Two training acquisitions used identical budgets. A sealed choice on 32 new validation groups selected the unpenalized teacher-visited fit and the weakest spectrum penalty for clone-visited data. On 32 further groups the selected teacher fit reached 5.683/9.927 mm ideal/native, the selected clone fit 8.492/9.043 mm, and the frozen prior 5.776/20.359 mm. The weak penalty reduced the clone's 15 clipped confirmation ticks to zero but still clipped twice on historical tail group 1436. Independent reconstruction checked 1,320 coefficients and 224,640 actions. The plant mix and requested bounds apply only to these simulations.

### Refresh the portable research decision brief

Six regressions failed against the earlier project map and all six passed after adding tested entry points for original-start learning, feedback, graded presentation, and uncertain geometry. The brief distinguishes planned blinded grading from observed process evidence, refreshes completed work and identifies the owner’s storage and restore evidence. Historical checkpoints and their results remain available. No physical outcome was recorded.

### Rehearse the local step 1 restore and failed-row retry on temporary files

The walkthrough first failed with an unexported backup label. The restore and retry instructions also lacked end-to-end coverage. A conditional-shell test then exposed a mismatching restore that could print success when shell error propagation was suppressed. The corrected comparison returns explicitly on failure. Four external walkthrough and six tracked rehearsal tests passed using ordinary temporary files. All eleven zsh blocks parsed, and an actual synthetic failed-row retry preserved the superseded record while excluding an unrelated staged file. The owner has reported one SSD. Its identity, backup destination and actual restored evidence remain open.

### Test whether training leverage predicts held-out extrapolation and clipping

The initial three missing-module regressions failed at the archived baseline. An additional overflowing-score control failed before finite-input overflow refusal was added. The focused and adjacent tests then passed. Training leverage distributions came only from 5,952 or 7,936 labelled training observations. On groups 1728–1759 there were zero joint-box clips in all four untreated plant and model cases. On stock dynamics the training-maximum rule flagged 24/64 original and 11/64 retrained signed paths, including 20 and 10 paths respectively that still beat the fixed target. Latching the fallback changed the retrained stock group mean by +1.341 mm (paired interval +0.123 to +2.985). Independent review verified all 20,480 outcomes, 102,400 native substeps and 367,528 category counts, with four altered controls refused. Reciprocal inference from historical group 1436 to real-world fault detection remains unsupported.

### Rebuild the handoff's paired tracking comparisons from original trajectories

Fourteen targeted cases first failed at collection because the source-trajectory join was missing. They passed after binding original signed groups, provider-specific opening states, prescribed donor motion and the declared kinematic response or native clock. The reader checks native site differences and continuation of the realized receiver state. It refuses changed signs, starts, drive, response, native timing, target and geometry. The handoff table then rebuilt 68 comparisons from ten sealed simulation studies and 94,208 paired tick positions. Repeated presentations of the same start retain their original denominators.

### Isolate the native model response to measured previous movement

Six regressions first failed at import and passed after implementing original-episode strata and directional scoring. Six frozen native models saw the same observations, with the six previous-motion slots set to their true values, zero or their opposites. All 64 openings agreed and 1,856 first-horizon anchors had receiver motion. Zeroing a 0.69422-degree mean previous receiver movement changed the first prediction by 0.00342–0.02213 degrees across the six fits, while reversing it changed 0.00662–0.04155 degrees. Target-error differences had mixed signs. A second native process reproduced 2,285,568 changed normalized and decoded coordinates exactly, and independent source scoring reconciled 23,760 rows. This establishes measured input sensitivity on a previously used synthetic cohort.

### Compare learned receiver trajectories under the published slew priors

The initial missing-module regression turned green (four tests). A malformed observation then produced an indexing error (one failed, four passed); explicit shape checks made all five pass. Three simulated proximal receiver motors used last-sent targets, the repository's TELEOP class-A monitor and a separate AUTONOMOUS-prior cap-only comparison. On 32 unseen starts the compact two-start policy latched on all 64 signed paths on both plants. The unrestricted clone-visited fit latched on 4/64 ideal paths and 0/64 stock paths, while the selected teacher-visited fit latched on neither. An independent calculation reconstructed all 140 first latches across controls and historical tails, 50,688 slew updates and 228,096 original action coordinates. The physical per-motor caps and warning still require the kept pilot.

### Separate the intended aperture from a copied mark and hidden mechanical substitutions

Nine failing pixel-reader cases, two failing generator cases and a collinear-datum regression preceded twelve passing focused tests. A registered optical reader made 144 location decisions and abstained on 144 of 288 generated episodes. It called every one of 24 displaced copied collars the other aperture even though their local finishes matched. At the selected aperture all 24 hidden insert substitutions had identical two-view pixels and 800-step force records. Open guides matched all observations in 16/24 pairs. Two deterministic captures agreed on 351 members, independent readback reconstructed 72 native programs and six resealed substitutions were refused. Aperture location alone does not establish mechanical engagement or retention.

### Verify tracking comparisons independently against original model geometry

Peer replay reproduced four reported means to 7.11e-15 mm but replacing the final residuals, changing the final prescribed donor command or zeroing both clocks could still pass the earlier archive join. Eight new regressions failed (14 existing passed). They and the existing tests then passed. A final same-change-in-both-files distal goal substitution exposed one additional gap (one failed, 22 passed); checking all six donor coordinates brought the focused file to 23 passes. The source reader verifies the complete donor command, error continuity and positive progressing native clocks; the geometric readback independently reconstructs both moving sites with the pinned model. The catalogue checks the manifest digest on every row. Regenerating all 68 comparisons preserved every improvement count; largest numerical change was 1.14e-13 mm. The native time fixture now describes a positive post-step sample as its field requires.

### Separate host startup, child compute and observation receipt in the CPU policy bench

Seven clock regressions first failed at import and then passed. A real spawned hold-still worker took a median 34.47/47.57 ms before beginning its first image calculation in two local populations, versus 2.71/3.17 ms after preloading NumPy before READY. Four delayed submissions and four delayed child computations caused the same original supervisor HOLD at tick 7; their clock signatures differed. Sixteen ordinary instrumented control trials all completed. The original failed full suite and same-commit isolated refusal remain recorded; a later isolated run on its unchanged revision passed. Independent verification covered 384 real IPC requests, 96 workers, 1,048 paced decisions and eight separately labeled post-loop replies. No bench threshold or hardware startup behavior changed.

### Separate numerical integration from the posture available to the learner

The missing target-anchor module first failed at collection and four regressions then passed, covering lagged source identity, encoder rounding, improper dimensions and the exact current-state control. Across 32 new signed start pairs with encoder-grid readings one slot old on both arms, the native teacher-visited fit averaged 10.47 versus 52.42 mm on ideal dynamics and 15.76 versus 19.52 mm on stock dynamics when switching from live increments to sensed absolute targets. The stock paired difference was +3.75 mm (interval +1.96 to +5.38). Independent original-unit reconstruction checked 589,824 issued increment coordinates and both gripperframe positions at 196,608 paired-case tick positions. The preceding observation-age study measures input sensitivity under its live-increment action contract.

### Visible instructions and identical receiver histories

A paired simulation task holds the complete pre-action state fixed and assigns opposite receiver targets through a visible one- or two-component instruction. The preregistered held-out rendering styles use an independent starting roster. Red: three missing-module tests failed. Green: all three pass. Across 16 held-out starts there are 32 identical-history pairs (64 targets). Their state-only lower bound is 0.914376 degrees mean absolute error per receiving joint. A component reader and kinematic oracle correctly read 64/64 clean instructions, abstained on all 64 blanks and reversed all 64 swapped targets (1.828752 degrees). Independent reconstruction covered 384 requests on both splits. No learned image policy was evaluated by this task.

### Transfer the verified software and simulation work to the next reviewer

The project map now points to the observable target interface, registered aperture witness, source trajectory verifier, training-population diagnostics, visible instruction study and revised storage restore rehearsal. The new navigation tests failed on five missing references (six existing cases passed), then all eleven passed. A clean-source rehearsal reproduced 240 original numerical files from three studies and 32 native run artifacts. The observable target study shows that a stale receiver reading can change the result even with the same policy output. The next software item is to train and independently evaluate a model on paired visible instructions. Step 1 stays open for an independent local backup and tested restore.

### Fit a first-action model and test its visual shortcut on fresh paired instructions

Two missing-module regressions failed before the implementation. Both passed along with the three original cue-fixture tests. The project-map checks went from three failures and eleven passes to fourteen passes. The two ordinary least-squares models saw the same 384 clean examples over 96 generated start groups. On 32 fresh confirmation groups, state-only first-action error averaged 0.85233 degrees per receiving joint. Total pixel contrast and joint history reached 0.11775 on ordinary clean cards, 1.71099 on swaps and 2.57748 on blanks. Equal-area cues with different visible arrangements both gave 0.91437 for the pixel model, on clean and swapped presentations alike. Each condition has 128 task presentations. This is a fitted single-decision baseline. Leave learning spatial cue structure and policy-driven feedback to the next experiment. Step 1 remains open for owner restore evidence.

## Equal-ink spatial learner

### Score a repeated first decision against its signed simulated trajectory

Five controls failed on the missing replay interface, then all five passed. The simulator holds on the opening tick and gives the learned function only the previous and current observed joints and the displayed card. It measures follow or mirror displacement independently of the displayed instruction. The follow teacher and hold controls reproduce the original plant trace. Separate tests check mirror error from both sites and verify that a changed hidden instruction cannot change the learned actions on identical observations. This is an ideal-response, generated experiment. Owner step 1 remains open for archive identity, an independent local backup and tested restore.

### Preserve the paired visual instruction while equalizing foreground area

Four tests failed because the cue renderer was missing. All four passed after implementation, including matched pixel histograms and centroids, complementary task shapes, swaps, blanks and common scrambled cards. Freeze the 96 training, 16 diagnostic, 32 fresh first-decision and 32 independent feedback starting groups before training. Effective seeds account for the earlier alternative seed bases. The final split uses unseen appearance combinations. The experiment changes no physical calibration or admission threshold.

### Fit action-supervised convolution weights on paired grayscale cards

Two model tests failed on the missing module. A strict finite-input test later caught a floating-point exception in matrix multiplication. Explicit contractions yielded three passing model tests and two passing prior baseline tests with warnings elevated. The model takes only two realized poses and one 64 by 48 image. Eight learned spatial filters and a fitted state interaction are trained on the next three motor increments. Direct convolution and translation, polarity and rotation checks verify the numerical implementation. Confirmation is reserved until the training-only checkpoint is sealed.

### Report the untouched first-action and own-observation evaluations

The project-map regression failed for all three new destinations (3 failed, 14 passed), then all 17 passed once the result and implementation links were added. The fixed checkpoint reduced clean error in both disjoint 32-start evaluations. The spatial output failed on blank and scrambled inputs. The dated study record binds actual weights, inputs and score digests, including independent reconstructions. The separate 96 training and 16 diagnostic starts were retained. Owner step 1 remains open.

## Malformed-card abstention study

### Reserve disjoint starts and freeze the simulator comparison

Before generating study trajectories, two roster and coverage tests failed because the protocol was absent. Both passed after fixing the development and confirmation groups, held-out families, weight digest, action semantics, comparators and analysis unit. Step 1 remains open.

### Withhold a simulated increment when the observed glyph is invalid

The thirteen pixel and action regressions failed before the implementation and passed afterward. An archived scrambled trajectory failed an exact-zero issued-action check on the unguarded model (peak 24.9673 degrees in its two directions). Replaying the same weights with the grammar retained the raw proposal, held at every slot and kept the receiver stationary. Uniform blank and absent samples have distinct evidence.

### Render the held-out style and malformed-card interventions

Five new generator tests first failed on the absent module, then all five passed. All four original equal-ink renderer tests also passed. The tests use separate example groups to check exact pixel changes, a semantic swap, lossless valid style, absent observation and the three new defect families. Confirmation starts remained unopened.

### Separate absent frames, raw proposals, issued increments and genuine standstill

Five rollout regressions first failed for the missing implementation and then passed. They exercise closure on the current receiver posture, raw versus post-limit movement, zero receiver displacement despite continuing donor motion, genuinely absent frames (no model call), and a component-reader oracle acting on the displayed sign while scoring the original request. The legacy feedback tests were retained.

### Measure command withholding separately from error on the requested movement

Seven metric tests first failed without the reducer, then passed; a further regression for integer presence flags failed and then all eight passed. The reducer joins complete task and direction pairs by original start, distinguishes raw, issued and executed actions, and reports coverage, conditional and unconditional error, clipping and actual standstill. Whole-start intervals preserve the experimental unit.

### Run both fixed study partitions from the named local checkpoint

Three command tests first failed on the missing study CLI and then passed, including a complete one-start fixture with four controllers, two treatments and 16 trace files. Frozen design, checkpoint and model fingerprints are checked before running. The publisher preserves any prior output and exposes no completed directory on an interrupted run. No registered confirmation data was generated for these tests.

### Publish clean preservation, exact standstill and its tracking cost

The project-map regression failed on the two missing study destinations (2 failed, 17 passed) and then all 19 passed. The immutable implementation generated separate development and confirmation reports. In the 32 fresh confirmation groups, all four malformed families held at every post-opening opportunity, clean outputs retained original accuracy, and a valid swapped instruction still drove the opposite response. The record includes all families, raw versus issued behavior, units, paired uncertainty, source hashes and owner step 1.

## Decoded card study and website design

### Reserve the codec comparison and figure before opening new starts

Two tests failed on the absent design, then both passed. The study names the unchanged weight digest, disjoint effective seeds, codec configuration, held frame, origin-paired controls, missing-frame rule and fixed example for the design review. Owner step 1 stays open.

### Use the actual decoded observation at every simulated decision

Two new regressions initially failed because the rollout could not take the observed images. Both passed after the optional image input was wired to the existing classifier, policy and trace. The prior source-rendered behavior remains covered by the five legacy rollout tests.

### Bind the simulated observation to its actual central decoded frame

Five first-run failures identified the absent join. All five passed with the source and crop verifier. It refuses a swapped frame ID, incorrect input bytes, repeated timestamp or substituted decoded crop, and retains three frame diagnostics per present card and an empty media mapping for missing observations.

### Replay source and decoded pixels through the unchanged decision and control loop

Seven tests initially failed on the absent paired-study module and passed after implementation. The simulator joins complete source and decoded cases by original group, direction, task and family. It checks the actual corpus digest and regenerated source image, retains raw and applied movements, and checks fixed-picture feature reuse against direct frozen inference.

### Encode local source cards and recover input bytes at their exact timestamps

Eight tests first failed without the adapter. The cached core runtime passed seven and skipped the optional native case. The locked local native runtime then passed all eight, including a 99-frame media round trip and direct container verification against the native training-data decode utility. The first isolated test launch lacked pytest; the corrected local launcher exposed cached core test packages and completed. The adapter retains source, decoded RGB, projected grayscale, ordinal, PTS and codec metadata.

### Render the registered clean and notched source/decoded comparisons for review

The portable figure regression first failed on the absent manifest and then passed. It regenerates the original card, recovers the exact decoded crop, checks all differences, gate tags, frame order and image digest. The renderer also re-read the published PNG and verified every pixel of all six enlarged panels. The common three-gray-level difference scale spans both examples. No cohort or figure case was selected by outcome.

### Report clean coverage failure and the measured disposition of malformed cards

The project-map regression first failed for two absent destinations (2 failed, 19 passed) and then all 21 passed. Eight development starts and 32 separate confirmation starts were evaluated at the frozen revision. The strict gate forwarded no clean confirmation crop after decoding and held on all four malformed families. The study report binds source/decoded media and trajectory reports, scores the raw learner separately, and distinguishes blank from missing observations and conditional from all-enrolled accuracy.

### Design a public research exhibit and a portable critique brief

The two design-packet tests first failed for the missing brief. The worked chart passed before the external dependencies arrived; both passed after the results and measured figure were available. The packet connects the proposed five screens to portable evidence, distinguishes physical readiness from observed simulations, and includes an accessibility and rights review plus a copyable Claude prompt. Visual QA verified the real 0–3 difference legend, source frame and decoded case.

## Local website prototype v1 · review and source reconciliation

### Revise the exhibit design and prepare a ten-minute reader test

Three new tests failed against the prior brief. They require the full lossless table, verified cohort-specific geometry and orientation, physical scope, revised navigation and a reader protocol. All three and the two original brief tests passed. Source verification on frozen study bytes found six restyled admissions, no clock duration for a kinematic slot, signed displacement tracking from distinct openings, and a 10-pixel-wide by 2-pixel-tall lossless bar. All three joint increments contributed to the 78.58547 mm site displacement. The design now presents clean utility and malformed holds together. The physical and usability observations remain open.

### Regenerate the desktop and phone codec plates from the pinned frames

Three tests failed before the two layout receipts and renderer existed. The three new tests and the original byte-binding test passed. Each independently expands all source, decoded and absolute-difference pixels, both sixfold-relative notch insets and the shared four-swatch graphite scale. The renderer checks the media, score report and frame bytes before drawing. A second export reproduced the two PNGs and JSON receipt. Both layouts identify the selected single start and the cohort cost.

### Export a narrow synthetic dataset for a local replay

Four new tests failed before the exporter and local extract existed. All four passed after implementation. The exporter verifies two confirmation reports and 54 child traces before parsing, selects only the two named starts, and emits the group-level comparison and declared synthetic fields. Both exports reproduced the same 467,447 bytes. A separate forward-kinematics calculation checked all 1,152 exported slots against their archived joint poses, with maximum component difference below 0.000000000001 mm. The lossless blank is gray 20, the codec blank decodes to 18, and missing proposals remain null. No experimental rule or physical record was changed.

### Build the stepped local reader and verify its failure states

Three build/static tests first failed without the inputs or page. Three browser tests initially failed across five local-file subcases. The initial phone layout placed criteria below the first screen, and the keyboard skip link switched Replay to Lab. The revised layout and skip target passed the phone and keyboard regressions. All three build/static tests passed. The three browser tests passed with cached Chromium and are optional in the locked CPU environment. The local reader separates the two cohorts, highlights clean utility and malformed abstention in one panel, verifies the embedded synthetic extract and plate bytes, removes its curves on a mismatch, and provides a static initial replay. At phone and desktop widths the scope, planned task criteria, measured coverage and three costs fit in the tested first viewports. The final staged diff check caught a trailing blank line in the script. It was removed before repeating staged verification. Reader comprehension and all physical outcomes await human observation.

## December 1 · reviewed evidence and exhibit corrections

The review's main queue-observability gap was confirmed against the actual feed and rollout
writer. Codec attribution needed a correction: a uniform two-level brightness shift does not
break the intensity-agnostic grammar. Nonuniform departures on glyph and background pixels
introduce extra levels. The dated results notes distinguish these facts and the settled-frame
scope. Independent recomputation of the lossless third-level paired cost gave 12.41 mm with
whole-start interval 10.59–14.31 mm, 32 starts. Original study artifacts are unchanged.

The exhibit now places simulation, learner and physical scope before the metrics, defines the
card proxy and gate terms, displays both paired costs with uncertainty, distinguishes browser
checks from export-time archive checks, labels the no-JavaScript cohort, and differentiates
plot traces without color alone. The hallway script uses separate sessions and unaided prompts.
Focused acceptance reruns passed 6 prototype tests and 4 review-script tests. The implementation
also ran the design/export tests and browser checks in Chromium, Firefox and WebKit; the local
browser receipts remain separate from human comprehension, which has not been observed.

## December 1 · proposal custody through the production queue

`PolicyFeed` retains each delivery, screening outcome, timing and queue revision, and each
selected action's nested blend ancestry. The rollout worker publishes a separate chunk log
only after control shutdown. Publication uses a fully written, synced temporary file and a
no-clobber atomic link. Failure emits a structured event and changes an otherwise successful
worker result to exit 4; prior failures and sibling receipt finalizers are preserved.

The independent reader reconstructs exact raw proposals and validates outstanding-request
origins, actual write fields, interruption status and planned-versus-observed tick coverage.
A held proposal is distinct from the target re-sent to the follower. The existing camera
TimeoutError convention retains an immediately durable read failure followed by a separate
held write; optional rollout companion metadata now identifies both operations without changing
motion behavior or historical recording journals. The full-size fake-device regression
reconstructed a 0.2 proposal while observing the held 0.1 target across twelve coordinates.

Red/green regressions cover altered chunk bytes and ancestry, unsolicited replies, incomplete
coverage, atomic publication failures, shutdown receipts and the timeout companion. Focused
checks passed 31 provenance tests, 6 timeout tests, 19 existing feed tests, 12 driver tests,
13 slot-clock tests and 9 runtime-feature tests. The legacy sidecar, guard, journal and replay
checks also passed. These scopes overlap with subsequent full-suite verification; they are not
hardware samples or independent experimental trials.

## December 1 · deterministic production feed fault matrix

The protocol was committed at `3b35b65` before implementation. The moving stub exercises the
actual queue, guard, sidecar, supervisor and liveness monitor with twelve immediate-following
joint coordinates and three in-memory cameras. It uses 25 onset ticks for each of seven
conditions. Refill occurs every 12 ticks in the control, so the matrix covers the full phase
cycle. It retains the distinction between a selected proposal and an issued held target.

The first test run failed all 11 new cases because the bench did not exist. Implementation
then passed 10 and exposed a test expectation error: a repeated held target continues aging,
so the report now distinguishes oldest issued ancestry from oldest ancestry on a changing
command. Independent review prompted missing-source, rehashed metadata, chunk-value and
ancestry regressions. Their observed failures were corrected. The final focused run passed
22 tests, including complete 175-case reconstruction and direct production-step parity.

The verifier requires all source/config/protocol/trace members, checks case identity and
complete ticks, replays proposals and nested blends from delivery bytes, checks the declared
immediate-following plant and frame-hash runs, and independently reconstructs metrics. Arm
excursion uses degrees only; gripper coordinates retain their separate normalized-unit values.
All post-HOLD ticks are continued component dispatch. The actual rollout slot exits when it
leaves STREAMING and follows its separate shutdown/PARK path, which this bench does not test.

## December 1 · current camera inputs and bound rollout evidence

The retained v1 matrix exposed a one-tick camera-observation delay. The guard now combines
current pending camera timestamps with the prior completed loop's duration. Four focused
regressions passed after the three new camera cases first failed: newly stale and missing
frames stop the next queued goal, fresh recovery leaves the skip band immediately, and
completed overruns remain observable. No liveness threshold changed. The v2 protocol was
committed at `390bef3` before this correction or its comparative run.

Independent review also tightened held-target and clamp attribution, reply timestamp bounds,
and terminal e-stop no-write coverage. Production chunk logs bind the completed sidecar's
SHA-256; old unbound logs support reconstruction without that byte-identity claim. A real
PinchLatch fixture retains its permitted jaw-opening behavior. The sidecar now records each
camera's consecutive matching sampled hash count, resetting on absence and episode boundaries.
It remains diagnostic: static scenes and changes outside the sampled pixels can share a hash.
The focused production set passed 177 tests. The bench now records this production diagnostic
and the actual monitor input, uses captured configuration bytes, refuses a different execution
checkout or inputs changed during a run, and validates declared injected content, clocks and
report identity. Its expanded set passed 30 tests after six additional rejection tests failed.
The unchanged v1 archive still reconstructs all 175 cases and 19,600 ticks.

## December 1 · paired fault result and real CPU policy link

Both archived matrix versions reconstruct all 175 cases and 19,600 ticks. The current-camera
correction changes all 50 stopped/absent camera cases: four changing targets instead of five
for stopped timestamps, and zero instead of one when the current frame is absent. All metric
maps in the other 125 paired cases are identical. Policy loss permits 12–23 changing commands
from already queued actions, depending on onset phase. Fresh-stamped frozen content remains
undetected in all 25 cases. The new results note retains baseline and comparison digests.

A seeded untrained CPU ACT fixture crossed the real spawned policy link. A single forward
produces 50 action positions; the adapter returns 25. Source ticks 0 and 12 delivered at ticks
1 and 13, and the reader reconstructed all 14 logical ticks, including the overlap. Camera,
sidecar and child times use the host monotonic clock. The control deadline clock is logical
and the harness waits between ticks; no 30 Hz or physical result follows. Native tests passed
9 cases before additional portable verifier checks; the final core file passed 17 with one
optional native skip. Those added checks reject rehashed but contradictory architecture,
processor/tensor layout, package metadata, camera timing/content and ideal-follower records.
The preserved run-04 and all 16 archived file entries still verify. These readers check
internal consistency; they do not authenticate an arbitrary substitute model or rerun it.

Independent review of the committed matrix implementation found four reader/writer gaps.
Eight new rejection tests failed before the fix. The writer now rejects the old protocol
before creating output under current source; the reader replays camera liveness, exact
logical reply timestamps, and alive/stalled/dead request eligibility. All 38 bench tests pass,
and both preserved 175-case archives still verify with their original manifest digests.
These corrections affect evidence checking, not the captured policy or command dynamics.

## December 1 · terminal cut remains a fault in evaluation

The new terminal no-write sidecar flag exposed an existing classification gap: a slot with
`TORQUE_OFF_E_STOP_ACTIVE`, exit 0 and no human-marked fault could lose its cut in the launcher
record and be counted as an ordinary outcome. A real guarded fake-device regression failed
before adding that exact flag to the launcher's stop set. Normal `TORQUE_OFF_PARKED` remains
ordinary. The change carries through the Stage A `fault_terminated` row and A/A outcome
mapping; it does not change the separate grade-only summary command. All 75 focused evaluation
bundle checks passed. No grading schema or physical rule changed.

## December 1 · production queue exhibit

The local website now presents all seven current matrix conditions, the matched five-to-four
tick camera correction and a six-tick stopped-camera trace. The trace distinguishes the
selected 0.560408-degree proposal from the 0.540408-degree target held at tick 28. The Lab
introduction links the production result and labels the earlier card study as a proxy.
The original study extract is unchanged. Queue data is separately verified on export and
has an embedded byte check with a visible failure state. Tables and source scope work without
JavaScript, and the phone navigation wraps without page overflow.

The queue export and page independently rebuilt byte-for-byte. Twenty-one focused offline
checks passed, as did six Chromium tests and nine cases each in Firefox and WebKit, including
static/JavaScript views, phone/desktop layouts and altered queue data. Screenshots were
inspected at 360 and 1280 pixels; the original 812-pixel phone coverage gate remains satisfied.
These are rendering and program checks. Human hallway sessions remain unobserved.

## December 1 · full slot cleanup and observed torque release

A separate fake-device lifecycle harness calls the launcher, actual worker slot, production
feed and guard, session-end PARK, finalizers and launcher record. The first chunk commits;
the source-12 refill is refused at tick 13 while an older proposal remains queued. The slot
holds the prior issued target, exits, parks and releases once. All 14 raw proposals replay
from the chunk archive, the launcher and chunk digests match the original rollout sidecar,
and the transition digest matches. No goal follows release. The harness supplies a scripted
policy, ideal follower, fake relay, fixture rest measurements, logical time and a simulated
OS grant/arming result; it establishes no physical readiness.

Cleanup now attempts independent remaining steps after policy-close, save or finalize errors
and preserves the first exception with later errors attached. The caller preserves a primary
slot interruption if cleanup also fails. A read-only torque-release property exposes whether
the callback returned. PARKED with a failed release write, an unknown relay or a lost transport
connection cannot authorize disconnect. The existing monitored open contact or explicitly
latched relay can confirm a cut. Missing terminal or monitor confirmation retains the control
handles and reports failure; no cut is synthesized. Fifteen new lifecycle tests passed after
12 initial failures; 12 driver, 13 slot-clock and 45 chunk tests also passed (85 selected).

Independent lifecycle review reproduced a partial connection gap: the composite follower can
report disconnected with no supervisor after one arm connects and a later arm/camera fails.
A read-only connection-attempt marker now distinguishes this from a true pre-connect refusal.
Unknown power after partial connection retains the original error and relay handle. Positive
cut observation permits cleanup. The 19 lifecycle, 11 guarded-device and 12 driver tests passed;
policy mismatch and authorization denial before connection still keep their original behavior.

## December 1 · full-suite boundary correction

The first locked core check at `234887a` passed 3,778 tests, skipped 16 and deselected 2,
with one failure: the native fixture's optional LeRobot imports were outside the designated
adapter layer. Ruff, format, diff and both tree/history public-text checks passed. The fixture
authoring function was moved into `lerobot_adapters/native_feed_fixture.py`; the protected
boundary test was unchanged. The original AST assertion and an isolated import blocker over
all 274 current core modules passed. Native smoke core checks passed 17 with one optional
native skip. The complete suite will be rerun on the integrated revision.

## December 1 · attempt-bound execution custody producer

A separately versioned, report-only worker receipt now identifies the current attempt's
rollout, chunk, normal PARK, fallback shutdown and transition artifacts. The launcher reserves
a nonce and records preexisting roles before starting the worker. A sidecar is attributable
only when this wrapper successfully opened and closed the same file identity; chunk custody
uses the digest returned by successful no-clobber publication. Transition head/count must
match the executing supervisor. Existing orphans, unavailable files and empty shutdowns remain
explicit; an empty file never establishes completed PARK.

The receipt binds allocated episode index, session, slot, reservation and armed-packet bytes.
Its digest is attached to returned and interrupted attempt records after the worker finishes.
No new writes occur within control ticks. Producer and adjacent tests passed 95 cases, and
four full launcher/worker lifecycle cases verified matching SHA-256 values for the observed
rollout, chunks, PARK and transitions. Portable copy/replay is the next separate step; this
producer alone is external-file custody and confers no launch or grading authority.

## December 1 · explicit monitoring inputs and torque register readback

The MCU parser previously converted any contact token other than `1` to an open contact.
It now accepts only complete protocol frames and explicit input bits. Malformed contact or
pedal reports clear the pair to unknown/disabled, including after an earlier open report.
Invalid relay reports revoke cached relay state. Unknown/garbled channels, blocking-read EOF
and read errors invalidate both caches. A finite-timeout empty read remains a timeout because
the reference firmware publishes inputs on change. Valid behavior remains covered with the
reference firmware through fake serial; no firmware or protocol threshold was changed.

A successful sync-write call alone has no per-motor acknowledgement. The production release
callback now attempts disable writes on both follower buses before reading either, and returns
only when all twelve named Torque_Enable registers read zero. Errors or missing/mismatched
values retain diagnostics from both buses and require the independent cut fallback. This is
register-state evidence, not a measurement of downstream power or physical stopping. The
primitive torque-off state restriction is unchanged. Twenty-five parser tests, thirteen
readback tests and 84 adjacent checks passed (122 selected), with no device access.

## December 1 · recording and SHADOW shutdown order

The recording path shared the PARKED-only shortcut, and its native video context finalized
before checking release. Recording and SHADOW now run PARK and the shared positive release/cut
confirmation before exiting that video context or pausing the heartbeat for finalization.
The original exception type, object and traceback reach the video manager. Later video,
policy, leader and listener cleanup errors attach to the first failure. An unavailable cut
confirmation prevents explicit follower/relay closure. On a confirmed cut, partially connected
followers close their live buses without another motor write and close live cameras and the
sidecar before the relay. Pre-connect refusal remains distinct from partial connection.

All nine new recording cases failed on the isolated prior revision and passed on the candidate.
Six recording CLI, 17 PARK/recording, 19 rollout lifecycle, 12 driver and 47 chunk checks also
passed (110 selected). Fixtures supply the physical contacts and register outcomes. No measured
stopping distance, power behavior or hardware success follows from these checks.

## December 1 · terminal evidence survives release failure

A torque-release read failure now still attempts the terminal sidecar row: selected proposal,
no issued goal, terminal state and `TORQUE_RELEASE_UNCONFIRMED`. The release callback remains
unconfirmed. If writing that row also fails, the original release exception retains the writer
error as a note. The tick advances once and no later goal is sent. The feed keeps an interrupted
selection; the strict full-slot reader rejects claims of complete replay for that interruption.
The chunk ancestry remains available, and an unwritable sidecar is not reported as persisted.
Two failing regressions now pass; 186 selected provenance, guard, lifecycle, readback and
evaluation checks passed on fake devices.

## December 1 · portable execution replay

Evaluation bundles now retain a separately versioned execution group for every scheduled
Stage A and A/A slot. It copies the exact attempt, armed packet, launcher and observed worker
artifacts, binds their index to sealed steps, and independently checks role/slot/session
identity, membership, source digests, transition chains, cleanup rows and chunk/sidecar replay.
Legacy and unavailable receipts are explicit. Standalone exports preserve interrupted attempts
before grading; incomplete streams remain a verification refusal rather than a completed slot.
The copy is prepared before the new bundle is created, so a failed preparation leaves no
partially created evaluation bundle. Existing grading schemas and outcomes are unchanged.

All 102 combined execution, producer and evaluation tests passed. A mixed 70-slot fixture kept
its PROVEN grading verdict. After deleting the original session and launcher directories, the
independent reader reconstructed the bound slot's three policy ticks and reported zero rows
for its empty cleanup file. It did not infer physical PARK or torque release from that file.
The protocol documents the export and offline verification commands and their evidence limits.

## December 1 · custody review closure

Independent review reproduced a canonical-parent alias mismatch that made genuine macOS
sidecars appear unavailable, minimal cleanup rows with no observation evidence, contradictory
resolved/reserved attempt outcomes and conflicting armed scope. Twenty new cases failed before
the fix. Capture now matches a canonical trusted parent and actual file identity while retaining
member fencing. The reader checks a real ordered read/result for nonempty cleanup, typed current
attempt outcomes and matching IC, checkpoint and human scope. Legacy and unresolved captures
remain explicit. All 84 selected custody, lifecycle and timeout checks passed; genuine timeout
companions count once, and valid RETURNED attempts without a launcher record remain supported.

## December 1 · current MCU startup and bounded ARM exchange

A tagged historical armed reply is no longer sufficient when a later cut or malformed report
has already been received. Startup also reads one atomic current contact/relay snapshot and
requires a closed contact and armed/running relay. A valid ARMED-to-RUNNING transition remains
accepted. The operator ARM command sends once and reports an unconfirmed exchange for a bad,
truncated or absent reply. It uses the existing HOLD bound as the serial deadline; each read
uses only the remaining monotonic budget, and the caller's original timeout is restored even
on exceptions. No new physical threshold or firmware change was introduced. The 66 selected
MCU, CLI, board, firmware and release tests passed on fake serial transport.

## December 1 · capture fault unwinding before image waits

The cached native recording loop's error decorator can stop and join image workers before
propagating a capture exception. Kedalion now passes an explicit frame sink exposing only FPS,
feature declarations and add_frame; the host retains dataset/writer finalization authority.
An installed LeRobot 0.6.1 positive-control test reproduced the original early writer stop and
verified that the same stock loop through the sink preserves the original failure without that
stop. Terminal HOLD also leaves the episode loop immediately: buffer discard and raw-attempt
marking occur only after confirmed shutdown. Ordinary rerecords retain their existing in-loop
behavior. After a confirmed aggregate disconnect failure, remaining live follower ports and
cameras close without another motor write; rollout rechecks affirmative release/cut evidence.

Seventy-eight focused core cases passed, with one optional native skip; the native regression
passed separately against the cached dependency (13.25 s). No physical device, firmware,
threshold or evidence-schema change was involved.


The refreshed native CPU smoke file passed all 18 cases after fixture creation moved into the
adapter layer. The original run-04 bytes and manifest remain unchanged. A separate supplemental
receipt records the test log and source-file digests. The first native capture's historical
README remains part of its original manifest; current documentation uses “50 action positions
in one forward call” to distinguish horizon length from serial decoder iterations.

Remaining reviewed limitations: if a read failure already finalized the pending sidecar row,
a later terminal release failure can leave its detailed terminal cause only in transition
and interrupted-selection records; grading still sees READ_FAIL/nonzero outcome. Startup
exceptions while constructing a pre-connect cage/dataset can also leave pre-connect resources
without explicit closure. Neither case is represented as a completed physical session. Native
wall-clock load, physical stop behavior, online fresh-stamped freeze detection and owner
storage/restore evidence remain separate work.

## December 1 · pre-connect ownership, terminal evidence and native deadlines

Rollout and recording now unwind acquired resources on failures before follower connection,
including a returned dataset, policy worker, sidecar, MCU and a partial leader connection.
The owned MCU port bounds writes, attempts STOP and releases its blocked reader. A separate
STOP operation lets the commissioning program observe its tagged acknowledgement before close.
The original failure retains later cleanup diagnostics. Entry point regressions exercise these
paths with fake devices. A pseudoterminal check also exercised the installed serial library.

A failed rollout read remains durable when terminal release also raises. A companion record
identifies its parent, carries the release failure, selection and terminal state, and records
the absence of a goal write. The launcher counts one control period. A transition-bound study
checks the terminal state and time through the end of the callback. The strict chunk reader
rejects a claim of completed coverage for the interrupted slot.

The [wall-clock timing protocol](../protocols/native-load-deadlines.md) preceded collection.
Eight cells exercised fresh CPU and MPS children with generated full-resolution input, and
four used native recording. All 80 requests returned by the chunk budget. Across the eight
cells there were zero missed absolute caller deadlines in 960 ticks. Each of the four recorded
episodes had 120 Parquet rows and 120 AV1 frames per camera. A second test of the installed
stock teleoperation loop produced 140 and 138 frames in two five-second write conditions.
The corresponding discard controls produced 142 and 141. The current project state records
the distinction between iteration work, absolute lag, writer completion and deferred encoding.

The final startup change acquires the dataset before starting its native writer pool.
An installed-library regression interrupted the second worker immediately before and
after native thread start. The dataset finalized and the workers terminated in both
cases. A third native test wrote and decoded the source PNG, saved the episode and
joined all twelve workers. The initial capture remained intact and both experiments
were repeated on `1f28f78`. The stock writer episodes each collected 139 of 150 nominal
frames. All 80 ACT chunks returned by their budget in the repeated CPU/MPS experiment.
See the current state and native timing protocol for per-condition results.

## December 1 · reviewer follow-up on replay, shutdown and pacing

The portable reader distinguishes a verified prefix and a terminal interruption from a
complete slot. The failed-read companion joins the queue proposal and observed no-write
disposition. A newly retained worker horizon binds the later callback to its transition
chain. The launcher admits transition data using the receipt status and digest. It
excludes preexisting and unavailable sources, and rejects contradictions in observed bytes. Historical receipts with a matching state and short coverage retain
their replayed prefix and an explicit coverage limitation. A newly observed successful
callback can record a confirmation; absence of the companion leaves the result unobserved.

The controller attempts to close rollout evidence on unconfirmed exit.
Worker joins and readiness have finite waiting bounds. Heartbeat STOP is withheld if the
heartbeat worker has not stopped. Bounded software waits and a retained shutdown outcome
support diagnosis; physical response and driver latency require independent observations.
Native regressions cover failure before and after image-worker start at four positions plus
a complete software recording and subprocess exit.

The recorder timing protocol was committed and pinned before capture. The test runs the
installed stock loop with matched input and changes the pacing anchor in test processes.
The primary grid episodes met 7,200 of 7,200 start and submission opportunities and returned
10,800 of 10,800 PNG writes by their deadlines. All eight stock cases are retained, with
only two meeting the baseline drift criterion. The fixed-grid result is a basis for a
repeat under the original drift condition. See the pacing protocol and current state.

## December 4 · preserve saved data and verify controlled pacing

On unconfirmed exit, the existing file-only path closes data writers and saved metadata
without saving pending frames or flushing deferred encodes. Installed LeRobot reopens
the committed image and AV1 data. Three fake-device self-test paths attempt
their cleanup even when policy teardown raises. A bounded worker wait and a readable file
are separate evidence from a physical stop.

Portable replay handles a good observation followed by release failure and retains the
valid prefix when a terminal write raises, including a surviving complete line. A lost
terminal write leaves the final goal outcome unknown. Refill sender evidence survives an
observation failure. Declared timing contradictions name the slot. Invalid post-attempt
evidence leaves a typed consumed attempt and a diagnostic export. The portable verifier
checks the staged bytes before the bundle becomes available at its local destination.

The original 32-episode pacing decision remains in its protocol. Its frozen clock replay
reproduced every observed start under each episode's own rule. The new 12-episode
comparison separately qualifies natural and forced task timer states and compares
ordinary and time-constraint grids with writing. Both missed at least one defined component
criterion. [Controlled recorder protocol and results](../protocols/recorder-controlled-repeat.md)
