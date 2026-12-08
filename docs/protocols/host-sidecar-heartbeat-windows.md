# Sequential host timing windows

Prospective fake-device component study on the quiet Mac. No physical observation or
deployment permission. Freeze the harness, analyzer, protocol and relevant inputs by
SHA-256 before measurement. No competing build, browser check, simulation or test may
run during capture. Keep all attempts. Private outputs include process lists, monotonic
and wall-clock anchors, load averages, kernel idle level and seconds since input before
and after every window. A new unexpected sustained CPU-heavy workload, an external
study, or operator-reported interference marks the cell disturbed: rerun once, retain
both, then abstain on the qualified cell if it remains disturbed. Use a low-frequency private process/load snapshot once per minute. An unrelated
non-system process above 50% CPU at two consecutive samples, or a concurrent build,
test or browser validation reported by its owner, counts as interference. The capture
process, its own policy child and the deliberately enrolled load are expected. Record
the process review alongside the analysis. D6 natural, level-zero and load windows
stay in that order. C5 follows the three heartbeat cells in a separate fourth window.

## C5 · normal rollout sidecar

Run the actual no-leader run_loop_bench, clocked Mach thread, Pacer, production policy
feed and hold-still stub. Substitute a fake follower, cameras, synthetic motor ranges
and local policy transport. Start with 18,000 ticks at the configured 30 Hz. A file
wrapper timestamps immediately before the normal sidecar file write and immediately
after its flush returns. Serialization is outside the interval. File writes and flushes
must pair with exactly one retained numbered sidecar row per tick. Require the actual
Mach policy grant, complete tick roster and at least 600 seconds less one period of host
time. Report achieved wall span and rate, write/flush p50, p95, p99, maximum and count
over one configured period. Abort on a supervisor stop; no resumed or discarded ticks.
No gate, promotion or physical timing result. If any C4 or C5 write exceeds one period,
document the bounded-queue writer tradeoff and displaced custody boundary.

## D6 · heartbeat send gaps

Use the production McuLink reader/heartbeat threads with an injected in-memory transport.
Record the real monotonic timestamp for each heartbeat write at the fake transport.
Feed the link at the nominal control cadence from a separate ordinary host loop.
Each window is 600 seconds of real host time. Record every heartbeat timestamp, feed
timestamp and sampled idle level. Report nearest-rank p50, p95, p99 and maximum
adjacent-write gaps in milliseconds, first/last edge coverage and number of gaps above
one nominal period, two periods and the firmware timeout. These are descriptive
comparisons, not deployment thresholds.

1. Measure the natural-level-128 request first, with no activity declaration. Include
   the first five minutes of waiting in the ten-minute measured window. Sample the
   actual level and seconds since input every second. Count only adjacent observations
   at level 128 with at least 300 seconds since input at both ends and no detected input
   reset; report covered seconds, longest contiguous observed block and total window.
   Report zero when absent. A partial window cannot qualify the entire cell.
2. Measure the requested level-zero comparison for ten minutes with no extra wait. If
   needed declare activity once immediately before enrollment; record that declaration.
   Sample actual levels every second, and report qualifying duration as above using the
   level-zero criterion without the 300-second idle condition.
3. Use one separate deterministic single-process SHA-256 compute loop on a fixed 1 MiB
   buffer, from before measurement until after it; record PID and completed iterations.
   Report actual idle level. No claim about different load intensity or CPU affinity.

Keep windows disjoint. A failed min-duration, missing trace, measured input mismatch or
unavailable condition cannot count as qualified evidence. Optional implementation smoke
tests are separate and use fewer ticks, before any measured enrollment. The reference
firmware timeout is 10,067 ms, allowing the configured 10 s PARK budget plus two nominal
30 Hz periods rounded up. Host writes cannot measure transport delivery, relay response,
torque removal or physical stopping distance. Preserve both budgets unchanged.
