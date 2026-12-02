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
