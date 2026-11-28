# Diagnosing constant-channel normalization on generated input

The procedure reads the complete native train partition and reports each motion axis's observed float32 values, stable binary64 reference mean/SD, native stored mean/SD, and mean absolute normalized value under the saved processor epsilon. The generated working-copy control changes a mean only when every source value is exactly constant, the native deviation is zero and the float32 mean differs. A one-ULP variation excludes that axis from intervention. Both original splits and the original statistics stay available at their parent digests.

```sh
uv run --offline --locked python -m kedalion.bringup.synthetic_constant_stats \
  --plan "$STATS_DESIGN" --plan-sha256 "$STATS_DESIGN_SHA256" \
  --video "$VIDEO" --cohort "$COHORT" --inventory "$REFERENCE_INVENTORY" \
  --checkpoint "$REFERENCE_CHECKPOINT" --out "$FRESH_CONTROL"
```

The fresh control folder contains a diagnosis and a separate statistics file. Applying it to a disposable synthetic training copy is an explicit experimental treatment. A regression exercises constant-offset invariance, and an adjacent-float32 near-constant fixture retains the native mean. This study establishes no change to the operational normalization or admission procedure.
