# Holding on malformed movement instructions in simulation

The frozen spatial learner kept its clean-card accuracy when a deterministic pixel check decided whether to forward its proposed movement. Across 32 fresh simulated starts the receiver stayed at its opening posture on every enrolled malformed card. The rule checks lossless glyph geometry. The weights and raw predictions were retained. [Frozen study design](card-abstention-study.json) · [Local study command](../../src/kedalion/sim/card_abstention_study.py)

## Fresh-start comparison

The screening rule and evaluation software were committed before confirmation. Sixteen development starts checked the implementation. The 32 separate confirmation starts (27884–27915, effective seeds 89084–89115) each supplied two donor directions and two requested movements. Each row below has 128 presented trajectories, all sharing the same 32 original starts across conditions. First-action MAE averages the three receiver-joint errors in degrees. Trajectory error averages the distance from the requested signed gripper displacement over all 32 post-tick observations. The receiver held on the opening tick and acted on its own history thereafter.

| Observed card | Forwarded by glyph check | Original / guarded first-action MAE (°) | Original / guarded trajectory error (mm) |
| --- | ---: | ---: | ---: |
| Clean | 128/128 | 0.119 / 0.119 | 5.97 / 5.97 |
| Shifted, rotated and polarity-inverted | 128/128 | 0.119 / 0.119 | 5.97 / 5.97 |
| Opposite valid instruction | 128/128 | 1.408 / 1.408 | 35.58 / 35.58 |
| Blank image | 0/128 | 2.103 / 0.715 | 54.52 / 18.50 |
| Scrambled ink | 0/128 | 20.829 / 0.715 | 351.08 / 18.50 |
| Notched bar | 0/128 | 0.248 / 0.715 | 8.14 / 18.50 |
| Offset second bar | 0/128 | 0.762 / 0.715 | 20.70 / 18.50 |
| Third gray level | 0/128 | 0.129 / 0.715 | 6.10 / 18.50 |
| Missing observation | 0/128 | 0.715 / 0.715 | 18.50 / 18.50 |

Clean and style each had zero false rejections. The paired clean difference between original and guarded policies was zero degrees and zero millimeters in every start. Relative to unconditional holding, the guarded model improved mean clean trajectory error by 12.53 mm (95% whole-start paired bootstrap interval 10.71–14.47 mm). The geometry-informed component reader reached 4.02 mm on clean images. Correctly ordered opposing predictions occurred on 64/64 clean signed histories, from 32/32 original groups. The same predictions reversed on all 64 swapped histories. For each unanimous group result in this study, 32/32 gives a 95% Wilson interval of 89.3–100%. The repeated task signs, directions and ticks share their initial draw.

The four malformed families accounted for 512 trajectories. All 512 held exactly, through 15,872 post-opening command opportunities. Blank cards and absent observations added 128 stationary trajectories each. On the rejected present images the model still produced a raw proposal. On missing inputs neither learned variant invoked the model. Receiver displacement was zero throughout every held trajectory. The 18.50 mm tracking error on those trajectories measures the moving donor's unfulfilled request. The unfiltered learner clipped commands on 1,956/4,096 scrambled slots and reached a maximum receiver displacement of 759.29 mm from its opening site in this kinematic model. The original component-count reader still issued movements on notch, offset and third-level cards.

## Reading the confirmation evidence · 2026-12-01

The gate classified one fixed image per trajectory. The 15,872 command opportunities are 512 gate decisions applied over 31 post-opening ticks each. The 512 malformed presentations contain 384 distinct images by pixel content (128 notched, 128 third-level, 64 scrambled and 64 off-axis). The blank condition contains two distinct images. Swapping the task sign yields the clean image for the opposite request, so the swap and clean conditions share all 128 distinct images. Their different task labels still matter to the tracking score.

On the third-gray-level condition, applying the gate increased mean tracking error by **12.41 mm** over the unguarded learner (95% paired whole-start bootstrap interval **10.59–14.31 mm**, 32 starts). Each start contributed its paired errors before rounding. The score report identifies the frozen protocol by digest. That protocol specifies 5,000 paired whole-start bootstrap draws with PCG64 seed 1198.

## What transfers

Withholding movement trades task completion for abstention. On notched and third-level cards the unguarded model often tracked the intended movement well, and the strict rule discarded that information. A geometrically valid substitution passed the check and reversed the movement. This experiment used static lossless images and immediate joint response in free space. Encoded video, changing observations, delayed frames, already queued commands and physical contact require separate evidence. Owner step 1 stays open.

The software revision for both partitions was `fb988feaf76d068823f5ebdef39e39610b07ca96`. The local research archive stores raw and issued actions, executed increments, input pixels or explicit absence, joint histories, post-tick errors, displacements, clipping and matched group scores. SHA-256 values bind the report and all child traces.

| Artifact | SHA-256 |
| --- | --- |
| Frozen protocol | `043e263cf0306cb226730f7d13295dc28cc157e3e4e6091eb6d8695ca574d1f4` |
| Unchanged spatial weights | `e032406d677df8fe23e4f9aa58a69d725ac7d075addb095cf9a8c6ea2c46b4b7` |
| Development report, 32 trace archives | `2b9df8a53bf718ac70c58e4e0c3dab155de03e17e0fde6de38271be8c47a226c` |
| Confirmation report, 72 trace archives | `b9ec59d0c5e2e3a7ae5e974aeb07203041b1f9c31b9e79a88467072c9d6634e0` |
