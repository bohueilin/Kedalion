# Task 1 model placement study

**Sim-only.** The question is whether a five-joint receiving follower can hold a marked tool at a fixed dock and turn it past the mark, and which previously solved two-arm handover locations have positive cage and static gravity margins. The earlier whole-arm study found a cage violation at every tested common-gauge terminal. This study locates those terminals in the same world coordinates and adds a 120 g static point load. [Whole-arm gauge](whole-arm-gauge-feasibility.md) · [Separated preposition](whole-arm-preposition.md)

## Fixed before sampling

Use the pinned Table 9 dual SO-101 model and MuJoCo 3.17.0. The left base is the world origin. The right base is at (0, −0.4, 0) m with zero yaw. Both jaws keep the tip-1 tangent opening from the parent study for docking. Use the original opening for each handover case. Dock targets use world x in {0.10, 0.18, 0.26} m, y in {−0.42, −0.34, −0.26} m and z in {0.06, 0.12, 0.18} m. These 27 discrete target centers sample the receiver side of the fixture. Interpolation into a continuous envelope requires additional evidence.

The dock proxy holds the receiving gripperframe site at target XYZ, with site +X vertically down and transverse site +Y indicating the mark angle in the world XY plane. Zero points along world +X. The donor remains in its zero body-joint posture. Solve five receiver hinges inside the XML limits at −10°, −5°, 0°, +5° and +10°. This provides an in-sector start and a signed crossing. The unknown real replica-to-jaw transform and dock pose remain open. For each center, start three branches at native zero, joint-range midpoint and the first uniform draw of the earlier fixed seed 1904. Warm-start each successive angle on its own branch. Retain misses. A finite solver miss leaves that target unresolved.

Replay 17 equally spaced joint configurations on each successive turn segment including both endpoints. For a dock geometry witness require, at every sample, site position error ≤1 mm and orientation error ≤1° relative to the linearly interpolated target angle, positive body-joint distance to each XML stop, positive clearance above each shipped cage HOLD threshold and no native penetrating contact. The 1 mm and 1° bands are numerical tolerances for this proxy. They set no physical mounting or seating tolerances. The turn begins inside ±15° and ends on the other side of zero. Approach, fixture interference, insertion depth, locking force and the trajectory from handover to dock remain outside this turn-only test. Preserve separate geometry-only and geometry-plus-load counts.

Use the 24 selected cooperative common-gauge layouts in the pinned parent report, including intersecting controls. For each best branch reconstruct the virtual gauge center from its donor-body coordinates and evaluate the reported terminal. Carry forward its numerical relative-pose witness. Check the cage and joint margins again. Try full payload on the donor, then full payload on the receiver, as two independent static load bounds. A jointly favorable handover terminal must pass both load assignments and all geometry checks. Retain the results for each layout and keep correlated tip origins explicit. Separated stand-off positions do not complete the transfer. [Handover observations](custody-seating-observations.md)

Use the replay gate's static equation at zero velocity, native bias plus the transpose of the load-site position Jacobian times the support force opposing gravity. Use 0.120 kg at gripperframe and report the smallest difference between the configured 0.98 N·m rating and absolute modeled shoulder-lift or elbow-flex torque across both arms. Require a strictly positive difference. Report the minimum XML joint margin, minimum clearance above a HOLD boundary, native penetrations and torque margin separately. Saturated cage queries provide a lower bound on distance. Use an FK-derived pose as a positive solver control and a target 2 m above it as a negative control. Neither enters the target populations.

Record individual branches, sampled joint vectors, target angles, calculated margins, tool errors and locations outside the repository. Publish a discrete map by height and a handover terminal table or grouped map. A recommended full-task placement needs both a jointly acceptable handover and dock, a connecting route, and evidence for object support and target-specific seating. Missing any of these leaves the full-task placement unresolved. Physical bases, actuator derating, center of mass, contact, seating, calibration and the mass audit require separate measurement. [Mark observability](docking-angle-observability.md) · [Task milestones](task1-milestones.md)

## Results

Five of 27 discrete dock centers passed the geometry and 120 g load checks. All five lie in the lowest plane. The table lists passing x coordinates for each sampled row, in meters in the registered world frame. A dash means no passing branch at the three tested x coordinates.

| y (m) | z = 0.06 m | z = 0.12 m | z = 0.18 m |
|---|---|---|---|
| −0.42 | 0.18, 0.26 | — | — |
| −0.34 | 0.18, 0.26 | — | — |
| −0.26 | 0.18 | — | — |

All 24 cooperative handover terminals violated the cage in the static terminal check. Across the eight layouts for each tip, clearance relative to the limiting HOLD boundary ranged from −57.6 to −19.4 mm for tip 1, −84.0 to −20.1 mm for tip 2 and −59.2 to −20.1 mm for tip 3. Both numerical controls behaved as registered. The five isolated dock witnesses support further model study. None of the tested combinations supports a full-task placement recommendation. These deterministic grid and branch counts describe the sampled model only. The study did not test a connecting path, physical seating or real actuator margin.

Raw report SHA-256: `34880c148d393c4f2dc812de8bfdfe9d1b9cf83fa62875c985422000ba90063f`. The report binds the 27 branch files by digest.
