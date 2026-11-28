# Fresh initial conditions for relative-motion imitation

A second evaluation asked whether results from the original 32 held-out twin groups recur at fresh starting poses. The protocol was frozen before generating any trajectory from groups 128–383. These 256 groups use the original distribution and seed rule. Groups 0–95 supplied the original training and normalization data. Groups 96–127 supplied the previous comparison. The generating path remained the original synchronized sinusoid, and the controller saw its own state at every decision.

| Controller | Original 32, full / half response | Fresh 256, full / half response |
| --- | ---: | ---: |
| Hold receiver | 22.47 / 22.47 | 21.63 / 21.63 |
| Damped IK teacher | 4.85 / 8.67 | 4.61 / 8.33 |
| Receiver-only affine | 22.52 / 22.50 | 21.68 / 21.65 |
| Both arms, affine | 13.28 / 16.50 | 13.35 / 16.24 |
| Relative error, affine | 5.26 / 9.62 | 4.90 / 9.06 |
| ACT both arms, seed 1904 | 23.62 / 22.89 | 22.79 / 22.06 |
| ACT relative error, seed 1904 | 7.02 / 15.42 | 6.03 / 13.94 |
| ACT both arms, seed 1905 | 23.92 / 22.99 | 22.83 / 22.06 |
| ACT relative error, seed 1905 | 6.76 / 14.33 | 5.90 / 13.45 |
| ACT both arms, seed 1906 | 24.43 / 23.19 | 23.26 / 22.23 |
| ACT relative error, seed 1906 | 6.76 / 14.49 | 6.05 / 13.32 |

Each number is mean Euclidean next-tick relative gripperframe error in millimetres. Each fresh condition includes 512 episodes and 16,384 ticks. The relative-error affine controller beat the paired-state affine controller in every fresh group at both responses. The paired mean differences were −8.45 mm (95% group bootstrap interval −9.10 to −7.84 mm) at full response and −7.18 mm (−7.66 to −6.73 mm) at half response.

All three structured ACT fits had lower error than their corresponding paired-state fits. At full response the improvement occurred in every fresh group. Relative to structured affine, the three structured ACT means were 1.00–1.15 mm higher at full response and 4.26–4.88 mm higher at half response. Some individual groups favored ACT. The training seeds are reported separately. Original and fresh cohorts have disjoint identities, so the comparison between their means is descriptive. Bootstrap intervals pair each policy with its comparator within the same group and cohort.

The frozen design digest is `b2b8d84dd7e7b63d9eb63f38e9aabb640fca66aed724b67bd1b54d1a1879ec37`. Eight complete chunks kept the original native inference batch width. Six named checkpoints and their original feature-specific scalers preserved the original model-radian receiving increments and horizon-zero inference. The replication uses exact state and prescribed kinematic response. It supplies evidence about a new draw of initial conditions from this generator. Camera estimation, contacts, object transfer and the bench call for separate experiments. [Original affine benchmark](relative-motion-affine.md) · [Original native training study](native-relative-motion-imitation.md)
