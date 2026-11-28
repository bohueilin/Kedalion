# Relative motion under simulated actuator dynamics

The [relative-motion benchmark](relative-motion-imitation.md) prescribed the fraction of a receiving command achieved on each tick. This follow-up lets MuJoCo advance both arms. At 30 Hz the receiving controller reads the achieved joint state. The model then holds both sets of actuator targets for ten 1/300 s integration steps. Gravity, contacts and uncommanded wrist or jaw tracking error can affect the result. The target remains the change in the vector between the two achieved gripperframe sites, in world metres.

The same 32 held-out groups supply both directions and 32 ticks. Each condition therefore has 64 episodes and 2,048 next-position errors. The fitted controllers keep their original inputs and predict receiving-joint increments. Under the stock model the twelve saved ACT candidates from the primary study were evaluated without retraining. The plant comparison for the six deterministic controls separately disables model contact and then gravity.

| Receiving controller | Stock model | Gravity, contact disabled | Gravity and contact disabled |
| --- | ---: | ---: | ---: |
| Zero increment from current read | 24.29 mm | 24.30 mm | 22.65 mm |
| Keep the initial joint target | 22.66 mm | 22.66 mm | 22.65 mm |
| Current-state Jacobian teacher | 4.35 mm | 4.33 mm | 4.32 mm |
| Receiver-only affine | 23.66 mm | 23.66 mm | 22.67 mm |
| Paired affine | 12.21 mm | 12.23 mm | 12.19 mm |
| Geometry-informed affine | 4.72 mm | 4.93 mm | 4.91 mm |

The table reports mean Euclidean trajectory error. On the stock model the three structured ACT fits had mean errors of 5.17, 5.34 and 5.43 mm. The raw paired-state fits had 23.69, 23.58 and 23.96 mm. The structured affine controller still had lower mean error than all three structured ACTs. Its mean paired difference against zero increment was about −19.57 mm. The 95% group bootstrap interval was −22.58 to −16.82 mm across the 32 generated initial conditions. Each fitted model and seed has its own comparison.

Each trace retains achieved joints, both sites, actual issued targets, simulation time, and counts of model contacts at the initial and 32 decision-boundary states. The stock teacher and structured affine conditions each had sampled contacts in two episodes. This is one reason to retain contact and tracking observations alongside positional error. Sampled states can miss contacts between boundaries. The task contains no object.

All 30 predeclared conditions finished. Two complete runs produced identical reports and per-condition trace bytes. A separate reader checked all 61,440 scored steps and directly integrated both twins of the first and last held-out groups in all 30 conditions, reproducing 3,840 joint states and boundary contact classifications. It also reproduced the paired group intervals. The simulated actuator parameters are those shipped with the model. No actual servo, contact model, mounting transform, camera system or friction measurement has been validated against the bench. [Native plant](../../src/kedalion/sim/relative_actuators.py)
