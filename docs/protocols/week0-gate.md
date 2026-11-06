# Week-0 procurement and bring-up gate

The block clock does not start until every row of `configs/gates/week0.yaml` has an exit
record `exit/<id>.json` whose outcome closes the row (design section 3.15). Check with:

```sh
uv run kedalion exit status
```

The command prints one line per row and ends with `WEEK0 GATE CLOSED` (exit code 0) or
`WEEK0 GATE OPEN` (exit code 1).

## Conventions

- Evidence lives outside the repository in the evidence archive, a sibling folder of the
  repository inside the umbrella folder chosen in D-10. Every command below uses
  `ARCHIVE=../Kedalion-evidence-archive`; each run gets a fresh directory `$ARCHIVE/week0/<run-id>`.
- A run id matches `^[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?$`, for example `week0-storage-1`.
- Every measurement directory is sealed (manifest and GNU `SHA256SUMS`); the exit record stores
  the SHA-256 of `SHA256SUMS` and the exit code of `tools/verify_bundle.py`. A non-zero code
  makes the outcome `INVALID_EVIDENCE`.
- A PASS row is final. A FAIL row may be re-measured; the earlier record moves to
  `exit/superseded/` and is committed with the new one.
- Commit each new record with its row: `git add exit/<id>.json exit/superseded` then
  `git commit -m "chore(week0): record <id>"`.
- Rows 12 to 17 apply servo power. Before each of them: **a supervising human holds the
  e-stop (S11); both arms rest on the padded table; nobody is inside 0.55 m of either base
  (S4).** Torque is never enabled in Week 0: these commands open buses with a handshake and
  read registers only. No row before 12 applies servo power.
- Rows 18 and 19 run on the bench after rows 10 and 11 and before row 12, on USB power only:
  the relay module is not yet in the S1 circuit and no servo supply is connected.
- Servo power returns only after the operator's `ARM` (next section) and the ARM button, at
  first power-up and after every e-stop press.

## E-stop monitoring MCU line protocol (S1, D-08)

The USB microcontroller reads the mushroom's monitoring contact (S1, contact 2) and the enabling
pedal and drives the D-08 heartbeat relay. It runs the reference firmware in `hardware/mcu/` (an
RP2040 board with MicroPython; board and pins are a lab choice, unverified until built; see
`hardware/mcu/README.md`). The relay is the D-08 backstop only: the mushroom switch and the
self-holding relay of S1 stay hardware and never depend on the firmware, and the relay's contact
sits in series in the self-holding relay's coil circuit, so it can drop that relay but never
latch it (only the ARM button does). Lines are ASCII terminated by `\n`, at 9600 baud
(pyserial's `Serial()` default, which `week0_hw`, `kedalion_guarded` and
`kedalion.hardware.mcu` open with; a native-USB CDC board ignores the rate). The board's USB
identity goes into `configs/robots/ports.yaml` under `monitor.estop_mcu` (experience: this line
format is a lab choice).

MCU to host:

- `M,<m>,EN,<e>` at start-up, on every change of either input and before every reply: `m` is 1
  while the monitoring contact is closed (mushroom released) and 0 when open; `e` is 1 while
  the pedal is held.
- `R,<state>,<reason>` at start-up and on every relay change: `LATCHED` (relay open; reason
  `BOOT`, `STOP`, `TIMEOUT` or `CONTACT`), `ARMED` (relay closed, timer idle; reason `ARM`) or
  `RUNNING` (relay closed, timer running; reason `HB`).
- `R,<state>,<reason>,<request>`: the reply to `ARM` or `?`, after the `M` line.

Host to MCU:

- `ARM`: the operator's explicit arm,
  `uv run python -m kedalion.hardware.mcu arm --supervising-human "<name>"`, refused until
  rows 18 and 19 pass and without a named supervising human. It closes the relay only from
  `LATCHED` with the contact closed; otherwise the reply reports the unchanged state. Control
  processes never send it.
- `HB`, once per control period (`loop_hz` of `configs/safety/liveness.yaml`, appendix Table 5),
  from every control process that energizes the followers (the record driver, the rollout
  driver, the commissioning self-tests; `kedalion.hardware.mcu.McuLink`). The first `HB` after
  `ARM` starts the timeout (`HB_TIMEOUT_MS` in `hardware/mcu/board_config.py`) and every `HB`
  restarts it; an `HB` while `LATCHED` changes nothing.
- `HB,STOP` when a control process closes cleanly: the relay opens at once.
- `?`: a status reply. Each control process asks it before it energizes anything and refuses
  unless the relay is `ARMED` or `RUNNING`.

