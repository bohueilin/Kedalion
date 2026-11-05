Next task: Final verification, correction review and owner report.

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

## Original STOP gates (superseded where stated above)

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
