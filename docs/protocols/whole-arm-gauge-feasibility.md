# Can two complete arms realize the paired-jaw layouts?

Both full SO-101 models can realize the relative placements when both arms move. The current cage issues HOLD at every realized common-gauge terminal. This includes 12 layouts whose jaw surfaces are strictly separated. Of those 12, 11 also finish without a native penetrating contact anywhere on the modeled arms or table. A positive jaw gap and a permitted terminal answer different questions.

## Results

The held-out gauge survey supplied four separated and four intersecting rotation IDs at each of three tip origins. Tip origins repeat each rotation and share geometry. The 24 layouts are a fixed subset, with no claim about the frequency of these outcomes on an assembled bench.

| Original layout and solver | Layouts | Relative pose reached | Terminal HOLD | Both sampled legs clear of HOLD and native penetration while reaching target |
| --- | ---: | ---: | ---: | ---: |
| Separated jaws, donor fixed at neutral | 12 | 0 | 0 | 0 |
| Intersecting jaws, donor fixed at neutral | 12 | 0 | 0 | 0 |
| Separated jaws, both arms adjustable | 12 | 12 | 12 | 0 |
| Intersecting jaws, both arms adjustable | 12 | 12 | 12 | 0 |

All gauge starts were OK and free from native penetration. The anchored donor searches missed by 207–389 mm in the worst frame marker. A collision-free sampled route to one of those approximate endpoints provides no route to its intended target. Eight finite starts per case leave other anchored solutions unresolved.

The independent jaw-only calculation covers all 256 held-out rotations at all three tip origins. The largest signed minimum distances were 28.624, 25.190 and 25.196 mm respectively. The current gripper-to-gripper HOLD threshold is 40 mm while the observed demonstration minimum is pending. A rigid motion of both assemblies preserves their jaw distances. Thus every exact terminal in this 768-entry finite census is below the current threshold, regardless of IK branch. This result does not extend to unsurveyed orientations or other geometries.

## What the replay checked

- MuJoCo 3.17.0, pinned SO-101 meshes, complete arms, synthetic right-base translation (0, −0.4, 0) m, zero yaw. Each paired layout fixes both jaws at the source model angle. The 58 mm virtual gauge defines the relative pose. There is no physical object or simulated support force in this analysis.
- Four affinely independent points encode the relative pose of the fixed gripper bodies. The search keeps all hinges in their XML ranges. A numerical witness has maximum point residual at most the square root of float64 machine epsilon, expressed in metres. This is a solver convergence criterion.
- A separate pair of within-range FK targets was recovered under both solver modes. Only the anchored control passed the full native-contact and cage route. The chosen cooperative control branch has same-arm penetration despite an OK cage response. Both distant translated control targets were missed. These controls use different geometry and have separate denominators.
- Each best candidate has 129 configurations across donor positioning, receiver approach, donor withdrawal and receiver return. An independent audit replayed both single-arm frames for 416 candidate solutions and the unfiltered four-family cage and MuJoCo contacts at 4,589 distinct states among 6,708 samples. Checking every other sample provides a nested grid comparison. Native contacts include same-arm, inter-arm and table penetration. Distances in cage summaries saturate at the 80 mm query limit.
- These are finite joint-linear samples. Between-sample collisions, timing, acceleration, torque, physical base placement, identified unit maps, demonstration clearance and custody remain unresolved. Handoff step 1 and all owner procedures retain their existing status.

The study envelope is in the proposal's `continuation-review/whole-arm-gauge` directory. It includes the sealed design, bound source IDs, joint coordinates for every tested branch, paths, contact witnesses, independent audit and reproduction commands.
