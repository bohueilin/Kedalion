# How much did the pilot's saved actions differ from the follower return?

For D-G, compare the action labels in the original dataset with the commands the follower interface returned in the same ticks. The two groups are the episodes the Task 7.39 reviewer kept and the subset whose latest saved Gate 1 verdict is PASS. The report describes label disagreement under the recorded pilot conditions. The choice of the AUTONOMOUS envelope remains with the owner.

## Prepare one local source index

Use one closed session, its original-numbered LeRobot v3 dataset, and its Task 7.39 evidence directory. The project root must contain the corresponding exit record. Keep source directories quiescent. For **every** reviewer-kept episode, prepare the original manifest from the [single-episode label audit](episode-labels.md) in the same directory as the source index, named `episode_NNNNNN.inputs.json` with the original zero-padded episode ID. Each manifest binds the episode's raw sidecar and metadata and data shards, the session ledger, dataset features and shared photometric lock. Rejected episodes need their original sidecars and Gate 1 conversion for the pilot join. They need no dataset manifest for this comparison.

Create the following index with the actual IDs and independently retained SHA-256 digests. The example shows two entries from a longer pilot. Include the complete kept set. Preserve the index digest separately.

```json
{
  "schema_id": "kedalion.pilot-label-gap-inputs.v1",
  "session_id": "<original session ID>",
  "pilot_sha256sums": "<SHA-256 of the Task 7.39 SHA256SUMS file>",
  "ledger_sha256": "<SHA-256 of this closed gate1_ledger.jsonl>",
  "episode_manifests": {
    "0": "<digest of episode_000000.inputs.json>",
    "3": "<digest of episode_000003.inputs.json>"
  }
}
```

From the project root in the locked local dataset environment, use:

```sh
uv run --offline --locked --no-sync python -m kedalion.bringup.pilot_label_gaps \
  --root . --session-dir "$SESSION_DIR" --dataset-dir "$DATASET" \
  --pilot-evidence "$PILOT_EVIDENCE" --inputs "$PILOT_GAP_INDEX" \
  --sha256 "$PILOT_GAP_INDEX_SHA"
```

The command prints JSON on success. It exits 2 when the sources disagree or any required episode is missing. Review-time hashes establish byte identity. The independently retained originals establish custody.

## Read the denominators

`review_kept` and `kept_latest_pass` list original IDs, frame counts and per-motor results. A subset with zero frames has no motor estimates. For each named coordinate, RMS pools the sum of squared differences across every frame, including zero gaps. Episodes contribute in proportion to their frame counts. The calculation uses each episode's float64 RMS report and its original frame count, so final digits depend on floating-point rounding. `nonzero_frames` counts discrepancies in the stored float32 action representation. A nonzero peak identifies the earliest original global frame attaining that absolute gap and its episode ID. Body joints use degrees and grippers use percent. Each coordinate retains its own units.

`withdrawn_pass_ids` lists kept IDs with a recorded PASS amended to a current non-PASS. `kept_without_recorded_pass_ids` identifies kept episodes with no PASS in the supplied ledger. These are the original ledger's verdicts. Task 7.39's separate recomputation under candidate pilot thresholds stays in its sealed report. The source ledger, kept selection and dataset remain unchanged. Reported gaps compare software values and do not measure physical tracking, force, model performance or training-batch membership.
