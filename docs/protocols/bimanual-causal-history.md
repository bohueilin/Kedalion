# Causal motion history for bimanual ACT

The study tests whether an ACT can use each arm's most recent movement when predicting three receiving-joint increments. In this free-space simulation the donor follows a scripted trajectory and the receiver tries to preserve their initial gripperframe separation vector. All models received the same current receiver joint angles and current three-coordinate task error.

The original model used six zero-valued input coordinates. The genuine-history model filled them with donor and receiver XYZ displacements since the preceding observation. A third model received the same distributions of six coordinates from other episodes. It used a fixed group permutation within the training split and a separate permutation within the held-out split, preserving twin direction and time. The test crossed training and inference history assignment so a correctly trained model also received deliberately incorrect histories. All motion inputs in this fixture were derived from ideal synchronized FK. At the first tick every treatment had zero motion history.

Three matched initializations yielded nine native LeRobot CPU ACT fits. They shared the original train-only action normalization, 160 optimizer updates, 32 rows per update, teacher windows and tail masks. All three zero-history terminal models exactly reproduced the named tensors and teacher-forced predictions from the original learner. All 32 held-out starting groups were new to training. Their two donor directions share a start and remain paired throughout.

## Prediction from recorded teacher states

| Held-out treatment | Head 0 | Head 1 | Head 2 |
|---|---:|---:|---:|
| Zero input in training and evaluation | 0.00729–0.00741 | 0.00933–0.00962 | 0.01239–0.01286 |
| Genuine input in training and evaluation | 0.00727–0.00781 | 0.00844–0.00864 | 0.01111–0.01155 |
| Genuine training, wrong history at evaluation | 0.01452–0.02411 | 0.01610–0.02524 | 0.01783–0.02679 |
| Shuffled input in training and evaluation | 0.00927–0.01028 | 0.01146–0.01191 | 0.01426–0.01448 |

Values are the range of mean L2 receiving-joint increment error in model radians across three seeds. The unpadded head denominators were 2,048, 1,984 and 1,920. Genuine history improved both later heads in all three paired seeds. Its horizon-zero change varied by seed. The archive also reports each axis, group and the shuffled-training/genuine-inference crossover.

At episode opening both sibling directions present byte-identical features to the model. They subsequently call for different receiving-joint increments. For two targets and one common prediction, the mean L2 error is at least half their separation. The group-average opening floors were 0, 0.02865 and 0.03303 rad for heads zero, one and two. All 15 model/input combinations retain their observed errors at the opening separately from later start times.

## Tracking on the states that each policy visited

Full-response errors below give the three seed-paired means in initialization order 1904, 1905 and 1906. Each cell contains 2,048 executed updates per seed. “Repeat” applies horizon zero from the last request on every tick until the next three-tick refill.

| Training and observed history | Fresh horizon 0, mm | Native FIFO, mm | Repeated horizon 0, mm |
|---|---|---|---|
| Zero and zero | 7.02 / 6.76 / 6.76 | 14.28 / 12.44 / 12.49 | 14.32 / 12.51 / 12.54 |
| Genuine and genuine | 9.13 / 7.34 / 7.21 | 18.33 / 14.82 / 13.60 | 18.47 / 14.95 / 13.48 |
| Genuine and shuffled | 15.58 / 13.92 / 12.86 | 23.41 / 18.61 / 18.05 | 23.52 / 18.83 / 17.77 |
| Shuffled and genuine | 7.98 / 7.22 / 7.08 | 14.97 / 13.39 / 13.41 | 15.02 / 13.33 / 13.36 |
| Shuffled and shuffled | 7.81 / 7.44 / 7.30 | 15.26 / 13.89 / 13.54 | 15.35 / 13.88 / 13.47 |

With the true history, full-response FIFO increased mean error in 28, 26 and 24 of the 32 held-out groups relative to the zero-history fit at the same seed. The corresponding mean increases were 4.05, 2.38 and 1.11 mm. At half response, the zero-history FIFO produced 19.13 / 17.56 / 18.00 mm. Genuine-history FIFO produced 21.15 / 18.23 / 17.98 mm. The third seed improved slightly in mean while 19 of its 32 groups worsened. Seed averages and group counts answer different questions.

None of the 184,320 learned-policy updates clipped a joint target in this study. For context, the previously evaluated full-response geometric teacher reached 4.85 mm when refreshed each tick. Repeating the same teacher increment for three ticks yielded 172.10 mm with 812 clipped steps. Every learned condition here was separately evaluated using its actual FIFO, repeated-horizon-zero and fresh controls.

The additional motion signal improved predictions of later actions on recorded teacher trajectories. It degraded full-response tracking on the trajectories of the learned policies, including fresh replanning. Losing the arm-to-history association degraded the aligned-trained model further. For this fixture, the original zero-history model remains the stronger reference for full-response tracking. The study does not identify a single cause of the change under feedback. Its scope is three training seeds, one sinusoidal donor family, ideal state observations and synthetic response fractions. Physical results remain unverified.
