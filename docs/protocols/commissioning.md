# Commissioning (Block 1)

S6 commissioning motion uses `record_driver record --commissioning` (also enabled by
`--cage`), every in-process self-test, the hold-load lift/lower ramps and tip-force/grasp
closing ramps. The limiter
checks link origins, geometry centres and model sites against 0.25 m/s divided by the
configured loop rate (Table 8a S6). Identify the per-unit joint maps passively after
calibration and before the acceptance payload or other commissioning motion; this does
not require a completed cage acceptance record. The FK bound is on commanded model
keypoints; physical acceptance remains an owner procedure, not executed.

Tracking error remains log-only while its map is TBD-measure: arm-joint events are recorded
without HOLD, and grippers are excluded because the class-C pinch latch governs object contact.
After the reviewer-kept pilot and Task 7.39, freeze tracking from both the sealed Task 7.40 hold
capture and the kept pilot. The bound per arm motor is the maximum of 1.5 times static holding
error, 1.5 times pilot p99.9 previous-goal error and one encoder step (360/4095 degrees,
Table 1.11; decisions D-F/D-L). Zero static error is allowed; static_below_step lists affected
motors and the encoder floor prevents a zero bound. Missing pilot register read-backs refuse.
If any connect in the pilot session reports a register mismatch, end that session and
record the pilot in a new session directory. A sealed mismatch read-back refuses step 32;
do not reuse the directory after fixing the registers. TELEOP
and SHADOW allow the log-only period; AUTONOMOUS requires the measured bound. Ready for the
owner, not executed:

```sh
uv run python -m kedalion.bringup.speed_caps tracking --hold-evidence "$ARCHIVE/block1/hold-load" --pilot-evidence "$ARCHIVE/block1/gate1-pilot" --evidence-dir "$ARCHIVE/tracking-error" --run-id block1-tracking-error-1 --frozen-by "$OPERATOR"
```

**D-G / tracking-profile STOP:** the bound uses TELEOP pilot registers (Acceleration 254),
but is enforced with AUTONOMOUS registers (Acceleration 100), which Table 2 says adds lag.
Unless D-G option (a) is chosen, the owner decides how AUTONOMOUS-profile in-motion error
is sampled before AUTONOMOUS runs; no sampling rule is assumed.

This produces RECORDED `block1-18-tracking-error` and a limits version bump. Task 7.50 then
freezes speed caps; PARK/RECOVERY retain the shipped arm 1.0 degrees/tick and gripper 5 units/tick
(Table 8b/8c). Caps above measured Goal_Velocity or a worst-case PARK duration above its timeout
STOP for owner review, never silent clipping. Run the report-only clamp-warning dry run on the
kept pilot immediately afterward. A capped result is D-G STOP before the admitted dataset:
choose an AUTONOMOUS-envelope collection profile or raise AUTONOMOUS caps/Goal_Velocity toward
TELEOP; neither is implemented. Full Task 7.49 follows the 100 PASS-episode dataset.

## Register manifest (appendix Table 2)

Rule: every EEPROM write happens once, with torque off and `Lock` = 0, followed by a power cycle
and a read-back that is hashed into the evidence bundle; at every READY entry the manifest is
verified read-only. The manifest values are in `configs/safety/registers.yaml` (G5).

The hold-load, tip-force, rest-pose and grasp captures precede lab register commissioning:
their measurements supply values that commissioning needs. They run on the installed factory
or LeRobot-configured protection values, not the final lab manifest (calibration can already
have changed EEPROM). Before each follower's capture, the command reads its EEPROM entries
from `registers.yaml` and prints the differences, including `TBD-measure` expectations, without
refusing on those differences or writing EEPROM. The sealed `factory_registers.json` retains
both followers' raw readings, structured differences, expected values, config version and
config SHA-256. The pre-EEM payload capture records the same diagnostic. A real read failure
still ends the command through its cleanup; this diagnostic does not replace the later
commissioning, power cycle, read-back or READY checks. These procedures remain ready for the
owner, not executed.

