# Blinded RGB feedback for relative motion

In this synthetic task a donor arm moves and a receiver tries to preserve the starting vector between their gripperframes. The same fitted affine controller ran on six observation conditions. With exact stereo correspondences its mean next-step error was 3.97 mm. Locating two colored markers in actual mesh-rendered images gave 6.76 mm. A single missing view made the controller hold. A wrong object carrying the donor color remained actionable in every affected frame.

| Observation condition | Model queries / executed decisions | Mean next-step error, full path | Mean next-step error, intervention ticks | Relative observation error on usable intervention ticks |
|---|---:|---:|---:|---:|
| Exact projected correspondences | 256 / 256 | 3.97 mm | 3.88 mm | <0.001 mm |
| Clean RGB | 256 / 256 | 6.76 mm | 7.07 mm | 5.36 mm |
| Donor blocked in the plus view | 192 / 256 | 8.59 mm | 13.44 mm | No usable ticks |
| Donor absent in both views | 192 / 256 | 8.59 mm | 13.44 mm | No usable ticks |
| Second sphere carries donor color | 256 / 256 | 10.16 mm | 19.52 mm | 19.79 mm |
| Donor replaced by displaced sphere | 256 / 256 | 14.55 mm | 36.55 mm | 37.72 mm |

The population comprised four existing held-out starting configurations, each exercised with both directions of donor motion for all 32 ticks. Each intervention ran on ticks 8 through 15, giving 64 affected decisions per condition. Full response applied the range-clipped joint increment before scoring the next state. Each condition followed its own feedback path. The eight stationary setup observations established the reference for each condition. In either loss condition every episode held for eight ticks and reacquired at tick 16. All 128 missing observations remained in the tracking-error denominator.

## What crossed the boundary

Two synchronized, predeclared 160 × 120 virtual cameras observed the pinned SO-101 model and table through MuJoCo 3.17 CPU mesh ray casts. The study used 12 mm radius marker spheres, a synthetic right-base translation of (0, −0.4, 0) m and zero yaw. The receiver's three proximal joint angles came from simulated proprioception. The controller saw those angles and the reconstructed change in relative site position. The exact-correspondence control used the same triangulation and controller.

The renderer sent height, width and raw RGB bytes for one anonymous view to a separate process. That process read only a static color legend and the submitted pixels. A file-access probe confirmed that the detector’s sandbox denied read access to the scene input. Each reply contained the frame digest, component count, pixel count and a centroid when exactly one eight-connected color component existed. The control path accepted a stereo pair only when both marker centers could be reconstructed. Unavailable observations produced a zero increment.

The renderer submitted 2,560 views. There were 1,716 distinct losslessly archived rasters. An independent replay regenerated every submitted view from recorded joint poses, counted pixel components with a separate algorithm, triangulated with closest-ray midpoints and recomputed every command and next-state error. Across 1,536 executed decisions it recovered 1,408 policy queries and 128 holds. Each coordinate of the audited next-state error agreed within 2.2 × 10⁻¹⁵ m.

A separate post-primary ablation rendered each donor sphere alone at the same pose in all 128 duplicate-condition views from the intervention. Both spheres contributed exclusive pixels in every image. In 24 images their single-sphere masks overlapped. In the other 104 images the disjoint masks touched under eight-connectivity. The detector returned one component in all 128 views. Two-view agreement and one connected component therefore leave an identity ambiguity under this fixture.

The geometry, palette, lighting model, camera mounts and synchronous exposure are synthetic. These results cover four starts and one affine controller in free space. The next comparison can hold the same images fixed and test whether visually distinct marker identities resolve the planted duplicate while retaining coverage on clean views. Device commissioning, image performance on the rig and physical handoff remain owner procedures.
