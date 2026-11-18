# Compare a Stage A training attempt with the selected checkpoint

This optional offline report answers two separate questions. Which numeric checkpoint matches the fixed-step rule and frozen spec? Do the LeRobot configuration saved there and the source-bound Stage A invocation describe the same training inputs and settings?

Preserve the journal from the [Stage A launcher](stage-a-training-attempt.md), including the four input documents and the trainer log. Independently retain the raw SHA-256 of `attempt.json` at reservation and of `result.json` when it is available. Record the time and source of each pin in the study log. Obtain the decision rule and canonical spec pins through the [fixed-step selection procedure](checkpoint-selection.md). These local artifacts can be examined in the base Python environment without a training stack.

## Run on macOS

Set `ATTEMPT_DIR` to the retained journal directory and `TRAIN_RUN` to the directory containing the numeric checkpoints. Use a fresh filename for `LINEAGE_REPORT`. Retrieve the pins from the independent records.

```sh
( set -C; uv run --offline --locked --no-sync python -m kedalion.bringup.stage_a_lineage \
    --attempt-dir "$ATTEMPT_DIR" --attempt-sha256 "$ATTEMPT_SHA" \
    --result-sha256 "$RESULT_SHA" \
    --rule "$RULE_FILE" --expected-rule-sha256 "$PINNED_RULE_SHA256" \
    --run-dir "$TRAIN_RUN" --spec "$FROZEN_SPEC" --expected-spec-digest "$FROZEN_SPEC_DIGEST" \
    > "$LINEAGE_REPORT" )
```

When the journal has no result, replace `--result-sha256 "$RESULT_SHA"` with `--unfinished`. If a partial `trainer.log` exists, take a quiescent retained snapshot and supply `--log-sha256 "$PARTIAL_LOG_SHA"` from independent custody. Without a retained log, omit the log argument. A saved numeric checkpoint can still be examined after a failure or an interruption. A missing result leaves process completion unknown. A retained process return or launcher exception is reported separately from the weights found on disk.

## Read what the bytes support

- The fixed-step audit checks the caller-pinned decision rule, canonical spec, numeric checkpoint directory, recorded training step and hash of the selected weights. A historical spec with prose in place of an exact rule-digest reference preserves the original audit's `WEIGHTS_MATCH_RULE_UNLINKED` status.
- The attempt binds the original training-view receipt, plan, session metadata and coverage report. A retained result binds the exact attempt and log. The report compares the original **ordered** episode sequence, dataset ID, historical dataset and output locations, seed, job, steps, save frequency, batch size, split, policy flags and named backbone. Policy fields are checked against the separately saved ACT configuration as well as the training configuration. A v1 training receipt leaves the later dense-vector validation unverified. A v2 receipt reports the validation identifier it recorded.
- `RECORDED_FIELDS_MATCH` means every compared field was present and agreed. `CHECKPOINT_FIELDS_UNAVAILABLE` lists absent configuration fields that the underlying fixed-step audit allows to be absent. Both yield exit zero for a completed comparison. Contradictory settings, an invalid receipt, changed retained inputs, an unpinned result or failure of the fixed-step audit yield exit 2. Inspect stderr on refusal; shell redirection may leave an empty report.
- The checkpoint may have moved with its archive. The report distinguishes the directory you supplied today from the paths that the launcher and checkpoint recorded at the time. It compares those historical strings directly and reports their digests without following them. A matching basename on a different historical path cannot justify an input match.
- The process log, checkpoint, attempt documents and rule are local unsigned records. A party could copy an identically configured checkpoint from another run. Model initialization weights are identified by the launcher's recorded pin. Checkpoint weights are identified separately by the frozen spec. Causal process-to-checkpoint identity, original batch contents, optimizer updates, effective unrecorded library defaults, prospective custody and physical performance remain unverified. The comparison changes no selection, gate or authorization.
