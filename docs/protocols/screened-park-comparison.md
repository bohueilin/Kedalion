# Screened lift and fold comparison

Prospective, sim-only. Deployment permission NONE. Compare the stock bounded PARK
sequence against a separate offline candidate. No driver or runtime configuration
selects this candidate.

Freeze the original all-row report by SHA-256
`bd8f0f3e3d590e058318d8f174db4ca6ebb2baa403d5467207da2bda7c676af6`.
Use every one of its 54 non-HOLD starts. Independently draw 32 fresh starts using
NumPy default_rng seed 20261208, uniformly over each joint's original range in
model order. Retain all draws. Exclude starting HOLDs before paired comparisons.
Use the original synthetic base transform, identity maps, zero rest pose, PARK caps
and pre-write timeout. Match original stock interior HOLD counts before interpretation.

For each arm independently, compare the current shoulder lift angle with the two
joint-range-clipped alternatives 20 degrees either side. Choose the highest modeled
gripperframe z, retaining the current angle on ties. Slew shoulders to that waypoint
with other coordinates fixed, then fold all joints to synthetic rest. Before each
hypothetical write, screen the bounded proposal at quarter-step spacing, endpoint
included. Refuse the route on HOLD without issuing that proposal. On SLOW halve the
caps and rescreen the shortened proposal, refusing any HOLD. Count runtime ticks
across both phases; report timeouts and room for the configured still period separately.
Keep counts per cohort, start exclusions, reasons, checked samples, endpoints, and a
digest of the accepted trajectory. No replanning after refusal.

This fixed model comparison estimates no population success probability. Report paired
counts for stock crossings and candidate refusals separately. Sampled kinematic
clearance does not establish continuous clearance, physical tracking, time to stop or
power release. No hardware execution.
