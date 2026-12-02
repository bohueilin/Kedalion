# Native inference and recording deadlines · sim-only protocol v1

Measure the elapsed time that a spawned ACT inference and the rollout recording path take on
one host. This fixed workload supplies 12 pose coordinates and three distinct, generated
640 × 480 RGB images per tick. Use the December 1 untrained ACT reference weights and
processors, changing only the three input size declarations from 8 × 8 to 480 × 640.
Use the production chunk factory, interprocess pipes, observation packer, rollout dataset
factory, 12 image-writer threads and the configured nonstreaming AV1 codec. Run offline with
ordinary OS scheduling. The rig, camera acquisition, guard, follower dispatch and human
operator are outside this component experiment. The recorded action is a fixed reference pose.

## Enrollment and clocks

For each available device (CPU, MPS) use two blocks. Run CPU idle, CPU recording,
MPS recording, MPS idle, then reverse the entire sequence. Start a fresh policy child for
every cell. Disable MPS operator fallback, record the reported parameter device and preserve
unavailable or failed cells. Keep every attempt. Each cell gets 120 absolute 30 Hz ticks,
with requests scheduled every 12 ticks. Use per-tick deterministic uint8 images with a
changing structured pattern identical across cells. Generate the arrays during the timed tick.
Pack the same observation and action frame in both conditions. In the recording condition
also call the stock dataset add_frame and write images to local storage. Count every
eligible request, including refusal while another request remains in flight. Poll once per
tick; drain the final in-flight result for up to 5 seconds, labeling its observation separately.

Use perf_counter_ns across the supervisor, child and writer threads. Store the scheduled
start, actual start, end of observation preparation, request dispatch, child start/end,
observed receipt and tick completion. Emit the start/end of each actual stock PNG write and
its camera and frame index. Use absolute schedule deadlines origin + (tick + 1) / 30 s;
late ticks keep their original deadlines. Count completion after that deadline (equality
is on time) for the caller and separately for all three PNG workers. Software write completion
measures return from the PNG writer. Queue submission, completion and episode persistence
are distinct. Measure trailing drain, save/encode and finalize outside the capture loop.
Decode all three saved streams and count frames and Parquet rows.

Report child launch to ready (imports, model restore and the factory's zero-input warm-up),
first actual request, subsequent child time, and observed turnaround from request start
against 25 × 0.5 / 30 s (416.67 ms). Also report time from the scheduled source tick to receipt.
Summarize per cell with exact counts, nearest-rank p50/p95 and maximum. Preserve raw times,
effective environment, all errors, hashes and source identity. The 120 ticks and 10 request
opportunities per cell describe these contiguous runs. They do not estimate fleet or
population rates. Timing conclusions apply to this model, generated image complexity,
storage, host and scheduler. A deployed model and physical loop require separate measurements.

## Observations on the December 1 candidate

The preregistered capture at commit `3eb8585` completed all eight cells on an M4 Pro.
All 80 requests returned within the 416.67 ms budget. The caller completed all 960
ticks by their original deadlines. In the four recording cells all three PNG writes
completed by the deadline for each of 480 framesets. All 1,440 saved video frames
decoded and the four Parquet files had 120 rows each. The MPS child reported parameters
on `mps:0` with operator fallback disabled.

| Under recording load | Block 1 | Block 2 |
| --- | ---: | ---: |
| CPU request to observed receipt, p95 of 10 | 104.73 ms | 103.53 ms |
| MPS request to observed receipt, p95 of 10 | 71.60 ms | 70.68 ms |
| CPU warm child inference, median of 9 | 81.24 ms | 80.16 ms |
| MPS warm child inference, median of 9 | 45.92 ms | 45.72 ms |

Each caller enqueued its frame through the stock dataset writer. Across recording
cells the largest observed PNG completion time from scheduled capture was 17.60 ms.
Saving and encoding each nominal four-second episode took another 6.67–6.82 seconds
after capture. Child launch to ready took 4.81–5.73 seconds across all cells. The
reference weights are untrained. Durations depend on the workload and host.

The local capture includes every timed event, the complete datasets, checkpoint files
and a manifest with SHA-256 `92d0060032329beb9170b4c270f5322d94dbf72aba872746fe56353c7aff5457`.
The reader rehashes the files, checks checkpoint and worker identity, validates the
measured phase order, and recomputes the deadline counts from the original clocks.

To reproduce, use the native LeRobot environment and the retained native feed smoke
run-04 folder as the reference. Choose a fresh output directory. Use the core or native
environment for the offline reader.

```sh
python -m kedalion.lerobot_adapters.native_load_deadlines --reference "$REFERENCE_RUN_04" --out "$CAPTURE"
python -m kedalion.lerobot_adapters.native_load_deadlines --verify --out "$CAPTURE"
```

## Repeat after the writer startup correction

The repeat used source `1f28f78` and the same workload and cell order. With recording
enabled, CPU request-to-receipt p95 was 108.23 and 109.46 ms in the two cells. MPS
p95 was 72.79 and 75.07 ms. All 80 requests returned within 416.67 ms. Across 960
iterations the caller missed zero absolute deadlines. All 1,440 PNG writes returned by the scheduled frame deadline, with a maximum of 25.05 ms.
All four recorded episodes held 120 rows and 120 decoded frames per camera.
Child launch through ready ranged from 2.13 to 2.43 s. Saving and encoding took
3.62–3.79 s per nominal four-second episode. The two captures ran sequentially on
one host. Their differences do not isolate the effect of the startup correction.
