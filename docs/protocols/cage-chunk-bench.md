# Stage 0 timed policy-chunk screening

D-T concerns supervisor-thread work when a policy chunk arrives. The [single-pose benchmark](../decisions/ADR-0006-staged-loop-bench.md) measures one geometry call. This companion measures the synchronous `screen_chunk` function used by `PolicyFeed.step` when a full future chunk arrives. Its inputs are synthetic. No timings here can close Table 5's whole-loop budget or a hardware gate.

From the repository root with the locked local environment, set `SAMPLES` to the desired positive sample count **per case per checker** and `BENCH_OUT` to a fresh pathname. The benchmark opens no device.

```sh
uv run --offline --locked --no-sync python -m kedalion.sim.cage_chunk_bench \
    --samples-per-chunk "$SAMPLES" --out "$BENCH_OUT"
```

Each call checks the configured number of action steps (25 in the reviewed Stage A config) and uses the configured AUTONOMOUS slew caps and saturation monitor. Finite values, complete keys and ranges are checked at each action before the production cage is called. A cage HOLD returns its reason immediately. If the input and cage pass for every action, the function runs its second pass for slew saturation. A cage SLOW permits the chunk check to continue. The action ranges here come from model joint ranges and the gripper's 0–100 domain. Bench placement and joint mappings are fixture inputs. The supervised rig also depends on per-unit range calibration and measured mounting geometry.

| Case | Chunk setup | What the experiment isolates |
| --- | --- | --- |
| Rest | Full chunk repeats the zero-angle model pose. | Complete screen and clamp pass at rest. |
| Accepted approach | Opposite shoulder pans, ending on the observed non-HOLD side of a bisection of the **overall** cage response. Distinct actions span at most one configured pan cap step in total. | Complete screen over nearby distinct actions. |
| First contact | The first action is the single-pose benchmark's modeled contact pose. Remaining actions are the approach. | First possible cage exit, including the expensive geometry. |
| Last contact | Full accepted approach until the final action is replaced with the modeled contact pose. | Rejection after checking the entire geometric sequence. |
| Above jaw HOLD | Repeats the single-pose benchmark's “just above gripper–gripper HOLD” coordinates. | Shows a jaw-class clearance alone cannot determine the full-cage response. On the reviewed fixture, the chunk refuses at action 0. |

Both modes use native MuJoCo forward kinematics followed by the existing distance checker. One queries all geometry pairs, the other uses the existing conservative prefilter. Each case records the start action, every proposed action, post-conversion geometry outcomes for the checked prefix, the returned refusal reasons and first offending index (zero-based, null if accepted). The untimed instrumentation verifies exact agreement on class minima, violating geometries, responses and indices. Every timed call must return the same reason list as that reference. Each method is run serially on the same actions, with rotating case order and alternating which method goes first.

The report retains paired arrays of elapsed wall time (`perf_counter_ns`) and calling-thread CPU time (`thread_time_ns`), with nearest-rank p50, p99, p99.9 and maximum. These timers bracket one uninstrumented production screen. Elapsed time includes the two CPU-clock reads; thread time excludes time when the OS schedules other threads. Setup, trace recording, policy IPC, batching, inference, queue commit/blend, the subsequent action write, thermal polling and device latencies are outside the window. A real late-arriving chunk can have a shorter future prefix, and rejected cases skip the clamp pass. Do not multiply single-pose tails by 25 to estimate the chunk distribution or use these isolated times as a robot-loop prediction.

## Local simulation observation

One run on macOS 26.5.2 arm64, Python 3.12.12 and MuJoCo 3.17.0 recorded 1,000 calls for each of five cases and two checker methods. The host was shared with other local development work. All ten groups correspond to 25-action proposed chunks. The first-HOLD cases exited earlier. The table shows nearest-rank p99 in milliseconds.

| Case | Actions reaching cage | First refusal (0-based) | All-pairs elapsed | All-pairs thread CPU | Prefilter elapsed | Prefilter thread CPU |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| Rest | 25 | None | 10.052 | 9.999 | 1.966 | 1.964 |
| Accepted approach | 25 | None | 10.468 | 10.426 | 4.435 | 4.420 |
| First contact | 1 | 0 | 0.859 | 0.857 | 0.799 | 0.799 |
| Last contact | 25 | 24 | 10.836 | 10.773 | 4.882 | 4.873 |
| Above jaw HOLD | 1 | 0 | 0.478 | 0.477 | 0.375 | 0.374 |

The accepted approach ended in SLOW. The above-jaw-HOLD case encountered an inter-arm violation between the left fixed-jaw box and the right camera box. Moving the contact to action 24 made the geometry comparison scan 25 actions. Each mode produced the same refusal text and index. The local raw file is `cage-chunk-screen-1000.json` with SHA-256 `67f713e3feb1d6fb046437b53bc65c00a99a764bb7415949c19cdebda9b37489`. The p50, p99, p99.9 and maximum were independently recomputed from all 20 raw timing arrays. D-T remains open.
