# Collection selection by planned cell

This optional F-08 companion for the design §3.7 data card answers “what did we save, what did Gate 1 admit, and which of those episodes did the pilot reviewer actually keep?” Table 6 distinguishes the collection ledger and the pilot reviewer. A reviewer can keep a Gate 1 exclusion or reject a Gate 1 admission.

## Read an existing archive

Use the Task 7.52 data-card evidence directory and its corresponding original session directory. For a pilot session, also specify the Task 7.39 evidence that contains the reviewer's labels for that same session. From the project root, set `SESSION_DIR`, `CARD_EVIDENCE`, `PILOT_EVIDENCE` and a fresh output filename `SELECTION_REPORT` for your local archives.

```sh
( set -C; uv run --locked python -m kedalion.bringup.collection_selection \
    --session-dir "$SESSION_DIR" --card-evidence "$CARD_EVIDENCE" \
    --pilot-evidence "$PILOT_EVIDENCE" > "$SELECTION_REPORT" )
```

Omit `--pilot-evidence` for a collection session without a Task 7.39 review. Input errors are reported on stderr with status 2. The tool reads the current exit record for each supplied evidence directory, verifies its sealed digest, and checks that the card sources also match the original session. Use a root containing the corresponding records if working from a preserved snapshot.

* `gate1` reproduces the data card's latest verdict for each saved episode. It includes exclusion verdicts and recorded Gate 1 findings. Only PASS is admitted.
* `review` counts actual `keep` and `reject` labels, the saved episodes missing a review, and the intersection of reviewer-kept and Gate 1 PASS. Every counted review joins by session and episode index, identity of sealed and session Gate 1 metadata/ticks, and replay of the Gate 1 tick conversion from the raw sidecar bound in the ledger. The Task 7.39 labels have no free-text rejection reason. `reviewer_rejection_reasons` is therefore null. Missing review evidence yields null rather than a zero rejection count.
* The full planned cell list comes from `session_metadata.json` → `episode_cells`. A real declared cell with no saved episodes appears explicitly. If the mapping is unavailable, the report retains session-level episode and review rows and marks per-cell data unavailable. It never infers cell from episode order.
* The driver puts discarded recordings in `sidecar/discarded/episode_<index>.attempt<number>.jsonl`. The index can be reused for the next placement. A discard can follow a requested re-record or a latched HOLD. Its filename does not identify the reason or cell. Reset and shutdown ticks belong to a different phase. The report shows observed discarded record files and their hashes. An unfinished record or finalized episode file outside the ledger appears under `unreconciled`.
* Thermal refusal before the first tick leaves no attempt sidecar. The reported counts cover retained archives only. They cannot establish the total number of intended starts or how many were lost before recording.

## Optional discarded-attempt cell log

When a contemporaneous record identifies the actual cell of a discarded attempt, supply a transcription with `--discard-cells "$DISCARD_CELLS"`. Each assignment binds the session metadata, exact discarded filename and raw file digest. Use the original cell log for the attribution. Compute the raw file hashes with `shasum -a 256`. A later assignment based only on the next saved episode provides no evidence of the discarded cell.

```json
{
  "schema_version": 1,
  "session_id": "<recorded session id>",
  "session_metadata_sha256": "<raw session metadata SHA-256>",
  "source": "<identify the contemporaneous operator log>",
  "assignments": [
    {
      "file": "episode_000000.attempt1.jsonl",
      "sha256": "<raw discarded sidecar SHA-256>",
      "cell": "<cell id present in this session's episode_cells>"
    }
  ]
}
```

Partial logs are accepted. `assigned_recorded_discards` counts positively joined rows. `retained_attempts_in_cell` becomes exact within the retained archive only when every observed discard has a cell and all record files are reconciled. The companion records the log's digest. The owner's statement supplies cell provenance, and the digest permits byte comparison on replay. This is an offline reporting step. It changes no episode, admission, training selection or exit record.
