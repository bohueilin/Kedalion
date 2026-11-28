# Gripperframe position error and relative-motion control

The controller uses the change in donor-minus-receiver separation. If the measured donor point is always translated by the same vector and the measured receiver point always translated by its own constant vector, both translations subtract out at the episode anchor. An offset attached to a rotating gripper can change direction during the motion. A mismatch between the observation axes and the controller axes can corrupt the feedback even when the points themselves are represented exactly.

The study ran 43 observation conditions on the original 32 held-out twin groups with the frozen structured affine controller and damped IK teacher, at full and half response. The only changes were to the observations shown to each policy. The marker-offset distance of 15 mm and base-rotation angle of 2° are illustrative stress inputs drawn from the numerical example in appendix Table 9, kill criterion 1. Every positive and negative site-axis direction was evaluated on each arm independently and on both in opposition.

| Input to the structured affine controller | Mean true next-tick error at full response | Largest point or signal effect in these cases |
| --- | ---: | --- |
| Exact geometry | 5.262 mm | Zero observation bias |
| Constant world translations on either or both arms | 5.262 mm | Individual points shifted 15 mm. Anchored displacement bias canceled to numerical precision. |
| Common world basis rotated and converted back for control | 5.262 mm | Point positions and controller inputs recovered exactly. |
| Body-fixed offsets, 18 cases | 5.059–6.194 mm | Maximum anchored signal bias 7.778 mm with 15 mm offsets. |
| Base rotations, 18 cases | 5.320–5.672 mm | Maximum anchored signal bias 4.989 mm. Peak absolute point error across these cases reached 18.319 mm. |
| Exact points in a rotated basis, consumed as the original axes | 247.741 mm | The controller clipped 870 of 2,048 requested steps at model joint limits. |
| Signed relative error deliberately reversed | 387.467 mm | The controller clipped 1,633 of 2,048 requested steps at model joint limits. |

For opposite offsets along local gripper X, full-response mean error increased by 0.932 mm. The paired 95% group bootstrap interval was 0.727–1.161 mm. Both point offsets had norm 15 mm. The largest anchored relative displacement bias on those trajectories was 7.778 mm. Translating, rotating a marker about its own site and rotating an arm's entire measurement frame about its own base produced different results at the same nominal scale.

**What the physical joint-map check establishes.** D-P evaluates gripperframe positions against owner measurements at named fit and held-out poses. This simulation supplied no physical measurements and changed no map or configuration. An accepted set of point measurements leaves coupled joint offsets and point accuracy elsewhere unresolved. If each gripperframe position at both the current tick and the anchor actually had error norm no greater than ε in a common frame, the triangle inequality would give a conditional relative-displacement error bound of 4ε. A finite set of validation poses cannot establish that premise for every physical trajectory.

The prospective design digest is `755c734660f822db74215cf6f0f0473fc36cf01ec95da3eed9e4dabb27a46eca`. Independent reconstruction checked all 352,256 simulated transitions, 704,512 site observations with orientations and 172 within-group comparisons. Each condition contained 2,048 decisions across 64 episodes. The exact four control archives reproduced all 48 original arrays. The study's Python-standard-library reader independently recomputes group tracking errors and sensor error statistics from the retained numerical files. [Original controller setup](relative-motion-affine.md) · [Physical position-validation procedure](commissioning.md)
