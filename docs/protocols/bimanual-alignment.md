# What can the receiving arm infer about the donor position?

Before a handover, a controller could use the vector from its receiving gripper to the donor. This study asks how much information the receiving arm's encoders contain about that vector. The target is the difference between the two named gripperframe site positions in model-world metres. The study uses FK only. Jaw contact, payload support, collision clearance and a completed handover each need different evidence.

## Matched donor intervention

The pinned SO-101 model is composed twice with the left base at the world origin and the right base 0.4 m away on negative Y, both at zero yaw. The base arrangement is the synthetic fixture from the bimanual composition test. For each group, a seeded draw supplies the joint angles of a pair of arms from the middle half of their model limits. Two alternatives share the exact receiving-arm observation and five donor coordinates. Only donor shoulder pan changes, from the midpoint minus one eighth of its model range to the midpoint plus one eighth. The two alternatives are equally weighted. All 192 groups are retained, including poses that could be unsuitable for motion.

The training split contains groups 0–127 and the evaluation split contains groups 128–191. Every split is by whole twin group. The receiver-only regression sees six joint angles. The two paired regressions also see the six donor angles. A separate calculation reconstructs the target from single-arm FK and the given base translation. The learned baselines have no input from the evaluation targets during fitting.

## Held-out geometry

For targets separated by distance *d*, any identical estimate for both alternatives incurs mean Euclidean error of at least *d*/2. Their midpoint attains the minimum for both mean distance and RMS distance. This gives an information limit specific to the generated twins, independent of the regression method.

| Predictor or control | Mean Euclidean error over 128 examples |
| --- | ---: |
| Best possible identical estimate within each pair | 135.406 mm |
| Receiver-only affine regression | 247.879 mm |
| Paired affine regression | 113.521 mm |
| Paired quadratic regression | 92.671 mm |
| Swapping the real donor twin | 270.812 mm |
| Separate single-arm FK with the supplied base transform | Below 3.4e-14 mm on average |

The quadratic fit had rank 90 for 91 columns. The two-valued donor pan makes its squared term constant. A second SVD calculation reproduced all 384 held-out regression predictions. Moving the synthetic right base by (20, −10, 15) mm changed the target by the opposite vector at every tested posture. The result supports retaining donor-state or independent scene observations and per-session base-frame evidence in any physical investigation. It provides no measured rig transform, target accuracy or acceptance threshold for a real transfer. The jaw contact location remains separate from the gripperframe site. [Bimanual model](../../src/kedalion/sim/model.py) · [Source and scoring](../../src/kedalion/sim/bimanual_alignment.py)
