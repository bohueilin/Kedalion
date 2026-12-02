# Stock recorder pacing comparison

This sim-only experiment tests whether pacing the installed teleoperation loop against a fixed
30 Hz grid improves recorded cadence. Both arms use the same installed LeRobot version,
generated 640 × 480 camera views, fixed twelve-coordinate pose, processors, and thread policy.
Writing uses the rollout dataset constructor, twelve native PNG workers and deferred AV1.
The test changes the installed loop's sleep callback inside a fresh local study process. The
production recorder and existing admission thresholds stay as shipped.

## Enrollment and measurements

Four blocks each pair stock relative pacing with a fixed grid, with recording on and off.
Reverse the arm order and the workload order across blocks. Each episode runs for 30 s
(900 nominal slots). Use the stock sleep helper's default tuning in both primary arms.
Also in each block, run both anchors without writing using a 12 ms sleep margin and 15 ms
spin threshold to separate a larger spin margin from the change of anchor. Two further
discard episodes per block use the default margin and inject 40 and 75 ms of work at
iterations 300 and 600. The intervention skips elapsed grid slots and never reschedules the
grid. We measure any short intervals it actually produces. These are separate stress and
attribution arms.

Use the first observation read as the grid origin. Round each boundary down to an integer
nanosecond. At a pacing call, advance to the next grid boundary strictly after the current
time; count elapsed slots within the episode as skipped. An observation keeps the slot assigned
by the previous wait, even if it starts late. Both arms use stock elapsed-time termination.
Stop at 900 grid slots and record any extra frame from the stock loop as invalid. Use the same
generated texture and processing sequence by iteration index in each arm, including discarded
frames. Start a fresh interpreter for each episode. Before acquisition, record a 300-sample
plain sleep probe with a requested sleep of 27.4 ms, process scheduling and host load. Keep
all scheduled attempts, raw clocks and failures. Run sequentially on the same host. Record
ordinary scheduling, with no Mach time-constraint grant.

For each frame log first read, read return, action, submission start/end, requested pacing
duration, actual sleep calls/returns, pacing end, thread CPU time, scheduled slot and skips.
The same instrumentation wraps the original helper in both arms. Collect per-camera PNG
write start/end, queue drain, save and finalize. Independently check device-free output with
Parquet frame indices and PyAV decoding. Retain actual acquisition time and nominal media
time separately. Report nearest-rank p99 of intervals and lateness, extremes, drift slope,
deadline misses, requested and started slot denominators, and completed media. Treat each
episode as the unit of replication.

## Decision rule

The primary comparison is valid when at least six of eight stock episodes collect at most
864 of 900 nominal slots and those episodes' probes record overshoot greater than 5 ms.
Keep and analyze every episode even when that criterion fails. An invalid baseline makes the
improvement decision inconclusive. It does not erase a candidate's observed misses.

For each unstressed fixed-grid episode with the default margin require 900 starts with no
skipped slots, p99 start lateness at most 6 ms, max at most 8 ms, start lateness slope magnitude
at most 0.005 ms/frame, every interval between 26.67 and 40 ms inclusive, zero late
submissions, and media-time error magnitude at most 8 ms at every observation. With writing,
also require every PNG to return by its frame deadline, all camera and Parquet counts equal
to submitted frames, nominal 30 Hz timestamps, and encode time per frame at most 1.2 times
its paired stock episode. Capture body p99 may increase by at most 0.5 ms over stock in
either workload. Count 900 starts explicitly: for a fixed 900-slot enrollment with zero
skips, an absent 900th observation is a missed start.

In the stress episodes count one and two skipped slots respectively for the planted stalls
in the fixed-grid arm, no start intervals shorter than 26.67 ms during the next 30 iterations
after either stall, and recovery to at most 8 ms late by the second resumed iteration. The
stock stress arm supplies a comparison. A default-margin intervention qualifies for discussion
only if the baseline is valid and every primary and fixed-grid stress episode meets its
applicable criteria. The larger-margin arms are diagnostic under discard load. Selecting a
larger margin for the full recorder requires a separately enrolled writer and stress comparison.
Report violations individually even if nearest-rank summaries look acceptable.

These measurements concern a single host and generated observations. Real camera and serial
acquisition, intended checkpoints, thermal conditions and longer sessions require separate
evidence.

## Observed decision

The measurement used clean source `eac7a93` on the M4 Pro with LeRobot 0.6.1.
All eight primary grid episodes reached 900/900 starts and submitted all 7,200 frames
within their absolute periods. The four grid writer episodes returned all 10,800 PNG
writes within their frame deadlines and each decoded 900 frames from every camera.
Per-episode grid p99 start intervals were 33.42–38.47 ms. The eight stock episodes
started between 822 and 899 frames each. Two met the baseline lag rule, below the six
required. The registered decision is inconclusive for changing the recorder.

All four grid stress cases skipped one slot at the first stall and two at the second.
Each started 897/900 and met the recovery checks. The diagnostic wider-margin grid
cases each started 900/900. One reached 16.24 ms maximum start lateness, and pacing
consumed a larger share of one core in each paired discard case. The evidence supports
testing the default-margin grid during another high-overshoot session. It also supports
reporting maximum start lateness even when observed frame counts are complete.

One writer pair overlapped a short offline unit test. Both episodes remain in the
results. The entire measured series is retained locally with the frozen protocol,
per-process output, host-clock traces, input digests and decoded media readback.
