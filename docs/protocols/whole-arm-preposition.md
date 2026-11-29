# Can the arms reach a separated pre-contact pose?

All 12 tested layouts had a model route to a pre-contact pose with the receiver withdrawn 116 mm. Four also had a route at 58 mm. The current jaw clearance rejected every original common-gauge terminal. These findings support a narrower simulated prepositioning task while the handover itself remains unresolved. [Common-gauge study](whole-arm-gauge-feasibility.md)

## Matched geometry and results

Each layout retains the same synthetic bases, fixed jaw angles and receiver orientation. The offset moves the receiver along the ray from the gauge center to the receiver's fixed gripper-body origin. An offset of 58 mm equals one modeled gauge diameter. Surface-to-surface clearance is a separate measurement. The cohort uses four shared orientation IDs at each of three tip origins, so counts are descriptive.

| Receiver displacement | Exact pose branches / 96 | Clear terminals / 96 branches | Passing refined routes / 288 scheduled coarse routes | Layouts with a passing refined route / 12 |
| --- | ---: | ---: | ---: | ---: |
| 58 mm inward control | 66 | 0 | 0 | 0 |
| Original common-gauge pose | 55 | 0 | 0 | 0 |
| 29 mm outward | 55 | 0 | 0 | 0 |
| 58 mm outward | 47 | 6 | 11 | 4 |
| 116 mm outward | 50 | 34 | 74 | 12 |

At 58 mm outward, orientation 263 passed for all three tip origins and orientation 256 passed for tip 1. At 116 mm, all four orientations passed at every tip origin. Eight warm-started branches per fixture preserve the original search attempts, including misses. Choosing only the smallest pose residual missed two layouts at 116 mm. Among the 50 exact branches there, 16 still violated the table-link class and 8 had same-arm penetration. These categories overlap.

Each approach either moves donor first, receiver first or both together. A return follows the identical path in reverse. At 58 mm outward, the three approach orders yielded 3, 4 and 4 refined witnesses respectively. At 116 mm they yielded 26, 24 and 24. Every successful coarse path was rechecked at 257 configurations. An independent audit reconstructed all 115,445 sampled configurations and scores, independently re-evaluated 42,415 distinct configurations with the unfiltered checker, checked first-failure pair identities and replayed every claimed fine route. The full repeat was byte-identical.

The table includes only exact finite-search witnesses with current four-family cage responses of OK or SLOW and no native model penetration at any reported sample. The jaw gap of exact branches ranged from 19.5 to 47.9 mm at 58 mm outward and from 68.1 to 100.4 mm at 116 mm outward. SLOW requires appropriate pacing in any separate timing study. The arms have no payload in this kinematic study. It supplies no runtime timing, continuous clearance, physical alignment, contact, retention or object-transfer evidence. A candidate prepared at stand-off still faces the original HOLD when approaching the common-gauge terminal.

The proposal directory `continuation-review/whole-arm-standoff` contains the frozen protocol, complete branch population, raw model joint vectors, sampled class distances, native contact counts and pair witnesses, reader script, audit and reproduction commands. The deployed thresholds and the owner's pending measurement steps retain their existing values and sequence.
