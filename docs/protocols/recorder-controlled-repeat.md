# Recorder cadence under controlled timer exposure

This sim-only component experiment compares three recorder configurations on one Apple Silicon
host. Every timed episode uses the installed LeRobot loop, twelve image writers, deferred AV1,
generated 640 × 480 views and the same 30-second enrollment used by the prior experiment.
The existing recorder and gate rules remain the reference.

## Enrollment

Use two blocks of the six arm and condition combinations, with the entire order reversed in
the second block. The arms are stock relative pacing with the stock sleep helper, an absolute
30 Hz grid with that helper, and the same grid with blocking waits on a Mach time-constraint
thread. Use a fresh process and capture thread in every episode. The Python switch interval is
the project value in all three arms. The clocked arm uses the project period, computation
budget and constraint. Each fixed grid skips elapsed slots. Full-duration performance and
the existing software overrun fixtures are separate measures.

The two timer conditions are the process default and requested task latency tier 2. Any
change applies only inside the disposable test process, from immediately before the
exposure checks and loop until before save and encoding. Read task policy around the loop,
request and restore the process's original values, and record return status. Use an ordinary
sleep probe before and after the loop under the active setting. This confirms exposure for
the time-constraint arm without conditioning its validity on late wakes. In the forced
condition require the task reads and requests to match and p95 ordinary probe overshoot
of at least 10 ms before and after. Measure in-loop p95 sleep overshoot in all arms.
Classify ordinary loop traces as low when at most 1% of sleep calls exceed 8 ms, high when
at least 15% do, and mixed otherwise. Retain natural episodes in their observed state.
For the time-constraint arm require the policy grant and matching nondefault policy
readback at loop entry and exit. Record load, observed timing, and known work overlap.
No other project timing or heavy suite is scheduled in the same window.

## Evidence and decision

Freeze the capture, launcher, analyzer and enrollment before measurement. Store all
attempts, all observation and wake timestamps and source digests. Additionally retain
PNG completion, writer drain, encode time, Parquet rows and nominal media timestamps.
Report cadence and lateness p99 over full episodes, extrema, net media time-base drift,
missed or skipped slots, every row outside the prior interval or lateness bounds, and
start and completion phase times. Describe writer performance and scheduling policy
readback as observations.

A candidate passes an episode when the required exposure and policy are observed, all
900 starts occur with zero skips, every submission and PNG write returns by its frame
deadline, all three media streams and Parquet rows match and retain the 30 Hz time base,
the cadence p99 is at most 40 ms, start lateness p99 is at most 6 ms, and the final
observation's elapsed-time error is within 8 ms. Single-row start or interval outliers are
counted and retained. They do not replace the cadence statistic. Use the original study's
strict per-row rule only when discussing its outcomes. Positive-control validity requires
both forced stock episodes to lose more than 36 of 900 nominal starts. If any cell fails to
obtain its declared condition, or any enrollment or integrity receipt is incomplete,
report the attempted runs and an inconclusive comparison. If all cells are valid, an arm
meets the component criteria only when both runs in each condition pass. One candidate can
qualify when the other fails. Qualification supplies evidence for a subsequent recorder
integration, longer-duration workload and measured hardware acquisition.

Separately run a frozen identical-input clock replay on the original 32 episodes. A
counterfactual is interpretable only after its own-rule replay reproduces the complete
observed start vector of each episode. This is a model of the effect of moving the wake
target on held work, delay and loop overhead. It does not model how changing a sleep
request or scheduling policy changes the kernel's effective wake offset.

## Observed decision

All twelve enrolled episodes completed, the forced condition qualified in both blocks,
and the recorded rows and video counts agreed in every episode. The 30-second forced
stock positives started 788 and 787 of 900. Each grid configuration started 3,600 of
3,600 slots and had no late submissions. Ordinary-thread interval p99 under the forced
timer condition was 42.39–42.40 ms and start lateness p99 was 9.07–9.08 ms. The
time-constraint grid's interval p99 was 33.41–33.42 ms across its four episodes. Three
of its 10,800 PNG writes missed deadline. All three belonged to one frame in a natural
episode. They began within 0.87 ms of submission and returned after 62.29–63.03 ms.
The timing identifies the image-write interval that needs investigation. The image
encoder, filesystem and worker thread can each contribute time inside that interval.

Neither grid configuration met all component criteria. The control thread's improved
wake precision supports further diagnosis of the writer rather than a recorder change.
One development test overlapped approximately four seconds of the first natural-stock
capture. The episode remains included and the forced positive controls ran afterward.
