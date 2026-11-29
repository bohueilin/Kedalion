# What does screening for registration uncertainty retain?

On four new noise draws, a separately calibrated planar mount-error allowance retained 48 of 96 served paths for the wide landmark layout. Every retained path cleared the sampled geometry checks in the true model. With the clustered layout the same statistical rank withheld every served path. Endpoint accuracy and the number of usable paths must therefore accompany the count of false clears.

## Independent calibration and assessment

The study uses four virtual reference points, the preceding 232 and 29 mm square layouts, Gaussian coordinate noise with 3 mm standard deviation, and five synthetic mount placements. The calibration bank contains 128 new independent seeds and the assessment bank uses another 128. Each draw is shared across the five placements and four landmark/datum conditions. The shared datum displacement is (+3, −3) mm. Its presence in calibration and assessment varies independently.

For a fitted mount, compute its pivot translation error plus the maximum right-arm chord under its yaw error. The prior shape-wide reach bound is 0.578165 m after upward rounding for display. Each calibration seed contributes its largest displacement across the five placements. The screen reports all 128 ordered values and a zero-allowance comparator. With exchangeable continuous seed maxima, calibration rank k among 128 has marginal new-seed coverage k/129. The numerical examples below use the prospectively specified rank 123. No operating rank is selected.

| Calibration and assessment | Rank-123 allowance | Independent seeds covering all five assessment mounts |
| --- | ---: | ---: |
| Wide, unbiased in both | 14.186 mm | 126/128 |
| Wide, unbiased calibration then biased assessment | 14.186 mm | 124/128 |
| Wide, shared bias represented in both | 16.834 mm | 127/128 |
| Clustered, unbiased in both | 94.872 mm | 127/128 |
| Clustered, shared bias represented in both | 98.009 mm | 127/128 |

At rank 65, the wide unbiased calibration covered all five mounts on 80/128 independent seeds with a matched datum and 34/128 with unmodeled bias. Calibration containing the shared bias covered 81/128 biased seeds at that rank. These are 128 independent draws. Counting the five mounts separately would count the same random draw five times.

## Fresh full-arm comparison

Four named assessment seeds underwent complete refitting and S9 selection on eight fixture–stand-off cells at four shifted mounts. Six systems give 768 enrollment rows and 576 served plans. The frozen and noiseless controls repeat at each seed. A separate retrospective replay preserves all 384 older rows, with 288 served. Both cohorts retain every missing plan. The four noisy planners each served 96 of 128 fresh opportunities. The table uses the allowance calibrated on an unbiased datum, including when the actual measurements carried the shared bias.

| Fresh system | True clear before screening | True refusal before screening | Accepted and true clear | Accepted and true refusal | Withheld but truly clear | Withheld and truly refused | No plan |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Wide | 96 | 0 | 48 | 0 | 48 | 0 | 32 |
| Wide with shared bias | 76 | 20 | 48 | 0 | 28 | 20 | 32 |
| Clustered | 87 | 9 | 0 | 0 | 87 | 9 | 32 |
| Clustered with shared bias | 76 | 20 | 0 | 0 | 76 | 20 | 32 |

The wide layout retained three 116 mm stand-off fixtures across all four mounts and four fresh draws. Median worst-marker endpoint error among its retained plans was 1.786 mm with unbiased observations and 4.761 mm with shared bias. Neither noisy condition reached floating-point IK precision on these actual terminals. The noiseless model fulfilled the numerical target and the route check for all 96 served control rows. The frozen catalog cleared 72/96 sampled routes under the shifted mounts and has no measured uncertainty distribution in this experiment.

For the clustered layout, the 94.872 mm allowance exceeds the 40 mm maximum reportable cross-arm margin from the current capped distance query and jaw fallback. A count of zero false clears with zero acceptance describes complete abstention. At the smallest positive unbiased allowance, nine of the 64 accepted clustered, datum-shifted paths were actually refused. The full curve preserves these failures. In the retrospective wide, datum-shifted cohort, rank 123 retained 24 truly clear paths, withheld ten additional clear paths and all 14 refused paths, while 16 opportunities had no plan.

## What is screened

The screen considers the already selected 257 joint configurations. Both table-family margins must remain positive. Each cross-arm family must have a nominal minimum clearance margin strictly greater than the displacement allowance, and the nominal native model must have no penetrating sample. Rigid planar base translation and yaw preserve the table families and same-arm geometry. The maximum modeled movement of a right-side surface bounds the change in cross-arm distance at each sampled posture.

This offline experiment evaluates four distance families in a pinned model with a fixed table. Continuous clearance between samples, six-degree-of-freedom calibration, real measurement-error distributions, actuator response and custody require separate evidence. The proposal directory `continuation-review/registration-envelope` contains the frozen protocol, disjoint seed banks, precommitted ranks, complete operating curves, raw trajectories, first refusals, independent verification and a local handoff-link checker.
