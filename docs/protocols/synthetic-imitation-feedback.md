# How do imitation errors change a synthetic trajectory?

A trained ACT policy followed a known two-coordinate command rule more closely
than the untrained or label-permuted ACT when each policy had to act on its own
previous outputs. An affine predictor followed the oracle to within float32
rounding on the same task. This is a sim-only result from one trained model per
condition. [Original imitation study](synthetic-imitation-study.md)

## Experiment

The earlier experiment varied the observed state according to a predetermined
trajectory. This experiment feeds each policy's commands into a plant and gives
the resulting observation back to that same policy. Each policy starts from the
same 16 previously unused states. An independent oracle rollout supplies the
reference for each initial condition and each plant.

The protocol fixed 20 updates, trajectory IDs 32–47 and NumPy PCG64 seeds
42032–42047 before feedback evaluation. The first two draws per seed use the
original generator's uniform arm and jaw starting ranges. Training used
trajectory IDs 0–23, and the original open-loop evaluation used IDs 24–31.

At each tick, the plant quantizes its continuous state to the nearest observation
grid point, with ties rounded to even. Arm spacing is 360/4095 degrees, the
encoder spacing in appendix Table 1.11. Jaw spacing is 100/4095 percentage
points, an artificial full-scale coordinate for this experiment. The policy
returns its current-frame command. The plant then moves either all the way or
halfway from its continuous state toward that command. These response fractions
describe two synthetic plants. Bench response and jaw range require measurement.

The analytic rule takes the observed arm angle and jaw opening and gives each
command as an affine function of both. The affine comparator uses frozen
current-frame coefficients fitted on the original training set. The three
LeRobot 0.6.1 ACT checkpoints reuse the original train-only scaler. All
conditions query their own current observation at every tick and apply horizon
zero. The study leaves chunk playback, vision, physical contacts and bimanual
coordination for separate experiments.

## Trajectory error

Each entry gives mean absolute deviation from the matching oracle after the
plant update. Each coordinate has 320 comparisons per condition across 16
independent starting states and 20 dependent ticks per state. Jaw error is in
percentage points.

| Policy | Instant arm (°) | Instant jaw (pp) | Half-response arm (°) | Half-response jaw (pp) |
| --- | ---: | ---: | ---: | ---: |
| Analytic oracle | 0 | 0 | 0 | 0 |
| Original-label affine | 3.73e-10 | 1.07e-7 | 5.94e-10 | 1.65e-7 |
| Original-label ACT | 1.8203 | 0.8097 | 1.4952 | 0.5120 |
| Permuted-label ACT | 9.8630 | 11.6336 | 8.2572 | 4.4352 |
| Untrained ACT | 5.8362 | 4.5434 | 6.2672 | 3.9968 |

At the final tick the informed ACT deviated by 1.9142° and 0.9692 percentage
points on average with instant response, and 2.0417° and 0.8425 percentage
points with half response. A lower whole-trajectory error need not imply a lower
terminal error. Across each condition one of the 320 jaw observations fell
outside the training set's jaw range. All arm observations remained inside its
arm range. These counts describe marginal ranges only.

Two independent invocations of the locked CPU runtime produced byte-identical
reports and all 3,200 trajectory rows. A separate reader reconstructed every
observed input, plant update, oracle output and paired statistic. A check against
the original source data regenerated all 16 initial states and 640 affine
actions. Adding one degree to the first oracle arm command produced an immediate
arm discrepancy and later a jaw discrepancy through the coupling in the original
rule. This evidence supports a comparison of the named policies on these two
synthetic plants. Physical gate status and checkpoint eligibility are determined
by their existing protocols. [Implementation](../../src/kedalion/sim/imitation_feedback.py)
