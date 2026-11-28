# Can frozen controllers use a stereo estimate of relative motion?

Replacing exact model geometry with synchronized, integer-pixel stereo
increased mean tracking error by about one millimetre for each of three
trained ACT models under full response. With delayed arrivals, the controllers
responded differently. Causal linear extrapolation produced 72.10 mm of
tracking error for the structured affine controller and 10.76–11.66 mm for
ACT. The affine controller did better with the most recent pixels. This
sim-only result concerns the declared models, camera geometry and timing.

## What each model received

The four frozen controllers were the structured affine fit and the original
correctly labeled ACT checkpoints from three seeds. Each received the
current three receiving-arm angles, an estimate of the current displacement
error, and six constant zero inputs. Each command was calculated from that
policy's own trajectory. [Original controller study](native-relative-motion-imitation.md)

The generator provided the identity and pinhole projection of the two named
gripperframe points. The wide virtual-camera pair was fixed in the earlier
camera study. A separate synchronized setup exposure of the stationary
starting pose established the reference displacement before motion. Its pixel
precision and assumed extrinsics matched the live condition. The asynchronous
controller began with an empty live frame history. This setup supplies an
explicit initial reference that would need its own acquisition procedure on
a real system. The experiment used known point correspondences and processed
no raster image or detector output.

The first virtual view arrived at the control tick. In the skewed conditions,
the second view exposed halfway between consecutive ticks and arrived one
tick after exposure. Its midpoint pixels came from forward kinematics at the
arithmetic midpoint of the two simulated joint states. At a decision, the
controller either used the latest arrived pixels or linearly extrapolated
pixels from two past exposures. Missing observations produced a zero joint
increment. All such steps remain in the trajectory denominator. No future
capture or retrospective estimate was available to the controller.
[Exposure and arrival logic](../../src/kedalion/sim/temporal_pixels.py) ·
[Optical observations and control](../../src/kedalion/sim/stereo_feedback.py)

## Closed-loop tracking

Values are mean next-step Euclidean relative-position error in mm. The ACT
columns show the range of three prespecified seeds. Each reported condition
covers the same 32 held-out twin groups, two directions per group and 32
executed updates per episode. The query count is the number of available
estimates sent to the policy per 2,048 executed updates.

| Observation | Policy queries | ACT, full response | Affine, full response | ACT, half response | Affine, half response |
| --- | ---: | ---: | ---: | ---: | ---: |
| Direct model geometry | 2,048 | 6.76–7.02 | 5.26 | 14.33–15.42 | 9.62 |
| Continuous synchronized stereo | 2,048 | 6.76–7.02 | 5.26 | 14.33–15.42 | 9.62 |
| Rounded synchronized stereo | 2,048 | 7.66–8.03 | 6.10 | 14.82–15.98 | 9.99 |
| Rounded, second decode frame rotated 1° | 2,048 | 7.60–7.96 | 6.01 | 14.80–15.92 | 9.83 |
| Rounded, skewed latest arrival | 1,920 | 11.16–11.89 | 17.75 | 18.02–19.15 | 12.65 |
| Rounded, skewed causal extrapolation | 1,856 | 10.76–11.66 | 72.10 | 16.47–17.73 | 10.79 |
| Skewed latest with three unmatched exposures | 1,728 | 12.15–12.86 | 13.26 | 18.63–19.78 | 13.51 |
| All dynamic observations missing | 0 | 22.47 | 22.47 | 22.47 | 22.47 |

Every optical condition observed all 64 setup anchors. The latest-arrival
condition waited two ticks for its first usable dynamic estimate, while linear
extrapolation waited three. Three unmatched exposures were withheld from each
episode in the interruption case. A fresh eligible pair restored queries each
time. The archived records distinguish first acquisition from recovery after
prior availability, and frames generated from those that actually arrived
before the last decision.

Direct-geometry and all-missing controls reproduced the original controller
and hold scores exactly. With full response and extrapolated pixels, the
affine controller applied clipped proposals on 323 of 2,048 updates. Its
relative-state observation had mean error of 104.83 mm over the 1,856
available estimates on its own trajectory. At half response its observation
error was 5.45 mm and it used no clipped proposals. Estimates from different
policies therefore describe different paths. A finite observation and a
plausible timestamp alone cannot establish its accuracy.

Across all four controllers, eight treatments and two responses the study
executed 131,072 decisions. Of these, 109,568 used a policy query and 21,504
applied a zero increment due to missing observations. A separate reader
reconstructed the named world points using individual arm forward kinematics,
regenerated the source pixels, selected frames by arrival and exposure and
triangulated by the midpoint of closest rays. A second native checkpoint reload
recomputed all queried commands from the stored optical feature, including
246,528 ACT scalar outputs exactly. No camera, physical tracking
bound, manipulation milestone or hardware authority was exercised.
