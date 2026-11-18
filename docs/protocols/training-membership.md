# Comparing declared training episodes with one session

This local report joins the Table 7c checkpoint selection to the Table 6 Gate 1 ledger and the design 3.7 data card for one named recording session. It reads the actual numeric LeRobot checkpoint's saved training configuration. Each saved episode is compared with the latest ledger verdict and its archived raw-sidecar digest. For pilot sessions, Task 7.39 can also establish the individual review labels.

Use this after recording and training, once the ExperimentSpec is frozen. Obtain the owner's rule and spec pins as described in [Checkpoint selection](checkpoint-selection.md). Locate the originals of the session directory and its sealed data card using [Collection selection](collection-selection.md). The checkpoint configuration and the sealed recording metadata must name the same dataset. A matching name alone leaves the correspondence between their episode numbers unverified.

## Run on macOS

From the repository root, prepare the variables from the checkpoint selection protocol: `RULE_FILE`, `PINNED_RULE_SHA256`, `TRAIN_RUN`, `FROZEN_SPEC` and `FROZEN_SPEC_DIGEST`. Set `SESSION_DIR` to the original recording session, `SESSION` to the expected session ID, `CARD_EVIDENCE` to its Task 7.52 evidence directory and `MEMBERSHIP_REPORT` to a new local JSON filename. The data card and optional pilot must have their RECORDED exit entries in this checkout. Run the following when the training dataset kept the session's original episode indices.

```sh
( set -C; uv run --offline --locked --no-sync python -m kedalion.bringup.training_membership \
    --session-dir "$SESSION_DIR" --expected-session-id "$SESSION" \
    --card-evidence "$CARD_EVIDENCE" --original-session-indices \
    --rule "$RULE_FILE" --expected-rule-sha256 "$PINNED_RULE_SHA256" \
    --run-dir "$TRAIN_RUN" --spec "$FROZEN_SPEC" --expected-spec-digest "$FROZEN_SPEC_DIGEST" \
    > "$MEMBERSHIP_REPORT" )
```

For the same session's reviewed pilot, add `--pilot-evidence "$PILOT_EVIDENCE"`. For a combined, reindexed or uncertain dataset, omit `--original-session-indices`. This flag records the operator's declaration. The software cannot establish an index translation. With an unverified mapping the report retains the checkpoint's explicit list and the session rows, and leaves membership comparisons null.

## Read the result

- `session_episodes` preserves every saved ledger ID, its raw digest, latest verdict, reviewer label when available, and its membership in the declared list when comparable. Earlier verdicts for the same ID and discarded re-records do not add episodes.
- `selected_quarantined` separates HOLD from INVALID_EVIDENCE. `selected_conditional` records conditional episodes separately because the training admission command defaults to PASS. `excluded_gate1_pass` lists eligible episodes absent from an explicit selection; some jobs intentionally train on a subset.
- `declared_ids_absent_from_session_ledger` leaves those IDs unresolved. Other sessions, merged datasets, and independent archives can reuse integers. A missing or null configuration list may designate all episodes, but its membership cannot be reconstructed from this session. An empty configuration list likewise has no affirmative episode selection here. Both cases preserve null comparisons and denominators in the available source rows.
- The optional pilot section shows reviewer rejects included in the declared list and reviewer keeps omitted from it. The ledger verdict remains visible for each. Missing pilot records leave that section null.
- The report binds the supplied pins, configuration, numeric checkpoint weights, ledger, raw sidecars, data card and optional pilot seals. It does not establish which frames a sampler delivered, training-time dataset bytes, parent checkpoint data or execution chronology. Report discrepancies support review; this command never changes admission, training or promotion decisions.

Exit code 0 means the report was computed, including reported discrepancies and unknowns. Code 2 means the sources could not be joined or verified. A failed redirection can leave an empty output file.
