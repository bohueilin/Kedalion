# Stereo pairing when the donor and receiver move

Two views can agree geometrically and still describe different moments. In a
software study using the pinned two-arm model, a causal extrapolator corrected
part of this timing error for continuous perfect keypoints. It amplified
pixel rounding on the same source motion.

The population contains 32 held-out groups, each with two donor-direction
twins and 32 decision slots. The first ideal camera exposes and delivers at
the decision tick. The second exposes half a tick out of phase and, in the
comparison below, arrives one full tick later. One tick is 1/30 synthetic
second. The most recent second-camera exposure is therefore 50 ms old at
the decision. The original stored proximal joint trajectories supply the
integer-tick poses. Synthetic half-tick observations use forward kinematics
at the midpoint of adjacent joint vectors.

| Method | Slots with paired estimates out of 2,048 | Continuous pixels, mean displacement error | Rounded pixels, mean displacement error |
| --- | ---: | ---: | ---: |
| Most recent arrived second view | 1,920 | 2.333 mm | 3.009 mm |
| Extrapolate from two distinct arrived exposures | 1,856 | 0.744 mm | 3.958 mm |
| Retrospective interpolation with later deliveries | 1,920 | 0.083 mm | 1.558 mm |

Error columns use the **same 1,792 slots** where all three methods returned
an estimate. The per-method count uses all attempted slots. Online methods
had no source from after the decision. The retrospective result used receipts
up to 50 ms after the decision. An identical pixel at a repeated publication
keeps its original exposure time and supplies no second velocity sample.
An unknown exposure or an unmatched returned frame explicitly withheld 192
causal queries in each planted run. A static continuous-point control and
a synchronous continuous-point control recovered truth to floating-point
precision.

`kedalion.sim.temporal_pixels` records source IDs, capture and arrival times,
weights, effective age, receipt lookahead and reasons for unavailability.
Its timestamps are synthetic exposures and separately scheduled arrivals.
The lab's [host return and identity records](latency-components.md) describe
a post-processing host timestamp. Attributing it to a pixel array requires
an identity match. Those records cannot establish the exposure times used
here. This study uses ideal correspondences from model sites. It makes no
observation of camera hardware, calibration, clock synchronization, image
arrival variability, pose visibility or real control performance.
