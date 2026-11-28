# Reconstruct ACT image inputs from generated recordings

The [optimizer journal](synthetic-optimizer-journal.md) identifies the original frames at each forward. The [motion reconstruction](synthetic-optimizer-normalization.md) compares normalized state and action tensors. This check independently reconstructs the three camera tensors from offline MP4 bytes.

Supply a generated LeRobot v3 dataset with a single original data shard and episode metadata shard, the journal's process folder, and the actual training and processor configuration bytes from the named numeric checkpoint. Independently hold the digests of the process context, journal and numeric inventories. The reader ties the chosen files back to the selected view. A previously retained file from another run can supply configuration bytes only when its digest matches the selected numeric checkpoint member.

```sh
python -m kedalion.bringup.update_vision \
  --segment-dir generated-run/observed --context-sha256 "$CONTEXT_SHA256" \
  --journal-sha256 "$JOURNAL_SHA256" --inventory-sha256 "$INVENTORY_SHA256" \
  --checkpoint-step 2 --dataset-root generated-original \
  --train-config train_config.json --processor-config policy_preprocessor.json
```

## Pixel and time evidence

For each sampled row, the reader resolves its original episode, local frame and global index, then queries the original row timestamp plus that episode's offset in each pinned recording. It decodes the supplied MP4 bytes in presentation order using PyAV's RGB24 conversion. The closest presentation timestamp must be unique in the native float32 comparison, strictly inside the configured tolerance, and inside the episode's recorded time interval. Missing, duplicated or nonmonotone timestamps leave the affected camera comparison unresolved. The output records the chosen integer PTS and rational time base.

The supported pipeline is LeRobot 0.6.1 single-observation CPU ACT with three RGB cameras, PyAV, augmentation disabled, float32 input, and the ImageNet preset selected in the training configuration. For each decoded pixel, the reader converts RGB24 to channel-first float32, divides by 255, subtracts the corresponding `IMAGENET_STATS` mean, and divides by its standard deviation plus processor epsilon. The preset values come from `lerobot.utils.constants.IMAGENET_STATS`. Native `datasets.factory.make_dataset` supplies them during training. Reconstructed shapes and little-endian float32 bytes are compared with the observed forward receipts. A single differing byte yields a different hash. The report records decoder and FFmpeg library versions to identify the implementation behind each comparison.

## Read the denominators

Each forward has one comparison per named camera. A missing MP4 leaves that camera unavailable; the reader still compares supplied streams. Altered source bytes or an unsupported transform cause a refusal. The report lists groups whose reconstructed pixel batches have identical shape and bytes across named cameras. Such pixels cannot resolve the camera labels. File hashes and metadata still identify which recorded file was used in the reconstruction.

A complete journal with matching tensors returns exit zero. The JSON report distinguishes missing or ambiguous video evidence, differing tensors, an absent forward and incomplete process coverage. These cases return exit 2. A contradictory binding or unsupported pipeline prints a refusal on standard error. This check requires complete generated clips small enough to decode into memory. It supplies evidence for the recorded inputs, without a claim about camera synchronization, calibration, scene interpretation or physical position.
