# Does touching both jaws imply an object stayed in place?

A virtual sphere moves freely near two immobile copies of the pinned SO-101 jaw collision surfaces. The starting poses come from the [nominal-width experiment](jaw-width-gauge.md). This study observes the sphere’s center, velocity and signed forces at every integration step. A positive normal force on both sides and a small final displacement are separate observations.

The factorial study uses the three 58 mm tip crossings, two sphere placements, two masses from the D-04 design cases, four gravity vectors, two friction settings and five surface interventions. Each of the 480 conditions runs for 200 native steps at 5 ms. Only the sphere is dynamic. The jaws remain at the initial model pose. The scene omits the table so that a landing on the table cannot appear as jaw support.

| Same 120 g sphere at its tangent location, native downward gravity | Final displacement after one second across three tip-pair origins | Native steps with force on both sides, out of 200 |
| --- | ---: | --- |
| Both jaws, inherited model friction | 0.63–0.85 mm | 199, 200, 199 |
| Both jaws, zero friction setting | 3.42–4.21 m | 2, 6, 6 |
| Both jaws removed halfway, inherited friction | 1.239 m | 99, 100, 99 |
| Both jaws absent from the start | 4.930 m | 0, 0, 0 |

All 96 pairs comparing continuous support with halfway removal had identical arrays up to the intervention. Across all original conditions, 72 had bilateral positive force that ended before the final step, 24 had bilateral force on the final step, and 384 never had bilateral force. Those counts describe related model conditions. They do not estimate the probability of a physical grasp.

The audit re-integrated all 96,000 steps directly and checked free fall, the summed contact impulse and the recorded velocity change. At the stock solver settings, the stored iterative acceleration estimate differed from force-derived acceleration by up to 0.00394 m/s². An independent integrator/solver comparison resolved that discrepancy at tighter numerical convergence. The primary results retain the original model settings. Finite arm stiffness, actual pad material, replica geometry, the docking fixture and the real payload remain unmeasured.

For a local developer, `kedalion.sim.jaw_object_support.JawObjectPlant` builds a read-only derived scene from the pinned XML. Its `rollout` method takes the initial sphere center, gravity, enabled jaws, contact setting and native step count. `summarize_support` reports time spent in bilateral contact, the longest sustained interval, impulse and displacement after the last such observation. No physical gate consumes these values.
