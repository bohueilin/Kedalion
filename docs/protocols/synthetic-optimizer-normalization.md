# Reconstruct the motion tensors that reached ACT

The [optimizer journal](synthetic-optimizer-journal.md) ties source frames and padded targets to a model call. This check asks a second question. Did ACT receive the expected normalized values for every state coordinate and action target at that forward?

## Inputs and computation

Use the generated CPU study's process folder, the full original Parquet shard, the selected view's exact `stats.json` bytes, and `policy_preprocessor.json` from the named numeric checkpoint. Obtain the context, journal and checkpoint-inventory pins separately from the reviewer. If the selected stats file was discarded, reproduce it from the original episode metadata and selection and require its hash to equal the historical selected-view pin. Changing that pin creates a different study input.

```sh
python -m kedalion.bringup.update_normalization \
  --segment-dir generated-run/observed --context-sha256 "$CONTEXT_SHA256" \
  --journal-sha256 "$JOURNAL_SHA256" --inventory-sha256 "$INVENTORY_SHA256" \
  --checkpoint-step 2 --original-parquet generated-run/original.parquet \
  --selected-stats selected-stats.json --processor-config policy_preprocessor.json
```

This reader supports the LeRobot 0.6.1 single-CPU ACT pipeline with unchanged keys, batching, CPU placement, and `MEAN_STD` normalization for state and action. The source columns must be float32 vectors. The original shard anchors the 12-coordinate states and every element of the target chunk, including end-of-episode repeats. The observer supplies the ordered source identities at each recorded forward. The selected stats supply independent means and standard deviations. The pinned processor configuration supplies epsilon. For each coordinate the reader computes the float32 numerator `value - mean`, float32 denominator `std + eps`, and their float32 quotient, following LeRobot’s `_NormalizationMixin._apply_transform`. It compares the expected tensor's shape and hash of little-endian bytes in C order with the tensor receipt captured at forward.

## Interpretation

`motion_fields` lists scalar counts and matching forwards separately for state and action. Each forward reports both digests, its step, batch size and padded-target count. `matched_completed_updates` counts updates with matching motion tensors whose optimizer lifecycle completed. The report retains the process journal's independent coverage status; a forward can be compared even when its process was interrupted. The CLI returns zero for complete journal coverage with every observed motion tensor matched. A discrepancy or incomplete coverage yields a JSON report and exit code 2. A contradictory source pin or unsupported pipeline yields a refusal on standard error.

The report includes the digest of the saved normalizer state declared by the checkpoint inventory. Its `DIGEST_ONLY` label records that the saved state file was not opened. Agreement establishes the observed outputs on the sampled coordinates using these independently pinned inputs. It leaves pixel decoding, visual normalization, other dtypes and device backends unverified. Physical evidence and authorization are outside this evaluator.
