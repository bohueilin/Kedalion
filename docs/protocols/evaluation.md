# Evaluation protocol: A/A pilot and Stage A at n = 30 ID (Block 1)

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

Run order and A/A extent (F-06). `eval_cli run` refuses, before arming, a slot whose
predecessors do not all have launcher records, so slots launch once each in the frozen order.
The bundle refuses a launcher record filed under another slot or started before its
predecessor, and G3's post-session gate returns INVALID_EVIDENCE (`rollouts.order`) when episode
start times go backwards or a condition's realized IC sequence differs from its frozen
`schedule`, even if the multiset matches. The spec may carry an optional `aa_schedule`, the
owner's intended A/A IC list (each IC once); when present, an A/A block whose ICs differ from it
is INVALID_EVIDENCE (`aa.schedule`). The software sets no A/A size: the owner writes
`aa_schedule` at preregistration. Specs without it keep their bytes and digests, and for them
only the existing `aa.block_shape` check applies.

Launch binding (Run 8). To get `aa_schedule`, draw an A/A draft plan (one checkpoint listed
twice, the spec's seeds) into a scratch evidence directory as above and copy the alias-a ICs
in printed order. Before arming, `eval_cli run` refuses (`NOT ARMED`) when the stored
`schedule.json` or alias seal differs from the plan's seeded draw (a swapped, truncated or
extended slot list), when the plan's `schedule_seed`/`alias_seed` differ from the spec's
`ic_order_seed`/`alias_seed`, when a single-checkpoint plan's realized IC order differs from the
spec's `schedule` for the plan's `condition`, or when an A/A plan's ICs (once per alias) differ
from `aa_schedule`, if the spec has one. `eval_bundle` applies the same schedule check to both
blocks. What this proves: the Stage A IC order is the frozen one; the A/A block runs exactly the
frozen A/A IC set once per alias, in the seeded draw of the plan's IC list (the A/A bundle order
is checked against the plan, not against the order of `aa_schedule`). Nothing is invented when a
spec has no `aa_schedule`.

Launch attempts (Run 8). Before arming, `eval_cli run` creates
`logs/slot_<order>.attempt.json` exclusively (status `RESERVED`). It records `RETURNED` with the
exit code when the driver returns, or `INTERRUPTED` when the launch raises; the file is never
removed and the bundle's input steps record its SHA-256. A slot with any prior attempt record, including one still
running in another process, refuses with `NOT ARMED ... unresolved prior attempt`. Software
offers no replay: how an interrupted slot is resolved is the owner's decision.

Grade seals (F-06). Before unblinding, each grader runs `eval_cli seal-grades --evidence-dir
<dir> --grader-id <label> --grades <own grades JSONL>` (one row per slot: `order, alias,
success, intervened, fault, timed_out`, plus any other fields). The label is the owner's choice
and need not be a name. The seal is `grades/<label>.json`, written once, and refused after
unblinding. `eval_cli summarize` writes `unblinding.json` before it opens the assignment: its UTC
time and the SHA-256 of each seal present. From Run 8 it first parses the reconciled grades and
checks coverage (each slot once) and seal consistency; a refusal (`NOT UNBLINDED`, exit 2)
writes nothing, so a corrected retry is possible. The new record also binds the reconciled
grades' SHA-256: after unblinding only those exact bytes are accepted. A repeat over identical
inputs and outputs prints `ALREADY SUMMARIZED` and writes nothing; a changed sealed archive or a
re-recorded result refuses. Records without that key were written before Run 8. `uv run python -m kedalion.bringup.grade_seal
--evidence-dir <dir> --grades grades.jsonl` re-checks offline, and `eval_bundle` refuses an
INVALID block. A block is INVALID when a seal is missing from the unblinding record (sealed
later), its bytes differ from the bound digest, it is stamped after the unblinding time, it misses
a slot or alias, or (from Run 8) a reconciled row equals no single sealed grade of its slot on
`alias`, `success`, `intervened`, `fault`, `timed_out` and `duration_s`. A field-wise mixture of
two graders' rows is therefore INVALID, and a row whose `grader` names a sealed grader must equal
that grader's row. Seal rows should carry `duration_s`: a seal without it cannot support a
reconciled duration. A `duration_s` that is not a finite number >= 0 is refused, sealed or not.
Disagreements are not resolved by software; no adjudication record format exists yet. This
shows local file order and digests only. Clocks are self-reported. It does not
show that two labels are two people or that a grader never saw the assignment. One seal is
reported as `solo_fallback`, the design's disclosed solo-lab fallback; its disclosure text and who
grades (D-15) are the owner's. A block with no seals reads as before (`LEGACY_UNSEALED`).

