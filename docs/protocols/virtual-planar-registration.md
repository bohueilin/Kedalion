# Can four virtual reference points recover a preposition?

Spreading four synthetic reference points from a 29 mm to a 232 mm square reduced median error at 16 untouched points from 8.707 to 2.342 mm. The two fits had nearly identical residuals at their four supplied points. A common datum error then exposed a separate failure mode. Better terminal accuracy could coincide with more S9 refusals during the approach.

## What is observed

Each virtual reference point has a known identity and a known horizontal position in the right mount's own frame. A synthetic observer supplies its horizontal world position relative to the original pivot. A least-squares fit estimates only east–west shift, north–south shift and yaw. It uses four point pairs. Sixteen held-out points lie on 116 and 232 mm rings. The study also predicts four markers on the modeled gripper at each of 16 previously reachable tool poses per mount. All validation positions and joint readings are withheld from fitting.

The comparison uses the five planted mounts in the preceding study. For each of 128 seeds, the four measured fit points receive independent Gaussian coordinate errors with a 3 mm standard deviation. All five mounts, both square sizes and both datum conditions share that seed's draw. In the shared-bias condition, (+3, −3) mm is added to every fit observation and the held-out frame is unchanged. The 3 mm scenario scale comes from earlier simulation work. Actual bench error remains unmeasured. The ten noiseless control fits use each mount and square size exactly once.

| Median over 640 correlated fits per noisy condition | Wide square | Clustered square | Wide plus datum bias | Clustered plus datum bias |
| --- | ---: | ---: | ---: | ---: |
| RMS error at the four fitted points | 3.208 mm | 3.197 mm | 3.208 mm | 3.197 mm |
| Absolute yaw error | 0.333° | 2.640° | 0.333° | 2.640° |
| Mount translation error | 1.725 mm | 1.725 mm | 4.400 mm | 4.400 mm |
| RMS error at 16 held-out points | 2.342 mm | 8.707 mm | 4.813 mm | 9.889 mm |
| Worst error among 64 held-out tool markers | 2.753 mm | 10.990 mm | 5.113 mm | 11.341 mm |

The wider square reduced held-out ring RMS in 640/640 paired cases with an unbiased datum and 640/640 with the shared bias. The median paired yaw-error ratio was 8.014, close to the eightfold side-length ratio. The common offset shifts the recovered translation exactly. It leaves the least-squares yaw and fit residual unchanged. The nearest-rank 95th percentile of held-out ring RMS under unbiased noise was 4.548 mm for the wide square and 28.909 mm for the clustered square.

## What happens along the arm trajectory

Eight fixture and stand-off combinations, four perturbed mounts and two noise seeds were fixed before fit evaluation. The frozen catalog, noiseless estimated mount and four noisy estimates each receive the same 64 opportunities. A planner sees only its estimate. It refits eight source branch endpoints, screens the terminal and three approach orders, and freezes its selection before evaluation in the true simulated mount. The outcome separates the 257-sample S9/native route check, pose error at the actual endpoint, and a missing plan.

| Mode | Served / enrolled | Actual sampled route clear / enrolled | Median worst-marker error on served plans |
| --- | ---: | ---: | ---: |
| Frozen nominal commands | 48/64 | 36/64 | 16.476 mm |
| Noiseless fit | 48/64 | 48/64 | Below 0.000001 mm |
| Wide square | 48/64 | 47/64 | 2.748 mm |
| Clustered square | 48/64 | 42/64 | 13.179 mm |
| Wide plus datum bias | 48/64 | 34/64 | 6.458 mm |
| Clustered plus datum bias | 48/64 | 40/64 | 13.113 mm |

Across the 384 enrolled system rows, the two deterministic controls repeat their 32 unique task–mount pairs at both noise seeds. Every mode has 16 unserved rows. Only the noiseless fit reached the existing numerical IK witness on its served paths. Continuous errors retain their millimetre scale even when a noisy fit misses that floating-point precision.

With the common bias, the wide estimate had smaller terminal error in all 48 served pairs. Nine complete trajectories were refused only under the wide estimate and three only under the clustered estimate. In a follow-up analysis specified after observing this reversal, six of those nine wide-only refusals used the same source branch and order as the clustered estimate. Joint endpoints were still refit. The median least actual S9 margin on the nine was −0.718 mm, while the median of planned minus actual margin was +4.192 mm. Evaluating the intervening path therefore changes the conclusion one would draw from endpoint accuracy alone.

The simulation assumes fixed correspondences, two horizontal translations and yaw. It provides no vertical, roll, pitch, camera, fiducial-identification or bench-calibration measurement. Each route uses fixed model geometry, a uniform table, an unmeasured base arrangement and the existing jaw-gap fallback. There is no physical pass threshold, change to arming, or object-custody result. The proposal directory `continuation-review/planar-fiducial-registration` contains the frozen design, all observations, validation coordinates, selected joint tapes, continuous errors, withheld and refused cases, and the independent verifier.
