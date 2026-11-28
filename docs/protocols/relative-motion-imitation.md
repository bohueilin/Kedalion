# Learning to follow the donor in free space

A receiver tries to keep the initial separation between the two modeled gripperframe sites as the donor moves. This provides a bimanual task with an observable continuous outcome, a known causal teacher and a no-motion control. A return to the starting pose makes the final frame particularly misleading. An arm held still finishes with effectively zero final error while accumulating 22.471 mm mean trajectory error.

The generated study has 128 independent initial conditions. Each has two donor trajectories of opposite sign with identical initial left and right postures. The first 96 complete pairs supply 6,144 training frames. The remaining 32 pairs supply 2,048 held-out frames. The donor follows a 32-step periodic displacement in three proximal model joints. Other joints stay at model midrange. FK uses the pinned pair of SO-101 models in the declared [synthetic base frames](bimanual-alignment.md).

At each tick the teacher computes the signed difference between the donor's displacement since start and the receiver's displacement since start, in world metres. It uses the receiving site's current translation Jacobian and a damped least-squares inverse to propose a three-joint increment in model radians. The three singular directions use damping equal to 0.1 of the largest current singular value. Absolute joint targets are clipped to the model joint ranges. The receiver applies either the full increment or half of it. The donor advances after command selection. Scoring uses the next observed relative position, including this causal delay. The generated source records the original proposed increment, clipped target increment, regression label, resulting state and next error separately.

## Closed-loop controls

Each value is mean Euclidean next-tick error over 32 held-out groups, two directions per group and 32 ticks. Every policy observes its own earlier commands' consequences. Regressions fit three joint increments from the teacher's training frames only.

| Control | Full response (mm) | Half response (mm) |
| --- | ---: | ---: |
| Hold the receiver still | 22.471 | 22.471 |
| Current-state Jacobian teacher | 4.848 | 8.673 |
| Affine, receiving angles and their initial value | 22.523 | 22.498 |
| Affine, both arms' current and initial angles | 13.279 | 16.497 |
| Affine, receiving angles and current 3D error | 5.262 | 9.619 |
| Paired affine with the other twin's donor reading | 41.220 | 37.608 |
| Teacher with sign reversed | 495.008 | 476.274 |

For the structured regression, the 3D error comes from exactly known model geometry. It supplies information that would need an independently established source on the bench. The teacher and ordinary fitted baselines produced zero clipped commands in these trajectories. The sign-reversed control hit model limits on 1,614 of 2,048 full-response steps. The result supports testing coordinate-frame and donor-identity wiring before interpreting a learned bimanual task score.

The repeat reader uses single-arm FK, a separately evaluated Jacobian inverse, the original seeds and an independent SVD fit. It reconstructed 8,192 teacher transitions and 28,672 held-out transitions from the 14 control conditions. The plants here are prescribed kinematic responses with fixed wrists and jaws. There is no contact, object, physical calibration, camera acquisition or measured servo behavior in this experiment. [Source plant](../../src/kedalion/sim/relative_motion.py)
