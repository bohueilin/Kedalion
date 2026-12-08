# Shutdown confirmation and failure evidence

The recording, SHADOW and rollout drivers keep command completion, register confirmation and
an independent cut observation separate. Entering PARKED describes the supervisor state.
It does not establish that the torque-release operation completed or that physical motion
has stopped. All checks described here were exercised with fake devices; the rig still
requires its original commissioning and per-session evidence.

## Release and cut path

The production release callback attempts torque-disable writes on both named follower buses
before reading either. It returns only when all six named Torque_Enable registers on each
bus read zero. The guard records callback completion separately from its state. A failure on
one bus does not prevent an attempt to disable the other. A write or missing/mismatched
readback leaves release unconfirmed and retains diagnostics. Register readback establishes
the observed register state, not downstream power, actuator response or stopping distance.

Before saving pending frames, finalizing videos or closing follower and relay handles, the drivers
require either completed release in a torque-off state or an explicitly observed open
monitoring contact/latched relay. Unknown relay state and a disconnected transport do not
confirm a cut. The operator prompt runs without a heartbeat pause. Missing terminal input,
EOF or unavailable monitoring leaves confirmation unresolved and preserves the primary error.
The separate hardware circuit and watchdog retain their own physical evidence requirements.

The MCU parser accepts only complete reference-protocol frames and explicit contact/pedal
bits. Malformed input invalidates cached evidence. Transport EOF/error and unrecognized
channels clear both input and relay caches. A finite-timeout empty read is distinct from EOF;
the reference firmware sends contact changes rather than periodic unchanged samples.

## Partial connection and cleanup order

A connection-attempt marker is set immediately before entering the composite follower's
connect operation, after preflight checks. One connected arm or camera failure can coexist
with a false composite is_connected value and no installed supervisor. Such an attempt still
requires shutdown confirmation. A refusal before any follower connection remains a separate
case. After a confirmed cut, partial connections close their live bus ports without another
motor write and close live cameras and the sidecar before closing the relay.

On an unconfirmed exit, the drivers close the evidence sidecar, close the data Parquet
writer and flush saved episode metadata. With LeRobot 0.6.1 this seals rows from earlier
saves so a reader can reopen them. After an interrupted save, cleanup checks the metadata row boundary and removes
only the unindexed tail of the final data shard. An unresolved recovery marker identifies the
episode and its intended half-open row range and prevents training-view preparation. Video
files can retain unindexed trailing frames. Indexed episode timestamps define the usable media. Each file close is attempted independently and cleanup errors attach to
the session error. A failed metadata flush is reported once. Cleanup disarms the native
metadata destructor before interpreter shutdown.

The recording adapter abandons queued scratch images and signals the native daemon threads.
It bypasses the upstream destructor's queue join and video flush. A thread already inside
an image write can run until process exit. This bounds waiting on the image queue only:
third-party calls closing Parquet files can still block on storage. These file operations
run with the heartbeat unpaused. Follower and MCU handles remain open, and the driver
withholds HB,STOP. Host heartbeat writes cease when the process exits. Physical watchdog
response still requires independent commissioning evidence. An operator awaiting cut
confirmation can remain at the prompt until a cut is observed.

Before a follower connect attempt, a failed cage or dataset setup unwinds resources already
acquired. A returned dataset can be finalized, a started policy child is closed, and the MCU
link releases its owned serial port. A partial leader connection closes the open leader arm.
The native dataset is acquired before starting its image workers. If starting a later worker
fails, the already-started workers exit and the dataset finalizes. The original setup
exception retains any later cleanup errors as notes. Retry with a fresh dataset root. The
partial dataset remains available for inspection.

For a release touching these drivers or the pinned dataset library, run
`python -m pytest -vv tests/unit/bringup/test_recording_dataset.py` in the installed LeRobot
environment. Retain the commit, library version, test IDs and result. Require every case to
pass, including before/after interruption at worker indices 0, 1, 5 and 11, normal image
readback, and unconfirmed subprocess exits with saved episodes, stalled image writes,
and both together. Reopen the saved rows using the installed dataset reader. The locked core run
can skip these dependency-specific cases.

After SIGKILL, the policy link allows two seconds for the host to reap its child. On timeout
it reports the unresolved child and still closes both pipes during link cleanup. The stall,
slew and cage-chunk self-tests attempt session-end shutdown even when policy close raises. MCU thread
joins allow the configured stale/write budget plus the same two-second scheduling allowance.
If the heartbeat thread still owns a possible write, close reports the timeout, withholds
HB,STOP and attempts release of its owned serial port. These limits bound individual joins.
Cut confirmation continues to use the monitoring contact, relay and torque-release evidence.

Recording and SHADOW defer the native video context's finalization until after confirmation.
The context receives the original exception type, object and traceback. Independent policy,
leader and listener cleanup continues after errors; later failures attach to the first error.
A save or finalize failure does not skip later confirmed disconnect cleanup. A failed release
or missing cut observation does not authorize disconnect by itself.

## Evidence limits

A terminal torque-off dispatch suppresses the goal write. Even if release confirmation raises,
the guard attempts to retain the selected proposal, terminal state and
`TORQUE_RELEASE_UNCONFIRMED`, with empty raw/applied write fields and no send timestamp. If the
terminal writer also fails, its exception is attached to the release error; no persisted row
is claimed. The feed keeps interrupted status and its captured source ancestry. The strict
full-slot reader rejects claims of complete coverage for that interruption.

When a rollout observation has already flushed READ_FAIL, the sidecar appends a
`terminal_after_read` line. Its parent phase, episode and writer tick identify the observation.
The line records the selected proposal, any feed marks, the terminal state, the release
exception and the monotonic time at which the failure was recorded. The launcher counts both
lines as one control period. The slot retains its interrupted outcome.

The launcher carries an observed terminal e-stop into Stage A fault_terminated and A/A
outcomes, while normal PARKED is not classified as an e-stop. The separately documented
[execution custody group](slot-execution-custody.md) retains the available attempt and cleanup
bytes for offline review. Empty cleanup rows or a file's existence do not establish successful
physical PARK. Grading, launch authorization and physical prerequisites retain their existing
contracts.

Regression coverage includes a real software slot from refused refill to held command, PARK,
release, finalization and launcher record; partial connection; failed release; unavailable
terminal; explicit cut; malformed monitoring inputs; both-bus readback; and primary/secondary
cleanup failures. See the dated [implementation notes](../plans/IMPLEMENTATION_NOTES.md) for
actual checks and [current project state](../plans/CURRENT_STATE.md) for remaining owner inputs.
