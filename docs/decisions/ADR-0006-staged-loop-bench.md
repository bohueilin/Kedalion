# ADR-0006 · Stage the Table 9 loop and cage bench

Recorded 2026-11-17. Stage 0 is implemented at `f5d7f8f`. The proposed twin stages remain optional under owner decision D-S.

December 1 update: the owner authorized the local production-component fault bench. Its retained 175-case matrices use actual queue and guard code, a moving stub, generated cameras, an immediate fake follower and logical time. They do not model contact, serial delays or a complete hardware twin. The current-camera correction, frozen-content limitation and exact results are in [production feed faults](../protocols/feed-fault-bench.md). The [native CPU ACT smoke](../protocols/native-feed-smoke.md) separately covers the spawned inference interface with between-tick waits. Stage 0 timing results below remain historical; neither new check qualifies real loop deadlines.

## Decision

Use stage 0 to measure how much host time the control loop consumes when the cage checks a chunk. Keep the measured physical geometry, fault-injection trials and device timing required by the broader Table 9 deliverable as separate evidence. The CPU producer writes a `SIMULATION_ONLY` report. Physical commissioning and promotion still require their own records. [Design §3.12](../plans/2026-11-03-manipulation-lab-design.md) · [Evaluation protocol](../protocols/evaluation.md)

| Stage | Question and scope |
| --- | --- |
| 0 · CPU timing | Run the real control clock, stub policy subprocess and cage with in-memory devices. Compare the reference cage against the prefilter on the same fixed pose. |
| A · optional twin | Rehearse commissioning and fault handling with a stepped plant, emulated followers and heartbeat logic. The owner decides whether to build it. |
| B · optional twin | Extend the rehearsal to leaders, synthetic cameras and the recording and rollout drivers. Representing serial latency requires the sealed row-15 timing evidence. |

A future twin could show that a driver processes a scripted reply or reacts to a scripted fault. Real contact, power loss, stopping distances and success on the handover task require separate bench observations.

## Stage 0 result

Both runs used MuJoCo 3.17.0, Python 3.12.12 and macOS 26.5.2 on arm64, with identity-assumption unit maps and a placeholder base transform. The producer ran 10,000 ticks at 30 Hz per configuration, all-pairs first. Each run played 9,999 actions and had zero unknown timing, arrival or poll markers. macOS granted both Mach time-constraint requests. Other local tests ran concurrently. The `nearest-rank` percentiles below measure `t_loop_start..t_send_end` in milliseconds. Each tick belongs to one class. [Producer](../../src/kedalion/sim/cpu_loop_bench.py) · [N12 measurement notes](../plans/IMPLEMENTATION_NOTES.md)

| Tick class | Samples per run | All-pairs p50 | All-pairs p99 | Prefilter p50 | Prefilter p99 |
| --- | ---: | ---: | ---: | ---: | ---: |
| `plain` | 8,832 | 0.639000 | 1.889041 | 0.379125 | 3.037542 |
| `arrival` | 834 | 10.071458 | 21.697583 | 2.246041 | 8.723834 |
| `poll` | 334 | 0.933125 | 2.686333 | 0.653375 | 4.958375 |
| `both` | 0 | unmeasured | unmeasured | unmeasured | unmeasured |

On this fixture the chunk-arrival p99 fell, while the plain and poll-only p99 rose. No chunk arrival coincided with a poll attempt. The measurement includes observation handling, policy delivery and cage screening through the return of the action write. It does not isolate the cage component in the Table 5 budget. The fixed pose leaves the close-jaw tail open for D-T. The fake buses reply immediately, so D-U still needs physical poll costs. Neither scheduling nor motion policy follows from this comparison.

The archived report’s SHA-256 is `bb5ad4b2334b76adcac4b14c5cc8e322a498e65ca434ea456172d27cde5eff32`. With the locked environment available locally, run from the repository root and choose a fresh output file.

```sh
uv run --offline --locked python -m kedalion.sim.cpu_loop_bench --out stage0-cpu.json
```

