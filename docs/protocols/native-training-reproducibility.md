# What a restored ACT training checkpoint reproduced

A training checkpoint can restore a dataset position and still produce a different model on the next update. This controlled LeRobot 0.6.1 experiment separates the two questions for a small synthetic bimanual CPU run. The ordinary Stage A launcher records a fresh attempt and has no automatic resume path. [Stage A attempt protocol](stage-a-training-attempt.md)

## What ran

The uninterrupted control and the interruption arm each started with the same planned two updates, seed, selected original episode and generated three-camera data. The loader ran in one process with zero workers and a batch of two. The interruption happened only after the native first numeric checkpoint had been published. All eleven checkpoint members matched between arms. The resumed process reopened those original files. An observer joined the batch used in ACT's actual forward to the completed AdamW update. A second reader reconstructed the original state, target indices and padding from Parquet.

| Measurement at update two | Uninterrupted | Stock resume | Private RNG control after resume |
| --- | --- | --- | --- |
| Original global frames | 16, 15 | 16, 15 | 16, 15 |
| Four action-target padding flags per frame | FFTT, FFFT | FFTT, FFFT | FFTT, FFFT |
| L1 with dropout disabled in a separate matched study | 1.3344203234 | 1.3344203234 | Unmeasured |
| L1 with ACT default dropout 0.1 | 1.3133002520 | 1.2124307156 | 1.3133002520 |
| Model SHA-256 prefix with default dropout | `86add8d8a7c4` | `361621199fc6` | `86add8d8a7c4` |

Here T marks a padded target. The stock resumed loader constructed a new data iterator after LeRobot restored the original PyTorch CPU generator state. The iterator sampled a base seed and advanced the global generator even with zero workers. A passive trace localized the first observed difference to construction of this iterator. The private control kept the constructed iterator and its base seed, restored just the generator bytes consumed by the constructor and then entered ACT. This reproduced the uninterrupted model, optimizer and serialized RNG bytes at update two. The training and policy configuration files still recorded different invocation histories.

The fixture used generated frames, a synthetic local backbone and a reduced ACT with the VAE disabled. Different workers, hardware, model settings or library versions need their own comparison. The two losses are observations on a single batch; they cannot rank manipulation policies.

## Interpreting a future attempt

1. Identify the source run and numeric checkpoint independently, including weights, optimizer, RNG and configuration. Retain the actual restart command and the stage at which the interruption occurred.
2. Report batch membership with its original episode, local and global frame indices and target mask. Distinguish fetched batches, forward calls and confirmed optimizer returns. A saved episode list establishes only eligibility.
3. Compare numerical replay on a matched, unmodified baseline. If a restart differs, locate the first divergence before attributing it to policy learning or data selection. Keep exploratory fixes out of an ordinary training attempt unless separately reviewed.

The local experiment did not change the trainer or grant permission to resume a physical experiment. [Checkpoint comparison](stage-a-checkpoint-lineage.md) · [Training input statistics](selected-training-view.md)

A preregistered repeat used the three immediately following training seeds,
1905–1907. At each seed, the interrupted and uninterrupted runs consumed the
same two rows at update two. The stock restart produced different weights,
optimizer state and RNG; the private iterator control recovered all three
byte for byte. This replication retains the same generated dataset, CPU stack,
zero-worker setting and one post-restart update per seed.

For a separate test of what the learner predicts on unseen data, including an
affine comparator and a whole-trajectory label permutation, see the
[held-out imitation study](synthetic-imitation-study.md).
