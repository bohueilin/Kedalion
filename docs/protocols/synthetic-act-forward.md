# Reconstructing generated ACT training inputs

For each observed CPU forward, this audit takes the original index and its within-episode action-chunk targets from the validated optimizer journal. It reads the training split's pinned Parquet motion values and the three original virtual MP4s. The independent native video readback supplies timestamps and decoded RGB24 digests. The auditor checks all ten saved normalizer mean/SD tensors against the train statistics and image preset, then reconstructs the float32 state, target, all camera observations and boolean padding mask. It records each forward digest, original anchor and target IDs, the count of verified requests and the number of distinct source anchors.

```sh
uv run --offline --locked python -m kedalion.bringup.synthetic_act_forward \
  --video "$VIDEO" --video-sha256 "$VIDEO_SHA256" --readback "$READBACK" \
  --readback-sha256 "$READBACK_SHA256" --segment "$NATIVE_PROCESS" \
  --context-sha256 "$CONTEXT_SHA256" --journal-sha256 "$JOURNAL_SHA256" \
  --inventory-sha256 "$CHECKPOINT_INVENTORY_SHA256" --checkpoint "$NUMERIC_CHECKPOINT" \
  --out "$FRESH_FORWARD_REPORT"
```

The supported study uses the unchanged local CPU LeRobot 0.6.1 model/processor, a complete synthetic training cohort, the three named virtual views and one current observation. Scores retain the original journal status so a partial native attempt remains visible.
