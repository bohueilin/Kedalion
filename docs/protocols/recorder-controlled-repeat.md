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

## Registered production recorder amendment · December 7, 2026

The December 4 decision above stands. This new sim-only study tests the production
recording episode path with LeRobot 0.6.1, fake devices and one Apple Silicon host.
The clock and storage criteria below are evaluated independently, and both must pass
for adoption. Every timed episode targets 3,600 slots at 30 Hz over 120 seconds.
The fake rig has three 640 × 480 RGB streams. The input PNG floor is 500,000 bytes
per frame. The synthetic follower read, follower write and leader read introduce
4, 2 and 2 ms of blocking work respectively. Camera publications carry a distinct
ordered identifier for direct decode review. The session records its stock, ordinary
absolute or Mach time-constraint absolute cadence.

### Enrollment and exposure

Block 1 starts at level 0 with stock, time-constraint and ordinary in that order.
At idle level 128 it runs ordinary, time-constraint and stock. Block 2 reverses all
six cells. An explicit user-activity assertion may obtain level 0 and is logged.
The level-128 condition uses no such assertion. Allow up to 15 minutes of idle time
before the first positive exposure. If the host does not reach 128, use a disposable
task requesting latency tier 2. Label it forced and keep its entry, exit and restore
  readbacks and ordinary-sleep qualification. It supplies a separate timing comparison
  and cannot stand for a natural level-128 stock control. A forced combination whose
  two timing treatments cannot be demonstrated is unqualified. The ordinary candidate requests
latency tier 0 and the time-constraint candidate must show a kernel grant and on-thread
readback. A fresh subprocess is used for each episode. For every cell record machine
load and processes around capture, start and end idle level and input-idle time,
start and end scheduling policy, and known host activity. Run no other project jobs
during capture. Preserve disturbed attempts and rerun each disturbed cell at most once.
Routine scheduling or storage outliers remain in the results.

### Decision criteria

- **Clock:** exactly 3,600 distinct ordered starts, zero skipped slots, nearest-rank
  p99 start lateness no more than 6 ms, nearest-rank p99 period no more than 40 ms,
  and absolute first-to-last span error no more than one nominal period. Read back
  the active thread policy at loop entry and exit and check that it is unchanged.
  Also report bus-read time and observation starts separately from clock dispatch
  starts. The stock control must lose more than 4% of its 3,600 starts in each
  observed level-128 cell for adoption to be considered.
- **Storage:** the candidate makes no image create, write or close calls between its
  first and last timed slots. Recompute ordered raw-frame SHA-256 at the native
  writer input and compare with the captured frame digests. Reopen Parquet and
  each AV1 stream and confirm frame counts, direct decoding and presentation
  order against the separate known frame identifiers. Retain decoded content
  digests separately, because AV1 changes pixel bytes. Record resident memory
  high-water, allocated image capacity and post-loop replay and save time.
- **Sidecar:** retain every write-plus-flush interval from both candidates and stock.
  Report any interval over one period with its slot, capture state and observation.
  Longer writes trigger a memo on bounded queues and the custody contract.

Freeze the source revision, harness, analyzer and actual enrollment hashes before
starting any scored cell. The eight-component harness manifest SHA-256 for this
enrollment is `5ba5f9e929499a1212c1033a5f4558d622d70cee0e26abaffacdd357140c975a`.
Keep the receipt with the local run. A candidate can
become the recorder default only if the positive control qualifies and that
candidate satisfies both criteria in all four of its cells. The time-constraint
candidate is preferred if both qualify. Missing or disturbed cells without a
qualifying repeat, insufficient control drift, or a failed criterion leave stock
as the default. These observations are from a host and fake devices. Camera skew,
transfer latency and commissioning on a physical bench have separate evidence.
