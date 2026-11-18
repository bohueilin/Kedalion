# Does a small ACT learn a known command rule on unseen trajectories?

This software experiment tests whether the imitation learner can generalize a known two-coordinate command rule across disjoint generated trajectories. It isolates a question the bench cannot answer cheaply: whether the data split, target construction, loss and optimizer produce a difference between informative demonstrations and deliberately unrelated labels.

## Study design

The frozen generator specifies 32 synthetic trajectories of 20 frames. One coordinate represents an arm angle in degrees and one represents jaw opening in percentage points. Each trajectory has its own initial position, slope and deterministic generator seed. The synthetic command is an affine function of both coordinates. No physical object or dynamical response participates.

| Choice | What was fixed before fitting |
| --- | --- |
| Training | Whole trajectories 0–23, 480 source frames. Use their population statistics for input and output normalization in both trained arms. |
| Held out | Whole trajectories 24–31, 160 source frames. Generate the holdout after training. Refuse an overlapping train/holdout trajectory ID. |
| Targets | Three consecutive commands starting at each frame. Pad inside the same trajectory and exclude padded slots from the evaluation denominator. |
| Conditions | One fixed untrained ACT initialization, a copy trained on the known targets, and a copy trained on a seeded derangement of whole target trajectories. The two trained models saw the same source batches. |
| Optimization | Real LeRobot 0.6.1 ACT forward, masked loss and PyTorch AdamW on CPU in an explicit batch loop. Each trained arm used 160 updates. A constant environment feature satisfied the ACT input contract. The model used no images, VAE or dropout. |

The synthetic action oracle, trajectory split and terminal evaluation serve this experiment. The resulting weights have no role in selecting the bench checkpoint.

## Held-out result

The eight held-out trajectories supplied 160 query frames. Across their three
target horizons, 456 action slots per coordinate referred to real frames inside
the same trajectory. Some target frames recur in windows from distinct queries.
The table reports mean absolute error over those slots.

| Condition | Arm angle, degrees | Jaw opening, percentage points |
| --- | ---: | ---: |
| Untrained initialization | 14.754271 | 4.349239 |
| Trained with the known action rule | 0.729688 | 0.459864 |
| Trained with permuted trajectory labels | 12.957026 | 5.902431 |

The held-out error decreased on both coordinates for the informed labels in
this fixed comparison. An independent reader checked the original rows,
train-only statistics, windows, masks, oracle targets and denominators. A
planted overlapping trajectory ID was refused. The result establishes a
learnable state-to-command relationship on this synthetic distribution. It
leaves vision, grasping, bimanual handover, closed-loop stability and transfer
to the real arms unmeasured.
