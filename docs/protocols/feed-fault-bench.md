# Production action queue under observation and policy faults

This sim-only experiment measures what Kedalion's actual `PolicyFeed`, `ChunkQueue`,
`GuardedRobot`, `SidecarRobot`, `Supervisor` and `LivenessMonitor` do when an observation
or policy reply becomes unavailable. The policy is a deterministic moving stub. The twelve
fake joint coordinates follow each issued target immediately. The three cameras publish
generated arrays. This measures command behavior under logical time; it does not establish
physical stopping distance, wall-clock deadlines, camera-driver behavior or learned skill.

## Design and retained comparison

The [v1 protocol](feed-fault-bench.json) was committed at `3b35b65` before implementation.
Seven conditions each run at 25 onset ticks (24 through 48), for 175 cases and 19,600 retained
ticks. Each case contains 112 ticks. Control requests occur at 0, 12, 24, …, so the onset range
covers every refill phase at least twice. A 25-action chunk can leave substantially more than
12 valid future actions when a policy stops replying. These are exact counts over a finite,
deterministic matrix. They are not independent physical trials or population estimates.

The v1 run at `abf5aaa` retained a one-tick camera-check delay: the monitor used the previous
completed observation. The [v2 protocol](feed-fault-bench-v2.json), committed separately at
`390bef3`, specified the correction and paired comparison before its run. At `e6a736c`, the
guard uses current pending camera timestamps while retaining the previous completed loop's
duration for overrun checks. The thresholds and fault inputs are unchanged. The v1 archive
is preserved. The v2 run also records the monitor's actual input and the production sidecar's
consecutive matching sampled hash count.

## Current results

Each row represents all 25 enrolled onset ticks. A changed target is an actual issued change,
not merely a selected proposal. Excursion is the largest arm-joint departure from its last
pre-onset position across those cases, in degrees. Gripper values remain separately reported
in normalized position units. The archive also contains per-joint accumulated travel.

| Condition | Ticks from onset to first HOLD or FAULT | Changed targets after onset | Maximum arm excursion, degrees |
| --- | ---: | ---: | ---: |
| Fresh observations and policy | None within case | 64–88 | 14.09584–19.38112 |
| Camera timestamp and content stop | 4 | 4 | 0.88000–0.88264 |
| Camera frame and timestamp absent | 0 | 0 | 0 |
| Frozen content with fresh timestamps | None within case | 64–88 | 14.09584–19.38112 |
| Policy remains alive without replies | 14–25 | 12–23 | 2.640792–5.060792 |
| Policy stops running | 14–25 | 12–23 | 2.640792–5.060792 |
| Incoming remaining chunk is out of range | 0–11 | 0–11 | 0–2.42 |

A stopped camera retains movement during the age-based skip band. Missing current frames
trigger a fault on the onset dispatch. Frozen content with fresh timestamps remains
**undetected by the online guard in all 25 cases** and matches the control's issued movement.
The new matching-hash count is diagnostic only. A static scene or changes outside sampled
pixels can also produce matching hashes; this experiment does not select an online content
threshold. For refused chunks, the range reflects the wait until the next reply arrives.
After refusal, the popped older proposal is recorded but the prior issued target is held.

The paired correction changes all 50 camera-stop and absent-frame cases. For stopped cameras,
HOLD moves from onset+5 to onset+4 and changed targets fall from five to four. For absent
frames, the initial fault moves from onset+1 to onset and changed targets fall from one to
zero. Every metric in the other 125 paired cases is identical.

The bench continues component dispatch after HOLD. In that continued dispatch, stopped-camera
FAULT occurs at onset+30 (v1: +31), and policy loss reaches FAULT at +42 to +53. A real rollout
slot exits STREAMING when HOLD occurs and follows its separate shutdown/PARK path. These
later component transitions do not describe the lifecycle or travel of a full rollout slot.

## Proposal and issued-target evidence

Each delivery retains its source tick, child inference timestamps, supervisor receipt time,
action values, screening disposition and commit sequence. Every selected action identifies
its source horizon and nested blend parents. The independent chunk reader reconstructs raw
proposals and checks held targets, clamp attribution, timing and exact sidecar byte identity.
A terminal e-stop retains the selected proposal with an explicit no-write outcome. A read
timeout preserves its immediately durable failure row and separately attributed held resend.
Chunk files are finalized after shutdown, with no new chunk-file writes inside the tick.

The matrix verifier checks complete source/config/protocol/trace coverage, enrolled input
semantics and clocks, queue replay, frame-hash runs, issued ancestry, immediate-follow plant
continuity and independently reconstructed summaries. It uses the archived configuration
bytes. SHA-256 checks and semantic reconstruction establish internal consistency, not source
authentication or a physical occurrence.

| Archive | Report SHA-256 | Manifest SHA-256 |
| --- | --- | --- |
| v1 baseline | `bff8659c3b70a2a0749839c00ccf74bc2f19a23de9600184aa71012ce02a67c5` | `a23be28ebf57cf7d27d988b3c73f082f793062fb6cf66df924aaaf1d31c0cfb7` |
| v2 current observation | `0fb18bb2cfb4f834507afc076a7b7fbc2eb3cc0e86e74045db6e01e8ce4e5aed` | `29da03e18c10af681782f39eca506ebdcab20788e23be353c4e070235415c0da` |

## Reproduction and next decision

From this checkout, use the locked core Python environment and a new output directory:

```sh
HF_HUB_OFFLINE=1 UV_OFFLINE=1 python -m kedalion.sim.feed_fault_bench --out ../feed-fault-capture
python -m kedalion.sim.feed_fault_bench --verify ../feed-fault-capture
```

The default is the v2 protocol. `--protocol` selects an explicit protocol, but old source must
be used to reproduce v1 behavior. The runner refuses to attribute execution to another
checkout and refuses a completed manifest if its captured inputs change during execution.
An independent [native CPU ACT smoke](native-feed-smoke.md) exercises real inference through
the spawned link; its between-tick synchronization excludes deadline qualification.

The next software question is the complete rollout lifecycle: fault onset, slot exit,
shutdown/PARK and the final evidence package on fake devices. Keep that distinct from this
continued-dispatch matrix. Native wall-clock CPU and MPS timing and any online content rule
need their own protocols. The instruction-card track remains a frozen synthetic reference.
Owner Step 1 and all physical commissioning evidence remain open.
