# How much does right-base registration affect a modeled preposition?

Changing only the simulated right-arm mount made 35 of 85 previously admissible routes encounter a modeled HOLD at one or more of 27 prescribed placements. Nine of the 16 original layout and stand-off combinations retained a fixed route that cleared all sampled placements. An admissible route can still miss the intended tool location. Under combined translation and yaw, the largest endpoint marker error was 27.625 mm.

## Frozen comparison

The 85 original routes use four synthetic gauge orientations, several whole-arm IK branches and stand-offs of 58 or 116 mm. The separate 22-fixture cohort uses 116 mm and a previously selected route maximizing sampled clearance within each fixture. It covers eight held-out rotations. An earlier stratified draw contained 32 initially disjoint fixtures, of which ten yielded no route. All 22 acquired routes are included here.

The left base and horizontal table remain fixed. Around the right base at world coordinates (0, −0.4, 0) m, apply zero or ±2° yaw, followed by zero or 15 mm horizontal translation in each of eight compass directions. Table 9 supplies these illustrative scales through its gripper-frame position comparison and proximal-offset example. The study makes no estimate of either arm's actual mount error. The same 257 joint configurations, nominal desired relative tool transform and unchanged S9 guards are used at every placement. The missing measured jaw-gap freeze leaves the current 40 mm fallback active.

| Mount scenarios | Original sampled-clear route/placements | Original continuous S9 coverage | Held-out sampled-clear route/placements | Held-out continuous S9 coverage |
| --- | ---: | ---: | ---: | ---: |
| Nominal, one placement | 85/85 | 84/85 | 22/22 | 22/22 |
| Translation only, eight | 596/680 | 16/680 | 176/176 | 32/176 |
| Yaw only, two | 162/170 | 0/170 | 44/44 | 0/44 |
| Combined, sixteen | 1,188/1,360 | 0/1,360 | 352/352 | 0/352 |

At all 27 placements, 50/85 original routes and 22/22 held-out routes remained admissible at every sample. The held-out selection favored trajectories with larger clearance. Each row is a complete matched replay of the same synthetic joint positions, and the route and placement cells share geometry.

## What the refusal measures

The first S9 refusal in 264 original route/placement cells was gripper–gripper in 140 and inter-arm in 124. There was no sampled native penetration. In 53 of those 264 paths the final sample passed despite an earlier refusal. The first veto appeared between indices 199 and 256 inclusive on a 0–256 grid. Later samples on a denied path are diagnostic evaluations of geometry. They represent no command execution.

Task error compares the right gripper body's origin and three orthogonal 58 mm markers with their intended positions in the left gripper frame. A 15 mm pure translation produces a 15 mm terminal error up to the original numerical IK residual. At ±2° yaw only, the original cohort's maximum marker error was 12.630 mm. With combined translation and yaw, the largest held-out error was 26.476 mm. The endpoint error remains continuous in the receipts. There is no additional pass threshold.

## Continuous interpretation

For each moving cross-arm family, take the smallest inherited joint-interval lower margin to its S9 HOLD threshold. A fixed planar displacement of magnitude d and right-mount yaw ψ moves any of that family's right-side surfaces by at most d + 2 R sin(|ψ|/2). The checked reach bound R is 0.578165 m after rounding up for display. It encloses every relevant right-side shape throughout the centered-hinge chain. The two table-family lower margins stay unchanged under this planar mount transform. Strictly positive margins after subtraction suffice for these four model families over the full joint interpolation.

Among the 84 nominally covered original paths, the sufficient pure-translation radii range from 0.005 to 16.849 mm, with a median of 3.399 mm. Their median pure-yaw radius is 0.337°. The 22 held-out paths have a median pure-translation radius of 9.968 mm and a median pure-yaw radius of 0.988°. Only two original and four held-out paths carry the full 15 mm pure-translation disk under this bound. A 2° yaw exceeds the computed sufficient radius for every path. Smaller continuous coverage and wider sampled success can coexist because the displacement estimate includes the full moving chain and arbitrary horizontal direction.

The experiment covers rigid planar registration of the pinned kinematic model and a uniform table plane. Unmeasured mount pose, joint maps, jaw gap and physical tracking remain open. Native same-arm contact is assessed only at the sampled poses. Vertical or tilted mounts, deforming objects, actuator dynamics during the shift and physical custody are outside this study. The complete raw distances, first-veto surface names, joint traces, placement-by-placement target errors and independent audit are in the proposal directory `continuation-review/preposition-registration`.
