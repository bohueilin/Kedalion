# Does braking near the target help at the same command budget?

On 84 previously studied preposition routes, four native-actuator schedules each took 160 outward commands. Braking in the final quarter completed 84/84 round trips. Constant pacing and braking only at the start each completed 80/84. Braking at both ends also completed 84/84. This comparison fixes the command budget and separates the location of deceleration from slowing the whole trajectory. The cohort reuses the four rotations that motivated this follow-up. [Previous actuator comparison](preposition-actuator-tracking.md)

| Outward schedule | Outward slots | Returns completed | Actual outward-slot worst-marker error, median / maximum | Median time into the persistent static-reference band |
| --- | ---: | ---: | ---: | ---: |
| Earlier faster uniform | 128 | 79/84 | 1.466 / 4.598 mm (79 observed) | 63 ms (79 measured) |
| Uniform, matched budget | 160 | 80/84 | 1.140 / 4.636 mm (81 observed) | 60 ms (80 measured) |
| Brake near start | 160 | 80/84 | 1.492 / 4.598 mm (80 observed) | 63 ms (80 measured) |
| Brake near arrival | 160 | 84/84 | 0.227 / 0.338 mm (84 observed) | 0 ms (84 measured) |
| Brake at both ends | 160 | 84/84 | 0.225 / 0.360 mm (84 observed) | 0 ms (84 measured) |
| Earlier slower uniform | 512 | 84/84 | 0.302 / 1.221 mm (84 observed) | 28 ms (84 measured) |

All four new schedules sent the last outward command on all 84 routes. One uniform trial reached the tenth integration substep of that command and entered inter-arm HOLD at that same boundary, so its actual pose is observable even though it cannot proceed into the dwell. Every exact-coordinate control completed. All four new schedules share a one-second terminal dwell and return on the same geometric path in reverse. There is no object in the modeled arms.

## Measured settling and refusal controls

Each of the 38 distinct terminal configurations received an independent static hold from zero model velocity. The actuator model completed 37/38. The separately labeled route with an unresolved interval crossed the 15 mm table-link gate on substep four, 13.3 ms after its static hold began. It also refused on all four moving schedules. Its interval and all these refusals remain visible in the data.

For each moving route, the settling observation begins when the terminal goal is issued. A qualifying observation stays within one encoder step of the final angles of the independent one-second static reference for all ten non-jaw hinges, with at least another 0.5 s of 300 Hz observations inside the band. The angular comparison scale comes from Table 1.11 and the observation window from Table 8b. Zero milliseconds means that the first observed pose was already inside the band and remained there throughout the required window. These are modeled joint-coordinate observations. Physical settling, calibration and servo behavior still require the owner's evidence.

The proposal directory `continuation-review/stand-off-pacing` includes each refusal's actual, evaluated, requested, effective and last-issued joint coordinates, time, pair identities and signed margins. Its independent audit recalculated 1,020 settling measurements, replayed all 20 historical, new and static refusal endpoints with the unfiltered cage and reproduced 237,766 complete native state/velocity/force frames across 106 integrations. Simulated pacing supplies no motion authority.
