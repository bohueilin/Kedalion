# Calibration SOP (Block 1)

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
