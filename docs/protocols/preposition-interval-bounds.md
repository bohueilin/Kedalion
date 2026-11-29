# What the stand-off paths establish between sampled poses

Across all 85 model paths that reached a stand-off pose and passed the previous sampled checks, 84 now have a strict lower bound above HOLD for each of the four S9 distance families along every interpolated joint segment. One path remains unresolved. Every one of the 16 previously reached layout–offset combinations retains at least one fully covered route. The original common-gauge terminal remains below the jaw clearance. [Stand-off cohort](whole-arm-preposition.md)

| Cohort | Previously sampled routes | Covered throughout under the model assumptions | Unresolved |
| --- | ---: | ---: | ---: |
| 58 mm outward | 11 | 11 | 0 |
| 116 mm outward | 74 | 73 | 1 |

## Derivation

For each collision shape and every ancestral hinge, bound the distance from the hinge pivot to any point on that shape. The bound adds the shape's enclosing radius, the length of its offset from the body origin, and the lengths of all intervening body offsets. The pinned model has centered hinge joints. Finite primitive radii and the actual compiled mesh vertices bound the shapes. The fixed infinite table plane contributes zero motion.

For hinge increment Δq and radius R, a material point travels at most R × |Δq|. Sum over each shape's ancestral hinges and add the two potentially moving shapes for each geometry pair. Take the largest pair travel within each of the four original S9 families. Any point of a linear joint segment lies within half the segment of one endpoint. Subtract half the family travel from the smaller of the two endpoint distance minima. A lower bound strictly above the family threshold covers that segment. The signed table clearance uses the fixed plane's support distance. Using the existing 80 mm cap on reported endpoint distances can reduce the resulting lower bound.

The audit checked 956 model pairs and independently recomputed each bound without pruning any coefficient vectors. It also evaluated the unfiltered native cage at the endpoints and midpoint of every final interval. A planted rotating sphere had 523.1 mm clearance at each endpoint and 20 mm penetration at its midpoint. With a zero refinement budget the method returned unresolved. With bisection it found the intervening HOLD.

## Limits and unresolved path

Of 5,440 original intervals, 5,111 were covered immediately. Bisection produced 6,168 leaves. Six bisection levels were available per original interval. Three final leaves on tip 1, orientation 257, branch 1, donor-first, at 116 mm remain unresolved for the table-link class. The smallest computed lower bound there is 14.770 mm against the 15 mm HOLD threshold. The actual sampled terminal clearance is 15.234 mm. No sampled endpoint or midpoint in the independent replay entered HOLD. Among covered routes, the narrowest numerical lower-bound margin above any threshold is about 0.0046 mm.

These results condition on the pinned collision geometry, native floating-point endpoint distance queries, synthetic base transform and exact joint-linear interpolation. They address the four S9 HOLD thresholds. SLOW can still apply. Native same-arm penetration was sampled at 257 configurations per route in the earlier study. Between-sample same-arm penetration, servo lag, changed obstacles, physical mounting error and actual motion require separate evidence.

All dyadic leaves, model radii, pair definitions, numerical controls, raw model joint paths and reproduction commands are in the proposal directory `continuation-review/stand-off-interval-bounds`.
