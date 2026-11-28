# Where are the jaw tips when the giver begins opening?

A three-tick command cadence moved the first simulated donor opening one tick
later than per-tick replanning in this fixture. The distance between the moving
jaw tips at that instant increased in some conditions and decreased in others.
The event records preserve both the geometry and the timing needed to explain
that difference. This is a sim-only kinematic experiment.

## The measured event

Two copies of the pinned SO-101 model share a world frame. The left base is at
the origin. The right base is translated by (0, −0.4, 0) m with zero relative
yaw. Each arm has a synthetic approach posture whose gripperframe origin
reaches the stipulated world point (0.14, −0.20, 0.15) m. The approach targets
come from bounded least squares with wrist roll held at zero. They describe
this artificial arrangement. The bench base transform, joint map and grasp
remain separate measurements. [Model composition](../../src/kedalion/sim/model.py)

At each command issue, both arms target halfway between their own quantized
joint angles and their respective approach postures. The paired commands are
held for one or three ticks. A simple per-arm response moves all six continuous
model angles either all the way or halfway to each applied command. Observations
round to an angular lattice of 2π/4095 radians. Only forward kinematics is used
to turn continuous joint states into world points. Contact and load play no role.

The receiver is asked to begin closing at the first issue on or after tick 6.
The nominal donor opens at the first issue on or after tick 8. A planted
early-opening condition requests tick 5. The measured opening is the first
update with positive donor jaw displacement. Receiver closure onset is the
first update with negative receiver jaw displacement. Both sides change role
across trials. Every condition uses the same 16 seeded pairs of starting
postures.

The primary vector runs from the receiver's moving-tip sphere centre to the
donor's moving-tip sphere centre immediately after the donor starts opening.
Each sphere is named `moving_jaw_sph_tip2` with the arm prefix. The record
includes its world XYZ vector and norm, both `fixed_jaw_sph_tip2` centres, both
`gripperframe` origins, and the left-minus-right site vector immediately before
and after that update. Sphere-centre separation does not measure surface
clearance or whether an object is supported.

## Results

The nominal donor started moving on ticks 8 and 9 for one- and three-tick
cadences, respectively. The receiver started moving on tick 6 in both. The
nominal signed onset gap therefore grew from two to three ticks. Under the
planted early command, the donor started on tick 5 with per-tick commands and
on tick 6 with three-tick commands, coincident with the receiver beginning to
close. Neither coincidence nor movement order establishes a successful transfer.

Each entry below reports mean centre-to-centre distance in mm at the observed
donor-opening event over the same 16 seeds and nominal schedule.

| Slower response | Donor | Per tick (mm) | Every third tick (mm) | Paired change (mm) |
| --- | --- | ---: | ---: | ---: |
| Neither arm | Left | 57.40 | 57.02 | −0.38 |
| Both arms | Left | 21.81 | 25.03 | +3.21 |
| Left only | Left | 43.47 | 42.54 | −0.92 |
| Right only | Left | 46.38 | 49.08 | +2.71 |
| Neither arm | Right | 58.70 | 59.23 | +0.53 |
| Both arms | Right | 24.58 | 29.34 | +4.77 |
| Left only | Right | 39.93 | 44.64 | +4.71 |
| Right only | Right | 51.23 | 51.37 | +0.14 |

One- and three-tick rows are sampled at their respective release onsets.
The event contrast includes differences in commanded trajectory and in the
time of observation. The numerical signs depend on the chosen synthetic
arrangement and jaw angles. A smaller value cannot establish a preferable
grasp or permission to change the bench controller.

Two separate runs reproduced the events, joint arrays and reports byte for
byte. An independent reader replayed all 7,168 paired updates across 512
trials and checked 6,144 world points using separate single-arm forward
kinematics plus the declared base translation. Maximum disagreement in any
coordinate was 1.12e-16 m or less. [Synthetic controller and event geometry](../../src/kedalion/sim/bimanual_transfer_timing.py) ·
[Task 1 evaluation](evaluation.md)

## Comparing the same tick

After the primary results were known, a second analysis aligned the two
trajectories at both release ticks. For the left donor with the right arm at
half response, the +2.71 mm event contrast comprises −14.55 mm between the
two modes at tick 8 and +17.26 mm from tick 8 to tick 9 along the cached
trajectory. An equally valid decomposition compares both modes at tick 9
(+0.05 mm) and then adds the replan trajectory's change from tick 8 to tick 9
(+2.65 mm). Values are rounded separately. The two paths give the same
unrounded event contrast. Their differing terms illustrate how assigning a
single magnitude to observation timing depends on the chosen reference path.
The post-hoc analysis retained both decompositions of distance and XYZ for all
256 paired comparisons.
