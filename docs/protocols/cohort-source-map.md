# Reviewing a dataset collected across sessions

A restarted recording can give several distinct episodes the same local number.
A prospective merged dataset needs an identity for each demonstration, the
specific recording setup and placement that produced it, and an explicit split
before fitting a scaler. This prototype answers the first question from the
original closed-session archives. The existing Stage A launcher still accepts
its verified single-session training view.

## Run the source review

Prepare the [closed-session collection manifest](session-cell-progress.md) and
independently retain its SHA-256. From the repository root, run the following
on closed archives. Keep the result and its digest together with the input
manifest, original plans, placement worksheets, session files and sidecars.

```sh
( set -C; uv run --offline --locked --no-sync python -m kedalion.bringup.cohort_source_map \
    --inputs "$SESSION_INPUTS" --sha256 "$SESSION_INPUTS_SHA" > "$NEW_SOURCE_MAP" ) &&
shasum -a 256 "$NEW_SOURCE_MAP"
```

Retain the report only when the command returns zero. An existing output file
or a changed required source prevents a new report. The source audit reuses the
session progress verifier, including the current Task 1 plan shape, worksheet
assignment checks, original sidecar hashes for excluded episodes and the
inventory of finalized files without a verdict.

| Report field | Interpretation |
| --- | --- |
| `session_id`, `original_episode_index`, `sidecar_sha256` | Recorded source pair and the bytes observed for it. A later ledger can amend a verdict. Use the source session’s exact ledger digest when comparing snapshots. |
| `latest_verdict`, `previously_passed` | Latest verdict in that ledger, and whether an earlier PASS explicitly named the same session, local episode and sidecar digest. A finalized sidecar outside the ledger has UNKNOWN and a null history. |
| `review_index` | Dense ordinal assigned only to latest PASS pairs, sorted by session ID then integer local index. Reordering entries in the manifest preserves these ordinals. Removing a PASS or introducing another session can renumber them. Cite the full map digest with any ordinal. |
| `cell` | Local label qualified by the session ID and prospective plan digest. Identically spelled labels in different sessions remain separate. Local plan IDs alone cannot establish physical equivalence. |
| `sessions` | Input digests plus calibration-manifest identifier, camera calibration IDs and camera locks exactly as recorded. A missing metadata field stays null. An empty lock stays empty. These fields describe a session’s records. They do not establish instrument accuracy or camera compatibility. |
| `normalization` | A training split and fitted scaler are absent. This review reads the placement, ledger and sidecar evidence. Actual Parquet frame contents, video identity, statistics and optimizer updates need separate witnesses. |

## Proposed design for an owner review

1. **Bind original records.** Retain one immutable closed dataset and selected-view
   receipt per session. Join each prospective member to its original episode,
   frame-in-episode and original LeRobot global index. Require the dataset's
   session lock, ledger and recorded action labels to agree. Give each derived
   episode a forward and reverse mapping. A renumbered global index could
   otherwise silently select a different sample. Preserve the existing numeric
   feature order, target units, timebase and frame padding at episode boundaries.
2. **Resolve placements and camera changes.** The current plan supplies local cell
   identifiers. A prospective comparison across plans would require an
   independently retained physical definition for each cell, a reviewed mapping
   to any common definition and explicit exclusions. A shared name or equal
   configuration value cannot supply this evidence. Review calibration drift,
   camera identity, view, optics and photometric settings by session. Decide
   whether each change requires a separate stratum, exclusion or new dataset.
3. **Freeze the evaluation unit and split.** Decide whether held-out episodes or
   held-out complete sessions answer the intended question. Record session,
   episode and any repeated placement or scene groups before training. Bind
   membership to the exact ledger, source hashes and split. A withdrawal
   invalidates the affected membership snapshot and its downstream statistics.
4. **Fit normalization on the frozen training subset.** Recompute action and
   state statistics across selected original frames in their declared units.
   Equal-weight averages of session means give unequal frame counts the wrong
   weight. For images, retain the exact LeRobot estimator, resize/sampling
   policy and per-camera identity. Verify the saved preprocessor and postprocessor
   against those statistics. Held-out rows must leave all fitted values unchanged.
5. **Exercise the join before choosing a training contract.** On generated native
   archives, round-trip every selected source ID, frame ID, action vector and
   target padding. Plant colliding local numbers, a withdrawn PASS, different
   camera locks and uneven session lengths. Compare native loader output with
   an independent source reader at episode boundaries and capture the optimizer
   updates separately. The current source map supplies candidate review ordinals
   only. Training authorization, coverage thresholds, cross-session cell
   equivalence and inclusion policy remain owner decisions.

[Single-session trigger](stage-a-cell-coverage.md) · [Selected training statistics](selected-training-view.md) · [Recorded metadata](data-card.md)
