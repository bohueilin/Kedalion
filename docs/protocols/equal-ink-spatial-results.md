# Equal-ink spatial learner on fresh simulated starts

A policy trained on joint movements learned to distinguish follow from mirror when both instructions used the same amount of ink. Its own movements reduced trajectory error on valid instructions. Scrambled pixels drove it into simulated joint limits. This study supplies a positive control for the learning task and a negative control for responses to invalid images.

## What was learned

The learner observes two six-coordinate poses and a 64 × 48 grayscale card. It predicts three proximal receiver joint increments in degrees. The 384 training examples came from 96 original starts, two donor directions and two instructions. The instructions in each twin share both poses, pixel histogram, foreground area and centroid. An eight-filter spatial convolution learns from action targets. Contrast normalization, pooling over rotations and reflections, and multiplication with a joint-history regressor are built-in assumptions. The readout receives neither a task label nor a future pose. State-only and total-ink regressions used the same training rows. All 800 optimizer updates and the split were fixed in advance. The 16 diagnostic starts did not select the weights. [Study design](equal-ink-spatial-study.json) · [Learner](../../src/kedalion/sim/spatial_cue.py) · [Card renderer](../../src/kedalion/sim/equal_ink_cards.py)

## Results

| Frozen policy or image intervention | First-action mean absolute error per joint (°) | Mean trajectory error on own observations (mm) |
| --- | ---: | ---: |
| Stationary receiver | — | 22.27 |
| Geometry-informed moving teacher | — | 4.71 |
| State-only regression | 0.841 | 22.27 |
| Total-ink regression | 0.841 | 22.27 |
| Learned spatial filters, clean | 0.132 | 7.09 |
| Same weights, swapped instruction | 1.659 | 43.06 |
| Same weights, blank card | 2.461 | 66.18 |
| Same weights, scrambled ink | 21.617 | 357.77 |

The first-action test used 32 untouched starts (27804–27835), 128 presentations per image condition, with new card lengths, gaps and contrasts. Clean first-action error improved in all 32 groups. The mean paired change against state alone was −0.709° (95% paired start-bootstrap interval −0.825 to −0.591). The learned output ordered all 64 signed twin histories correctly on clean cards and reversed all 64 under a pixel swap. Twins received identical predictions under blank and scramble. The learned model always emitted an action. A separate connected-component reference abstained on all 128 blank and all 128 scrambled presentations.

The trajectory test used 32 other starts (27836–27867). Both task signs and both donor directions were retained. After a common opening hold, each frozen policy issued movements on its own preceding and current poses. The metric averages the distance between the requested and realized signed gripperframe displacement at all 32 post-tick positions. Clean control improved over holding in 32/32 groups by a mean 15.18 mm (95% paired start-bootstrap interval 12.46 to 18.13). On scramble, 1,906 of 4,096 post-tick commands reached beyond a joint range and were clipped. The stationary receiver finishes at zero error when the periodic donor returns to its opening pose, despite substantial earlier error. The table therefore reports whole-trajectory error. [Signed rollout implementation](../../src/kedalion/sim/cue_feedback.py)

## Evidence and scope

| Local artifact | SHA-256 |
| --- | --- |
| First-action design | `1abec154401b97fb2714c64738c0099761d408411a102f4fa2d86024fb1a1427` |
| Freeze record for the learned and control weights | `6a27488a20f92b0be5c35930ebfb1d8241e87e82335c9579c5dbcb791142d3f7` |
| Spatial weights | `e032406d677df8fe23e4f9aa58a69d725ac7d075addb095cf9a8c6ea2c46b4b7` |
| First-action confirmation inputs | `b4a584ef9a64024212fcf2c290d3cb49a92da05387151bd465c8675d893f4d33` |
| First-action confirmation predictions | `18ff912abb3ddac656c87437273065c762fe0f583acf31af7d55693a19e8ba85` |
| First-action scores | `a9f5fb9da51345d2b5e3fa9e51eabbaed2dd5cb38a26dc3ec88d4981ff893cf5` |
| Own-observation design | `7f0a9bef98399fe22158c7a8c06f0884f1036bc0e4dbbf08fd9dbdd93bcd12be` |
| Trajectory report with all trace digests | `725ff27a7d4f2626c5fb221f55bf30370425a8684a193501b3f412f121b6673b` |

An independent reader reconstructed all 960 first-action presentations across training, diagnostics and confirmation, including teacher targets and frozen predictions. Separate reconstruction checked 32,768 post-tick positions, 16 trace files and nine paired trajectory contrasts. Original pixels, targets, checkpoints, scores and replays are in the local research archive under `equal-ink-spatial`, `equal-ink-spatial-audit` and `spatial-cue-feedback`.

This is a free-space kinematic simulation with immediate position response and synthetic instruction cards. Native ACT's action queue, occlusion in recorded video, object contact and real actuator dynamics are open questions. The next software comparison needs independent invalid-card handling and fresh reserved starts before judging a native queued policy. Owner step 1 remains open.