**Hardware: servo power on, torque off.** Preconditions: S2 passed this session, the supervising
human holds the e-stop (S11), nobody inside 0.55 m (S4), arms on the pad.

1. Write the follower manifest on `follower_left`, then `follower_right`, using
   `block1_hw commission-write --bus <bus> --manifest configs/safety/registers.yaml`
   with the supervising-human and session arguments below. Freeze the required measured
   values before these EEPROM writes.
2. Commission both leaders, then power-cycle and read all four buses as follows.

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

## Passive joint-map identification and cage acceptance

Appendix Table 9 kill criterion 1 and Table 8d guard 6 require per-unit measured mappings.
After calibration, use `block1_hw joint-map` on each follower with torque off. Measure XYZ
before running the command, then reproduce each pose when prompted for calibrated `.pos`.
Each pose's support must be reproducible; do not measure a free-hand pose and approximate it
later. Keep photographs/marks and the measurement method. No particular jig is prescribed.
Use at least 8 fit + 8 held-out poses (D-Q owner minimum from sim-only trials; pose
content per D-P): three full horizontal extensions at about -30, 0
and +30 degrees pan, wrist_flex near +90 and -90 references, and three other poses with
at least two varying shoulder_lift, elbow_flex and wrist_flex. The held-out poses must also
vary all four fitted joints (including shoulder_pan) and include an extension. Owner-label
the three fitted extensions and at least one held-out extension `extension: true`; the
code never infers extension from distance. Supply all held-out poses as `validation: true`;
they are excluded from fitting. No pair may share a captured posture within one encoder
step on all five arm joints (the jaw is not compared), and the three fitted extension pan
readings must be pairwise different.
Captured wrist-flex values at the named +/- references must be on opposite sides of zero.
Use a method with about 3 mm per-axis error or better; 5 mm does not reliably pass the
reviewed sim-only trials. On refusal, add the listed poses rather than remeasure more precisely.

The roughly 3 mm per-axis figure covers everything between the true gripperframe and the
number in the owner file: reading error, pose-reproduction error between measurement and
capture, and base-datum (origin and axes) transfer error. A datum origin offset shifts every
target equally, and the gate has no check for it. In the owner's sim-only run-6 review
(8 fit + 8 held-out), 3 mm per-axis error at each pose plus a 5 mm origin offset gave
accepted maps up to about 16–17 mm at unseen keypoints; datum rotation error was not
modelled. Establish the datum once per follower, photograph it, and measure every pose from
that same datum.

After capture, `validate_captured_postures` refuses for diversity in three cases only:
(a) one of the four fitted joints reads exactly the same at every held-out pose; (b) no
three fit extensions have pairwise different `shoulder_pan` readings; (c) two captured
postures agree within one encoder step (Table 1.11) on all five arm joints. The jaw is not
compared. None of these checks measures geometric spread. That comes from the planned fit
extensions at about −30°, 0° and +30° pan and from the sign and residual checks. Apart from
the pan check in (b), the code checks only that `extension` labels are booleans and that
there are enough of them (at least three fit, at least one held-out). It never checks that a
labelled pose is a full horizontal extension, so label each pose truthfully.

A sign refusal can happen even when every fit and held-out residual of the best candidate is
within 15 mm. Either of two alternatives triggers it: one whose refitted predictions lie
within 2 × 15 mm of the best candidate's predictions at every fit pose, or one whose held-out
residuals are all within 15 mm. This happens when the poses barely move a joint the refusal
names. Any of the four fitted joints can be named, including `shoulder_pan` when the fit pan
readings differ by only a few encoder steps. Adding only held-out poses does not clear the
first kind, because it depends only on the fit poses. The remedy is to add the listed poses:
fit poses that move the named joints, plus held-out poses that move them too. Held-out poses
must stay at least as many as fit poses, so each added fit pose also needs an added held-out
pose.