For a short software check, add `--smoke-ticks 32`. Its report is labelled `SMOKE_ONLY`. Use the full run for the 10,000-tick comparison. The driver uses raw in-memory camera arrays and a hold-still target. Camera acquisition and decoding, LeRobot dataset reshaping, hardware I/O and learned inference are outside this timing window.

## Close-pose geometry cost on the same host

The supplementary D-T benchmark times one complete `CageChecker.check`, including forward kinematics and geometry distances. It uses the fixed synthetic base placement above, a rest configuration and two bisections in model radians. The bisections straddle the configured gripper–gripper HOLD boundary and the modeled contact boundary. The overall response can already be HOLD because another geometry pair is closer. The fixture measures checker cost on both sides without executing an action.

Each row below has 10,000 wall-time samples per method, collected on this Mac with MuJoCo 3.17.0. Every pair agreed on all class minima, violations and the response. Pose order rotated and the first method alternated by repetition. All values are nearest-rank p99 in milliseconds.

| Synthetic pose | All pairs | Prefilter |
| --- | ---: | ---: |
| Rest | 0.442 | 0.121 |
| Above jaw HOLD | 0.507 | 0.381 |
| At or below jaw HOLD | 0.515 | 0.383 |
| Above jaw contact | 0.839 | 0.778 |
| At or below jaw contact | 0.844 | 0.775 |

The raw local report has SHA-256 `60c2c40be65dcf56f0cdd1d40638a85a93d90c53a4b983221225ee9461bfe8e8`. It retains model coordinates, source hashes and every sample in nanoseconds. Samples reuse the same synthetic poses on a general-purpose host during other software work. A real action chunk can check many distinct poses and shares CPU time with the rest of the loop. Estimating its tail requires observing complete chunks under the relevant workload. Physical clearance, serial costs, real loop deadlines and the D-T decision remain open.

```sh
uv run --offline --locked python -m kedalion.sim.cage_pose_bench \
  --samples-per-pose 10000 --out close-pose-cpu.json
```

A subsequent exact-rank check found that the first 10,000-sample-per-pose report selected rank 9,991 for p99.9. The retained samples give the correct rank 9,990. For example, just above jaw contact, the prefilter's corrected p99.9 is 1.073166 ms. Every p50, p99 and maximum in this study reproduced, including the p99 table above. The original raw report and its digest remain available.

## Observed overlap of chunk arrival and polling

A second 30 Hz experiment advanced the simulated supervisor and sidecar with five
paced hold-still ticks before starting the policy. Those ticks were excluded from
the 10,000 observations for each mode. This changed the relative phase of policy
delivery and polling. The classifications below come from the observed markers.
Both modes played 9,999 actions, received a Mach scheduling grant and had complete
timing, poll and arrival coverage. All-pairs ran first. Other local work ran during
this experiment. Each entry is a nearest-rank value in milliseconds.

| Tick class | Observations per mode | All-pairs p50 | All-pairs p99 | Prefilter p50 | Prefilter p99 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Plain | 9,000 | 2.286 | 4.746 | 1.468 | 3.887 |
| Arrival only | 667 | 23.225 | 25.448 | 6.912 | 8.945 |
| Poll only | 166 | 2.589 | 4.090 | 1.714 | 2.532 |
| Both | 167 | 23.246 | 25.507 | 7.243 | 8.907 |

The raw report digest is `1a60fc4bfb57cbfef8189448e56efbb5f2d787fc07cd9e10352ec5336b9a6f5a`.
Every class duration array, denominator, median and p99 reproduced from the original
tick indices, nanosecond stamps and two observed flags. This exercise uses in-memory
buses at one fixed pose. The physical 1 Hz register polls and the tail of the
actual control loop remain open under D-T and D-U.

```sh
uv run --offline --locked python -m kedalion.sim.cpu_loop_bench \
  --lead-in-ticks 5 --retain-observations --out stage0-overlap.json
```
