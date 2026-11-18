# Which ACT checkpoint artifacts match?

Use this local byte inventory alongside the fixed-step selection audit before interpreting SHADOW, promotion, or evaluation results. Kedalion’s current `checkpoint_sha256` identifies `model.safetensors`. LeRobot 0.6.1 also reads network settings from `config.json`, and the inference adapter loads pre- and postprocessing. A different normalizer state or a different motor order can change the command associated with an output vector.

LeRobot’s `common/train_utils.py::save_checkpoint` writes the selected checkpoint under a numeric directory’s `pretrained_model`. Its local ACT loader uses `policies/pretrained.py::from_pretrained` and `configs/policies.py::from_pretrained`. The default pipeline filenames in `policies/factory.py::make_pre_post_processors` are `policy_preprocessor.json` and `policy_postprocessor.json`. In `processor/pipeline.py`, the writer emits an ordered `steps` array. Each stateful step names a `state_file`; the loader resolves that reference against the checkpoint directory. The inventory records the original bytes of both JSON files and the digest, byte count, and step reference of every declared state. Unreferenced files and optimizer state fall outside this inventory.

During SHADOW, rollout and Table 4c inference timing, Kedalion opens a local checkpoint directory and restores ACT on the requested device. It skips the training-time torchvision backbone initializer in memory. Strict weight loading requires the checkpoint to supply the entire expected model state, including its visual backbone. The saved configuration and processor files retain their original bytes.

## Inventory one checkpoint

From the repository root, set `CHECKPOINT` to the physical directory for a numeric checkpoint. Set `DATASET_INFO` to the chosen dataset’s `meta/info.json` and `INFO_SHA` to its independently retained SHA-256. Keep the two input directories read-only. Use a fresh report destination.

```sh
uv run --offline --locked python -m kedalion.bringup.checkpoint_artifacts \
  "$CHECKPOINT" --dataset-info "$DATASET_INFO" --info-sha256 "$INFO_SHA" \
  > checkpoint-inventory.json
```

A successful invocation exits zero. Keep `inventory_sha256` in a separate record with the dataset info digest and the source of those pins. The inventory digest covers the schema ID, every file digest and length, the ordered state references, the exact dataset info digest and the two declared motor orders. To verify a retained pin, repeat the command with `--expect "$INVENTORY_SHA"`. A changed or missing required artifact refuses the audit. Use concrete local paths without symbolic links. Running with only the checkpoint directory produces `UNVERIFIED` feature orders. A supplied metadata document with a missing names list also leaves that feature’s order unverified.

## Compare two artifact sets

For SHADOW, record the training dataset metadata that the predictor was given. For rollout, retain the metadata of the newly created rollout dataset. The recorder’s SHADOW predictor passes training metadata to the observation-frame builder and supplies the training action names to the policy child. The rollout launcher takes the action names and observation vector layout from its runtime dataset features. `act_policy.act_chunks` zips output columns to the supplied action names. A companion record of the original invocation is needed to establish which metadata it actually used.

```sh
uv run --offline --locked python -m kedalion.bringup.checkpoint_artifacts \
  "$CHECKPOINT_A" --dataset-info "$INFO_A" --info-sha256 "$INFO_A_SHA" \
  --expect "$INVENTORY_A_SHA" \
  --compare "$CHECKPOINT_B" --compare-dataset-info "$INFO_B" \
  --compare-info-sha256 "$INFO_B_SHA" --compare-expect "$INVENTORY_B_SHA" \
  > checkpoint-comparison.json
```

The comparison reports weights, policy settings and each processor JSON independently. It lists added, removed and changed state files, and compares action order and observation state order separately. JSON whitespace changes alter the byte digest. Two datasets can declare the same motor order while other metadata differs. Tensor files are streamed and hashed as opaque bytes. The report does not run inference, check tensor values for numerical equivalence or attest device overrides, software versions, human blinding, archive custody or the bytes loaded in an earlier process. Missing historical files leave those questions open.

**Owner decision before changing authorization.** Decide whether any future HW_SESSION and promotion rule should bind processor and policy configuration bytes, state tensors, and the specific feature orders alongside the weights digest. This report supplies evidence for that decision. The current authorization and verdict rules still use their existing inputs. [Fixed-step checkpoint selection](checkpoint-selection.md)