A refusal after capture seals the captures and diagnostics and writes no exit record. The
re-run needs a new `--evidence-dir` (the command refuses an existing one) and captures every
pose again. Also give it a new `--run-id` so each attempt can be traced; this is advice only:
the code does not check run-id reuse. Handoff step 16 shows the re-run command.

D-P supersedes D-O. Acceptance validates gripperframe position: every fitted and held-out
residual must be <=15 mm. Refit alternative signs are compared with the best predictions
within 2 x 15 mm on every fit pose; an alternative passing every held-out residual also
refuses. The second-best candidate is reported. The offset_report is informational,
labelled **not a bound** with not_a_bound: true; one-at-a-time arcs do not bound coupled
offset uncertainty. The exit/report label names position-validated fit and held-out counts
(Table 9), with cage keypoints reported. The report includes gripperframe, both jaw tips
and camera mount corners at each held-out pose; only the gripperframe residual is gated.
Measurement-error monotonicity is not a property of this gate: a larger true error can
move a held-out observation toward a biased fit and change FAIL to PASS. The owner
accepted this limitation while retaining D-P; the counterexample is tested. The
monotonicity regression goes from a 15.085336 mm residual (FAIL) to 14.914175 mm (PASS);
it is not a refusal. Diverse held-out
position evidence does not establish a universal accuracy claim at unmeasured poses.

Physical datums come from the pinned `third_party/menagerie/robotstudio_so101/so101.xml`:
`base` and `baseframe` are at (0,0,0), and the shoulder-pan joint/body center is at
(0.0388353,0,0.0624) m in that frame. Establish the physical base axes from the CAD/mounting
orientation; locate that rotation center and subtract this vector to mark the base origin.
The fixed `gripperframe` point is (0.012,-0.000218,-0.098127) m in the gripper body.
It is not the jaw tip: relative to `fixed_jaw_sph_tip1` at (-0.0081,0,-0.101) m it is
(+20.1,-0.218,+2.873) mm along that body's axes. Transfer those axes/datums to the physical
part and measure this point, not an arbitrary fingertip or marker center. These CAD values
locate the model's datum; never copy nominal coordinates as owner-measured pose XYZ.

D-M supplies `wrist_roll_marks_deg` with `neutral` and `positive_90`: read calibrated `.pos`
at the calibration SOP's physical neutral mark and at a marked positive 90-degree roll,
with torque off. Roll sign/offset come only from these observations, never the XYZ fit.
Independently supply `gripper_endpoints_rad.model_rad_at_0` and `.model_rad_at_100` from
measured jaw angles. Model hinge zero is the XML moving_jaw body's q=0 orientation
(pos 0.0202,0.0188,-0.0234 m; quat 1,1,0,0), not calibrated closed jaw. With a protractor
centered on the hinge axis, establish the zero ray in the hinge plane from the CAD fixed-jaw
longitudinal direction, mark the moving-body reference axis, then measure its signed rotation
at calibrated 0 and 100. The body's local negative-Y direction maps to gripper negative-Z
at model zero. Do not substitute XML joint limits or nominal endpoint values.

The owner JSON contains unit (`follower_left` or `follower_right`), frame (`arm_base`), method
(`tape` or `fiducial`), gripper_endpoints_rad, wrist_roll_marks_deg and poses. Each pose has
name, gripper_position_m (three measured numbers), extension (owner-supplied boolean)
and validation (boolean). Required
fitting names are horizontal, wrist_positive_90 and wrist_negative_90; every pose name, fit
or validation, must be distinct. The measurement file is read once and the parsed snapshot is sealed alongside
captured q, reference values, separate fit/validation residuals and the second-best sign
candidate. A per-unit PASS binds this unit, calibration, model and exact frozen mapping;
status-only edits cannot unlock the limiter, cage or gripper-gap producer. Ready for the
owner, not executed.

