# Replay the dense motion means used to prepare a training view

A saved per-episode mean can be wrong even when every frame exists and its sample count is correct. This optional, read-only diagnostic compares the saved `action` and `observation.state` means with the original float32 Parquet rows for each selected episode and coordinate. It reports the measured difference for review. Gate 1 and training eligibility keep their existing criteria.

## Run locally on macOS

Prepare a v2 view from one closed recording session. Keep the independently retained receipt SHA-256, the original ledger and both photometric locks. Set `TRAIN_ROOT` to the prepared dataset for `PRIVATE_COPY` or the closed original dataset for `ORIGINAL_ALL_PASS`. Use the source-selection and environment instructions in [Selected training view](selected-training-view.md).

From the repository root, with `TRAIN_ROOT`, `VIEW`, `VIEW_PIN` and `LEDGER` set, run this in the locked local LeRobot dataset environment with PyArrow installed. The command prints one JSON report to stdout. To retain a report, supply a fresh output name outside the dataset and view. The example saves the output only following a successful replay.

```sh
export HF_HUB_OFFLINE=1
if REPORT="$(uv run --offline --locked --no-sync python -m kedalion.bringup.motion_mean_replay \
  --dataset-root "$TRAIN_ROOT" --ledger "$LEDGER" \
  --receipt "$VIEW/receipt.json" --receipt-sha256 "$VIEW_PIN")"; then
  (set -C; printf '%s\n' "$REPORT" > "$ARCHIVE/motion-mean-replay.json")
fi
```

Keep source files closed and quiescent. Verification hashes the full supplied training-root inventory, including any videos. Replay hashes the relevant original Parquet shards again on the same file handles used for decoding. For a private copy those Parquet bytes must match the original archive index. The check retains the original episode and frame numbers, reads selected rows in batches, and stores one running sum per selected episode and coordinate. Exit 2 indicates a source or input refusal. A completed comparison exits 0 even when a mean differs.

## Read the result

Under each original `episode_index`, the report gives the half-open original frame interval and a denominator `n_frames` for each feature. Coordinate entries identify the zero-based axis and its recorded name when available. `archived_minus_recomputed` is positive when the saved coordinate mean lies above the mean of the stored frames. The report includes the scalar types, total number of frame rows, total coordinate comparisons and largest absolute discrepancy.

The calculation sums exact float32 values in integer units of the smallest float32 subnormal and divides by the original row count. It subtracts that rational mean from the archived float32 or float64 value **before** rounding both results for JSON display. LeRobot's native accumulation and serialization may produce small differences on an ordinary collection. A displayed pair of means can even round to the same JSON value while its signed discrepancy remains nonzero. The report applies no numerical tolerance.

The comparison covers the two dense motion means. Camera statistics, quantiles, extrema, standard deviations, sensing accuracy and actual optimizer inputs require other evidence. Custody depends on the original session records and the independently saved receipt digest.
