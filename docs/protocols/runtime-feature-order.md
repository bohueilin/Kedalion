# Runtime ACT feature evidence

The offline report compares a SHADOW run or evaluation rollout with an independently pinned LeRobot v3 training `meta/info.json`. A same-shaped swap of two motor names can change the meaning of an action while leaving both the tensor shape and weight digest unchanged. Keep the original training metadata and its independently recorded digest with the experiment.

## Capture

The ACT child returns the output names in the order its live chunk mapper assigns model columns to motors. It also returns the in-memory policy configuration's state dimensions and ordered camera keys with channel-first dimensions. Its ready message gives the SHA-256 of the local `model.safetensors` file sampled following policy load. This digest identifies that file; the runtime receipt does not snapshot the model loader's file handle or processor state.

The parent records the first packed observation produced by the actual LeRobot frame builder. The receipt includes the vector's source names in order, observed state shape, camera keys and actual frame shapes in height–width–channel order. Later frames incur no array traversal for this report. The receipt stores dimensions and names only. A session without a packed observation leaves its payload measurements unknown. SHADOW packs with the selected training metadata. Its human teleoperator continues to supply goal writes. Rollout packs with features derived from the active robot and labels its predicted actions with the slot dataset's action names. A payload snapshot establishes the first input assembled by the parent. Successful delivery, every subsequent frame, physical camera identity and any internal processor permutation require separate evidence.

SHADOW embeds the receipt in `shadow.json` with the session ID, weight digest and canonical digest of the original trace record before embedding. After slot shutdown the rollout worker writes `runtime-features/rollout_NNNNNN.json` beside the session's sidecar directory. The launcher includes the worker receipt and its digest in `rollouts/slot_NNN.json`. The offline verifier checks the worker receipt, outer launcher session, weights, sidecar name and exact sidecar bytes. A legacy record with no receipt yields `UNVERIFIED`. A malformed receipt or a failed join yields a read-only diagnostic. Evaluation verdicts and arming use their existing inputs.

## Compare retained records

Run from the repository root. Replace the variables with existing local files and original archive pins. For SHADOW use the session's `shadow.json`. For rollout use its launcher slot record and corresponding session sidecar.

```sh
uv run --locked python -m kedalion.bringup.runtime_features \
  --record "$SHADOW_JSON" --record-sha256 "$SHADOW_SHA256" \
  --training-info "$TRAIN_INFO" --info-sha256 "$TRAIN_INFO_SHA256"

uv run --locked python -m kedalion.bringup.runtime_features \
  --record "$SLOT_JSON" --record-sha256 "$SLOT_SHA256" \
  --sidecar "$SLOT_SIDECAR" \
  --training-info "$TRAIN_INFO" --info-sha256 "$TRAIN_INFO_SHA256"
```

The report gives a separate comparison for the action order, state order, policy state shape, named payload cameras and ordered policy cameras. For payload cameras, ordering of a key-addressed dictionary has no effect. For the policy camera comparison, LeRobot's default dataset-to-policy conversion preserves camera order from the supplied metadata and transforms HWC to CHW. An explicitly overridden training configuration can choose a different order. In that case interpret this comparison alongside the retained checkpoint configuration and processor inventory. A valid comparison exits zero even when it reports `DIFFERENT`; the values describe the evidence and confer no permission. A failed source pin or inconsistent trace exits two.