In the owner's sim-only run-6 review (8 fit + 8 held-out, 3 mm per-axis error), 1/1,395
passing maps (Wilson 95% 0.01–0.40%) exceeded 15 mm at an unseen keypoint, reaching 17.5 mm
at a jaw tip. Step 25 later measures only the gripperframe, at three or more fresh poses per
follower, with the frozen map and no refit. Like this gate, step 25 samples poses: neither
bounds unsampled poses, and neither measures the jaw-tip or camera keypoints. Supervision
stays in force.

Cage acceptance uses **fresh poses with the frozen map and no refit**, as in handoff step 25.
Never reuse joint-map fitting or validation residuals as block1-06 acceptance. Weigh each
built follower and the Task-1 replica; fill model.mass_audit.scale_measured_kg, replay.payload_kg
and measured base transform in configs/sim/cage.yaml. The configured mass-deviation bound
reopens gravity estimates; the replica obeys S5. Measure at least three fresh FK acceptance
poses per arm, export calibrated .pos and measured x_m/y_m/z_m into poses_left.csv and
poses_right.csv. The FK report records the engine used on both fresh pose sets and the
larger residual. Set `MASS_BASE_REPORT` to the mass and base measurement report.

```sh
uv run python -m kedalion.bringup.fk_check --left poses_left.csv --right poses_right.csv > cage_acceptance.json &&
MAX_RESIDUAL_MM=$(uv run python -c "import json; print(json.load(open('cage_acceptance.json'))['max_residual_mm'])") &&
uv run kedalion exit seal --evidence-dir "$ARCHIVE/block1/cage" --value max_residual_mm="$MAX_RESIDUAL_MM" --attach cage_acceptance.json --attach poses_left.csv --attach poses_right.csv --attach configs/sim/cage.yaml --attach configs/sim/joint_mapping.yaml --attach "$MASS_BASE_REPORT" &&
uv run kedalion exit record --criterion block1-06-cage-acceptance --threshold 15 --comparator '<=' --unit mm --label 'doc-stated appendix Table 9 kill criterion 1' --measured "$MAX_RESIDUAL_MM" --run-id block1-cage-1 --evidence-dir "$ARCHIVE/block1/cage"
```

The joint-map producer is torque-off read-only and needs neither a teleop sidecar nor the
limiter it enables. Two days without reaching 15 mm invokes Table 9's owner-reviewed
joint-space-only fallback; do not manufacture an FK PASS or bypass a runtime refusal.

## Safety-function verification (appendix Table 8e) and the Table 8a evidence rows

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
| `8e-row6-01-servo-bus-loss` | Table 8e row 6; ADR-0004 | owner-built inline disconnect in the motor 2–3 lead, operated from outside the 0.55 m zone; physical setup unverified. One trial per session, 20 sessions, forearm supported on the pad; HOLD within 2 ticks + 2 timeouts, FAULT_LATCHED within 5 ticks, zero goal writes after first failed read; use the procedure below |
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

## Row 6: servo/bus loss, one trial per session

Ready for the owner, not executed. The inline motor 2–3 disconnect of
[ADR-0004](../decisions/ADR-0004-row6-injection.md) is owner-built and unverified. Route its
switch/connector outside the 0.55 m zone; support links 3–6 on the padded fixture before
power. No hand enters the powered envelope. With power off, the owner verifies continuity,
lead identity, support and routing and stores photos and a signed verification note.

Repeat for 20 distinct sessions. Complete current-session S2 and S7, name the supervising
human holding the e-stop, establish S4, arm the MCU and press ARM. Use a new work directory:

```sh
uv run python -m kedalion.lerobot_adapters.selftest hold --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION" --supervising-human "$SUPERVISOR" --work-dir "$ARCHIVE/row6/$SESSION"
```

With S14 injection at servo 4, motors 3–6 stay powered and uncommandable after the motor 2–3
data lead opens; the forearm settles only after the e-stop. The appendix phrase
"links 3–6 lose power" is inconsistent with S14. Support the links before power and preserve
the existing no-goal-write requirement after the failed read; do not expect the data break
itself to remove the downstream 12 V supply.

