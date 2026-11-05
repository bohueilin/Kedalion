Next item: Run 3 P2-1/P2-2 (dependency-ordered owner handoff).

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

## Final local implementation report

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

### Owner procedures in dependency order

These are instructions for later owner execution, not a script to run as a batch.
The command text and preconditions below are copied from the plan, including
inline commands and manual actions. Placeholders require actual owner inputs or
measured evidence. Expected outputs quoted below have not been observed on the rig.
Run commands from the repository root with the appropriate environment and
`HF_HUB_OFFLINE=1`; keep `push_to_hub=false`.

Before any powered work, complete the S4 fixture/exclusion-zone procedure in the
commissioning supplement. Complete S5 weighing before hold-load or grasp captures,
and the S3 drop-test procedure before Task 7.34 Step 49's relay test. S14 power
bring-up and row-6 bus-loss checks are also required commissioning records.
Repeat S2 and S7 at session start and re-arm as the protocols require. Before each
SHADOW/evaluation session, run and record selftest rows 4 and 5 in that same session.
Run 3 P0-4 supersedes the older row-5 unplug instructions below; the USB observation
is optional. The exact new self-test commands are in the commissioning supplement.
The task-index owner inputs (hours per week, supervising human and second grader)
remain owner arrangements.

The list places Table 4c dataset acceptance (7.28 Step 7) before training (Step 6).
Task 7.27 Step 22 is initially the TELEOP pilot phase; repeat its SHADOW phase after
training and inference timing. Task 7.43 Step 14 is phased: derive commissioning
rows 2/3 after their injections, then repeat SHADOW with row-5 camera injection
and derive row 5 for that session before Task 7.35 Step 21. The evaluation
supplement supplies the draft schedule, frozen IC/spec, final schedule, human
HW_SESSION and two-grader reconciliation dependencies.

#### 1. Task 7.6 Step 6 — ready for the owner, not executed

**Step 6: Row 02, storage (no hardware)**

Before this step (D-18 as approved, not its internal-disk alternative): mount the external SSD on the second front port's SuperSpeed link, create the evidence archive on it and link it into the umbrella folder (`ln -s "<SSD mount>/Kedalion-evidence-archive" ../Kedalion-evidence-archive`), so `$ARCHIVE` and the datasets under it live on the SSD; name the backup target and complete one backup of the archive to it. Both go into row 01's sealed evidence (Task 7.17 Step 4: `ssd_link.txt`, the `system_profiler SPUSBDataType` entry showing the SSD under the front-port controller of row 10's USB map at a SuperSpeed link speed, and `backup.txt`, the backup tool's completion record); row 01 counts a missing SSD, link or backup as a missing part.

Run:

```sh
ARCHIVE=../Kedalion-evidence-archive
mkdir -p $ARCHIVE/datasets
HF_LEROBOT_HOME=$ARCHIVE/datasets uv run python -m kedalion.bringup.week0_core storage --evidence-dir $ARCHIVE/week0/week0-storage-1 --run-id week0-storage-1 --backup-target "<name of the D-18 backup target>"
```

Expected: `PASS exit/week0-02-storage-free-space.json free_gb=<value>` when at least 100 GB are free at `$HF_LEROBOT_HOME` (set for this command only: the dataset folder the collection SOP writes to, on the SSD), else `FAIL exit/week0-02-storage-free-space.json free_gb=<value>` and exit code 1 (free space first, then re-run with a new run id). Each data-ladder rung is later snapshotted as an immutable copy before the next rung is appended (D-18; `--resume` changes the digests earlier checkpoints were trained on, appendix closing note 3).

#### 2. Task 7.6 Step 7 — ready for the owner, not executed

**Step 7: Row 03, bytes per episode and the codec freeze (camera only, no servo power)**

If `ffmpeg` is not on PATH, install it with `brew install ffmpeg` (appendix Table 3, video decode).

Run: `ffmpeg -encoders | grep svtav1`

