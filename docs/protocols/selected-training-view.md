# Normalize a local training run on Gate 1 PASS episodes

A fresh LeRobot 0.6.1 training run filters **frames** with `dataset.episodes`. Its dataset metadata still reads the aggregate in `meta/stats.json`. On a mixed-verdict collection the original aggregate includes quarantined episodes. This matters even for a run whose frame sampler uses exactly the requested IDs. In the pinned source, see `datasets/dataset_reader.py`, `datasets/dataset_metadata.py`, `datasets/factory.py` and `scripts/lerobot_train.py`.

Use this preparation for one closed v3 dataset and its original session ledger. The session directory must contain `gate1_ledger.jsonl` and `photometric_lock.json`. The dataset's `meta/photometric_lock.json` must contain identical bytes, and the latest ledger row for each original episode must name that session. This version refuses historical rows without a session identity, merged datasets, changed numbering, missing episodes, redirected paths and incomplete local archives. Keep the dataset, ledger and their directories quiescent through preparation and use.

## Prepare and verify on macOS

Run from the repository root in the pinned local LeRobot training environment. Set `SOURCE` to the original dataset root, `SESSION_DIR` to the corresponding session directory and `VIEW` to a fresh directory name outside the dataset. The parent of `VIEW` must already exist. Prepare reads frame membership from the local Parquet shards. A mixed dataset needs space for a complete additional copy, including all videos, and several complete hash scans.

```sh
export HF_HUB_OFFLINE=1
LEDGER="$SESSION_DIR/gate1_ledger.jsonl"
uv run --offline --locked --no-sync python -m kedalion.bringup.training_view prepare \
  --source "$SOURCE" --ledger "$LEDGER" --out "$VIEW"
```

Save `receipt_sha256` from the JSON output in the run log under independent custody. Set `VIEW_PIN` to that saved value when verifying. Select the root indicated by the reported `mode`.

| Mode | Set this shell variable | Meaning |
|---|---|---|
| `PRIVATE_COPY` | `TRAIN_ROOT="$VIEW/dataset"` | The new directory contains original-numbered data and media shards as independent copies. Only the aggregate statistics file changes. |
| `ORIGINAL_ALL_PASS` | `TRAIN_ROOT="$SOURCE"` | All original episodes passed, and the recomputed native values exactly equal the source values. The output directory contains only the receipt. |

An all-PASS source can still need a private copy. For example, rounding in persisted per-episode statistics can change the last digits of the recomputed standard deviation. Preparation uses exact numeric equality for the no-copy case. The original `meta/stats.json` remains intact.

```sh
uv run --offline --locked --no-sync python -m kedalion.bringup.training_view verify \
  --dataset-root "$TRAIN_ROOT" --ledger "$LEDGER" \
  --receipt "$VIEW/receipt.json" --receipt-sha256 "$VIEW_PIN"

if EPISODES="$(uv run --offline --locked --no-sync python -m kedalion.bringup.training_view verify \
    --dataset-root "$TRAIN_ROOT" --ledger "$LEDGER" \
    --receipt "$VIEW/receipt.json" --receipt-sha256 "$VIEW_PIN" \
    --require-dense --print-episodes --min-episodes 100)"; then
  printf 'Stage A verified original episode IDs: %s\n' "$EPISODES"
else
  unset EPISODES
  printf '%s\n' 'STOP: fix the reported input or membership issue before training.' >&2
fi
```

The Stage A launcher verifies the per-cell plan, then supplies both the checked root and its original episode IDs to the native trainer. Use the printed IDs above for independent inspection. [Training attempt](stage-a-training-attempt.md) The private copy retains quarantined frames and original episode numbers. Omitting the episode filter would put those frames back into the sampler. The paired Table 4c training runs use the configured Table 4c episode minimum. The JSON verification mode has no minimum episode count by default.

## What the receipt binds

- The producer resolves each episode's latest verdict, validates the complete original numbering and frame intervals against the closed data and episode metadata, and selects PASS. It checks that each referenced video exists, then binds every retained source file by SHA-256. The only source subtree omitted from the copy and index is the top-level `.cache/` used for local Hub cache artifacts.
- The replacement uses LeRobot 0.6.1's `aggregate_stats` on archived `stats/<feature>/<stat>` Parquet fields in original episode order. It preserves native shapes and estimator semantics, including sample-count weighting and the native treatment of quantiles. It reads original frame identities and does not decode video or recompute per-episode statistics from frames.
- The receipt binds the session ID, matching locks, exact ledger bytes, original inventory digest, selected IDs and resulting statistics hash. Verification in the base environment rechecks the pinned receipt, both locks, ledger, selection and full selected-root inventory. Source and training roots should remain read-only through the run. Publication refuses an existing output and exposes the result after staged read-back succeeds.
- These checks describe a supplied input and recorded selection. They do not attest to independent acquisition, sampled batches, optimizer steps or resulting model quality. An actor with edit access can modify a dataset after verification. Keep the independently saved receipt digest together with the actual run configuration, checkpoint and separate membership report.
- The fresh-training interpretation assumes the lock's normal ACT configuration and no additional evaluation split. Pretrained or resumed processor state, a different training split, custom normalization and relative-action processing can change which numbers the trainer uses. The default 0.6.1 dataset factory replaces RGB camera mean/std with ImageNet values when configured to do so. The checked native processor exercise covers state and action normalization. It supplies no camera or physical measurements.


## Dense motion evidence in v2

For each episode selected for training, preparation compares the native `stats/action/count` and `stats/observation.state/count` with the episode's original frame interval. The v3 data shard must contain the entire interval in original order. Every selected row must supply both finite vectors at the widths declared by `meta/info.json`. A missing or null motion column, null coordinate or wrong count stops publication. LeRobot samples camera images for its own statistics, so camera counts retain their native meaning. These checks establish row coverage and denominators. They do not recompute the accuracy of every archived mean, quantile or image statistic.

Table 4c and Stage A require a `kedalion.selected-training-view.v2` receipt with the recorded dense validation method. Re-run `prepare` from the original closed dataset, original session ledger and matching photometric lock into a **fresh** directory to obtain a v2 receipt. Historical v1 receipt pins still verify the original file identities and membership using `verify`. For a prospective training check add `--require-dense`. Keep the original v1 receipt and run logs for historical comparisons.

In a checkout with the locked native dataset runtime available, run the following
file-only compatibility test. It writes and reopens two original episodes sharing
a Parquet shard, samples the second by original frame ID and checks both ACT
normalizer means. The negative controls remove the state column and change the
selected episode's dense sample count.

```sh
uv run --offline --locked --no-sync pytest tests/contract/test_native_training_view.py
```

A base installation reports those three cases as skipped when LeRobot is absent.

To check an archived per-episode mean with the underlying selected float32 motion
coordinates, use the [independent motion mean replay](motion-mean-replay.md).
It reports the actual discrepancy and arithmetic basis for each coordinate.
