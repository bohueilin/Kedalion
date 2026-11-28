# Can projected donor keypoints recover missing position information?

A receiver encoder snapshot leaves the donor’s location ambiguous in a
pre-contact handover. This software experiment supplies an ideal observation
of each arm’s gripperframe site in two fixed virtual cameras. It asks how the
angle between the two viewing rays, finite pixel resolution and a planted
calibration error change the reconstructed donor-minus-receiver displacement.

The matched population contains 64 independently generated receiver postures,
each paired with two donor-pan alternatives. The analysis uses the pinned
SO-101 model, exact site correspondences and the model-world frame with the
left base at the origin. A receiver-only predictor that gives both alternatives
the same output has a best possible mean distance error of 135.406 mm on this
population. The midpoint of the two true displacement targets attains that
bound and requires oracle access to those targets.

| Virtual observations | Near pair mean displacement error | Wide pair mean displacement error |
| --- | ---: | ---: |
| Continuous pinhole projections and true calibration | Below 0.000001 mm | Below 0.000001 mm |
| Nearest integer pixels and true calibration | 47.129 mm | 2.246 mm |
| Same integer pixels and a planted +1° second-view local-Y orientation error | 1255.801 mm | 12.191 mm |

All 128 model poses and both target sites contributed to every cell. In the
rounded-pixel condition the acute angles were 1.26° to 1.89° for the near
pair and 39.44° to 54.44° for the wide pair. Every reconstruction in the
planted rotation condition still returned a finite point in front of both
cameras. This shows how a formally solvable system can have a large physical-unit
error under the wrong virtual calibration.

## Coordinate convention and checks

Each virtual camera uses pixel coordinates increasing right and down. Its
optical frame is right-handed with +Z forward. For centre `C`, world-to-optical
rotation `R` and pixel intrinsics `K`, the back-projected ray follows
`R.T @ inv(K) @ [u,v,1]`. The solver finds the closest world point to the
rays using least squares. A missing or out-of-frame pixel, rank deficiency or
reconstruction behind a camera has an explicit outcome. A single ideal pixel
allows infinitely many depths along the viewing ray. In the planted test, two
distinct points on that ray produced the same continuous pixel to numerical
precision. Whether both points are reachable by an arm is a separate question.

The virtual rotations were checked against native MuJoCo camera axes (+Y up
and −Z forward) and an independent homogeneous projection/triangulation
calculation. Every simulated site was also checked against its parent body’s
world transform. The pinholes, synthetic base offset and +1° perturbation
are study inputs. The experiment supplies perfect gripperframe correspondence
for free. It measures no camera calibration, image detection, visibility
through physical occluders, timing, contact, real arm geometry, policy success
or servo motion. Its result motivates a separate test of actual keypoint
observability and calibration on owner-supplied images.

[SO-101 site model](../../third_party/menagerie/robotstudio_so101/so101.xml) ·
[Virtual pinhole and triangulation](../../src/kedalion/sim/virtual_stereo.py)
