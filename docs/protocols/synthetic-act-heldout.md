# Comparing checkpoint action chunks on original held-out observations

The generated study loads the native checkpoint and its pre/post-processors in a fresh process. Each forecast receives only the two-arm state and the three named virtual camera observations. A second forecast interchanges the two wide views on the same state. The stored tensors preserve all four chunk positions, with the original episode and frame supplied separately for scoring.

```sh
uv run --offline --locked python -m kedalion.bringup.synthetic_act_heldout \
  --video "$VIDEO" --video-sha256 "$VIDEO_SHA256" --cohort "$COHORT" \
  --cohort-sha256 "$COHORT_SHA256" --run "$FORECASTS" --run-sha256 "$FORECAST_RECEIPT_SHA256" \
  --out "$FRESH_SCORE_REPORT"
```

The scorer independently reopens the original held-out Parquet and training statistics. For each horizon offset it uses real future labels up to the last frame of the same original episode. Compare the initialized and trained models against two controls, holding the current posture and outputting the training mean action. Results include per-episode and pooled means for each motor. Each arm’s proximal error is in degrees. The jaw error is in model-range percent. Each forecast is open-loop. The prescribed study uses two signed episodes of a single held-out group.
