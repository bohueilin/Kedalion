# Three-action playback in bimanual relative-motion simulation

The receiver tracked a moving donor more closely when the structured ACT received a fresh observation each tick. Running its native three-action FIFO increased mean next-step error in all 32 held-out starting groups, for each of the three retained training seeds and both simulated response fractions. The same effect was much smaller and varied by seed for the paired joint-angle model.

| Controller and response | Fresh horizon 0 each tick | Repeat issued horizon 0 for three ticks | Native three-head FIFO |
|---|---:|---:|---:|
| Structured ACT, full | 6.76–7.02 mm | 12.51–14.32 mm | 12.44–14.28 mm |
| Structured ACT, half | 14.33–15.42 mm | 17.61–19.08 mm | 17.56–19.13 mm |
| Paired ACT, full | 23.62–24.43 mm | 23.61–24.43 mm | 23.83–24.16 mm |
| Paired ACT, half | 22.89–23.19 mm | 22.89–23.18 mm | 22.96–23.09 mm |
| Current-state differential IK teacher, full | 4.85 mm | 172.10 mm | — |
| Current-state differential IK teacher, half | 8.67 mm | 9.53 mm | — |

Values summarize mean Euclidean next-state tracking error of the donor-relative vector for each seed. Each condition contains 32 withheld starting groups, two donor directions per group and 32 executed updates. The zero-increment control yielded 22.47 mm at either response. The geometric teacher proposed a joint increment from the current receiver Jacobian and relative error. Repeating that increment under full response produced 812 clipped steps out of 2,048. The fresh teacher had zero clipped steps. Repeating an increment accumulates a new target each tick.

## Following one native request through to its actions

The six existing CPU ACT checkpoints use one observation, three predicted increments and three configured action steps. Every FIFO batch issued at ticks 0, 3, …, 30. The last batch executed horizons zero and one before the trial ended. For each of 64 episodes the ledger matches an issued 12-coordinate observation to the actual queued native result, its normalized value and its decoded receiving-joint increment. Each tick records the simulated donor and receiver positions, range clipping, applied joint increment and next relative-position error. Paired comparisons retain each initial group and donor direction.

On each visited FIFO state, an additional fresh prediction reveals two contributions to the selected increment. The first is the difference between its issued head and the same chunk's horizon zero. The second is the difference between that stale horizon zero and horizon zero evaluated on the current state. Their **signed vectors** add to the actual FIFO-minus-fresh difference. Their scalar lengths have different directions and must be interpreted separately.

For the full-response structured model at horizon two, the mean length of the stale-observation contribution was **0.0317–0.0356 rad** across the three seeds. The corresponding issued-head shift was **0.00149–0.00189 rad**. At half response the stale term was 0.0143–0.0150 rad. The paired-input model showed the opposite size ordering under full response at horizon two, with a 0.000032–0.000041 rad stale term and a 0.00033–0.00049 rad head shift. These same-state calculations tell us which terms changed the action; the separately executed paths establish the tracking outcome.

The trials used fixed synthetic kinematics and ideal state inputs in free space. The results support a follow-up on causal motion history for chunked action prediction. Robot timing, grasping, physical tracking error and policy authorization require separate evidence.