This command holds the supported followers and continues observation after HOLD. The
supervising human operates the external disconnect. In a second terminal, observe the
accepted transitions in the work directory's `transitions_hold_*.jsonl`. Keep the log
through FAULT_LATCHED and a subsequent completed observation tick (needed to bound the
transition's timestamp), then press the e-stop and interrupt the holding process. It
writes no further goals after the first failed bus read; bus loss skips PARK. The
subsequent tick establishes the timestamp interval, not another threshold. A missed
reaction remains a failed trial. Reconnect only with power off and begin a new session.

After all sessions, pair one `--sidecar` with one `--transitions` in matching order,
repeating both arguments for each session, then score offline:

```sh
uv run python -m kedalion.bringup.injection_logs --row 6 --sidecar "$SIDECAR_01" --transitions "$TRANSITIONS_01" --sidecar "$SIDECAR_02" --transitions "$TRANSITIONS_02" --session-dir "$ARCHIVE/row6" --session-id row6-aggregate --supervising-human "$SUPERVISOR" --run-id block1-row6-1 --evidence-dir "$ARCHIVE/8e-row6"
```

The two-pair example must be extended to all 20 session pairs before it can pass. The
scorer also includes every raw sidecar sibling, so a shutdown goal cannot be hidden by
selecting only the initial hold log. It derives the first failed-read deadline, requires
HOLD within two ticks plus two timeouts derived from both Week-0 row-15 records, and
FAULT_LATCHED within five ticks, with zero subsequent writes. It seals the sidecars,
transition logs, timing records and thresholds; `8e-row6-01-servo-bus-loss` records the
missed-trial count (PASS only at zero). Do not include unrelated sessions in a work folder.

## EEM acceptance before the Block-1 freeze

Ready for the owner, not executed. The owner-authorized pre-EEM tier permits calibration
and `torque_hw payload-gate` after all Week-0 gate rows, S4, current-session S2, the named
supervising human and D-08 arming. Other Block-1 powered commands still require EEM.
After calibration, identify the joint maps passively for the S6 commissioning limiter.
Establish S5 before handling the EEM payload. The owner must provide EEM sign-off before
recording its freeze; code and test results do not supply that sign-off.

D-06 pose-source bench: compare rigidly mounted iPhone/ARKit and the multi-face ArUco solid
with an appropriate global-shutter observer. Use ten demonstrations of 45–60 s per option
(Table 10b). Against ChArUco ground truth, apply the measured lever-arm transform to the TCP.
For the selected source require p95 position error <= 3.3 mm, p95 orientation error <= 3.3°,
no tracking loss longer than 1/6 s in any demonstration, and drift <= 5 mm at 60 s (design
3.11; the values are recorded under `eem` in `configs/bringup/freeze_rules.yaml`). Preserve
both options' traces, ground truth, transforms, metrics, failures and the selection rationale.
`POSE_FAILED_CHECKS` is the measured count of failed acceptance checks; no value is supplied
by this repository. With the report and source evidence available:

```sh
uv run kedalion exit seal --evidence-dir "$ARCHIVE/pose-source-bench" --value failed_checks="$POSE_FAILED_CHECKS" --attach "$POSE_REPORT" --attach "$POSE_TRACE" --attach "$POSE_GROUND_TRUTH" --attach configs/bringup/freeze_rules.yaml
uv run kedalion exit record --criterion block1-00a-pose-source-bench --threshold 0 --comparator '==' --unit 'failed checks' --label 'doc-stated design 3.11 D-06 and Table 10b' --measured "$POSE_FAILED_CHECKS" --run-id block1-pose-bench-1 --supervising-human "$SUPERVISOR" --evidence-dir "$ARCHIVE/pose-source-bench"
```

Table 10b payload gate: verify the 12 V C018 follower units and the complete mounted EEM
mass, with the heaviest permitted task payload. Place each supported arm below horizontal
with torque off; the owner-measured `LIFT_DEG` must bring the loaded arm to unsupported
horizontal extension. Observe that the support carries no load during the held interval,
from outside the exclusion zone; retain the pose photos/video and mass record for EEM
review. Arm the MCU and press ARM before the capture:

```sh
uv run python -m kedalion.lerobot_adapters.torque_hw payload-gate --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION" --supervising-human "$SUPERVISOR" --evidence-dir "$ARCHIVE/payload-gate" --run-id block1-payload-1 --lift-deg "$LIFT_DEG"
```

The capture uses the configured per-motor Table 2 torque ceilings as RAM `Torque_Limit`,
checks them against EEPROM `Max_Torque_Limit`, reads the RAM values back, and refuses a
lower EEPROM ceiling or a mismatch. It writes no EEPROM. It lifts/lowers through the S6
limiter and samples the actual held interval for at least 60 s at the configured loop rate.
Both followers must keep shoulder_lift `Present_Load` <= 60% (Table 10b). The command seals
the captures/configs and writes `block1-00b-payload-gate`; its numeric PASS still needs the
owner's review of unsupported horizontal extension and payload identity for EEM sign-off.

For an independent owner capture, before this criterion has a PASS record, the equivalent
explicit seal/record procedure is below. `PAYLOAD_FAILED_CHECKS` includes any short held
interval, incomplete trace, excess shoulder load or failed horizontal/payload observation.
Use this path or the automated record above; an existing PASS is immutable.

```sh
uv run kedalion exit seal --evidence-dir "$ARCHIVE/payload-owner-acceptance" --value failed_checks="$PAYLOAD_FAILED_CHECKS" --attach "$PAYLOAD_REPORT" --attach "$PAYLOAD_TRACE" --attach "$PAYLOAD_POSE_EVIDENCE" --attach configs/bringup/freeze_rules.yaml
uv run kedalion exit record --criterion block1-00b-payload-gate --threshold 0 --comparator '==' --unit 'failed checks' --label 'doc-stated Table 10b payload gate' --measured "$PAYLOAD_FAILED_CHECKS" --run-id block1-payload-owner-1 --supervising-human "$SUPERVISOR" --evidence-dir "$ARCHIVE/payload-owner-acceptance"
```

After both records PASS and the owner signs off on D-05/D-06/D-16 and the mechanical design:

```sh
uv run kedalion exit seal --evidence-dir "$ARCHIVE/eem-freeze" --value open_items="$EEM_OPEN_ITEMS" --attach exit/block1-00a-pose-source-bench.json --attach exit/block1-00b-payload-gate.json --attach "$EEM_SIGNOFF" --attach "$EEM_DRAWING" --attach "$PAYLOAD_POSE_EVIDENCE"
uv run kedalion exit record --criterion block1-00-eem-freeze --threshold 0 --comparator '==' --unit 'open items' --label 'doc-stated design 3.15 EEM freeze' --measured "$EEM_OPEN_ITEMS" --run-id block1-eem-1 --supervising-human "$SUPERVISOR" --evidence-dir "$ARCHIVE/eem-freeze"
```

The writer and Block-1 energize tier require both acceptance records to be PASS. Full
recording-camera ChArUco intrinsics and the Phase-2 camera-pose contract (table registration,
lever-arm/extrinsic transforms and their versioned per-session evidence) remain Phase-2
items; this bench comparison does not complete that pipeline.

## Commissioned follower peak and row-2 sources

From the reviewer-kept pilot session, measure and freeze the Table 6 bound.
Use consecutive complete position samples from both followers; the gripper units are excluded.
The source is reviewer-kept non-commissioning pilot sessions, selected by review.json as in
handoff step 32; a COMMISSIONING_FK tick refuses. The stored `follower_commissioned_peak_deg_s` is 1.25 times the observed peak, and Gate-1 uses
that bound directly. The sealed report retains the raw peak separately.

```sh
uv run python -m kedalion.bringup.commissioned_peak measure --session-dir "$ARCHIVE/sessions/$PILOT_SESSION" --review "$ARCHIVE/sessions/$PILOT_SESSION/review.json" --evidence-dir "$ARCHIVE/commissioned-peak" --run-id block1-commissioned-peak-1
uv run python -m kedalion.bringup.commissioned_peak freeze --evidence-dir "$ARCHIVE/commissioned-peak" --frozen-by "$OPERATOR"
```

This produces `block1-17-commissioned-peak` (RECORDED) and bumps `qa_gate_version` on freeze.
The review selects the kept episode sidecars; deltas never cross episode boundaries.

After Tasks 7.50 and 7.49 freeze the final caps and warning, collect the natural row-2 teleop
source with those caps. Then run both synthetic cap profiles, with the global hardware
preconditions and D-08 re-arming before each powered command:

```sh
uv run python -m kedalion.lerobot_adapters.selftest slew --profile TELEOP --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION" --supervising-human "$SUPERVISOR" --work-dir "$ARCHIVE/row2-teleop" --seed 0
uv run python -m kedalion.lerobot_adapters.selftest slew --profile AUTONOMOUS --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION" --supervising-human "$SUPERVISOR" --work-dir "$ARCHIVE/row2-autonomous" --seed 0
uv run python -m kedalion.bringup.injection_logs --row 2 --sidecar "$ROW2_NATURAL_SIDECAR" --slew-work-dir "$ARCHIVE/row2-teleop" --slew-work-dir "$ARCHIVE/row2-autonomous" --session-dir "$ARCHIVE/sessions/$SESSION" --session-id "$SESSION" --supervising-human "$SUPERVISOR" --evidence-dir "$ARCHIVE/row2" --run-id block1-row2-1
```

The stub policy emits one seeded calibrated endpoint beyond one cap step per quiet clamp
window. The actuation limiter, commissioning FK bound, tracking and saturation checks remain
active; an interrupted or unclamped trial misses. The commissioning machine remains in
TELEOP_RECORD while the selected profile controls caps, D-09 register writes and READY
read-back. This grants no autonomous rollout permission. PARK uses its own profile. Each
profile needs 20 trials; the record also needs 20 natural over-cap ticks. Both work directories,
register reports, transitions, raw sidecars and the applicable limits are sealed into
`8e-row2-01-slew-limiter`. A changed limits file requires new synthetic trials. Procedures
are ready for the owner, not executed.


### Passive per-unit joint-map observation file (Run 4 P0-2)

Ready for the owner, not executed. `block1_hw joint-map` uses the pre-EEM prerequisites
only for read-only capture, checks Torque_Enable before placement and capture, and sends
no writes. Support the torque-off arm for each owner-placed reference. Supply a JSON file
with `unit` (`follower_left` or `follower_right`), `frame: "arm_base"`, `method: "tape"` or
`"fiducial"`, and `poses`, each containing `name`, `gripper_position_m` (three measured
coordinates) and the explicit booleans `validation` (true for every held-out pose) and
`extension` (owner label). Required names are `horizontal`, `wrist_positive_90`,
`wrist_negative_90`; supply at least 8 fit + 8 held-out poses (D-Q owner minimum from
sim-only trials; pose content per D-P). Also supply
`gripper_endpoints_rad` with measured `model_rad_at_0` and `model_rad_at_100`. The owner
approved separate jaw endpoint measurements: the upstream gripperframe XYZ cannot observe
the moving jaw. No jig or endpoint value is assumed. Follow handoff step 16 for exact commands.
Both fitting and consumer checks retain the Table 9 <=15 mm criterion on every pose.

For step 25, preserve the fresh pose table, the raw observations locating each additional physical landmark, and the data used to establish its reference frame. Report the signed 3D residual at each observed landmark and name any shared datum. Physical clearance and a justified margin remain owner decisions. [Step 25 landmark witness](cage-witness.md)
