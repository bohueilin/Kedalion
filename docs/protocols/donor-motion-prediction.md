# Causal donor-motion prediction

This simulation asks how much error comes from reacting to a moving donor one decision late. The [trajectory transfer study](trajectory-shape-transfer.md) supplies the frozen starts, path shapes, responsive receiving models and three-joint policies. This experiment kept the structured affine coefficients fixed. At each tick the controller added a forecast of the donor gripperframe's next world displacement to the relative-position error. The affine controller and DLS teacher each received the same information on their own feedback trajectories.

The current-only method added zero. The causal predictor used the last two observed donor positions, one decision apart, and predicted zero on its first observation. The reversed-velocity control negated that estimate. A separate offline comparison received the true next donor position. It is ineligible as an online controller.

| Donor shape | Current only | Causal velocity | Reversed velocity | Future donor, offline |
| --- | ---: | ---: | ---: | ---: |
| Sine | 5.26 / 9.62 | 2.51 / 6.38 | 9.23 / 13.24 | 1.78 / 5.89 |
| Triangle | 5.17 / 8.77 | 2.52 / 6.01 | 8.81 / 12.08 | 1.71 / 5.34 |
| Dwell and reversal | 5.66 / 10.15 | 3.59 / 6.88 | 9.64 / 13.92 | 2.06 / 6.25 |
| Joint-specific harmonics | 11.01 / 17.28 | 7.70 / 12.67 | 18.69 / 23.35 | 4.13 / 10.62 |

Cells report the frozen structured controller's mean next-tick relative-position error in millimetres under full / half receiving response. Each mean includes 2,048 transitions from 32 twin groups. The exact current and two causal velocity variants had identical outcomes on all 64 first decisions of each condition. A future input already improved the first decision, including 11.70 to 3.24 mm for full response on the harmonic path.

A lower overall mean concealed worse tracking at some changes in direction. On the triangle with full joint response, the structured controller's causal forecast lowered mean error overall and increased it from 4.56 to 8.77 mm across 128 reversal decisions. On the dwell path it increased error from 1.07 to 2.09 mm across 1,024 stationary transitions. Eight of the 2,048 full-response structured steps clipped with causal prediction on that path. Six clipped with the current-only control. On the harmonic path with half response the paired mean difference was −4.62 mm, with a 95% group bootstrap interval from −5.23 to −4.00 mm across these generated groups.

Two runs produced identical archives. An independent single-arm replay checked all 131,072 transitions across 64 conditions, all 384 subset summaries and all 32 paired contrasts. Sixteen current-only controls reproduced 192 original trajectory arrays. Deliberately exposing the first future displacement, reversing a measured velocity, and carrying a prior episode's forecast into a new one all triggered refusals after local resealing.

The donor observations here are synchronous, uniformly spaced model-world coordinates. The predictor has no access to a future frame, oscillator phase or known trial schedule. The result quantifies the timing effect with exact simulated positions. No camera-derived velocity, real donor motion or supervised bench procedure was evaluated.