The relay opens (de-energize to stop) and latches on a timeout, on `HB,STOP`, on a contact
opening and at every MCU reset; a re-close of the contact is only reported. Nothing but `ARM`
closes it again, so after any of these the operator runs `arm` and then presses the ARM button
before servo power returns. The host writes
`HB` only while its control loop makes progress: GuardedRobot feeds the link every tick, each
deliberate wait (an operator prompt, the thermal baseline, saving an episode) runs inside
`McuLink.paused()`, and once the loop has not fed the link for longer than the Table 8b HOLD
bound (`hold.max_s` of `configs/safety/limits.yaml`) outside a pause the host stops writing `HB`.
So a control process that dies, or whose loop stops feeding the link for longer than the HOLD
bound outside a deliberate pause, drops the arms; a hang inside a deliberate pause keeps the beat
going, and the followers hold their last goal (Table 8b) until the supervising human presses the
e-stop. The timeout is at least the PARK budget (appendix Table 8a S1; `park.timeout_s` of
`configs/safety/limits.yaml`) plus two control periods (a test checks it); rows 18 and 19 measure
it on the bench and Table 8e row 8 on the rig (`docs/protocols/commissioning.md`). Week-0
commands send no heartbeat: an armed relay stays closed with its timer idle for them and for
`lerobot-calibrate`, lerobot's own command line, which enables torque without a heartbeat; there
the supervising human's e-stop is the stop. The Block-1 measuring commands that enable torque
(`torque_hw`, `rest_hw`, `grasp_hw`) beat like the drivers (plan Task 7.48).

Flashing (rows 18 and 19, plan Task 7.44 Step 37): MicroPython's RP2040 UF2 on the board, then
`uv run --with mpremote==1.29.0 mpremote connect id:<serial> cp hardware/mcu/hbrelay.py
:hbrelay.py + cp hardware/mcu/board_config.py :board_config.py + cp hardware/mcu/main.py
:main.py + sha256sum :hbrelay.py :board_config.py :main.py + reset`; the three digests must
equal those of the repository files. Bench (plan Task 7.44 Step 38): the relay module on
`RELAY_PIN`, an LED on `HB_PIN`, a bench switch on `CONTACT_PIN`, no servo supply; the owner's
scope or logic analyzer on `HB_PIN` and `RELAY_PIN`, else a phone video at 240 fps of both
LEDs; `uv run python -m kedalion.hardware.mcu bench --instrument <scope|logic-analyzer|phone-video>
...` walks through every relay transition and writes both rows, labelled with the instrument.

## Rows

| Row | How it is measured | Command |
|---|---|---|
| 01 procurement inventory | missing parts against the BOM, counted by hand; firmware homogeneity is row 14 | `kedalion exit record --criterion week0-01-procurement-inventory --threshold 0 --comparator "==" --unit "missing parts" --label "doc-stated design 3.15" ...` |
| 02 storage | free GB at `$HF_LEROBOT_HOME` and the named backup target (D-18) | `python -m kedalion.bringup.week0_core storage` |
| 03 codec frozen | `configs/data/recording.yaml` has `frozen: true` and measured bytes per episode | `python -m kedalion.bringup.week0_core codec` |
| 04 environment lock | exit code of `uv lock --check` | `kedalion exit record --criterion week0-04-env-lock --threshold 0 --comparator "==" --unit "exit code" ...` |
| 05 macOS prerequisites | ffmpeg, MPS, camera TCC, pynput Accessibility | `python -m kedalion.lerobot_adapters.prereqs` |
| 06 camera arrival gap | max gap over 10,000 frames vs 2 x T_cam | `python -m kedalion.hardware.camera_receipt` |
| 07 camera exposure read-back | macuvc write, read back, re-open, read back | `uv run --with macuvc==0.1.0 python -m kedalion.hardware.uvc_lock` |
| 08 camera mass | kitchen scale, lens included, vs 50 g | `kedalion exit record --criterion week0-08-camera-mass --threshold 50 --comparator "<=" --unit g ...` |
| 09 camera DFOV | measured diagonal field of view vs 150 deg | `kedalion exit record --criterion week0-09-camera-dfov --threshold 150 --comparator ">=" --unit deg ...` |
| 10 USB map | every configured bus serial present in `ioreg -p IOUSB` | `kedalion ports map --record` |
| 11 serial binding | every bus resolves to exactly one `/dev/cu.*` | `kedalion ports bind` |
| 12 e-stop checks | seven S1/S2 checks on a press trace (the D-08 relay re-armed after the release, then the buses dark) | `python -m kedalion.lerobot_adapters.week0_hw estop` |
| 13 e-stop latency | silent request start minus press plus longest successful reply duration on that bus vs 100 ms; independent bus polling with the Table 5 timeout (partial/inconclusive reads do not prove darkness); detection completion is informational | written by the row-12 command |
| 14 firmware census | distinct firmware versions over all 24 servos | `python -m kedalion.lerobot_adapters.week0_hw firmware` |
| 15 bus timing | p99 of two sequential follower sync_reads vs 4 ms; one RECORDED p99.9 record per follower bus | `python -m kedalion.lerobot_adapters.week0_hw bench` |
| 16 soak | 10 minutes at 30 Hz: loop period, overruns, camera age | `python -m kedalion.lerobot_adapters.week0_hw soak` |
| 17 velocity unit (a record, not a gate row) | `Present_Velocity` against the speed of `wrist_roll` turned by hand, torque off (Table 2 addr 46) | `python -m kedalion.lerobot_adapters.week0_hw velocity` |
| 18 heartbeat-relay checks | the flashed firmware on the bench: ARM, the timeout from the first `HB`, `HB` while latched, a contact opening with a refused `ARM`, the re-close, `HB,STOP`, and the delay within `HB_TIMEOUT_MS` | `python -m kedalion.hardware.mcu bench` |
| 19 heartbeat-relay timeout | delay from the last `HB` to the relay drive edge on a scope, logic analyzer or 240 fps phone video vs the PARK budget (Table 8a S1) | written by the row-18 command |

