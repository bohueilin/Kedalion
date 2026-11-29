# Does the native actuator model track a pre-contact route?

All 84 routes with interval-covered S9 geometry received their final outbound command at both simulated speeds. On the faster tape, five actual trajectories entered HOLD during the last command slot. At one quarter of that speed, all 84 reached the dwell and completed their return. Issuing the last command is therefore insufficient evidence of actual arrival in this model. [How the routes were selected](preposition-interval-bounds.md)

| Plant and tape | Final outbound goals issued | Full outward slots and returns completed | Actual worst-marker error at end of outward slot, median / maximum | Actual worst-marker error after 1 s dwell, median |
| --- | ---: | ---: | ---: | ---: |
| Exact joint interpolation, fast | 84/84 | 84/84 | <0.001 / <0.001 mm | <0.001 mm |
| Native actuators, fast | 84/84 | 79/84 | 1.466 / 4.598 mm among 79 | 0.231 mm among 79 |
| Exact joint interpolation, slow | 84/84 | 84/84 | <0.001 / <0.001 mm | <0.001 mm |
| Native actuators, slow | 84/84 | 84/84 | 0.302 / 1.221 mm among 84 | 0.231 mm among 84 |

The same 79 routes completed both native tapes. Slowing reduced the worst-marker error at the end of the outward slot on all 79, by a median 1.264 mm. Their error difference after the dwell was negligible on this model. The five faster refusals occurred on orientation 257 at the 116 mm stand-off, across all three tip origins. Four crossed the inter-arm threshold and one crossed the table-link threshold. The first observations were 0.084–0.328 mm inside HOLD, 20–30 ms into the last 33.3 ms slot, with no native penetrating pair at those points. Each of the 16 eligible layout–offset combinations retained at least one completing fast route.

A separately preregistered route had an unresolved static interval. Its exact-coordinate controls completed, and its actuator runs entered table-link HOLD at both paces during the last outward command. This route has its own denominator. Three neutral static gravity baselines completed with approximately 0.00268 mm final relative-marker drift after 128 modeled slots.

## What the comparison measured

Each pair shares the initial coordinates, pinned full model and exact effective goal tape until refusal. The two tapes take 128 and 512 outbound slots at 30 Hz, wait one second at the target and reverse the same path. Both use the half-speed allowance throughout the route, including poses where S9 reports OK. The model integrates ten steps per slot at 300 Hz. The study checks current and proposed geometry before requesting a goal, and actual geometry at each substep. The first HOLD or native penetration ends that trace. The four-marker metric reports the relative translation and orientation of the two fixed gripper bodies.

Stock MuJoCo actuators have modeled force limits and soft joint constraints. Among covered routes, 61/84 fast traces and 53/84 slower traces crossed at least one XML joint range in actual model coordinates. Peak excursions were 0.418° and 0.167° respectively. Some native actuator was at its configured force limit on 204,360/232,326 fast and 293,397/885,360 slow substeps. These measurements describe the model dynamics. The real servo torque, tracking accuracy, base poses, speed caps, calibration, contact and object custody remain unmeasured.

The proposal directory `continuation-review/stand-off-actuator-tracking` contains matched command tapes, all joint and force traces, refusal pair identities, continuous task residuals, a separate mechanical-limit reduction, direct-integration audit and reproduction commands. An independent replay verified all seven actual refusals and reproduced 223,083 state/velocity/force frames bytewise across 37 selected native traces. No physical procedures were run.