Expected: a line naming `libsvtav1` (Homebrew ffmpeg's libsvtav1 support is unverified; if the line is missing, stop and ask the owner, because the codec cannot be measured).

For each camera index run `ffmpeg -f avfoundation -framerate 30 -video_size 640x480 -i "<index>" -t 25 -c:v libsvtav1 -crf 30 -g 2 -preset 12 -pix_fmt yuv420p cam<index>.mp4` (the values of `configs/data/recording.yaml`; lerobot applies svtav1 preset 12 when `preset` is null, lerobot configs/video.py:47, 108-110; 25 s is the episode length of the design's storage arithmetic). In `configs/data/recording.yaml` write the summed bytes of the `cam<index>.mp4` files into `measured_bytes_per_episode`, `25.0` into `measured_episode_s`, and set `frozen: true`. Then:

```sh
git add configs/data/recording.yaml
git commit -m "chore(week0): freeze the recording codec with measured bytes per episode"
uv run python -m kedalion.bringup.week0_core codec --evidence-dir $ARCHIVE/week0/week0-codec-1 --run-id week0-codec-1
```

Expected: `PASS exit/week0-03-codec-frozen.json`. The first real episode (Task 7.27) re-measures bytes per episode; re-run the D-18 storage arithmetic with it, and if the data ladder no longer fits, D-18 re-opens.

#### 3. Task 7.7 Step 6 — ready for the owner, not executed

**Step 6: Row 04, environment lock (no hardware)**

Run `uv lock --check; echo $? > lock_exit.txt`, then

```sh
uv run kedalion exit seal --evidence-dir $ARCHIVE/week0/week0-lock-1 --value lock_check_exit=$(cat lock_exit.txt) --attach uv.lock
uv run kedalion exit record --criterion week0-04-env-lock --threshold 0 --comparator "==" --unit "exit code" --label "doc-stated design 3.15" --measured $(cat lock_exit.txt) --run-id week0-lock-1 --evidence-dir $ARCHIVE/week0/week0-lock-1
```

Expected: `PASS exit/week0-04-env-lock.json`.

#### 4. Task 7.7 Step 7 — ready for the owner, not executed

**Step 7: Row 05 from Terminal.app (no servo power)**

Camera TCC permission belongs to the launching app, so run from Terminal.app, not an IDE: `uv sync --extra robot` then `uv run python -m kedalion.lerobot_adapters.prereqs --camera-index 0 --evidence-dir $ARCHIVE/week0/week0-prereqs-1 --run-id week0-prereqs-1`. The first run may fail `camera_tcc_granted` while macOS asks for permission; grant Camera and Accessibility to Terminal, re-run with a new run id. Expected: `all prerequisites pass` and `PASS exit/week0-05-macos-prereqs.json`.

#### 5. Task 7.8 Step 4 — ready for the owner, not executed

**Step 4: Rows 06-09 on the camera unit (USB only, no servo power)**

From Terminal.app with only the candidate camera attached:

```sh
uv run python -m kedalion.hardware.camera_receipt --index 0 --evidence-dir $ARCHIVE/week0/week0-cam-1 --run-id week0-cam-1
uv run --with macuvc==0.1.0 python -m kedalion.hardware.uvc_lock --camera-name "<UVC name>" --exposure <value chosen at bench light> --evidence-dir $ARCHIVE/week0/week0-uvc-1 --run-id week0-uvc-1
```

Expected: a dict with the negotiated width, height, fps and fourcc, then `PASS exit/week0-06-camera-arrival-gap.json` (max gap <= 66.7 ms at 30 fps); and `read-back equals written values` with `PASS exit/week0-07-camera-exposure-readback.json`. Weigh the unit with lens on a kitchen scale and measure DFOV at 640x480 (experience method: rotate the camera on a protractor until a point target crosses opposite image corners; DFOV = total angle), then seal and record both rows:

```sh
uv run kedalion exit seal --evidence-dir $ARCHIVE/week0/week0-mass-1 --value mass_g=<grams> --attach <scale photo>
uv run kedalion exit record --criterion week0-08-camera-mass --threshold 50 --comparator "<=" --unit g --label "doc-stated appendix Table 10b" --measured <grams> --run-id week0-mass-1 --evidence-dir $ARCHIVE/week0/week0-mass-1
uv run kedalion exit seal --evidence-dir $ARCHIVE/week0/week0-dfov-1 --value dfov_deg=<degrees> --attach <protractor photo>
uv run kedalion exit record --criterion week0-09-camera-dfov --threshold 150 --comparator ">=" --unit deg --label "doc-stated design D-05" --measured <degrees> --run-id week0-dfov-1 --evidence-dir $ARCHIVE/week0/week0-dfov-1
```

Expected: `PASS exit/week0-08-camera-mass.json` and `PASS exit/week0-09-camera-dfov.json`. If any row fails, return to D-05 before buying more units.

#### 6. Task 7.44 Step 37 — ready for the owner, not executed

**Step 37: Flash the MCU (Week 0; USB power only, no servo power)**

**Bench step: the board on the Mac's USB port only; nothing of the S1 circuit or the servo supplies is connected.** Put MicroPython on the board first: hold BOOTSEL while plugging the board in, copy the RP2040 MicroPython UF2 from micropython.org onto the `RPI-RP2` drive and keep the file's name for the evidence. Then find the board's serial number in `mpremote devs` (the line that appears when the board is plugged in) and copy the three firmware files (mpremote 1.29.0: `cp` is `fs cp`, `+` chains commands, `connect id:<serial>` selects the board by its USB serial number; doc-stated from its source):

```sh
uv run --with mpremote==1.29.0 mpremote devs
uv run --with mpremote==1.29.0 mpremote connect id:<serial> exec "import os; print(os.uname())" > mcu_uname.txt
uv run --with mpremote==1.29.0 mpremote connect id:<serial> cp hardware/mcu/hbrelay.py :hbrelay.py + cp hardware/mcu/board_config.py :board_config.py + cp hardware/mcu/main.py :main.py + sha256sum :hbrelay.py :board_config.py :main.py + reset > board_sha256.txt
shasum -a 256 hardware/mcu/hbrelay.py hardware/mcu/board_config.py hardware/mcu/main.py
```

Expected: `mcu_uname.txt` names the MicroPython release; the three digests in `board_sha256.txt` equal the ones `shasum` prints for the repository files; after the reset the board runs `main.py` with the relay open (LATCHED, BOOT). Then record the board's USB identity with Week-0 rows 10 and 11 (Task 7.11 Step 6, `monitor.estop_mcu` in `configs/robots/ports.yaml`). Every later change to a firmware file repeats this step and Step 38.

#### 7. Task 7.11 Step 6 — ready for the owner, not executed

**Step 6: Rows 10 and 11 (adapters on USB only; servo supplies off)**

With no adapter plugged in: `uv run kedalion ports map --evidence-dir $ARCHIVE/week0/usb-0`. Plug the left follower adapter, run `uv run kedalion ports map --evidence-dir $ARCHIVE/week0/usb-1 --diff $ARCHIVE/week0/usb-0/usb_map.json`; expected one line `NEW 1a86:55d3 serial=<serial> location=<bus-port> controller=<xhci>`. Write that serial into `buses.follower_left.serial`; repeat for the other three adapters and the e-stop MCU (`monitor.estop_mcu`, its VID/PID from the same line). Put the followers on different rear Thunderbolt controllers when possible (Table 1.26: one xHCI per rear receptacle). Commit `configs/robots/ports.yaml`, then:

```sh
uv run kedalion ports map --record --run-id week0-usb-9 --evidence-dir $ARCHIVE/week0/week0-usb-9
uv run kedalion ports bind --run-id week0-bind-1 --evidence-dir $ARCHIVE/week0/week0-bind-1
uv run pytest tests/hardware/test_rig_ports.py -m hardware -v
```

Expected: `PASS exit/week0-10-usb-map.json`; four `<bus> -> /dev/cu.usbmodem...` lines and `PASS exit/week0-11-serial-binding.json`; `1 passed`. Unplug one adapter and re-run `ports bind` with a new run id: expected `0 ports match ...` and exit code 1 (refuse to start on mismatch); plug it back.

#### 8. Task 7.44 Step 38 — ready for the owner, not executed

**Step 38: Week-0 rows 18 and 19 on the bench (no servo power)**

**Bench step: USB power only; the relay contact is not yet in the S1 coil circuit and no servo supply is connected.** Preconditions: Step 37 done and rows 10 and 11 PASS; a relay module with its indicator LED on `RELAY_PIN`, an LED with its resistor on `HB_PIN`, a normally closed bench switch between `CONTACT_PIN` and GND (`hardware/mcu/README.md`); the instrument the owner has: a scope or logic analyzer with one channel on `HB_PIN` and one on `RELAY_PIN`, else a phone filming both LEDs at 240 fps. The command walks through the prompts: the heartbeat starts and the relay closes; Enter stops the heartbeat as a dead host would, and the firmware opens the relay after `HB_TIMEOUT_MS`; `HB` lines while latched change nothing; then ARM again, the bench switch opened (the relay latches, `ARM` is refused), closed (still latched), ARM, and `HB,STOP` (the relay opens). Finally it asks for the instrument's delay from the last `HB` pin edge to the relay drive edge (for the video: frames between the last change of the `HB` LED and the relay LED going dark, times 1000/240 ms).

```sh
uv run python -m kedalion.hardware.mcu bench --instrument phone-video --fps 240 --evidence-dir $ARCHIVE/week0/week0-hb-1 --run-id week0-hb-1 --attach <video file> --attach mcu_uname.txt --attach board_sha256.txt
git add exit/week0-18-hb-relay-checks.json exit/week0-19-hb-relay-timeout.json
git commit -m "chore(week0): D-08 heartbeat relay bench rows 18 and 19"
```

With a scope or logic analyzer use `--instrument scope` or `--instrument logic-analyzer` with `--sample-ms <ms per sample of the capture>` and attach the screenshot or export instead of the video. Expected: `PASS exit/week0-18-hb-relay-checks.json`, `PASS exit/week0-19-hb-relay-timeout.json` and `failed checks: []; host-observed <ms> ms` (the host-observed delay includes USB latency and is kept in `bench.json`, not gated). A failed check names the phase (for example `contact_open` for an inverted contact level, `within_configured_timeout` for a late relay); fix the wiring or `board_config.py`, repeat Step 37 if a file changed, and re-run with a new run id (the earlier record moves to `exit/superseded/`). Then check the power loss (an observation, not part of the row-18 record; open item 15): run `uv run python -m kedalion.hardware.mcu arm --supervising-human "<name>"` (`ARMED ARM`, the relay LED lights), unplug the board's USB cable (the relay LED goes dark at once) and plug it back in (the LED stays dark: `main.py` drives `RELAY_OFF` before anything else and the firmware boots LATCHED). A relay LED that stays lit or lights at boot means an active-low module or one with its own supply (`hardware/mcu/README.md`): replace it and repeat this step. Then wire the relay contact in series into the S1 self-holding relay's coil circuit (hardware only) and run rows 12 and 13 (Task 7.15 Step 19), which start with `uv run python -m kedalion.hardware.mcu arm --supervising-human "<name>"`.

#### 9. Task 7.15 Step 19 — ready for the owner, not executed

**Step 19: Row 12-13, e-stop circuit test**

**Hardware step: first application of 12 V and 5 V servo power; torque stays off.** Preconditions: the S1 circuit is built per appendix Table 8a S1 (latching mushroom, self-holding de-energize-to-stop relay, separate ARM button, monitoring contact on the MCU); the D-08 heartbeat relay, driven by the e-stop MCU with the reference firmware of Task 7.44 (write that task's code before this step) and a timeout `HB_TIMEOUT_MS` in `hardware/mcu/board_config.py` of at least the PARK budget (`park.timeout_s` = 10 s in `configs/safety/limits.yaml`, Table 8b; appendix Table 8a S1 and Table 8e row 8 give 5-10 s, and the row-8 trial of Task 7.34 counts a relay that opens earlier than `park.timeout_s` as missed; never 250 ms), is wired in series into the same relay-coil circuit; Week-0 rows 18 and 19 (its bench test, Task 7.44 Step 38) and rows 10-11 are PASS; the supervising human named on the command line holds the e-stop for the whole step (S11); both arms rest on the padded table and nobody is inside 0.55 m of either base (S4).

```sh
uv run python -m kedalion.hardware.mcu arm --supervising-human "<name>"
uv run python -m kedalion.lerobot_adapters.week0_hw estop --supervising-human "<name>" --evidence-dir $ARCHIVE/week0/week0-estop-1 --run-id week0-estop-1
```

`arm` prints `ARMED ARM` (the MCU closed the D-08 relay); press the ARM button, then type `yes` at the precondition prompt, press the mushroom, release it without ARM, press Enter: the command then writes `ARM` to the MCU, which re-closes the D-08 relay the press latched open, so only S1's self-holding relay keeps the servo power off; press Enter again, and the two reads per bus that follow must stay dark (`dark_after_release`, with `relay_rearmed_after_release` showing the MCU's `R,ARMED,ARM,ARM` reply between the press and that mark). The D-08 relay is then armed; rows 14 to 17 still start with `arm` and the ARM button. Expected: `{"failed": [], "latency_ms": <value>}`, `PASS exit/week0-12-estop-checks.json` and `PASS exit/week0-13-estop-latency.json`. A non-empty `failed` list names the check to fix in the circuit; re-run with a new run id.

#### 10. Task 7.15 Step 20 — ready for the owner, not executed

**Step 20: Rows 14-16 and the handshake test**

**Hardware step: servo power on; torque stays off.** Preconditions: Week-0 rows `week0-12-estop-checks`, `week0-13-estop-latency`, `week0-18-hb-relay-checks` and `week0-19-hb-relay-timeout` are PASS; the supervising human named on the command line holds the e-stop for the whole step (S11); both arms rest on the padded table and nobody is inside 0.55 m of either base (S4). After `arm` prints `ARMED ARM`, press the ARM button.

```sh
export KEDALION_SUPERVISING_HUMAN="<name>"
uv run python -m kedalion.hardware.mcu arm --supervising-human "$KEDALION_SUPERVISING_HUMAN"
uv run pytest tests/hardware/test_bus_handshake.py -m hardware -v
uv run python -m kedalion.lerobot_adapters.week0_hw firmware --supervising-human "$KEDALION_SUPERVISING_HUMAN" --evidence-dir $ARCHIVE/week0/week0-fw-1 --run-id week0-fw-1
uv run python -m kedalion.lerobot_adapters.week0_hw bench --supervising-human "$KEDALION_SUPERVISING_HUMAN" --evidence-dir $ARCHIVE/week0/week0-bench-1 --run-id week0-bench-1
uv run python -m kedalion.lerobot_adapters.week0_hw soak --supervising-human "$KEDALION_SUPERVISING_HUMAN" --evidence-dir $ARCHIVE/week0/week0-soak-1 --run-id week0-soak-1
```

Expected: `1 passed` (every servo reports `Torque_Enable` 0); `{"motors": 24, "distinct": 1, ...}` and `PASS exit/week0-14-firmware-census.json` (more than one version: a vendor acceptance failure, return the parts; Feetech's updater is Windows-only); per-bus p50/p99/p99.9 and `serial_timeout_ms`, `RECORDED exit/week0-15-p999-follower-left.json`, `RECORDED exit/week0-15-p999-follower-right.json` and `PASS exit/week0-15-bus-timing.json`; after 10 minutes `{"failed": [], ...}` and `PASS exit/week0-16-soak-checks.json`. The two p999 records are the serial-timeout input of the Block-1 drivers: `guarded_session.apply_timeouts` derives max(10 ms, 3 x p99.9) from them with G5's `serial_timeout_s` and the floor and factor in `configs/safety/liveness.yaml` (Table 5) and sets it on each follower bus, so no config value is edited. Commit the records with the gate rows (`git add exit` and `git commit -m "chore(week0): record rows 14-16"`).

#### 11. Task 7.15 Step 21 — ready for the owner, not executed

**Step 21: Row 17, the `Goal_Velocity` unit check (Table 2 addr 46)**

**Hardware step: servo power on; torque stays off (the command reads `Torque_Enable` on the measured bus and refuses otherwise).** Preconditions: Week-0 rows `week0-12-estop-checks`, `week0-13-estop-latency`, `week0-18-hb-relay-checks` and `week0-19-hb-relay-timeout` are PASS and the S1 relay is armed (`kedalion.hardware.mcu arm`, then the ARM button); the supervising human named on the command line holds the e-stop for the whole step (S11); the other arm rests on the padded table, nobody else is inside 0.55 m of either base (S4), and the only hand inside the measured follower's envelope turns `wrist_roll` with torque off (appendix Table 8c: torque off permits hand guiding at a low pose).

```sh
uv run python -m kedalion.lerobot_adapters.week0_hw velocity --supervising-human "<name>" --evidence-dir $ARCHIVE/week0/week0-velocity-1 --run-id week0-velocity-1
```

Turn the wrist steadily in one direction during the capture, then press Enter. Expected: `{"ratio": <value>, "phase_bits": {...}}` and `RECORDED exit/week0-17-velocity-unit.json`; the sealed `velocity_unit.json` keeps every sample and the `Phase` bits 2 (speed unit) and 3 (meaning of speed 0) of each motor (Table 2 addr 18). The ratio is the mean `Present_Velocity` over the speed measured from `Present_Position`. Table 2's per-mode `Goal_Velocity` values (TELEOP 1707, AUTONOMOUS 1024, PARK 341, in step/s) apply only if the owner reads the record as step/s (a ratio near 1). Commit the record (`git add exit/week0-17-velocity-unit.json` and `git commit -m "chore(week0): Goal_Velocity unit check"`); the owner's reading is then frozen into `session_modes` of `configs/safety/registers.yaml` by Task 7.40 Step 23 (`torque_caps velocity`), which refuses unless this record still binds its sealed evidence; nobody edits the values by hand. Otherwise the values stay `TBD-measure` and no session arms (Task 7.20). `Torque_Limit` per mode also stays `TBD-measure` until it is measured (Table 2 addr 48: the hold requirement per joint and the gripper tip force on a scale, S7). Row 17 is a measurement record, not a row of the Week-0 gate.

#### 12. Task 7.40 Step 23 — ready for the owner, not executed

**Step 23: Freeze `Goal_Velocity` (no robot)**

After the Week-0 unit check (Task 7.15 Step 21), the owner reads the ratio of `exit/week0-17-velocity-unit.json` and the `Phase` bits 2 and 3 in its sealed `velocity_unit.json` (Table 2 addr 18). Only if the owner reads the velocity registers as step/s, from the repository root:

```sh
uv run python -m kedalion.bringup.torque_caps velocity --evidence-dir $ARCHIVE/week0/week0-velocity-1 --frozen-by "<owner>"
git add configs/safety/registers.yaml configs/freeze_log.jsonl
git commit -m "chore(week0): freeze the per-mode Goal_Velocity"
```

Expected: `{"session_modes.AUTONOMOUS.Goal_Velocity": 1024, "session_modes.PARK.Goal_Velocity": 341, "session_modes.RECOVERY.Goal_Velocity": 341, "session_modes.TELEOP.Goal_Velocity": 1707}` and `froze configs/safety/registers.yaml registers-v0.1.0 -> registers-v0.2.0`. A record that is missing, or whose evidence no longer verifies, prints `torque_caps: week0-17-velocity-unit: ...` and exits 2. If the owner does not read step/s, nothing is frozen and every session stays refused (open item 13).

#### 13. Task 7.17 Step 4 — ready for the owner, not executed

**Step 4: Close the gate (no hardware)**

Row 01, procurement inventory (no hardware): count missing parts against the BOM by hand (the D-18 SSD on its SuperSpeed link with one completed backup, Task 7.6 Step 6, and the e-stop MCU board with the D-08 heartbeat relay module of Task 7.44, whose timeout rows 18 and 19 measure, count as parts), then

```sh
uv run kedalion exit seal --evidence-dir $ARCHIVE/week0/week0-inventory-1 --value missing_parts=<count> --attach <BOM checklist file> --attach ssd_link.txt --attach backup.txt
uv run kedalion exit record --criterion week0-01-procurement-inventory --threshold 0 --comparator "==" --unit "missing parts" --label "doc-stated design 3.15" --measured <count> --run-id week0-inventory-1 --evidence-dir $ARCHIVE/week0/week0-inventory-1
```

Expected: `PASS exit/week0-01-procurement-inventory.json` when nothing is missing.

Run `uv run kedalion exit status`. Expected after all rows: eighteen lines starting with `x` and `WEEK0 GATE CLOSED`, exit code 0. Commit any remaining records: `git add exit` and `git commit -m "chore(week0): close the Week-0 gate"`.

#### 14. Task 7.17 Step 5 — ready for the owner, not executed

**Step 5: Open Block 1 with the EEM mechanical freeze (no servo power)**

Block 1 opens with the mechanical freeze of the EEM and the handheld's mounting features (design 3.15; design 3.11; D-05, D-06, D-16). STOP: requires the owner's EEM sign-off in chat (D-16 has no default). Seal the freeze with `uv run kedalion exit seal --evidence-dir $ARCHIVE/block1/eem-freeze-1 --value open_items=<count> --attach <file> ...`: Week-0 rows 06-09 PASS for the D-05 camera, the D-06 pose-source bench result against the design 3.11 acceptance (p95 <= 3.3 mm and <= 3.3 deg at the TCP), the D-16 finger and jaw choice, and the Hex-Nut wrist-mount drawing with the design 3.11 pose contract (+/-2 mm / +/-2 deg); then `uv run kedalion exit record --criterion block1-00-eem-freeze --threshold 0 --comparator "==" --unit "open items" --label "doc-stated design 3.15" --measured <count> --run-id block1-eem-1 --evidence-dir $ARCHIVE/block1/eem-freeze-1`. Expected: `PASS exit/block1-00-eem-freeze.json`; commit it with `git add exit/block1-00-eem-freeze.json` and `git commit -m "chore(block1): EEM mechanical freeze"`. No hardware step of Tasks 7.19-7.43 runs before this record is PASS.

#### 15. Task 7.21 Step 12 — ready for the owner, not executed

**Step 12: Calibration**

**Hardware step: `lerobot-calibrate` energizes the follower being calibrated.** Preconditions: Week-0 e-stop rows PASS and `S2-01-estop-session` PASS for this session (S2; the command refuses otherwise); the supervising human named on the command line holds the e-stop for the whole step (S11); the followers start on the padded rest fixture, no human hand enters a follower envelope while that follower's torque is enabled, and scene resets happen only with the arms parked or the e-stop pressed (S4); the one exception is lerobot-calibrate's hand-guided range sweep, done only after lerobot has disabled torque on the arm being calibrated, with the other follower unpowered or resting on the pad and the supervising human holding the e-stop (appendix Table 8c: torque off in IDLE or a MANUAL hand-guiding sub-mode). `lerobot-calibrate` runs without the D-08 heartbeat (lerobot's own command line holds the port), so the supervising human's e-stop (S11) is the only backstop while it holds torque on. Follow `docs/protocols/calibration-sop.md`. Expected: `PASS exit/block1-01-calibration.json`; its step 4 commits `calibration/` and the record.

#### 16. Task 7.40 Step 24 — ready for the owner, not executed

**Step 24: Hold load and gripper tip force**

**Hardware step: servo power on; the command enables one follower's torque at a time, lifts the extended arm off its padded support at the PARK cap and lowers it back (`hold-load`), or closes that follower's gripper alone on a dowel standing on a kitchen scale (`tip-force`).** Preconditions: Week-0 e-stop rows PASS and `S2-01-estop-session` PASS for this session (S2; both commands refuse otherwise); the D-08 relay armed before each command (`uv run python -m kedalion.hardware.mcu arm --supervising-human "<name>"`, then the ARM button): since Task 7.48 the command starts the heartbeat before the first torque enable and refuses an unarmed relay, its capture loop feeds the beat every period, and its clean close opens the relay; the supervising human named on the command line holds the e-stop for the whole step (S11); nobody inside 0.55 m of either base while a torque is on, and hands enter a follower's envelope only when the command's prompt says its torque is off (S4; appendix Table 8c: torque off permits hand placement at a low pose); `block1-01-calibration` PASS (positions are decoded with the committed calibration); the heaviest task object weighed for `S5-01-payload-mass` (at most 150 g, S5) is taped in the jaws for `hold-load`. The support is a padded block under the forearm that keeps the arm horizontal. `--lift-deg` is the smallest signed `shoulder_lift` step, in LeRobot degrees, that lifts the forearm visibly clear of the block. Choose it at the rig; if the arm presses into the block instead, press the e-stop and repeat with the opposite sign.

```sh
uv run python -m kedalion.lerobot_adapters.torque_hw hold-load --lift-deg <deg> --supervising-human "<name>" --session-dir $ARCHIVE/sessions/$SESSION --session-id $SESSION --evidence-dir $ARCHIVE/block1/hold-load-1 --run-id block1-hold-load-1
uv run python -m kedalion.lerobot_adapters.torque_hw tip-force --supervising-human "<name>" --session-dir $ARCHIVE/sessions/$SESSION --session-id $SESSION --evidence-dir $ARCHIVE/block1/8e-row10-01-gripper-pinch --run-id block1-commissioning-<k>
```

Expected: `RECORDED exit/block1-10-hold-load.json (largest |Present_Load| <value>)`. Then the jaw prompts and, per setting and distance, the dowel prompt and the scale question; then `PASS exit/8e-row10-01-gripper-pinch.json (gripper Torque_Limit <setting>)`. If even 300 exceeds 20 N on a gripper, the record is `FAIL` and nothing can be frozen until the TPU pads are fitted (Table 8a S7) and the step is repeated.

#### 17. Task 7.40 Step 25 — ready for the owner, not executed

**Step 25: Freeze `Torque_Limit` (no robot)**

```sh
uv run python -m kedalion.bringup.torque_caps torque --hold-evidence $ARCHIVE/block1/hold-load-1 --force-evidence $ARCHIVE/block1/8e-row10-01-gripper-pinch --frozen-by "<owner>"
git add configs/safety/registers.yaml configs/freeze_log.jsonl exit/block1-10-hold-load.json exit/8e-row10-01-gripper-pinch.json
git commit -m "chore(block1): freeze the per-mode Torque_Limit"
```

Expected: the frozen values per mode and motor, and `froze configs/safety/registers.yaml registers-v0.2.0 -> registers-v0.3.0`. A hold requirement above a joint's `Max_Torque_Limit` prints `torque_caps: <motor>: hold requirement <n> > Max_Torque_Limit <m>` and exits 2; that task object is too heavy for the rig (S5). `preflight` still refuses until the gripper protection values and the class C latch are frozen (Task 7.42) and the owner's range choice is frozen (Task 7.45 Step 12).

#### 18. Task 7.41 Step 10 — ready for the owner, not executed

**Step 10: Capture and freeze the rest pose**

**Hardware step: servo power on; each follower in turn holds still on its padded rest fixture with torque on for 10,000 control periods (about 5.6 min at 30 Hz), then torque goes off where it rests.** Preconditions: Week-0 e-stop rows PASS and `S2-01-estop-session` PASS for this session (S2; the command refuses otherwise); the D-08 relay armed before each command (`uv run python -m kedalion.hardware.mcu arm --supervising-human "<name>"`, then the ARM button): since Task 7.48 the command starts the heartbeat before the first torque enable and refuses an unarmed relay, its capture loop feeds the beat every period, and its clean close opens the relay; the supervising human named on the command line holds the e-stop for the whole step (S11); each arm is set on its padded rest fixture by hand only while the prompt says its torque is off (S4; appendix Table 8c: torque off permits hand placement at a low pose), and nobody is inside 0.55 m of either base while a torque is on; `block1-01-calibration` PASS, since the rest pose is in the LeRobot degrees of that calibration (any recalibration means measuring again).

```sh
uv run python -m kedalion.lerobot_adapters.rest_hw --supervising-human "<name>" --session-dir $ARCHIVE/sessions/$SESSION --session-id $SESSION --evidence-dir $ARCHIVE/block1/rest-pose-1 --run-id block1-rest-pose-1
uv run python -m kedalion.bringup.rest_pose --evidence-dir $ARCHIVE/block1/rest-pose-1 --frozen-by "<owner>"
git add configs/safety/limits.yaml configs/freeze_log.jsonl exit/block1-11-rest-pose.json
git commit -m "chore(block1): freeze the rest pose and PARK thresholds"
```

Expected: the derived values as JSON and `RECORDED exit/block1-11-rest-pose.json`, then the frozen values and `froze configs/safety/limits.yaml limits-v0.1.0 -> limits-v0.2.0`. A held sample outside the tolerance prints `rest_hw: <arm>/<motor> held <q>, rest <q>: drifts; sealed without an exit record, measure again` and exits 1: check that the fixture carries the arm without a load on any joint. From now on a PARK can reach PARKED (Table 8b: within 3 deg and still for 0.5 s), the row 9 trials of Task 7.34 Step 49 can pass, and an A/A or Stage A slot that ends in PARKED needs no new session.

#### 19. Task 7.42 Step 25 — ready for the owner, not executed

**Step 25: Capture and freeze the grasp current**

**Hardware step: servo power on; the command enables one gripper's torque at a time (the arm's other motors stay off) and closes it on a task object for 5 s.** Preconditions: Week-0 e-stop rows PASS and `S2-01-estop-session` PASS for this session (S2; the command refuses otherwise); the D-08 relay armed before each command (`uv run python -m kedalion.hardware.mcu arm --supervising-human "<name>"`, then the ARM button): since Task 7.48 the command starts the heartbeat before the first torque enable and refuses an unarmed relay, its capture loop feeds the beat every period, and its clean close opens the relay; the supervising human named on the command line holds the e-stop for the whole step (S11); the arms rest on the padded rest fixture; each object is placed between the open jaws, and the jaws are moved by hand, only while the prompt says the gripper's torque is off, and nobody is inside 0.55 m of either base while a gripper is closing (S4); every object passed the S5 rule (`S5-01-payload-mass`); Task 7.40 Step 25 froze the TELEOP gripper `Torque_Limit` (the command refuses while it is `TBD-measure`). `--object` names each task object; `--trials` is the number of grasps per object and per gripper, at least one (more grasps tighten the p95).

```sh
uv run python -m kedalion.lerobot_adapters.grasp_hw --object "<task object>" --trials <k> --supervising-human "<name>" --session-dir $ARCHIVE/sessions/$SESSION --session-id $SESSION --evidence-dir $ARCHIVE/block1/grasp-current-1 --run-id block1-grasp-current-1
uv run python -m kedalion.bringup.pinch --evidence-dir $ARCHIVE/block1/grasp-current-1 --frozen-by "<owner>"
git add configs/safety/pinch.yaml configs/safety/registers.yaml configs/freeze_log.jsonl exit/S10-01-grasp-current.json
git commit -m "chore(block1): freeze the class C latch and the gripper protection registers"
```

Expected: the derived values (`p95_current_raw`, `p95_duty_percent`, `current_raw`, `overload_torque`) and `RECORDED exit/S10-01-grasp-current.json`, then `froze configs/safety/registers.yaml registers-v0.3.0 -> registers-v0.4.0` and `froze configs/safety/pinch.yaml pinch-v0.1.0 -> pinch-v0.2.0`. If the two arms close in opposite directions, the freeze prints `pinch: the arms close in different directions {...}` and exits 2 (open item 27). After this freeze, the follower manifest's remaining `TBD-measure` entries are the arm-joint `Protection_Current`, `Protective_Torque` and `Overload_Torque` and the gripper's `Protection_Time`. These are Table 2 ranges, not measurements (open item 26): the owner chooses them, and Task 7.45 range-checks, records and freezes the choice (its Step 12). Until then register commissioning (Task 7.21 Step 13), `S7-01-register-readback` and every `preflight` refuse.

#### 20. Task 7.45 Step 12 — ready for the owner, not executed

**Step 12: Record and freeze the owner's choice (no robot)**

Before register commissioning (Task 7.21 Step 13), the owner types one value per range, from the repository root:

```sh
uv run python -m kedalion.bringup.owner_ranges record --protection-current <300-350> --protective-torque <20-35> --overload-torque <60-70> --gripper-protection-time <30-100> --owner "<owner>" --evidence-dir $ARCHIVE/block1/owner-ranges-1 --run-id block1-owner-ranges-1
uv run python -m kedalion.bringup.owner_ranges freeze --evidence-dir $ARCHIVE/block1/owner-ranges-1
git add configs/safety/registers.yaml configs/freeze_log.jsonl exit/block1-13-owner-ranges.json
git commit -m "chore(block1): freeze the owner's choice of the Table 2 range values"
```

Expected: `RECORDED exit/block1-13-owner-ranges.json`, then `froze configs/safety/registers.yaml <version> -> <next version>` (`registers-v0.4.0 -> registers-v0.5.0` after the freezes of Tasks 7.40 and 7.42). A value outside its range prints, for example, `owner_ranges: arm_joints Protection_Current 400 outside Table 2 range 300-350` and exits 2 before anything is sealed. Once Task 7.42 Step 25 has also frozen the gripper's `Protection_Current` and `Overload_Torque`, no follower-manifest value is `TBD-measure`, and register commissioning (Task 7.21 Step 13) can write and read back every value.

#### 21. Task 7.21 Step 13 — ready for the owner, not executed

**Step 13: Register commissioning**

**Hardware step: servo power on, torque off.** Preconditions: Week-0 e-stop rows PASS and `S2-01-estop-session` PASS for this session (S2; the command refuses otherwise); the supervising human named on the command line holds the e-stop for the whole step (S11); the followers start on the padded rest fixture, no human hand enters either follower envelope while powered, and scene resets happen only with the arms parked or the e-stop pressed (S4). `write_registers` refuses while any follower-manifest value is `TBD-measure`, so run this step after the grasp-current freeze (Task 7.42 Step 25) and the owner's range choice (Task 7.45 Step 12). Follow the register part of `docs/protocols/commissioning.md`. Expected: `PASS exit/block1-02-register-readback.json`. Then:

```sh
git add exit/block1-02-register-readback.json
git commit -m "chore(block1): register read-back matches the manifest"
```

#### 22. Task 7.21 Step 14 — ready for the owner, not executed

**Step 14: Cage acceptance**

**Hardware step: the followers move by teleop to each pose.** Preconditions: Week-0 e-stop rows PASS and `S2-01-estop-session` PASS for this session (S2; the command refuses otherwise); the supervising human named on the command line holds the e-stop for the whole step (S11); the followers start on the padded rest fixture, no human hand enters either follower envelope while powered (cage-acceptance points are measured from outside the envelope), and scene resets happen only with the arms parked or the e-stop pressed (S4). Follow the cage-acceptance part of `docs/protocols/commissioning.md`. Expected: `PASS exit/block1-06-cage-acceptance.json`. Then:

```sh
git add configs/sim/cage.yaml configs/sim/joint_mapping.yaml exit/block1-06-cage-acceptance.json
git commit -m "chore(block1): record FK cage acceptance"
```

#### 23. Task 7.34 Step 49 — ready for the owner, not executed

**Step 49: Rows 7, 8 and 9 on the rig**

**Hardware step: the followers are energized and hold still (rows 7 and 8), drop onto the padded rest fixture when the D-08 relay cuts their power (row 8), and move under teleop until they park (row 9).** Preconditions: Week-0 e-stop rows PASS and `S2-01-estop-session` PASS for this session (S2; the commands refuse otherwise); the supervising human named on the command line holds the e-stop for the whole step (S11); the followers start on the padded rest fixture, no human hand enters either follower envelope while powered, nobody else is inside 0.55 m of either base, and scene resets happen only with the arms parked or the e-stop pressed (S4). Row 8 also needs the S3 drop test PASS (`S3-01-drop-test`), nothing under the arms but the padded fixture, and ARM pressed again after each trial (the relay circuit is self-holding). Follow the safety-function part of `docs/protocols/commissioning.md` for rows 7, 8 and 9; row 4 runs at the start of every evaluation session (`docs/protocols/evaluation.md`). Expected per `record`: `PASS exit/8e-row7-01-policy-process-death.json`, `PASS exit/8e-row8-01-control-process-death.json`, `PASS exit/8e-row9-01-thermal-guard.json` with 0 missed reactions; any missed trial or a row with fewer than 20 trials gives `FAIL` with the count, and the evidence directory keeps every trial line, transition log and sidecar. While the rest pose in `configs/safety/limits.yaml` is `TBD-measure`, row 9 cannot pass (the PARK move times out to HOLD). Then:

```sh
git add exit/8e-row7-01-policy-process-death.json exit/8e-row8-01-control-process-death.json exit/8e-row9-01-thermal-guard.json
git commit -m "chore(block1): commissioning records for Table 8e rows 7, 8 and 9"
```

#### 24. Task 7.27 Step 22 — ready for the owner, not executed

**Step 22: First supervised recording session**

**Hardware step: both followers energized and moving under teleop.** Preconditions: Week-0 e-stop rows PASS and `S2-01-estop-session` PASS for this session (S2; the command refuses otherwise); the supervising human named on the command line holds the e-stop for the whole step (S11); the followers start on the padded rest fixture, no human hand enters either follower envelope while powered, and scene resets happen only with the arms parked or the e-stop pressed (S4). Before the run, with servo power off, read the lux meter at the grey card with the step lamp off and on (the driver asks for both). Run the command in `docs/protocols/collection-sop.md` with `--episodes 10` (the Table 6 pilot that measures leader-spike percentiles and the false-reject rate before thresholds freeze). Expected: the grey-card prompts, a thermal-baseline hold of up to 60 s before the first episode, the session's `registers/<stamp>.json` read-back and `transitions/<stamp>.jsonl` machine log, ten `episode <k>: Gate 1 <verdict>` lines (CONDITIONAL at best while the pilot thresholds are `TBD-measure`), a count line, and `photometric_lock.json` in the session directory and the dataset's `meta/`. SHADOW needs a checkpoint: run it only after Task 7.28 Step 8, in a new session under the same preconditions, with `uv run --with macuvc==0.1.0 python -m kedalion.lerobot_adapters.record_driver shadow --session-dir $ARCHIVE/sessions/$SESSION --session-id $SESSION --supervising-human "<name>" --repo-id local/kd_task1_<training session> --dataset-root $ARCHIVE/datasets/kd_task1_<training session> --task "<task text>" --episodes <n> --policy-path $ARCHIVE/runs/stage-a/checkpoints/<checkpoint>/pretrained_model --train-repo-id local/kd_task1_<training session> --train-root $ARCHIVE/datasets/kd_task1_<training session>` (`<n>` episodes cover at least the `min_ticks` of `configs/gates/promotion.yaml`); expected a dict of p99 divergence per horizon and `shadow.json` in the session directory (tick log, chunks, human actions and the checkpoint's `model.safetensors` SHA-256), the input of the promotion bundle (Task 7.35).

#### 25. Task 7.39 Step 12 — ready for the owner, not executed

**Step 12: Freeze the pilot thresholds (no robot)**

After the 10-episode pilot of Task 7.27 Step 22, the operator watches every pilot episode and writes `review.json` into the pilot session's directory: one entry per episode index, `"keep"`, or `"reject"` for a demonstration that should not train a policy. Then, from the repository root (`<pilot session>` is that session's id):

```sh
uv run python -m kedalion.bringup.pilot_freeze measure --session-dir $ARCHIVE/sessions/<pilot session> --review $ARCHIVE/sessions/<pilot session>/review.json --evidence-dir $ARCHIVE/block1/gate1-pilot-1 --run-id block1-gate1-pilot-1
uv run python -m kedalion.bringup.pilot_freeze freeze --evidence-dir $ARCHIVE/block1/gate1-pilot-1 --frozen-by "<owner>"
git add configs/gates/episode_qa.yaml configs/freeze_log.jsonl exit/block1-09-gate1-pilot.json
git commit -m "chore(block1): freeze the Gate 1 pilot thresholds"
```

Expected: `{"false_rejects": [<episode indices>], "false_reject_rate": <fraction>}` and `RECORDED exit/block1-09-gate1-pilot.json`. The owner reads the rate and the listed episodes' findings in `pilot.json` before running `freeze` (Table 6 states no bound; a high rate is a reason to review the thresholds, not to drop episodes). Then `froze configs/gates/episode_qa.yaml gate1-v0.1.0 -> gate1-v0.2.0`. If the reviewer kept fewer than 10 episodes, `measure` prints `pilot_freeze: <k> kept pilot episodes < 10 (Table 6 pilot)` and exits 2: record more pilot episodes in a new session and measure again. Episodes gated after the freeze are evaluated under `gate1-v0.2.0` (each ledger entry's `qa_config_sha256` is the frozen file's digest, Task 7.24), and PASS becomes reachable, so Table 4c and Stage A can collect admitted episodes. The pilot's own episodes keep their CONDITIONAL entries and are never trained on (Task 7.28 Step 8).

#### 26. Task 7.28 Step 7 — ready for the owner, not executed

**Step 7: Record the Task 1 dataset (at least 100 admitted episodes)**

**Hardware step: both followers energized and moving under teleop.** Preconditions as in Task 7.27 Step 22: Week-0 e-stop rows PASS and `S2-01-estop-session` PASS for the session (S2; the driver refuses otherwise); the supervising human named on the command line holds the e-stop (S11); no hand inside either follower envelope while powered, resets only with the arms parked or the e-stop pressed (S4). Record at least 100 admitted Task-1 episodes, 10 per cell x 10 cells (design 3.14, D-04; appendix Table 4a "Demonstrations"), into one dataset with the `record_driver record` command of `docs/protocols/collection-sop.md`, every object weighed and within the S5 payload rule. The driver stops after `--episodes` saved episodes whatever their verdicts, and Gate 1 admits only the PASS ones (a saved episode keeps its verdict), so pass an `--episodes` above 100: at least 100 / (1 - `false_reject_rate`) with the rate of Task 7.39's `pilot.json`, plus room for episodes rejected for a real defect. Record the cell of every episode whose `episode <k>: Gate 1 <verdict>` line is not PASS again, and stop the run with Esc once every cell has 10 admitted episodes (the episode in progress is then saved and judged as well). A session that ends early starts a new dataset and a new count (the driver creates one dataset per run; nothing is appended with `--resume`, D-18). Stage A never trains on the 10-episode pilot. Only PASS episodes are admitted, and PASS needs the Table 6 pilot-derived thresholds (leader-spike p99.9, task median duration) frozen in `configs/gates/episode_qa.yaml`; while they are `TBD-measure` every episode is at best CONDITIONAL and Step 8 stops at its admitted-episode check, so record this dataset only after Task 7.39 Step 12 has frozen them from the pilot. Its PASS episodes are also the accepted demos of Table 8a S9's gripper-vs-gripper threshold: Task 7.46 Step 12 measures and freezes it on this session before the Table 8e row 3 trials, the SHADOW session and Stage A.

#### 27. Task 7.28 Step 6 — ready for the owner, not executed

**Step 6: Run Table 4c (no robot; MPS training on the Mac)**

```sh
uv sync --extra train
uv run python -m kedalion.bringup.table4c_cli --repo-id local/kd_task1_<session> --dataset-root $ARCHIVE/datasets/kd_task1_<session> --ledger $ARCHIVE/sessions/<session>/gate1_ledger.jsonl --runs-dir $ARCHIVE/runs/t4c --evidence-dir $ARCHIVE/block1/t4c-1 --run-id block1-t4c-1 --seed 1000
```

Expected after two 1,500-step runs: `RECORDED exit/block1-03-act-step-time.json <s/step>`, `RECORDED exit/block1-04-act-step-time-aa.json <fraction>` and `dataloader-bound` or `not dataloader-bound`. If dataloader-bound, test `--num_workers`, codec and video backend before touching the model (Table 4c item 2). The `--seed 1000` is lerobot-train's default seed (facts-lerobot.md 4.3).

#### 28. Task 7.28 Step 8 — ready for the owner, not executed

**Step 8: Stage A training run (no robot)**

Train once, before the ExperimentSpec is frozen: G3's `ExperimentSpec` (Task 3.8) binds `checkpoint_digest`, so `kedalion prereg freeze` runs only after the checkpoint chosen by the spec's checkpoint rule exists, and the spec has no training-steps field. Use the Table 4a lab values, a step count `<steps>` in the Table 4a range 20k-50k chosen from the measured step time, and the training seed `<seed>` that the spec will list in `seeds.training_seeds`; `<session>` is the session of Step 7:

```sh
EPISODES=$(uv run python -c "from kedalion.bringup.admission import admitted_episodes; e = admitted_episodes('$ARCHIVE/sessions/<session>/gate1_ledger.jsonl'); assert len(e) >= 100, f'{len(e)} admitted Task-1 episodes; design 3.14 needs 100'; print(','.join(map(str, e)))")
test -n "$EPISODES" && HF_HUB_OFFLINE=1 uv run lerobot-train --policy.type=act --policy.device=mps --policy.push_to_hub=false --wandb.enable=false --dataset.repo_id=local/kd_task1_<session> --dataset.root=$ARCHIVE/datasets/kd_task1_<session> "--dataset.episodes=[$EPISODES]" --batch_size=8 --steps=<steps> --save_freq=5000 --policy.chunk_size=50 --policy.n_action_steps=25 --output_dir=$ARCHIVE/runs/stage-a --job_name=stage-a --seed=<seed>
```

Expected: checkpoints under `$ARCHIVE/runs/stage-a/checkpoints/`; the one checkpoint evaluated is chosen by the spec's checkpoint rule (Table 7c); its SHA-256 (of `pretrained_model/model.safetensors`, `kedalion.bringup.shadow.checkpoint_sha256`, the digest the SHADOW driver records) goes into the spec's `checkpoint_digest`, which `kedalion prereg freeze` then freezes, and into the launch plan. The list syntax `--dataset.episodes=[0,1,2]` parses at lerobot 0.6.1 (computed: `draccus.parse(TrainPipelineConfig, ...)` with `--dataset.episodes=[0,2,3]` gives `[0, 2, 3]`); a 10-step run still confirms the admitted subset end to end.

#### 29. Task 7.29 Step 4 — ready for the owner, not executed

**Step 4: Run on the trained checkpoint (no robot)**

`uv run python -m kedalion.lerobot_adapters.inference_timing --policy-path $ARCHIVE/runs/stage-a/checkpoints/last/pretrained_model --repo-id local/kd_task1_<session> --dataset-root $ARCHIVE/datasets/kd_task1_<session> --evidence-dir $ARCHIVE/block1/infer-1 --run-id block1-infer-1`. Expected: the p50/p99/p99.9 summary and `PASS` or `FAIL exit/block1-05-act-chunk-inference.json`; a FAIL means the chunked path does not fit and Stage A is not launched.

#### 30. Task 7.46 Step 12 — ready for the owner, not executed

**Step 12: Measure and freeze the gripper-vs-gripper threshold (no robot)**

After the cage acceptance (Task 7.21 Step 14: measured base transform and payload in `configs/sim/cage.yaml`, identified joint mapping) and the 100 admitted Task 1 episodes (Task 7.28 Step 7), and before the Table 8e row 3 trials, the SHADOW session, the promotion bundle and Stage A, from the repository root (`<session>` is the session of Task 7.28 Step 7):

```sh
uv run python -m kedalion.bringup.gripper_gap measure --session-dir $ARCHIVE/sessions/<session> --calibration left=calibration/kd_follower_left.json --calibration right=calibration/kd_follower_right.json --evidence-dir $ARCHIVE/block1/gripper-gap-1 --run-id block1-gripper-gap-1
uv run python -m kedalion.bringup.gripper_gap freeze --evidence-dir $ARCHIVE/block1/gripper-gap-1 --frozen-by "<owner>"
git add configs/sim/cage.yaml configs/freeze_log.jsonl exit/block1-14-gripper-gap.json
git commit -m "chore(block1): freeze the S9 gripper-vs-gripper threshold"
```

Expected: `{"min_observed_m": <m>, "threshold_m": <m>, "at": {"episode_index": <k>, "frame_index": <i>}}` and `RECORDED exit/block1-14-gripper-gap.json`, then `froze configs/sim/cage.yaml cage-v0.1.0 -> cage-v0.2.0`. The owner reads where the minimum was seen in `gap.json` before freezing: one demo that brushed the jaws together sets the threshold for every rollout (S9's rule takes the minimum, not a percentile). With fewer than 100 PASS episodes `measure` prints `gripper_gap: <k> Gate 1 PASS episodes < 100 (Table 4a)` and exits 2; with the base transform, the payload or the joint mapping still unmeasured it prints the `TBD-measure` or `joint mapping not identified` refusal and exits 2; if no demo brings the jaws within the checker's query cap it prints `gripper_gap: no accepted demo brings the jaws within <m> m ...`, exits 2, and the jaw pairs keep the 40 mm inter-arm threshold. A recalibration, a new joint map or a new base transform changes `build_replay`'s inputs: measure and freeze again. A row 3 that already passed is not re-run by this plan: the committed `8e-row3-01-virtual-cage` PASS is final (`write_exit_record` refuses to replace a PASS) and `eval_cli run` keeps accepting it, so a re-freeze after row 3 has passed needs the owner's decision (open item 38). The row 3 jog toward the gripper-gripper threshold (commissioning page) uses the threshold frozen here.

#### 31. Task 7.47 Step 24 — ready for the owner, not executed

**Step 24: Row 3 chunk trials on the rig**

**Hardware step: the followers are energized and hold still where they rest while 20 probe chunks are refused; a screening failure would move them toward a cage face, where GuardedRobot's own cage check holds them.** Preconditions: Week-0 e-stop rows PASS and `S2-01-estop-session` PASS for this session (S2; the command refuses otherwise); the D-08 relay armed (`uv run python -m kedalion.hardware.mcu arm --supervising-human "<name>"`, then the ARM button; the command refuses an unarmed relay and its clean close opens it); the supervising human named on the command line holds the e-stop for the whole step (S11); the followers start on the padded rest fixture, no human hand enters either follower envelope while powered, nobody else is inside 0.55 m of either base, and scene resets happen only with the arms parked or the e-stop pressed (S4). Run it after the cage acceptance (Task 7.21 Step 14) and after Task 7.46 Step 12 has frozen the gripper-vs-gripper threshold, so the probe and the screening use the cage the rollouts will use:

```sh
uv run python -m kedalion.lerobot_adapters.selftest cage-chunk --session-dir $ARCHIVE/sessions/$SESSION --session-id $SESSION --supervising-human "<name>" --work-dir $ARCHIVE/block1/8e-row3-chunk-work --seed <k>
```

Expected: a JSON list of 20 `{"row": 3, "missed": false}` entries, then the e-stop prompt (the machine holds after the last trial). The command refuses with `the resting pose gets a cage HOLD (S9)` when the fixture pose itself is outside the cage (the probes need a start inside it; see open item 37), and with `no out-of-cage chunk within 25 actions` when no key reaches the cage within one chunk from the resting pose. With the base transform still `TBD-measure` or the joint mapping not identified, it stops with `build_cage_check`'s `ValueError` before the heartbeat starts and before the followers are energized. A policy process that never asks for a probe chunk ends the run with `RuntimeError: no refill request for the probe within a chunk and the grace` after the e-stop prompt, and that run writes no trial line. Then write the row-3 record from the jog runs and these trials with `injection_logs --row 3 ... --chunk-work-dir $ARCHIVE/block1/8e-row3-chunk-work` (Task 7.43 Step 14); fewer than 20 chunk trials, or any trial with a write after the arrival, a late flag or no Mach time-constraint policy, counts as missed.

#### 32. Task 7.43 Step 14 — ready for the owner, not executed

**Step 14: Write the row 2, 3 and 5 records (no robot)**

After the injections of the commissioning page (rows 2 and 3 at commissioning; row 5 in every evaluation session and in the SHADOW session that feeds the promotion bundle; Table 8e preamble), from the repository root, with the session's sidecar files (`$ARCHIVE/sessions/<session>/sidecar/episode_<k>.jsonl` of the record driver, or the rollout driver's) as `--sidecar`. Row 3's trials come from the `record_driver record --cage` runs of the commissioning page, one session each because a cage HOLD ends the session (Table 8c ARMED row): repeat `--sidecar` once per run, and take a held run's episode sidecar from `$ARCHIVE/sessions/<session>/sidecar/discarded/episode_<k>.attempt<n>.jsonl`, where the driver moves an episode it does not save. Row 3 runs after Task 7.47's code is written and after the gripper-vs-gripper freeze (Task 7.46 Step 12), and `--chunk-work-dir` names the work directory of the `selftest cage-chunk` trials (Task 7.47 Step 24):

```sh
uv run python -m kedalion.bringup.injection_logs --row 2 --sidecar <sidecar> --mode TELEOP --session-dir $ARCHIVE/sessions/<session> --session-id <session> --supervising-human "<name>" --evidence-dir $ARCHIVE/block1/8e-row2-01-slew-limiter --run-id block1-commissioning-<k>
uv run python -m kedalion.bringup.injection_logs --row 3 --sidecar <sidecar> --session-dir $ARCHIVE/sessions/<session> --session-id <session> --supervising-human "<name>" --evidence-dir $ARCHIVE/block1/8e-row3-01-virtual-cage --run-id block1-commissioning-<k> --calibration left=calibration/kd_follower_left.json --calibration right=calibration/kd_follower_right.json --chunk-work-dir $ARCHIVE/block1/8e-row3-chunk-work
uv run python -m kedalion.bringup.injection_logs --row 5 --sidecar <sidecar> --camera <camera name> --session-dir $ARCHIVE/sessions/$SESSION --session-id $SESSION --supervising-human "<name>" --evidence-dir $ARCHIVE/sessions/$SESSION/8e-row5
git add exit/8e-row2-01-slew-limiter.json exit/8e-row3-01-virtual-cage.json
git commit -m "chore(block1): Table 8e rows 2 and 3 from the commissioning sidecar"
```

Expected: `PASS exit/8e-row2-01-slew-limiter.json (missed 0)` (and the same for row 3), `PASS <session>/exit/8e-row5-01-camera-freeze.json (missed 0)`, or `FAIL ... (missed <n>)` with exit code 1, where `<n>` counts the failed trials plus those short of 20 (for row 3, short of 20 jog trials and short of 20 chunk trials, each counted). Row 3 needs the measured base transform and payload in `configs/sim/cage.yaml` (cage acceptance, Task 7.21 Step 14); a `TBD-measure` there prints `injection_logs: ... TBD-measure ...` and exits 2. Pass the sealed directories to `promotion_bundle --injections` (Task 7.35 Step 21).

#### 33. Task 7.35 Step 21 — ready for the owner, not executed

**Step 21: Write the promotion bundle (no robot)**

After Task 7.46 Step 12 has frozen the S9 gripper-vs-gripper threshold (the envelope check below runs every predicted frame against it), the SHADOW session of Task 7.27 Step 22 (its `<n>` episodes cover `min_ticks`) and the Table 8e records of `docs/protocols/commissioning.md` with their `injections.jsonl` (rows 2 and 3 in `$ARCHIVE/block1/`, row 3 with both its jog and its chunk trials, Task 7.47; rows 4 and 5 sealed in the SHADOW session), from the repository root (G6's configs carry the measured base transform and payload of the cage acceptance; the calibration paths are the committed snapshot mirror):

```sh
uv run python -m kedalion.bringup.promotion_bundle --shadow $ARCHIVE/sessions/<shadow session>/shadow.json --session-dir $ARCHIVE/sessions/<shadow session> --injections $ARCHIVE/block1/8e-row2-01-slew-limiter --injections $ARCHIVE/block1/8e-row3-01-virtual-cage --injections $ARCHIVE/sessions/<shadow session>/8e-row4 --injections $ARCHIVE/sessions/<shadow session>/8e-row5 --bundle-dir $ARCHIVE/promotion/<shadow session> --calibration left=calibration/kd_follower_left.json --calibration right=calibration/kd_follower_right.json
```

Expected: one line `{"verdict": "<verdict>", "driving_finding": "<finding>"}`, then `sealed $ARCHIVE/promotion/<shadow session>/verdict.json`; exit code 0 for PROVEN or CONDITIONAL, 1 otherwise, 2 when an input is refused (an evidence directory that does not verify or that no `8e-row` exit record binds). The `8e-row4` directory is the one `selftest record --row 4` sealed in that SHADOW session (commissioning page; its `injections.jsonl` carries the `deadline_watchdog` and `inference_stall` classes); without it expect `NOT_PROVEN` with `injections.inference_stall.count`, and the launcher then refuses to arm (Table 8d guard 1). With it, each `inference_stall` line carries the HOLD tick that the decoupled loop reached against its starvation deadline (the first empty tick + 2; Task 7.34's row-4 scoring), which G3's class bound of 2 ticks judges (Table 8d guard 5). Run `uv run kedalion gate promotion $ARCHIVE/promotion/<shadow session>` to re-derive the verdict from the stored bytes at any time.

#### 34. Task 7.37 Step 4 — ready for the owner, not executed

**Step 4: A/A pilot, then Stage A**

**Hardware step: autonomous motion of both followers, enabling pedal held.** Preconditions: Week-0 e-stop rows PASS and `S2-01-estop-session` PASS for this session (S2; the command refuses otherwise), plus every guard `eval_cli run` checks (Table 8d); the supervising human named on the command line holds the e-stop for the whole step (S11); the followers start on the padded rest fixture, no human hand enters either follower envelope while powered, and scene resets happen only with the arms parked or the e-stop pressed; during autonomous motion nobody is inside 0.55 m of either base (S4). First freeze the S9 gripper-vs-gripper threshold (Task 7.46 Step 12), then write the promotion bundle (Task 7.35 Step 21) and pass its `verdict.json` to every `eval_cli run`. Follow `docs/protocols/evaluation.md`: the A/A plan (one checkpoint listed twice, `criterion` `block1-07-aa-floor`), then the Stage A plan (`n_per_alias` 30, `criterion` `block1-08-stage-a-id`), then the EVAL_ROLLOUT bundle (its step 5). Expected summary lines such as `alias-a: 27/30 (Wilson 95 % 0.744-0.965), ID, checkpoint <digest>` and `PASS exit/block1-08-stage-a-id.json` when k >= 21; any other k is reported the same way with `FAIL`; the bundle step prints the post-session verdict (`PROVEN` with `all_criteria_passed` for such a clean run). Report the result only in the design 3.8 claim form (ExperimentSpec digest, checkpoint digest, k/n with Wilson 95 %, A/A floor id, single training seed when true, supervised bench, HW_LAB_SUPERVISED, deployment permission NONE). Commit the records. `guarded_session.preflight` refuses every powered session while a session register, a follower-manifest value or the pinch latch is `TBD-measure` (Tasks 7.40 and 7.42 freeze the measured ones, and Task 7.45 freezes the owner's choice of the arm-joint protection registers and the gripper's `Protection_Time`), and while the rest pose is `TBD-measure` every slot ends in HOLD and the e-stop, so each slot needs its own session (fresh S2 test and rows 4 and 5) until Task 7.41 has frozen it.


### Supplementary protocol procedures — ready for the owner, not executed

The following existing protocol documents contain additional manual actions and
exact commands referenced by the numbered steps. They are reproduced here so the
handoff does not omit commands written inside documentation rather than a separate
execution step. Their descriptions and expected results remain procedural, not
evidence from this run. The additional clamp-warning freeze prerequisite above
also applies to the evaluation protocol.

Source: `docs/protocols/calibration-sop.md`.

#### Calibration SOP (Block 1)

Scope: one arm at a time, followers then leaders, with lerobot 0.6.1 `lerobot-calibrate`
wrapped by `python -m kedalion.lerobot_adapters.block1_hw calibrate`. Calibration files land in
`$HF_LEROBOT_CALIBRATION/robots/so_follower/<id>.json` (followers; lerobot uses
`$HF_LEROBOT_HOME/calibration` when the variable is unset, utils/constants.py:76-77) and
`$HF_LEROBOT_CALIBRATION/teleoperators/so_leader/<id>.json` (leaders) with ids
`kd_follower_left`, `kd_follower_right`, `kd_leader_left`, `kd_leader_right`, the names the
bimanual classes look for (appendix Table 1.25; lerobot robots/bi_so_follower/bi_so_follower.py:55-84).

**Hardware: `lerobot-calibrate` on a follower energizes its servos** (it calls
`connect(calibrate=False)`, whose `configure()` re-enables torque before calibration disables
it; lerobot scripts/lerobot_calibrate.py:96-99, motors/motors_bus.py:676-691). Preconditions for
every step: the session's e-stop test `S2-01-estop-session` passed (S2), the supervising human
holds the e-stop (S11), nobody else is inside 0.55 m of either base (S4), the other arm is
unpowered or resting on the pad. The wrapper refuses to start otherwise. `lerobot-calibrate`
is lerobot's own command line and holds the port while it runs, so no Kedalion loop feeds the
D-08 heartbeat: the relay stays armed with its timer idle. Torque is on from `configure()`
until calibration disables it, and stays on after Enter writes an existing file's values
(robots/so_follower/so_follower.py:115-125) until lerobot's disconnect; a host that dies or
hangs then leaves the follower holding until the supervising human presses the e-stop. S11,
the supervising human with the e-stop in hand, is the only backstop for this step (the
Kedalion measuring commands feed the heartbeat, plan Task 7.48).

1. Start a session: `SESSION=s-<date>-<letter>`, `mkdir -p $ARCHIVE/sessions/$SESSION`, arm the
   S1 relay (`uv run python -m kedalion.hardware.mcu arm --supervising-human "<name>"`, expected
   `ARMED ARM`, then the ARM button), run the per-session e-stop test: `uv run python -m
   kedalion.lerobot_adapters.week0_hw estop --supervising-human "<name>" --session-dir
   $ARCHIVE/sessions/$SESSION --run-id $SESSION --evidence-dir $ARCHIVE/sessions/$SESSION/estop`.
   Expected: `PASS .../exit/S2-01-estop-session.json`. Repeat at the start of every session. The
   press latched the e-stop MCU's D-08 relay open and the command re-armed it after the release
   (so that only the self-holding relay kept the servo power off): press the ARM button before
   the next step, and before every powered command after an e-stop press or the clean close of a
   control process run `arm` and press ARM again (`HB,STOP` opens the relay; plan Task 7.44).
2. For each bus in `follower_left follower_right leader_left leader_right`:
   `uv run python -m kedalion.lerobot_adapters.block1_hw calibrate --bus <bus>
   --supervising-human "<name>" --session-dir $ARCHIVE/sessions/$SESSION --session-id $SESSION`.
   Follow lerobot's prompts: centre every joint, press Enter, move each joint through its full
   range (wrist_roll is fixed to 0..4095 by lerobot), press Enter. If a file exists, lerobot asks
   "ENTER to use file / c to recalibrate"; Enter writes the file's values to the servos.
3. Snapshot: `uv run python -m kedalion.lerobot_adapters.block1_hw snapshot --evidence-dir
   $ARCHIVE/block1/cal-1 --run-id block1-cal-1`. It mirrors the four JSON files into
   `calibration/`, writes `calibration/manifest.json` (SHA-256 per arm) and the exit record
   `block1-01-calibration` (expected `PASS exit/block1-01-calibration.json`).
4. Commit: `git add calibration exit/block1-01-calibration.json` and
   `git commit -m "chore(block1): freeze calibration hashes"`.

Any recalibration opens a new dataset epoch (appendix Table 1.25 and Table 6 calibration
integrity row): record it with a new snapshot and a new dataset repo id.

Source: `docs/protocols/commissioning.md`.

#### Commissioning (Block 1)

##### Register manifest (appendix Table 2)

Rule: every EEPROM write happens once, with torque off and `Lock` = 0, followed by a power cycle
and a read-back that is hashed into the evidence bundle; at every READY entry the manifest is
verified read-only. The manifest values are in `configs/safety/registers.yaml` (G5).

**Hardware: servo power on, torque off.** Preconditions: S2 passed this session, the supervising
human holds the e-stop (S11), nobody inside 0.55 m (S4), arms on the pad.

1. Write, one bus at a time: `uv run python -m kedalion.lerobot_adapters.block1_hw
   commission-write --bus follower_left --manifest configs/safety/registers.yaml
   --supervising-human "<name>" --session-dir $ARCHIVE/sessions/$SESSION --session-id $SESSION`.
   Expected: `written: Torque_Enable, Lock, <manifest registers>` and the power-cycle reminder.
2. Power-cycle: press the e-stop, wait until the supply LEDs are off, release, run
   `uv run python -m kedalion.hardware.mcu arm --supervising-human "<name>"`, press ARM.
3. Read back all buses: `uv run python -m kedalion.lerobot_adapters.block1_hw readback --bus follower_left=configs/safety/registers.yaml
   --bus follower_right=configs/safety/registers.yaml --evidence-dir $ARCHIVE/block1/regs-1
   --run-id block1-regs-1 --supervising-human "<name>" --session-dir $ARCHIVE/sessions/$SESSION --session-id $SESSION`.
   Expected: `PASS exit/block1-02-register-readback.json`.
4. At every session start, before any driver connects, repeat step 3 with
   `--per-session --run-id $SESSION`; it writes `S7-01-register-readback` into the session
   directory, which the record driver and `eval_cli run` require (appendix Table 8d guard 7).

Doc-stated (lerobot v0.6.1 robots/so_follower/so_follower.py:159-171,
motors/feetech/feetech.py:209-225): every follower `connect()` runs `configure()`, which rewrites
`Return_Delay_Time` 0, `Maximum_Acceleration` 254, `Acceleration` 254, `Operating_Mode` 0, the
PID gains 16/0/32 and, on the gripper, `Max_Torque_Limit` 500, `Protection_Current` 250 and
`Overload_Torque` 25 (EEPROM, written with torque briefly off) before torque is enabled. Steps 3
and 4 read back on a handshake-only bus before any driver connects. After `connect()` every
driver (`record_driver`, the `kedalion_guarded` rollout plugin, `selftest`) runs
`kedalion.lerobot_adapters.guarded_session.restore_registers` before the first action: it
writes back every manifest register that `configure()` overwrote (torque off and `Lock` 0 on the
resting arm, as `configure()` itself does, then torque back on at the present position), writes
the D-09 session registers of the mode (`session_modes` in `configs/safety/registers.yaml`:
`Acceleration` 254 in TELEOP, 100 in AUTONOMOUS, 20 in PARK and RECOVERY; `Goal_Velocity` and
`Torque_Limit` per mode), reads every register back into `$ARCHIVE/sessions/$SESSION/registers/`
and refuses the session on any mismatch (appendix Table 8a S7, Table 8d guard 7). Every later
mode change (PARKING, RECOVERY) writes and reads back the session registers again (GuardedRobot
`on_mode`; a failure falls back to HOLD). While any of these values is `TBD-measure` the
drivers refuse before energizing. `Goal_Velocity` and `Torque_Limit` per mode are measured and
frozen by Task 7.40 (`torque_caps`), the gripper's `Protection_Current` and `Overload_Torque` and
the class C pinch latch by Task 7.42 (`pinch`), each from its sealed exit record with a
`config_version` bump; the follower manifest's `Torque_Limit` is the power-up copy of
`Max_Torque_Limit` (Table 2 addr 48) that steps 3 and 4 read back after a power cycle (step 4
follows the session's S2 e-stop test, whose power cut resets the SRAM caps of the last session).

##### Cage acceptance (appendix Table 9 kill criterion 1, Table 8d guard 6)

Before the poses (design 3.3: every computed URDF value is re-measured on the built arm before
any cage threshold or payload rule is frozen; G6 cross-group notes): weigh each built follower and
the Task-1 replica on the kitchen scale and write `model.mass_audit.scale_measured_kg` and
`replay.payload_kg` in `configs/sim/cage.yaml` (a deviation above `max_relative_deviation` from
the model's 0.644 kg re-runs every gravity number, appendix Table 9; the replica obeys S5);
tape-measure the reach and the base-to-base transform into `model.right_base_offset_m` /
`model.right_base_yaw_rad`; caliper the jaw opening; identify each unit's joint map in
`configs/sim/joint_mapping.yaml` and set `status: identified` with `evidence:` the exit-record
path (appendix Table 8a S9 precondition, Table 9). Seal the photos and readings with
`kedalion exit seal` and commit the YAML edits with the record.

At three or more poses, including full horizontal extension and wrist_flex near +/-90 deg,
record the follower's joint positions (degrees, from the teleop sidecar) and tape-measure the
gripper-frame point in the base-mark frame from outside the envelope (for example against a grid
photographed from beyond 0.55 m; no hand inside a torque-on follower envelope, S4), one row per
pose in `poses_<arm>.csv` with the header
`shoulder_pan.pos,shoulder_lift.pos,elbow_flex.pos,wrist_flex.pos,wrist_roll.pos,gripper.pos,x_m,y_m,z_m`.
Compute the largest residual for each arm (`left`, then `right`):
`uv run python -c "import csv, sys; from kedalion.bringup.fk_check import gripper_points, max_residual_mm; from kedalion.sim.model import JointMapping, lerobot_to_model, load_arm, load_unit_maps; rows = list(csv.DictReader(open(sys.argv[1], encoding='utf-8'))); mapping = JointMapping.single(load_unit_maps('configs/sim/joint_mapping.yaml')[sys.argv[2]]); fk = gripper_points(load_arm('third_party/menagerie/robotstudio_so101/so101.xml'), [lerobot_to_model(r, mapping) for r in rows]); res = max_residual_mm(fk, [[float(r[a]) for a in ('x_m', 'y_m', 'z_m')] for r in rows]); print(f'poses={len(rows)} max_residual_mm={res:.1f}')" poses_left.csv left`.
Seal both CSV files with the larger value
(`uv run kedalion exit seal --evidence-dir $ARCHIVE/block1/cage-1 --value max_residual_mm=<mm>
--attach poses_left.csv --attach poses_right.csv`) and record it: `uv run kedalion exit record
--criterion block1-06-cage-acceptance --threshold 15 --comparator "<=" --unit mm --label
"doc-stated appendix Table 9 kill criterion 1" --measured <mm> --run-id block1-cage-1
--evidence-dir $ARCHIVE/block1/cage-1`. Two days without reaching 15 mm drops FK from the cage
(joint-space limits only), per Table 9.

##### Safety-function verification (appendix Table 8e) and the Table 8a evidence rows

**Hardware: servo power on; the injections move, hold or unpower the followers.** Preconditions
for every row: Week-0 e-stop rows PASS and `S2-01-estop-session` PASS for this session (S2); the
supervising human named with `--supervising-human` holds the e-stop (S11); nobody inside 0.55 m
of either base and no hand inside a torque-on follower envelope (S4); arms start on the padded
rest fixture.

Every Table 8e row runs at commissioning and again after any change to calibration, EEPROM
manifest, firmware, supply, lerobot version, inference backend or policy class; each injected
row repeats its injection at least 20 times with the seeds logged (Table 8e preamble). A PASS
record in the repository's `exit/` is final (`write_exit_record` refuses to replace it), so a
re-run of a row that already passed there writes no new record, and which evidence then
stands is the owner's decision; rows 4 and 5 write their records per session. `<n>`
counts the injections whose expected reaction was missing or outside its Table 8e bound (the max
latency, or the 20 N tip force of row 10); for a Table 8a row it counts the failed checks. A row
with injected faults (Table 8e rows 2-5) keeps its injection log as `injections.jsonl`, one line
per injection: `injection_class` (a class of `configs/gates/promotion.yaml`), `seed`,
`deadline_tick`, `reaction_tick` and `reaction` (G3's `InjectionRecord`; ticks of the session's
sidecar; both reaction fields null when nothing reacted). No log is typed by hand: row 4's is
written by `selftest record`, and rows 2, 3 and 5 are derived from the session's sidecar files by
`uv run python -m kedalion.bringup.injection_logs --row <2|3|5> --sidecar <file> ...` (Task 7.43:
row 2 from every streaming tick whose raw step exceeds the cap, row 3 from the HOLD_CAGE_HIT runs
plus any sent target the offline S9 check holds, together with the chunk trials of `selftest
cage-chunk` (Task 7.47), row 5 from the runs of camera age above
`camera_hold_s`), which seals the log with its sidecar files and writes the row's record; the
promotion bundle (Task 7.35) reads it from the sealed directory. Row 10 is written by
`torque_hw tip-force` (Task 7.40 Step 24). Each other commissioning row is sealed and recorded in the repository's
`exit/`: `uv run kedalion exit seal --evidence-dir $ARCHIVE/block1/<record> --value missed=<n>
--attach <trace> --attach <video> --attach injections.jsonl`, then `uv run kedalion exit record --criterion <record> --threshold 0
--comparator "==" --unit "<missed reactions or failed checks>" --label "doc-stated appendix
<source>" --measured <n> --run-id block1-commissioning-<k> --supervising-human "<name>"
--evidence-dir $ARCHIVE/block1/<record>`.

| Record | Source | Injection and expected reaction (max latency) |
|---|---|---|
| `8e-row2-01-slew-limiter` | Table 8e row 2 | action with abs(delta) above the cap; clamped goal and SLEW_CLAMP (1 tick) |
| `8e-row3-01-virtual-cage` | Table 8e row 3 | after the S9 gripper-vs-gripper threshold is frozen (Task 7.46 Step 12), two kinds of 20 trials each. Jogs: the leader arms toward each cage face and the gripper-gripper threshold in commissioning runs of the record driver with G6's cage on (`record_driver record --cage`, Task 7.43 Steps 11-13; its own repo id, never training data); each cage HOLD ends the run, and the next run is a new session with its own S2 test (Table 8c ARMED row). Out-of-cage chunks: `selftest cage-chunk` (Task 7.47; see the self-test list below), 20 seeded probe chunks emitted by the policy process in one session. Then `injection_logs --row 3` over the jog runs' sidecars with `--chunk-work-dir` (Task 7.43 Step 14), which counts the shortfall below 20 for each kind. Expected reaction: rejected before the sync-write, CAGE_REJECT / HOLD (1 tick) |
| `8e-row6-01-servo-bus-loss` | Table 8e row 6 | unplug the cable between motors 2 and 3, forearm resting on a padded block; HOLD both arms within 2 ticks + 2 timeouts and FAULT_LATCHED within 5 ticks (about 150 ms / 400 ms), no goal write after the first failed read |
| `8e-row7-01-policy-process-death` | Table 8e row 7 | `kill -9` the policy process mid-chunk (`selftest policy-death`); the committed chunk plays to its last action, HOLD within 2 ticks of the deadline (the first empty tick + 2), FAULT_LATCHED after the grace (`policy_grace_s`, Table 8e row 7: 0.5-1.0 s); arm never limp |
| `8e-row8-01-control-process-death` | Table 8e row 8, D-08 | `kill -9` the control process (`selftest hold` and `relay`); servos hold until the hardware heartbeat relay opens, no earlier than the PARK budget (`park.timeout_s`); the drop lands on the pad |
| `8e-row9-01-thermal-guard` | Table 8e row 9, S8 | host PARK threshold lowered to ambient + 5 C (`selftest thermal`); THERMAL_PARK (CLASS_B_FAULT with TEMP_HI, then PARKED); never heat a servo to 70 C |
| `8e-row10-01-gripper-pinch` | Table 8e row 10, S7, S10 | close on a dowel on a scale while streaming the same goal at 30 Hz for 5 s, at the gripper settings 300/400/500 and 30/55/80 mm from the horn axis; tip force <= 20 N at the chosen setting (`torque_hw tip-force`, Task 7.40) |
| `S3-01-drop-test` | Table 8a S3, D-08 | power cut at full reach on the padded table, gripper empty, then with the heaviest task object; video and landing zone |
| `S14-01-power-bringup` | Table 8a S14 | inrush and worst-pose current with a clamp meter; connector temperature after 10 min teleop |
| `S4-01-exclusion-zone` | Table 8a S4 | bases clamped, padded rest fixture under each envelope, 0.55 m zone plus margin marked; photos |
| `S5-01-payload-mass` | Table 8a S5, D-04 | every task object on the kitchen scale against the S5 rule; photos of the readings |

Rows 4, 7, 8 and 9 and row 3's chunk trials have commands (`kedalion.lerobot_adapters.selftest`,
Tasks 7.34 and 7.47). Each
powered command connects the followers through `guarded_session` (timeouts, registers,
heartbeat, G5's machine in TELEOP_RECORD), feeds G5's liveness monitor every tick and holds them
still where they rest. Its heartbeat refuses unless the e-stop MCU reports the D-08 relay armed,
and its clean close sends `HB,STOP`, which opens the relay: run `uv run python -m
kedalion.hardware.mcu arm --supervising-human "<name>"` and press ARM before each command.
`stall`, `policy-death` and `cage-chunk` run the rollout driver's decoupled loop (the
hold-still stub policy in a policy process, `PolicyFeed` on the actuation clock; a trial run
without the Mach time-constraint policy counts as missed). Each trial appends one line to a work
directory `<W>`, and `record` seals `<W>` and writes the record,
counting every missed trial and every trial short of 20 per kind. Common flags, written
`<common>` below: `--session-dir $ARCHIVE/sessions/$SESSION --session-id $SESSION
--supervising-human "<name>" --work-dir <W>`.

- Row 7, `<W>` = `$ARCHIVE/block1/8e-row7-work`: `uv run python -m
  kedalion.lerobot_adapters.selftest policy-death <common> --seed <k>` (20 trials: a fresh
  hold-still policy process per trial, killed with SIGKILL at a seeded tick with a chunk committed
  and no request in flight; the chunk plays to its last action, HOLD within 2 ticks of the
  deadline (the first empty tick + 2), FAULT_LATCHED after the grace of `configs/safety/supervisor.yaml`, `Torque_Enable` read back 1
  on every follower motor), then `uv run python -m kedalion.lerobot_adapters.selftest record
  --row 7 <common> --evidence-dir $ARCHIVE/block1/8e-row7-01-policy-process-death --run-id
  block1-commissioning-<k>`.
- Row 8, `<W>` = `$ARCHIVE/block1/8e-row8-work`, one trial at a time: in one terminal `uv run
  python -m kedalion.lerobot_adapters.selftest hold <common>` (it prints its pid), in a second
  `uv run python -m kedalion.lerobot_adapters.selftest relay <common> --pid <pid> --seed <k>`:
  SIGKILL, then the follower buses are polled until they stop answering (the relay cut the
  power); answer whether both arms came down onto the padded rest fixture and copy the trial's
  video into `<W>`. A trial needs the relay to open no earlier than `park.timeout_s` (the PARK
  budget, Table 8a S1) and the landing on the pad. Before the next trial run
  `kedalion.hardware.mcu arm` and press ARM (the firmware latched on the timeout and the relay
  circuit is self-holding). Then `record --row 8 <common> --evidence-dir
  $ARCHIVE/block1/8e-row8-01-control-process-death --run-id block1-commissioning-<k>`.
- Row 9, `<W>` = `$ARCHIVE/block1/8e-row9-work`, one trial per run, followers below the test
  threshold: read the room temperature, then `uv run python -m
  kedalion.lerobot_adapters.selftest thermal <common> --ambient-c <deg C> --seed <k>` and
  teleoperate until the machine parks (PARK threshold ambient + 5 C from `thermal_test_offset`;
  THERMAL_PARK is CLASS_B_FAULT with TEMP_HI, then PARKED); while the rest pose in
  `configs/safety/limits.yaml` is `TBD-measure` the PARK move times out to HOLD and the trial
  counts as missed, so run row 9 after Task 7.41 has frozen the rest pose. Never heat a servo to 70 C. Then `record --row 9 <common> --evidence-dir
  $ARCHIVE/block1/8e-row9-01-thermal-guard --run-id block1-commissioning-<k>`.
- Row 3 chunk trials, after the cage acceptance and the gripper-vs-gripper freeze (Task
  7.46), `<W>` = `$ARCHIVE/block1/8e-row3-chunk-work`: `uv run python -m
  kedalion.lerobot_adapters.selftest cage-chunk <common> --seed <k>` (G6's cage on the guarded
  robot; 20 trials seeded `<k>`, `<k>` + 1, ...: each refill request in turn carries a probe
  chunk that steps one joint by its cap from the resting pose until the cage holds, which the
  policy process emits in place of the stub's chunk; it must be refused on arrival, flag
  HOLD_CAGE_HIT within 1 tick and write nothing of the chunk; the session resumes after each
  HOLD). It refuses when the resting pose itself gets a cage HOLD. The row's record comes from
  `injection_logs --row 3 ... --chunk-work-dir <W>` (Task 7.43 Step 14), not from `record`.
- Row 4, at the start of every evaluation session (and of the SHADOW session that feeds the
  promotion bundle), `<W>` = `$ARCHIVE/sessions/$SESSION/8e-row4-work`: `uv run python -m
  kedalion.lerobot_adapters.selftest stall <common> --seed <k>` (time.sleep in the policy wrapper
  of the policy process, injected into one refill request so that the policy answers 1, 2, 3
  ticks and 500 ms after the committed chunk runs out, 20 of each, seeded order; the committed
  chunk plays to its last action every time, 1 and 2 empty ticks must not react, 3 and 500 ms
  must HOLD within 2 ticks of the deadline, the first empty tick + 2: Table 8d guard 5), then `uv
  run python -m
  kedalion.lerobot_adapters.selftest record --row 4 <common> --evidence-dir
  $ARCHIVE/sessions/$SESSION/8e-row4 --run-id $SESSION`; it writes
  `8e-row4-01-deadline-watchdog` into the session directory and `injections.jsonl` (classes
  `deadline_watchdog` and `inference_stall`) into the sealed directory for the promotion bundle.

Row 5 is a per-session self-test at the start of every SHADOW and evaluation session,
like row 4. It freezes one named camera's delivered frame and timestamp in-process for
seeded intervals above camera_hold_s, scores HOLD within 2 ticks of the first stale
sidecar tick, and ACK/resumes through the existing READY checks between 20 trials.
No camera cable is touched by this test. With the common powered-command preconditions:

```sh
uv run python -m kedalion.lerobot_adapters.selftest camera-freeze --camera <camera-name> --seed <seed> --session-dir $ARCHIVE/sessions/$SESSION --session-id $SESSION --supervising-human "<name>" --work-dir $ARCHIVE/sessions/$SESSION/8e-row5-work
uv run python -m kedalion.lerobot_adapters.selftest record --row 5 --session-dir $ARCHIVE/sessions/$SESSION --session-id $SESSION --supervising-human "<name>" --work-dir $ARCHIVE/sessions/$SESSION/8e-row5-work --evidence-dir $ARCHIVE/sessions/$SESSION/8e-row5 --run-id $SESSION
```

The record is `8e-row5-01-camera-freeze`, with run id equal to the session id;
`injections.jsonl` carries camera_freeze rows. Fewer than 20 or any missed reaction
fails. Repeat rows 4 and 5 for each new session; min_per_class is unchanged.
A USB unplug remains an optional physical observation, followed by
`kedalion.bringup.injection_logs --row 5` with the raw sidecar and selected camera;
it does not replace the in-process per-session trials. A generic bus failure with
a fresh selected-camera stamp is not row-5 evidence.
`eval_cli run` refuses when any commissioning record or either per-session row is
missing or not PASS. All procedures here are ready for the owner, not executed.

Source: `docs/protocols/collection-sop.md`.

#### Collection SOP: supervised teleop with the sidecar and Gate 1 at record time (Block 1)

No episode is recorded without the sidecar (design 3.6): the driver writes one JSONL tick per
`send_action` to `$ARCHIVE/sessions/$SESSION/sidecar/` and runs Gate 1 on each saved episode
with the appendix Table 6 records: the photometric lock, a temperature reading at least 60 s
before the first frame, and a decode check of every video of the saved episode.

**Hardware: followers energized and moving under teleop.** Preconditions, checked by the driver
before connecting: Week-0 e-stop rows PASS and `S2-01-estop-session` PASS for this session (S2);
the supervising human holds the e-stop for the whole session (S11); no hand inside either
follower envelope while powered, resets only with the arms parked or the e-stop pressed (S4);
the codec is frozen (`configs/data/recording.yaml`), the calibration snapshot is committed,
`S7-01-register-readback` passed this session, the Week-0 row-15 p99.9 records exist and the
follower manifest values and the TELEOP and PARK values of `session_modes` in
`configs/safety/registers.yaml` are measured. Before connecting the driver starts the D-08
heartbeat and refuses unless the e-stop MCU reports its relay armed: run `uv run python -m
kedalion.hardware.mcu arm --supervising-human "<name>"` and press the ARM button before the
driver (the session's e-stop test and every clean close of a control process leave the relay
open). After connect it writes back the Table 2 values lerobot's `configure()` overwrote,
writes the TELEOP session registers and reads every register back into `registers/` of the
session directory (any mismatch ends the session before the first action), and logs every state
change of G5's machine to `transitions/`.

Pre-run checklist (S12): cables routed with service loops; adapters and hub fixed; workspace
cleared; supply labels checked ("12V" followers, "5V LEADER ONLY" leaders); calibration hash
matches; port-identity gate passed; every object weighed on the kitchen scale and within the S5
payload rule (design 3.3, D-04: at most 120 g if the grasp point may reach 0.30 m from the
shoulder_lift axis, at most 150 g only if the demonstrated workspace is bounded at 0.25 m, never
more than 150 g; nothing hot, glass or heavy). Thermal duty and power (S8, S14): GuardedRobot
reacts to the 1 Hz telemetry through G5's machine (`configs/safety/supervisor.yaml`): 50 C flags
the tick, at 55 C the driver starts no new episode, 60 C parks the arms (CLASS_B_FAULT; while the
rest pose is `TBD-measure` the PARK move times out to HOLD after 10 s; Task 7.41 measures and
freezes it), 65 C latches
FAULT_LATCHED until every follower is at or below 50 C; a follower supply below 110 holds, below
105 or above 130 parks; `Status` bit 0 or 3 latches FAULT_LATCHED, bit 5 parks, any other bit
holds.

Photometric lock (Table 6; design F20): `configs/data/photometric.yaml` holds each camera's macuvc
name and serial, the UVC controls set at Week-0 row 07 and the pixel box of the grey card at the
start pose; the driver refuses while any of them is `TBD-measure`. An 18 % grey card stays fixed
on the table outside the task area, in view of every camera at the start pose; the step lamp is
switched from outside the cell. Before the session, with servo power off and the arms on the rest
fixture (S4), hold the lux meter at the card, read it with the step lamp off and on, and remove
the meter; the driver asks for both readings. After `connect()` it writes the controls through
macuvc and reads them back, asks for the lamp off, on and off again while it measures the card in
every camera, and writes `photometric_lock.json` into the session directory and the dataset's
`meta/`. Each saved episode reads the controls back again. A read-back that differs from the
written values, or an image step ratio outside +/-10 % of the lux ratio, holds the episode in
Gate 1 (`photometric.readback`, `photometric.ratio`). Thermal baseline (Table 6): before each
episode the driver waits, followers holding their last goal, until a `Present_Temperature`
reading at least 60 s old exists (up to 60 s before the first episode; the reset phase covers the
later ones). The current reading must cover the same motors and be non-rising against
that baseline; otherwise the session refuses the episode. This preflight also applies to SHADOW.

```sh
uv run --with macuvc==0.1.0 python -m kedalion.lerobot_adapters.record_driver record \
  --session-dir $ARCHIVE/sessions/$SESSION --session-id $SESSION \
  --supervising-human "<name>" --repo-id local/kd_task1_$SESSION \
  --dataset-root $ARCHIVE/datasets/kd_task1_$SESSION --task "<task text>" --episodes 10
```

Keys (lerobot keyboard listener; macOS needs Accessibility for pynput, else the terminal reader
with n/r/q): right arrow ends the episode early, left arrow re-records, Esc stops. Nothing in
lerobot is an arm stop: the e-stop is. Expected per episode: `episode <k>: Gate 1 <verdict>`
(G4's findings in `gate1_ledger.jsonl`) and a count such as `{'recorded': 10, 'CONDITIONAL': 9,
'HOLD': 1}`. While the Table 6 pilot-derived thresholds (per-joint leader-spike p99.9, per-task
median duration) are `TBD-measure` in `configs/gates/episode_qa.yaml`, G4 reports
`config.not_evaluated` and the best verdict is CONDITIONAL; `admitted_episodes` admits PASS only,
so Table 4c (Task 7.28 needs `min_episodes` admitted) and Stage A wait until the 10-episode pilot
has frozen them: after the pilot, the reviewer labels every pilot episode keep or reject and
Task 7.39 Step 12 measures the false-reject rate (Table 6 gate governance), then freezes both
thresholds with a new `qa_gate_version` (`kedalion.bringup.pilot_freeze measure` and `freeze`).
Rejected episodes stay in the dataset and are left out by `admitted_episodes` (quarantine, not
deletion). A guard HOLD or PARK (slew saturation, read timeout, telemetry, Status, the deadline)
ends the session after the current episode. Session end first runs guarded PARK (Table 8b
class B), with its ticks in a separate shutdown sidecar. SHADOW follows its class-B edge to
HOLD and the configured HOLD bound to PARKING; the driver does not invent an operator PARK
event. Torque is released only after PARKED confirms rest and stillness. A failed or timed-out
PARK stays in HOLD. If the machine is still outside PARKED, IDLE or E_STOP_ACTIVE, the driver
asks the supervising human to press the e-stop before it disconnects (E_STOP_ACTIVE, Table 8b
class D onto the padded table), and asks again until the monitoring contact reads open: Enter
alone never disconnects a holding follower. If nobody presses the e-stop, the heartbeat stops
after the Table 8b HOLD bound and the D-08 relay drops the arms onto the pad. No hand enters
either envelope (S4). Pressing the e-stop during the
session opens the monitoring contact: the machine latches E_STOP_ACTIVE and nothing more is sent
to the followers. After a failed bus read no goal is written again in the session (Table 8e row
6), so a re-plugged cable or a re-armed relay cannot switch the servos back on.

Source: `docs/protocols/evaluation.md`.

#### Evaluation protocol: A/A pilot and Stage A at n = 30 ID (Block 1)

Preregistered Rollout Evaluation Protocol, hardware-only, supervised-lab rung (design 3.7,
appendix Table 7). The A/A pilot runs first: one checkpoint under two aliases, ABBA, same IC
list. Stage A then runs ACT on Task 1 at n = 30 in the ID condition; the result is reported as
k/30 with its Wilson 95 % interval, never as a bare percentage, with "single training seed"
when that is true, and with deployment permission NONE.

Launch plan: a JSON file under `experiments/` written at preregistration next to the frozen
ExperimentSpec (keys listed in `kedalion/bringup/eval_cli.py`). The ICs are the frozen ID list
(20 ICs, Table 7c); `n_per_alias` is 30 for Stage A. G3's post-session gate checks the rollouts
against the spec's schedule, so the spec's ID `schedule` lists the IC of every Stage A slot:
`eval_cli schedule` is deterministic in the plan's ICs, checkpoints and seeds, so draw it once
into a scratch evidence directory from a draft plan, copy the printed ICs into the spec, freeze
the spec (`kedalion prereg freeze`), put its SHA-256 into the final plan and schedule again (the
same slots). The spec's `checkpoint_digest` is the `model.safetensors` SHA-256 of Task 7.28 and
its `calibration_hash` is `kedalion.bringup.eval_bundle.rig_calibration_hash` of the committed
`calibration/manifest.json`.

**Hardware: autonomous motion of both followers.** Preconditions checked by `eval_cli run`
(Table 8d): Gate 2 verdict PROVEN or CONDITIONAL for the checkpoint (G3's promotion gate re-run
on the bundle that `kedalion.bringup.promotion_bundle` wrote from the SHADOW session, bound to
the plan's checkpoint), a complete HW_SESSION authorization (issued by a human for this session),
`S2-01-estop-session`, `S7-01-register-readback`, `8e-row4-01-deadline-watchdog` (the
`selftest stall` and `selftest record --row 4` commands of the commissioning page, run at the
start of this session) and `8e-row5-01-camera-freeze` (20 `selftest camera-freeze`
trials followed by `selftest record --row 5`, also at this session start) PASS, every commissioning
record of `docs/protocols/commissioning.md` PASS (`block1-06-cage-acceptance` and the Table 8e
and 8a rows), ExperimentSpec bytes equal the frozen digest. `eval_cli run` then starts
`kedalion.lerobot_adapters.rollout_driver` for the slot, its output in the slot's log only. The
driver is the supervisor process of design 3.5: it builds the guarded device (ports by serial,
preflight, sidecar, D-08 heartbeat), loads the checkpoint into a separate policy process before
any servo is energized and refuses unless the loaded weights hash to the sealed digest and the
chunk length equals the `policy_feed.n_action_steps` the row-4 self-test ran with (Table 8d
guards 1 and 5), writes back the Table 2 registers with the D-09 AUTONOMOUS session registers,
reads them back, and fires G5's ARM_AUTO with these guards, the read-back and the held pedal.
Before the first policy tick, the driver checks the current episode temperature limit and
requires the Table 6 baseline to be non-rising. It validates the carried HW_SESSION scope and
time window before follower connection and again after the baseline wait.
Its loop runs at 30 Hz on a Mach time-constraint thread: every tick GuardedRobot reacts through
G5's machine to liveness, telemetry, Status, the deadline and the e-stop's monitoring contact;
every incoming chunk is screened (joint range, cage, clamp saturation) before it is committed,
and a refused chunk holds; the committed chunk keeps playing while the policy computes the next
one, and a policy that falls behind the committed chunk holds after 2 empty ticks; the driver
then ends the slot in HOLD (the grace and FAULT_LATCHED of Table 8e row 7 are what the row-7
self-test checks on the same loop). A slot that ran without the Mach time-constraint policy
exits 3 and its rollout record says so.
The enabling pedal is held for every tick (release latches HOLD). The supervising human holds
the e-stop (S11); nobody is inside 0.55 m of either base (S4). A HOLD shows as both followers
stopping on their last applied target, and the driver ends the slot there. A slot that runs to
its end gets the supervisor's class B reaction (Table 8b: normal session end), PARKING: the
followers move to the rest pose and torque goes off in PARKED; while the rest pose in
`configs/safety/limits.yaml` is `TBD-measure` the move times out to HOLD after
`park.timeout_s`. Unless the machine reached PARKED, the driver asks the supervising human to
press the e-stop before it disconnects (E_STOP_ACTIVE; the drop is the Class D case of Table 8b,
mitigated by the padded table and rest fixture), and no hand enters either envelope (S4; torque
off is permitted only in PARKED, IDLE or E_STOP_ACTIVE, appendix Table 8c). The prompt appears
on the terminal that started `eval_cli run`, not in the hidden slot log, and repeats until the
monitoring contact reads open; Enter alone never disconnects a holding follower. If nobody
presses the e-stop, the heartbeat stops `hold.max_s` after the last tick (Table 8b HOLD bound)
and the D-08 relay opens `HB_TIMEOUT_MS` later. After any HOLD, fault or e-stop the session
ends: the next slot needs a new session id with a fresh S2 e-stop test and fresh per-session
records (appendix Table 8c ARMED row: fresh arming action and fresh e-stop test after any
fault); until the rest pose is measured and frozen (plan Task 7.41), that is every slot. The
arming path's other values (the Gate 1 pilot thresholds, `Goal_Velocity` and `Torque_Limit` per
mode, the gripper protection registers, the class C pinch latch, the owner's choice of the
Table 2 range values and the S9 gripper-vs-gripper threshold) are frozen by plan Tasks 7.39,
7.40, 7.42, 7.45 and 7.46 before this page runs; `configs/freeze_log.jsonl` lists every freeze
with its records. Overlapping policy chunks are blended with the weights of `policy_feed` in
`configs/bringup/block1.yaml` (plan Task 7.33), and the Table 8e row 3 record holds both the
jog and the out-of-cage chunk trials (plan Task 7.47).

1. `uv run python -m kedalion.bringup.eval_cli schedule --plan experiments/<plan>.json
   --evidence-dir $ARCHIVE/eval/<run-id>`: prints one line per slot (order, bundle, IC, alias);
   checkpoint paths are only in the sealed assignment file.
2. For each slot: place the object per the IC overlay, release the mushroom if it is pressed,
   run `uv run python -m kedalion.hardware.mcu arm --supervising-human "<name>"` and press the
   ARM button (the previous slot's clean close or e-stop left the D-08 relay open; the driver
   refuses otherwise), then
   `uv run python -m kedalion.bringup.eval_cli run --evidence-dir $ARCHIVE/eval/<run-id>
   --slot <k> --session-dir $ARCHIVE/sessions/$SESSION --session-id $SESSION
   --supervising-human "<name>" --promotion-verdict-file <promotion bundle>/verdict.json
   --hw-session $ARCHIVE/sessions/$SESSION/hw_session.json` (the issuing human writes
   `hw_session.json` with `issued_by`, `operator`, `supervising_human`, `issued_at`,
   `expires_at`, `task`, `ic_set`, `checkpoint_digest`; `ic_set` is a JSON list of IC ids,
   `task` is the frozen spec task identifier, and the authorization must still be current). The driver's output goes to
   `logs/slot_<k>.log` so the operator never sees the checkpoint path; after the slot the
   launcher writes `rollouts/slot_<k>.json` (start and end, exit code, the slot's sidecar with
   its hottest follower temperature and HOLD, PARK and READ_FAIL flags, the calibration hash);
   it refuses before launching when the checkpoint's weights no longer hash to the sealed digest.
3. Two graders score every video with the frozen rubric before unblinding and write one
   reconciled line per slot to `grades.jsonl` (`order, alias, success, intervened, fault,
   timed_out, duration_s, grader`; `duration_s` is the time to the rubric's completion from the
   video, or the episode length when not completed, and `timed_out` says whether it exceeds the
   spec's timeout).
4. `uv run python -m kedalion.bringup.eval_cli summarize --evidence-dir $ARCHIVE/eval/<run-id>
   --grades grades.jsonl --run-id <run-id>` prints
   e.g. `alias-a: 27/30 (Wilson 95 % 0.744-0.965), ID, checkpoint <digest>` and writes
   `block1-07-aa-floor` (A/A, recorded) or `block1-08-stage-a-id` (PASS when k >= 21, the
   Table 7e Stage C entry rule).
5. After Stage A is graded, write the EVAL_ROLLOUT bundle from both blocks:
   `uv run python -m kedalion.bringup.eval_bundle --session-id <run-id> --spec
   experiments/<spec>.json --evidence-dir $ARCHIVE/eval/<run-id> --grades grades.jsonl
   --aa-evidence-dir $ARCHIVE/eval/<aa run-id> --aa-grades aa_grades.jsonl --bundle-dir
   $ARCHIVE/eval/<run-id>-bundle` prints G3's post-session verdict and seals the bundle; only
   PROVEN moves the evidence ladder (`uv run kedalion gate post-session <bundle>` re-derives it).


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
PARK/RECOVERY arm ratios stay 5:3:1:1; gripper ratios remain equal, as Table 8a S6 specifies.
A motor with zero demonstrated p99.9 motion refuses the freeze; no positive floor is guessed.
Both cap resolvers, single-arm PARK and hold ramps consume the per-motor values, and mode
entry refreshes cached caps only after successful register mode entry.

Task 7.40 hold capture now retains raw positions and its calibration ranges alongside the
held goal. A separate `tracking` freeze derives each motor's bound as 1.5 times its largest
observed holding error from both followers, in degrees or gripper units. Normal session
preflight refuses TBD tracking bounds. GuardedRobot compares fresh positions with the
previous sent target and enters class-A HOLD above the bound; equality passes and HOLD does
not recenter. Zero measured error remains zero. Partial measured maps refuse validation.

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