Every command takes `--evidence-dir $ARCHIVE/week0/<run-id> --run-id <run-id>`, and rows 12
to 17 also take `--supervising-human "<name>"` (rows 14 to 17 refuse until rows 12, 13, 18 and
19 pass);
the full
invocations, preconditions and expected output are in the plan tasks that create each command.
Rows 12/13 and each session's S2 capture apply the Table 5 serial timeout to each follower:
the configured 10 ms floor before row 15 exists, then max(10 ms, 3 x that bus's healthy p99.9)
from its row-15 record. An existing invalid record refuses; it does not select the floor.
`estop_result.json` retains per-bus `serial_timeout_ms`, `allowance_ms` (the longest successful
read in this trace), `healthy_read_p999_ms`, and informational `detection_completion_ms`.
With staggered brown-out, some motors may still reply or emit partial bytes while others
are already dark. Such a read waits out the packet timeout and is inconclusive; the bound
advances to the next wholly silent request plus its healthy-reply allowance. This adds
polling/timeout margin and can fail the 100 ms limit even when the last motor went dark
before 100 ms. The press timestamp's host receipt latency and power-loss garbage bytes
remain unverified: ready for the owner, not executed.
Manual rows (01, 04, 08, 09) first seal their evidence, for example
`uv run kedalion exit seal --evidence-dir $ARCHIVE/week0/week0-mass-1 --value mass_g=41.2
--value scale="kitchen scale KS-1" --attach scale.jpg`, then pass the same directory to
`kedalion exit record`.
Row 15 also writes `week0-15-p999-follower-left` and `week0-15-p999-follower-right` (RECORDED,
the healthy p99.9 in ms). The Block-1 drivers derive the serial timeout max(10 ms, 3 x p99.9)
(appendix Table 5) from them with G5's `serial_timeout_s` and `configs/safety/liveness.yaml`,
and set it on each follower bus. lerobot 0.6.1's `FeetechMotorsBus` replaces the SDK's
`setPacketTimeout` with wire time + 50 ms (motors/feetech/feetech.py:76-86, installed at
:117-121) and every `sync_read` calls it, which overrides `set_timeout()`; so
`kedalion.lerobot_adapters.feetech_bus.apply_serial_timeout` installs, on that bus's port handler,
one that uses the derived value. Row 17 fills no gate row: its ratio decides whether Table 2's
`Goal_Velocity` values go into `session_modes` of `configs/safety/registers.yaml` (Task 7.15
Step 21).

D-05 format acceptance (Task 7.8 Step 4): OpenCV/AVFoundation may report FOURCC 0.
The receipt then records negotiated.fourcc as null and fourcc_reported as false;
arrival-gap acceptance does not verify the negotiated media subtype. A separate
observer, for example the AVFoundation device's active-format media subtype,
must establish it. Retain that observation with the camera receipt. This physical
format check is unverified and ready for the owner, not executed.
