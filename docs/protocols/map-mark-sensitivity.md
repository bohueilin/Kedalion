# How an error in the separately measured joint-map references affects cage points

The D-P joint-map gate scores gripperframe positions on fit and held-out poses. D-M supplies the wrist-roll neutral and positive quarter-turn readings separately. The jaw uses a protractor reading at each calibrated endpoint. This optional paired experiment asks whether errors in those four recorded numbers can change other landmarks at unseen positions while the gripperframe check still passes. It runs entirely in simulation.

From the repository root, run the following in an offline environment. Choose a fresh output path. Each named scenario takes four signed errors in this order: roll neutral, roll positive quarter-turn, jaw at 0 percent, jaw at 100 percent. Roll errors add directly to calibrated joint readings in degrees. Jaw errors add to model hinge angles after conversion from degrees to radians. A clockwise or counterclockwise turn must follow the mark's signed coordinate system. The example's 10° contrasts are illustrative hypotheses. No physical tolerance has been established for them.

```sh
( set -C; uv run --offline --locked --no-sync python -m kedalion.sim.map_mark_sensitivity \
    --seed 1904 --trials 64 --audit-poses 32 --max-poses 3072 \
    --noise-sd-mm 3 --bias-mm 0 0 0 \
    --scenario roll_both_plus10 10 10 0 0 \
    --scenario roll_positive90_only_plus10 0 10 0 0 \
    --scenario jaw_open_only_plus10 0 0 0 10 > "$MARK_STUDY" )
```

The control uses exact references. Perturbed endpoints go through the same affine jaw map used in commissioning. A wrong endpoint can place an estimated angle beyond the model joint range; the kinematic audit neither clips that estimate nor simulates a mechanical stop. Every candidate uses the same planted model and regenerates the same captured postures, independent XYZ noise and unseen audit postures. The report checks the three corresponding digests for every pair. It records the actual perturbed fit inputs, model and source digests, engine, per-scenario budget and results for all trials. Each additional scenario costs another set of fits. No candidate changes the observation targets or the audit truth.

Read the four acceptance counts before comparing errors. A refused map has a reason and no accepted-map audit maximum. For each common acceptance, the producer measures the maximum positional disagreement across unseen poses for every one of 23 landmarks. Group totals cover the gripperframe, fixed jaw, moving jaw and camera mount. Both directions of crossing the existing 15 mm gripperframe reference are reported descriptively. The reference applies to the production gripperframe gate. It sets no physical tolerance for jaw tips or camera corners. The common-accepted denominator can change across scenarios. The model does not measure real mark errors, repeatability, contact forces or the rig's clearance.
