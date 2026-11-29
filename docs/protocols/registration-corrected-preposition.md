# Does correcting a simulated mount restore the preposition?

When the planner received the planted right-base registration, 64/96 perturbed task–placement pairs reached the original relative tool target along a sampled-clear route. Reusing nominal commands reached that target in 0/96. Thirty-two opportunities had no admitted route under any planning condition. This finite geometry comparison measures the value of knowing a mount transform. It leaves the problem of obtaining one on the bench open.

## What changed

The roster includes all 12 original tip–orientation combinations at both 58 and 116 mm of pre-contact stand-off, including eight 58 mm tasks without a nominal route. Four new horizontal right-base translations have a 15 mm length and bearings of 22.5°, 112.5°, 202.5° and 292.5°, paired with +2°, −2°, +2° and −2° yaw. These are illustrative Table 9 scales in the model's world frame. The nominal mount provides a separate control. Each of the 120 pairs was evaluated under four planning conditions, giving 480 complete enrollment records.

The catalog comparator selected among the previously stored routes. Three systems refit eight source branch endpoints using the same cooperative IK solver and branch budget under an assumed mount. They used the nominal mount, the actual planted transform or its exact inverse, respectively. The inverse undoes the full planar rotation and translation about the same pivot. Every planner selected a route before the actual model was scored. For each goal-solving candidate, the planner checked the terminal and three motion orders, screening 65 poses and then 257. Selection maximized the least sampled S9 margin and used branch and order indices to break ties. A withdrawn plan remains in the denominator.

| Planning condition, four shifted placements | Opportunities | Route and numerical target | Route clear, target missed | Route and target missed | No plan |
| --- | ---: | ---: | ---: | ---: | ---: |
| Frozen nominal commands | 96 | 0 | 51 | 13 | 32 |
| Refit using nominal mount | 96 | 0 | 51 | 13 | 32 |
| Refit using planted mount | 96 | 64 | 0 | 0 | 32 |
| Refit using inverse transform | 96 | 0 | 51 | 13 | 32 |

At the nominal mount all four conditions yielded 16/24. The catalog and nominal refit selected identical routes for every served task. At shifted placements, correct refitting recovered the 13 catalog paths with a modeled HOLD, and restored the relative target on another 51 paths where geometry checks alone had already passed. None of the 32 missing opportunities gained a route. They comprise eight 58 mm tasks at each placement. Their search found numerical target solutions, but no admissible terminal among the eight source branches. The 116 mm cohort completed 48/48 under matched refitting.

## Size and meaning of the error

The nominal plan's worst-marker endpoint error among 64 served shifted pairs ranged from 10.386 to 22.138 mm, with a median of 16.484 mm. Inverse correction increased that error in all 64 pairs, to a median of 33.587 mm and a maximum of 44.325 mm. The median paired ratio was 1.994. Despite the identical aggregate guard counts, only the continuous residual exposes the size of the inverse error. Refit with the planted transform reached the existing numerical solver precision on all 64 served pairs. Its largest residual was 0.0000131 mm.

Task error uses the original left-relative right gripper transform, represented by its origin and three orthogonal markers at 58 mm. The numerical test is the established floating-point IK termination precision. It provides a software consistency check. The experiment sets no physical tolerance. The 257-pose route check uses the existing S9 and native penetration checks, with the 40 mm jaw fallback and synthetic, unmeasured base geometry. Each native contact and clearance comparison is kinematic and sampled. Tracking lag, bench registration uncertainty, contact custody and the owner gates remain open.

The proposal's `continuation-review/registration-correction` directory retains source and model pins, every search result, planning selection sealed before scoring, all served joint paths, guard distances, native contact counts and actual endpoint errors, all missing plans, and the independent verification.
