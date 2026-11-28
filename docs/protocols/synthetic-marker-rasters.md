# Can saved synthetic images recover both gripperframe sites?

This offline study reconstructs donor-minus-receiver displacement after finding
two artificial colors in lossless RGB frames. A model-space gripperframe can
lie inside an image’s field of view while the bench or arm blocks the marker.
Reconstruction errors therefore need the number of attempted poses alongside
the number that yielded both sites.

| Wide-view case | Complete poses | Complete twin groups | Mean displacement error on complete poses |
| --- | ---: | ---: | ---: |
| Original RGB, true virtual calibration | 8 of 16 | 4 of 8 | 0.771 mm |
| Same images, +1° second-view calibration error | 8 of 16 | 4 of 8 | 7.237 mm |
| Opaque blocker in the second view | 0 of 16 | 0 of 8 | Unavailable |
| Second donor-colored patch in the second view | 0 of 16 | 0 of 8 | Unavailable |

Each clean camera frame yielded a unique donor in 12 of 16 poses and a unique
receiver in 12 of 16 poses. The four donor-missing poses differ from the four
receiver-missing poses. In every missing case the corresponding marker sphere
lay wholly below the model’s table plane in the unfiltered generated posture.
These counts describe this finite pose set.

## How the pixels were obtained

The two-arm model runs in MuJoCo 3.17.0 at a synthetic base placement. Two
virtual pinholes cast CPU rays through a 640×480 pixel grid against the
pinned SO-101 visual meshes and the table. Two 12 mm-radius synthetic spheres
sit at the corresponding gripperframe sites. Each pixel takes the color of
the closest surface at positive depth. This produces flat material colors
without lighting, image noise or lens distortion. The native macOS graphics
renderer could not initialize in the device-denying test environment. The CPU
ray path generated the research images from the model geometry.

A fresh process receives pseudonymous PNGs and a key of two exact RGB colors.
It searches the entire decoded image with 8-connected components. One
component yields its pixel centroid. Zero or multiple components yield explicit
statuses. The process has no sampled poses, target pixel coordinates or camera
parameters among its study inputs. A third process joins detections to the
source PNG digests and triangulates the resulting centroids. A missing
correspondence leaves the attempted pose in the denominator.

The opaque blocker hid the donor in all 16 planted second views. A second
donor-colored patch produced 12 ambiguous components cases and four sole
false candidates when the original donor was invisible. A single connected
component alone cannot establish marker identity. Real camera acquisition,
occlusion frequency, correspondence under real lighting and learned visual
features require other experiments.

The [previous point-projection study](virtual-stereo.md) includes all 128
matched poses. Its narrow-view, planted +1° calibration comparison gave a
mean RMS reprojection error of 0.194 pixels alongside a mean 3D point error
of 2,392 mm across 256 site reconstructions. Good pixel agreement alone gives
little evidence for metric accuracy when the viewing rays are nearly parallel.
