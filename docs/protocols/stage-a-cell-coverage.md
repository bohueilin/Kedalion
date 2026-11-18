# Check the Task 1 demonstration grid before Stage A training

Task 1 needs at least ten admitted demonstrations in each of ten planned collection cells (design §3.14 and appendix Table 4a, Demonstrations). A total of 100 PASS episodes can cover just one cell. This read-only check joins a prospective owner plan, the saved-episode cell observations, and the selected training view for one closed recording session. The Table 4c timing pilot keeps its own smaller sample requirement.

## Before collecting the dataset at step 34

Choose the ten cell IDs from the owner's actual placement/variation grid. Document the physical meaning of every ID in the accompanying collection worksheet, give the plan to the supervising human, and retain its digest independently **before episode zero**. Use the actual session ID that the record driver will write. For example, set `CELL_PLAN` to a fresh local JSON filename. This illustrates the required shape. Replace all placeholders with actual IDs.

```json
{
  "schema_id": "kedalion.task1-cell-plan.v1",
  "session_id": "<recording session ID>",
  "cells": [
    "<cell A>", "<cell B>", "<cell C>", "<cell D>", "<cell E>",
    "<cell F>", "<cell G>", "<cell H>", "<cell I>", "<cell J>"
  ]
}
```

```sh
shasum -a 256 "$CELL_PLAN"
```

Record the output and the collection worksheet in the study log. `CELL_PLAN_SHA` is the digest retained at this point. The check cannot infer the timing of that act from a filesystem timestamp. A changed session needs its own prospective plan.

## Record which cell each saved episode used

During collection, maintain a contemporaneous log keyed by session and the dataset's original saved episode ID. Include quarantined saved episodes; a discarded re-record can reuse its number. Put the assignments in the original Task 7.52 `session_metadata.json`, in `episode_cells` as described in the [data-card protocol](data-card.md). In the same object, add `"plan_sha256": "<CELL_PLAN_SHA>"`. Retain its `source` description, ten declared IDs, and `episodes` mapping every saved index to the actual observed cell. Keep any separate source worksheet. The record driver records no placement label. Episode sequence alone does not establish a cell.

After the session closes, retain the exact metadata digest independently as `CELL_METADATA_SHA`.

```sh
shasum -a 256 "$ARCHIVE/sessions/$TRAIN_SESSION/session_metadata.json"
```

## Verify and select before the step 38 Stage A launch

Use the root, receipt and independently retained digest from the [selected training view](selected-training-view.md). Run from the repository root on the immutable, original-numbered collection archive. Save the default JSON report alongside the study log. Set `COVERAGE_REPORT` to a fresh filename.

```sh
( set -C; uv run --offline --locked --no-sync python -m kedalion.bringup.stage_a_coverage \
    --dataset-root "$VIEW_ROOT" --session-dir "$ARCHIVE/sessions/$TRAIN_SESSION" \
    --receipt "$VIEW/receipt.json" --receipt-sha256 "$VIEW_SHA" \
    --cell-plan "$CELL_PLAN" --cell-plan-sha256 "$CELL_PLAN_SHA" \
    --metadata-sha256 "$CELL_METADATA_SHA" > "$COVERAGE_REPORT" )
```

For an independent comparison, capture its selected episode IDs **only on exit zero**:

```sh
if EPISODES="$(uv run --offline --locked --no-sync python -m kedalion.bringup.stage_a_coverage \
    --dataset-root "$VIEW_ROOT" --session-dir "$ARCHIVE/sessions/$TRAIN_SESSION" \
    --receipt "$VIEW/receipt.json" --receipt-sha256 "$VIEW_SHA" \
    --cell-plan "$CELL_PLAN" --cell-plan-sha256 "$CELL_PLAN_SHA" \
    --metadata-sha256 "$CELL_METADATA_SHA" --print-episodes)"; then
  printf 'Stage A collection covers every planned cell. Original IDs: %s\n' "$EPISODES"
else
  unset EPISODES
  printf '%s\n' 'STOP: inspect missing coverage or conflicting source evidence.' >&2
fi
```

Exit 0 means every cell reached the stated minimum. Exit 1 preserves a valid report with the IDs and shortfall for each deficient cell. Exit 2 means the inputs cannot be verified. With `--print-episodes`, failure writes no selection to stdout. The normal Stage A launcher performs this same check and passes its result directly to the trainer. [Training attempt](stage-a-training-attempt.md)

The report binds the rule configuration, independent plan/metadata pins, selected dataset inventory, resulting normalization statistics, exact ledger, session photometric lock and original episode IDs. It uses the read-only Task 7.52 data-card projection and checks the saved raw-sidecar digests from the original ledger. It writes no exit record. Keep the standard Task 7.52 card producer and its RECORDED exit entry at step 44. Other data-card fields may still need owner observations.

The grid and assignments establish owner-recorded collection coverage. They do not establish placement from video, physical correctness, sample independence, training execution or model performance. Missing prospective pins or original labels leave coverage unverified. Do not pool separate sessions with overlapping local episode numbers.

For collection planning across several closed sessions, each with its own
numbering and worksheet, use the [per-session progress report](session-cell-progress.md).
