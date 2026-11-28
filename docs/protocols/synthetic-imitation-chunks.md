# What changes when ACT plays the rest of a chunk?

On a generated two-coordinate task, applying all three actions from an ACT query
raised the trained policy's trajectory error under both synthetic plant responses.
Even the analytic controller accumulated error when it waited three ticks to
observe the state again. This sim-only experiment isolates the cost of an older
observation and a model's forecasts at later horizons. [Per-tick feedback study](synthetic-imitation-feedback.md)

## The intervention

Both modes used the same 16 previously generated starts and 20 plant updates.
The first mode executed horizon zero and queried the policy again at every tick.
The second invoked LeRobot 0.6.1 ACT's native `select_action`. The three archived
CPU models have one observation step, three predicted actions, three playback
steps and temporal ensembling disabled. The native policy made seven queries per
episode, at ticks 0 through 18 in increments of three. The study ended after
using horizons zero and one of its last chunk.

Each query record preserves the issuing observation and the three raw forecasts.
For ACT it also preserves the normalized input and output tensor values. Each
applied action names its query tick and forecast index. Independently decoding
those records reproduced every actually applied command. The controls include
a repeated or reordered horizon, a stale observation on refill and a substituted
command. [Replay checks](../../src/kedalion/sim/imitation_chunk_playback.py)

The common reference queries the original analytic rule every tick. Its cached
counterpart evaluates the rule once at issue time and repeats that command for
the three slots. It sees the same information available to the learned policy.
The linear comparator uses the three existing original-label fits, each
predicting a different horizon from that issue observation.

## Results

Mean absolute deviation from the common analytic trajectory uses 320 post-update
states per coordinate per condition. Each table cell gives arm degrees and jaw
percentage points, in that order. The same 16 seeds provide paired trajectories
throughout. Reusing them holds starting conditions fixed for the playback
comparison.

| Policy | Instant response, replan | Instant response, play three | Half response, replan | Half response, play three |
| --- | ---: | ---: | ---: | ---: |
| Analytic | 0 / 0 | 4.307 / 3.752 | 0 / 0 | 2.546 / 2.124 |
| Original-label affine | <1e-6 / <1e-6 | 4.386 / 3.872 | <1e-6 / <1e-6 | 2.642 / 2.218 |
| Original-label ACT | 1.820 / 0.810 | 3.543 / 3.706 | 1.495 / 0.512 | 2.148 / 2.155 |
| Permuted-label ACT | 9.863 / 11.634 | 10.440 / 11.378 | 8.257 / 4.435 | 9.482 / 7.915 |
| Untrained ACT | 5.836 / 4.543 | 5.883 / 3.397 | 6.267 / 3.997 | 6.452 / 3.769 |

The instantaneous conditional error splits into two signed quantities. One is
the applied forecast minus the analytic action at issue time. The other is the
issue-time analytic action minus the analytic action at use time. At horizon two
in the instant plant, the informed ACT's mean absolute arm terms were 0.703°
and 2.198°, respectively. Their signed sum had mean absolute magnitude 1.982°
over 96 applied slots. Opposing signs can cancel. For the cached analytic
controller, the first term was zero by construction, and the second averaged
2.074° at that horizon.

The trace reader checked 6,400 applied rows, 4,320 episode-level issued chunks
and the scale conversion of all 2,592 ACT chunks. All 3,200 per-tick control
rows matched the preceding study exactly. No controller was retrained. This
experiment studies the two-coordinate affine command rule and the named toy
plants. It supplies no physical timing, real-plant response or grasp evidence.

## Next bimanual question

A paired simulation can ask how much separation remains between the two jaw
tips when the giver begins opening, and how that value changes when one arm
lags and earlier commands are still playing. Use the existing two-arm model,
a declared simulated base transform, matched starts and both left-right lag
assignments. Retain query and applied ticks for both arms, simulated jaw motion
and jaw-tip positions at giver opening. A planted early opening provides a
timing control. Report distance and times directly. Grasp acceptance and object
support still belong to the supervised Task 1 evaluation. [Two-arm model](../../src/kedalion/sim/model.py) · [Task 1 rubric](../plans/2026-11-03-manipulation-lab-design.md)
