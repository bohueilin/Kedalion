# Launch and retain one Stage A training attempt

Use this launcher for the normal step 38 Stage A run once the Task 1 dataset and owner inputs exist. Within one invocation it verifies the selected training view and the ten-cell collection grid, then passes those original episode IDs and that exact dataset root to the local ACT trainer. It obtains the dataset repository ID from the pinned collection metadata. Table 4c retains its own measurement command and sample count.

## Run from the repository root

Use the pinned local training environment. Obtain `VIEW_ROOT`, `VIEW` and `VIEW_SHA` from the [selected training view](selected-training-view.md), the grid inputs from [Stage A cell coverage](stage-a-cell-coverage.md), and the cached ImageNet backbone digest from the [offline ACT training procedure](offline-act-training.md). Choose the training seed and step count as specified in handoff step 38. The parent runs directory must already exist. The chosen output name and its sibling attempt directory must both be unused.

```sh
uv run --offline --locked --no-sync python -m kedalion.bringup.stage_a_train \
  --dataset-root "$VIEW_ROOT" --session-dir "$ARCHIVE/sessions/$TRAIN_SESSION" \
  --receipt "$VIEW/receipt.json" --receipt-sha256 "$VIEW_SHA" \
  --cell-plan "$CELL_PLAN" --cell-plan-sha256 "$CELL_PLAN_SHA" \
  --metadata-sha256 "$CELL_METADATA_SHA" --backbone-sha256 "$BACKBONE_SHA" \
  --seed "$TRAIN_SEED" --steps "$TRAIN_STEPS" --output-dir "$ARCHIVE/runs/stage-a"
```

The launcher checks the local backbone bytes against the full digest and the torchvision filename prefix. The child rechecks the requested digest when loading those bytes. The recorded flags preserve the handoff's MPS device, batch size 8, checkpoint save interval 5,000, chunk size 50, 25 played actions, zero internal evaluation split, disabled Hub upload and disabled W&B. The wrapper strips Hub credentials and runs the child in offline mode. Hardware can remain powered off. All tests of the launcher use synthetic data and a substitute trainer.

## Read the private local attempt journal

For the command above, the journal is `$ARCHIVE/runs/stage-a.attempt/`. Open the trainer log in a second terminal with `tail -f "$ARCHIVE/runs/stage-a.attempt/trainer.log"`. Keep the journal private. It contains actual local paths, source episode labels and original session metadata. Retain the original backbone asset, dataset, Gate 1 ledger and sidecars under independent custody.

| Artifact | What it records |
|---|---|
| `attempt.json` | UTC reservation time, exact child arguments, seed, steps, checked backbone name, byte count and digest, and hashes of the four retained input documents. |
| `training-view.json`, `cell-plan.json`, `session_metadata.json` | Exact copies of the verified training receipt and independently pinned owner inputs. |
| `coverage.json` | Complete verified per-cell membership, shortfalls, original IDs, and source and rule digests. |
| `trainer.log` | The child's combined stdout and stderr, including any partial output. |
| `result.json` | An observed child return code, including a negative signal number, or a launcher exception with the observed type and message. Its digests bind the attempt and log bytes. |

Input refusals happen before a journal or trainer output is created. A successful reservation becomes visible atomically. Only the winning invocation can launch against the same output name through this wrapper. If the process disappears after reservation, an absent result leaves process completion unknown. Inspect the journal, any existing checkpoints and process state before deciding whether to try a new output name. Keep the prior attempt intact. The launcher performs no automatic retry or resume.

Exit zero records the trainer process's return. Model quality, sampled batches, checkpoint selection and physical performance require their own evidence. The local archive and its inputs must remain read-only during the run. Process logs, digests and the owner's prospective pin custody do not independently authenticate the recording.

After training or an interruption, a second analyst can compare the attempt and
its log with the selected checkpoint. [Offline checkpoint comparison](stage-a-checkpoint-lineage.md)
