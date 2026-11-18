# Joint-map sensitivity under a planted model

This offline experiment examines how the D-P/D-Q position gate behaves when an entire synthetic measurement session shares a base-datum translation, when individual coordinates have independent noise, or when both are present. It calls the same `owner_measurements`, `validate_captured_postures` and `fit_body_map` code as the physical producer. It applies `record_map`'s opposite-sign wrist-reference check and its all-pose residual rule. The physical producer's port binding, calibration, sealing, exit-record and configuration-freeze operations are outside the experiment.

## Run a paired comparison

From the repository root, choose the seed, trial count, number of independent audit poses per trial, noise standard deviation, three translation components and a maximum generated-pose count. The following example uses hypothetical errors. The fixed seed and matching trial counts pair the two scenarios on the same postures and noise draws. Run the commands in a fresh output directory. Exit 2 indicates invalid inputs or an exceeded budget.

```sh
(
  set -eu
  mkdir -p sandbox
  out=$(mktemp -d sandbox/map-sensitivity.XXXXXXXX)
  uv run --offline --locked python -m kedalion.sim.joint_map_sensitivity \
    --seed 23 --trials 6 --audit-poses 16 --noise-sd-mm 3 \
    --bias-mm 0 0 0 --max-poses 192 > "$out/centered.json"
  uv run --offline --locked python -m kedalion.sim.joint_map_sensitivity \
    --seed 23 --trials 6 --audit-poses 16 --noise-sd-mm 3 \
    --bias-mm 4 0 0 --max-poses 192 > "$out/translated.json"
  printf 'Review outputs in %s\n' "$out"
)
```

For longer experiments, set `--max-poses` to at least `trials × (2 × min_poses + audit_poses)`. The command checks that budget before loading the model. It bounds generated pose count. The fitting algorithm evaluates many configurations per pose, so elapsed time also depends on how the fits converge. Each trial index has separate PCG64 streams for fit poses, held-out poses, measurement noise and unseen audit poses. Increasing the audit count preserves that trial's capture and measurement draws.

## Pose and error models

- Fit and held-out sets each contain the configured D-Q minimum (currently eight). A trial uses the pinned SO-101 MJCF and the existing synthetic body transform from `test_joint_map_identification.planted`. The elbow sign is reversed. The body offsets in qpos order are −0.02, −0.01, 0, 0.01 and 0.02 radians. Synthetic wrist-roll marks and jaw endpoint angles are exact. This study does not estimate their measurement uncertainty.
- Ordinary body poses draw independently and uniformly over the model joint ranges. Each draw is converted to a calibrated reading and quantized to the Table 1.11 encoder step. The jaw draws uniformly from 0 to 100. For the three labeled fit extensions, the generator uses the existing fixture's model angles for lift, elbow, wrist flex and wrist roll, with pan at −30°, 0° and +30°. A held-out extension uses an independently drawn pan. Two fit references fix model wrist flex at ±90°. These simulation labels and geometric poses do not establish physical support, reachability on a particular bench or the fidelity of a datum.
- Each simulated gripperframe measurement is its planted FK position plus one common XYZ translation and a zero-mean Gaussian draw independent on each axis and pose. Only the fit and held-out measurements of the gripperframe enter the position gate. The translations affect every one of those measurements, including the held-out set. `bias_mm` is a specified displacement in arm-base axes, not a sampled per-pose offset. No landmarks other than the gripperframe are labelled as measured.
- Audit draws come from a separate RNG stream over the model joint ranges. The study checks that every audit posture differs from each fitted and held-out posture by more than one encoder step on at least one body joint. It compares the accepted map and the planted map at the same audit reading. Both use the same MJCF to project the gripperframe, six jaw points and sixteen camera corners. The audit comparisons use unbiased planted coordinates. They measure joint-map error under this model; they cannot expose geometric errors shared by the model and its reference.

## Read the denominators

`counts` distinguishes requested trials, trials eligible for the fit following capture checks, accepted maps, and refusals by reason. Rejected maps have `audit_max_mm: null`. For each accepted map, `audit_max_mm` gives each landmark's largest discrepancy in millimetres across the specified audit poses. `min_audit_distance_to_capture_steps` gives the nearest audit-to-capture separation in the maximum norm on five body-joint encoder counts. Per-trial digests allow a reviewer to check that comparison runs had the same captured and audit readings.

`accepted_given_eligible` divides accepted maps by eligible trials. The two `accepted_audit_*_above_reference` summaries count accepted **trials** with any audit discrepancy above the configured Table 9 gripperframe reference. One summary includes only the gripperframe and the other includes all 23 landmarks. This second comparison is descriptive. D-P does not gate physical jaw or camera-corner errors at 15 mm. Each rate includes the numerator, denominator, and two-sided 95% Wilson interval over trials. A zero denominator produces a null rate and interval. Poses and neighboring landmarks within a trial share the same estimated map.

The result identifies the seed, generator, planted transform, noise, engine, MJCF, rule file and implementation digests. The rates apply to this specified generator. The owner's historical Monte Carlo used a different experimental setup. Replication would require its pose generator, noise model, trial definitions, counters and exact inputs. Physical map acceptance remains an owner measurement, ready for the owner, not executed.

## Compare trials that shared the same draws

Pass the two saved reports in the intended order. The comparison checks the model,
runtime, source hashes, seed, posture digests, trial indices, coverage and accepted
landmark sets. It reports all four acceptance combinations. Its positional change
uses only the trials accepted in both scenarios, with sign second minus first.
A larger error can cause a difficult trial to disappear from the accepted group.
Comparing only the two unconditional maxima would hide this selection effect.

```sh
uv run --offline --locked python -m kedalion.sim.map_sensitivity_pairs first.json second.json
```

One local exploratory study used seed 1904, 64 trials per scenario and 32 unseen
poses per trial. Each fit and validation set contained eight poses. At 3 mm per-axis
Gaussian SD and zero bias, 63/64 maps were accepted. With the same noise draws
and a +4 mm X translation, the same 63 were accepted. The median paired change in
worst unseen landmark error was +0.479 mm. Increasing SD to 5 mm at zero bias
left 39/64 accepted. Among the 39 shared acceptances, median worst error increased
by 1.843 mm. All 24 discordant trials passed only at 3 mm. None of the accepted
trials in any scenario exceeded the 15 mm reference at the sampled unseen landmarks.
The per-scenario Wilson 95% upper bounds were 5.75% (0/63) and 8.97% (0/39).
Interpreting these as rates for the real rig would require evidence about actual
measurement errors, physical datum independence and pose sampling.