**Hardware: autonomous motion of both followers.** Preconditions checked by `eval_cli run`
(Table 8d): Gate 2 verdict PROVEN or CONDITIONAL for the checkpoint (G3's promotion gate re-run
on the bundle that `kedalion.bringup.promotion_bundle` wrote from the SHADOW session and a separate AUTONOMOUS stub
loop-bench; the packet identity is bound to the plan's checkpoint), a complete HW_SESSION authorization (issued by a human for this session),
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
G5's machine to liveness, packet_error captured by SidecarRobot's readRx wrapper, the deadline
and the e-stop's monitoring contact. SDK GroupSyncRead discards the error byte and LeRobot
checks only the communication result, so the wrapper retains it without extra bus traffic; Status and telemetry are polled at 1 Hz with one retry (Table 2; design 3.5);
every incoming chunk is screened (joint range, cage, clamp saturation) before it is committed,
and a refused chunk holds; the committed chunk keeps playing while the policy computes the next
one, and a policy that falls behind the committed chunk holds after 2 empty ticks; the driver
then ends the slot in HOLD (the grace and FAULT_LATCHED of Table 8e row 7 are what the row-7
self-test checks on the same loop). A slot that ran without the Mach time-constraint policy
exits 3 and its rollout record says so.
The enabling pedal is held for every tick (release latches HOLD). The supervising human holds
the e-stop (S11); nobody is inside 0.55 m of either base (S4). A HOLD shows as both followers
stopping on their last applied target, and the driver ends the slot there. Any HOLD, including a pedal release or a cage hit,
is followed after 60 s by an automatic, cage-unscreened PARK; keep the zone clear or press the e-stop. A slot that runs to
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
   In either block, a success counts only without intervention, timeout or a fault reported
   by the grade, a nonzero launcher exit code or nonempty launcher `hold_flags`.
5. After Stage A is graded, write the EVAL_ROLLOUT bundle from both blocks:
   `uv run python -m kedalion.bringup.eval_bundle --session-id <run-id> --spec
   experiments/<spec>.json --evidence-dir $ARCHIVE/eval/<run-id> --grades grades.jsonl
   --aa-evidence-dir $ARCHIVE/eval/<aa run-id> --aa-grades aa_grades.jsonl --sessions-dir "$ARCHIVE/sessions" --bundle-dir
   $ARCHIVE/eval/<run-id>-bundle` prints G3's post-session verdict and seals the bundle; only
   PROVEN moves the evidence ladder (`uv run kedalion gate post-session <bundle>` re-derives it).

During assembly, each OBSERVED timing report is checked against the original rollout file
under the supplied sessions directory, using the launcher's hardware session id. Preserve
these inputs until assembly completes. In a transported bundle, `verify_bundle_timing`
recomputes the timing report from its retained tick observations. Older cached reports
keep the LEGACY_CACHED label.

Slot timing covers observation start through completion of the goal write. Pacing afterward
falls outside that window. `classes` uses accepted refill requests and telemetry readings.
The additional `arrival` view uses policy deliveries and actual Status or telemetry poll
attempts, including a read that exhausts its retry. A delivery counts even if the chunk is
stale or fails screening. A busy policy can reject a refill attempt while an earlier
request is in flight. The sidecar records both the attempt and whether the link accepted it.
Each view accounts for every tick through its four classes and its unknown-reason counts.
Cleanup and legacy ticks without policy marks stay unknown. A suppressed send has no
end timestamp. These reports do not affect the verdict.

Promotion timing source (D-I): `selftest loop-bench` captures the hold-still stub through
PolicyFeed using AUTONOMOUS registers/caps, the nominal limiter, cage, pedal, cameras and
1 Hz Status/telemetry, with no leader reads. It is a bounded commissioning stub in
TELEOP_RECORD, not permission to run a learned policy before promotion. Handoff step 41
lists its current-session preconditions and commands. The required sealed `--loop-bench`
input supplies AUTONOMOUS_LOOP_BENCH ticks to Gate 2 latency; SHADOW ticks supply
divergence, and SHADOW chunks supply envelope replay and measured chunk turnaround. Each
source keeps its own tick count. Measurements name
`latency_source: AUTONOMOUS_LOOP_BENCH hold-still stub`: refill ticks carry real observation bytes
through the rollout's payload builder, but omit learned-policy inference, motion-dependent
servo/bus load and rollout dataset/video work after Goal_Position writes. Binding checkpoint
identity does not make this a measurement of learned-checkpoint loop latency. D-N adds a
hard SHADOW chunk-turnaround gate (`t_end - t_start`) at Table 5's
`0.5 × n_action_steps / fps` budget (approximately 0.42 s for 25 actions at 30 Hz).
The chunk denominator and over-budget count are separate; every measured chunk must fit.
The promotion claim covers replayed SHADOW envelope/divergence, stub L_loop and observed
SHADOW chunk turnaround.
The promotion bundle binds both execution packets and refuses mismatched configs, USB map,
calibration, task or checkpoint. The bench is ready for the owner, not executed.

## Reconstruct the result after grading

Start with the original block archives and their sealed evaluation bundle. Check A/A order and coverage against Stage A before interpreting comparisons. Record the number of independent grade sets and inspect first-vote agreement alongside the reconciled Task 1 stage counts. [Block chronology](block-chronology.md) · [Grader agreement](grader-agreement.md) · [Task 1 milestones](task1-milestones.md)

For each condition, keep intervention counts with their covered episodes and ticks. Use the raw primary sidecars for measured joint-speed bouts and the selected queue revision for action-chunk seams. Keep the four latency sources and their measurement windows separate when reporting tails. These are offline analyses of retained observations. [Interventions](intervention-report.md) · [Joint motion](trajectory-smoothness.md) · [Chunk seams](chunk-seams.md) · [Latency components](latency-components.md)
