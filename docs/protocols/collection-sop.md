# Collection SOP: supervised teleop with the sidecar and Gate 1 at record time (Block 1)

No episode is recorded without the sidecar (design 3.6): the driver writes one JSONL tick per
`send_action` to `$ARCHIVE/sessions/$SESSION/sidecar/` and runs Gate 1 on each saved episode
with the appendix Table 6 records: the photometric lock, a temperature reading at least 60 s
before the first frame, and a decode check of every video of the saved episode.

**Hardware: followers energized and moving under teleop.** Preconditions, checked by the driver
before connecting: all Week-0 gate rows, EEM acceptance/freeze and S4 PASS, and `S2-01-estop-session` PASS for this session (S2);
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

Accepted operating limits (Table 8b class A, Table 8c, Table 8e row 6): a failed Status
or telemetry poll after LeRobot's one retry latches bus loss, writes no further goals and
ends the session through the e-stop prompt. PARK is skipped on that path because the lost
bus cannot support a controlled move; a fresh session is required after resolving the cause.
TELEOP and SHADOW sessions HOLD on clamp saturation: more than 15 clamped ticks in 1 s,
or 10 consecutive clamped ticks with a non-decreasing gap. Natural row-2 over-cap motions
must stay below that sustained condition. The synthetic row-2 self-test spaces individual
probes by the configured clamp window; it keeps the saturation detector enabled.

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

Status and telemetry registers are polled at 1 Hz (Table 2 registers 62/63/65/69), each with
one retry under design 3.5. SidecarRobot wraps the SDK readRx response to retain each
motor's packet_error byte every tick (Table 6), with no additional bus request. SDK
GroupSyncRead discards that byte and LeRobot checks only the communication result; the
wrapper supplies Gate 1 bus integrity and the supervisor's configured Status-bit reactions. A first late poll followed by a
successful retry does not latch bus loss; two failed attempts do.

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

Leader alignment (Run 3 P0-5): at session start and before every episode and reset
loop, the driver pauses the heartbeat deadline and compares each leader target
with the follower's last applied target. Until every difference is at most one
TELEOP cap step, the followers hold, the operator aligns the leaders, and no
action is sent. This also applies after saving or a thermal wait. TELEOP and
SHADOW retain the Table 8b saturation-to-HOLD rule.

A missing, incomplete or rising Table 6 thermal baseline ends the session through
the normal PARK path. Rest the arms in PARKED with torque off before starting a
new session. Session-end HOLD follows the existing 60 s bound into PARKING; a
failed PARK retains the e-stop fallback. Bus loss never permits PARK goal writes.

Before the pilot, arm tracking-error events are log-only while the bound is TBD-measure;
gripper keys are excluded from that detector. After reviewer-kept pilot data and Task 7.39,
freeze D-F's static/in-motion/encoder-step maximum before the 100-episode dataset. Collect
the pilot without `--commissioning`; keep the no-load velocity prior until its reviewer-kept
sidecars freeze the Table 6 commissioned peak. After Task 7.50, a capped clamp-warning dry
run is D-G STOP for the owner, before collecting that dataset. Neither envelope option is
chosen automatically. These procedures are ready for the owner, not executed.
