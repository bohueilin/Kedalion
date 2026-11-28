# Comparing the timing of simulated PARK paths

This F-04 study reuses the initial poses, destination and configured per-motor step caps of the [original Stage 0 PARK experiment](park-path-study.md). It compares the stock per-motor slew with four hypothetical ways of coordinating the two arms. Every comparison uses identical starts. The timeout still suppresses the command on its final tick. The study evaluates the existing S9 geometry at every issued command and at three equally spaced poses between commands.

| Goal timing | Eligible paths with a sampled HOLD | Paths that timed out | Crossings seen only with this route compared with stock |
| --- | ---: | ---: | ---: |
| Stock per-motor slew | 11/54 | 0/54 | 0 |
| Both arms arrive together | 8/54 | 0/54 | 0 |
| Each arm follows a straight joint-space segment | 8/54 | 0/54 | 0 |
| Left arm completes before the right starts | 7/54 | 1/54 | 0 |
| Right arm completes before the left starts | 8/54 | 1/54 | 1 |

The original generator drew 128 starts. The 74 starts already in a modeled HOLD remain excluded from all five rows. Draw 16 developed a crossing on the right-first route that stock avoided. Draw 5 needed 301 movement ticks for either serial route; the unchanged timeout suppressed writes from tick 300 onward. A timeout truncates the evaluated path. A partial path with no crossing has no result beyond its last issued goal. The report retains those two dimensions separately. The counts describe a fixed model population.

The library function `kedalion.sim.park_route_comparison.route` returns only commanded positions and tick numbers. Model-space interpolation, static distances and nominal time remaining for settling do not determine what a real arm will do with payload, momentum or an obstruction. The owner’s F-04 decision and supervised procedure remain open.
