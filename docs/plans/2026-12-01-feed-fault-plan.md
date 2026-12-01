# Production queue evidence and fault bench · December 1

The owner authorized local implementation of validated review findings, the simulation
fault bench, tests and exhibit improvements. Work continues in the existing candidate.
Physical commissioning and its evidence remain separate.

## Decision and alternatives

The next question is what the actual action queue proposes and issues when observations
or the policy stop arriving. Extending the card grammar would answer a narrower synthetic
perception question. A test-only queue replica would omit the production dispatch behavior.
Use the existing `PolicyFeed`, `ChunkQueue`, `GuardedRobot`, `SidecarRobot`, `Supervisor`
and `LivenessMonitor` with an injected clock and in-memory devices. Keep physical
thresholds unchanged. The moving policy is an explicitly identified deterministic stub.

## Implementation order

1. Retain chunk deliveries and per-tick source ancestry without adding disk writes to the
   tick. Persist a separate log at rollout completion, including interrupted slots. An
   independent reader reconstructs raw proposals including nested blends and detects edits,
   missing coverage and inconsistent application outcomes.
2. Commit `feed-fault-bench.json` before running the new experiment. Implement a deterministic
   camera/policy fault matrix over 25 onset ticks. The observed refill period is 12 ticks
   (`0, 12, 24, ...`), not the review's suggested 13. The onset matrix covers every phase
   at least twice and exceeds the configured 20 injections per condition.
3. Retain every per-tick trace, actual reaction, changed applied target, source age, and
   ideal-following joint displacement. Report exact counts and bounds over this finite
   experiment, without population intervals or hardware timing claims. Frozen fresh-stamped
   content is a log-only diagnostic, never a newly introduced online gate.
4. Correct codec attribution and exhibit scope, paired effects, local archive wording,
   non-JavaScript presentation and hallway prompts against the original artifacts.
5. Review the integrated change, run the full locked offline suite and text/format checks,
   retain exact-revision receipts and update the current handoffs.

## Interfaces and acceptance

`PolicyFeed.step()` retains its command behavior. Add source ancestry and issue outcome to
its returned `Step`; expose retained delivery records. The bench consumes these records and
the completed sidecar row. A popped proposal is not automatically an issued change: HOLD
can preserve the previous target while the raw proposal is still logged.

The bench's public entry points are `run_case(root, condition, onset_tick, ticks)` and
`run_bench(root, output, protocol_path)`. A separate trace summarizer reconstructs the
metrics, validates coverage, and rejects a changed trace against its recorded digest.
CLI output directories are new and immutable after publication. All paths in tracked
documents and output manifests are relative; local receipts stay outside the repository.

Tests cover control parity with direct production stepping; actual skip/hold/fault
transitions; policy stall/death and refused delivery; fresh-stamped frozen content;
independently derived travel/count summaries; edited or missing trace data; source ancestry
through a blend and interruption; and existing production tests. No tests are added merely
to freeze human prose.

## Review focus and limits

Inspect the distinction between the sidecar's current pending observation and previous
completed tick. Derive age expectations from the exact input used by the liveness monitor.
Retain mismatches as results, investigate their cause, and version any follow-up fix rather
than tuning thresholds to obtain the expected result. The model assumes immediate follower
response to issued targets; it does not measure servo dynamics, physical stopping distance,
wall-clock latency, real camera timing, MPS inference or human comprehension.

Owner Step 1 remains open. No physical measurement, hardware session or publication is
implied by this work.
